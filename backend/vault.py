import asyncio
import json
import logging
import os
import re
import uuid
from datetime import datetime, timedelta, timezone
from typing import List, Literal, Optional
from urllib.parse import urlparse

import httpx
from fastapi import BackgroundTasks, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from server import api_router, db, User, require_admin, _parse_llm_json
from matchmaking import SECTORS, STAGES, _member, _my_profile

logger = logging.getLogger(__name__)

CATEGORIES = ["Venture Capital", "Angel Investor", "Angel Network", "Private Equity", "Hedge Fund", "Family Office",
              "Lender", "Debt Fund", "Fund of Funds", "Corporate VC", "Accelerator", "Sovereign Fund", "Impact Fund"]
CONTINENTS = ["Africa", "Asia", "Europe", "North America", "South America", "Oceania", "Middle East"]
REGION_TO_CONTINENT = {"Northeast": "North America", "Southeast": "North America", "Midwest": "North America",
                       "Southwest": "North America", "West": "North America"}
CONTACT_FIELDS = ("email", "phone", "contact_page", "person_name", "person_title", "linkedin")
_job_lock = asyncio.Lock()
_tasks: set = set()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _domain(url: Optional[str]) -> Optional[str]:
    if not url:
        return None
    host = urlparse(url if "://" in url else f"https://{url}").hostname or ""
    return host.lower().removeprefix("www.") or None


# ---------------- AI research ----------------
class ResearchRequest(BaseModel):
    category: Literal[tuple(CATEGORIES)]
    industry: Literal[tuple(SECTORS)]
    continent: Optional[Literal[tuple(CONTINENTS)]] = None
    country: Optional[str] = Field(None, max_length=60)
    city: Optional[str] = Field(None, max_length=60)
    amount_usd: Optional[int] = Field(None, ge=0, le=10_000_000_000)
    count: int = Field(5, ge=1, le=10)


SYSTEM = ("You are a meticulous capital-markets researcher for WALL STREET TERMINAL. You find REAL, currently active capital "
          "providers using web search and by reading their official websites. Accuracy beats quantity: never guess, never "
          "construct email addresses from patterns, and never invent people, numbers or URLs. Only include business contact "
          "details that are publicly published by the firm itself (its website, official press page or official LinkedIn page). "
          "For every contact detail give the exact URL where you saw it. If a detail is not published, use null. Exclude firms "
          "that appear closed, inactive or not investing. Return ONLY a JSON array.")


def _research_prompt(r: ResearchRequest, exclude: List[str]) -> str:
    geo = ", ".join(x for x in (r.city, r.country, r.continent) if x) or "anywhere"
    amt = f" that can fund about ${r.amount_usd:,} (deal or check size range covers it)" if r.amount_usd else ""
    return (f"Find up to {r.count} real, currently active {r.category} capital providers investing in {r.industry}, located in or "
            f"actively investing in {geo}{amt}.\n"
            f"Skip these websites (already in our vault): {', '.join(exclude[:60]) or 'none'}.\n"
            "For each, return an object with keys: name, category (one of " + json.dumps(CATEGORIES) + "), website, description "
            "(1-2 factual sentences), industries (subset of " + json.dumps(SECTORS) + "), stages (subset of " + json.dumps(STAGES) + "), "
            "check_min_usd, check_max_usd (integers or null when not published), hq_city, hq_country, continents (subset of "
            + json.dumps(CONTINENTS) + "), countries (list of country names they invest in), cities (list), "
            "contact: {email, email_source, phone, phone_source, contact_page, person_name, person_title, person_source, linkedin}, "
            "sources (list of URLs you used). Return ONLY the JSON array.")


async def _run_llm(prompt: str, system: str = SYSTEM, searches: int = 8) -> str:
    from emergentintegrations.llm.chat import LlmChat, UserMessage, TextDelta, StreamDone
    chat = LlmChat(api_key=os.environ["EMERGENT_LLM_KEY"], session_id=str(uuid.uuid4()), system_message=system) \
        .with_model("anthropic", "claude-sonnet-5-5") \
        .with_tools([{"type": "web_search_20250305", "name": "web_search", "max_uses": searches},
                     {"type": "web_fetch_20250910", "name": "web_fetch", "max_uses": 10}])
    out = ""
    async for ev in chat.stream_message(UserMessage(text=prompt)):
        if isinstance(ev, TextDelta):
            out += ev.content
        elif isinstance(ev, StreamDone):
            break
    return out


def _parse_array(text: str) -> list:
    m = re.search(r"\[[\s\S]*\]", text)
    if not m:
        return []
    try:
        data = json.loads(m.group(0))
    except json.JSONDecodeError:
        data = _parse_llm_json(m.group(0))
    return [d for d in data if isinstance(d, dict) and d.get("name") and d.get("website")]


async def _page_text(client: httpx.AsyncClient, url: Optional[str], cache: dict) -> Optional[str]:
    if not url or not url.startswith("http"):
        return None
    if url not in cache:
        try:
            r = await client.get(url, follow_redirects=True, timeout=12)
            cache[url] = r.text.lower() if r.status_code < 400 else None
        except httpx.HTTPError:
            cache[url] = None
    return cache[url]


async def _verify(raw: dict) -> dict:
    """Re-check the AI's claims against the live source pages; unverifiable details are flagged, not trusted."""
    c = raw.get("contact") or {}
    cache: dict = {}
    headers = {"User-Agent": "Mozilla/5.0 (WallStreetTerminal vault verifier)"}
    async with httpx.AsyncClient(headers=headers) as client:
        site = await _page_text(client, raw.get("website"), cache)
        checks = {"website": "verified" if site is not None else "unreachable"}
        contact = {}
        for field, src_key in (("email", "email_source"), ("phone", "phone_source"), ("person_name", "person_source")):
            val = (c.get(field) or "").strip()
            if not val:
                continue
            src = c.get(src_key) or c.get("contact_page") or raw.get("website")
            page = await _page_text(client, src, cache)
            needle = re.sub(r"\D", "", val)[-7:] if field == "phone" else val.lower()
            hay = re.sub(r"\D", "", page) if (page and field == "phone") else page
            checks[field] = "verified" if hay and needle and needle in hay else "unverified"
            contact[field] = {"value": val[:120], "source": src}
        for field in ("contact_page", "linkedin", "person_title"):
            if c.get(field):
                contact[field] = {"value": str(c[field])[:300], "source": c.get("person_source") if field == "person_title" else c[field]}
        if contact.get("email") and _domain(raw["website"]) and not contact["email"]["value"].lower().endswith(_domain(raw["website"]) or ""):
            checks["email_domain"] = "differs from website"
    return {"contact": contact, "checks": checks}


def _clean(raw: dict) -> dict:
    ints = lambda v: int(v) if isinstance(v, (int, float)) and v >= 0 else None
    return {
        "name": str(raw["name"])[:120], "category": raw.get("category") if raw.get("category") in CATEGORIES else None,
        "website": str(raw["website"])[:300], "domain": _domain(raw["website"]), "description": str(raw.get("description") or "")[:600],
        "industries": [s for s in raw.get("industries") or [] if s in SECTORS], "stages": [s for s in raw.get("stages") or [] if s in STAGES],
        "check_min_usd": ints(raw.get("check_min_usd")), "check_max_usd": ints(raw.get("check_max_usd")),
        "hq_city": (raw.get("hq_city") or None), "hq_country": (raw.get("hq_country") or None),
        "continents": [s for s in raw.get("continents") or [] if s in CONTINENTS],
        "countries": [str(s)[:60] for s in raw.get("countries") or []][:40], "cities": [str(s)[:60] for s in raw.get("cities") or []][:40],
        "sources": [str(s)[:300] for s in raw.get("sources") or [] if str(s).startswith("http")][:15],
    }


async def run_research(job_id: str):
    async with _job_lock:
        job = await db.vault_jobs.find_one({"job_id": job_id}, {"_id": 0})
        await db.vault_jobs.update_one({"job_id": job_id}, {"$set": {"status": "running", "started_at": _now()}})
        added, skipped = 0, 0
        try:
            req = ResearchRequest(**job["request"])
            exclude = [d["domain"] async for d in db.capital_providers.find({"domain": {"$ne": None}}, {"_id": 0, "domain": 1})]
            found = _parse_array(await _run_llm(_research_prompt(req, exclude)))
            for raw in found[:req.count]:
                doc = _clean(raw)
                if not doc["domain"] or await db.capital_providers.find_one({"domain": doc["domain"]}):
                    skipped += 1
                    continue
                v = await _verify(raw)
                if v["checks"]["website"] != "verified":
                    skipped += 1
                    continue
                doc.update(provider_id=f"cp_{uuid.uuid4().hex[:12]}", category=doc["category"] or req.category,
                           contact=v["contact"], checks=v["checks"], status="pending_review", origin="ai_research",
                           job_id=job_id, created_at=_now(), last_verified_at=_now())
                try:
                    await db.capital_providers.insert_one(doc)
                    added += 1
                except Exception:
                    skipped += 1
            await db.vault_jobs.update_one({"job_id": job_id}, {"$set": {"status": "done", "added": added, "skipped": skipped, "finished_at": _now()}})
        except Exception as e:
            logger.error(f"Vault research {job_id} failed: {e}")
            await db.vault_jobs.update_one({"job_id": job_id}, {"$set": {"status": "failed", "error": str(e)[:300], "added": added, "finished_at": _now()}})


async def queue_research(req: ResearchRequest, by: str, background_tasks: Optional[BackgroundTasks] = None) -> str:
    job_id = f"vj_{uuid.uuid4().hex[:10]}"
    await db.vault_jobs.insert_one({"job_id": job_id, "request": req.model_dump(), "status": "queued", "requested_by": by, "created_at": _now()})
    if background_tasks:
        background_tasks.add_task(run_research, job_id)
    else:
        t = asyncio.create_task(run_research(job_id))
        _tasks.add(t)
        t.add_done_callback(_tasks.discard)
    return job_id


async def research_for_company(user_id: str):
    """When a Capital Seeker subscribes, queue AI research aimed at their industries and raise."""
    p = await db.match_profiles.find_one({"user_id": user_id, "role": "company"}, {"_id": 0})
    if not p:
        return
    recent = (datetime.now(timezone.utc) - timedelta(days=30)).isoformat()
    if await db.vault_jobs.find_one({"requested_by": f"auto:{user_id}", "created_at": {"$gte": recent}}):
        return
    continent = REGION_TO_CONTINENT.get(p.get("region"))
    for sector in (p.get("sectors") or [])[:2]:
        await queue_research(ResearchRequest(category="Venture Capital", industry=sector, continent=continent,
                                             amount_usd=p.get("amount_max") or None, count=5), by=f"auto:{user_id}")


# ---------------- Scheduled research ----------------
class ScheduleReq(ResearchRequest):
    frequency: Literal["weekly", "monthly"] = "weekly"
    weekday: int = Field(0, ge=0, le=6)


@api_router.get("/vault/admin/schedules")
async def list_schedules(user: User = Depends(require_admin)):
    return {"schedules": await db.vault_schedules.find({"active": True}, {"_id": 0}).sort("created_at", -1).to_list(100)}


@api_router.post("/vault/admin/schedules")
async def create_schedule(req: ScheduleReq, user: User = Depends(require_admin)):
    if await db.vault_schedules.count_documents({"active": True}) >= 30:
        raise HTTPException(400, "Up to 30 active schedules")
    doc = {"schedule_id": f"vs_{uuid.uuid4().hex[:10]}", **req.model_dump(), "active": True, "created_by": user.email,
           "created_at": _now(), "last_run_at": None}
    await db.vault_schedules.insert_one(dict(doc))
    return doc


@api_router.delete("/vault/admin/schedules/{schedule_id}")
async def stop_schedule(schedule_id: str, user: User = Depends(require_admin)):
    await db.vault_schedules.update_one({"schedule_id": schedule_id}, {"$set": {"active": False, "stopped_by": user.email}})
    return {"ok": True}


async def run_schedules(run_key: str):
    from server import _finish_run
    now = datetime.now(timezone.utc)
    queued = 0
    try:
        async for s in db.vault_schedules.find({"active": True}, {"_id": 0}):
            last = datetime.fromisoformat(s["last_run_at"]) if s.get("last_run_at") else None
            due = (s["frequency"] == "weekly" and now.weekday() == s["weekday"] and (not last or now - last > timedelta(days=6))) or \
                  (s["frequency"] == "monthly" and now.day == 1 and (not last or now - last > timedelta(days=25)))
            if not due:
                continue
            await db.vault_schedules.update_one({"schedule_id": s["schedule_id"]}, {"$set": {"last_run_at": now.isoformat()}})
            req = ResearchRequest(**{k: s[k] for k in ResearchRequest.model_fields if k in s})
            await queue_research(req, by=f"schedule:{s['schedule_id']}")
            queued += 1
        await _finish_run(run_key, "done", queued=queued)
    except Exception as e:
        await _finish_run(run_key, "failed", error=str(e)[:300])


@api_router.post("/cron/vault-schedules")
async def cron_vault_schedules(request: Request, background_tasks: BackgroundTasks):
    # Cron endpoints must ack 2xx immediately; enqueue/background the actual work.
    from server import _check_cron, _claim_run
    _check_cron(request)
    run_key = f"vault-schedules:{datetime.now(timezone.utc):%Y-%m-%d}"
    if not await _claim_run(run_key):
        return {"accepted": True, "duplicate": True}
    background_tasks.add_task(run_schedules, run_key)
    return {"accepted": True}


# ---------------- Matching ----------------
def vault_score(company: dict, cp: dict) -> tuple:
    """Mutual-fit score 0-100 (match.com style: both sides' stated preferences must line up)."""
    reasons, score = [], 0
    overlap = set(company.get("sectors") or []) & set(cp.get("industries") or [])
    if not overlap:
        return 0, ["No industry overlap"]
    score += 30 + min(len(overlap) - 1, 1) * 5
    reasons.append(f"Invests in {', '.join(sorted(overlap))}")
    amt = company.get("amount_max") or company.get("amount_min") or 0
    lo, hi = cp.get("check_min_usd"), cp.get("check_max_usd")
    if amt and (lo or hi):
        if (lo or 0) <= amt <= (hi or 10 ** 12):
            score += 30
            reasons.append("Deal size fits their range")
        elif hi and amt > hi * 3 or lo and amt < lo / 3:
            return 0, ["Deal size far outside their range"]
        else:
            score += 10
            reasons.append("Deal size near their range")
    else:
        score += 12
        reasons.append("Deal size not published")
    if company.get("stage") and company["stage"] in (cp.get("stages") or []):
        score += 15
        reasons.append(f"Backs {company['stage']} companies")
    cont = REGION_TO_CONTINENT.get(company.get("region"))
    if cont and cont in (cp.get("continents") or []):
        score += 15
        reasons.append(f"Active in {cont}")
    elif company.get("region") == "International" or not cp.get("continents"):
        score += 7
    if (cp.get("checks") or {}).get("email") == "verified":
        score += 5
    return min(score, 100), reasons


def _public(cp: dict) -> dict:
    return {k: cp.get(k) for k in ("provider_id", "name", "category", "website", "description", "industries", "stages",
                                   "check_min_usd", "check_max_usd", "hq_city", "hq_country", "continents", "countries")}


@api_router.get("/vault/options")
async def vault_options():
    return {"categories": CATEGORIES, "continents": CONTINENTS, "industries": SECTORS, "stages": STAGES}


@api_router.get("/vault/matches")
async def vault_matches(user: User = Depends(_member)):
    me = await _my_profile(user)
    if me["role"] != "company":
        raise HTTPException(403, "The Investor Vault is for companies with a Capital Seeker plan")
    intros = {i["provider_id"]: i async for i in db.vault_intros.find({"profile_id": me["profile_id"]}, {"_id": 0})}
    out = []
    async for cp in db.capital_providers.find({"status": "approved", "industries": {"$in": me.get("sectors") or []}}, {"_id": 0}):
        score, reasons = vault_score(me, cp)
        if score < 40:
            continue
        intro = intros.get(cp["provider_id"])
        item = {**_public(cp), "score": score, "reasons": reasons, "intro_status": intro["status"] if intro else None}
        if intro and intro["status"] == "approved":
            item["contact"] = {k: v["value"] for k, v in (cp.get("contact") or {}).items()}
            item["contact_checks"] = cp.get("checks")
        out.append(item)
    out.sort(key=lambda x: -x["score"])
    return {"matches": out[:50]}


class IntroRequest(BaseModel):
    note: str = Field("", max_length=500)


@api_router.post("/vault/providers/{provider_id}/intro")
async def request_intro(provider_id: str, req: IntroRequest, user: User = Depends(_member)):
    me = await _my_profile(user)
    if me["role"] != "company":
        raise HTTPException(403, "Only companies can request introductions")
    cp = await db.capital_providers.find_one({"provider_id": provider_id, "status": "approved"}, {"_id": 0})
    if not cp or vault_score(me, cp)[0] < 40:
        raise HTTPException(404, "Provider not found in your matches")
    prev = await db.vault_intros.find_one({"profile_id": me["profile_id"], "provider_id": provider_id}, {"_id": 0, "status": 1})
    if prev and prev["status"] == "declined":
        await db.vault_intros.update_one({"profile_id": me["profile_id"], "provider_id": provider_id},
                                         {"$set": {"status": "requested", "note": req.note, "created_at": _now()}})
        return {"ok": True}
    try:
        await db.vault_intros.insert_one({"intro_id": f"vi_{uuid.uuid4().hex[:10]}", "profile_id": me["profile_id"], "user_id": user.user_id,
                                          "company": me["name"], "provider_id": provider_id, "provider": cp["name"], "note": req.note,
                                          "score": vault_score(me, cp)[0], "status": "requested", "created_at": _now()})
    except Exception:
        raise HTTPException(409, "You already requested this introduction")
    return {"ok": True}


# ---------------- Admin ----------------
@api_router.post("/vault/admin/research")
async def admin_research(req: ResearchRequest, background_tasks: BackgroundTasks, user: User = Depends(require_admin)):
    return {"job_id": await queue_research(req, user.email, background_tasks)}


@api_router.get("/vault/admin/jobs")
async def admin_jobs(user: User = Depends(require_admin)):
    return {"jobs": await db.vault_jobs.find({}, {"_id": 0}).sort("created_at", -1).to_list(30)}


@api_router.get("/vault/admin/providers")
async def admin_providers(status: Optional[str] = None, category: Optional[str] = None, industry: Optional[str] = None,
                          continent: Optional[str] = None, country: Optional[str] = None, city: Optional[str] = None,
                          q: Optional[str] = None, user: User = Depends(require_admin)):
    f = {}
    if status:
        f["status"] = status
    if category:
        f["category"] = category
    if industry:
        f["industries"] = industry
    if continent:
        f["continents"] = continent
    if country:
        f["$or"] = [{"hq_country": {"$regex": f"^{re.escape(country)}$", "$options": "i"}}, {"countries": {"$regex": f"^{re.escape(country)}$", "$options": "i"}}]
    if city:
        f.setdefault("$and", []).append({"$or": [{"hq_city": {"$regex": f"^{re.escape(city)}$", "$options": "i"}}, {"cities": {"$regex": f"^{re.escape(city)}$", "$options": "i"}}]})
    if q:
        f["name"] = {"$regex": re.escape(q), "$options": "i"}
    items = await db.capital_providers.find(f, {"_id": 0}).sort("created_at", -1).to_list(500)
    counts = {s["_id"]: s["n"] for s in await db.capital_providers.aggregate([{"$group": {"_id": "$status", "n": {"$sum": 1}}}]).to_list(10)}
    return {"providers": items, "counts": counts}


class ProviderEdit(BaseModel):
    status: Optional[Literal["pending_review", "approved", "rejected"]] = None
    category: Optional[Literal[tuple(CATEGORIES)]] = None
    industries: Optional[List[Literal[tuple(SECTORS)]]] = None
    check_min_usd: Optional[int] = Field(None, ge=0)
    check_max_usd: Optional[int] = Field(None, ge=0)


@api_router.patch("/vault/admin/providers/{provider_id}")
async def admin_edit_provider(provider_id: str, req: ProviderEdit, user: User = Depends(require_admin)):
    upd = {k: v for k, v in req.model_dump().items() if v is not None}
    if req.status == "approved":
        cp = await db.capital_providers.find_one({"provider_id": provider_id}, {"_id": 0, "contact": 1})
        if cp is not None and not any(k in (cp.get("contact") or {}) for k in ("email", "phone", "contact_page")):
            raise HTTPException(400, "This provider has no published email, phone or contact page — re-check sources before approving")
    upd.update(updated_at=_now(), reviewed_by=user.email)
    r = await db.capital_providers.update_one({"provider_id": provider_id}, {"$set": upd})
    if not r.matched_count:
        raise HTTPException(404, "Provider not found")
    return {"ok": True}


@api_router.post("/vault/admin/providers/{provider_id}/reverify")
async def admin_reverify(provider_id: str, user: User = Depends(require_admin)):
    cp = await db.capital_providers.find_one({"provider_id": provider_id}, {"_id": 0})
    if not cp:
        raise HTTPException(404, "Provider not found")
    c = cp.get("contact") or {}
    raw = {"website": cp["website"], "contact": {"email": (c.get("email") or {}).get("value"), "email_source": (c.get("email") or {}).get("source"),
                                                 "phone": (c.get("phone") or {}).get("value"), "phone_source": (c.get("phone") or {}).get("source"),
                                                 "person_name": (c.get("person_name") or {}).get("value"), "person_source": (c.get("person_name") or {}).get("source"),
                                                 "contact_page": (c.get("contact_page") or {}).get("value"), "linkedin": (c.get("linkedin") or {}).get("value"),
                                                 "person_title": (c.get("person_title") or {}).get("value")}}
    v = await _verify(raw)
    await db.capital_providers.update_one({"provider_id": provider_id}, {"$set": {"checks": v["checks"], "last_verified_at": _now()}})
    return {"checks": v["checks"]}


@api_router.get("/vault/admin/intros")
async def admin_intros(user: User = Depends(require_admin)):
    return {"intros": await db.vault_intros.find({}, {"_id": 0}).sort("created_at", -1).to_list(200)}


class IntroDecision(BaseModel):
    decision: Literal["approved", "declined"]


@api_router.post("/vault/admin/intros/{intro_id}")
async def admin_decide_intro(intro_id: str, req: IntroDecision, user: User = Depends(require_admin)):
    r = await db.vault_intros.update_one({"intro_id": intro_id, "status": "requested"},
                                         {"$set": {"status": req.decision, "decided_at": _now(), "decided_by": user.email}})
    if not r.matched_count:
        raise HTTPException(404, "Pending introduction not found")
    return {"ok": True}


@api_router.on_event("startup")
async def vault_indexes():
    await db.capital_providers.create_index("provider_id", unique=True)
    await db.capital_providers.create_index("domain", unique=True, partialFilterExpression={"domain": {"$type": "string"}})
    await db.capital_providers.create_index([("status", 1), ("industries", 1)])
    await db.vault_intros.create_index([("profile_id", 1), ("provider_id", 1)], unique=True)
    await db.vault_jobs.update_many({"status": {"$in": ["queued", "running"]}}, {"$set": {"status": "failed", "error": "Interrupted by a server restart"}})
