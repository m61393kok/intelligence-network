import asyncio
import csv
import io
import json
import logging
import os
import re
import uuid
from datetime import datetime, timedelta, timezone
from typing import List, Literal, Optional

import httpx
from fastapi import BackgroundTasks, Depends, HTTPException, Query, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field

import mailer
from server import api_router, db, User, require_admin, _email_shell, _check_cron, _parse_llm_json
from .core import score, lead_keys, sanitize, canonical_url
from .sources import SOURCES, MANUAL_PLATFORMS, UA

logger = logging.getLogger(__name__)
FREQ = {"hourly": timedelta(hours=1), "daily": timedelta(days=1), "weekly": timedelta(days=7), "manual": None}
STAGES = ["new", "contacted", "replied", "meeting", "proposal", "won", "lost", "archived"]
_run_lock = asyncio.Lock()


def _now() -> datetime:
    return datetime.now(timezone.utc)


class Profile(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    company_name: str = Field(min_length=2, max_length=120)
    website: str = Field("", max_length=200)
    products: str = Field(min_length=3, max_length=1500)
    keywords: List[str] = Field(default_factory=list, max_length=12)
    target_customers: str = Field("", max_length=600)
    industries: List[str] = Field(default_factory=list, max_length=20)
    countries: List[str] = Field(default_factory=list, max_length=40)
    min_value_usd: int = Field(0, ge=0)
    platforms: List[str] = Field(default_factory=lambda: ["web", "ted", "contracts_finder"])
    leads_per_run: int = Field(25, ge=1, le=200)
    frequency: Literal["hourly", "daily", "weekly", "manual"] = "daily"
    languages: List[str] = Field(default_factory=lambda: ["English"], max_length=10)
    alert_min_score: int = Field(85, ge=40, le=100)
    active: bool = True


async def _refresh_source_flags():
    x = await db.integrations.find_one({"name": "x"}, {"_id": 1})
    yt = await db.integrations.find_one({"name": "youtube"}, {"refresh_token": 1})
    SOURCES["x"].connected = bool(x)
    SOURCES["youtube"].connected_token = (yt or {}).get("refresh_token") if os.environ.get("YOUTUBE_CLIENT_ID") else None


@api_router.get("/buyer-finder/sources")
async def bf_sources(user: User = Depends(require_admin)):
    await _refresh_source_flags()
    return {"sources": [s.status() for s in SOURCES.values()], "manual_platforms": MANUAL_PLATFORMS}


@api_router.get("/buyer-finder/profiles")
async def bf_profiles(user: User = Depends(require_admin)):
    return {"profiles": await db.bf_profiles.find({"deleted": {"$ne": True}}, {"_id": 0}).sort("created_at", 1).to_list(50)}


@api_router.post("/buyer-finder/profiles")
async def bf_create_profile(req: Profile, user: User = Depends(require_admin)):
    bad = [p for p in req.platforms if p not in SOURCES]
    if bad:
        raise HTTPException(422, f"Unknown sources: {', '.join(bad)}")
    doc = {"profile_id": f"bfp_{uuid.uuid4().hex[:10]}", **req.model_dump(), "created_at": _now().isoformat(), "last_run_at": None}
    await db.bf_profiles.insert_one(doc)
    doc.pop("_id", None)
    return doc


@api_router.put("/buyer-finder/profiles/{profile_id}")
async def bf_update_profile(profile_id: str, req: Profile, user: User = Depends(require_admin)):
    if any(p not in SOURCES for p in req.platforms):
        raise HTTPException(422, "Unknown source")
    res = await db.bf_profiles.update_one({"profile_id": profile_id, "deleted": {"$ne": True}}, {"$set": req.model_dump()})
    if not res.matched_count:
        raise HTTPException(404, "Search profile not found")
    return await db.bf_profiles.find_one({"profile_id": profile_id}, {"_id": 0})


@api_router.delete("/buyer-finder/profiles/{profile_id}")
async def bf_delete_profile(profile_id: str, user: User = Depends(require_admin)):
    await db.bf_profiles.update_one({"profile_id": profile_id}, {"$set": {"deleted": True, "active": False}})
    return {"ok": True}


ANALYST = ("You are a senior B2B sales-intelligence analyst. You judge whether public posts show genuine buying intent for the seller's offer. "
           "You understand context and meaning, not just keywords: sarcasm, sellers advertising themselves, job seekers and spam are NOT buyers. "
           "Use only facts present in the post or its metadata; when a detail is absent return null. Never guess names, emails, phones, companies or budgets.")


def _analysis_prompt(profile: dict, posts: list) -> str:
    items = [{"i": i, "platform": p["platform"], "url": p["url"], "author": p.get("author"), "author_bio": p.get("author_bio"),
              "published_at": p.get("published_at"), "title": p.get("title"), "text": p["text"][:2500], "metadata": p.get("extra")} for i, p in enumerate(posts)]
    return (f"SELLER: {profile['company_name']} ({profile.get('website') or 'no website'}). Offers: {profile['products']}. "
            f"Ideal customers: {profile.get('target_customers') or 'any'}. Industries: {', '.join(profile.get('industries') or []) or 'any'}. "
            f"Countries: {', '.join(profile.get('countries') or []) or 'any'}. Minimum deal: ${profile.get('min_value_usd', 0):,}.\n\n"
            f"POSTS:\n{json.dumps(items, ensure_ascii=False)}\n\n"
            "For EVERY post return an object: {i, is_buyer (bool), intent (0-35 strength of genuine buying intent), fit (0-25 match to the seller's offer), "
            "urgency (0-15), authority (0-15 likelihood the poster can make or influence the purchase), urgency_label (immediate|this month|this quarter|exploring|unknown), "
            "full_name, username, company, position, country, city, industry, contact_email, phone, website, requested (what they want, one line), "
            "budget_text (exact budget words from the post or null), budget_usd (integer only if budget_text is present), "
            "evidence (the exact sentence from the post that proves intent, copied verbatim), language, approach (2-sentence recommended sales approach)}. "
            "Return ONLY the JSON array.")


async def _llm(system: str, prompt: str) -> str:
    from emergentintegrations.llm.chat import LlmChat, UserMessage
    chat = LlmChat(api_key=os.environ["EMERGENT_LLM_KEY"], session_id=str(uuid.uuid4()), system_message=system).with_model("anthropic", "claude-sonnet-5-5")
    return await chat.send_message(UserMessage(text=prompt))


def _parse_list(text: str) -> list:
    m = re.search(r"\[[\s\S]*\]", text or "")
    if not m:
        return []
    try:
        return json.loads(m.group(0))
    except json.JSONDecodeError:
        data = _parse_llm_json(m.group(0))
        return data if isinstance(data, list) else []


async def analyze(profile: dict, posts: list) -> list:
    results = []
    for i in range(0, len(posts), 8):
        batch = posts[i:i + 8]
        parsed = {r.get("i"): r for r in _parse_list(await _llm(ANALYST, _analysis_prompt(profile, batch))) if isinstance(r, dict)}
        for j, post in enumerate(batch):
            a = parsed.get(j)
            if a:
                results.append((post, sanitize(a, post)))
    return results


async def _store(profile: dict, post: dict, a: dict, run_id: str) -> Optional[str]:
    s = score(a, post.get("published_at"))
    keys = lead_keys(post["platform"], post["url"], post.get("author"), post["text"])
    extra = post.get("extra") or {}
    fields = {
        "platform": post["platform"], "post_url": post["url"], "canonical_url": canonical_url(post["url"]), "title": post.get("title"),
        "text": post["text"], "author": post.get("author") or a.get("username"), "author_url": post.get("author_url"),
        "published_at": post.get("published_at"), "full_name": a.get("full_name") or extra.get("contact_name"),
        "company": a.get("company") or extra.get("buyer"), "position": a.get("position"),
        "country": a.get("country") or extra.get("country"), "city": a.get("city") or extra.get("city"), "industry": a.get("industry"),
        "contact_email": a.get("contact_email") or extra.get("buyer_email"), "phone": a.get("phone") or extra.get("phone"),
        "website": a.get("website") or extra.get("buyer_website") or extra.get("profile_website"), "requested": a.get("requested"),
        "budget_text": a.get("budget_text") or extra.get("estimated_value") or None, "budget_usd": a.get("budget_usd"),
        "urgency_label": a.get("urgency_label"), "evidence": a.get("evidence"), "evidence_verified": a.get("evidence_verified"),
        "approach": a.get("approach"), "language": a.get("language"), "metadata": extra,
        "score": s["score"], "tier": s["tier"], "breakdown": s["breakdown"], "updated_at": _now().isoformat(), "last_run_id": run_id,
    }
    existing = await db.bf_leads.find_one({"profile_id": profile["profile_id"], "keys": {"$in": keys}}, {"lead_id": 1})
    if existing:
        await db.bf_leads.update_one({"lead_id": existing["lead_id"]}, {"$set": fields, "$addToSet": {"keys": {"$each": keys}}, "$inc": {"seen_count": 1}})
        return None
    lead_id = f"lead_{uuid.uuid4().hex[:12]}"
    await db.bf_leads.insert_one({"lead_id": lead_id, "profile_id": profile["profile_id"], "keys": keys, **fields, "found_at": _now().isoformat(),
                                  "status": "new", "follow_up_status": "none", "follow_up_at": None, "notes": "", "seen_count": 1,
                                  "value_usd": a.get("budget_usd") or profile.get("min_value_usd") or None})
    return lead_id


async def run_profile(profile_id: str, run_id: str, manual_posts: Optional[list] = None):
    profile = await db.bf_profiles.find_one({"profile_id": profile_id}, {"_id": 0})
    await _refresh_source_flags()
    since = _now() - timedelta(days=7 if profile["frequency"] in ("manual", "weekly") else 2)
    stats = {"found": 0, "analyzed": 0, "new": 0, "updated": 0, "skipped": 0, "errors": {}, "by_source": {}}
    posts = list(manual_posts or [])
    if manual_posts is None:
        per = max(5, profile["leads_per_run"] // max(1, len(profile["platforms"])) * 2)
        for sid in profile["platforms"]:
            src = SOURCES[sid]
            if not src.ready():
                stats["errors"][sid] = f"Needs: {src.needs}"
                continue
            try:
                got = await src.search(profile, since, per)
                stats["by_source"][sid] = len(got)
                posts += got
            except Exception as e:
                logger.warning(f"Buyer Finder source {sid} failed: {e}")
                stats["errors"][sid] = str(e)[:200]
    seen, unique = set(), []
    for p in posts:
        k = canonical_url(p["url"])
        if k and k not in seen and len(p.get("text") or "") >= 15:
            seen.add(k)
            unique.append(p)
    stats["found"] = len(unique)
    hot = []
    try:
        for post, a in await analyze(profile, unique[: profile["leads_per_run"] * 2]):
            stats["analyzed"] += 1
            if not a.get("is_buyer"):
                stats["skipped"] += 1
                continue
            lead_id = await _store(profile, post, a, run_id)
            stats["new" if lead_id else "updated"] += 1
            if lead_id:
                lead = await db.bf_leads.find_one({"lead_id": lead_id}, {"_id": 0})
                if lead["score"] >= profile.get("alert_min_score", 85):
                    hot.append(lead)
    except Exception as e:
        logger.error(f"Buyer Finder analysis failed: {e}")
        stats["errors"]["analysis"] = str(e)[:200]
    await db.bf_runs.update_one({"run_id": run_id}, {"$set": {"status": "done", "finished_at": _now().isoformat(), **stats}})
    await db.bf_profiles.update_one({"profile_id": profile_id}, {"$set": {"last_run_at": _now().isoformat()}})
    if hot:
        await _alert(profile, hot)


async def _alert(profile: dict, leads: list):
    rows = "".join(f'<li style="margin:0 0 10px;color:#ddd"><b>{l["score"]}</b> · {mailer_escape(l.get("company") or l.get("author") or "Unknown")} — '
                   f'{mailer_escape(l.get("requested") or "")} <a href="{l["post_url"]}" style="color:#fff">source</a></li>' for l in leads[:10])
    html = _email_shell("BUYER FINDER", f"{len(leads)} hot lead{'s' if len(leads) > 1 else ''} for {profile['name']}", f'<ul style="padding-left:18px">{rows}</ul>',
                        "", "Open Buyer Finder", "turned on Buyer Finder alerts", path="/services/buyer-finder")
    for to in [e.strip() for e in os.environ.get("ADMIN_EMAILS", "").split(",") if e.strip()]:
        try:
            await mailer.send_email(to=to, subject=f"Buyer Finder: {len(leads)} hot lead(s) — {profile['name']}"[:150], html=html)
        except Exception as e:
            logger.warning(f"Buyer Finder alert not sent: {e}")


def mailer_escape(s: str) -> str:
    from html import escape
    return escape(str(s))


async def _start_run(profile_id: str, trigger: str, manual_posts: Optional[list] = None) -> str:
    if not await db.bf_profiles.find_one({"profile_id": profile_id, "deleted": {"$ne": True}}, {"_id": 1}):
        raise HTTPException(404, "Search profile not found")
    if await db.bf_runs.find_one({"profile_id": profile_id, "status": "running", "started_at": {"$gt": (_now() - timedelta(minutes=30)).isoformat()}}):
        raise HTTPException(409, "A search is already running for this profile")
    run_id = f"bfr_{uuid.uuid4().hex[:10]}"
    await db.bf_runs.insert_one({"run_id": run_id, "profile_id": profile_id, "trigger": trigger, "status": "running", "started_at": _now().isoformat()})

    async def go():
        async with _run_lock:
            try:
                await run_profile(profile_id, run_id, manual_posts)
            except Exception as e:
                logger.error(f"Buyer Finder run {run_id} crashed: {e}")
                await db.bf_runs.update_one({"run_id": run_id}, {"$set": {"status": "failed", "error": str(e)[:300], "finished_at": _now().isoformat()}})
    asyncio.create_task(go())
    return run_id


@api_router.post("/buyer-finder/profiles/{profile_id}/run")
async def bf_run(profile_id: str, user: User = Depends(require_admin)):
    return {"run_id": await _start_run(profile_id, "manual")}


@api_router.get("/buyer-finder/runs")
async def bf_runs(profile_id: Optional[str] = None, user: User = Depends(require_admin)):
    q = {"profile_id": profile_id} if profile_id else {}
    return {"runs": await db.bf_runs.find(q, {"_id": 0}).sort("started_at", -1).limit(20).to_list(20)}


class ManualLinks(BaseModel):
    profile_id: str
    platform: Literal["linkedin", "facebook", "instagram", "tiktok", "other"]
    url: str = Field(pattern=r"^https?://", max_length=500)
    text: str = Field("", max_length=4000)
    author: str = Field("", max_length=120)
    published_at: Optional[str] = None


@api_router.post("/buyer-finder/manual")
async def bf_manual(req: ManualLinks, user: User = Depends(require_admin)):
    text = req.text.strip()
    if len(text) < 15:
        try:
            async with httpx.AsyncClient(timeout=15, follow_redirects=True, headers={"User-Agent": UA}) as c:
                r = await c.get(req.url)
            final = str(r.url).lower()
            walled = (r.status_code >= 300 or httpx.URL(req.url).host.removeprefix("www.") != r.url.host.removeprefix("www.")
                      or any(w in final for w in ("/signup", "/login", "/authwall", "/checkpoint", "/accounts/login", "join?", "login?")))
            m = None if walled else re.search(r'<meta[^>]+(?:property|name)="(?:og:description|description)"[^>]+content="([^"]{15,})"', r.text)
            text = m.group(1) if m else ""
        except httpx.HTTPError:
            text = ""
    if len(text) < 15:
        raise HTTPException(422, "We couldn't read that post (it needs a login). Paste the post text too.")
    post = {"platform": req.platform, "url": req.url, "text": text, "author": req.author or None, "published_at": req.published_at, "extra": {"added": "manual"}}
    return {"run_id": await _start_run(req.profile_id, "manual-link", [post])}


def _lead_query(profile_id, q, tier, platform, country, industry, status):
    query = {"status": {"$ne": "archived"}}
    for k, v in (("profile_id", profile_id), ("tier", tier), ("platform", platform), ("country", country), ("industry", industry)):
        if v:
            query[k] = v
    if status:
        query["status"] = status
    if q:
        rx = {"$regex": re.escape(q[:80]), "$options": "i"}
        query["$or"] = [{k: rx} for k in ("text", "company", "author", "full_name", "requested", "country", "industry")]
    return query


@api_router.get("/buyer-finder/leads")
async def bf_leads(profile_id: Optional[str] = None, q: Optional[str] = None, tier: Optional[str] = None, platform: Optional[str] = None,
                   country: Optional[str] = None, industry: Optional[str] = None, status: Optional[str] = None,
                   sort: Literal["score", "found_at", "published_at"] = "score", page: int = Query(1, ge=1), user: User = Depends(require_admin)):
    query = _lead_query(profile_id, q, tier, platform, country, industry, status)
    total = await db.bf_leads.count_documents(query)
    items = await db.bf_leads.find(query, {"_id": 0, "keys": 0, "text": 0}).sort(sort, -1).skip((page - 1) * 50).limit(50).to_list(50)
    return {"total": total, "page": page, "leads": items}


@api_router.get("/buyer-finder/leads/{lead_id}")
async def bf_lead(lead_id: str, user: User = Depends(require_admin)):
    lead = await db.bf_leads.find_one({"lead_id": lead_id}, {"_id": 0, "keys": 0})
    if not lead:
        raise HTTPException(404, "Lead not found")
    return lead


class LeadUpdate(BaseModel):
    status: Optional[Literal["new", "contacted", "replied", "meeting", "proposal", "won", "lost", "archived"]] = None
    follow_up_at: Optional[str] = None
    follow_up_status: Optional[Literal["none", "scheduled", "done"]] = None
    notes: Optional[str] = Field(None, max_length=4000)
    value_usd: Optional[int] = Field(None, ge=0)


@api_router.patch("/buyer-finder/leads/{lead_id}")
async def bf_update_lead(lead_id: str, req: LeadUpdate, user: User = Depends(require_admin)):
    upd = {k: v for k, v in req.model_dump().items() if v is not None}
    if req.follow_up_at:
        upd.setdefault("follow_up_status", "scheduled")
    if req.status and req.status != "new":
        upd[f"stage_at.{req.status}"] = _now().isoformat()
    res = await db.bf_leads.update_one({"lead_id": lead_id}, {"$set": upd})
    if not res.matched_count:
        raise HTTPException(404, "Lead not found")
    return await bf_lead(lead_id, user)


WRITER = ("You write concise, respectful, non-spammy B2B outreach. Reference the prospect's actual request, offer specific help, never "
          "invent facts about the prospect or claims about the seller beyond what is given, and include a clear soft call to action.")


@api_router.post("/buyer-finder/leads/{lead_id}/outreach")
async def bf_outreach(lead_id: str, user: User = Depends(require_admin)):
    lead = await bf_lead(lead_id, user)
    profile = await db.bf_profiles.find_one({"profile_id": lead["profile_id"]}, {"_id": 0})
    prompt = (f"SELLER: {profile['company_name']} ({profile.get('website') or ''}). Offers: {profile['products']}.\n"
              f"PROSPECT: name={lead.get('full_name') or lead.get('author')}, company={lead.get('company')}, role={lead.get('position')}, "
              f"country={lead.get('country')}, platform={lead['platform']}, language={lead.get('language') or 'English'}.\n"
              f"THEIR REQUEST: {lead.get('requested')}\nEVIDENCE: {lead.get('evidence')}\nSUGGESTED APPROACH: {lead.get('approach')}\n\n"
              "Write in the prospect's language. Return ONLY JSON: {\"email_subject\", \"email\" (120-170 words), \"linkedin\" (under 300 characters), "
              "\"social_reply\" (public reply under 280 characters, helpful, not salesy), \"follow_up\" (90-120 words, for 4-5 days later), "
              "\"proposal\" (5-8 bullet lines: their need, proposed solution, deliverables, timeline, next step)}")
    data = _parse_llm_json(await _llm(WRITER, prompt))
    as_text = lambda v: "\n".join(f"- {x}" for x in v) if isinstance(v, list) else str(v or "")  # noqa: E731
    out = {k: as_text(data.get(k)) for k in ("email_subject", "email", "linkedin", "social_reply", "follow_up", "proposal")}
    if os.environ.get("GCAL_CONNECTION_ID"):
        from .booking import booking_link
        link = await booking_link(lead_id)
        for k in ("email", "follow_up"):
            if out[k] and link not in out[k]:
                out[k] = f"{out[k].rstrip()}\n\nPick a time that suits you: {link}"
    out.update(generated_at=_now().isoformat(), approved_at=None)
    await db.bf_leads.update_one({"lead_id": lead_id}, {"$set": {"outreach": out}})
    return out


class OutreachEdit(BaseModel):
    email_subject: str = Field("", max_length=200)
    email: str = Field("", max_length=4000)
    linkedin: str = Field("", max_length=1000)
    social_reply: str = Field("", max_length=1000)
    follow_up: str = Field("", max_length=4000)
    proposal: str = Field("", max_length=4000)
    approve: bool = False


@api_router.put("/buyer-finder/leads/{lead_id}/outreach")
async def bf_save_outreach(lead_id: str, req: OutreachEdit, user: User = Depends(require_admin)):
    lead = await bf_lead(lead_id, user)
    if not lead.get("outreach"):
        raise HTTPException(400, "Generate outreach first")
    upd = {f"outreach.{k}": v for k, v in req.model_dump(exclude={"approve"}).items()}
    upd["outreach.approved_at"] = _now().isoformat() if req.approve else None
    upd["outreach.approved_by"] = user.email if req.approve else None
    await db.bf_leads.update_one({"lead_id": lead_id}, {"$set": upd})
    fresh = await bf_lead(lead_id, user)
    out = dict(fresh["outreach"])
    if req.approve and fresh.get("contact_email"):
        from .mailbox import save_gmail_draft, _mailboxes
        if _mailboxes().get("gmail"):
            try:
                out["gmail_draft"] = await save_gmail_draft(fresh)
            except HTTPException as e:
                out["gmail_draft_error"] = e.detail
    return out


@api_router.get("/buyer-finder/stats")
async def bf_stats(profile_id: Optional[str] = None, user: User = Depends(require_admin)):
    base = {"status": {"$ne": "archived"}, **({"profile_id": profile_id} if profile_id else {})}
    today = _now().replace(hour=0, minute=0, second=0, microsecond=0).isoformat()

    async def group(field):
        rows = await db.bf_leads.aggregate([{"$match": base}, {"$group": {"_id": f"${field}", "n": {"$sum": 1}, "value": {"$sum": {"$ifNull": ["$value_usd", 0]}}}},
                                            {"$sort": {"n": -1}}, {"$limit": 15}]).to_list(15)
        return [{"key": r["_id"] or "Unknown", "count": r["n"], "value": r["value"]} for r in rows]
    total = await db.bf_leads.count_documents(base)
    contacted = await db.bf_leads.count_documents({**base, "status": {"$in": ["contacted", "replied", "meeting", "proposal", "won", "lost"]}})
    won = await db.bf_leads.count_documents({**base, "status": "won"})
    open_value = await db.bf_leads.aggregate([{"$match": {**base, "status": {"$nin": ["lost", "won"]}}}, {"$group": {"_id": None, "v": {"$sum": {"$ifNull": ["$value_usd", 0]}}}}]).to_list(1)
    return {"total": total, "new_today": await db.bf_leads.count_documents({**base, "found_at": {"$gte": today}}),
            "hot": await db.bf_leads.count_documents({**base, "tier": "hot"}), "warm": await db.bf_leads.count_documents({**base, "tier": "warm"}),
            "contacted": contacted, "won": won, "conversion_rate": round(won / contacted * 100, 1) if contacted else 0.0,
            "follow_ups_due": await db.bf_leads.count_documents({**base, "follow_up_status": "scheduled", "follow_up_at": {"$lte": _now().isoformat()}}),
            "opportunity_value": open_value[0]["v"] if open_value else 0,
            "by_country": await group("country"), "by_industry": await group("industry"), "by_platform": await group("platform"),
            "by_tier": await group("tier"), "pipeline": await group("status")}


EXPORT_COLS = ["lead_id", "score", "tier", "platform", "full_name", "author", "company", "position", "country", "city", "industry", "contact_email",
               "phone", "website", "author_url", "post_url", "published_at", "requested", "budget_text", "urgency_label", "evidence", "approach",
               "status", "follow_up_status", "follow_up_at", "value_usd", "found_at"]
CRM_MAPS = {
    "hubspot": {"First Name": "full_name", "Company Name": "company", "Job Title": "position", "Email": "contact_email", "Phone Number": "phone",
                "Website URL": "website", "Country/Region": "country", "City": "city", "Industry": "industry", "Lead Status": "status",
                "Lead Score": "score", "Original Source URL": "post_url", "Notes": "requested"},
    "salesforce": {"LastName": "full_name", "Company": "company", "Title": "position", "Email": "contact_email", "Phone": "phone", "Website": "website",
                   "Country": "country", "City": "city", "Industry": "industry", "Status": "status", "Rating": "tier", "LeadSource": "platform",
                   "Description": "requested"},
}


@api_router.get("/buyer-finder/export")
async def bf_export(format: Literal["csv", "xlsx", "json", "hubspot", "salesforce"] = "csv", profile_id: Optional[str] = None, tier: Optional[str] = None,
                    status: Optional[str] = None, user: User = Depends(require_admin)):
    leads = await db.bf_leads.find(_lead_query(profile_id, None, tier, None, None, None, status), {"_id": 0, "keys": 0}).sort("score", -1).to_list(5000)
    stamp = f"{_now():%Y%m%d}"
    if format == "json":
        return Response(json.dumps(leads, ensure_ascii=False, indent=1), media_type="application/json",
                        headers={"Content-Disposition": f'attachment; filename="buyer-leads-{stamp}.json"'})
    if format in CRM_MAPS:
        cols = CRM_MAPS[format]
        rows = [{c: (l.get(f) if l.get(f) is not None else ("Unknown" if c in ("LastName", "Company") else "")) for c, f in cols.items()} for l in leads]
        header = list(cols)
    else:
        header, rows = EXPORT_COLS, [{c: l.get(c, "") if l.get(c) is not None else "" for c in EXPORT_COLS} for l in leads]
    if format == "xlsx":
        from openpyxl import Workbook
        wb = Workbook()
        ws = wb.active
        ws.title = "Leads"
        ws.append(header)
        for r in rows:
            ws.append([str(r[c]) if isinstance(r[c], (dict, list)) else r[c] for c in header])
        buf = io.BytesIO()
        wb.save(buf)
        return Response(buf.getvalue(), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        headers={"Content-Disposition": f'attachment; filename="buyer-leads-{stamp}.xlsx"'})
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=header)
    w.writeheader()
    w.writerows(rows)
    return Response(buf.getvalue(), media_type="text/csv", headers={"Content-Disposition": f'attachment; filename="buyer-leads-{format}-{stamp}.csv"'})


async def run_due_profiles():
    for p in await db.bf_profiles.find({"active": True, "deleted": {"$ne": True}, "frequency": {"$ne": "manual"}}, {"_id": 0}).to_list(50):
        last = datetime.fromisoformat(p["last_run_at"]) if p.get("last_run_at") else None
        if last and _now() - last < FREQ[p["frequency"]] - timedelta(minutes=5):
            continue
        try:
            await _start_run(p["profile_id"], "schedule")
        except HTTPException:
            pass


@api_router.post("/cron/buyer-finder")
async def cron_buyer_finder(request: Request, background_tasks: BackgroundTasks):
    _check_cron(request)
    background_tasks.add_task(run_due_profiles)
    background_tasks.add_task(_sync_mail)
    return {"ok": True}


BOARD = ["new", "contacted", "replied", "meeting", "proposal", "won", "lost"]


@api_router.post("/buyer-finder/leads/{lead_id}/deal-room")
async def bf_to_deal_room(lead_id: str, user: User = Depends(require_admin)):
    res = await db.bf_leads.update_one({"lead_id": lead_id, "status": {"$ne": "archived"}},
                                       {"$set": {"deal_room": {"added_at": _now().isoformat(), "added_by": user.email}}})
    if not res.matched_count:
        raise HTTPException(404, "Lead not found")
    return {"ok": True}


@api_router.delete("/buyer-finder/leads/{lead_id}/deal-room")
async def bf_from_deal_room(lead_id: str, user: User = Depends(require_admin)):
    await db.bf_leads.update_one({"lead_id": lead_id}, {"$unset": {"deal_room": ""}})
    return {"ok": True}


@api_router.get("/buyer-finder/deal-room")
async def bf_deal_room(user: User = Depends(require_admin)):
    leads = await db.bf_leads.find({"deal_room": {"$exists": True}, "status": {"$ne": "archived"}},
                                   {"_id": 0, "keys": 0, "text": 0, "outreach": 0}).sort("deal_room.added_at", -1).to_list(500)
    now = _now().isoformat()
    for lead in leads:
        lead["follow_up_due"] = lead.get("follow_up_status") == "scheduled" and (lead.get("follow_up_at") or "9") <= now
        lead["unread_replies"] = await db.bf_replies.count_documents({"lead_id": lead["lead_id"], "read": False, "automated": {"$ne": True}})
    totals = {s: {"count": 0, "value": 0} for s in BOARD}
    for lead in leads:
        t = totals.get(lead["status"])
        if t:
            t["count"] += 1
            t["value"] += lead.get("value_usd") or 0
    return {"stages": BOARD, "totals": totals, "leads": leads}


async def _sync_mail():
    from .mailbox import sync_replies, ensure_indexes, _mailboxes
    if _mailboxes():
        try:
            await ensure_indexes()
            await sync_replies()
            from .mailbox import draft_due_follow_ups
            await draft_due_follow_ups()
        except Exception as e:
            logger.warning(f"Reply sync failed: {e}")
