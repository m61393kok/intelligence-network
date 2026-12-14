import asyncio
import logging
import uuid
from datetime import datetime, timezone
from typing import Literal, Optional

import stripe
from fastapi import Depends, HTTPException
from pydantic import BaseModel, Field

from server import api_router, db, User, require_auth, require_admin, get_access

logger = logging.getLogger(__name__)

PROJECT_TIERS = {
    "seeker_1": {"label": "Projects $1,000,000 – $5,000,000", "min": 1_000_000, "max": 5_000_000},
    "seeker_2": {"label": "Projects $5,000,001 – $50,000,000", "min": 5_000_001, "max": 50_000_000},
}
SEEKER_PLANS = {
    "seeker_1_monthly": {"tier": "seeker_1", "name": "Capital Seeker · $1M–$5M", "interval": "month", "amount": 2500.0},
    "seeker_1_yearly": {"tier": "seeker_1", "name": "Capital Seeker · $1M–$5M", "interval": "year", "amount": 25000.0},
    "seeker_2_monthly": {"tier": "seeker_2", "name": "Capital Seeker · $5M–$50M", "interval": "month", "amount": 4500.0},
    "seeker_2_yearly": {"tier": "seeker_2", "name": "Capital Seeker · $5M–$50M", "interval": "year", "amount": 45000.0},
}
ROADSHOW_DEFAULT = {"price_usd": None, "description": "Investor meetings in the cities you choose, plus a series of featured "
                    "Wall Street Terminal episodes with Alex & Sophie spotlighting your raise."}
ACTIVE = {"active", "trialing"}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def tier_for_amount(amount: int) -> Optional[str]:
    return next((k for k, t in PROJECT_TIERS.items() if t["min"] <= amount <= t["max"]), None)


async def seeker_subscription(user: User) -> Optional[dict]:
    rec = await db.seeker_subscriptions.find_one({"user_id": user.user_id, "status": {"$in": list(ACTIVE)}}, {"_id": 0},
                                                 sort=[("updated_at", -1)])
    if not rec:
        return None
    try:
        sub = await asyncio.to_thread(stripe.Subscription.retrieve, rec["stripe_subscription_id"])
        key = sub["items"]["data"][0]["price"].get("lookup_key")
        upd = {"status": sub["status"], "cancel_at_period_end": bool(sub.get("cancel_at_period_end")), "updated_at": _now()}
        if key in SEEKER_PLANS:
            upd.update(lookup_key=key, tier=SEEKER_PLANS[key]["tier"])
        await db.seeker_subscriptions.update_one({"stripe_subscription_id": rec["stripe_subscription_id"]}, {"$set": upd})
        rec.update(upd)
    except stripe.error.StripeError as e:
        logger.warning(f"Seeker subscription sync failed: {e}")
    if rec["status"] not in ACTIVE:
        return None
    plan = SEEKER_PLANS.get(rec["lookup_key"], {})
    return {"tier": rec["tier"], "lookup_key": rec["lookup_key"], "plan_name": plan.get("name"), "interval": plan.get("interval"),
            "amount": plan.get("amount"), "status": rec["status"], "cancel_at_period_end": rec.get("cancel_at_period_end", False)}


async def company_access(user: User, profile: Optional[dict]) -> dict:
    """Companies need a Capital Seeker plan that covers their project range; others need a paying membership."""
    access = await get_access(user)
    if access["is_admin"]:
        return {"ok": True, "reason": None}
    if not profile or profile.get("role") != "company":
        return {"ok": access["has_vault_access"], "reason": None if access["has_vault_access"] else "membership"}
    sub = await seeker_subscription(user)
    need = profile.get("project_tier")
    if not sub:
        return {"ok": False, "reason": "seeker_required", "required_tier": need}
    if need and sub["tier"] != need:
        return {"ok": False, "reason": "seeker_upgrade", "required_tier": need, "current_tier": sub["tier"]}
    return {"ok": True, "reason": None}


@api_router.get("/seeker/plans")
async def seeker_plans():
    return {"tiers": PROJECT_TIERS, "plans": [{"lookup_key": k, **v} for k, v in SEEKER_PLANS.items()]}


@api_router.get("/seeker/me")
async def seeker_me(user: User = Depends(require_auth)):
    profile = await db.match_profiles.find_one({"user_id": user.user_id}, {"_id": 0, "role": 1, "project_tier": 1})
    return {"subscription": await seeker_subscription(user), "access": await company_access(user, profile),
            "project_tier": (profile or {}).get("project_tier")}


class SeekerCheckout(BaseModel):
    lookup_key: Literal[tuple(SEEKER_PLANS)]
    origin_url: str


@api_router.post("/seeker/checkout")
async def seeker_checkout(req: SeekerCheckout, user: User = Depends(require_auth)):
    profile = await db.match_profiles.find_one({"user_id": user.user_id}, {"_id": 0})
    if not profile or profile.get("role") != "company":
        raise HTTPException(400, "Create a company profile and pick your project range first")
    plan = SEEKER_PLANS[req.lookup_key]
    if profile.get("project_tier") != plan["tier"]:
        raise HTTPException(400, f"Your profile's project range needs the {PROJECT_TIERS[profile['project_tier']]['label']} plan"
                            if profile.get("project_tier") else "Pick your project range on your profile first")
    price = (await asyncio.to_thread(lambda: stripe.Price.list(lookup_keys=[req.lookup_key], active=True, limit=1))).data
    if not price:
        raise HTTPException(503, "This plan isn't available yet — please try again shortly")
    current = await seeker_subscription(user)
    if current:
        if current["lookup_key"] == req.lookup_key:
            raise HTTPException(409, "You're already on this plan")
        sub = await asyncio.to_thread(stripe.Subscription.retrieve, (await db.seeker_subscriptions.find_one(
            {"user_id": user.user_id, "status": {"$in": list(ACTIVE)}}, sort=[("updated_at", -1)]))["stripe_subscription_id"])
        await asyncio.to_thread(lambda: stripe.Subscription.modify(
            sub.id, items=[{"id": sub["items"]["data"][0].id, "price": price[0].id}], proration_behavior="create_prorations",
            cancel_at_period_end=False))
        await db.seeker_subscriptions.update_one({"stripe_subscription_id": sub.id},
                                                 {"$set": {"lookup_key": req.lookup_key, "tier": plan["tier"], "updated_at": _now()}})
        return {"switched": True, "plan_name": plan["name"]}
    for t in await db.seeker_checkouts.find({"user_id": user.user_id, "status": "open"}, {"_id": 0}).to_list(10):
        try:
            await asyncio.to_thread(stripe.checkout.Session.expire, t["session_id"])
        except stripe.error.StripeError:
            pass
        await db.seeker_checkouts.update_one({"session_id": t["session_id"]}, {"$set": {"status": "expired"}})
    session = await asyncio.to_thread(lambda: stripe.checkout.Session.create(
        mode="subscription", line_items=[{"price": price[0].id, "quantity": 1}], customer_email=user.email,
        success_url=f"{req.origin_url}/match?seeker_session={{CHECKOUT_SESSION_ID}}", cancel_url=f"{req.origin_url}/match",
        metadata={"kind": "seeker", "user_id": user.user_id, "lookup_key": req.lookup_key},
        subscription_data={"metadata": {"kind": "seeker", "user_id": user.user_id}}))
    await db.seeker_checkouts.insert_one({"session_id": session.id, "user_id": user.user_id, "lookup_key": req.lookup_key,
                                          "status": "open", "created_at": _now()})
    return {"checkout_url": session.url}


async def activate_seeker(session_id: str) -> bool:
    s = await asyncio.to_thread(stripe.checkout.Session.retrieve, session_id)
    if s.status != "complete" or s.payment_status not in ("paid", "no_payment_required") or (s.metadata or {}).get("kind") != "seeker":
        return False
    rec = await db.seeker_checkouts.find_one_and_update({"session_id": session_id}, {"$set": {"status": "complete"}})
    if not rec:
        return False
    key = s.metadata["lookup_key"]
    await db.seeker_subscriptions.update_one(
        {"stripe_subscription_id": s.subscription},
        {"$setOnInsert": {"created_at": _now()}, "$set": {"user_id": rec["user_id"], "lookup_key": key, "tier": SEEKER_PLANS[key]["tier"],
                                                          "status": "active", "stripe_customer_id": s.customer, "updated_at": _now()}},
        upsert=True)
    import vault
    asyncio.create_task(vault.research_for_company(rec["user_id"]))
    return True


@api_router.get("/seeker/status/{session_id}")
async def seeker_status(session_id: str, user: User = Depends(require_auth)):
    if not await db.seeker_checkouts.find_one({"session_id": session_id, "user_id": user.user_id}):
        raise HTTPException(404, "Checkout not found")
    return {"active": await activate_seeker(session_id) or bool(await seeker_subscription(user))}


async def sync_seeker_subscription(obj: dict) -> None:
    upd = {"status": obj["status"], "cancel_at_period_end": bool(obj.get("cancel_at_period_end")), "updated_at": _now()}
    key = obj["items"]["data"][0]["price"].get("lookup_key")
    if key in SEEKER_PLANS:
        upd.update(lookup_key=key, tier=SEEKER_PLANS[key]["tier"])
    await db.seeker_subscriptions.update_one({"stripe_subscription_id": obj["id"]}, {"$set": upd})


class PortalReq(BaseModel):
    origin_url: str


@api_router.post("/seeker/portal")
async def seeker_portal(req: PortalReq, user: User = Depends(require_auth)):
    rec = await db.seeker_subscriptions.find_one({"user_id": user.user_id, "stripe_customer_id": {"$exists": True}}, sort=[("updated_at", -1)])
    if not rec:
        raise HTTPException(404, "No Capital Seeker billing found")
    s = await asyncio.to_thread(stripe.billing_portal.Session.create, customer=rec["stripe_customer_id"], return_url=f"{req.origin_url}/match")
    return {"url": s.url}


# ---------------- Road Show ----------------
async def roadshow_settings() -> dict:
    doc = await db.app_settings.find_one({"key": "roadshow"}, {"_id": 0, "key": 0})
    return {**ROADSHOW_DEFAULT, **(doc or {})}


@api_router.get("/roadshow")
async def roadshow_info():
    return await roadshow_settings()


class RoadshowSettings(BaseModel):
    price_usd: Optional[float] = Field(None, ge=1, le=1_000_000)
    description: str = Field(..., min_length=10, max_length=600)


@api_router.put("/roadshow/admin/settings")
async def set_roadshow(req: RoadshowSettings, user: User = Depends(require_admin)):
    await db.app_settings.update_one({"key": "roadshow"}, {"$set": {**req.model_dump(), "updated_at": _now(), "updated_by": user.email}}, upsert=True)
    return await roadshow_settings()


class RoadshowBooking(BaseModel):
    cities: str = Field(..., min_length=2, max_length=300)
    preferred_start: str = Field(..., pattern=r"^\d{4}-\d{2}-\d{2}$")
    notes: str = Field("", max_length=1000)
    origin_url: str


@api_router.post("/roadshow/checkout")
async def roadshow_checkout(req: RoadshowBooking, user: User = Depends(require_auth)):
    profile = await db.match_profiles.find_one({"user_id": user.user_id}, {"_id": 0})
    if not (await company_access(user, profile))["ok"] or not profile or profile.get("role") != "company":
        raise HTTPException(403, "Road Shows are for companies with an active Capital Seeker plan")
    if req.preferred_start <= datetime.now(timezone.utc).date().isoformat():
        raise HTTPException(400, "Pick a start date in the future")
    cfg = await roadshow_settings()
    if not cfg.get("price_usd"):
        raise HTTPException(503, "Road Show booking opens once pricing is published")
    booking_id = f"rs_{uuid.uuid4().hex[:12]}"
    cents = int(round(cfg["price_usd"] * 100))
    session = await asyncio.to_thread(lambda: stripe.checkout.Session.create(
        mode="payment", customer_email=user.email,
        line_items=[{"price_data": {"currency": "usd", "unit_amount": cents, "product_data": {"name": "Wall Street Terminal Road Show"}}, "quantity": 1}],
        success_url=f"{req.origin_url}/match?roadshow_session={{CHECKOUT_SESSION_ID}}", cancel_url=f"{req.origin_url}/match",
        metadata={"kind": "roadshow", "booking_id": booking_id, "user_id": user.user_id}))
    await db.roadshow_bookings.insert_one({"booking_id": booking_id, "session_id": session.id, "user_id": user.user_id, "email": user.email,
                                           "profile_id": profile["profile_id"], "company": profile["name"], "cities": req.cities,
                                           "preferred_start": req.preferred_start, "notes": req.notes, "amount": cents / 100,
                                           "status": "pending_payment", "created_at": _now()})
    return {"checkout_url": session.url}


async def confirm_roadshow(session_id: str) -> Optional[dict]:
    s = await asyncio.to_thread(stripe.checkout.Session.retrieve, session_id)
    if s.payment_status != "paid":
        return None
    await db.roadshow_bookings.update_one({"session_id": session_id, "status": "pending_payment"},
                                          {"$set": {"status": "paid", "paid_at": _now(), "payment_intent": s.payment_intent}})
    return await db.roadshow_bookings.find_one({"session_id": session_id}, {"_id": 0})


@api_router.get("/roadshow/status/{session_id}")
async def roadshow_status(session_id: str, user: User = Depends(require_auth)):
    if not await db.roadshow_bookings.find_one({"session_id": session_id, "user_id": user.user_id}):
        raise HTTPException(404, "Booking not found")
    b = await confirm_roadshow(session_id)
    return {"status": (b or {}).get("status", "pending_payment")}


@api_router.get("/roadshow/mine")
async def my_roadshows(user: User = Depends(require_auth)):
    return {"bookings": await db.roadshow_bookings.find({"user_id": user.user_id, "status": {"$ne": "pending_payment"}},
                                                        {"_id": 0, "session_id": 0, "payment_intent": 0}).sort("created_at", -1).to_list(20)}


@api_router.get("/roadshow/admin/bookings")
async def admin_roadshows(user: User = Depends(require_admin)):
    return {"bookings": await db.roadshow_bookings.find({"status": {"$ne": "pending_payment"}}, {"_id": 0, "session_id": 0})
            .sort("created_at", -1).to_list(200)}


class RoadshowUpdate(BaseModel):
    status: Literal["paid", "scheduled", "completed", "canceled"]
    schedule_note: str = Field("", max_length=600)


@api_router.post("/roadshow/admin/bookings/{booking_id}")
async def update_roadshow(booking_id: str, req: RoadshowUpdate, user: User = Depends(require_admin)):
    r = await db.roadshow_bookings.update_one({"booking_id": booking_id, "status": {"$ne": "pending_payment"}},
                                              {"$set": {**req.model_dump(), "updated_at": _now()}})
    if not r.matched_count:
        raise HTTPException(404, "Booking not found")
    return {"ok": True}
