"""Live team tracker in the owner's Google Sheet (Google Sheets connector): new members, Spotlight sales, quote requests."""
import asyncio
import logging
import os
from datetime import datetime, timedelta, timezone
from urllib.parse import quote

from fastapi import BackgroundTasks, Depends, Request
from pymongo.errors import DuplicateKeyError

from server import api_router, db, User, require_admin, _check_cron
from buyer_finder.mailbox import call_provider

logger = logging.getLogger(__name__)
API = "https://sheets.googleapis.com/v4/spreadsheets"
TITLE = "Wall Street Terminal — Team Tracker"
TABS = {
    "New members": ["Date (UTC)", "Type", "Name", "Email", "Plan", "Amount (USD)"],
    "Spotlight sales": ["Date (UTC)", "Company", "Buyer email", "Plan", "Amount (USD)", "Featured until"],
    "Quote requests": ["Date (UTC)", "Source", "Service / request", "Name", "Company", "Email", "Phone", "Message"],
    "Course sales": ["Date (UTC)", "Student", "Email", "Course", "Amount (USD)", "Waitlist offer"],
    "Weekly summary": ["Week (Mon–Sun, UTC)", "New accounts", "Paid memberships", "Membership revenue (USD)", "Spotlight sales", "Spotlight revenue (USD)",
                       "Course sales", "Course revenue (USD)", "Total revenue (USD)"],
}
_tabs_checked = False
_lock = asyncio.Lock()


def _conn() -> str:
    return os.environ.get("GSHEETS_CONNECTION_ID", "").strip()


async def _sheet_id() -> str:
    global _tabs_checked
    s = await db.app_settings.find_one({"key": "team_sheet"}, {"_id": 0})
    if s:
        if not _tabs_checked:
            await _add_missing_tabs(s["value"])
            _tabs_checked = True
        return s["value"]
    r = await call_provider(_conn(), "POST", API, json={
        "properties": {"title": TITLE},
        "sheets": [{"properties": {"title": t, "gridProperties": {"frozenRowCount": 1}},
                    "data": [{"rowData": [{"values": [{"userEnteredValue": {"stringValue": h}, "userEnteredFormat": {"textFormat": {"bold": True}}} for h in cols]}]}]}
                   for t, cols in TABS.items()]})
    r.raise_for_status()
    sid = r.json()["spreadsheetId"]
    await db.app_settings.update_one({"key": "team_sheet"}, {"$set": {"value": sid}}, upsert=True)
    return sid


async def _add_missing_tabs(sid: str):
    r = await call_provider(_conn(), "GET", f"{API}/{sid}?fields=sheets.properties.title")
    r.raise_for_status()
    have = {x["properties"]["title"] for x in r.json().get("sheets", [])}
    for t, cols in TABS.items():
        if t in have:
            continue
        r = await call_provider(_conn(), "POST", f"{API}/{sid}:batchUpdate",
                                json={"requests": [{"addSheet": {"properties": {"title": t, "gridProperties": {"frozenRowCount": 1}}}}]})
        r.raise_for_status()
        r = await call_provider(_conn(), "PUT", f"{API}/{sid}/values/{quote(chr(39) + t + chr(39) + '!A1')}?valueInputOption=RAW", json={"values": [cols]})
        r.raise_for_status()


async def append(tab: str, row: list):
    if not _conn():
        return
    async with _lock:
        sid = await _sheet_id()
        r = await call_provider(_conn(), "POST", f"{API}/{sid}/values/{quote(chr(39) + tab + chr(39) + '!A1')}:append?valueInputOption=RAW&insertDataOption=INSERT_ROWS",
                                json={"values": [["" if v is None else v for v in row]]})
        r.raise_for_status()


def _bg(tab: str, row: list):
    async def run():
        try:
            await append(tab, row)
        except Exception as e:
            logger.warning(f"Team sheet ({tab}) not updated: {e}")
    asyncio.create_task(run())


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M")


def new_account(name: str, email: str):
    _bg("New members", [_now(), "Account created", name, email, "", ""])


async def paid_membership(session_id: str):
    t = await db.payment_transactions.find_one({"session_id": session_id}, {"_id": 0})
    if not t:
        return
    u = await db.users.find_one({"user_id": t.get("user_id")}, {"_id": 0, "name": 1})
    _bg("New members", [_now(), "Paid membership", (u or {}).get("name", ""), t.get("email", ""), t.get("lookup_key") or t.get("tier", ""), t.get("amount")])


async def spotlight_sale(rec: dict, until: str):
    p = await db.match_profiles.find_one({"profile_id": rec.get("profile_id")}, {"_id": 0, "name": 1})
    u = await db.users.find_one({"user_id": rec.get("user_id")}, {"_id": 0, "email": 1})
    _bg("Spotlight sales", [_now(), (p or {}).get("name", ""), (u or {}).get("email", ""), rec.get("plan", ""), rec.get("amount"), (until or "")[:10]])


def quote_request(source: str, what: str, name: str, company: str, email: str, phone: str, message: str):
    _bg("Quote requests", [_now(), source, what, name, company, email, phone, (message or "")[:2000]])


def course_sale(pay: dict, course_title: str, student: str):
    _bg("Course sales", [_now(), student, pay.get("email", ""), course_title, pay.get("amount"), "Yes" if pay.get("launch_offer") else ""])


async def _sum(coll, match: dict) -> tuple:
    rows = await db[coll].aggregate([{"$match": match}, {"$group": {"_id": None, "n": {"$sum": 1}, "usd": {"$sum": "$amount"}}}]).to_list(1)
    return (rows[0]["n"], round(rows[0]["usd"] or 0, 2)) if rows else (0, 0)


async def weekly_summary():
    """Appends last week's (Mon–Sun UTC) totals; idempotent per week."""
    today = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    end = today - timedelta(days=today.weekday())
    start = end - timedelta(days=7)
    key = f"team-sheet-week:{start.date().isoformat()}"
    try:
        await db.automation_runs.insert_one({"key": key, "status": "running", "started_at": _now()})
    except DuplicateKeyError:
        return {"skipped": "already written"}
    rng = {"$gte": start.isoformat(), "$lt": end.isoformat()}
    accounts = await db.users.count_documents({"created_at": rng})
    paid_rng = {"$or": [{"paid_at": rng}, {"paid_at": {"$exists": False}, "updated_at": rng}]}
    m_n, m_usd = await _sum("payment_transactions", {"payment_status": "paid", **paid_rng})
    s_n, s_usd = await _sum("spotlight_payments", {"activated": True, "paid_at": rng})
    c_n, c_usd = await _sum("wsti_payments", {"status": "paid", "paid_at": rng})
    row = [f"{start.date().isoformat()} – {(end - timedelta(days=1)).date().isoformat()}", accounts, m_n, m_usd, s_n, s_usd, c_n, c_usd, round(m_usd + s_usd + c_usd, 2)]
    try:
        await append("Weekly summary", row)
    except Exception:
        await db.automation_runs.delete_one({"key": key})
        raise
    await db.automation_runs.update_one({"key": key}, {"$set": {"status": "done", "row": row}})
    return {"row": row}


@api_router.post("/cron/team-sheet-weekly")
async def cron_weekly(request: Request, background_tasks: BackgroundTasks):
    # Cron endpoints must ack 2xx immediately; enqueue/background the actual work.
    _check_cron(request)
    if not _conn():
        return {"accepted": False, "reason": "Google Sheets not connected"}

    async def run():
        try:
            await weekly_summary()
        except Exception as e:
            logger.warning(f"Weekly team-sheet summary failed: {e}")
    background_tasks.add_task(run)
    return {"accepted": True}


@api_router.get("/admin/team-sheet")
async def status(user: User = Depends(require_admin)):
    s = await db.app_settings.find_one({"key": "team_sheet"}, {"_id": 0})
    return {"connected": bool(_conn()), "link": s and f"https://docs.google.com/spreadsheets/d/{s['value']}"}
