import os
import re
import time
import asyncio
import logging
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

import httpx
import feedparser

logger = logging.getLogger(__name__)
FINNHUB_BASE = "https://finnhub.io/api/v1"
SYMBOL_RE = re.compile(r"^[A-Z0-9.\-]{1,10}$")

INDEXES = [
    {"symbol": "SPY", "name": "S&P 500", "exchange": "NYSE Arca"},
    {"symbol": "QQQ", "name": "Nasdaq-100", "exchange": "Nasdaq"},
    {"symbol": "DIA", "name": "Dow Jones 30", "exchange": "NYSE Arca"},
    {"symbol": "IWM", "name": "Russell 2000", "exchange": "NYSE Arca"},
]
UNIVERSE = {
    "AAPL": ("Apple", "Nasdaq"), "MSFT": ("Microsoft", "Nasdaq"), "NVDA": ("NVIDIA", "Nasdaq"),
    "AMZN": ("Amazon", "Nasdaq"), "GOOGL": ("Alphabet", "Nasdaq"), "META": ("Meta", "Nasdaq"),
    "TSLA": ("Tesla", "Nasdaq"), "AVGO": ("Broadcom", "Nasdaq"), "JPM": ("JPMorgan Chase", "NYSE"),
    "GS": ("Goldman Sachs", "NYSE"), "BAC": ("Bank of America", "NYSE"), "V": ("Visa", "NYSE"),
    "XOM": ("Exxon Mobil", "NYSE"), "BRK.B": ("Berkshire Hathaway", "NYSE"), "WMT": ("Walmart", "NYSE"),
    "PLTR": ("Palantir", "Nasdaq"),
}
SECTORS = [
    ("XLK", "Technology"), ("XLF", "Financials"), ("XLV", "Health Care"), ("XLY", "Discretionary"),
    ("XLC", "Comms"), ("XLI", "Industrials"), ("XLP", "Staples"), ("XLE", "Energy"),
    ("XLU", "Utilities"), ("XLRE", "Real Est."), ("XLB", "Materials"),
]
SECTOR_SYMBOLS = {s for s, _ in SECTORS}
DEFAULT_WATCHLIST = ["AAPL", "NVDA", "MSFT", "JPM", "GS", "TSLA"]
MAX_WATCHLIST = 12

GN = "https://news.google.com/rss/search?q=site:{}&hl=en-US&gl=US&ceid=US:en"
YT = "https://www.youtube.com/feeds/videos.xml?channel_id="
FEED_CATALOG = {
    "Wires & Papers": {
        "Reuters": GN.format("reuters.com+markets"),
        "AP Business": GN.format("apnews.com+business"),
        "Bloomberg": "https://feeds.bloomberg.com/markets/news.rss",
        "Bloomberg Economics": "https://feeds.bloomberg.com/economics/news.rss",
        "WSJ Markets": "https://feeds.content.dowjones.io/public/rss/RSSMarketsMain",
        "WSJ Business": "https://feeds.content.dowjones.io/public/rss/WSJcomUSBusiness",
        "Financial Times": "https://www.ft.com/markets?format=rss",
        "Barron's": GN.format("barrons.com"),
        "NYT Business": "https://rss.nytimes.com/services/xml/rss/nyt/Business.xml",
        "The Economist": "https://www.economist.com/finance-and-economics/rss.xml",
        "BBC Business": "https://feeds.bbci.co.uk/news/business/rss.xml",
        "CNN Business": GN.format("cnn.com/business"),
    },
    "Markets Media": {
        "CNBC": "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=100003114",
        "MarketWatch": "https://feeds.content.dowjones.io/public/rss/mw_topstories",
        "Yahoo Finance": "https://feeds.finance.yahoo.com/rss/2.0/headline?s=%5EGSPC,%5EIXIC,%5EDJI&region=US&lang=en-US",
        "Fox Business": "https://moxie.foxbusiness.com/google-publisher/markets.xml",
        "Business Insider": "https://markets.businessinsider.com/rss/news",
        "Forbes": "https://www.forbes.com/business/feed/",
        "Fortune": "https://fortune.com/feed/fortune-feeds/?id=3230629",
        "Investing.com": "https://www.investing.com/rss/news_25.rss",
        "Kiplinger": "https://www.kiplinger.com/feeds/all",
        "Federal Reserve": "https://www.federalreserve.gov/feeds/press_all.xml",
    },
    "Blogs & Analysis": {
        "Seeking Alpha": "https://seekingalpha.com/market_currents.xml",
        "Benzinga": "https://www.benzinga.com/feed",
        "Zero Hedge": "https://feeds.feedburner.com/zerohedge/feed",
        "Motley Fool": GN.format("fool.com"),
    },
    "TV & Video": {
        "CNBC TV": YT + "UCvJJ_dzjViJCoLf5uKUTwoA",
        "CNBC Television": YT + "UCrp_UI8XtuYfpiqluWLD7Lw",
        "Bloomberg TV": YT + "UCIALMKvObZNtJ6AmdCLP7Lg",
        "Yahoo Finance TV": YT + "UCEAZeUIeJs0IjQiqTCdVSIg",
        "Fox Business TV": YT + "UCCXoCcu9Rp7NPbTzIvogpZg",
    },
    "AI & Tech": {
        "OpenAI": "https://openai.com/news/rss.xml",
        "Anthropic": GN.format("anthropic.com"),
        "Google AI": "https://blog.google/technology/ai/rss/",
        "Google DeepMind": "https://deepmind.google/blog/rss.xml",
        "NVIDIA": "https://blogs.nvidia.com/feed/",
        "Hugging Face": "https://huggingface.co/blog/feed.xml",
        "MIT Tech Review AI": "https://www.technologyreview.com/topic/artificial-intelligence/feed",
        "TechCrunch AI": "https://techcrunch.com/category/artificial-intelligence/feed/",
        "The Verge AI": "https://www.theverge.com/rss/ai-artificial-intelligence/index.xml",
        "VentureBeat AI": GN.format("venturebeat.com/ai"),
    },
}
RSS_FEEDS = {name: url for group in FEED_CATALOG.values() for name, url in group.items()}
FEED_CATEGORY = {name: cat for cat, group in FEED_CATALOG.items() for name in group}
MARKET_CATEGORIES = ("Wires & Papers", "Markets Media", "Blogs & Analysis")
SEC_CURRENT = "https://www.sec.gov/cgi-bin/browse-edgar?action=getcurrent&type={form}&company=&dateb=&owner=include&start=0&count=40&output=atom"

_cache: dict = {}
_calls: list = []
_lock = asyncio.Lock()


def finnhub_configured() -> bool:
    return bool(os.environ.get("FINNHUB_API_KEY"))


def _sec_agent() -> str:
    contact = (os.environ.get("ADMIN_EMAILS", "").split(",")[0] or "admin@example.com").strip()
    return f"WallStreetIntelligence {contact}"


_inflight: dict = {}


async def cached(key: str, ttl: int, loader):
    hit = _cache.get(key)
    if hit and hit[0] > time.time():
        return hit[1]
    if key in _inflight:
        return await asyncio.shield(_inflight[key])
    fut = asyncio.get_running_loop().create_future()
    _inflight[key] = fut
    try:
        value = await loader()
    except Exception as e:
        _inflight.pop(key, None)
        if hit:
            fut.set_result(hit[1])
            return hit[1]
        fut.set_exception(e)
        fut.exception()
        raise e
    _cache[key] = (time.time() + ttl, value)
    _inflight.pop(key, None)
    fut.set_result(value)
    return value


async def _budget() -> bool:
    async with _lock:
        now = time.monotonic()
        _calls[:] = [t for t in _calls if now - t < 60]
        if len(_calls) >= 55:
            return False
        _calls.append(now)
        return True


async def finnhub_get(path: str, params: dict):
    if not finnhub_configured():
        raise RuntimeError("Finnhub key missing")
    if not await _budget():
        raise RuntimeError("Finnhub budget exhausted")
    async with httpx.AsyncClient(timeout=10) as client:
        r = await client.get(f"{FINNHUB_BASE}{path}", params={**params, "token": os.environ["FINNHUB_API_KEY"]})
    if r.status_code >= 400:
        raise RuntimeError(f"Finnhub {path} HTTP {r.status_code}")
    return r.json()


def _meta(symbol: str) -> dict:
    for i in INDEXES:
        if i["symbol"] == symbol:
            return {"name": i["name"], "exchange": i["exchange"]}
    name, exch = UNIVERSE.get(symbol, (symbol, None))
    return {"name": name, "exchange": exch}


async def profile(symbol: str) -> dict:
    async def load():
        return await finnhub_get("/stock/profile2", {"symbol": symbol})
    try:
        return await cached(f"profile:{symbol}", 86400, load)
    except Exception:
        return {}


async def quote(symbol: str) -> dict:
    async def load():
        q = await finnhub_get("/quote", {"symbol": symbol})
        return {"price": q.get("c"), "change": q.get("d"), "pct": q.get("dp"), "high": q.get("h"),
                "low": q.get("l"), "open": q.get("o"), "prev_close": q.get("pc"), "ts": q.get("t")}
    meta = _meta(symbol)
    try:
        data = await cached(f"quote:{symbol}", 300 if symbol in SECTOR_SYMBOLS else 60, load)
    except Exception as e:
        logger.warning(f"quote {symbol} failed: {e}")
        data = {"price": None, "change": None, "pct": None}
    if not meta["exchange"]:
        p = await profile(symbol)
        meta = {"name": p.get("name") or symbol, "exchange": _short_exchange(p.get("exchange"))}
    return {"symbol": symbol, **meta, **data}


def _short_exchange(name):
    if not name:
        return None
    n = name.upper()
    return "Nasdaq" if "NASDAQ" in n else "NYSE" if "NEW YORK" in n or "NYSE" in n else name.title()


async def quotes(symbols: list) -> list:
    return await asyncio.gather(*[quote(s) for s in symbols])


async def market_status() -> dict:
    async def load():
        s = await finnhub_get("/stock/market-status", {"exchange": "US"})
        return {"is_open": s.get("isOpen"), "session": s.get("session"), "holiday": s.get("holiday")}
    try:
        return await cached("status", 60, load)
    except Exception:
        return {"is_open": None, "session": None, "holiday": None}


def _ts(entry) -> int:
    for k in ("published", "updated"):
        if entry.get(k):
            try:
                return int(parsedate_to_datetime(entry[k]).timestamp())
            except Exception:
                try:
                    return int(datetime.fromisoformat(entry[k]).timestamp())
                except Exception:
                    pass
    return 0


async def _rss(source: str, url: str) -> list:
    async def load():
        async with httpx.AsyncClient(timeout=10, follow_redirects=True) as c:
            r = await c.get(url, headers={"User-Agent": "Mozilla/5.0 (WallStreetTerminal)"})
        r.raise_for_status()
        feed = feedparser.parse(r.content)
        entries = sorted(feed.entries, key=_ts, reverse=True)[:20]
        gnews = url.startswith("https://news.google.com")
        out = []
        for e in entries:
            title = (e.get("title") or "").strip()
            if not title:
                continue
            if gnews:
                title = re.sub(r"\s+-\s+[^-]{2,40}$", "", title)
            out.append({"id": e.get("id") or e.get("link"), "headline": title, "url": e.get("link"),
                        "summary": "" if gnews else re.sub(r"<[^>]+>", "", e.get("summary", ""))[:300],
                        "source": source, "category": FEED_CATEGORY.get(source, "Markets Media"), "datetime": _ts(e)})
        return out
    try:
        return await cached(f"rss:{source}", 300, load)
    except Exception as e:
        logger.warning(f"RSS {source} failed: {e}")
        return []


async def _finnhub_news() -> list:
    async def load():
        items = await finnhub_get("/news", {"category": "general"})
        return [{"id": str(i.get("id")), "headline": i.get("headline"), "url": i.get("url"), "summary": (i.get("summary") or "")[:300],
                 "source": f"Finnhub · {i.get('source')}", "category": "Markets Media", "datetime": i.get("datetime", 0), "image": i.get("image")}
                for i in items[:40]]
    if not finnhub_configured():
        return []
    try:
        return await cached("news:finnhub", 300, load)
    except Exception:
        return []


async def headlines(source: str = "all", limit: int = 60, category: str = "all") -> list:
    tasks = []
    if source in ("all", "Finnhub") and category in ("all", "markets", "Markets Media"):
        tasks.append(_finnhub_news())
    for name, url in RSS_FEEDS.items():
        cat = FEED_CATEGORY[name]
        in_cat = category == "all" or cat == category or (category == "markets" and cat in MARKET_CATEGORIES)
        if source in ("all", name) and in_cat:
            tasks.append(_rss(name, url))
    items = [i for group in await asyncio.gather(*tasks) for i in group]
    seen, out = set(), []
    for i in sorted(items, key=lambda x: x["datetime"], reverse=True):
        key = i["headline"].lower()[:80]
        if key not in seen:
            seen.add(key)
            out.append(i)
    return out[:limit]


async def company_news(symbol: str) -> list:
    async def load():
        end = datetime.now(timezone.utc).date()
        items = await finnhub_get("/company-news", {"symbol": symbol, "from": str(end - timedelta(days=7)), "to": str(end)})
        return [{"id": str(i.get("id")), "headline": i.get("headline"), "url": i.get("url"), "summary": (i.get("summary") or "")[:300],
                 "source": i.get("source"), "datetime": i.get("datetime", 0)} for i in items[:25]]
    try:
        return await cached(f"cnews:{symbol}", 600, load)
    except Exception:
        return []


async def _sec_get(url: str):
    async with httpx.AsyncClient(timeout=15) as c:
        r = await c.get(url, headers={"User-Agent": _sec_agent(), "Accept-Encoding": "gzip, deflate"})
    r.raise_for_status()
    return r


async def latest_filings(form: str) -> list:
    async def load():
        feed = feedparser.parse((await _sec_get(SEC_CURRENT.format(form=form))).content)
        out = []
        for e in feed.entries:
            m = re.match(r"^(\S+) - (.+?) \((\d+)\)", e.get("title", ""))
            items = re.findall(r"Item [\d.]+: [^<\n]+", re.sub(r"&lt;|&gt;", "", e.get("summary", "")))
            out.append({"form": m.group(1) if m else form, "company": m.group(2) if m else e.get("title"),
                        "cik": m.group(3) if m else None, "url": e.get("link"), "filed": e.get("updated"),
                        "items": items[:4]})
        return out
    try:
        return await cached(f"sec:{form}", 300, load)
    except Exception as e:
        logger.warning(f"SEC feed failed: {e}")
        return []


async def _cik_map() -> dict:
    async def load():
        data = (await _sec_get("https://www.sec.gov/files/company_tickers.json")).json()
        return {v["ticker"].upper(): str(v["cik_str"]).zfill(10) for v in data.values()}
    return await cached("sec:ciks", 86400, load)


async def company_filings(symbol: str) -> list:
    async def load():
        cik = (await _cik_map()).get(symbol.replace(".", "-"))
        if not cik:
            return []
        recent = (await _sec_get(f"https://data.sec.gov/submissions/CIK{cik}.json")).json()["filings"]["recent"]
        out = []
        for form, date, acc, doc in zip(recent["form"], recent["filingDate"], recent["accessionNumber"], recent["primaryDocument"]):
            if form in ("8-K", "10-Q", "10-K"):
                out.append({"form": form, "filed": date,
                            "url": f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{acc.replace('-', '')}/{doc}"})
            if len(out) >= 12:
                break
        return out
    try:
        return await cached(f"secco:{symbol}", 3600, load)
    except Exception as e:
        logger.warning(f"SEC company filings {symbol} failed: {e}")
        return []


async def earnings_week() -> list:
    from zoneinfo import ZoneInfo
    today = datetime.now(ZoneInfo("America/New_York")).date()
    start = today - timedelta(days=today.weekday()) if today.weekday() < 5 else today + timedelta(days=7 - today.weekday())

    async def load():
        data = await finnhub_get("/calendar/earnings", {"from": str(start), "to": str(start + timedelta(days=6))})
        return data.get("earningsCalendar", [])
    try:
        return await cached(f"earnings:{start}", 21600, load)
    except Exception as e:
        logger.warning(f"earnings calendar failed: {e}")
        return []


SEC_DOC_RE = re.compile(r"^https://www\.sec\.gov/Archives/edgar/data/\d+/[\w\-./]+$")


async def filing_text(url: str, max_chars: int = 24000) -> str:
    r = await _sec_get(url)
    html = r.text
    if url.endswith("-index.htm") or url.endswith("-index.html"):
        links = re.findall(r'href="(?:/ix\?doc=)?(/Archives/edgar/data/[^"]+?\.htm)"', html, re.I)
        docs = [l for l in links if "-index" not in l.lower()]
        if not docs:
            raise ValueError("Primary document not found")
        html = (await _sec_get("https://www.sec.gov" + docs[0])).text
    text = re.sub(r"(?is)<ix:header>.*?</ix:header>", " ", html)
    text = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", text)
    text = re.sub(r"(?s)<[^>]+>", " ", text)
    text = re.sub(r"&nbsp;|&#160;", " ", text)
    text = re.sub(r"&amp;", "&", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text[:max_chars]


async def earnings_between(start, end) -> list:
    async def load():
        data = await finnhub_get("/calendar/earnings", {"from": str(start), "to": str(end)})
        return data.get("earningsCalendar", [])
    try:
        return await cached(f"earnings-range:{start}:{end}", 1800, load)
    except Exception as e:
        logger.warning(f"earnings range failed: {e}")
        return []
