import asyncio
import base64
import hashlib
import io
import logging
import os
import secrets
import textwrap
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional
from urllib.parse import urlencode

import httpx
from fastapi import Depends, HTTPException
from fastapi.responses import RedirectResponse, Response
from PIL import Image, ImageDraw, ImageFont, ImageOps
from pydantic import BaseModel, Field

import markets
import media
import youtube_client
from server import api_router, db, User, require_admin, OriginRequest, email_site

logger = logging.getLogger(__name__)
X_SCOPES = "tweet.read tweet.write users.read offline.access"
X_API = "https://api.x.com/2"
KIND = {"briefing": "MARKET OPEN BRIEFING", "weekly_wrap": "WEEKLY WRAP", "showcase": "SHOWCASE"}
BOLD = Path(__file__).parent / "assets" / "FreeSansBold.ttf"
_x_lock = asyncio.Lock()


def _now() -> datetime:
    return datetime.now(timezone.utc)


def x_configured() -> bool:
    return bool(os.environ.get("X_CLIENT_ID") and os.environ.get("X_CLIENT_SECRET"))


def _x_redirect(origin: str) -> str:
    return f"{origin.rstrip('/')}/api/x/oauth/callback"


def _basic() -> dict:
    raw = f"{os.environ['X_CLIENT_ID']}:{os.environ['X_CLIENT_SECRET']}".encode()
    return {"Authorization": "Basic " + base64.b64encode(raw).decode()}


async def _token_request(data: dict) -> dict:
    async with httpx.AsyncClient(timeout=20) as c:
        r = await c.post(f"{X_API}/oauth2/token", data={**data, "client_id": os.environ["X_CLIENT_ID"]}, headers=_basic())
    if r.status_code != 200:
        raise RuntimeError(f"X token error {r.status_code}: {r.text[:200]}")
    d = r.json()
    return {"access_token": d["access_token"], "refresh_token": d.get("refresh_token"),
            "expires_at": (_now() + timedelta(seconds=int(d.get("expires_in", 7200)) - 120)).isoformat()}


@api_router.get("/x/status")
async def x_status(origin_url: str, user: User = Depends(require_admin)):
    conn = await db.integrations.find_one({"name": "x"}, {"_id": 0, "access_token": 0, "refresh_token": 0})
    return {"credentials_configured": x_configured(), "connected": bool(conn), "username": (conn or {}).get("username"),
            "auto_post": (conn or {}).get("auto_post", True), "redirect_uri": _x_redirect(origin_url)}


@api_router.post("/x/connect")
async def x_connect(req: OriginRequest, user: User = Depends(require_admin)):
    if not x_configured():
        raise HTTPException(400, "X app keys are not set yet")
    state, verifier = uuid.uuid4().hex, secrets.token_urlsafe(64)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    await db.oauth_states.insert_one({"state": state, "code_verifier": verifier, "origin_url": req.origin_url, "provider": "x",
                                      "user_id": user.user_id, "created_at": _now().isoformat()})
    q = {"response_type": "code", "client_id": os.environ["X_CLIENT_ID"], "redirect_uri": _x_redirect(req.origin_url),
         "scope": X_SCOPES, "state": state, "code_challenge": challenge, "code_challenge_method": "S256"}
    return {"auth_url": "https://x.com/i/oauth2/authorize?" + urlencode(q)}


@api_router.get("/x/oauth/callback")
async def x_callback(state: str, code: Optional[str] = None, error: Optional[str] = None):
    record = await db.oauth_states.find_one_and_delete({"state": state, "provider": "x"})
    if not record:
        raise HTTPException(400, "Invalid or expired sign-in attempt")
    origin = record["origin_url"].rstrip("/")
    if error or not code:
        return RedirectResponse(f"{origin}/publishing?x=error")
    try:
        tok = await _token_request({"grant_type": "authorization_code", "code": code, "redirect_uri": _x_redirect(origin),
                                    "code_verifier": record["code_verifier"]})
        async with httpx.AsyncClient(timeout=15) as c:
            me = (await c.get(f"{X_API}/users/me", headers={"Authorization": f"Bearer {tok['access_token']}"})).json().get("data", {})
        await db.integrations.update_one({"name": "x"}, {"$set": {"name": "x", **tok, "username": me.get("username"), "x_user_id": me.get("id"),
                                         "connected_by": record["user_id"], "connected_at": _now().isoformat()},
                                         "$setOnInsert": {"auto_post": True}}, upsert=True)
        return RedirectResponse(f"{origin}/publishing?x=connected")
    except Exception as e:
        logger.error(f"X OAuth failed: {e}")
        return RedirectResponse(f"{origin}/publishing?x=error")


@api_router.post("/x/disconnect")
async def x_disconnect(user: User = Depends(require_admin)):
    await db.integrations.delete_one({"name": "x"})
    return {"ok": True}


class XSettings(BaseModel):
    auto_post: bool


@api_router.put("/x/settings")
async def x_settings(req: XSettings, user: User = Depends(require_admin)):
    res = await db.integrations.update_one({"name": "x"}, {"$set": {"auto_post": req.auto_post}})
    if not res.matched_count:
        raise HTTPException(400, "Connect your X account first")
    return {"auto_post": req.auto_post}


async def _x_access_token() -> str:
    async with _x_lock:
        conn = await db.integrations.find_one({"name": "x"})
        if not conn:
            raise RuntimeError("X account not connected")
        if datetime.fromisoformat(conn["expires_at"]) > _now():
            return conn["access_token"]
        tok = await _token_request({"grant_type": "refresh_token", "refresh_token": conn["refresh_token"]})
        tok["refresh_token"] = tok["refresh_token"] or conn["refresh_token"]
        await db.integrations.update_one({"name": "x"}, {"$set": tok})
        return tok["access_token"]


def post_text(ep: dict) -> str:
    url = f"{email_site()}/api/share/episode/{ep['episode_id']}"
    return f"{ep['title'][:220]}\n\nListen: {url}"


async def post_episode(episode_id: str) -> dict:
    ep = await db.episodes.find_one_and_update(
        {"episode_id": episode_id, "in_feed": True, "x_post.status": {"$nin": ["posted", "posting"]}},
        {"$set": {"x_post": {"status": "posting", "at": _now().isoformat()}}}, projection={"_id": 0})
    if not ep:
        raise HTTPException(409, "Already posted, posting, or not a published episode")
    try:
        token = await _x_access_token()
        async with httpx.AsyncClient(timeout=20) as c:
            r = await c.post(f"{X_API}/tweets", json={"text": post_text(ep)}, headers={"Authorization": f"Bearer {token}"})
        if r.status_code != 201:
            msg = {401: "X rejected the connection — reconnect your account", 403: "X refused the post (check app permissions or credits)",
                   429: "X rate limit reached — try again later"}.get(r.status_code, f"X error {r.status_code}")
            logger.warning(f"X post failed {r.status_code}: {r.text[:300]}")
            raise RuntimeError(msg)
        conn = await db.integrations.find_one({"name": "x"}, {"username": 1})
        tid = r.json()["data"]["id"]
        result = {"status": "posted", "tweet_id": tid, "url": f"https://x.com/{conn.get('username') or 'i'}/status/{tid}", "at": _now().isoformat()}
    except Exception as e:
        result = {"status": "failed", "error": str(e)[:200], "at": _now().isoformat()}
    await db.episodes.update_one({"episode_id": episode_id}, {"$set": {"x_post": result}})
    return result


async def auto_post(episode_id: str):
    conn = await db.integrations.find_one({"name": "x"}, {"auto_post": 1})
    if not conn or not conn.get("auto_post", True) or not x_configured():
        return
    try:
        await post_episode(episode_id)
    except Exception as e:
        logger.warning(f"Auto-post to X skipped for {episode_id}: {e}")


@api_router.post("/x/post/{episode_id}")
async def x_post_now(episode_id: str, user: User = Depends(require_admin)):
    if not await db.integrations.find_one({"name": "x"}, {"_id": 1}):
        raise HTTPException(400, "Connect your X account first")
    result = await post_episode(episode_id)
    if result["status"] != "posted":
        raise HTTPException(502, result["error"])
    return result


@api_router.get("/x/recent")
async def x_recent(user: User = Depends(require_admin)):
    eps = await db.episodes.find({"in_feed": True}, {"_id": 0, "episode_id": 1, "title": 1, "kind": 1, "feed_published_at": 1, "x_post": 1}
                                 ).sort("feed_published_at", -1).limit(8).to_list(8)
    for e in eps:
        e["post_text"] = post_text(e)
    return {"episodes": eps}


def _font(size: int):
    try:
        return ImageFont.truetype(str(BOLD), size)
    except OSError:
        return ImageFont.load_default(size)


def render_story(ep: dict) -> bytes:
    W, H = 1080, 1920
    img = Image.new("RGB", (W, H), "black")
    cover = ImageOps.grayscale(Image.open(media.COVER_PATH)).convert("RGB").resize((840, 840))
    img.paste(cover, (120, 300))
    d = ImageDraw.Draw(img)
    d.rectangle([120, 300, 959, 1139], outline="white", width=3)
    d.text((120, 180), "WALL STREET TERMINAL", font=_font(40), fill="white")
    date = (ep.get("feed_published_at") or ep.get("created_at") or "")[:10]
    try:
        date = datetime.fromisoformat(date).strftime("%b %d, %Y").upper()
    except ValueError:
        pass
    d.text((120, 1200), f"{KIND.get(ep.get('kind'), 'EPISODE')}  ·  {date}", font=_font(30), fill=(170, 170, 170))
    title = ep["title"].split(": ", 1)[-1] if ": " in ep["title"] else ep["title"]
    lines = textwrap.wrap(title, 24)[:5]
    y = 1260
    for ln in lines:
        d.text((120, y), ln, font=_font(64), fill="white")
        y += 78
    d.rectangle([120, 1700, 960, 1702], fill=(90, 90, 90))
    d.text((120, 1730), "Listen at wallstreetterminal.tv", font=_font(34), fill="white")
    d.text((120, 1785), "@wallstreetterminal", font=_font(30), fill=(170, 170, 170))
    buf = io.BytesIO()
    img.save(buf, "PNG", optimize=True)
    return buf.getvalue()


@api_router.get("/public/episodes/{episode_id}/story.png")
async def story_card(episode_id: str, download: bool = False):
    ep = await db.episodes.find_one({"episode_id": episode_id, "in_feed": True}, {"_id": 0, "episode_id": 1, "title": 1, "kind": 1, "feed_published_at": 1, "created_at": 1})
    if not ep:
        raise HTTPException(404, "Episode not found")
    png = await markets.cached(f"story:{episode_id}:{ep['title']}", 86400, lambda: asyncio.to_thread(render_story, ep))
    headers = {"Cache-Control": "public, max-age=86400"}
    if download:
        headers["Content-Disposition"] = f'attachment; filename="wst-story-{episode_id[:8]}.png"'
    return Response(png, media_type="image/png", headers=headers)


class FollowerCounts(BaseModel):
    x: int = Field(ge=0, le=1_000_000_000)
    instagram: int = Field(ge=0, le=1_000_000_000)


def _yt_subscribers(refresh_token: str) -> Optional[int]:
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    creds = Credentials(token=None, refresh_token=refresh_token, token_uri=youtube_client.TOKEN_URI, scopes=youtube_client.SCOPES,
                        client_id=os.environ["YOUTUBE_CLIENT_ID"], client_secret=os.environ["YOUTUBE_CLIENT_SECRET"])
    items = build("youtube", "v3", credentials=creds, cache_discovery=False).channels().list(part="statistics", mine=True).execute().get("items", [])
    st = items[0]["statistics"] if items else {}
    return None if st.get("hiddenSubscriberCount") else int(st.get("subscriberCount", 0))


async def _youtube_count() -> Optional[int]:
    yt = await db.integrations.find_one({"name": "youtube"}, {"refresh_token": 1})
    if not yt or not youtube_client.credentials_configured():
        return None
    try:
        return await markets.cached("yt_subs", 3600, lambda: asyncio.to_thread(_yt_subscribers, yt["refresh_token"]))
    except Exception as e:
        logger.warning(f"YouTube subscriber count unavailable: {e}")
        return None


@api_router.get("/public/social/followers")
async def followers():
    doc = await db.site_settings.find_one({"name": "social_counts"}, {"_id": 0}) or {}
    yt = await _youtube_count()
    counts = {"youtube": yt or 0, "x": doc.get("x", 0), "instagram": doc.get("instagram", 0)}
    return {**counts, "total": sum(counts.values()), "youtube_auto": yt is not None}


@api_router.put("/social/followers")
async def set_followers(req: FollowerCounts, user: User = Depends(require_admin)):
    await db.site_settings.update_one({"name": "social_counts"}, {"$set": {"name": "social_counts", **req.model_dump(), "updated_at": _now().isoformat()}}, upsert=True)
    return req.model_dump()
