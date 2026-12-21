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

import subprocess
import tempfile

import httpx
from fastapi import Depends, HTTPException, Request
from fastapi.responses import RedirectResponse, Response
from PIL import Image, ImageDraw, ImageFont, ImageOps
from pydantic import BaseModel, Field

import markets
import media
import mailer
import youtube_client
from server import api_router, db, User, require_admin, OriginRequest, email_site, _email_shell, _check_cron

logger = logging.getLogger(__name__)
X_SCOPES = "tweet.read tweet.write users.read media offline.access"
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
    return {"access_token": d["access_token"], "refresh_token": d.get("refresh_token"), "scope": d.get("scope", ""),
            "expires_at": (_now() + timedelta(seconds=int(d.get("expires_in", 7200)) - 120)).isoformat()}


@api_router.get("/x/status")
async def x_status(origin_url: str, user: User = Depends(require_admin)):
    conn = await db.integrations.find_one({"name": "x"}, {"_id": 0, "access_token": 0, "refresh_token": 0})
    return {"credentials_configured": x_configured(), "connected": bool(conn), "username": (conn or {}).get("username"),
            "auto_post": (conn or {}).get("auto_post", True), "redirect_uri": _x_redirect(origin_url),
            "can_attach_clips": "media" in ((conn or {}).get("scope") or "").split()}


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


def _x_ready_video(raw: bytes) -> bytes:
    with tempfile.TemporaryDirectory() as d:
        src, out = f"{d}/in.mp4", f"{d}/out.mp4"
        open(src, "wb").write(raw)
        subprocess.run([media.FFMPEG, "-y", "-loglevel", "error", "-i", src, "-vf", "scale=720:1280", "-c:v", "libx264", "-profile:v", "high",
                        "-pix_fmt", "yuv420p", "-r", "30", "-c:a", "aac", "-b:a", "128k", "-ac", "2", "-movflags", "+faststart", out],
                       check=True, timeout=180)
        return open(out, "rb").read()


async def _x_upload_clip(token: str, clip_path: str) -> str:
    raw, _ = await asyncio.to_thread(media.get_object, clip_path)
    video = await asyncio.to_thread(_x_ready_video, raw)
    auth = {"Authorization": f"Bearer {token}"}
    async with httpx.AsyncClient(timeout=120) as c:
        r = await c.post(f"{X_API}/media/upload/initialize", headers=auth,
                         json={"media_type": "video/mp4", "total_bytes": len(video), "media_category": "tweet_video"})
        if r.status_code >= 300:
            raise RuntimeError(f"init {r.status_code}: {r.text[:150]}")
        mid = str(r.json()["data"]["id"])
        step = 4 * 1024 * 1024
        for i in range(0, len(video), step):
            r = await c.post(f"{X_API}/media/upload/{mid}/append", headers=auth, data={"segment_index": str(i // step)},
                             files={"media": ("chunk", video[i:i + step], "application/octet-stream")})
            if r.status_code >= 300:
                raise RuntimeError(f"append {r.status_code}: {r.text[:150]}")
        r = await c.post(f"{X_API}/media/upload/{mid}/finalize", headers=auth)
        if r.status_code >= 300:
            raise RuntimeError(f"finalize {r.status_code}: {r.text[:150]}")
        info = r.json().get("data", {}).get("processing_info")
        for _ in range(60):
            if not info or info.get("state") == "succeeded":
                return mid
            if info.get("state") == "failed":
                raise RuntimeError("X could not process the clip")
            await asyncio.sleep(max(1, min(int(info.get("check_after_secs", 2)), 15)))
            r = await c.get(f"{X_API}/media/upload", headers=auth, params={"command": "STATUS", "media_id": mid})
            info = r.json().get("data", {}).get("processing_info")
    raise RuntimeError("X clip processing timed out")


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
        body, clip_note = {"text": post_text(ep)}, None
        if ep.get("clip_status") == "ready" and ep.get("clip_path"):
            try:
                body["media"] = {"media_ids": [await _x_upload_clip(token, ep["clip_path"])]}
            except Exception as e:
                clip_note = f"Posted without the clip ({str(e)[:120]})"
                logger.warning(f"X clip upload failed for {episode_id}: {e}")
        async with httpx.AsyncClient(timeout=20) as c:
            r = await c.post(f"{X_API}/tweets", json=body, headers={"Authorization": f"Bearer {token}"})
        if r.status_code != 201:
            msg = {401: "X rejected the connection — reconnect your account", 403: "X refused the post (check app permissions or credits)",
                   429: "X rate limit reached — try again later"}.get(r.status_code, f"X error {r.status_code}")
            logger.warning(f"X post failed {r.status_code}: {r.text[:300]}")
            raise RuntimeError(msg)
        conn = await db.integrations.find_one({"name": "x"}, {"username": 1})
        tid = r.json()["data"]["id"]
        result = {"status": "posted", "tweet_id": tid, "url": f"https://x.com/{conn.get('username') or 'i'}/status/{tid}", "at": _now().isoformat(),
                  "with_clip": "media" in body, "note": clip_note}
    except Exception as e:
        result = {"status": "failed", "error": str(e)[:200], "at": _now().isoformat()}
    await db.episodes.update_one({"episode_id": episode_id}, {"$set": {"x_post": result}})
    return result


async def auto_post(episode_id: str):
    conn = await db.integrations.find_one({"name": "x"}, {"auto_post": 1})
    if conn and conn.get("auto_post", True) and x_configured():
        try:
            await post_episode(episode_id)
        except Exception as e:
            logger.warning(f"Auto-post to X skipped for {episode_id}: {e}")
    ig = await db.integrations.find_one({"name": "instagram"}, {"auto_post": 1})
    if _ig_token_env() or ig:
        if (ig or {}).get("auto_post", True):
            try:
                await ig_post_story(episode_id)
            except Exception as e:
                logger.warning(f"Auto-post to Instagram skipped for {episode_id}: {e}")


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
    eps = await db.episodes.find({"in_feed": True}, {"_id": 0, "episode_id": 1, "title": 1, "kind": 1, "feed_published_at": 1, "x_post": 1, "ig_post": 1}
                                 ).sort("feed_published_at", -1).limit(8).to_list(8)
    for e in eps:
        e["post_text"] = post_text(e)
    return {"episodes": eps}


def _font(size: int):
    try:
        return ImageFont.truetype(str(BOLD), size)
    except OSError:
        return ImageFont.load_default(size)


def render_story(ep: dict, fmt: str = "PNG") -> bytes:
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
    img.save(buf, fmt, optimize=True, **({"quality": 90} if fmt == "JPEG" else {}))
    return buf.getvalue()


@api_router.get("/public/episodes/{episode_id}/story.{ext}")
async def story_card(episode_id: str, ext: str, download: bool = False, track: bool = False):
    if ext not in ("png", "jpg"):
        raise HTTPException(404, "Not found")
    ep = await db.episodes.find_one({"episode_id": episode_id, "in_feed": True}, {"_id": 0, "episode_id": 1, "title": 1, "kind": 1, "feed_published_at": 1, "created_at": 1})
    if not ep:
        raise HTTPException(404, "Episode not found")
    fmt = "JPEG" if ext == "jpg" else "PNG"
    img = await markets.cached(f"story:{ext}:{episode_id}:{ep['title']}", 86400, lambda: asyncio.to_thread(render_story, ep, fmt))
    if download or track:
        await db.social_stats.update_one({"date": _now().date().isoformat()}, {"$inc": {"story_downloads": 1}}, upsert=True)
    headers = {"Cache-Control": "public, max-age=86400" if not (download or track) else "no-store"}
    if download:
        headers["Content-Disposition"] = f'attachment; filename="wst-story-{episode_id[:8]}.{ext}"'
    return Response(img, media_type="image/jpeg" if fmt == "JPEG" else "image/png", headers=headers)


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
    ig_auto = await _ig_followers()
    counts = {"youtube": yt or 0, "x": doc.get("x", 0), "instagram": ig_auto if ig_auto is not None else doc.get("instagram", 0)}
    total = sum(counts.values())
    await _check_milestone(total)
    ms = await db.social_milestones.find_one({"reached_at": {"$gt": (_now() - timedelta(days=7)).isoformat()}}, {"_id": 0, "value": 1, "reached_at": 1},
                                            sort=[("value", -1)])
    return {**counts, "total": total, "youtube_auto": yt is not None, "instagram_auto": ig_auto is not None, "milestone": ms}


@api_router.put("/social/followers")
async def set_followers(req: FollowerCounts, user: User = Depends(require_admin)):
    await db.site_settings.update_one({"name": "social_counts"}, {"$set": {"name": "social_counts", **req.model_dump(), "updated_at": _now().isoformat()}}, upsert=True)
    await followers()
    return req.model_dump()


MILESTONES = [1_000, 2_500, 5_000, 10_000, 25_000, 50_000, 100_000, 250_000, 500_000, 1_000_000, 2_500_000, 5_000_000, 10_000_000]


async def _check_milestone(total: int):
    hit = max([m for m in MILESTONES if m <= total], default=None)
    if hit and not await db.social_milestones.find_one({"value": {"$gte": hit}}, {"_id": 1}):
        await db.social_milestones.update_one({"value": hit}, {"$setOnInsert": {"value": hit, "reached_at": _now().isoformat(), "mentioned": False}}, upsert=True)


async def pending_milestone() -> Optional[int]:
    ms = await db.social_milestones.find_one({"mentioned": False, "reached_at": {"$gt": (_now() - timedelta(days=3)).isoformat()}}, sort=[("value", -1)])
    return ms["value"] if ms else None


async def mark_milestone_mentioned(value: int, episode_id: str):
    await db.social_milestones.update_many({"value": {"$lte": value}}, {"$set": {"mentioned": True}})
    await db.social_milestones.update_one({"value": value}, {"$set": {"episode_id": episode_id}})


IG_API = "https://graph.instagram.com/v23.0"


def _ig_token_env() -> str:
    return os.environ.get("INSTAGRAM_ACCESS_TOKEN", "").strip()


async def _ig_token() -> str:
    conn = await db.integrations.find_one({"name": "instagram"}, {"access_token": 1, "env_token_hash": 1})
    env = _ig_token_env()
    env_hash = hashlib.sha256(env.encode()).hexdigest() if env else None
    if conn and conn.get("access_token") and conn.get("env_token_hash") == env_hash:
        return conn["access_token"]
    if not env:
        raise RuntimeError("Instagram is not connected")
    await db.integrations.update_one({"name": "instagram"}, {"$set": {"name": "instagram", "access_token": env, "env_token_hash": env_hash,
                                     "refreshed_at": _now().isoformat()}, "$setOnInsert": {"auto_post": True}}, upsert=True)
    return env


async def _ig(method: str, path: str, **params) -> dict:
    token = await _ig_token()
    async with httpx.AsyncClient(timeout=30) as c:
        r = await c.request(method, f"{IG_API}/{path}", params=params, headers={"Authorization": f"Bearer {token}"})
    if r.is_error:
        try:
            msg = r.json().get("error", {}).get("message", "")
        except ValueError:
            msg = r.text[:200]
        raise RuntimeError(f"Instagram error {r.status_code}: {msg[:200]}")
    return r.json()


async def _ig_me() -> dict:
    return await markets.cached("ig_me", 3600, lambda: _ig("GET", "me", fields="user_id,username,followers_count"))


async def _ig_followers() -> Optional[int]:
    if not (_ig_token_env() or await db.integrations.find_one({"name": "instagram"}, {"_id": 1})):
        return None
    try:
        n = (await _ig_me()).get("followers_count")
        return int(n) if n is not None else None
    except Exception as e:
        logger.warning(f"Instagram follower count unavailable: {e}")
        return None


async def ig_post_story(episode_id: str) -> dict:
    ep = await db.episodes.find_one_and_update(
        {"episode_id": episode_id, "in_feed": True, "ig_post.status": {"$nin": ["posted", "posting"]}},
        {"$set": {"ig_post": {"status": "posting", "at": _now().isoformat()}}}, projection={"_id": 0, "episode_id": 1})
    if not ep:
        raise HTTPException(409, "Already posted, posting, or not a published episode")
    try:
        me = await _ig_me()
        uid = me.get("user_id") or me.get("id")
        image = f"{email_site()}/api/public/episodes/{episode_id}/story.jpg"
        cid = (await _ig("POST", f"{uid}/media", image_url=image, media_type="STORIES"))["id"]
        for _ in range(15):
            st = (await _ig("GET", cid, fields="status_code")).get("status_code")
            if st in (None, "FINISHED", "PUBLISHED"):
                break
            if st in ("ERROR", "EXPIRED"):
                raise RuntimeError(f"Instagram could not process the story card ({st})")
            await asyncio.sleep(2)
        mid = (await _ig("POST", f"{uid}/media_publish", creation_id=cid))["id"]
        result = {"status": "posted", "media_id": mid, "url": f"https://www.instagram.com/stories/{me.get('username', 'wallstreetterminal')}/", "at": _now().isoformat()}
    except Exception as e:
        result = {"status": "failed", "error": str(e)[:200], "at": _now().isoformat()}
    await db.episodes.update_one({"episode_id": episode_id}, {"$set": {"ig_post": result}})
    return result


@api_router.get("/instagram/status")
async def ig_status(user: User = Depends(require_admin)):
    conn = await db.integrations.find_one({"name": "instagram"}, {"_id": 0, "access_token": 0, "env_token_hash": 0}) or {}
    if not _ig_token_env() and not conn:
        return {"configured": False}
    try:
        me = await _ig_me()
        return {"configured": True, "ok": True, "username": me.get("username"), "followers": me.get("followers_count"),
                "auto_post": conn.get("auto_post", True), "refreshed_at": conn.get("refreshed_at")}
    except Exception as e:
        return {"configured": True, "ok": False, "error": str(e)[:200], "auto_post": conn.get("auto_post", True)}


@api_router.put("/instagram/settings")
async def ig_settings(req: XSettings, user: User = Depends(require_admin)):
    await _ig_token()
    await db.integrations.update_one({"name": "instagram"}, {"$set": {"auto_post": req.auto_post}})
    return {"auto_post": req.auto_post}


@api_router.post("/instagram/post/{episode_id}")
async def ig_post_now(episode_id: str, user: User = Depends(require_admin)):
    result = await ig_post_story(episode_id)
    if result["status"] != "posted":
        raise HTTPException(502, result["error"])
    return result


async def refresh_ig_token():
    conn = await db.integrations.find_one({"name": "instagram"})
    if not conn or datetime.fromisoformat(conn.get("refreshed_at", _now().isoformat())) > _now() - timedelta(days=1):
        return
    async with httpx.AsyncClient(timeout=20) as c:
        r = await c.get("https://graph.instagram.com/refresh_access_token", params={"grant_type": "ig_refresh_token", "access_token": conn["access_token"]})
    if r.status_code == 200:
        await db.integrations.update_one({"name": "instagram"}, {"$set": {"access_token": r.json()["access_token"], "refreshed_at": _now().isoformat()}})
    else:
        logger.warning(f"Instagram token refresh failed {r.status_code}: {r.text[:200]}")


async def send_weekly_recap():
    week = _now().date().isoformat()
    if await db.social_recaps.find_one({"week": week}):
        return
    await db.social_recaps.insert_one({"week": week, "at": _now().isoformat()})
    try:
        await refresh_ig_token()
    except Exception as e:
        logger.warning(f"Instagram refresh skipped: {e}")
    since = (_now() - timedelta(days=7)).isoformat()
    counts = await followers()
    prev = await db.follower_history.find_one({}, sort=[("date", -1)])
    await db.follower_history.insert_one({"date": week, **{k: counts[k] for k in ("youtube", "x", "instagram", "total")}})
    x_posts = await db.episodes.find({"x_post.status": "posted", "x_post.at": {"$gt": since}}, {"_id": 0, "title": 1, "x_post": 1}).to_list(50)
    ig_posts = await db.episodes.count_documents({"ig_post.status": "posted", "ig_post.at": {"$gt": since}})
    downloads = sum([d.get("story_downloads", 0) async for d in db.social_stats.find({"date": {"$gt": since[:10]}})])
    delta = lambda k: (f" ({counts[k] - prev[k]:+,})" if prev else "")  # noqa: E731
    rows = "".join(f'<tr><td style="padding:6px 12px 6px 0;color:#888">{k}</td><td style="color:#fff">{v}</td></tr>' for k, v in [
        ("Followers", f"{counts['total']:,}{delta('total')}"), ("YouTube", f"{counts['youtube']:,}{delta('youtube')}"),
        ("X", f"{counts['x']:,}{delta('x')}"), ("Instagram", f"{counts['instagram']:,}{delta('instagram')}"),
        ("X posts", str(len(x_posts))), ("Instagram stories", str(ig_posts)), ("Story card downloads", str(downloads))])
    posts = "".join(f'<li style="margin:0 0 6px"><a href="{p["x_post"]["url"]}" style="color:#fff">{p["title"]}</a>'
                    f'{" · with clip" if p["x_post"].get("with_clip") else ""}</li>' for p in x_posts[:10])
    inner = f'<table>{rows}</table>' + (f'<p style="font-size:11px;letter-spacing:2px;color:#888;margin:20px 0 8px">POSTED TO X</p><ul style="padding-left:18px;color:#ddd">{posts}</ul>' if posts else "")
    html = _email_shell("WEEKLY SOCIAL RECAP", f"Your week on social: {counts['total']:,} followers", inner, "", "Open Publishing", "are an admin of Wall Street Terminal", path="/publishing")
    for to in [e.strip() for e in os.environ.get("ADMIN_EMAILS", "").split(",") if e.strip()]:
        try:
            await mailer.send_email(to=to, subject=f"Weekly social recap · {counts['total']:,} followers", html=html)
        except Exception as e:
            logger.warning(f"Social recap not sent to admin: {e}")


@api_router.post("/cron/social-weekly")
async def cron_social_weekly(request: Request):
    _check_cron(request)
    asyncio.create_task(send_weekly_recap())
    return {"ok": True}
