"""Buyer self-booking (public link per lead) and morning meeting reminders, on the owner's Google Calendar."""
import asyncio
import logging
import os
import secrets
import time
from datetime import datetime, timedelta, timezone
from html import escape
from zoneinfo import ZoneInfo

from fastapi import Depends, HTTPException, Request
from pydantic import BaseModel, EmailStr, Field

import mailer
from server import api_router, db, User, require_admin, _email_shell, _check_cron, email_site
from .mailbox import call_provider

logger = logging.getLogger(__name__)
CAL = "https://www.googleapis.com/calendar/v3"
DEFAULTS = {"start_hour": 9, "end_hour": 17, "duration_min": 30, "timezone": "America/New_York", "days_ahead": 14,
            "weekdays": [0, 1, 2, 3, 4], "block_us_holidays": True}
TZ = ZoneInfo(DEFAULTS["timezone"])


async def settings() -> dict:
    doc = await db.site_settings.find_one({"name": "bf_booking"}, {"_id": 0, "name": 0}) or {}
    return {**DEFAULTS, **doc}


def _nth(year, month, weekday, n):
    from datetime import date
    if n > 0:
        d = date(year, month, 1)
        d += timedelta(days=(weekday - d.weekday()) % 7)
        return d + timedelta(weeks=n - 1)
    d = date(year, month + 1, 1) - timedelta(days=1) if month < 12 else date(year, 12, 31)
    return d - timedelta(days=(d.weekday() - weekday) % 7)


def us_holidays(year: int) -> dict:
    from datetime import date

    def observed(d):
        return d - timedelta(days=1) if d.weekday() == 5 else d + timedelta(days=1) if d.weekday() == 6 else d
    fixed = {"New Year's Day": date(year, 1, 1), "Juneteenth": date(year, 6, 19), "Independence Day": date(year, 7, 4),
             "Veterans Day": date(year, 11, 11), "Christmas Day": date(year, 12, 25)}
    out = {observed(d): n for n, d in fixed.items()}
    out.update({_nth(year, 1, 0, 3): "Martin Luther King Jr. Day", _nth(year, 2, 0, 3): "Washington's Birthday", _nth(year, 5, 0, -1): "Memorial Day",
                _nth(year, 9, 0, 1): "Labor Day", _nth(year, 10, 0, 2): "Columbus Day", _nth(year, 11, 3, 4): "Thanksgiving Day"})
    out[observed(date(year + 1, 1, 1))] = "New Year's Day"
    return out


def _cid() -> str:
    cid = os.environ.get("GCAL_CONNECTION_ID", "").strip()
    if not cid:
        raise HTTPException(503, "Booking is not available right now")
    return cid


async def booking_link(lead_id: str) -> str:
    lead = await db.bf_leads.find_one({"lead_id": lead_id}, {"booking_token": 1})
    token = (lead or {}).get("booking_token")
    if not token:
        token = secrets.token_urlsafe(16)
        await db.bf_leads.update_one({"lead_id": lead_id}, {"$set": {"booking_token": token}})
    return f"{email_site()}/book/{token}"


async def _busy(start: datetime, end: datetime) -> list:
    r = await call_provider(_cid(), "POST", f"{CAL}/freeBusy", json={"timeMin": start.isoformat(), "timeMax": end.isoformat(), "items": [{"id": "primary"}]})
    if r.status_code >= 400:
        raise HTTPException(502, "Calendar is unavailable — please try again shortly")
    return [(datetime.fromisoformat(b["start"].replace("Z", "+00:00")), datetime.fromisoformat(b["end"].replace("Z", "+00:00")))
            for b in r.json().get("calendars", {}).get("primary", {}).get("busy", [])]


def free_slots(busy: list, now: datetime, cfg: dict = DEFAULTS) -> list:
    slots, tz, dur = [], ZoneInfo(cfg["timezone"]), cfg["duration_min"]
    day = now.astimezone(tz).date()
    hol = {**us_holidays(day.year), **us_holidays(day.year + 1)} if cfg["block_us_holidays"] else {}
    for i in range(cfg["days_ahead"] + 1):
        d = day + timedelta(days=i)
        if d.weekday() not in cfg["weekdays"] or d in hol:
            continue
        midnight = datetime(d.year, d.month, d.day, tzinfo=tz)
        t, end_of_day = midnight + timedelta(hours=cfg["start_hour"]), midnight + timedelta(hours=cfg["end_hour"])
        while t + timedelta(minutes=dur) <= end_of_day:
            s, e = t.astimezone(timezone.utc), (t + timedelta(minutes=dur)).astimezone(timezone.utc)
            if s > now + timedelta(hours=12) and not any(bs < e and be > s for bs, be in busy):
                slots.append(s.isoformat())
            t += timedelta(minutes=dur)
    return slots


async def _lead_by_token(token: str) -> dict:
    lead = await db.bf_leads.find_one({"booking_token": token, "status": {"$nin": ["archived", "lost"]}}, {"_id": 0, "keys": 0, "text": 0})
    if not lead:
        raise HTTPException(404, "This booking link is no longer active")
    return lead


@api_router.get("/public/booking/{token}")
async def public_booking(token: str):
    lead = await _lead_by_token(token)
    profile = await db.bf_profiles.find_one({"profile_id": lead["profile_id"]}, {"_id": 0, "company_name": 1})
    cfg = await settings()
    base = {"company": (profile or {}).get("company_name", "Wall Street Terminal"), "duration_min": cfg["duration_min"], "timezone": cfg["timezone"]}
    m = lead.get("meeting")
    if m and m.get("start", "") > datetime.now(timezone.utc).isoformat():
        return {**base, "booked": {"start": m["start"], "meet_link": m.get("meet_link")}, "slots": []}
    now = datetime.now(timezone.utc)
    return {**base, "booked": None, "slots": free_slots(await _busy(now, now + timedelta(days=cfg["days_ahead"] + 1)), now, cfg)}


class BookReq(BaseModel):
    start: datetime
    name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    note: str = Field("", max_length=1000)
    website: str = Field("", max_length=0)


@api_router.post("/public/booking/{token}")
async def public_book(token: str, req: BookReq, request: Request):
    lead = await _lead_by_token(token)
    if lead.get("meeting") and lead["meeting"].get("start", "") > datetime.now(timezone.utc).isoformat():
        raise HTTPException(409, "A meeting is already booked. Reply to the email to change it.")
    cfg = await settings()
    start = req.start.astimezone(timezone.utc)
    end = start + timedelta(minutes=cfg["duration_min"])
    if start.isoformat() not in free_slots(await _busy(start - timedelta(minutes=1), end + timedelta(minutes=1)), datetime.now(timezone.utc), cfg):
        raise HTTPException(409, "That time was just taken — please pick another")
    claim = await db.bf_leads.update_one({"lead_id": lead["lead_id"], "booking_lock": {"$ne": True}}, {"$set": {"booking_lock": True}})
    if not claim.modified_count:
        raise HTTPException(409, "A booking is in progress — please refresh")
    try:
        who = lead.get("company") or req.name
        event = {"summary": f"Wall Street Terminal × {who}",
                 "description": f"Booked by {req.name} <{req.email}> via the booking link.\n\n{req.note}\n\nTheir request: {lead.get('requested') or ''}\n"
                                f"Lead: {email_site()}/services/buyer-finder?lead={lead['lead_id']}",
                 "start": {"dateTime": start.isoformat()}, "end": {"dateTime": end.isoformat()}, "attendees": [{"email": req.email, "displayName": req.name}],
                 "conferenceData": {"createRequest": {"requestId": f"{lead['lead_id']}-{int(time.time())}", "conferenceSolutionKey": {"type": "hangoutsMeet"}}}}
        r = await call_provider(_cid(), "POST", f"{CAL}/calendars/primary/events", params={"conferenceDataVersion": 1, "sendUpdates": "all"}, json=event)
        if r.status_code >= 400:
            raise HTTPException(502, "We couldn't book that time — please try again")
        e = r.json()
        meeting = {"event_id": e["id"], "html_link": e.get("htmlLink"), "meet_link": e.get("hangoutLink"), "start": start.isoformat(), "end": end.isoformat(),
                   "invited": True, "self_booked": True, "booked_by": {"name": req.name, "email": req.email}, "booked_at": datetime.now(timezone.utc).isoformat()}
        upd = {"meeting": meeting}
        if lead.get("status") in ("new", "contacted", "replied"):
            upd["status"] = "meeting"
        await db.bf_leads.update_one({"lead_id": lead["lead_id"]}, {"$set": upd})
        asyncio.create_task(_booking_alert(lead, meeting, req, cfg))
        return {"start": meeting["start"], "meet_link": meeting["meet_link"]}
    finally:
        await db.bf_leads.update_one({"lead_id": lead["lead_id"]}, {"$unset": {"booking_lock": ""}})


async def _booking_alert(lead: dict, m: dict, req, cfg: dict):
    when = datetime.fromisoformat(m["start"]).astimezone(ZoneInfo(cfg["timezone"]))
    rows = [("When", f"{when:%A %b %-d, %-I:%M %p} ({cfg['timezone']})"), ("Booked by", f"{req.name} · {req.email}"),
            ("Their request", lead.get("requested") or "—"), ("Their note", req.note or "—"), ("Score", f"{lead.get('score')} · {lead.get('tier')}")]
    inner = "".join(f'<p style="margin:0 0 10px"><span style="color:#888">{k}:</span> <span style="color:#fff">{escape(str(v))}</span></p>' for k, v in rows)
    if m.get("meet_link"):
        inner += f'<p style="margin:16px 0 0"><a href="{m["meet_link"]}" style="color:#fff">Join Google Meet</a> · <a href="{m.get("html_link")}" style="color:#fff">Open in Calendar</a></p>'
    html = _email_shell("NEW BUYER BOOKING", f"{lead.get('company') or req.name} booked a call", inner, "", "Open the lead", "use Buyer Finder",
                        path=f"/services/buyer-finder?lead={lead['lead_id']}")
    for to in [e.strip() for e in os.environ.get("ADMIN_EMAILS", "").split(",") if e.strip()]:
        try:
            await mailer.send_email(to=to, subject=f"New booking: {lead.get('company') or req.name} · {when:%b %-d, %-I:%M %p}", html=html)
        except Exception as e:
            logger.warning(f"Booking alert not sent: {e}")


class BookingSettings(BaseModel):
    start_hour: int = Field(ge=0, le=23)
    end_hour: int = Field(ge=1, le=24)
    duration_min: int = Field(ge=15, le=120)
    timezone: str = Field(max_length=60)
    days_ahead: int = Field(ge=1, le=60)
    weekdays: list[int] = Field(min_length=1, max_length=7)
    block_us_holidays: bool = True


@api_router.get("/buyer-finder/booking-settings")
async def get_booking_settings(user: User = Depends(require_admin)):
    from zoneinfo import available_timezones
    cfg = await settings()
    today = datetime.now(ZoneInfo(cfg["timezone"])).date()
    upcoming = sorted((d, n) for d, n in {**us_holidays(today.year), **us_holidays(today.year + 1)}.items() if d >= today)[:4]
    return {**cfg, "timezones": sorted(z for z in available_timezones() if "/" in z and not z.startswith(("Etc/", "SystemV/"))),
            "upcoming_holidays": [{"date": d.isoformat(), "name": n} for d, n in upcoming]}


@api_router.put("/buyer-finder/booking-settings")
async def put_booking_settings(req: BookingSettings, user: User = Depends(require_admin)):
    try:
        ZoneInfo(req.timezone)
    except Exception:
        raise HTTPException(422, "Unknown time zone")
    if req.end_hour <= req.start_hour or (req.end_hour - req.start_hour) * 60 < req.duration_min:
        raise HTTPException(422, "Booking hours must be longer than one meeting")
    if any(d not in range(7) for d in req.weekdays):
        raise HTTPException(422, "Weekdays must be 0 (Mon) to 6 (Sun)")
    await db.site_settings.update_one({"name": "bf_booking"}, {"$set": {"name": "bf_booking", **req.model_dump(), "weekdays": sorted(set(req.weekdays))}}, upsert=True)
    return await settings()


@api_router.post("/buyer-finder/leads/{lead_id}/booking-link")
async def bf_booking_link(lead_id: str, user: User = Depends(require_admin)):
    if not await db.bf_leads.find_one({"lead_id": lead_id}, {"_id": 1}):
        raise HTTPException(404, "Lead not found")
    return {"url": await booking_link(lead_id)}


async def send_meeting_digest(day: datetime = None) -> int:
    tz = ZoneInfo((await settings())["timezone"])
    d = (day or datetime.now(tz)).astimezone(tz).date()
    start = datetime(d.year, d.month, d.day, tzinfo=tz).astimezone(timezone.utc).isoformat()
    end = datetime(d.year, d.month, d.day, 23, 59, tzinfo=tz).astimezone(timezone.utc).isoformat()
    key = f"meeting_digest:{d.isoformat()}"
    if await db.site_settings.find_one({"name": key}):
        return 0
    leads = await db.bf_leads.find({"meeting.start": {"$gte": start, "$lte": end}, "status": {"$ne": "archived"}}, {"_id": 0, "keys": 0, "text": 0}).sort("meeting.start", 1).to_list(50)
    await db.site_settings.insert_one({"name": key, "count": len(leads), "at": datetime.now(timezone.utc).isoformat()})
    if not leads:
        return 0
    rows = []
    for lead in leads:
        rep = await db.bf_replies.find_one({"lead_id": lead["lead_id"], "automated": {"$ne": True}}, {"_id": 0, "summary": 1, "body": 1, "received_at": 1}, sort=[("received_at", -1)])
        t = datetime.fromisoformat(lead["meeting"]["start"]).astimezone(tz).strftime("%-I:%M %p")
        last = (rep.get("summary") or rep.get("body", "")[:200]) if rep else "No reply on file"
        join = f' · <a href="{lead["meeting"]["meet_link"]}" style="color:#fff">Join Meet</a>' if lead["meeting"].get("meet_link") else ""
        rows.append(f'<tr><td style="padding:10px 14px 10px 0;vertical-align:top;color:#fff;white-space:nowrap">{t}</td><td style="padding:10px 0;color:#ddd">'
                    f'<b style="color:#fff">{escape(lead.get("company") or lead.get("full_name") or lead.get("author") or "Buyer")}</b>{join}<br>'
                    f'<span style="color:#aaa">Request:</span> {escape(lead.get("requested") or "—")}<br><span style="color:#aaa">Last reply:</span> {escape(last)}</td></tr>')
    html = _email_shell("TODAY'S BUYER MEETINGS", f"{len(leads)} meeting{'s' if len(leads) > 1 else ''} today · {d:%A %b %-d}",
                        f'<table style="width:100%">{"".join(rows)}</table>', "", "Open Buyers board", "use Buyer Finder", path="/match")
    for to in [e.strip() for e in os.environ.get("ADMIN_EMAILS", "").split(",") if e.strip()]:
        try:
            await mailer.send_email(to=to, subject=f"Today: {len(leads)} buyer meeting{'s' if len(leads) > 1 else ''}", html=html)
        except Exception as e:
            logger.warning(f"Meeting digest not sent: {e}")
    return len(leads)


@api_router.post("/cron/buyer-meetings")
async def cron_buyer_meetings(request: Request):
    _check_cron(request)
    asyncio.create_task(send_meeting_digest())
    return {"ok": True}
