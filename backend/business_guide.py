import asyncio
import json
import logging
import re
from datetime import datetime, timedelta, timezone

from fastapi import Depends, HTTPException

from server import api_router, db, User, require_auth, get_access
from global_markets import economics_section, news_section, gap

logger = logging.getLogger(__name__)

BUSINESS_INDICATORS = {
    "BX.KLT.DINV.WD.GD.ZS": ("Foreign direct investment, net inflows", "% of GDP"),
    "FS.AST.PRVT.GD.ZS": ("Domestic credit to private sector", "% of GDP"),
    "FR.INR.LEND": ("Bank lending interest rate", "%"),
    "GC.TAX.TOTL.GD.ZS": ("Tax revenue", "% of GDP"),
    "NE.TRD.GNFS.ZS": ("Trade (exports + imports)", "% of GDP"),
    "EG.ELC.ACCS.ZS": ("Access to electricity", "% of population"),
    "IT.NET.USER.ZS": ("Individuals using the Internet", "% of population"),
    "SL.UEM.TOTL.ZS": ("Unemployment", "% of labor force"),
    "SP.POP.GROW": ("Population growth", "% annual"),
    "SP.URB.TOTL.IN.ZS": ("Urban population", "% of total"),
}
GUIDE_TTL_DAYS = 30
_locks: dict = {}
_tasks: set = set()


def _spawn(coro):
    t = asyncio.create_task(coro)
    _tasks.add(t)
    t.add_done_callback(_tasks.discard)

GUIDE_SYSTEM = ("You are the country research desk of WALL STREET TERMINAL. Using web search, you write a precise, sourced guide to doing "
                "business in one country, preferring official sources (government investment-promotion agencies, company registries, tax "
                "authorities, central banks, World Bank, IMF, OECD, UN, WTO) and reputable outlets. Every factual item must carry the URL "
                "where you read it. Never invent figures, fees, laws or dates; when unsure, say it is unconfirmed. Clearly separate today's "
                "facts from long-range outlooks: outlooks to 2075 are scenarios grounded in cited structural trends (demographics, "
                "urbanisation, energy transition, technology adoption, resources), never predictions or investment advice. Return ONLY JSON.")


def _guide_prompt(name: str, scope: str) -> str:
    return (f"Research how to do business in {scope}. Return ONLY JSON with keys:\n"
            '"overview" (3-4 sentences on the business climate today),\n'
            '"setup_steps" (list of {"step","detail","source"}: registering a company, licences, tax registration, bank account, foreign-ownership rules),\n'
            '"taxes" (list of {"item","detail","source"}: corporate income tax, VAT/GST, withholding, special zones),\n'
            '"incentives" (list of {"item","detail","source"}),\n'
            '"risks" (list of {"item","detail","source"}: currency controls, regulation, security, infrastructure),\n'
            '"trending_now" (5-8 items {"sector","why","evidence","source"}: profitable or fast-growing sectors today with a cited data point),\n'
            '"outlook" (list of exactly 3 {"horizon","themes":[{"sector","rationale","source"}]} for horizons "2026-2035", "2035-2050", "2050-2075"),\n'
            '"official_links" (list of {"name","url"}: investment agency, company registry, tax authority).\n'
            f"Scope: {name}.")


def _valid_url(u) -> bool:
    return isinstance(u, str) and u.startswith("http") and len(u) < 400


_CITE = re.compile(r"</?cite[^>]*(?:>|$)")


def _strip(v):
    if isinstance(v, str):
        return _CITE.sub("", v)
    if isinstance(v, list):
        return [_strip(x) for x in v]
    if isinstance(v, dict):
        return {k: _strip(x) for k, x in v.items()}
    return v


def _clean_guide(d: dict) -> dict:
    d = _strip(d)
    def items(key, fields):
        out = []
        for x in d.get(key) or []:
            if isinstance(x, dict) and _valid_url(x.get("source")):
                out.append({f: str(x.get(f) or "")[:600] for f in fields} | {"source": x["source"]})
        return out[:10]
    outlook = []
    for h in (d.get("outlook") or [])[:3]:
        if isinstance(h, dict):
            themes = [{"sector": str(t.get("sector", ""))[:120], "rationale": str(t.get("rationale", ""))[:600], "source": t["source"]}
                      for t in h.get("themes") or [] if isinstance(t, dict) and _valid_url(t.get("source"))][:6]
            outlook.append({"horizon": str(h.get("horizon", ""))[:20], "themes": themes})
    return {"overview": str(d.get("overview") or "")[:1500], "setup_steps": items("setup_steps", ("step", "detail")),
            "taxes": items("taxes", ("item", "detail")), "incentives": items("incentives", ("item", "detail")),
            "risks": items("risks", ("item", "detail")), "trending_now": items("trending_now", ("sector", "why", "evidence")),
            "outlook": outlook, "official_links": [{"name": str(x.get("name", ""))[:120], "url": x["url"]} for x in d.get("official_links") or []
                                                   if isinstance(x, dict) and _valid_url(x.get("url"))][:8]}


def _parse(text: str) -> dict:
    m = re.search(r"\{[\s\S]*\}", text)
    if not m:
        raise ValueError("No JSON in AI response")
    return json.loads(m.group(0))


async def _generate(key: str, name: str, scope: str) -> dict:
    from vault import _run_llm
    lock = _locks.setdefault(key, asyncio.Lock())
    async with lock:
        doc = await db.business_guides.find_one({"key": key}, {"_id": 0})
        fresh = doc and doc.get("status") == "ready" and datetime.fromisoformat(doc["generated_at"]) > datetime.now(timezone.utc) - timedelta(days=GUIDE_TTL_DAYS)
        if fresh:
            return doc
        await db.business_guides.update_one({"key": key}, {"$set": {"key": key, "status": "generating", "started_at": datetime.now(timezone.utc).isoformat()}}, upsert=True)
        try:
            guide = _clean_guide(_parse(await _run_llm(_guide_prompt(name, scope), system=GUIDE_SYSTEM, searches=10)))
            doc = {"key": key, "name": name, "status": "ready", "guide": guide, "generated_at": datetime.now(timezone.utc).isoformat(),
                   "method": "AI research with live web search (Claude); every item links to its source. Outlooks are scenarios, not forecasts."}
        except Exception as e:
            logger.error(f"Business guide {key} failed: {e}")
            doc = {"key": key, "status": "failed", "error": "Research could not be completed — try again in a few minutes"}
        await db.business_guides.update_one({"key": key}, {"$set": doc}, upsert=True)
        return await db.business_guides.find_one({"key": key}, {"_id": 0})


async def _member(user: User = Depends(require_auth)) -> User:
    if not (await get_access(user))["has_vault_access"]:
        raise HTTPException(403, "Country business guides are for WST Insider and WST Inner Circle members")
    return user


@api_router.get("/gm/countries/{slug}/business")
async def country_business(slug: str, user: User = Depends(require_auth)):
    c = await db.gm_countries.find_one({"$or": [{"slug": slug.lower()}, {"aliases": slug.lower()}]}, {"_id": 0})
    if not c:
        raise HTTPException(404, "Country not found")
    ind, news = await asyncio.gather(economics_section(c["iso3"], BUSINESS_INDICATORS, "wbbiz2"),
                                     news_section(c["name"], "business OR investment OR regulation OR startups"))
    guide = await db.business_guides.find_one({"key": f"country:{c['slug']}"}, {"_id": 0})
    note = gap("Ease of Doing Business ranking", "The World Bank discontinued the Doing Business report in 2021; its successor B-READY covers a subset of economies",
               "World Bank B-READY report for covered economies")
    return {"indicators": ind, "news": news, "guide": guide, "gaps": [note],
            "indicator_note": "The World Bank retired its Doing Business indicators (days and procedures to start a company, total tax rate); "
                              "setup steps, fees and tax rates below come from the AI guide with links to official sources."}


@api_router.post("/gm/countries/{slug}/business/guide")
async def country_guide(slug: str, user: User = Depends(_member)):
    c = await db.gm_countries.find_one({"$or": [{"slug": slug.lower()}, {"aliases": slug.lower()}]}, {"_id": 0})
    if not c:
        raise HTTPException(404, "Country not found")
    key = f"country:{c['slug']}"
    doc = await db.business_guides.find_one({"key": key}, {"_id": 0})
    if doc and doc.get("status") == "generating":
        return doc
    if doc and doc.get("status") == "ready" and datetime.fromisoformat(doc["generated_at"]) > datetime.now(timezone.utc) - timedelta(days=GUIDE_TTL_DAYS):
        return doc
    _spawn(_generate(key, c["name"], c["name"]))
    return {"key": key, "status": "generating"}


@api_router.get("/gm/global-outlook")
async def global_outlook(user: User = Depends(require_auth)):
    return await db.business_guides.find_one({"key": "global"}, {"_id": 0}) or {"key": "global", "status": "missing"}


@api_router.post("/gm/global-outlook")
async def refresh_global_outlook(user: User = Depends(_member)):
    doc = await db.business_guides.find_one({"key": "global"}, {"_id": 0})
    if doc and doc.get("status") in ("generating",):
        return doc
    if doc and doc.get("status") == "ready" and datetime.fromisoformat(doc["generated_at"]) > datetime.now(timezone.utc) - timedelta(days=GUIDE_TTL_DAYS):
        return doc
    _spawn(_generate("global", "the world", "the global economy (cross-border business, the most profitable and fastest-growing sectors worldwide by region)"))
    return {"key": "global", "status": "generating"}


@api_router.on_event("startup")
async def guide_index():
    await db.business_guides.create_index("key", unique=True)
    async for g in db.business_guides.find({"status": "ready"}, {"_id": 0, "key": 1, "guide": 1}):
        cleaned = _strip(g["guide"])
        if cleaned != g["guide"]:
            await db.business_guides.update_one({"key": g["key"]}, {"$set": {"guide": cleaned}})
    await db.business_guides.update_many({"status": "generating"}, {"$set": {"status": "failed", "error": "Interrupted by a restart — try again"}})
