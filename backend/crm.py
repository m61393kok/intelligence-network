import asyncio
import hashlib
import hmac
import logging
import os
import re
import uuid
from datetime import datetime, timedelta, timezone
from html import escape as html_escape
from typing import List, Literal, Optional

from fastapi import BackgroundTasks, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field
from pymongo.errors import DuplicateKeyError

import mailer
from server import api_router, db, User, email_site, _check_cron, _claim_run, _finish_run
from matchmaking import _member, _my_profile
from vault import CATEGORIES, CONTINENTS, _public, vault_score

logger = logging.getLogger(__name__)
STAGES = ["Prospect", "Contacted", "Meeting", "Due diligence", "Term sheet", "Funded", "Passed"]


def _now() -> datetime:
    return datetime.now(timezone.utc)


async def _company(user: User) -> dict:
    me = await _my_profile(user)
    if me["role"] != "company":
        raise HTTPException(403, "Deal Room tools are for companies with a Capital Seeker plan")
    return me


async def _approved_provider(me: dict, provider_id: str) -> dict:
    """Contact details are usable only after an admin-approved introduction."""
    if not await db.vault_intros.find_one({"profile_id": me["profile_id"], "provider_id": provider_id, "status": "approved"}):
        raise HTTPException(403, "Request an introduction first — outreach unlocks once it is approved")
    cp = await db.capital_providers.find_one({"provider_id": provider_id, "status": "approved"}, {"_id": 0})
    if not cp:
        raise HTTPException(404, "Provider not found")
    return cp


# ---------------- Search & saved searches ----------------
class SearchQuery(BaseModel):
    q: str = Field("", max_length=80)
    categories: List[Literal[tuple(CATEGORIES)]] = []
    industries: List[str] = []
    continents: List[Literal[tuple(CONTINENTS)]] = []
    country: str = Field("", max_length=60)
    city: str = Field("", max_length=60)
    amount_usd: Optional[int] = Field(None, ge=0, le=10_000_000_000)
    stage: Optional[str] = None


def _ci(v: str) -> dict:
    return {"$regex": f"^{re.escape(v.strip())}$", "$options": "i"}


@api_router.post("/crm/search")
async def crm_search(req: SearchQuery, user: User = Depends(_member)):
    me = await _company(user)
    f: dict = {"status": "approved"}
    if req.q:
        f["$or"] = [{"name": {"$regex": re.escape(req.q), "$options": "i"}}, {"description": {"$regex": re.escape(req.q), "$options": "i"}}]
    if req.categories:
        f["category"] = {"$in": req.categories}
    if req.industries:
        f["industries"] = {"$in": req.industries}
    if req.continents:
        f["continents"] = {"$in": req.continents}
    if req.stage:
        f["stages"] = req.stage
    and_ = []
    if req.country:
        and_.append({"$or": [{"hq_country": _ci(req.country)}, {"countries": _ci(req.country)}]})
    if req.city:
        and_.append({"$or": [{"hq_city": _ci(req.city)}, {"cities": _ci(req.city)}]})
    if req.amount_usd:
        and_.append({"$or": [{"check_min_usd": None}, {"check_min_usd": {"$lte": req.amount_usd}}]})
        and_.append({"$or": [{"check_max_usd": None}, {"check_max_usd": {"$gte": req.amount_usd}}]})
    if and_:
        f["$and"] = and_
    intros = {i["provider_id"]: i["status"] async for i in db.vault_intros.find({"profile_id": me["profile_id"]}, {"_id": 0})}
    out = []
    async for cp in db.capital_providers.find(f, {"_id": 0}).limit(300):
        score, reasons = vault_score(me, cp)
        out.append({**_public(cp), "score": score, "reasons": reasons, "intro_status": intros.get(cp["provider_id"])})
    out.sort(key=lambda x: -x["score"])
    return {"results": out[:100], "total": len(out)}


class SavedSearch(BaseModel):
    name: str = Field(..., min_length=1, max_length=60)
    query: SearchQuery


@api_router.get("/crm/saved-searches")
async def list_saved(user: User = Depends(_member)):
    me = await _company(user)
    return {"items": await db.crm_saved_searches.find({"profile_id": me["profile_id"]}, {"_id": 0}).sort("created_at", -1).to_list(50)}


@api_router.post("/crm/saved-searches")
async def save_search(req: SavedSearch, user: User = Depends(_member)):
    me = await _company(user)
    doc = {"search_id": f"ss_{uuid.uuid4().hex[:10]}", "profile_id": me["profile_id"], "name": req.name, "query": req.query.model_dump(),
           "created_at": _now().isoformat()}
    await db.crm_saved_searches.insert_one(dict(doc))
    return doc


@api_router.delete("/crm/saved-searches/{search_id}")
async def delete_search(search_id: str, user: User = Depends(_member)):
    me = await _company(user)
    await db.crm_saved_searches.delete_one({"search_id": search_id, "profile_id": me["profile_id"]})
    return {"ok": True}


# ---------------- Lists & notes ----------------
class ListReq(BaseModel):
    name: str = Field(..., min_length=1, max_length=60)


@api_router.get("/crm/lists")
async def get_lists(user: User = Depends(_member)):
    me = await _company(user)
    lists = await db.crm_lists.find({"profile_id": me["profile_id"]}, {"_id": 0}).sort("created_at", -1).to_list(50)
    ids = {pid for lst in lists for pid in lst.get("provider_ids", [])}
    provs = {p["provider_id"]: _public(p) async for p in db.capital_providers.find({"provider_id": {"$in": list(ids)}, "status": "approved"}, {"_id": 0})}
    notes = {n["provider_id"]: n["text"] async for n in db.crm_notes.find({"profile_id": me["profile_id"]}, {"_id": 0})}
    for lst in lists:
        lst["providers"] = [{**provs[i], "note": notes.get(i, "")} for i in lst.get("provider_ids", []) if i in provs]
    return {"lists": lists}


@api_router.post("/crm/lists")
async def create_list(req: ListReq, user: User = Depends(_member)):
    me = await _company(user)
    if await db.crm_lists.count_documents({"profile_id": me["profile_id"]}) >= 50:
        raise HTTPException(400, "You can keep up to 50 lists")
    doc = {"list_id": f"ls_{uuid.uuid4().hex[:10]}", "profile_id": me["profile_id"], "name": req.name, "provider_ids": [], "created_at": _now().isoformat()}
    await db.crm_lists.insert_one(dict(doc))
    return doc


@api_router.delete("/crm/lists/{list_id}")
async def delete_list(list_id: str, user: User = Depends(_member)):
    me = await _company(user)
    await db.crm_lists.delete_one({"list_id": list_id, "profile_id": me["profile_id"]})
    return {"ok": True}


@api_router.post("/crm/lists/{list_id}/items/{provider_id}")
async def add_to_list(list_id: str, provider_id: str, user: User = Depends(_member)):
    me = await _company(user)
    if not await db.capital_providers.find_one({"provider_id": provider_id, "status": "approved"}):
        raise HTTPException(404, "Provider not found")
    r = await db.crm_lists.update_one({"list_id": list_id, "profile_id": me["profile_id"]}, {"$addToSet": {"provider_ids": provider_id}})
    if not r.matched_count:
        raise HTTPException(404, "List not found")
    return {"ok": True}


@api_router.delete("/crm/lists/{list_id}/items/{provider_id}")
async def remove_from_list(list_id: str, provider_id: str, user: User = Depends(_member)):
    me = await _company(user)
    await db.crm_lists.update_one({"list_id": list_id, "profile_id": me["profile_id"]}, {"$pull": {"provider_ids": provider_id}})
    return {"ok": True}


class NoteReq(BaseModel):
    text: str = Field("", max_length=4000)


@api_router.put("/crm/notes/{provider_id}")
async def save_note(provider_id: str, req: NoteReq, user: User = Depends(_member)):
    me = await _company(user)
    await db.crm_notes.update_one({"profile_id": me["profile_id"], "provider_id": provider_id},
                                  {"$set": {"text": req.text, "updated_at": _now().isoformat()}}, upsert=True)
    return {"ok": True}


# ---------------- Pipeline ----------------
class DealReq(BaseModel):
    stage: Literal[tuple(STAGES)]
    amount_usd: Optional[int] = Field(None, ge=0, le=10_000_000_000)


@api_router.get("/crm/pipeline")
async def get_pipeline(user: User = Depends(_member)):
    me = await _company(user)
    deals = await db.crm_deals.find({"profile_id": me["profile_id"]}, {"_id": 0}).sort("updated_at", -1).to_list(500)
    return {"stages": STAGES, "deals": deals}


@api_router.put("/crm/pipeline/{provider_id}")
async def set_deal(provider_id: str, req: DealReq, user: User = Depends(_member)):
    me = await _company(user)
    cp = await db.capital_providers.find_one({"provider_id": provider_id, "status": "approved"}, {"_id": 0, "name": 1, "category": 1})
    if not cp:
        raise HTTPException(404, "Provider not found")
    await db.crm_deals.update_one({"profile_id": me["profile_id"], "provider_id": provider_id},
                                  {"$set": {"stage": req.stage, "amount_usd": req.amount_usd, "provider": cp["name"], "category": cp["category"],
                                            "updated_at": _now().isoformat()}, "$setOnInsert": {"created_at": _now().isoformat()}}, upsert=True)
    if req.stage in ("Funded", "Passed"):
        await db.crm_enrollments.update_many({"profile_id": me["profile_id"], "provider_id": provider_id, "status": "active"},
                                             {"$set": {"status": "stopped", "stop_reason": f"Deal marked {req.stage}"}})
    return {"ok": True}


@api_router.delete("/crm/pipeline/{provider_id}")
async def remove_deal(provider_id: str, user: User = Depends(_member)):
    me = await _company(user)
    await db.crm_deals.delete_one({"profile_id": me["profile_id"], "provider_id": provider_id})
    return {"ok": True}


# ---------------- Sequences ----------------
class Step(BaseModel):
    day_offset: int = Field(..., ge=0, le=90)
    subject: str = Field(..., min_length=2, max_length=140)
    body: str = Field(..., min_length=10, max_length=4000)


class SequenceReq(BaseModel):
    name: str = Field(..., min_length=1, max_length=60)
    steps: List[Step] = Field(..., min_length=1, max_length=6)


@api_router.get("/crm/sequences")
async def list_sequences(user: User = Depends(_member)):
    me = await _company(user)
    seqs = await db.crm_sequences.find({"profile_id": me["profile_id"]}, {"_id": 0}).sort("created_at", -1).to_list(30)
    enr = await db.crm_enrollments.find({"profile_id": me["profile_id"]}, {"_id": 0, "token": 0}).sort("created_at", -1).to_list(300)
    return {"sequences": seqs, "enrollments": enr}


@api_router.post("/crm/sequences")
async def create_sequence(req: SequenceReq, user: User = Depends(_member)):
    me = await _company(user)
    steps = sorted([s.model_dump() for s in req.steps], key=lambda s: s["day_offset"])
    doc = {"sequence_id": f"sq_{uuid.uuid4().hex[:10]}", "profile_id": me["profile_id"], "name": req.name, "steps": steps, "created_at": _now().isoformat()}
    await db.crm_sequences.insert_one(dict(doc))
    return doc


@api_router.delete("/crm/sequences/{sequence_id}")
async def delete_sequence(sequence_id: str, user: User = Depends(_member)):
    me = await _company(user)
    r = await db.crm_sequences.delete_one({"sequence_id": sequence_id, "profile_id": me["profile_id"]})
    if r.deleted_count:
        await db.crm_enrollments.update_many({"sequence_id": sequence_id, "profile_id": me["profile_id"], "status": {"$in": ["active", "sending"]}},
                                             {"$set": {"status": "stopped", "stop_reason": "Sequence deleted"}})
    return {"ok": True}


def _unsub_token(enrollment_id: str) -> str:
    return hmac.new(os.environ["WEBHOOK_CRON_SECRET"].encode(), enrollment_id.encode(), hashlib.sha256).hexdigest()[:32]


@api_router.post("/crm/sequences/{sequence_id}/enroll/{provider_id}")
async def enroll(sequence_id: str, provider_id: str, user: User = Depends(_member)):
    me = await _company(user)
    seq = await db.crm_sequences.find_one({"sequence_id": sequence_id, "profile_id": me["profile_id"]}, {"_id": 0})
    if not seq:
        raise HTTPException(404, "Sequence not found")
    cp = await _approved_provider(me, provider_id)
    email = ((cp.get("contact") or {}).get("email") or {}).get("value")
    if not email:
        raise HTTPException(400, "This provider has no published email address")
    if await db.crm_suppressions.find_one({"email": email.lower()}):
        raise HTTPException(400, "This investor has unsubscribed from outreach emails")
    eid = f"en_{uuid.uuid4().hex[:12]}"
    now = _now()
    try:
        await db.crm_enrollments.insert_one({"enrollment_id": eid, "profile_id": me["profile_id"], "user_id": user.user_id, "reply_to": user.email,
                                         "company": me["name"], "sequence_id": sequence_id, "sequence": seq["name"], "provider_id": provider_id,
                                         "provider": cp["name"], "to": email, "step": 0, "status": "active",
                                         "next_at": (now + timedelta(days=seq["steps"][0]["day_offset"])).isoformat(),
                                         "sent": [], "created_at": now.isoformat()})
    except DuplicateKeyError:
        raise HTTPException(409, "This investor is already in an active sequence")
    await db.crm_deals.update_one({"profile_id": me["profile_id"], "provider_id": provider_id},
                                  {"$setOnInsert": {"provider": cp["name"], "category": cp["category"], "created_at": now.isoformat()},
                                   "$set": {"updated_at": now.isoformat()}}, upsert=True)
    await db.crm_deals.update_one({"profile_id": me["profile_id"], "provider_id": provider_id, "stage": {"$in": [None, "Prospect"]}},
                                  {"$set": {"stage": "Contacted"}})
    asyncio.create_task(send_due())
    return {"enrollment_id": eid}


@api_router.post("/crm/enrollments/{enrollment_id}/stop")
async def stop_enrollment(enrollment_id: str, user: User = Depends(_member)):
    me = await _company(user)
    await db.crm_enrollments.update_one({"enrollment_id": enrollment_id, "profile_id": me["profile_id"], "status": "active"},
                                        {"$set": {"status": "stopped", "stop_reason": "Stopped by you (e.g. they replied)"}})
    return {"ok": True}


def _outreach_html(e: dict, step: dict) -> str:
    body = "".join(f'<p style="margin:0 0 12px;color:#222;font-size:14px;line-height:1.5">{html_escape(p)}</p>' for p in step["body"].split("\n") if p.strip())
    unsub = f"{email_site()}/api/crm/unsubscribe/{e['enrollment_id']}?t={_unsub_token(e['enrollment_id'])}"
    return (f'<div style="font-family:Arial,sans-serif;padding:24px;background:#fff">{body}'
            f'<p style="font-size:11px;color:#888;margin-top:24px">Sent by {html_escape(e["company"])} through WALL STREET TERMINAL after an approved '
            f'introduction. Reply to this email to reach them directly. <a href="{html_escape(unsub)}" style="color:#888">Unsubscribe</a></p></div>')


async def send_due() -> int:
    sent = 0
    now = _now()
    async for e in db.crm_enrollments.find({"status": "active", "next_at": {"$lte": now.isoformat()}}, {"_id": 0}).limit(200):
        claimed = await db.crm_enrollments.find_one_and_update({"enrollment_id": e["enrollment_id"], "step": e["step"], "status": "active"},
                                                               {"$set": {"status": "sending"}})
        if not claimed:
            continue
        seq = await db.crm_sequences.find_one({"sequence_id": e["sequence_id"]}, {"_id": 0})
        if not seq or e["step"] >= len(seq["steps"]) or await db.crm_suppressions.find_one({"email": e["to"].lower()}):
            await db.crm_enrollments.update_one({"enrollment_id": e["enrollment_id"]}, {"$set": {"status": "stopped", "stop_reason": "Unsubscribed or sequence removed"}})
            continue
        step = seq["steps"][e["step"]]
        try:
            await mailer.send_email(to=e["to"], subject=step["subject"], html=_outreach_html(e, step), reply_to=e["reply_to"])
        except Exception as ex:
            logger.warning(f"Outreach {e['enrollment_id']} step {e['step']} not sent: {ex}")
            await db.crm_enrollments.update_one({"enrollment_id": e["enrollment_id"]},
                                                {"$set": {"status": "active", "next_at": (now + timedelta(hours=1)).isoformat(), "last_error": str(ex)[:200]}})
            continue
        nxt = e["step"] + 1
        upd = {"step": nxt, "status": "completed" if nxt >= len(seq["steps"]) else "active", "last_error": None}
        if nxt < len(seq["steps"]):
            upd["next_at"] = (datetime.fromisoformat(e["created_at"]) + timedelta(days=seq["steps"][nxt]["day_offset"])).isoformat()
            upd["next_at"] = max(upd["next_at"], (now + timedelta(hours=12)).isoformat())
        await db.crm_enrollments.update_one({"enrollment_id": e["enrollment_id"]},
                                            {"$set": upd, "$push": {"sent": {"step": e["step"], "subject": step["subject"], "at": now.isoformat()}}})
        sent += 1
        await asyncio.sleep(0.5)
    return sent


@api_router.get("/crm/unsubscribe/{enrollment_id}", response_class=HTMLResponse)
async def unsubscribe(enrollment_id: str, t: str = ""):
    if not hmac.compare_digest(t, _unsub_token(enrollment_id)):
        raise HTTPException(404, "Link not valid")
    e = await db.crm_enrollments.find_one({"enrollment_id": enrollment_id}, {"_id": 0, "to": 1})
    if e:
        await db.crm_suppressions.update_one({"email": e["to"].lower()}, {"$set": {"email": e["to"].lower(), "at": _now().isoformat()}}, upsert=True)
        await db.crm_enrollments.update_many({"to": e["to"], "status": "active"}, {"$set": {"status": "stopped", "stop_reason": "Investor unsubscribed"}})
    return "<html><body style='font-family:Arial;background:#000;color:#fff;padding:40px'><h2>You're unsubscribed</h2><p>You won't receive more outreach emails sent through Wall Street Terminal.</p></body></html>"


async def _run_outreach(run_key: str):
    try:
        await _finish_run(run_key, "done", sent=await send_due())
    except Exception as e:
        await _finish_run(run_key, "failed", error=str(e)[:300])


@api_router.post("/cron/crm-outreach")
async def cron_outreach(request: Request, background_tasks: BackgroundTasks):
    # Cron endpoints must ack 2xx immediately; enqueue/background the actual work.
    _check_cron(request)
    run_key = f"crm-outreach:{_now():%Y-%m-%dT%H}"
    if not await _claim_run(run_key):
        return {"accepted": True, "duplicate": True}
    background_tasks.add_task(_run_outreach, run_key)
    return {"accepted": True}


# ---------------- Meetings ----------------
class MeetingReq(BaseModel):
    starts_at: datetime
    duration_min: int = Field(30, ge=15, le=240)
    location: str = Field(..., min_length=2, max_length=300)
    agenda: str = Field("", max_length=1500)


@api_router.get("/crm/meetings")
async def list_meetings(user: User = Depends(_member)):
    me = await _company(user)
    return {"meetings": await db.crm_meetings.find({"profile_id": me["profile_id"]}, {"_id": 0}).sort("starts_at", 1).to_list(200)}


def _meeting_html(m: dict, for_investor: bool) -> str:
    when = datetime.fromisoformat(m["starts_at"]).strftime("%A, %B %d, %Y at %H:%M UTC")
    who = m["company"] if for_investor else m["provider"]
    status = "CANCELED: " if m["status"] == "canceled" else ""
    return (f'<div style="font-family:Arial,sans-serif;padding:24px;background:#fff;color:#222">'
            f'<h2 style="margin:0 0 12px">{status}Meeting with {html_escape(who)}</h2>'
            f'<p><b>When:</b> {when} ({m["duration_min"]} min)<br><b>Where:</b> {html_escape(m["location"])}</p>'
            f'<p style="white-space:pre-wrap">{html_escape(m["agenda"])}</p>'
            f'<p style="font-size:11px;color:#888">Scheduled through WALL STREET TERMINAL. Reply to reach {html_escape(who)} directly.</p></div>')


async def _notify_meeting(m: dict):
    subj = f"{'Canceled: ' if m['status'] == 'canceled' else ''}Meeting — {m['company']} × {m['provider']}"
    for to, inv, reply in ((m["investor_email"], True, m["company_email"]), (m["company_email"], False, m["investor_email"])):
        try:
            await mailer.send_email(to=to, subject=subj[:150], html=_meeting_html(m, inv), reply_to=reply)
        except Exception as e:
            logger.warning(f"Meeting email to {to} failed: {e}")


@api_router.post("/crm/meetings/{provider_id}")
async def schedule_meeting(provider_id: str, req: MeetingReq, user: User = Depends(_member)):
    me = await _company(user)
    cp = await _approved_provider(me, provider_id)
    email = ((cp.get("contact") or {}).get("email") or {}).get("value")
    if not email:
        raise HTTPException(400, "This provider has no published email address to send the invite to")
    start = req.starts_at if req.starts_at.tzinfo else req.starts_at.replace(tzinfo=timezone.utc)
    if start <= _now():
        raise HTTPException(400, "Pick a time in the future")
    m = {"meeting_id": f"mt_{uuid.uuid4().hex[:10]}", "profile_id": me["profile_id"], "company": me["name"], "company_email": user.email,
         "provider_id": provider_id, "provider": cp["name"], "investor_email": email, "starts_at": start.astimezone(timezone.utc).isoformat(),
         "duration_min": req.duration_min, "location": req.location, "agenda": req.agenda, "status": "scheduled", "created_at": _now().isoformat()}
    await db.crm_meetings.insert_one(dict(m))
    await db.crm_deals.update_one({"profile_id": me["profile_id"], "provider_id": provider_id},
                                  {"$set": {"stage": "Meeting", "provider": cp["name"], "category": cp["category"], "updated_at": _now().isoformat()},
                                   "$setOnInsert": {"created_at": _now().isoformat()}}, upsert=True)
    asyncio.create_task(_notify_meeting(m))
    return m


@api_router.post("/crm/meetings/{meeting_id}/cancel")
async def cancel_meeting(meeting_id: str, user: User = Depends(_member)):
    me = await _company(user)
    m = await db.crm_meetings.find_one_and_update({"meeting_id": meeting_id, "profile_id": me["profile_id"], "status": "scheduled"},
                                                  {"$set": {"status": "canceled"}}, projection={"_id": 0})
    if not m:
        raise HTTPException(404, "Meeting not found")
    m["status"] = "canceled"
    asyncio.create_task(_notify_meeting(m))
    return {"ok": True}


@api_router.on_event("startup")
async def crm_indexes():
    await db.crm_deals.create_index([("profile_id", 1), ("provider_id", 1)], unique=True)
    await db.crm_notes.create_index([("profile_id", 1), ("provider_id", 1)], unique=True)
    await db.crm_enrollments.create_index([("status", 1), ("next_at", 1)])
    await db.crm_enrollments.create_index([("profile_id", 1), ("provider_id", 1)], unique=True, name="one_live_enrollment",
                                          partialFilterExpression={"status": {"$in": ["active", "sending"]}})
    await db.crm_enrollments.update_many({"status": "sending"}, {"$set": {"status": "active"}})
