import asyncio
import hashlib
import re
from html import escape as h
import logging
import uuid
from datetime import datetime, timedelta, timezone
from typing import Literal, Optional

import stripe
from fastapi import Depends, HTTPException, Request
from pydantic import BaseModel, Field

import mailer
from server import api_router, db, User, require_auth, require_admin, public_base, _email_shell, _check_cron, NY
from services import _alert_owner, EMAIL_RE

logger = logging.getLogger(__name__)
CATEGORIES = ["Legal & compliance", "Accounting, tax & audit", "Consulting & advisory", "Banking, insurance & finance",
              "Logistics, shipping & inspection", "Real estate owners & brokers", "Businesses & organisations"]
PLANS = {
    "listing": {"name": "Directory listing", "amount": 19900, "rank": 1, "perks": ["Profile in the Professional Services directory", "Contact details and website link", "Search and category filters"]},
    "featured": {"name": "Featured listing", "amount": 49900, "rank": 2, "perks": ["Everything in Directory listing", "Pinned above standard listings", "Featured badge"]},
    "premier": {"name": "Site banner", "amount": 99900, "rank": 3, "perks": ["Everything in Featured listing", "Banner at the top of the directory", "Sponsor mention by Alex & Sophie in the morning briefing"]},
}
TERM_DAYS = 30
PRIVATE = {"_id": 0, "user_id": 0, "owner_email": 0, "review_note": 0, "stats": 0, "reads": 0, "last_read_at": 0, "reminded_for": 0}


def _now() -> datetime:
    return datetime.now(timezone.utc)


class Listing(BaseModel):
    plan: Literal["listing", "featured", "premier"]
    name: str = Field(..., min_length=2, max_length=100)
    category: Literal[tuple(CATEGORIES)]
    tagline: str = Field(..., min_length=5, max_length=120)
    description: str = Field(..., min_length=20, max_length=1200)
    website: str = Field("", max_length=200, pattern=r"^(https?://\S+)?$")
    email: str = Field(..., pattern=EMAIL_RE, max_length=120)
    phone: str = Field("", max_length=40)
    city: str = Field("", max_length=60)
    country: str = Field(..., min_length=2, max_length=60)


@api_router.get("/directory")
async def directory(category: Optional[str] = None, q: Optional[str] = None, country: Optional[str] = None):
    query = {"status": "live", "live_until": {"$gt": _now().isoformat()}}
    if country:
        query["country"] = {"$regex": f"^\\s*{re.escape(country.strip()[:60])}\\s*$", "$options": "i"}
    if category in CATEGORIES:
        query["category"] = category
    items = await db.directory_listings.find(query, PRIVATE).to_list(500)
    if q:
        ql = q.lower().strip()
        items = [i for i in items if any(ql in (i.get(k) or "").lower() for k in ("name", "tagline", "description", "city", "country", "category"))]
    items.sort(key=lambda i: (-PLANS[i["plan"]]["rank"], i.get("approved_at") or ""))
    return {"items": items, "banners": [i for i in items if i["plan"] == "premier"], "categories": CATEGORIES,
            "plans": [{"plan_id": k, "name": v["name"], "price_usd": v["amount"] / 100, "perks": v["perks"], "term_days": TERM_DAYS} for k, v in PLANS.items()]}


async def _session(request: Request, user: User, listing_id: str, plan: str, purpose: str):
    base = public_base(request)
    s = await asyncio.to_thread(lambda: stripe.checkout.Session.create(
        mode="payment", customer_email=user.email,
        line_items=[{"price_data": {"currency": "usd", "unit_amount": PLANS[plan]["amount"],
                                    "product_data": {"name": f"Professional Services · {PLANS[plan]['name']} · {TERM_DAYS} days"}}, "quantity": 1}],
        success_url=f"{base}/services/directory?listing_session={{CHECKOUT_SESSION_ID}}", cancel_url=f"{base}/services/directory",
        metadata={"kind": "dir_listing", "listing_id": listing_id, "purpose": purpose, "user_id": user.user_id}))
    await db.directory_payments.insert_one({"session_id": s.id, "listing_id": listing_id, "user_id": user.user_id, "plan": plan, "purpose": purpose,
                                            "amount": PLANS[plan]["amount"] / 100, "status": "pending_payment", "created_at": _now().isoformat()})
    return {"checkout_url": s.url}


@api_router.post("/directory/checkout")
async def directory_checkout(req: Listing, request: Request, user: User = Depends(require_auth)):
    lid = f"pl_{uuid.uuid4().hex[:10]}"
    await db.directory_listings.insert_one({"listing_id": lid, **req.model_dump(), "user_id": user.user_id, "owner_email": user.email,
                                            "status": "pending_payment", "created_at": _now().isoformat()})
    return await _session(request, user, lid, req.plan, "new")


@api_router.post("/directory/renew/{listing_id}")
async def directory_renew(listing_id: str, request: Request, user: User = Depends(require_auth)):
    rec = await db.directory_listings.find_one({"listing_id": listing_id, "user_id": user.user_id, "status": {"$in": ["live", "expired"]}})
    if not rec:
        raise HTTPException(404, "Only approved listings can be renewed")
    return await _session(request, user, listing_id, rec["plan"], "renew")


async def confirm_payment(session_id: str) -> Optional[dict]:
    s = await asyncio.to_thread(stripe.checkout.Session.retrieve, session_id)
    if s.payment_status != "paid":
        return None
    pay = await db.directory_payments.find_one_and_update({"session_id": session_id, "status": "pending_payment"},
                                                          {"$set": {"status": "paid", "paid_at": _now().isoformat(), "payment_intent": s.payment_intent}})
    if pay:
        lst = await db.directory_listings.find_one({"listing_id": pay["listing_id"]}, {"_id": 0})
        if pay["purpose"] == "renew" and lst["status"] in ("live", "expired"):
            start = max(_now(), datetime.fromisoformat(lst["live_until"]))
            await db.directory_listings.update_one({"listing_id": lst["listing_id"]}, {"$set": {"status": "live", "live_until": (start + timedelta(days=TERM_DAYS)).isoformat()}})
        else:
            await db.directory_listings.update_one({"listing_id": lst["listing_id"], "status": "pending_payment"},
                                                   {"$set": {"status": "pending_review", "paid_session": session_id}})
        asyncio.create_task(_alert_owner(f"Directory {pay['purpose']} paid — {lst['name']} ({PLANS[pay['plan']]['name']})",
                                         {"Listing": lst["name"], "Plan": PLANS[pay["plan"]]["name"], "Amount": f"${pay['amount']:,.2f}",
                                          "Category": lst["category"], "Email": lst["owner_email"],
                                          "Next step": "Approve it in the admin panel on /services/directory" if pay["purpose"] == "new" else "Renewal applied automatically"}))
    return await db.directory_payments.find_one({"session_id": session_id}, {"_id": 0})


@api_router.get("/directory/status/{session_id}")
async def directory_status(session_id: str, user: User = Depends(require_auth)):
    if not await db.directory_payments.find_one({"session_id": session_id, "user_id": user.user_id}):
        raise HTTPException(404, "Payment not found")
    p = await confirm_payment(session_id)
    return {"status": (p or {}).get("status", "pending_payment"), "purpose": (p or {}).get("purpose")}


async def _expire():
    await db.directory_listings.update_many({"status": "live", "live_until": {"$lte": _now().isoformat()}}, {"$set": {"status": "expired"}})


@api_router.get("/directory/mine")
async def my_listings(user: User = Depends(require_auth)):
    await _expire()
    return {"items": await db.directory_listings.find({"user_id": user.user_id, "status": {"$ne": "pending_payment"}}, {"_id": 0, "user_id": 0}).sort("created_at", -1).to_list(50)}


@api_router.get("/directory/admin")
async def directory_admin(user: User = Depends(require_admin)):
    await _expire()
    items = await db.directory_listings.find({"status": {"$ne": "pending_payment"}}, {"_id": 0}).sort("created_at", -1).to_list(300)
    pays = await db.directory_payments.find({"status": {"$in": ["paid", "refunded"]}}, {"_id": 0, "amount": 1, "status": 1}).to_list(5000)
    return {"items": items, "revenue": sum(p["amount"] for p in pays if p["status"] == "paid"), "pending": sum(i["status"] == "pending_review" for i in items)}


class Review(BaseModel):
    decision: Literal["approve", "reject"]
    note: str = Field("", max_length=500)


@api_router.post("/directory/admin/{listing_id}")
async def review_listing(listing_id: str, req: Review, user: User = Depends(require_admin)):
    rec = await db.directory_listings.find_one({"listing_id": listing_id, "status": "pending_review"})
    if not rec:
        raise HTTPException(404, "No listing waiting for review")
    if req.decision == "approve":
        now = _now()
        until = now + timedelta(days=TERM_DAYS)
        await db.directory_listings.update_one({"listing_id": listing_id}, {"$set": {
            "status": "live", "approved_at": now.isoformat(), "live_until": until.isoformat(), "reviewed_by": user.email}})
        await _notify(rec, f"Your ad for {rec['name']} is live", "Approved — your ad is live",
                      f"<b>{h(rec['name'])}</b> is now listed in the Professional Services directory ({h(PLANS[rec['plan']]['name'])}) until "
                      f"<b>{until.astimezone(NY):%B %d, %Y}</b>. You can track views and clicks under 'Your ads'.")
        return {"ok": True, "status": "live"}
    pay = await db.directory_payments.find_one({"session_id": rec.get("paid_session"), "status": "paid"}) if rec.get("paid_session") else None
    if pay:
        try:
            await asyncio.to_thread(lambda: stripe.Refund.create(payment_intent=pay["payment_intent"], idempotency_key=f"dir-refund-{pay['session_id']}"))
        except stripe.error.InvalidRequestError as e:
            if "already been refunded" not in str(e).lower():
                raise HTTPException(400, e.user_message or "Stripe could not refund this payment")
        except stripe.error.StripeError as e:
            raise HTTPException(502, e.user_message or "Stripe is unavailable — nothing was changed, try again")
        await db.directory_payments.update_one({"session_id": pay["session_id"]}, {"$set": {"status": "refunded", "refunded_at": _now().isoformat()}})
    await db.directory_listings.update_one({"listing_id": listing_id}, {"$set": {"status": "rejected", "review_note": req.note, "refunded": bool(pay), "reviewed_by": user.email}})
    note = f"<br><br>Reviewer note: {h(req.note)}" if req.note else ""
    refund = f" We refunded <b>${pay['amount']:,.2f}</b> to your original card (usually 5–10 business days)." if pay else ""
    await _notify(rec, f"Your ad for {rec['name']} was not approved", "Your ad was not approved",
                  f"We couldn't approve <b>{h(rec['name'])}</b> for the Professional Services directory.{refund}{note}<br><br>You're welcome to submit a revised ad.")
    return {"ok": True, "status": "rejected", "refunded": bool(pay)}


async def next_sponsor() -> Optional[dict]:
    await _expire()
    s = await db.directory_listings.find_one({"status": "live", "plan": "premier"}, {"_id": 0, "listing_id": 1, "name": 1, "tagline": 1, "category": 1},
                                            sort=[("last_read_at", 1)])
    if s:
        await db.directory_listings.update_one({"listing_id": s["listing_id"]}, {"$set": {"last_read_at": _now().isoformat()}, "$inc": {"reads": 1}})
    return s


async def _notify(rec: dict, subject: str, title: str, body: str):
    html = _email_shell("PROFESSIONAL SERVICES", title, f'<p style="color:#ccc">{body}</p>', "", "Open your ads", "advertise in the Professional Services directory",
                        path="/services/directory")
    try:
        await mailer.send_email(to=rec["owner_email"], subject=subject[:150], html=html)
        return True
    except Exception as e:
        logger.warning(f"Directory email not sent for {rec['listing_id']}: {e}")
        return False


async def send_expiry_reminders() -> int:
    await _expire()
    now = _now()
    soon = (now + timedelta(days=3)).isoformat()
    sent = 0
    async for rec in db.directory_listings.find({"status": "live", "live_until": {"$lte": soon}}, {"_id": 0}):
        if rec.get("reminded_for") == rec["live_until"]:
            continue
        end = datetime.fromisoformat(rec["live_until"]).astimezone(NY)
        if await _notify(rec, f"Your ad for {rec['name']} ends {end:%b %d}", "Your ad is about to expire",
                         f"<b>{h(rec['name'])}</b> leaves the Professional Services directory on <b>{end:%B %d, %Y}</b>. "
                         f"Renew under 'Your ads' to add 30 more days ({h(PLANS[rec['plan']]['name'])}, ${PLANS[rec['plan']]['amount'] / 100:,.0f})."):
            await db.directory_listings.update_one({"listing_id": rec["listing_id"]}, {"$set": {"reminded_for": rec["live_until"]}})
            sent += 1
    return sent


@api_router.post("/cron/directory-reminders")
async def cron_directory_reminders(request: Request):
    # Cron endpoints must ack 2xx immediately; enqueue/background the actual work.
    _check_cron(request)
    asyncio.create_task(send_expiry_reminders())
    return {"accepted": True}


class Track(BaseModel):
    event: Literal["view", "website", "email", "phone"]
    listing_ids: list[str] = Field(..., min_length=1, max_length=60)


@api_router.post("/directory/track")
async def track(req: Track, request: Request):
    ip = (request.headers.get("x-forwarded-for") or (request.client.host if request.client else "")).split(",")[-1].strip()
    day = _now().date().isoformat()
    for lid in set(req.listing_ids if req.event == "view" else req.listing_ids[:1]):
        key = hashlib.sha256(f"{ip}|{lid}|{req.event}|{day}".encode()).hexdigest()
        try:
            await db.directory_seen.insert_one({"_id": key, "at": _now()})
        except Exception:
            continue
        await db.directory_listings.update_one({"listing_id": lid, "status": "live"}, {"$inc": {f"stats.{req.event}": 1}})
    return {"ok": True}
