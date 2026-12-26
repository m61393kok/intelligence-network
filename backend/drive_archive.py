"""Save each daily episode script as a Google Doc in the owner's Drive folder (Google Drive connector)."""
import asyncio
import json
import logging
import os

from fastapi import Depends

from server import api_router, db, User, require_admin
from buyer_finder.mailbox import call_provider

logger = logging.getLogger(__name__)
API = "https://www.googleapis.com"
FOLDER_NAME = "Wall Street Terminal — Daily Episode Scripts"
_lock = asyncio.Lock()


def _conn() -> str:
    return os.environ.get("GDRIVE_CONNECTION_ID", "").strip()


async def _folder_id() -> str:
    s = await db.app_settings.find_one({"key": "drive_scripts_folder"}, {"_id": 0})
    if s:
        r = await call_provider(_conn(), "GET", f"{API}/drive/v3/files/{s['value']}?fields=id,trashed")
        if r.status_code == 200 and not r.json().get("trashed"):
            return s["value"]
    r = await call_provider(_conn(), "POST", f"{API}/drive/v3/files?fields=id",
                            json={"name": FOLDER_NAME, "mimeType": "application/vnd.google-apps.folder"})
    r.raise_for_status()
    fid = r.json()["id"]
    await db.app_settings.update_one({"key": "drive_scripts_folder"}, {"$set": {"value": fid}}, upsert=True)
    return fid


async def save_script(episode_id: str) -> dict:
    """Idempotent: uploads once per episode and records the Drive file on the episode."""
    if not _conn():
        return {"skipped": "Google Drive is not connected"}
    async with _lock:
        ep = await db.episodes.find_one({"episode_id": episode_id}, {"_id": 0, "episode_id": 1, "title": 1, "full_script": 1, "summary": 1,
                                                                      "briefing_date": 1, "digest_date": 1, "week_start": 1, "kind": 1, "created_at": 1, "drive_file_id": 1})
        if not ep or not ep.get("full_script"):
            return {"skipped": "no script"}
        if ep.get("drive_file_id"):
            return {"file_id": ep["drive_file_id"], "existing": True}
        date = ep.get("briefing_date") or ep.get("digest_date") or ep.get("week_start") or ep["created_at"][:10]
        label = {"weekly_wrap": "Weekly Wrap — ", "crypto_briefing": "Crypto — "}.get(ep.get("kind"), "")
        body = f"{ep['title']}\n{date}\n\n" + (f"Summary: {ep['summary']}\n\n" if ep.get("summary") else "") + ep["full_script"]
        meta = {"name": f"{date} — {label}{ep['title']}"[:200], "parents": [await _folder_id()], "mimeType": "application/vnd.google-apps.document"}
        boundary = "wst_boundary_7c1e"
        payload = (f"--{boundary}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n{json.dumps(meta)}\r\n"
                   f"--{boundary}\r\nContent-Type: text/plain; charset=UTF-8\r\n\r\n{body}\r\n--{boundary}--").encode()
        r = await call_provider(_conn(), "POST", f"{API}/upload/drive/v3/files?uploadType=multipart&fields=id,webViewLink",
                                content=payload, headers={"Content-Type": f"multipart/related; boundary={boundary}"})
        r.raise_for_status()
        f = r.json()
        await db.episodes.update_one({"episode_id": episode_id}, {"$set": {"drive_file_id": f["id"], "drive_link": f.get("webViewLink")}})
        return {"file_id": f["id"], "link": f.get("webViewLink")}


async def save_script_quietly(episode_id: str):
    try:
        await save_script(episode_id)
    except Exception as e:
        logger.warning(f"Drive script save failed for {episode_id}: {e}")


@api_router.post("/admin/drive/scripts/backfill")
async def backfill(limit: int = 30, user: User = Depends(require_admin)):
    eps = await db.episodes.find({"kind": {"$in": ["briefing", "weekly_wrap", "crypto_briefing"]}, "drive_file_id": {"$exists": False}, "full_script": {"$nin": [None, ""]}},
                                 {"_id": 0, "episode_id": 1}).sort("created_at", -1).to_list(min(limit, 100))
    saved = 0
    failed = 0
    for e in eps:
        try:
            if (await save_script(e["episode_id"])).get("file_id"):
                saved += 1
        except Exception as ex:
            failed += 1
            logger.warning(f"Drive backfill failed for {e['episode_id']}: {ex}")
    return {"saved": saved, "failed": failed}


@api_router.get("/admin/drive/scripts")
async def status(user: User = Depends(require_admin)):
    s = await db.app_settings.find_one({"key": "drive_scripts_folder"}, {"_id": 0})
    return {"connected": bool(_conn()), "folder_id": s and s["value"],
            "folder_link": s and f"https://drive.google.com/drive/folders/{s['value']}",
            "saved": await db.episodes.count_documents({"drive_file_id": {"$exists": True}})}
