"""Single list of every service Wall Street Terminal sells, with one picker: buy if priced, otherwise request a quote."""
import uuid
from datetime import datetime, timezone
from typing import Optional

from fastapi import HTTPException, Request
from pydantic import BaseModel, Field

from server import api_router, db, PLANS
from services import _alert_owner, _throttle, _packages, EMAIL_RE
from seeker import SEEKER_PLANS, roadshow_settings
from crypto import PROMO_PLANS
from matchmaking import SPOTLIGHT_PLANS
import directory
import institute

GROUPS = ["Business & Government", "Capital & Matchmaking", "Advertising & Promotion", "Membership", "Education — Wall Street Terminal Institute"]


def _usd(n: float) -> str:
    return f"${n:,.2f}".replace(".00", "")


async def catalog() -> list:
    items = []
    for p in await _packages():
        items.append({"id": f"agency_{p['package_id']}", "group": GROUPS[0], "name": f"AI Automation Agency · {p['name']}", "summary": p["summary"],
                      "price": _usd(p["price_usd"]) if p.get("price_usd") else None, "href": "/services/ai-agency#packages"})
    items += [
        {"id": "agency_custom", "group": GROUPS[0], "name": "AI Automation Agency · Custom project",
         "summary": "Chatbots, workflow automation, document processing, AI call centres, data & analytics or custom AI agents scoped to your organisation.", "price": None},
        {"id": "commodities_rfq", "group": GROUPS[0], "name": "International Commodity Brokerage",
         "summary": "Request a quote for energy, metals or agricultural commodities.", "price": None, "href": "/services/commodities"},
    ]
    for tier in ("seeker_1", "seeker_2"):
        m, y = SEEKER_PLANS[f"{tier}_monthly"], SEEKER_PLANS[f"{tier}_yearly"]
        items.append({"id": f"capital_{tier}", "group": GROUPS[1], "name": m["name"], "summary": "Matchmaking with vetted capital providers for your project, Deal Room tools and podcast exposure.",
                      "price": f"{_usd(m['amount'])}/mo or {_usd(y['amount'])}/yr", "href": "/match"})
    rs = await roadshow_settings()
    items.append({"id": "roadshow", "group": GROUPS[1], "name": "Road Show", "summary": rs["description"],
                  "price": _usd(rs["price_usd"]) if rs.get("price_usd") else None, "href": "/match" if rs.get("price_usd") else None})
    for k, p in directory.PLANS.items():
        items.append({"id": f"directory_{k}", "group": GROUPS[2], "name": f"Professional Services Directory · {p['name']}", "summary": "; ".join(p["perks"]),
                      "price": f"{_usd(p['amount'] / 100)} / {directory.TERM_DAYS} days", "href": "/services/directory#advertise"})
    items.append({"id": "spotlight", "group": GROUPS[2], "name": "Showcase Spotlight", "summary": "Pin your company card to the top of the Showcase for listeners.",
                  "price": " · ".join(f"{_usd(p['amount'] / 100)} for {p['days']} days" for p in SPOTLIGHT_PLANS.values()), "href": "/showcase"})
    items.append({"id": "crypto_promo", "group": GROUPS[2], "name": "Crypto Project Promotion", "summary": "Featured placement for your crypto project plus an AI-written press release.",
                  "price": " · ".join(f"{_usd(p['amount'] / 100)} for {p['label']}" for p in PROMO_PLANS.values()), "href": "/crypto"})
    for tier in ("insider", "inner_circle"):
        m, y = PLANS[f"{tier}_monthly"], PLANS[f"{tier}_yearly"]
        items.append({"id": f"member_{tier}", "group": GROUPS[3], "name": m["name"], "summary": "Members-only briefings, Vault deep dives and market tools.",
                      "price": f"{_usd(m['amount'])}/mo or {_usd(y['amount'])}/yr", "href": "/membership"})
    for c in await institute.courses():
        items.append({"id": f"wsti_{c['course_id']}", "group": GROUPS[4], "name": f"WSTI · {c['title']}", "summary": c["summary"],
                      "price": _usd(c["price_usd"]) if c.get("price_usd") else None, "href": f"/institute/course/{c['course_id']}" if c.get("price_usd") else None})
    for i in items:
        i["action"] = "buy" if i.get("price") and i.get("href") else "quote"
    return items


@api_router.get("/catalog")
async def get_catalog():
    return {"groups": GROUPS, "items": await catalog()}


class Enquiry(BaseModel):
    service_id: str = Field(max_length=60)
    name: str = Field(min_length=2, max_length=100)
    email: str = Field(pattern=EMAIL_RE, max_length=120)
    company: str = Field("", max_length=120)
    phone: str = Field("", max_length=40)
    message: str = Field(min_length=10, max_length=3000)
    website: Optional[str] = Field("", max_length=0)


@api_router.post("/catalog/enquiry")
async def catalog_enquiry(req: Enquiry, request: Request):
    item = next((i for i in await catalog() if i["id"] == req.service_id), None)
    if not item:
        raise HTTPException(404, "Unknown service")
    await _throttle(request, "catalog_enquiry")
    eid = f"enq_{uuid.uuid4().hex[:10]}"
    await db.catalog_enquiries.insert_one({"enquiry_id": eid, **req.model_dump(exclude={"website"}), "service_name": item["name"],
                                           "status": "new", "created_at": datetime.now(timezone.utc).isoformat()})
    import team_sheet
    team_sheet.quote_request("All Services", item["name"], req.name, req.company, req.email, req.phone, req.message)
    await _alert_owner(f"Quote request — {item['name']}", {"Service": item["name"], "Name": req.name, "Email": req.email, "Company": req.company or "—",
                                                           "Phone": req.phone or "—", "Message": req.message})
    return {"ok": True, "enquiry_id": eid}
