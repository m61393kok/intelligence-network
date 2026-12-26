"""Live team tracker in the owner's Google Sheet (Google Sheets connector): new members, Spotlight sales, quote requests."""
import asyncio
import logging
import os
from datetime import datetime, timezone
from urllib.parse import quote

from fastapi import Depends

from server import api_router, db, User, require_admin
from buyer_finder.mailbox import call_provider

logger = logging.getLogger(__name__)
API = "https://sheets.googleapis.com/v4/spreadsheets"
TITLE = "Wall Street Terminal — Team Tracker"
TABS = {
    "New members": ["Date (UTC)", "Type", "Name", "Email", "Plan", "Amount (USD)"],
    "Spotlight sales": ["Date (UTC)", "Company", "Buyer email", "Plan", "Amount (USD)", "Featured until"],
    "Quote requests": ["Date (UTC)", "Source", "Service / request", "Name", "Company", "Email", "Phone", "Message"],
}
_lock = asyncio.Lock()


def _conn() -> str:
    return os.environ.get("GSHEETS_CONNECTION_ID", "").strip()


async def _sheet_id() -> str:
    s = await db.app_settings.find_one({"key": "team_sheet"}, {"_id": 0})
    if s:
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


@api_router.get("/admin/team-sheet")
async def status(user: User = Depends(require_admin)):
    s = await db.app_settings.find_one({"key": "team_sheet"}, {"_id": 0})
    return {"connected": bool(_conn()), "link": s and f"https://docs.google.com/spreadsheets/d/{s['value']}"}
