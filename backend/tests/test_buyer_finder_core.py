from datetime import datetime, timedelta, timezone

from buyer_finder.core import (canonical_url, lead_keys, recency_points, sanitize, score, text_fingerprint, tier, has_intent_phrase)

NOW = datetime(2026, 12, 21, 12, tzinfo=timezone.utc)


def iso(**kw):
    return (NOW - timedelta(**kw)).isoformat()


def test_recency_bands():
    assert recency_points(iso(hours=2), NOW) == 10
    assert recency_points(iso(days=2), NOW) == 8
    assert recency_points(iso(days=6), NOW) == 6
    assert recency_points(iso(days=20), NOW) == 3
    assert recency_points(iso(days=90), NOW) == 0
    assert recency_points(None, NOW) == 0
    assert recency_points("not a date", NOW) == 0
    assert recency_points("2026-12-21", NOW) == 10


def test_score_clamps_and_tiers():
    s = score({"intent": 99, "fit": 30, "urgency": -4, "authority": "12"}, iso(hours=1), NOW)
    assert s["breakdown"] == {"intent": 35, "fit": 25, "urgency": 0, "authority": 12, "recency": 10}
    assert s["score"] == 82 and s["tier"] == "warm"
    assert tier(85) == "hot" and tier(84) == "warm" and tier(65) == "warm" and tier(64) == "potential" and tier(40) == "potential" and tier(39) == "low"


def test_canonical_url_and_dedupe_keys():
    a = canonical_url("https://www.twitter.com/acme/status/1?utm_source=x&ref=y")
    b = canonical_url("https://x.com/acme/status/1/")
    assert a == b == "https://x.com/acme/status/1"
    assert canonical_url("https://old.reddit.com/r/a/comments/xyz/?s=1") == "https://reddit.com/r/a/comments/xyz"
    k1 = lead_keys("reddit", "https://reddit.com/r/a/1", "Bob", "We need a supplier of steel pipes in Lagos")
    k2 = lead_keys("reddit", "https://reddit.com/r/b/2", "bob", "We need a supplier of steel pipes in Lagos!!")
    assert k1[1] == k2[1] and k1[0] != k2[0]
    assert text_fingerprint("Hello, World") == text_fingerprint("hello world")


def test_sanitize_drops_unverifiable_details():
    post = {"text": "Looking for a CRM chatbot vendor ASAP. Email me at jane@acme.io — Acme Ltd", "author": "jane_doe", "extra": {"country": "Kenya"}}
    a = sanitize({"intent": 30, "evidence": "Looking for a CRM chatbot vendor ASAP.", "contact_email": "jane@acme.io", "company": "Acme Ltd",
                  "full_name": "Jane Smith", "website": "https://acme.io", "phone": "+1 555 0100", "budget_text": None, "budget_usd": 50000}, post)
    assert a["evidence_verified"] is True and a["intent"] == 30
    assert a["contact_email"] == "jane@acme.io" and a["company"] == "Acme Ltd"
    assert a["full_name"] is None and a["phone"] is None and a["budget_usd"] is None
    assert a["website"] == "https://acme.io"


def test_sanitize_caps_intent_without_verbatim_evidence():
    a = sanitize({"intent": 35, "evidence": "We will buy 1,000 units today", "contact_email": "fake@nowhere.com"}, {"text": "Any thoughts on chatbots?"})
    assert a["evidence_verified"] is False and a["intent"] == 10 and a["contact_email"] is None


def test_intent_phrases():
    assert has_intent_phrase("Can anyone recommend a good supplier?")
    assert not has_intent_phrase("Great video, thanks!")
