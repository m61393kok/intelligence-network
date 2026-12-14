import asyncio
import json
import logging
import re
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional
from urllib.parse import quote_plus

import feedparser
import httpx
from fastapi import Depends, HTTPException

import markets
from server import api_router, db, User, require_auth, require_admin

logger = logging.getLogger(__name__)

ROSTER = json.loads((Path(__file__).parent / "data" / "m49_roster.json").read_text())
MINOR_UNITS = ROSTER["minor_units"]
REGIONS = {"002": "Africa", "142": "Asia", "150": "Europe", "009": "Oceania"}
MIGRATION_ID = "global_markets_v1"
KUSH_ID = "org-kingdom-of-kush"

# US-listed single-country ETFs used as a priced proxy for the local equity market.
ETF_PROXY = {"AU": "EWA", "JP": "EWJ", "CN": "MCHI", "IN": "INDA", "ZA": "EZA", "GB": "EWU", "DE": "EWG", "FR": "EWQ",
             "KR": "EWY", "SG": "EWS", "HK": "EWH", "MY": "EWM", "ID": "EIDO", "TH": "THD", "PH": "EPHE", "NZ": "ENZL",
             "IT": "EWI", "ES": "EWP", "NL": "EWN", "CH": "EWL", "SE": "EWD", "PL": "EPOL", "TR": "TUR", "SA": "KSA",
             "IL": "EIS", "AT": "EWO", "BE": "EWK", "IE": "EIRL", "NO": "ENOR", "DK": "EDEN", "FI": "EFNL", "VN": "VNM",
             "QA": "QAT", "AE": "UAE", "KW": "KWT", "GR": "GREK", "PT": "PGAL"}
OIL = {"SA", "NG", "AO", "DZ", "LY", "AE", "QA", "KW", "IQ", "IR", "KZ", "RU", "NO", "AZ", "OM", "BH", "GA", "CG", "GQ", "TD"}
METALS = {"AU", "ZA", "ZM", "CD", "PG", "MN", "GH", "ML", "BF", "TZ", "ZW", "NA", "BW", "GN", "KZ"}
WB_INDICATORS = {"NY.GDP.MKTP.CD": ("GDP", "USD"), "FP.CPI.TOTL.ZG": ("Inflation, consumer prices", "% y/y"),
                 "FI.RES.TOTL.CD": ("Total reserves incl. gold", "USD"), "GC.DOD.TOTL.GD.ZS": ("Central government debt", "% of GDP"),
                 "NE.RSB.GNFS.CD": ("Trade balance, goods & services", "USD")}
STATUSES = ["Live", "Delayed", "End of Day", "Official Reference", "Indicative", "Evaluated", "Historical", "Stale", "Unavailable"]


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def gap(section: str, reason: str, needed: str) -> dict:
    return {"section": section, "status": "Unavailable", "reason": reason, "needed": needed}


@api_router.on_event("startup")
async def migrate_global_markets():
    await db.gm_countries.create_index("m49", unique=True)
    await db.gm_countries.create_index("slug", unique=True)
    await db.gm_org_profiles.create_index("app_id", unique=True)
    for e in ROSTER["entries"]:
        doc = {**e, "slug": (e["iso2"] or e["m49"]).lower(), "kind": "country",
               "aliases": [_slug(e["name"])] + (["australia", "commonwealth-of-australia"] if e["iso2"] == "AU" else []),
               "roster_source": ROSTER["source"], "roster_retrieved_at": ROSTER["retrieved_at"]}
        await db.gm_countries.update_one({"m49": e["m49"]}, {"$set": doc}, upsert=True)
    await db.gm_org_profiles.update_one({"app_id": KUSH_ID}, {"$setOnInsert": {
        "app_id": KUSH_ID, "name": "Kingdom of Kush", "kind": "organization", "label": "Organization profile",
        "region_code": "002", "region": "Africa", "slug": "kingdom-of-kush", "official_codes": None,
        "payment_jurisdiction": None, "verification_status": "Unverified",
        "verification_note": "Information on this profile is supplied by the organization and has not been independently verified.",
        "attribution": "Source: Kingdom of Kush (organization-supplied)",
        "organization_supplied": {"description": None, "website": None, "contact": None},
        "payment_requirements": ["Provider-approved legal entity details", "Verified jurisdiction of incorporation",
                                 "Completed KYB with the payment provider", "Same eligibility rules as any other organization"],
        "created_at": _now().isoformat()}}, upsert=True)
    await db.schema_migrations.update_one({"id": MIGRATION_ID}, {"$set": {"id": MIGRATION_ID, "applied_at": _now().isoformat(),
                                                                          "countries": len(ROSTER["entries"])}}, upsert=True)


def roster_check(docs: list) -> dict:
    expected = {e["m49"]: e for e in ROSTER["entries"]}
    seen, dups = {}, []
    for d in docs:
        if d["m49"] in seen or (d.get("iso3") and any(x.get("iso3") == d["iso3"] for x in seen.values())):
            dups.append(d["name"])
        seen[d["m49"]] = d
    return {"roster_source": ROSTER["source"], "retrieved_at": ROSTER["retrieved_at"], "expected": len(expected),
            "present": len(seen), "missing": [expected[k]["name"] for k in expected if k not in seen],
            "duplicates": dups, "unexpected": [seen[k]["name"] for k in seen if k not in expected],
            "by_region": {REGIONS[r]: sum(1 for e in ROSTER["entries"] if e["region_code"] == r) for r in REGIONS}}


PUBLIC = {"_id": 0, "m49": 1, "name": 1, "iso2": 1, "iso3": 1, "region": 1, "region_code": 1, "subregion": 1,
          "intermediate": 1, "slug": 1, "currencies": 1, "kind": 1}


def static_coverage(c: dict, ecb_ccys: set) -> dict:
    ccy = (c.get("currencies") or [None])[0]
    return {"equities": "Delayed" if c.get("iso2") in ETF_PROXY else "Unavailable",
            "company_data": "Unavailable", "debt": "Unavailable",
            "fx": "Official Reference" if ccy == "EUR" or ccy in ecb_ccys else "Unavailable",
            "policy_rates": "Unavailable", "economics": "Historical", "news": "Live"}


@api_router.get("/gm/countries")
async def list_countries(q: str = "", region: str = "", user: User = Depends(require_auth)):
    query = {}
    if region in REGIONS:
        query["region_code"] = region
    docs = await db.gm_countries.find(query, PUBLIC).sort("name", 1).to_list(400)
    orgs = await db.gm_org_profiles.find({} if not region or region == "002" else {"region_code": region},
                                         {"_id": 0, "app_id": 1, "name": 1, "label": 1, "region": 1, "slug": 1,
                                          "verification_status": 1, "kind": 1}).to_list(20)
    if q:
        s = q.lower().strip()
        docs = [d for d in docs if s in d["name"].lower() or s == (d.get("iso2") or "").lower() or s == (d.get("iso3") or "").lower()
                or s == d["m49"] or any(s in c.lower() for c in d.get("currencies", []))]
        orgs = [o for o in orgs if s in o["name"].lower()]
    ecb = set((await ecb_rates()).get("rates", {}))
    for d in docs:
        d["coverage"] = static_coverage(d, ecb)
    return {"countries": docs, "organizations": orgs, "roster": {"source": ROSTER["source"], "retrieved_at": ROSTER["retrieved_at"]}}


@api_router.get("/gm/search-index")
async def search_index():
    docs = await db.gm_countries.find({}, {"_id": 0, "name": 1, "slug": 1, "region": 1, "iso2": 1, "iso3": 1, "currencies": 1}).sort("name", 1).to_list(400)
    orgs = await db.gm_org_profiles.find({}, {"_id": 0, "app_id": 1, "name": 1, "region": 1, "label": 1}).to_list(20)
    return {"countries": docs, "organizations": orgs}


@api_router.get("/gm/favorites")
async def get_favorites(user: User = Depends(require_auth)):
    doc = await db.gm_favorites.find_one({"user_id": user.user_id}, {"_id": 0, "slugs": 1})
    return {"slugs": (doc or {}).get("slugs", [])}


@api_router.post("/gm/favorites/{slug}")
async def add_favorite(slug: str, user: User = Depends(require_auth)):
    if not await db.gm_countries.find_one({"slug": slug.lower()}, {"_id": 1}):
        raise HTTPException(404, "Country not found")
    if await db.gm_favorites.count_documents({"user_id": user.user_id, "slugs.49": {"$exists": True}}):
        raise HTTPException(400, "You can star up to 50 countries")
    await db.gm_favorites.update_one({"user_id": user.user_id}, {"$addToSet": {"slugs": slug.lower()}}, upsert=True)
    return await get_favorites(user)


@api_router.delete("/gm/favorites/{slug}")
async def remove_favorite(slug: str, user: User = Depends(require_auth)):
    await db.gm_favorites.update_one({"user_id": user.user_id}, {"$pull": {"slugs": slug.lower()}})
    return await get_favorites(user)


@api_router.get("/gm/resolve/{key}")
async def resolve(key: str, user: User = Depends(require_auth)):
    k = key.lower()
    c = await db.gm_countries.find_one({"$or": [{"slug": k}, {"aliases": k}, {"m49": key}, {"iso3": key.upper()}]}, {"_id": 0, "slug": 1})
    if c:
        return {"kind": "country", "slug": c["slug"]}
    o = await db.gm_org_profiles.find_one({"$or": [{"slug": k}, {"app_id": k}]}, {"_id": 0, "app_id": 1})
    if o:
        return {"kind": "organization", "app_id": o["app_id"]}
    raise HTTPException(404, "No market profile found")


@api_router.get("/gm/org/{app_id}")
async def org_profile(app_id: str, user: User = Depends(require_auth)):
    o = await db.gm_org_profiles.find_one({"$or": [{"app_id": app_id}, {"slug": app_id}]}, {"_id": 0})
    if not o:
        raise HTTPException(404, "Organization profile not found")
    return o


# ---- Data sources ----

async def ecb_rates() -> dict:
    async def load():
        async with httpx.AsyncClient(timeout=10) as c:
            r = await c.get("https://www.ecb.europa.eu/stats/eurofxref/eurofxref-hist-90d.xml")
            r.raise_for_status()
        root = ET.fromstring(r.content)
        days = [(d.get("time"), {x.get("currency"): float(x.get("rate")) for x in d}) for d in root.iter() if d.get("time")]
        days.sort()
        latest_date, latest = days[-1]
        return {"date": latest_date, "rates": latest, "history": days}
    try:
        return await markets.cached("ecb-90d", 3600, load)
    except Exception as e:
        logger.warning(f"ECB rates unavailable: {e}")
        return {"date": None, "rates": {}, "history": []}


def _ecb_status(date: Optional[str]) -> str:
    if not date:
        return "Unavailable"
    age = (_now().date() - datetime.fromisoformat(date).date()).days
    return "Official Reference" if age <= 4 else "Stale"


async def fx_section(ccy: Optional[str]) -> dict:
    ecb = await ecb_rates()
    src = "European Central Bank euro foreign exchange reference rates"
    if not ccy or (ccy != "EUR" and ccy not in ecb["rates"]):
        return {"pairs": [], "gaps": [gap("FX reference rate", f"{ccy or 'This currency'} is not in the ECB reference set",
                                          "Central-bank reference feed or licensed FX vendor")]}
    per_eur = 1.0 if ccy == "EUR" else ecb["rates"][ccy]
    usd = ecb["rates"].get("USD")
    status = _ecb_status(ecb["date"])
    pairs = [{"pair": f"EUR/{ccy}", "rate": per_eur, "source": src, "as_of": ecb["date"], "status": status, "type": "Official Reference"}] if ccy != "EUR" else []
    if usd and ccy != "USD":
        pairs.append({"pair": f"USD/{ccy}", "rate": round(per_eur / usd, 6), "source": f"Derived cross from {src}",
                      "as_of": ecb["date"], "status": "Indicative", "type": "Indicative (cross-rate, not executable)"})
    hist = [{"date": d, "rate": (1.0 if ccy == "EUR" else r.get(ccy)) / (r.get("USD") or 1) if ccy != "USD" else 1 / (r.get("USD") or 1)}
            for d, r in ecb["history"] if ccy == "EUR" or r.get(ccy)]
    return {"pairs": pairs, "history": {"series": "USD/" + ccy if ccy != "USD" else "EUR/USD (inverse)", "points": hist,
                                         "source": src, "status": "Historical"},
            "gaps": [gap("Central-bank policy rate", "No licensed or official policy-rate feed connected",
                         "National central bank release feed or BIS policy-rate dataset")]}


async def economics_section(iso3: str, indicators: dict = None, key: str = "wb") -> dict:
    indicators = indicators or WB_INDICATORS

    async def load():
        url = f"https://api.worldbank.org/v2/country/{iso3}/indicator/{';'.join(indicators)}"
        async with httpx.AsyncClient(timeout=40) as c:
            r = await c.get(url, params={"format": "json", "source": 2, "mrv": 10, "per_page": 200})
            r.raise_for_status()
        body = r.json()
        if isinstance(body, list) and body and isinstance(body[0], dict) and body[0].get("message"):
            raise ValueError(f"World Bank rejected the request: {body[0]['message'][0].get('value')}")
        return body[1] if isinstance(body, list) and len(body) > 1 and body[1] else []
    try:
        rows = await markets.cached(f"{key}:{iso3}", 21600, load)
    except Exception as e:
        logger.warning(f"World Bank {iso3} failed: {type(e).__name__} {e}")
        rows = None
    out, gaps = [], []
    for code, (label, unit) in indicators.items():
        series = sorted([{"period": x["date"], "value": x["value"]} for x in (rows or []) if x["indicator"]["id"] == code], key=lambda p: p["period"])
        latest = next((p for p in reversed(series) if p["value"] is not None), None)
        if not latest:
            gaps.append(gap(label, "No observation published by the World Bank for this economy" if rows is not None else "World Bank API unreachable",
                            "National statistics agency release"))
            continue
        status = "Historical" if int(latest["period"]) >= _now().year - 3 else "Stale"
        out.append({"indicator": label, "code": code, "unit": unit, "value": latest["value"], "period": latest["period"],
                    "series": series, "source": "World Bank World Development Indicators API", "status": status,
                    "currency": "USD" if unit == "USD" else None})
    return {"indicators": out, "gaps": gaps}


def _freshness(ts: Optional[int], status: dict) -> str:
    if not ts:
        return "Unavailable"
    age = (_now() - datetime.fromtimestamp(ts, timezone.utc)).total_seconds()
    if status.get("is_open"):
        return "Live" if age <= 900 else "Delayed" if age <= 3600 else "Stale"
    return "End of Day" if age <= 4 * 86400 else "Stale"


async def _fh_quote(symbol: str) -> dict:
    if not markets.finnhub_configured():
        return {}
    try:
        return await markets.cached(f"gmq:{symbol}", 120, lambda: markets.finnhub_get("/quote", {"symbol": symbol}))
    except Exception as e:
        logger.warning(f"Finnhub {symbol} failed: {e}")
        return {}


async def equities_section(iso2: str) -> dict:
    gaps = [gap("Local exchange index & order-book depth", "No licensed local-exchange feed connected",
                "Exchange market-data licence (display + redistribution) or authorized vendor"),
            gap("Historical price charts", "Historical candles need a licensed historical feed",
                "Finnhub premium candles or exchange end-of-day licence")]
    sym = ETF_PROXY.get(iso2)
    if not sym:
        return {"instruments": [], "gaps": [gap("Equities", "No priced instrument covered for this market",
                                                "Local exchange or authorized vendor feed")] + gaps[1:]}
    q, st = await asyncio.gather(_fh_quote(sym), markets.market_status())
    status = _freshness(q.get("t"), st) if q.get("c") else "Unavailable"
    inst = {"ticker": sym, "name": f"iShares/single-country ETF proxy for {iso2} equities", "exchange": "NYSE Arca (US-listed proxy)",
            "price": q.get("c") or None, "open": q.get("o") or None, "high": q.get("h") or None, "low": q.get("l") or None,
            "close": q.get("pc") or None, "change": q.get("d"), "change_pct": q.get("dp"), "volume": None, "currency": "USD",
            "as_of": datetime.fromtimestamp(q["t"], timezone.utc).isoformat() if q.get("t") else None, "status": status,
            "source": "Finnhub quote API (configured key; display rights per Finnhub plan, redistribution unverified)"}
    return {"instruments": [inst], "gaps": gaps + [gap("Volume", "Not returned by the configured quote endpoint", "Licensed trade feed")]}


async def commodities_section(iso2: str) -> list:
    picks = [("GLD", "Gold (SPDR Gold Shares proxy)")]
    if iso2 in OIL:
        picks.insert(0, ("USO", "Crude oil (United States Oil Fund proxy)"))
    if iso2 in METALS:
        picks.append(("CPER", "Copper (United States Copper Index Fund proxy)"))
    st = await markets.market_status()
    out = []
    for sym, label in picks:
        q = await _fh_quote(sym)
        out.append({"benchmark": label, "ticker": sym, "price": q.get("c") or None, "currency": "USD",
                    "as_of": datetime.fromtimestamp(q["t"], timezone.utc).isoformat() if q.get("t") else None,
                    "status": _freshness(q.get("t"), st) if q.get("c") else "Unavailable", "source": "Finnhub quote API"})
    return out


async def news_section(name: str, topic: str = "economy OR markets OR stocks") -> dict:
    url = f"https://news.google.com/rss/search?q={quote_plus(name + ' ' + topic)}&hl=en-US&gl=US&ceid=US:en"

    async def load():
        async with httpx.AsyncClient(timeout=10, follow_redirects=True) as c:
            r = await c.get(url, headers={"User-Agent": "Mozilla/5.0 (WallStreetTerminal)"})
            r.raise_for_status()
        f = feedparser.parse(r.content)
        items = []
        for e in f.entries[:15]:
            outlet = (e.get("source") or {}).get("title") or "Unknown outlet"
            title = re.sub(r"\s+-\s+[^-]{2,60}$", "", e.get("title", "")).strip()
            ts = markets._ts(e)
            items.append({"headline": title, "outlet": outlet, "url": e.get("link"),
                          "published_at": datetime.fromtimestamp(ts, timezone.utc).isoformat() if ts else None})
        return items
    try:
        items = await markets.cached(f"gmnews:{name}:{topic}", 900, load)
    except Exception as e:
        logger.warning(f"country news {name} failed: {e}")
        items = []
    return {"items": items, "aggregator": "Google News search (links to original publishers)", "status": "Live" if items else "Unavailable"}


@api_router.get("/gm/countries/{slug}")
async def country_page(slug: str, user: User = Depends(require_auth)):
    c = await db.gm_countries.find_one({"$or": [{"slug": slug.lower()}, {"aliases": slug.lower()}]}, {"_id": 0})
    if not c:
        raise HTTPException(404, "Country not found")
    ccy = (c.get("currencies") or [None])[0]
    eq, fx, econ, comm, news = await asyncio.gather(equities_section(c["iso2"]), fx_section(ccy), economics_section(c["iso3"]),
                                                    commodities_section(c["iso2"]), news_section(c["name"]))
    sections = {
        "equities": eq,
        "company_data": {"items": [], "gaps": [gap("Filings, statements, dividends, corporate actions, estimates",
                                                   "No licensed company-fundamentals feed for this market",
                                                   "Exchange disclosure feed or authorized fundamentals vendor")]},
        "debt": {"items": [], "gaps": [gap("Government & corporate bonds, auctions, sovereign Eurobonds",
                                           "No debt-management-office or evaluated-pricing feed connected",
                                           "National debt-management office releases or licensed evaluated bond pricing")]},
        "fx": fx, "economics": {**econ, "commodities": comm}, "news": news,
    }
    coverage = {k: next((i["status"] for i in (v.get("instruments") or v.get("pairs") or v.get("indicators") or [])), None)
                or ("Live" if k == "news" and v.get("items") else "Unavailable") for k, v in sections.items()}
    await db.gm_countries.update_one({"m49": c["m49"]}, {"$set": {"coverage": coverage, "coverage_checked_at": _now().isoformat()}})
    return {"country": {k: c.get(k) for k in PUBLIC if k != "_id"} | {"roster_source": c["roster_source"],
            "roster_retrieved_at": c["roster_retrieved_at"], "minor_units": {x: MINOR_UNITS.get(x, 2) for x in c.get("currencies", [])}},
            "sections": sections, "coverage": coverage, "statuses": STATUSES, "demo_data": False,
            "payment_note": "Market coverage is independent of payment eligibility. Check Trade Settlement for supported corridors."}


@api_router.get("/gm/admin/roster-check")
async def admin_roster_check(user: User = Depends(require_admin)):
    docs = await db.gm_countries.find({}, {"_id": 0, "m49": 1, "name": 1, "iso3": 1}).to_list(500)
    au = await db.gm_countries.count_documents({"$or": [{"iso2": "AU"}, {"aliases": "australia"}]})
    kush_in_countries = await db.gm_countries.count_documents({"name": {"$regex": "kush", "$options": "i"}})
    return {**roster_check(docs), "australia_canonical_records": au, "kush_in_country_table": kush_in_countries,
            "kush_profile": await db.gm_org_profiles.count_documents({"app_id": KUSH_ID})}


# ---- Watchlist strip & country currency alerts ----
from fastapi import BackgroundTasks, Request  # noqa: E402
from pydantic import BaseModel, Field  # noqa: E402
import mailer  # noqa: E402
from html import escape as html_escape  # noqa: E402


def _usd_cross(rates: dict, ccy: str) -> Optional[float]:
    usd = rates.get("USD")
    if not usd:
        return None
    if ccy == "USD":
        return 1.0
    per_eur = 1.0 if ccy == "EUR" else rates.get(ccy)
    return per_eur / usd if per_eur else None


async def currency_move(ccy: Optional[str]) -> dict:
    ecb = await ecb_rates()
    hist = ecb["history"]
    if not ccy or ccy == "USD" or len(hist) < 2:
        return {"currency": ccy, "pair": None, "status": "Unavailable",
                "note": "US dollar is the base currency" if ccy == "USD" else "No ECB reference rate"}
    (d0, r0), (d1, r1) = hist[-2], hist[-1]
    a, b = _usd_cross(r0, ccy), _usd_cross(r1, ccy)
    if not a or not b:
        return {"currency": ccy, "pair": f"USD/{ccy}", "status": "Unavailable", "note": f"{ccy} is not in the ECB reference set"}
    # Positive = local currency strengthened vs USD (fewer units per dollar)
    return {"currency": ccy, "pair": f"USD/{ccy}", "rate": round(b, 6), "prev_rate": round(a, 6), "as_of": d1, "prev_date": d0,
            "change_pct": round((a / b - 1) * 100, 3), "status": _ecb_status(d1),
            "source": "Derived from European Central Bank euro reference rates (indicative)"}


async def currency_spark(ccy: Optional[str], days: int = 30) -> list:
    if not ccy or ccy == "USD":
        return []
    ecb = await ecb_rates()
    cutoff = (_now().date().toordinal() - days)
    return [{"date": d, "rate": round(v, 6)} for d, r in ecb["history"]
            if datetime.fromisoformat(d).date().toordinal() >= cutoff and (v := _usd_cross(r, ccy))]


async def starred_movers(top: int = 12, threshold: float = 0.75, limit: int = 3) -> list:
    """Most-starred countries (aggregate counts only) whose currency moved sharply on the latest ECB day."""
    counts = await db.gm_favorites.aggregate([{"$unwind": "$slugs"}, {"$group": {"_id": "$slugs", "n": {"$sum": 1}}},
                                              {"$sort": {"n": -1}}, {"$limit": top}]).to_list(top)
    out = []
    for row in counts:
        c = await db.gm_countries.find_one({"slug": row["_id"]}, {"_id": 0, "name": 1, "currencies": 1})
        if not c:
            continue
        m = await currency_move((c.get("currencies") or [None])[0])
        if m.get("change_pct") is not None and abs(m["change_pct"]) >= threshold:
            out.append({"name": c["name"], "stars": row["n"], **m})
    return sorted(out, key=lambda m: -abs(m["change_pct"]))[:limit]


@api_router.get("/gm/favorites/strip")
async def favorites_strip(user: User = Depends(require_auth)):
    doc = await db.gm_favorites.find_one({"user_id": user.user_id}, {"_id": 0, "slugs": 1})
    slugs = (doc or {}).get("slugs", [])
    countries = await db.gm_countries.find({"slug": {"$in": slugs}}, {"_id": 0, "name": 1, "slug": 1, "iso2": 1, "currencies": 1}).to_list(60)
    countries.sort(key=lambda c: slugs.index(c["slug"]))

    async def row(c):
        ccy = (c.get("currencies") or [None])[0]
        fx, eq = await asyncio.gather(currency_move(ccy), equities_section(c["iso2"]))
        inst = (eq.get("instruments") or [None])[0]
        market = {"ticker": inst["ticker"], "change_pct": inst.get("change_pct"), "status": inst.get("status"),
                  "label": "US-listed ETF proxy"} if inst and inst.get("change_pct") is not None else None
        return {"slug": c["slug"], "name": c["name"], "fx": fx, "market": market, "spark": await currency_spark(ccy)}
    return {"items": await asyncio.gather(*[row(c) for c in countries])}


class CountryAlertSettings(BaseModel):
    enabled: bool
    threshold_pct: float = Field(1.0, ge=0.25, le=10)


@api_router.get("/gm/alerts/settings")
async def get_country_alerts(user: User = Depends(require_auth)):
    doc = await db.gm_alert_settings.find_one({"user_id": user.user_id}, {"_id": 0, "enabled": 1, "threshold_pct": 1})
    return doc or {"enabled": False, "threshold_pct": 1.0}


@api_router.put("/gm/alerts/settings")
async def set_country_alerts(req: CountryAlertSettings, user: User = Depends(require_auth)):
    from server import get_access
    if req.enabled and not (await get_access(user))["has_vault_access"]:
        raise HTTPException(403, "Country alerts are for paying members")
    await db.gm_alert_settings.update_one({"user_id": user.user_id}, {"$set": {**req.model_dump(), "user_id": user.user_id}}, upsert=True)
    return req.model_dump()


def _country_alert_html(name: str, moves: list) -> str:
    from server import _email_shell
    rows = "".join(f'<tr><td style="padding:6px 16px 6px 0;color:#fff;font-size:13px">{html_escape(m["name"])}</td>'
                   f'<td style="padding:6px 16px 6px 0;color:#888;font-size:13px">{html_escape(m["pair"])} {m["rate"]:,.4f}</td>'
                   f'<td style="padding:6px 0;color:#fff;font-size:13px">{html_escape(m["currency"])} {"+" if m["change_pct"] > 0 else ""}{m["change_pct"]:.2f}% vs USD</td></tr>'
                   for m in moves)
    inner = (f'<p style="color:#ccc">Hi {html_escape((name or "there").split()[0])}, these starred countries\' currencies moved sharply '
             f'on the latest European Central Bank reference day ({html_escape(moves[0]["as_of"])}):</p>'
             f'<table role="presentation" style="border-top:1px solid #333;margin-top:12px">{rows}</table>'
             f'<p style="color:#888;font-size:12px">Rates are indicative cross rates derived from ECB reference data, not executable quotes.</p>')
    return _email_shell("COUNTRY ALERT", "Sharp currency moves in your starred countries", inner, "", "Open Global Markets",
                        "turned on country currency alerts", path="/global-markets")


async def run_country_alerts(run_key: str):
    from server import get_access, _finish_run
    sent = 0
    try:
        async for s in db.gm_alert_settings.find({"enabled": True}, {"_id": 0}):
            user_doc = await db.users.find_one({"user_id": s["user_id"]}, {"_id": 0})
            fav = await db.gm_favorites.find_one({"user_id": s["user_id"]}, {"_id": 0, "slugs": 1})
            if not user_doc or not (fav or {}).get("slugs"):
                continue
            user = User(**user_doc)
            if not (await get_access(user))["has_vault_access"]:
                continue
            moves = []
            async for c in db.gm_countries.find({"slug": {"$in": fav["slugs"]}}, {"_id": 0, "name": 1, "currencies": 1}):
                m = await currency_move((c.get("currencies") or [None])[0])
                if m.get("change_pct") is not None and abs(m["change_pct"]) >= s.get("threshold_pct", 1.0):
                    moves.append({**m, "name": c["name"]})
            if not moves:
                continue
            key = {"user_id": user.user_id, "kind": "country-fx", "date": moves[0]["as_of"]}
            if await db.alert_log.find_one(key):
                continue
            try:
                await mailer.send_email(to=user.email, subject=f"Currency alert: {', '.join(m['name'] for m in moves[:3])}"[:150],
                                        html=_country_alert_html(user.name, moves))
                await db.alert_log.insert_one({**key, "countries": [m["name"] for m in moves], "sent_at": _now().isoformat()})
                sent += 1
            except mailer.EmailUnavailable as e:
                logger.warning(f"Country alert not sent to {user.user_id}: {e}")
            await asyncio.sleep(1)
        await _finish_run(run_key, "done", sent=sent)
    except Exception as e:
        logger.error(f"Country alerts failed: {e}")
        await _finish_run(run_key, "failed", error=str(e)[:300], sent=sent)


@api_router.post("/cron/country-alerts")
async def cron_country_alerts(request: Request, background_tasks: BackgroundTasks):
    # Cron endpoints must ack 2xx immediately; enqueue/background the actual work.
    from server import _check_cron, _claim_run
    _check_cron(request)
    try:
        await request.json()
    except Exception:
        raise HTTPException(400, "Invalid body")
    run_key = f"country-alerts:{_now().date().isoformat()}"
    if not await _claim_run(run_key):
        return {"accepted": True, "duplicate": True}
    background_tasks.add_task(run_country_alerts, run_key)
    return {"accepted": True}


@api_router.post("/gm/alerts/preview")
async def preview_country_alert(user: User = Depends(require_auth)):
    fav = await db.gm_favorites.find_one({"user_id": user.user_id}, {"_id": 0, "slugs": 1})
    moves = []
    async for c in db.gm_countries.find({"slug": {"$in": (fav or {}).get("slugs", [])}}, {"_id": 0, "name": 1, "currencies": 1}):
        m = await currency_move((c.get("currencies") or [None])[0])
        if m.get("change_pct") is not None:
            moves.append({**m, "name": c["name"]})
    if not moves:
        raise HTTPException(400, "Star at least one country with an ECB reference currency first")
    try:
        await mailer.send_email(to=user.email, subject="Preview: your country currency alert", html=_country_alert_html(user.name, moves[:5]))
    except mailer.EmailUnavailable as e:
        raise HTTPException(503, f"Email is unavailable right now ({e})")
    return {"sent": True, "to": user.email}
