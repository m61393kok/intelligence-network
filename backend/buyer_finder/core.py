"""Pure logic for the Buyer Finder: scoring, recency, tiers, dedupe and anti-fabrication checks (no I/O)."""
import hashlib
import re
from datetime import datetime, timezone
from typing import Optional
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode

WEIGHTS = {"intent": 35, "fit": 25, "urgency": 15, "authority": 15, "recency": 10}
TIERS = [(85, "hot"), (65, "warm"), (40, "potential"), (0, "low")]
INTENT_PHRASES = [
    "looking for", "where can i buy", "can anyone recommend", "recommend", "we need a supplier", "need a supplier",
    "looking for investors", "looking for a manufacturer", "request for quotation", "rfq", "request for proposal", "rfp",
    "seeking business partners", "seeking partner", "who provides", "ready to purchase", "ready to buy",
    "looking for alternatives", "alternative to", "need a vendor", "want to buy", "sourcing", "tender", "procurement",
]
TRACKING_PARAMS = {"utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content", "fbclid", "gclid", "s", "t", "ref", "si"}
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")


def clamp(v, hi: int) -> int:
    try:
        return max(0, min(hi, int(round(float(v)))))
    except (TypeError, ValueError):
        return 0


def recency_points(published_at: Optional[str], now: Optional[datetime] = None) -> int:
    if not published_at:
        return 0
    try:
        dt = datetime.fromisoformat(published_at.replace("Z", "+00:00"))
    except ValueError:
        return 0
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    hours = ((now or datetime.now(timezone.utc)) - dt).total_seconds() / 3600
    for limit, pts in ((24, 10), (72, 8), (168, 6), (720, 3)):
        if hours <= limit:
            return pts
    return 0


def tier(score: int) -> str:
    return next(name for floor, name in TIERS if score >= floor)


def score(parts: dict, published_at: Optional[str], now: Optional[datetime] = None) -> dict:
    out = {k: clamp(parts.get(k), WEIGHTS[k]) for k in ("intent", "fit", "urgency", "authority")}
    out["recency"] = recency_points(published_at, now)
    total = sum(out.values())
    return {"breakdown": out, "score": total, "tier": tier(total)}


def canonical_url(url: str) -> str:
    if not url:
        return ""
    p = urlsplit(url.strip())
    host = p.netloc.lower().removeprefix("www.").removeprefix("m.").removeprefix("old.")
    host = {"twitter.com": "x.com", "mobile.twitter.com": "x.com"}.get(host, host)
    q = urlencode(sorted((k, v) for k, v in parse_qsl(p.query) if k.lower() not in TRACKING_PARAMS))
    return urlunsplit(("https", host, p.path.rstrip("/") or "/", q, ""))


def text_fingerprint(text: str) -> str:
    words = re.findall(r"[a-z0-9]+", (text or "").lower())[:40]
    return hashlib.sha1(" ".join(words).encode()).hexdigest()


def lead_keys(platform: str, url: str, author: Optional[str], text: str) -> list:
    keys = [f"url:{canonical_url(url)}"] if url else []
    if author and text:
        keys.append(f"txt:{platform}:{author.lower()}:{text_fingerprint(text)}")
    return keys


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s@.]", " ", (s or "").lower())).strip()


def sanitize(analysis: dict, post: dict) -> dict:
    """Drop any detail the model returned that is not present in the source material."""
    source = _norm(" ".join(str(x) for x in (post.get("title"), post.get("text"), post.get("author"), post.get("author_bio"),
                                                *(post.get("extra") or {}).values()) if x))
    a = dict(analysis)
    evidence = str(a.get("evidence") or "").strip()
    a["evidence_verified"] = bool(evidence) and _norm(evidence)[:120] in source
    if not a["evidence_verified"]:
        a["intent"] = min(clamp(a.get("intent"), 35), 10)
    for k in ("evidence", "budget_text", "requested", "approach", "country", "city", "industry", "urgency_label", "language", "username"):
        if a.get(k) is not None and not isinstance(a[k], str):
            a[k] = str(a[k])
    for field in ("contact_email", "website", "company", "full_name", "position", "phone"):
        val = str(a.get(field) or "").strip()
        if not val:
            a[field] = None
            continue
        probe = _norm(val).replace("https ", "").replace("http ", "").removeprefix("www ")
        if field == "website":
            probe = _norm(urlsplit(val if "://" in val else f"https://{val}").netloc.removeprefix("www."))
        a[field] = val if probe and probe in source else None
    if a.get("contact_email") and not EMAIL_RE.fullmatch(a["contact_email"]):
        a["contact_email"] = None
    try:
        a["budget_usd"] = int(a["budget_usd"]) if a.get("budget_usd") not in (None, "") and a.get("budget_text") else None
    except (TypeError, ValueError):
        a["budget_usd"] = None
    return a


def has_intent_phrase(text: str) -> bool:
    t = (text or "").lower()
    return any(p in t for p in INTENT_PHRASES)
