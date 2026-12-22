"""Discovery connectors. Each returns raw public posts; none invents data."""
import asyncio
import json
import logging
import os
import re
import uuid
from datetime import datetime, timedelta, timezone
from html import unescape
from typing import Optional

import httpx

from .core import has_intent_phrase

logger = logging.getLogger(__name__)
UA = "WallStreetTerminal-BuyerFinder/1.0 (+https://wallstreetterminal.tv)"
INTENT_QUERY = ['"looking for"', '"can anyone recommend"', '"need a supplier"', '"where can I buy"', '"looking for a manufacturer"',
                '"request for quotation"', '"seeking partners"', '"alternative to"', '"looking for investors"', '"who provides"']


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _post(platform: str, url: str, text: str, **kw) -> dict:
    return {"platform": platform, "url": url, "text": (text or "")[:4000], "title": kw.get("title"), "author": kw.get("author"),
            "author_url": kw.get("author_url"), "author_bio": kw.get("author_bio"), "published_at": kw.get("published_at"),
            "extra": {k: v for k, v in (kw.get("extra") or {}).items() if v not in (None, "", [])}}


def _keywords(profile: dict) -> list:
    words = [w.strip() for w in (profile.get("keywords") or []) if w.strip()]
    return (words or [p.strip() for p in profile.get("products", "").split(",") if p.strip()])[:6]


class Source:
    id = ""
    label = ""
    needs = ""
    note = ""

    def ready(self) -> bool:
        return True

    async def search(self, profile: dict, since: datetime, limit: int) -> list:
        raise NotImplementedError

    def status(self) -> dict:
        return {"id": self.id, "label": self.label, "ready": self.ready(), "needs": None if self.ready() else self.needs, "note": self.note}


class TedSource(Source):
    id, label = "ted", "EU tenders (TED)"
    note = "Official EU procurement notices. Free, no key."

    async def search(self, profile, since, limit):
        terms = " OR ".join(f'FT~"{k}"' for k in _keywords(profile))
        q = f"({terms}) AND PD>={since:%Y%m%d}"
        fields = ["publication-number", "notice-title", "buyer-name", "buyer-country", "buyer-city", "publication-date",
                  "deadline-receipt-tender-date-lot", "estimated-value-lot", "estimated-value-cur-lot", "buyer-email", "buyer-internet-address"]
        async with httpx.AsyncClient(timeout=30) as c:
            r = await c.post("https://api.ted.europa.eu/v3/notices/search", json={"query": q, "fields": fields, "limit": min(limit, 50), "page": 1})
        r.raise_for_status()
        out = []
        for n in r.json().get("notices", []):
            pick = lambda v: (v.get("eng") or v.get("ENG") or next(iter(v.values()), None)) if isinstance(v, dict) else v  # noqa: E731
            first = lambda v: (pick(v)[0] if isinstance(pick(v), list) and pick(v) else pick(v))  # noqa: E731
            title, buyer = first(n.get("notice-title")), first(n.get("buyer-name"))
            num = n.get("publication-number")
            out.append(_post("ted", f"https://ted.europa.eu/en/notice/-/detail/{num}", f"Tender: {title}", title=title, author=buyer,
                             published_at=(n.get("publication-date") or "")[:10] or None,
                             extra={"buyer": buyer, "country": first(n.get("buyer-country")), "city": first(n.get("buyer-city")),
                                    "deadline": first(n.get("deadline-receipt-tender-date-lot")), "buyer_email": first(n.get("buyer-email")),
                                    "buyer_website": first(n.get("buyer-internet-address")),
                                    "estimated_value": f"{first(n.get('estimated-value-lot')) or ''} {first(n.get('estimated-value-cur-lot')) or ''}".strip()}))
        return out


class ContractsFinderSource(Source):
    id, label = "contracts_finder", "UK tenders (Contracts Finder)"
    note = "Official UK government notices. Free, no key."

    async def search(self, profile, since, limit):
        out = []
        async with httpx.AsyncClient(timeout=30) as c:
            for kw in _keywords(profile)[:3]:
                r = await c.post("https://www.contractsfinder.service.gov.uk/api/rest/2/search_notices/json",
                                 json={"searchCriteria": {"keyword": kw, "publishedFrom": since.date().isoformat(), "statuses": ["Open"]}, "size": min(limit, 30)})
                r.raise_for_status()
                for hit in r.json().get("noticeList", []):
                    it = hit["item"]
                    out.append(_post("contracts_finder", f"https://www.contractsfinder.service.gov.uk/Notice/{it['id']}",
                                     unescape(f"Tender: {it.get('title')}. {it.get('description') or ''}"), title=it.get("title"),
                                     author=it.get("organisationName"), published_at=it.get("publishedDate"),
                                     extra={"buyer": it.get("organisationName"), "country": "United Kingdom", "city": it.get("regionText"),
                                            "deadline": it.get("deadlineDate"), "value_low": it.get("valueLow"), "value_high": it.get("valueHigh")}))
        return out


class SamGovSource(Source):
    id, label, needs = "sam_gov", "US federal tenders (SAM.gov)", "SAM_GOV_API_KEY (free from sam.gov → Account Details)"
    note = "Official US federal opportunities."

    def ready(self):
        return len(os.environ.get("SAM_GOV_API_KEY", "").strip()) >= 20

    async def search(self, profile, since, limit):
        out = []
        async with httpx.AsyncClient(timeout=30) as c:
            for kw in _keywords(profile)[:3]:
                r = await c.get("https://api.sam.gov/opportunities/v2/search", params={
                    "api_key": os.environ["SAM_GOV_API_KEY"].strip(), "postedFrom": f"{since:%m/%d/%Y}", "postedTo": f"{_now():%m/%d/%Y}",
                    "title": kw, "limit": min(limit, 50), "ptype": "o,k,r,p"})
                if r.status_code >= 400:
                    raise RuntimeError(f"SAM.gov returned {r.status_code}" + (" — check SAM_GOV_API_KEY" if r.status_code in (401, 403, 404) else ""))
                for o in r.json().get("opportunitiesData", []):
                    poc = (o.get("pointOfContact") or [{}])[0]
                    out.append(_post("sam_gov", o.get("uiLink") or f"https://sam.gov/opp/{o.get('noticeId')}/view", f"Tender: {o.get('title')}",
                                     title=o.get("title"), author=o.get("fullParentPathName"), published_at=o.get("postedDate"),
                                     extra={"buyer": o.get("fullParentPathName"), "country": "United States", "deadline": o.get("responseDeadLine"),
                                            "contact_name": poc.get("fullName"), "buyer_email": poc.get("email"), "phone": poc.get("phone"),
                                            "naics": o.get("naicsCode"), "set_aside": o.get("typeOfSetAsideDescription")}))
        return out


class RedditSource(Source):
    id, label = "reddit", "Reddit"
    needs = "REDDIT_CLIENT_ID, REDDIT_CLIENT_SECRET, REDDIT_USER_AGENT — and Reddit's written approval for commercial use"
    note = "Reddit requires approval for commercial data use and is retiring legacy API access in 2027."
    _token: Optional[tuple] = None

    def ready(self):
        return all(os.environ.get(k) for k in ("REDDIT_CLIENT_ID", "REDDIT_CLIENT_SECRET", "REDDIT_USER_AGENT"))

    async def _auth(self, c) -> str:
        if self._token and self._token[1] > _now():
            return self._token[0]
        r = await c.post("https://www.reddit.com/api/v1/access_token", auth=(os.environ["REDDIT_CLIENT_ID"], os.environ["REDDIT_CLIENT_SECRET"]),
                         data={"grant_type": "client_credentials"}, headers={"User-Agent": os.environ["REDDIT_USER_AGENT"]})
        r.raise_for_status()
        d = r.json()
        RedditSource._token = (d["access_token"], _now() + timedelta(seconds=int(d.get("expires_in", 3600)) - 60))
        return d["access_token"]

    async def search(self, profile, since, limit):
        out = []
        t = "day" if _now() - since <= timedelta(days=1) else "week" if _now() - since <= timedelta(days=7) else "month"
        async with httpx.AsyncClient(timeout=30) as c:
            tok = await self._auth(c)
            for kw in _keywords(profile)[:3]:
                q = f'{kw} ("looking for" OR recommend OR supplier OR "where can i buy" OR "alternative to")'
                r = await c.get("https://oauth.reddit.com/search", params={"q": q, "sort": "new", "t": t, "limit": min(limit, 50), "type": "link"},
                                headers={"Authorization": f"bearer {tok}", "User-Agent": os.environ["REDDIT_USER_AGENT"]})
                r.raise_for_status()
                for ch in r.json().get("data", {}).get("children", []):
                    p = ch["data"]
                    if p.get("author") in (None, "[deleted]"):
                        continue
                    out.append(_post("reddit", f"https://www.reddit.com{p['permalink']}", f"{p.get('title', '')}\n{p.get('selftext', '')}",
                                     title=p.get("title"), author=p.get("author"), author_url=f"https://www.reddit.com/user/{p['author']}",
                                     published_at=datetime.fromtimestamp(p["created_utc"], timezone.utc).isoformat(), extra={"subreddit": p.get("subreddit")}))
        return out


class XSource(Source):
    id, label = "x", "X (Twitter)"
    needs = "Connect your X account on the Publishing page (uses your X API credits: about $0.005 per post read)"
    note = "Recent search covers the last 7 days."
    connected = False

    def ready(self):
        return self.connected

    async def search(self, profile, since, limit):
        from social import _x_access_token, X_API
        tok = await _x_access_token()
        kws = " OR ".join(f'"{k}"' if " " in k else k for k in _keywords(profile)[:4])
        q = f"({kws}) ({' OR '.join(INTENT_QUERY[:6])}) -is:retweet -is:reply"
        start = max(since, _now() - timedelta(days=6, hours=23))
        async with httpx.AsyncClient(timeout=30) as c:
            r = await c.get(f"{X_API}/tweets/search/recent", headers={"Authorization": f"Bearer {tok}"}, params={
                "query": q[:512], "max_results": max(10, min(limit, 50)), "start_time": start.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "tweet.fields": "created_at,author_id,lang", "expansions": "author_id", "user.fields": "username,name,location,description,url"})
        r.raise_for_status()
        d = r.json()
        users = {u["id"]: u for u in d.get("includes", {}).get("users", [])}
        out = []
        for t in d.get("data", []):
            u = users.get(t["author_id"], {})
            out.append(_post("x", f"https://x.com/{u.get('username', 'i')}/status/{t['id']}", t["text"], author=u.get("username"),
                             author_url=f"https://x.com/{u.get('username')}" if u.get("username") else None, author_bio=u.get("description"),
                             published_at=t.get("created_at"), extra={"display_name": u.get("name"), "location": u.get("location"), "profile_website": u.get("url")}))
        return out


class YouTubeSource(Source):
    id, label = "youtube", "YouTube comments"
    needs = "Connect YouTube on the Publishing page, or add YOUTUBE_API_KEY"
    note = "Scans comments on the newest videos about your keywords (uses YouTube API quota)."
    connected_token: Optional[str] = None

    def ready(self):
        return bool(os.environ.get("YOUTUBE_API_KEY") or self.connected_token)

    async def _get(self, c, path, params):
        if os.environ.get("YOUTUBE_API_KEY"):
            params = {**params, "key": os.environ["YOUTUBE_API_KEY"]}
            headers = {}
        else:
            headers = {"Authorization": f"Bearer {await asyncio.to_thread(_yt_access_token, self.connected_token)}"}
        r = await c.get(f"https://www.googleapis.com/youtube/v3/{path}", params=params, headers=headers)
        r.raise_for_status()
        return r.json()

    async def search(self, profile, since, limit):
        out = []
        async with httpx.AsyncClient(timeout=30) as c:
            for kw in _keywords(profile)[:2]:
                vids = await self._get(c, "search", {"part": "snippet", "q": kw, "type": "video", "order": "date", "maxResults": 5,
                                                     "publishedAfter": (since - timedelta(days=30)).strftime("%Y-%m-%dT%H:%M:%SZ")})
                for v in vids.get("items", []):
                    vid = v["id"]["videoId"]
                    try:
                        th = await self._get(c, "commentThreads", {"part": "snippet", "videoId": vid, "maxResults": 50, "order": "time"})
                    except httpx.HTTPStatusError:
                        continue
                    for item in th.get("items", []):
                        s = item["snippet"]["topLevelComment"]["snippet"]
                        if not has_intent_phrase(s.get("textOriginal")) or s.get("publishedAt", "") < since.isoformat()[:19]:
                            continue
                        out.append(_post("youtube", f"https://www.youtube.com/watch?v={vid}&lc={item['id']}", s.get("textOriginal"),
                                         author=s.get("authorDisplayName"), author_url=s.get("authorChannelUrl"), published_at=s.get("publishedAt"),
                                         extra={"video_title": v["snippet"]["title"]}))
        return out[:limit]


def _yt_access_token(refresh_token: str) -> str:
    from google.auth.transport.requests import Request as GRequest
    from google.oauth2.credentials import Credentials
    import youtube_client
    creds = Credentials(token=None, refresh_token=refresh_token, token_uri=youtube_client.TOKEN_URI, scopes=youtube_client.SCOPES,
                        client_id=os.environ["YOUTUBE_CLIENT_ID"], client_secret=os.environ["YOUTUBE_CLIENT_SECRET"])
    creds.refresh(GRequest())
    return creds.token


class WebSource(Source):
    id, label = "web", "Web, forums, directories & marketplaces (AI search)"
    note = "Claude searches the open web; every result must have a live URL and a verbatim quote or it is discarded."

    def ready(self):
        return bool(os.environ.get("EMERGENT_LLM_KEY"))

    async def search(self, profile, since, limit):
        from emergentintegrations.llm.chat import LlmChat, UserMessage, TextDelta, StreamDone
        langs = ", ".join(profile.get("languages") or ["English"])
        prompt = (f"Find up to {min(limit, 15)} REAL public posts published after {since.date()} where a person or organisation is actively "
                  f"looking to buy, source, hire or invest in: {profile.get('products')}. Target customers: {profile.get('target_customers') or 'any'}. "
                  f"Industries: {', '.join(profile.get('industries') or []) or 'any'}. Countries: {', '.join(profile.get('countries') or []) or 'any'}. "
                  f"Languages: {langs}. Look in industry forums, Q&A sites, public business directories' request boards, B2B trade marketplaces' "
                  "buying-request pages, public Facebook/LinkedIn posts indexed by search engines and procurement notices.\n"
                  "Only include a post you actually opened. The url must be the specific post, thread, notice or request page — never a search, category or listing page. Return ONLY a JSON array of objects: {url, platform (site name), author (as shown or null), "
                  "author_url, published_at (ISO date or null), quote (the buyer's words copied VERBATIM, max 600 chars), title}. "
                  "Never invent people, companies, contacts or posts. Return [] if nothing qualifies.")
        chat = LlmChat(api_key=os.environ["EMERGENT_LLM_KEY"], session_id=str(uuid.uuid4()),
                       system_message="You are a meticulous B2B lead researcher. You only report verifiable public posts with real URLs.") \
            .with_model("anthropic", "claude-sonnet-5-5") \
            .with_tools([{"type": "web_search_20250305", "name": "web_search", "max_uses": 8}, {"type": "web_fetch_20250910", "name": "web_fetch", "max_uses": 10}])
        text = ""
        async for ev in chat.stream_message(UserMessage(text=prompt)):
            if isinstance(ev, TextDelta):
                text += ev.content
            elif isinstance(ev, StreamDone):
                break
        m = re.search(r"\[[\s\S]*\]", text)
        items = json.loads(m.group(0)) if m else []
        out = []
        async with httpx.AsyncClient(timeout=15, follow_redirects=True, headers={"User-Agent": UA}) as c:
            for it in items:
                url, quote = (it.get("url") or "").strip(), (it.get("quote") or "").strip()
                if not url.startswith("http") or len(quote) < 15:
                    continue
                try:
                    alive = (await c.get(url)).status_code < 400
                except httpx.HTTPError:
                    alive = False
                if not alive:
                    continue
                out.append(_post("web", url, quote, title=it.get("title"), author=it.get("author"), author_url=it.get("author_url"),
                                 published_at=it.get("published_at"), extra={"site": it.get("platform")}))
        return out


SOURCES = {s.id: s for s in (WebSource(), TedSource(), ContractsFinderSource(), SamGovSource(), RedditSource(), XSource(), YouTubeSource())}
MANUAL_PLATFORMS = ["linkedin", "facebook", "instagram", "tiktok", "other"]
