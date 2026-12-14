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


async def economics_section(iso3: str) -> dict:
    async def load():
        url = f"https://api.worldbank.org/v2/country/{iso3}/indicator/{';'.join(WB_INDICATORS)}"
        async with httpx.AsyncClient(timeout=15) as c:
            r = await c.get(url, params={"format": "json", "source": 2, "mrv": 10, "per_page": 200})
            r.raise_for_status()
        body = r.json()
        return body[1] if isinstance(body, list) and len(body) > 1 and body[1] else []
    try:
        rows = await markets.cached(f"wb:{iso3}", 21600, load)
    except Exception as e:
        logger.warning(f"World Bank {iso3} failed: {e}")
        rows = None
    out, gaps = [], []
    for code, (label, unit) in WB_INDICATORS.items():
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


async def news_section(name: str) -> dict:
    url = f"https://news.google.com/rss/search?q={quote_plus(name + ' economy OR markets OR stocks')}&hl=en-US&gl=US&ceid=US:en"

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
        items = await markets.cached(f"gmnews:{name}", 900, load)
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
