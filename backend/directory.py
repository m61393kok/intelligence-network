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
from services import _alert_owner, _throttle, EMAIL_RE

logger = logging.getLogger(__name__)
CATEGORIES = ["Legal & compliance", "Accounting, tax & audit", "Consulting & advisory", "Banking, insurance & finance",
              "Logistics, shipping & inspection", "Real estate owners & brokers", "Businesses & organisations"]
PLANS = {
    "listing": {"name": "Directory listing", "amount": 19900, "rank": 1, "perks": ["Profile in the Professional Services directory", "Contact details and website link", "Search and category filters"]},
    "featured": {"name": "Featured listing", "amount": 49900, "rank": 2, "perks": ["Everything in Directory listing", "Pinned above standard listings", "Featured badge"]},
    "premier": {"name": "Site banner", "amount": 99900, "rank": 3, "perks": ["Everything in Featured listing", "Banner at the top of the directory", "Sponsor mention by Alex & Sophie in the morning briefing"]},
}
TERM_DAYS = 30
PRIVATE = {"_id": 0, "user_id": 0, "owner_email": 0, "review_note": 0, "stats": 0, "monthly": 0, "report_sent_for": 0, "lead_email": 0, "reads": 0, "last_read_at": 0, "reminded_for": 0}


def _now() -> datetime:
    return datetime.now(timezone.utc)


MAX_SERVES = 30
OTHER_COUNTRY = "Other (outside Global Markets)"
REGION_PACKS = {
    "East Africa": ["Kenya", "Uganda", "United Republic of Tanzania", "Rwanda", "Burundi", "South Sudan", "Democratic Republic of the Congo", "Ethiopia", "Somalia", "Djibouti", "Eritrea", "Seychelles", "Comoros"],
    "West Africa": ["Nigeria", "Ghana", "Côte d’Ivoire", "Senegal", "Benin", "Togo", "Burkina Faso", "Mali", "Niger", "Guinea", "Sierra Leone", "Liberia", "Gambia", "Guinea-Bissau", "Cabo Verde", "Mauritania"],
    "Southern Africa": ["South Africa", "Botswana", "Namibia", "Zambia", "Zimbabwe", "Mozambique", "Malawi", "Angola", "Lesotho", "Eswatini", "Madagascar", "Mauritius"],
    "Central Africa": ["Cameroon", "Central African Republic", "Chad", "Congo", "Gabon", "Equatorial Guinea", "Sao Tome and Principe"],
    "The Gulf (GCC)": ["Saudi Arabia", "United Arab Emirates", "Qatar", "Kuwait", "Bahrain", "Oman"],
}


async def _canon(home: str, serves: list, legacy_home: bool = False) -> tuple:
    roster = {d["name"].lower(): d["name"] for d in await db.gm_countries.find({}, {"_id": 0, "name": 1}).to_list(400)}
    def one(v, allow_other=False):
        if allow_other and v == OTHER_COUNTRY:
            return v
        name = roster.get((v or "").strip().lower())
        if not name:
            raise HTTPException(422, f"Pick a country from the list: {(v or '')[:40]}")
        return name
    h_ = roster.get((home or "").strip().lower(), home) if legacy_home else one(home, True)
    return h_, [c for c in dict.fromkeys(one(c) for c in serves) if c != h_]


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
    serves: list[str] = Field(default_factory=list, max_length=MAX_SERVES)


@api_router.get("/directory/regions")
async def region_packs():
    docs = await db.gm_countries.find({}, {"_id": 0, "name": 1, "subregion": 1}).to_list(400)
    names = {d["name"] for d in docs}
    packs = {k: [c for c in v if c in names] for k, v in REGION_PACKS.items()}
    for d in docs:
        sub = d.get("subregion")
        if sub and sub != "Sub-Saharan Africa":
            packs.setdefault(sub, []).append(d["name"])
    return {"regions": [{"name": k, "countries": sorted(v)} for k, v in packs.items() if v]}


def _top_ids(items: list) -> set:
    now = _now()
    month = (now.replace(day=1) - timedelta(days=1)).strftime("%Y-%m")
    score = lambda i: sum((i.get("monthly") or {}).get(month, {}).get(e, 0) for e in ("website", "email", "phone", "lead"))
    ranked = sorted([i for i in items if score(i) > 0], key=score, reverse=True)
    return {i["listing_id"] for i in ranked[:3]}


@api_router.get("/directory")
async def directory(category: Optional[str] = None, q: Optional[str] = None, country: Optional[str] = None):
    query = {"status": "live", "live_until": {"$gt": _now().isoformat()}}
    if country:
        rx = {"$regex": f"^\\s*{re.escape(country.strip()[:60])}\\s*$", "$options": "i"}
        query["$or"] = [{"country": rx}, {"serves": rx}]
    if category in CATEGORIES:
        query["category"] = category
    items = await db.directory_listings.find(query, PRIVATE).to_list(500)
    top = _top_ids(await db.directory_listings.find({"status": "live", "live_until": {"$gt": _now().isoformat()}}, {"_id": 0, "listing_id": 1, "monthly": 1}).to_list(1000))
    for i in items:
        i["most_contacted"] = i["listing_id"] in top
    if q:
        ql = q.lower().strip()
        items = [i for i in items if any(ql in (i.get(k) or "").lower() for k in ("name", "tagline", "description", "city", "country", "category"))]
    items.sort(key=lambda i: (-PLANS[i["plan"]]["rank"], i.get("approved_at") or ""))
    return {"items": items, "banners": [i for i in items if i["plan"] == "premier"], "categories": CATEGORIES, "other_country": OTHER_COUNTRY, "max_serves": MAX_SERVES,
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
    country, serves = await _canon(req.country, req.serves)
    await db.directory_listings.insert_one({"listing_id": lid, **req.model_dump(), "country": country, "serves": serves, "user_id": user.user_id, "owner_email": user.email,
                                            "status": "pending_payment", "created_at": _now().isoformat()})
    return await _session(request, user, lid, req.plan, "new")


@api_router.post("/directory/renew/{listing_id}")
async def directory_renew(listing_id: str, request: Request, user: User = Depends(require_auth)):
    rec = await db.directory_listings.find_one({"listing_id": listing_id, "user_id": user.user_id, "status": {"$in": ["live", "expired"]}})
    if not rec:
        raise HTTPException(404, "Only approved listings can be renewed")
    return await _session(request, user, listing_id, rec["plan"], "renew")


@api_router.post("/directory/upgrade/{listing_id}")
async def directory_upgrade(listing_id: str, request: Request, user: User = Depends(require_auth)):
    rec = await db.directory_listings.find_one({"listing_id": listing_id, "user_id": user.user_id, "plan": "listing", "status": "live"})
    if not rec:
        raise HTTPException(404, "Only live Directory listings can be upgraded")
    return await _session(request, user, listing_id, "featured", "upgrade")


class LeadRouting(BaseModel):
    lead_email: Optional[str] = Field(None, pattern=EMAIL_RE, max_length=120)


@api_router.put("/directory/mine/{listing_id}/leads")
async def set_lead_email(listing_id: str, req: LeadRouting, user: User = Depends(require_auth)):
    res = await db.directory_listings.update_one({"listing_id": listing_id, "user_id": user.user_id, "status": {"$ne": "pending_payment"}},
                                                 {"$set": {"lead_email": req.lead_email}})
    if not res.matched_count:
        raise HTTPException(404, "Ad not found")
    return {"lead_email": req.lead_email}


async def confirm_payment(session_id: str) -> Optional[dict]:
    s = await asyncio.to_thread(stripe.checkout.Session.retrieve, session_id)
    if s.payment_status != "paid":
        return None
    pay = await db.directory_payments.find_one_and_update({"session_id": session_id, "status": "pending_payment"},
                                                          {"$set": {"status": "paid", "paid_at": _now().isoformat(), "payment_intent": s.payment_intent}})
    if pay:
        lst = await db.directory_listings.find_one({"listing_id": pay["listing_id"]}, {"_id": 0})
        if pay["purpose"] in ("renew", "upgrade") and lst["status"] in ("live", "expired"):
            start = max(_now(), datetime.fromisoformat(lst["live_until"]))
            await db.directory_listings.update_one({"listing_id": lst["listing_id"]}, {"$set": {
                "status": "live", "plan": pay["plan"], "live_until": (start + timedelta(days=TERM_DAYS)).isoformat()}})
        else:
            await db.directory_listings.update_one({"listing_id": lst["listing_id"], "status": "pending_payment"},
                                                   {"$set": {"status": "pending_review", "paid_session": session_id}})
        asyncio.create_task(_alert_owner(f"Directory {pay['purpose']} paid — {lst['name']} ({PLANS[pay['plan']]['name']})",
                                         {"Listing": lst["name"], "Plan": PLANS[pay["plan"]]["name"], "Amount": f"${pay['amount']:,.2f}",
                                          "Category": lst["category"], "Email": lst["owner_email"],
                                          "Next step": "Approve it in the admin panel on /services/directory" if pay["purpose"] == "new" else f"{pay['purpose'].title()} applied automatically"}))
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
    items = await db.directory_listings.find({"user_id": user.user_id, "status": {"$ne": "pending_payment"}}, {"_id": 0, "user_id": 0}).sort("created_at", -1).to_list(50)
    ids = [i["listing_id"] for i in items if i["plan"] == "premier"]
    eps = await db.episodes.find({"sponsor_id": {"$in": ids}, "in_feed": True, "audio_status": "ready"},
                                 {"_id": 0, "episode_id": 1, "title": 1, "briefing_date": 1, "sponsor_id": 1}).sort("created_at", -1).to_list(200) if ids else []
    leads = await db.directory_leads.find({"listing_id": {"$in": [i["listing_id"] for i in items]}}, {"_id": 0}).sort("created_at", -1).to_list(300)
    for i in items:
        i["mentions"] = [e for e in eps if e["sponsor_id"] == i["listing_id"]]
        i["leads"] = [x for x in leads if x["listing_id"] == i["listing_id"]][:20]
        st = i.get("stats") or {}
        clicks = sum(st.get(k, 0) for k in ("website", "email", "phone", "lead"))
        i["upgrade_hint"] = i["plan"] == "listing" and i["status"] == "live" and st.get("view", 0) >= 50 and clicks / st["view"] < 0.02
    return {"items": items, "other_country": OTHER_COUNTRY, "max_serves": MAX_SERVES}


class Serves(BaseModel):
    serves: list[str] = Field(default_factory=list, max_length=MAX_SERVES)


@api_router.put("/directory/mine/{listing_id}/countries")
async def set_serves(listing_id: str, req: Serves, user: User = Depends(require_auth)):
    rec = await db.directory_listings.find_one({"listing_id": listing_id, "user_id": user.user_id, "status": {"$ne": "pending_payment"}})
    if not rec:
        raise HTTPException(404, "Ad not found")
    _, serves = await _canon(rec["country"], req.serves, legacy_home=True)
    await db.directory_listings.update_one({"listing_id": listing_id}, {"$set": {"serves": serves}})
    return {"serves": serves}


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
    return s


async def mark_sponsor_read(listing_id: str):
    await db.directory_listings.update_one({"listing_id": listing_id}, {"$set": {"last_read_at": _now().isoformat()}, "$inc": {"reads": 1}})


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


class Lead(BaseModel):
    name: str = Field(..., min_length=2, max_length=80)
    email: str = Field(..., pattern=EMAIL_RE, max_length=120)
    company: str = Field("", max_length=120)
    phone: str = Field("", max_length=40)
    message: str = Field(..., min_length=20, max_length=2000)
    website: str = Field("", max_length=0)


@api_router.post("/directory/{listing_id}/enquiry")
async def send_lead(listing_id: str, req: Lead, request: Request):
    rec = await db.directory_listings.find_one({"listing_id": listing_id, "status": "live", "live_until": {"$gt": _now().isoformat()}}, {"_id": 0})
    if not rec:
        raise HTTPException(404, "This provider is not listed right now")
    await _throttle(request, "dir_lead")
    lead = {"lead_id": f"dl_{uuid.uuid4().hex[:10]}", "listing_id": listing_id, **req.model_dump(exclude={"website"}), "created_at": _now().isoformat()}
    await db.directory_leads.insert_one(dict(lead))
    await db.directory_listings.update_one({"listing_id": listing_id}, {"$inc": {"stats.lead": 1, f"monthly.{_now():%Y-%m}.lead": 1}})
    rows = "".join(f'<tr><td style="padding:4px 16px 4px 0;color:#888">{k}</td><td style="color:#fff">{h(v)}</td></tr>'
                   for k, v in (("Name", req.name), ("Company", req.company), ("Email", req.email), ("Phone", req.phone)) if v)
    html = _email_shell("PROFESSIONAL SERVICES · NEW ENQUIRY", f"Quote request for {rec['name']}",
                        f'<table role="presentation">{rows}</table><p style="color:#ccc;white-space:pre-wrap">{h(req.message)}</p>'
                        '<p style="color:#888;font-size:12px">Reply to this email to answer them directly. Wall Street Terminal does not vet enquirers.</p>',
                        "", "Open your ads", "advertise in the Professional Services directory", path="/services/directory")
    try:
        await mailer.send_email(to=rec.get("lead_email") or rec["email"], subject=f"Quote request from {req.name}"[:150], html=html, reply_to=req.email)
    except Exception as e:
        logger.warning(f"Lead email not sent for {listing_id}: {e}")
    copy = _email_shell("PROFESSIONAL SERVICES", f"Your quote request reached {rec['name']}",
                        f'<p style="color:#ccc">Hi {h(req.name)}, we passed your request to <b>{h(rec["name"])}</b> ({h(rec["category"])}). '
                        'They will reply to you directly at this email address.</p><p style="font-size:11px;letter-spacing:2px;color:#888;margin:20px 0 8px">YOUR MESSAGE</p>'
                        f'<p style="color:#ddd;white-space:pre-wrap;border-left:2px solid #444;padding-left:12px">{h(req.message)}</p>'
                        '<p style="color:#888;font-size:12px">Wall Street Terminal lists independent providers and does not vet or guarantee their services.</p>',
                        "", "Browse more providers", "sent a quote request on Wall Street Terminal", path="/services/directory")
    try:
        await mailer.send_email(to=req.email, subject=f"We sent your request to {rec['name']}"[:150], html=copy, reply_to=rec["email"])
    except Exception as e:
        logger.warning(f"Lead confirmation not sent for {listing_id}: {e}")
    return {"ok": True}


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
        await db.directory_listings.update_one({"listing_id": lid, "status": "live"}, {"$inc": {f"stats.{req.event}": 1, f"monthly.{_now():%Y-%m}.{req.event}": 1}})
    return {"ok": True}


async def send_monthly_reports() -> int:
    await _expire()
    now = _now()
    month = (now.replace(day=1) - timedelta(days=1)).strftime("%Y-%m")
    label = datetime.strptime(month, "%Y-%m").strftime("%B %Y")
    sent = 0
    async for rec in db.directory_listings.find({"status": {"$in": ["live", "expired"]}, "report_sent_for": {"$ne": month}}, {"_id": 0}):
        m = (rec.get("monthly") or {}).get(month) or {}
        if rec.get("approved_at", "") >= now.replace(day=1, hour=0, minute=0, second=0, microsecond=0).isoformat():
            continue
        if not m and rec["status"] == "expired":
            continue
        rows = "".join(f'<tr><td style="padding:4px 16px 4px 0;color:#888">{k}</td><td style="color:#fff;font-weight:bold">{m.get(e, 0):,}</td></tr>'
                       for k, e in (("Views", "view"), ("Website clicks", "website"), ("Email clicks", "email"), ("Calls", "phone"), ("Quote requests", "lead")))
        reads = f"<br>Sponsor mentions in the morning briefing: <b>{await db.episodes.count_documents({'sponsor_id': rec['listing_id'], 'in_feed': True, 'briefing_date': {'$regex': f'^{month}'}})}</b>" if rec["plan"] == "premier" else ""
        end = datetime.fromisoformat(rec["live_until"]).astimezone(NY) if rec.get("live_until") else None
        tail = (f"Your ad runs until <b>{end:%B %d, %Y}</b>." if rec["status"] == "live" else "Your ad has ended — renew under 'Your ads' to get back in front of our audience.")
        if await _notify(rec, f"{rec['name']}: your {label} ad report", f"Your {label} ad report",
                         f"How <b>{h(rec['name'])}</b> performed in the Professional Services directory last month:"
                         f'<table role="presentation" style="margin:12px 0">{rows}</table>{reads}<br><br>{tail}'):
            await db.directory_listings.update_one({"listing_id": rec["listing_id"]}, {"$set": {"report_sent_for": month}})
            sent += 1
    return sent


@api_router.post("/cron/directory-monthly")
async def cron_directory_monthly(request: Request):
    # Cron endpoints must ack 2xx immediately; enqueue/background the actual work.
    _check_cron(request)
    asyncio.create_task(send_monthly_reports())
    return {"accepted": True}
