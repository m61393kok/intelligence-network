import asyncio
import logging
import os
import uuid
from datetime import datetime, timezone
from html import escape as h
from typing import List, Literal, Optional

import stripe
from fastapi import Depends, HTTPException, Request
from pydantic import BaseModel, Field

import mailer
from server import api_router, db, User, require_auth, require_admin, get_current_user, public_base

logger = logging.getLogger(__name__)
EMAIL_RE = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"

AGENCY_SERVICES = ["AI chatbots & assistants", "Workflow automation", "Document processing", "AI call centres", "Data & analytics", "Custom AI agents"]
DEFAULT_PACKAGES = [
    {"package_id": "starter", "name": "AI Readiness Audit", "summary": "Map your processes, find the highest-return automations and get a costed roadmap.", "price_usd": 2500},
    {"package_id": "launch", "name": "Chatbot Launch", "summary": "A branded AI assistant trained on your documents, deployed to your website or WhatsApp.", "price_usd": 7500},
    {"package_id": "scale", "name": "Automation Sprint", "summary": "Two automated workflows (e.g. document intake, approvals, call handling) built and handed over.", "price_usd": 15000},
]
COMMODITIES = {
    "Energy": ["Crude oil (Brent)", "Crude oil (WTI)", "Diesel / Gasoil", "Jet fuel", "LNG", "LPG", "Coal", "Fuel oil"],
    "Metals": ["Gold", "Silver", "Copper", "Aluminium", "Iron ore", "Steel", "Cobalt", "Lithium", "Nickel", "Zinc"],
    "Agriculture": ["Cocoa", "Coffee", "Wheat", "Corn", "Soybeans", "Sugar", "Rice", "Palm oil", "Cotton", "Cashew", "Fertiliser (urea)"],
}
ALL_COMMODITIES = [c for v in COMMODITIES.values() for c in v]
INCOTERMS = ["EXW", "FCA", "FOB", "CFR", "CIF", "CIP", "DAP", "DDP"]


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


async def _alert_owner(subject: str, rows: dict):
    owner = (os.environ.get("ADMIN_EMAILS", "").split(",")[0] or "").strip()
    if not owner:
        return
    body = "".join(f'<tr><td style="padding:4px 12px 4px 0;color:#888;font-size:12px">{h(k)}</td><td style="padding:4px 0;color:#111;font-size:13px">{h(str(v))}</td></tr>'
                   for k, v in rows.items() if v not in (None, "", []))
    try:
        await mailer.send_email(to=owner, subject=subject[:150], html=f'<div style="font-family:Arial;padding:20px"><h3>{h(subject)}</h3><table>{body}</table></div>',
                                reply_to=rows.get("Email"))
    except Exception as e:
        logger.warning(f"Owner alert failed: {e}")


async def _throttle(request: Request, kind: str):
    # The ingress appends the real client address as the last hop; earlier entries are client-controlled.
    ip = (request.headers.get("x-forwarded-for") or (request.client.host if request.client else "")).split(",")[-1].strip()
    now = datetime.now(timezone.utc)
    since = datetime.fromtimestamp(now.timestamp() - 3600, timezone.utc)
    if await db.lead_throttle.count_documents({"ip": ip, "kind": kind, "at_dt": {"$gte": since}}) >= 5:
        raise HTTPException(429, "Too many requests — please try again in an hour")
    await db.lead_throttle.insert_one({"ip": ip, "kind": kind, "at_dt": now})


@api_router.on_event("startup")
async def lead_indexes():
    await db.lead_throttle.create_index("at_dt", expireAfterSeconds=7200)


# ---------------- AI Automation Agency ----------------
async def _packages() -> list:
    doc = await db.app_settings.find_one({"key": "agency_packages"}, {"_id": 0})
    return (doc or {}).get("packages") or DEFAULT_PACKAGES


@api_router.get("/agency")
async def agency_info():
    return {"services": AGENCY_SERVICES, "packages": await _packages(),
            "delivers": "Chatbots, workflow automation, document processing and AI call centres for businesses and government agencies."}


class CaseStudy(BaseModel):
    title: str = Field(..., min_length=3, max_length=120)
    client: str = Field(..., min_length=2, max_length=120)
    sector: Literal["Government", "Business", "Non-profit"]
    challenge: str = Field(..., min_length=10, max_length=800)
    solution: str = Field(..., min_length=10, max_length=800)
    results: List[str] = Field(..., min_length=1, max_length=5)
    year: int = Field(..., ge=2000, le=2100)


@api_router.get("/agency/case-studies")
async def case_studies():
    return {"items": await db.agency_case_studies.find({"published": True}, {"_id": 0}).sort("year", -1).to_list(30)}


@api_router.post("/agency/admin/case-studies")
async def add_case_study(req: CaseStudy, user: User = Depends(require_admin)):
    doc = {"case_id": f"cs_{uuid.uuid4().hex[:8]}", **req.model_dump(), "results": [r[:200] for r in req.results if r.strip()],
           "published": True, "created_by": user.email, "created_at": _now()}
    await db.agency_case_studies.insert_one(dict(doc))
    return doc


@api_router.delete("/agency/admin/case-studies/{case_id}")
async def remove_case_study(case_id: str, user: User = Depends(require_admin)):
    await db.agency_case_studies.update_one({"case_id": case_id}, {"$set": {"published": False, "removed_by": user.email}})
    return {"ok": True}


class Package(BaseModel):
    package_id: str = Field(..., pattern=r"^[a-z0-9-]{2,30}$")
    name: str = Field(..., min_length=2, max_length=60)
    summary: str = Field(..., min_length=10, max_length=300)
    price_usd: Optional[float] = Field(None, ge=1, le=1_000_000)


class PackagesReq(BaseModel):
    packages: List[Package] = Field(..., min_length=1, max_length=8)


@api_router.put("/agency/admin/packages")
async def set_packages(req: PackagesReq, user: User = Depends(require_admin)):
    pk = [p.model_dump() for p in req.packages]
    if len({p["package_id"] for p in pk}) != len(pk):
        raise HTTPException(400, "Package IDs must be unique")
    await db.app_settings.update_one({"key": "agency_packages"}, {"$set": {"key": "agency_packages", "packages": pk, "updated_by": user.email}}, upsert=True)
    return {"packages": pk}


class Enquiry(BaseModel):
    name: str = Field(..., min_length=2, max_length=80)
    organisation: str = Field(..., min_length=2, max_length=120)
    org_type: Literal["business", "government"]
    email: str = Field(..., pattern=EMAIL_RE, max_length=120)
    phone: str = Field("", max_length=40)
    services: List[Literal[tuple(AGENCY_SERVICES)]] = Field(default_factory=list, max_length=6)
    budget: str = Field("", max_length=40)
    message: str = Field(..., min_length=20, max_length=3000)
    website: str = Field("", max_length=0)


@api_router.post("/agency/enquiry")
async def agency_enquiry(req: Enquiry, request: Request):
    await _throttle(request, "agency")
    viewer = await get_current_user(request)
    doc = {"enquiry_id": f"ae_{uuid.uuid4().hex[:10]}", **req.model_dump(exclude={"website"}), "user_id": viewer.user_id if viewer else None,
           "status": "new", "created_at": _now()}
    await db.agency_enquiries.insert_one(dict(doc))
    import team_sheet
    team_sheet.quote_request("AI Automation Agency", ", ".join(req.services) or "Enquiry", req.name, f"{req.organisation} ({req.org_type})", req.email, req.phone,
                             f"Budget: {req.budget}\n{req.message}")
    asyncio.create_task(_alert_owner(f"AI Agency enquiry — {req.organisation} ({req.org_type})", {
        "Name": req.name, "Organisation": req.organisation, "Type": req.org_type, "Email": req.email, "Phone": req.phone,
        "Services": ", ".join(req.services), "Budget": req.budget, "Message": req.message}))
    return {"ok": True, "enquiry_id": doc["enquiry_id"]}


class PackageCheckout(BaseModel):
    package_id: str
    organisation: str = Field(..., min_length=2, max_length=120)
    origin_url: str


@api_router.post("/agency/checkout")
async def agency_checkout(req: PackageCheckout, request: Request, user: User = Depends(require_auth)):
    base = public_base(request)
    pkg = next((p for p in await _packages() if p["package_id"] == req.package_id), None)
    if not pkg:
        raise HTTPException(404, "Package not found")
    if not pkg.get("price_usd"):
        raise HTTPException(400, "This package isn't available to buy online yet — send an enquiry instead")
    order_id = f"ao_{uuid.uuid4().hex[:10]}"
    cents = int(round(pkg["price_usd"] * 100))
    s = await asyncio.to_thread(lambda: stripe.checkout.Session.create(
        mode="payment", customer_email=user.email,
        line_items=[{"price_data": {"currency": "usd", "unit_amount": cents, "product_data": {"name": f"AI Automation Agency · {pkg['name']}"}}, "quantity": 1}],
        success_url=f"{base}/services/ai-agency?order_session={{CHECKOUT_SESSION_ID}}", cancel_url=f"{base}/services/ai-agency",
        metadata={"kind": "agency_package", "order_id": order_id, "user_id": user.user_id}))
    await db.agency_orders.insert_one({"order_id": order_id, "session_id": s.id, "user_id": user.user_id, "email": user.email, "organisation": req.organisation,
                                       "package_id": pkg["package_id"], "package": pkg["name"], "amount": cents / 100, "status": "pending_payment", "created_at": _now()})
    return {"checkout_url": s.url}


async def confirm_agency_order(session_id: str) -> Optional[dict]:
    s = await asyncio.to_thread(stripe.checkout.Session.retrieve, session_id)
    if s.payment_status != "paid":
        return None
    rec = await db.agency_orders.find_one_and_update({"session_id": session_id, "status": "pending_payment"},
                                                     {"$set": {"status": "paid", "paid_at": _now()}})
    if rec:
        asyncio.create_task(_alert_owner(f"AI Agency package paid — {rec['package']} by {rec['organisation']}",
                                         {"Package": rec["package"], "Amount": f"${rec['amount']:,.2f}", "Organisation": rec["organisation"], "Email": rec["email"]}))
    return await db.agency_orders.find_one({"session_id": session_id}, {"_id": 0})


@api_router.get("/agency/orders/status/{session_id}")
async def agency_order_status(session_id: str, user: User = Depends(require_auth)):
    if not await db.agency_orders.find_one({"session_id": session_id, "user_id": user.user_id}):
        raise HTTPException(404, "Order not found")
    o = await confirm_agency_order(session_id)
    return {"status": (o or {}).get("status", "pending_payment")}


@api_router.get("/agency/admin")
async def agency_admin(user: User = Depends(require_admin)):
    return {"enquiries": await db.agency_enquiries.find({}, {"_id": 0}).sort("created_at", -1).to_list(200),
            "orders": await db.agency_orders.find({"status": {"$ne": "pending_payment"}}, {"_id": 0, "session_id": 0}).sort("created_at", -1).to_list(200)}


# ---------------- Commodity brokerage RFQ desk ----------------
@api_router.get("/commodities")
async def commodities_info():
    return {"groups": COMMODITIES, "incoterms": INCOTERMS,
            "note": "Wall Street Terminal introduces verified counterparties; contracts, inspection and payment terms are agreed directly between them."}


class RFQ(BaseModel):
    side: Literal["buy", "sell"]
    commodity: Literal[tuple(ALL_COMMODITIES)]
    quantity: float = Field(..., gt=0, le=1e12)
    unit: Literal["MT", "barrels", "troy oz", "kg", "MMBtu", "cargo"]
    specification: str = Field("", max_length=500)
    incoterm: Literal[tuple(INCOTERMS)]
    location: str = Field(..., min_length=2, max_length=120)
    delivery_window: str = Field(..., min_length=2, max_length=80)
    target_price: str = Field("", max_length=60)
    company: str = Field(..., min_length=2, max_length=120)
    contact_name: str = Field(..., min_length=2, max_length=80)
    email: str = Field(..., pattern=EMAIL_RE, max_length=120)
    phone: str = Field("", max_length=40)
    country: str = Field(..., min_length=2, max_length=60)
    notes: str = Field("", max_length=2000)
    website: str = Field("", max_length=0)


@api_router.post("/commodities/rfq")
async def submit_rfq(req: RFQ, request: Request):
    await _throttle(request, "rfq")
    viewer = await get_current_user(request)
    doc = {"rfq_id": f"rfq_{uuid.uuid4().hex[:10]}", **req.model_dump(exclude={"website"}), "user_id": viewer.user_id if viewer else None,
           "status": "new", "created_at": _now()}
    await db.commodity_rfqs.insert_one(dict(doc))
    import team_sheet
    team_sheet.quote_request("Commodity RFQ", f"{req.side.upper()} {req.quantity:g} {req.unit} {req.commodity}", req.contact_name, f"{req.company} ({req.country})",
                             req.email, req.phone, f"{req.specification} · {req.incoterm} {req.location} · {req.delivery_window} · target {req.target_price}\n{req.notes}")
    asyncio.create_task(_alert_owner(f"Commodity RFQ — {req.side.upper()} {req.quantity:g} {req.unit} {req.commodity}", {
        "Side": req.side, "Commodity": req.commodity, "Quantity": f"{req.quantity:g} {req.unit}", "Spec": req.specification,
        "Incoterm": f"{req.incoterm} {req.location}", "Window": req.delivery_window, "Target price": req.target_price,
        "Company": f"{req.company} ({req.country})", "Contact": req.contact_name, "Email": req.email, "Phone": req.phone, "Notes": req.notes}))
    return {"ok": True, "rfq_id": doc["rfq_id"]}


@api_router.get("/commodities/rfq/mine")
async def my_rfqs(user: User = Depends(require_auth)):
    return {"rfqs": await db.commodity_rfqs.find({"user_id": user.user_id}, {"_id": 0}).sort("created_at", -1).to_list(50)}


@api_router.get("/commodities/admin")
async def rfq_admin(user: User = Depends(require_admin)):
    return {"rfqs": await db.commodity_rfqs.find({}, {"_id": 0}).sort("created_at", -1).to_list(300)}


class StatusReq(BaseModel):
    status: Literal["new", "matching", "quoted", "closed"]


@api_router.post("/commodities/admin/{rfq_id}")
async def rfq_status(rfq_id: str, req: StatusReq, user: User = Depends(require_admin)):
    r = await db.commodity_rfqs.update_one({"rfq_id": rfq_id}, {"$set": {"status": req.status, "updated_at": _now()}})
    if not r.matched_count:
        raise HTTPException(404, "RFQ not found")
    return {"ok": True}


@api_router.post("/agency/admin/enquiries/{enquiry_id}")
async def enquiry_status(enquiry_id: str, req: StatusReq, user: User = Depends(require_admin)):
    r = await db.agency_enquiries.update_one({"enquiry_id": enquiry_id}, {"$set": {"status": req.status, "updated_at": _now()}})
    if not r.matched_count:
        raise HTTPException(404, "Enquiry not found")
    return {"ok": True}


# ---------------- Live commodity prices (front-month futures, delayed) ----------------
FUTURES = [("GC=F", "Gold", "USD / troy oz"), ("CL=F", "Crude oil (WTI)", "USD / barrel"), ("BZ=F", "Crude oil (Brent)", "USD / barrel"),
           ("HG=F", "Copper", "USD / lb"), ("CC=F", "Cocoa", "USD / metric ton"), ("KC=F", "Coffee (Arabica)", "US cents / lb")]


async def _future(client, sym: str) -> dict:
    r = await client.get(f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}", params={"range": "5d", "interval": "1d"})
    r.raise_for_status()
    m = r.json()["chart"]["result"][0]["meta"]
    px, prev = m.get("regularMarketPrice"), m.get("chartPreviousClose") or m.get("previousClose")
    return {"price": px, "prev_close": prev, "change_pct": round((px / prev - 1) * 100, 2) if px and prev else None,
            "as_of": datetime.fromtimestamp(m["regularMarketTime"], timezone.utc).isoformat() if m.get("regularMarketTime") else None,
            "exchange": m.get("fullExchangeName")}


@api_router.get("/commodities/prices")
async def commodity_prices():
    import httpx
    import markets

    async def load():
        async with httpx.AsyncClient(timeout=15, headers={"User-Agent": "Mozilla/5.0"}) as c:
            res = await asyncio.gather(*[_future(c, s) for s, _, _ in FUTURES], return_exceptions=True)
        out = []
        for (sym, name, unit), r in zip(FUTURES, res):
            if isinstance(r, Exception):
                out.append({"symbol": sym, "name": name, "unit": unit, "price": None, "status": "Unavailable"})
                continue
            age = (datetime.now(timezone.utc) - datetime.fromisoformat(r["as_of"])).total_seconds() if r["as_of"] else 1e9
            out.append({"symbol": sym, "name": name, "unit": unit, **r, "status": "Delayed" if age < 6 * 3600 else ("End of Day" if age < 4 * 86400 else "Stale")})
        return out
    try:
        items = await markets.cached("commodity-futures", 120, load)
    except Exception as e:
        logger.warning(f"Commodity prices failed: {e}")
        items = []
    return {"items": items, "source": "Front-month futures via Yahoo Finance (delayed, indicative — not a dealing price)"}
