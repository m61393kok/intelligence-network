"""Match prospects' email replies (Gmail / Outlook via Emergent connectors) to Buyer Finder leads."""
import asyncio
import base64
import logging
import os
import re
import time
from datetime import datetime, timedelta, timezone
from email.utils import parseaddr, parsedate_to_datetime

import httpx
from fastapi import Depends, HTTPException
from pydantic import BaseModel, Field
from pymongo.errors import DuplicateKeyError

from server import api_router, db, User, require_admin, _parse_llm_json

logger = logging.getLogger(__name__)
CONNECTORS_BASE = (os.environ.get("INTEGRATION_PROXY_URL") or "").strip() or "https://integrations.emergentagent.com"
_tokens: dict = {}
_sync_lock = asyncio.Lock()


class ConnectorError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


async def provider_token(connection_id: str, fresh: bool = False) -> str:
    token, expires = _tokens.get(connection_id, ("", 0.0))
    if token and not fresh and time.time() < expires - 60:
        return token
    async with httpx.AsyncClient(timeout=15) as c:
        r = await c.post(CONNECTORS_BASE.rstrip("/") + "/connectors/v2/access-token",
                         headers={"Authorization": f"Bearer {os.environ['EMERGENT_LLM_KEY']}"}, json={"connection_id": connection_id})
    body = r.json()
    if r.status_code != 200:
        raise ConnectorError(body.get("code", "provider_error"), body.get("message", r.text[:200]))
    try:
        exp = datetime.fromisoformat(body["expires_at"].replace("Z", "+00:00")).timestamp()
    except (KeyError, AttributeError, ValueError):
        exp = time.time() + 300
    _tokens[connection_id] = (body["access_token"], exp)
    return body["access_token"]


async def call_provider(connection_id: str, method: str, url: str, **kw) -> httpx.Response:
    for fresh in (False, True):
        token = await provider_token(connection_id, fresh=fresh)
        async with httpx.AsyncClient(timeout=30) as c:
            r = await c.request(method, url, headers={**kw.pop("headers", {}), "Authorization": f"Bearer {token}"}, **kw)
        if r.status_code != 401:
            return r
    return r


def _mailboxes() -> dict:
    return {k: v.strip() for k, v in (("gmail", os.environ.get("GMAIL_CONNECTION_ID", "")), ("outlook", os.environ.get("OUTLOOK_CONNECTION_ID", ""))) if v.strip()}


QUOTE_RE = re.compile(r"(\n>|\nOn .{5,200}wrote:|\n-{2,}\s*Original Message|\nFrom: .+\nSent: |\n_{5,})", re.I)


def strip_quoted(text: str) -> str:
    text = (text or "").replace("\r\n", "\n")
    m = QUOTE_RE.search(text)
    return (text[:m.start()] if m else text).strip()[:4000]


AUTO_SENDER = re.compile(r"(no-?reply|do-?not-?reply|mailer-daemon|postmaster|notifications?@|bounce)", re.I)


def _automated(sender: str, headers: dict) -> bool:
    auto = (headers.get("auto-submitted") or "no").lower() != "no"
    return bool(AUTO_SENDER.search(sender or "")) or auto or "list-unsubscribe" in headers or (headers.get("precedence") or "").lower() in ("bulk", "list", "auto_reply")


def _b64(s: str) -> str:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4)).decode("utf-8", "replace")


def _gmail_text(payload: dict) -> str:
    if payload.get("mimeType") == "text/plain" and payload.get("body", {}).get("data"):
        return _b64(payload["body"]["data"])
    for part in payload.get("parts", []) or []:
        t = _gmail_text(part)
        if t:
            return t
    if payload.get("mimeType") == "text/html" and payload.get("body", {}).get("data"):
        return re.sub(r"<[^>]+>", " ", _b64(payload["body"]["data"]))
    return ""


async def _gmail_fetch(cid: str, emails: list, since: datetime) -> list:
    out = []
    base = "https://gmail.googleapis.com/gmail/v1/users/me/messages"
    for i in range(0, len(emails), 20):
        q = f"from:({' OR '.join(emails[i:i + 20])}) after:{int(since.timestamp())}"
        r = await call_provider(cid, "GET", base, params={"q": q, "maxResults": 50})
        if r.status_code >= 400:
            raise ConnectorError("provider_error", f"Gmail {r.status_code}: {r.text[:150]}")
        sem = asyncio.Semaphore(6)

        async def one(mid):
            async with sem:
                resp = await call_provider(cid, "GET", f"{base}/{mid}", params={"format": "full"})
            if resp.status_code >= 400:
                logger.warning(f"Gmail message {mid} skipped: {resp.status_code}")
                return None
            m = resp.json()
            h = {x["name"].lower(): x["value"] for x in m.get("payload", {}).get("headers", [])}
            try:
                at = parsedate_to_datetime(h.get("date")).astimezone(timezone.utc).isoformat()
            except (TypeError, ValueError):
                at = datetime.fromtimestamp(int(m.get("internalDate", 0)) / 1000, timezone.utc).isoformat()
            return {"id": f"gmail:{m['id']}", "from": parseaddr(h.get("from", ""))[1].lower(), "subject": h.get("subject", ""),
                    "received_at": at, "body": strip_quoted(_gmail_text(m.get("payload", {}))) or m.get("snippet", ""), "thread_id": m.get("threadId"),
                    "automated": _automated(h.get("from", ""), h)}
        out += [x for x in await asyncio.gather(*(one(x["id"]) for x in r.json().get("messages", [])), return_exceptions=True) if isinstance(x, dict)]
    return out


async def _outlook_fetch(cid: str, emails: list, since: datetime) -> list:
    out = []
    wanted = set(emails)
    url = "https://graph.microsoft.com/v1.0/me/messages"
    params = {"$filter": f"receivedDateTime ge {since.strftime('%Y-%m-%dT%H:%M:%SZ')}", "$orderby": "receivedDateTime desc", "$top": 100,
              "$select": "id,subject,from,receivedDateTime,body,conversationId"}
    for _ in range(5):
        r = await call_provider(cid, "GET", url, params=params, headers={"Prefer": 'outlook.body-content-type="text"'})
        if r.status_code >= 400:
            raise ConnectorError("provider_error", f"Outlook {r.status_code}: {r.text[:150]}")
        d = r.json()
        for m in d.get("value", []):
            sender = ((m.get("from") or {}).get("emailAddress") or {}).get("address", "").lower()
            if sender in wanted:
                out.append({"id": f"outlook:{m['id']}", "from": sender, "subject": m.get("subject", ""), "received_at": m.get("receivedDateTime"),
                            "body": strip_quoted((m.get("body") or {}).get("content", "")), "thread_id": m.get("conversationId"),
                            "automated": _automated(sender, {})})
        if not d.get("@odata.nextLink"):
            break
        url, params = d["@odata.nextLink"], None
    return out


async def _summarize(lead: dict, body: str) -> dict:
    from .service import _llm
    try:
        return _parse_llm_json(await _llm(
            "You summarise B2B prospect email replies for a salesperson. Be factual; use only what the email says.",
            f"Prospect request: {lead.get('requested')}\nTheir reply:\n{body[:3000]}\n\n"
            'Return ONLY JSON: {"summary": one sentence, "sentiment": "positive"|"neutral"|"negative", "next_step": one short sentence}')) or {}
    except Exception as e:
        logger.warning(f"Reply summary failed: {e}")
        return {}


async def sync_replies() -> dict:
    boxes = _mailboxes()
    if not boxes:
        return {"checked": [], "new": 0, "errors": {"mailbox": "No Gmail or Outlook connected"}}
    async with _sync_lock:
        leads = await db.bf_leads.find({"contact_email": {"$nin": [None, ""]}, "status": {"$ne": "archived"}},
                                       {"_id": 0, "lead_id": 1, "contact_email": 1, "status": 1, "requested": 1, "found_at": 1}).to_list(2000)
        by_email = {}
        for lead in leads:
            by_email.setdefault(lead["contact_email"].lower(), []).append(lead)
        state = await db.site_settings.find_one({"name": "bf_mail_sync"}) or {}
        cursors = dict(state.get("cursors") or {})
        started = datetime.now(timezone.utc).isoformat()
        new, errors = 0, {}
        for provider, cid in boxes.items():
            if not by_email:
                break
            last = cursors.get(provider) or state.get("last_at")
            since = datetime.fromisoformat(last) - timedelta(hours=1) if last else datetime.now(timezone.utc) - timedelta(days=30)
            try:
                msgs = await (_gmail_fetch if provider == "gmail" else _outlook_fetch)(cid, list(by_email), since)
            except Exception as e:
                errors[provider] = getattr(e, "code", "") + ": " + str(e)[:150]
                continue
            cursors[provider] = started
            for m in msgs:
                for lead in by_email.get(m["from"], []):
                    if m["received_at"] and m["received_at"] < lead["found_at"][:19]:
                        continue
                    doc = {"reply_id": f"{m['id']}:{lead['lead_id']}", "lead_id": lead["lead_id"], "provider": provider, "from": m["from"],
                           "subject": m["subject"], "received_at": m["received_at"], "body": m["body"], "thread_id": m["thread_id"], "read": False,
                           "automated": m.get("automated", False)}
                    try:
                        await db.bf_replies.insert_one(doc)
                    except DuplicateKeyError:
                        continue
                    new += 1
                    if doc["automated"]:
                        continue
                    s = await _summarize(lead, m["body"])
                    await db.bf_replies.update_one({"reply_id": doc["reply_id"]}, {"$set": {k: s.get(k) for k in ("summary", "sentiment", "next_step")}})
                    await db.bf_leads.update_one({"lead_id": lead["lead_id"]}, {"$set": {"last_reply_at": m["received_at"]}, "$inc": {"reply_count": 1}})
                    await db.bf_leads.update_one({"lead_id": lead["lead_id"], "status": {"$in": ["new", "contacted"]}}, {"$set": {"status": "replied"}})
        now = datetime.now(timezone.utc).isoformat()
        await db.site_settings.update_one({"name": "bf_mail_sync"}, {"$set": {"name": "bf_mail_sync", "last_at": now, "cursors": cursors, "errors": errors, "new": new}}, upsert=True)
        return {"checked": list(boxes), "new": new, "errors": errors, "at": now}


async def ensure_indexes():
    await db.bf_replies.create_index("reply_id", unique=True)
    await db.bf_replies.create_index([("lead_id", 1), ("received_at", -1)])


@api_router.get("/buyer-finder/mailbox")
async def bf_mailbox(user: User = Depends(require_admin)):
    state = await db.site_settings.find_one({"name": "bf_mail_sync"}, {"_id": 0}) or {}
    return {"connected": list(_mailboxes()), "last_sync_at": state.get("last_at"), "last_errors": state.get("errors") or {}, "last_new": state.get("new", 0)}


@api_router.post("/buyer-finder/mailbox/sync")
async def bf_mailbox_sync(user: User = Depends(require_admin)):
    if not _mailboxes():
        raise HTTPException(400, "Connect Gmail or Outlook first")
    await ensure_indexes()
    return await sync_replies()


@api_router.get("/buyer-finder/leads/{lead_id}/replies")
async def bf_lead_replies(lead_id: str, user: User = Depends(require_admin)):
    items = await db.bf_replies.find({"lead_id": lead_id}, {"_id": 0}).sort("received_at", -1).to_list(100)
    await db.bf_replies.update_many({"lead_id": lead_id, "read": False}, {"$set": {"read": True}})
    return {"replies": items}


async def _gmail_create_draft(cid: str, to: str, subject: str, body: str, draft_id: str = None) -> dict:
    payload = {"message": {"raw": _raw_email(to, subject, body)}}
    base = "https://gmail.googleapis.com/gmail/v1/users/me/drafts"
    r = await call_provider(cid, "PUT", f"{base}/{draft_id}", json={"id": draft_id, **payload}) if draft_id else None
    if r is None or r.status_code == 404:
        r = await call_provider(cid, "POST", base, json=payload)
    if r.status_code >= 400:
        raise HTTPException(502, f"Gmail couldn't save the draft ({r.status_code})")
    return r.json()


async def draft_due_follow_ups() -> int:
    cid = _mailboxes().get("gmail")
    if not cid:
        return 0
    now = datetime.now(timezone.utc).isoformat()
    due = await db.bf_leads.find({"follow_up_status": "scheduled", "follow_up_at": {"$lte": now}, "contact_email": {"$nin": [None, ""]},
                                  "outreach.follow_up": {"$nin": [None, ""]}, "outreach.approved_at": {"$nin": [None, ""]}, "outreach.follow_up_draft_id": {"$exists": False},
                                  "status": {"$nin": ["replied", "won", "lost", "archived"]}}, {"_id": 0}).to_list(50)
    made = 0
    for lead in due:
        o = lead["outreach"]
        subject = o.get("email_subject") or "Following up"
        try:
            d = await _gmail_create_draft(cid, lead["contact_email"], subject if subject.lower().startswith("re:") else f"Re: {subject}", o["follow_up"])
        except Exception as e:
            logger.warning(f"Follow-up draft failed for {lead['lead_id']}: {e}")
            continue
        await db.bf_leads.update_one({"lead_id": lead["lead_id"]}, {"$set": {"outreach.follow_up_draft_id": d["id"], "outreach.follow_up_draft_at": now}})
        made += 1
    return made


def _raw_email(to: str, subject: str, body: str) -> str:
    from email.message import EmailMessage
    msg = EmailMessage()
    msg["To"], msg["Subject"] = to, subject
    msg.set_content(body)
    return base64.urlsafe_b64encode(msg.as_bytes()).decode()


async def save_gmail_draft(lead: dict) -> dict:
    cid = _mailboxes().get("gmail")
    if not cid:
        raise HTTPException(400, "Connect Gmail first")
    o = lead.get("outreach") or {}
    if not lead.get("contact_email"):
        raise HTTPException(400, "This lead has no public email address")
    if not o.get("approved_at"):
        raise HTTPException(400, "Approve the outreach first")
    d = await _gmail_create_draft(cid, lead["contact_email"], o.get("email_subject") or "Hello", o.get("email") or "", o.get("gmail_draft_id"))
    info = {"outreach.gmail_draft_id": d["id"], "outreach.gmail_message_id": d.get("message", {}).get("id"),
            "outreach.gmail_draft_at": datetime.now(timezone.utc).isoformat()}
    await db.bf_leads.update_one({"lead_id": lead["lead_id"]}, {"$set": info})
    return {"draft_id": d["id"], "url": f"https://mail.google.com/mail/u/0/#drafts?compose={d.get('message', {}).get('id', '')}"}


@api_router.post("/buyer-finder/leads/{lead_id}/gmail-draft")
async def bf_gmail_draft(lead_id: str, user: User = Depends(require_admin)):
    lead = await db.bf_leads.find_one({"lead_id": lead_id}, {"_id": 0})
    if not lead:
        raise HTTPException(404, "Lead not found")
    return await save_gmail_draft(lead)


class MeetingReq(BaseModel):
    start: datetime
    duration_min: int = Field(30, ge=15, le=240)
    title: str = Field("", max_length=150)
    notes: str = Field("", max_length=2000)
    invite_buyer: bool = False


@api_router.post("/buyer-finder/leads/{lead_id}/meeting")
async def bf_book_meeting(lead_id: str, req: MeetingReq, user: User = Depends(require_admin)):
    cid = os.environ.get("GCAL_CONNECTION_ID", "").strip()
    if not cid:
        raise HTTPException(400, "Connect Google Calendar first")
    lead = await db.bf_leads.find_one({"lead_id": lead_id}, {"_id": 0, "keys": 0})
    if not lead:
        raise HTTPException(404, "Lead not found")
    if req.invite_buyer and not lead.get("contact_email"):
        raise HTTPException(400, "This lead has no public email to invite")
    start = req.start if req.start.tzinfo else req.start.replace(tzinfo=timezone.utc)
    who = lead.get("company") or lead.get("full_name") or lead.get("author") or "Buyer"
    event = {"summary": req.title or f"Wall Street Terminal × {who}",
             "description": "\n\n".join(x for x in (req.notes, f"Their request: {lead.get('requested') or ''}", f"Source: {lead.get('post_url')}",
                                                    f"Lead: {os.environ.get('SITE_URL', '').rstrip('/')}/services/buyer-finder?lead={lead_id}") if x),
             "start": {"dateTime": start.isoformat()}, "end": {"dateTime": (start + timedelta(minutes=req.duration_min)).isoformat()},
             "conferenceData": {"createRequest": {"requestId": f"{lead_id}-{int(time.time())}", "conferenceSolutionKey": {"type": "hangoutsMeet"}}},
             "attendees": [{"email": lead["contact_email"]}] if req.invite_buyer else []}
    old = (lead.get("meeting") or {}).get("event_id")
    base = "https://www.googleapis.com/calendar/v3/calendars/primary/events"
    params = {"conferenceDataVersion": 1, "sendUpdates": "all" if req.invite_buyer else "none"}
    r = await call_provider(cid, "PATCH", f"{base}/{old}", params=params, json=event) if old else None
    if r is None or r.status_code in (404, 410):
        r = await call_provider(cid, "POST", base, params=params, json=event)
    if r.status_code >= 400:
        raise HTTPException(502, f"Google Calendar couldn't book it ({r.status_code})")
    e = r.json()
    meeting = {"event_id": e["id"], "html_link": e.get("htmlLink"), "meet_link": e.get("hangoutLink"), "start": event["start"]["dateTime"],
               "end": event["end"]["dateTime"], "invited": req.invite_buyer, "booked_at": datetime.now(timezone.utc).isoformat()}
    upd = {"meeting": meeting}
    if lead.get("status") in ("new", "contacted", "replied"):
        upd["status"] = "meeting"
    await db.bf_leads.update_one({"lead_id": lead_id}, {"$set": upd})
    return meeting


@api_router.delete("/buyer-finder/leads/{lead_id}/meeting")
async def bf_cancel_meeting(lead_id: str, user: User = Depends(require_admin)):
    lead = await db.bf_leads.find_one({"lead_id": lead_id}, {"meeting": 1})
    m = (lead or {}).get("meeting")
    if not m:
        raise HTTPException(404, "No meeting booked")
    r = await call_provider(os.environ["GCAL_CONNECTION_ID"].strip(), "DELETE",
                            f"https://www.googleapis.com/calendar/v3/calendars/primary/events/{m['event_id']}",
                            params={"sendUpdates": "all" if m.get("invited") else "none"})
    if r.status_code >= 400 and r.status_code not in (404, 410):
        raise HTTPException(502, f"Google Calendar couldn't cancel it ({r.status_code})")
    await db.bf_leads.update_one({"lead_id": lead_id}, {"$unset": {"meeting": ""}})
    return {"ok": True}
