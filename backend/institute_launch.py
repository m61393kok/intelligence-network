"""WSTI review queue, 'notify me' list, course launch emails and one-click unsubscribe."""
import asyncio
import hashlib
import hmac
import logging
import os
import re
from typing import List, Optional
from urllib.parse import quote

from fastapi import BackgroundTasks, Depends, Form, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from server import api_router, db, User, require_admin, get_current_user, html_escape, email_site
import mailer
import institute

logger = logging.getLogger(__name__)
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[a-z]{2,}$", re.I)


@api_router.get("/institute/admin/review-queue")
async def review_queue(user: User = Depends(require_admin)):
    titles = {c["course_id"]: c["title"] for c in await institute.courses()}
    rows = await db.wsti_lessons.find({"status": "draft"}, {"_id": 0, "lesson_id": 1, "course_id": 1, "module_id": 1, "order": 1, "title": 1,
                                                              "created_by": 1, "created_at": 1, "student_md": 1, "questions": 1}).sort([("course_id", 1), ("module_id", 1), ("order", 1)]).to_list(1000)
    for r in rows:
        r["course_title"] = titles.get(r["course_id"], r["course_id"])
        r["words"] = len(r.pop("student_md", "").split())
        r["question_count"] = len(r.pop("questions", None) or [])
    return {"lessons": rows}


class BulkIds(BaseModel):
    lesson_ids: List[str] = Field(min_length=1, max_length=200)


@api_router.post("/institute/admin/review-queue/approve")
async def approve_many(req: BulkIds, user: User = Depends(require_admin)):
    done = []
    drafts = {d["lesson_id"] async for d in db.wsti_lessons.find({"lesson_id": {"$in": req.lesson_ids}, "status": "draft"}, {"lesson_id": 1})}
    for lid in dict.fromkeys(i for i in req.lesson_ids if i in drafts):
        try:
            await institute.admin_review_lesson(lid, "approve", user)
            done.append(lid)
        except HTTPException:
            continue
    return {"approved": done}


class NotifyReq(BaseModel):
    email: Optional[str] = Field(None, max_length=200)


@api_router.post("/institute/courses/{course_id}/notify")
async def notify_me(course_id: str, req: NotifyReq, user: Optional[User] = Depends(get_current_user)):
    if not await db.wsti_courses.find_one({"course_id": course_id}):
        raise HTTPException(404, "Course not found")
    email = (user.email if user else (req.email or "")).strip().lower()
    if not EMAIL_RE.match(email):
        raise HTTPException(422, "Enter a valid email address")
    await db.wsti_notify.update_one({"course_id": course_id, "email": email},
                                    {"$setOnInsert": {"course_id": course_id, "email": email, "user_id": user.user_id if user else None, "created_at": institute._now()}}, upsert=True)
    if user:
        await db.wsti_optout.delete_one({"email": email})
    return {"ok": True}


def _token(email: str) -> str:
    return hmac.new(os.environ["WEBHOOK_CRON_SECRET"].encode(), f"wsti:{email}".encode(), hashlib.sha256).hexdigest()[:32]


PAGE = "<html><head><meta name='robots' content='noindex'></head><body style='font-family:Arial;background:#000;color:#fff;padding:40px'>{}</body></html>"


def _check(e: str, t: str) -> str:
    e = e.strip().lower()
    if not e or not hmac.compare_digest(_token(e), t):
        raise HTTPException(400, "This unsubscribe link is not valid")
    return e


@api_router.get("/public/institute/unsubscribe", response_class=HTMLResponse)
async def unsubscribe_confirm(e: str = "", t: str = ""):
    e = _check(e, t)
    return PAGE.format(f"<h2>Stop course emails?</h2><p>{html_escape(e)} will no longer receive course launch emails from Wall Street Terminal Institute.</p>"
                       f"<form method='post'><input type='hidden' name='e' value='{html_escape(e)}'><input type='hidden' name='t' value='{html_escape(t)}'>"
                       "<button type='submit' style='background:#fff;color:#000;border:0;padding:12px 20px;font-weight:bold;cursor:pointer'>Confirm unsubscribe</button></form>")


@api_router.post("/public/institute/unsubscribe", response_class=HTMLResponse)
async def unsubscribe(e: str = Form(""), t: str = Form("")):
    e = _check(e, t)
    await db.wsti_optout.update_one({"email": e}, {"$set": {"email": e, "at": institute._now()}}, upsert=True)
    await db.wsti_notify.delete_many({"email": e})
    return PAGE.format("<h2>You're unsubscribed</h2><p>You won't receive more course launch emails from Wall Street Terminal Institute.</p>")


async def _recipients(course_id: str) -> list:
    out = {d["email"].lower() async for d in db.users.find({"email": {"$type": "string"}}, {"_id": 0, "email": 1})}
    out |= {d["email"] async for d in db.wsti_notify.find({"course_id": course_id}, {"_id": 0, "email": 1})}
    blocked = {d["email"] async for d in db.wsti_optout.find({}, {"_id": 0, "email": 1})}
    return sorted(e for e in out - blocked if EMAIL_RE.match(e))


def _launch_html(c: dict, email: str, lessons: int, waitlisted: bool = False) -> str:
    site = email_site()
    unsub = f"{site}/api/public/institute/unsubscribe?e={quote(email)}&t={_token(email)}"
    price = f"${c['price_usd']:,.2f}" if c.get("price_usd") else "Enrollment open"
    return (f'<table role="presentation" width="100%" style="background:#000"><tr><td style="padding:32px;font-family:Arial,sans-serif;color:#fff">'
            f'<p style="font-size:11px;letter-spacing:3px;color:#888;margin:0 0 8px">WALL STREET TERMINAL INSTITUTE (WSTI) · NEW COURSE</p>'
            f'<h1 style="font-size:22px;margin:0 0 12px;line-height:1.3">{html_escape(c["title"])} is now open</h1>'
            f'<p style="color:#ccc">{html_escape(c.get("summary", ""))}</p>'
            f'<p style="color:#ccc;font-family:monospace">{html_escape(price)} · {lessons} published lessons · AI Professor available 24/7</p>'
            + (f'<p style="border:1px solid #fff;padding:12px;color:#fff">Waitlist launch offer: <b>${institute.OFFER_USD} off</b> for the next {institute.OFFER_HOURS} hours '
               f'(${max(c["price_usd"] - institute.OFFER_USD, 1):,.2f} instead of {html_escape(price)}). Sign in with this email address ({html_escape(email)}) and the discount '
               f'is applied at checkout automatically.</p>' if waitlisted and c.get("price_usd") else "")
            + f'<p style="color:#888;font-size:12px">Your Future Begins on Wall Street. Online course only — official exam fees are paid separately. '
            f'Completing a WSTI course does not guarantee an exam result, a licence or employment.</p>'
            f'<p style="margin-top:24px"><a href="{site}/institute/course/{html_escape(c["course_id"])}" style="background:#fff;color:#000;padding:12px 20px;text-decoration:none;font-weight:bold">View the course</a></p>'
            f'<p style="font-size:11px;color:#666;margin-top:24px">You have a Wall Street Terminal account or asked to hear about this course. '
            f'<a href="{unsub}" style="color:#aaa">Unsubscribe from course emails</a>.</p></td></tr></table>')


async def _send_launch(course_id: str):
    c = await db.wsti_courses.find_one({"course_id": course_id}, {"_id": 0})
    lessons = await db.wsti_lessons.count_documents({"course_id": course_id, "status": "approved"})
    sent = 0
    waitlisted = {d["email"] async for d in db.wsti_notify.find({"course_id": course_id}, {"_id": 0, "email": 1})}
    for email in await _recipients(course_id):
        if await db.wsti_launch_log.find_one({"course_id": course_id, "email": email}):
            continue
        try:
            await mailer.send_email(to=email, subject=(f"$50 off for 48 hours: {c['title']} is open at WSTI" if email in waitlisted else f"Now open at WSTI: {c['title']}")[:150], html=_launch_html(c, email, lessons, email in waitlisted))
            await db.wsti_launch_log.insert_one({"course_id": course_id, "email": email, "sent_at": institute._now()})
            sent += 1
        except Exception as e:
            logger.warning(f"Launch email to {email} not sent: {e}")
        await asyncio.sleep(0.5)
    await db.wsti_courses.update_one({"course_id": course_id}, {"$set": {"launch_email_status": "sent"}, "$inc": {"launch_emails_sent": sent}})


@api_router.post("/institute/admin/courses/{course_id}/publish")
async def publish_course(course_id: str, background: BackgroundTasks, user: User = Depends(require_admin)):
    c = await db.wsti_courses.find_one({"course_id": course_id})
    if not c:
        raise HTTPException(404, "Course not found")
    if not await db.wsti_lessons.count_documents({"course_id": course_id, "status": "approved"}):
        raise HTTPException(400, "Approve at least one lesson before publishing the course")
    if not c.get("price_usd"):
        raise HTTPException(400, "Set a price before publishing the course")
    first = not c.get("published_at")
    await db.wsti_courses.update_one({"course_id": course_id}, {"$set": {"published": True, "published_by": user.email,
                                                                         **({"published_at": institute._now(), "launch_email_status": "sending"} if first else {})}})
    if first:
        background.add_task(_send_launch, course_id)
    return {"published": True, "emails": "sending" if first else "already sent"}


@api_router.get("/institute/courses/{course_id}/notify")
async def notify_status(course_id: str, user: Optional[User] = Depends(get_current_user)):
    return {"notified": bool(user and await db.wsti_notify.find_one({"course_id": course_id, "email": user.email.lower()}))}


@api_router.get("/institute/admin/waitlist")
async def waitlist_counts(user: User = Depends(require_admin)):
    return {"counts": {d["_id"]: d["n"] async for d in db.wsti_notify.aggregate([{"$group": {"_id": "$course_id", "n": {"$sum": 1}}}])}}
