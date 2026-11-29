# Security audit regression: SEC-001 (studio admin-only), SEC-002 (CORS), SEC-003 (draft/data exposure)
import os
import pytest
import requests

BASE_URL = os.environ.get('REACT_APP_BACKEND_URL').rstrip('/')
ADMIN, PAY, FREE = "test_admin_token", "test_pay_token", "test_free_token"
DRAFT_ID = "33b86791-313e-493c-807f-860274cc02dc"
PUB_AUDIO_ID = "b489c877-fe02-4ada-85a9-3e5ea13eb0b8"


def h(tok=None):
    return {"Authorization": f"Bearer {tok}"} if tok else {}


GEN = [
    ("post", "/api/topics/generate", {"count": 1, "categories": ["AI"]}),
    ("post", "/api/episodes/generate", {"topic_title": "TEST_x", "topic_description": "x"}),
    ("post", "/api/clips/extract", {"episode_id": DRAFT_ID, "clip_count": 1}),
    ("post", "/api/tts/generate", {"text": "TEST hello"}),
    ("get", "/api/topics", None),
    ("get", "/api/clips", None),
]
ANON_ONLY = [("get", "/api/episodes", None), ("get", f"/api/episodes/{PUB_AUDIO_ID}", None),
             ("get", "/api/analytics/overview", None)]


# Anonymous -> 401 for all gated endpoints
@pytest.mark.parametrize("m,path,body", GEN + ANON_ONLY)
def test_anon_401(m, path, body):
    r = getattr(requests, m)(f"{BASE_URL}{path}", json=body, timeout=30)
    assert r.status_code == 401, f"{path} -> {r.status_code} {r.text[:200]}"


# Free + member -> 403 on studio endpoints
@pytest.mark.parametrize("tok", [FREE, PAY])
@pytest.mark.parametrize("m,path,body", GEN)
def test_nonadmin_403(tok, m, path, body):
    r = getattr(requests, m)(f"{BASE_URL}{path}", json=body, headers=h(tok), timeout=30)
    assert r.status_code == 403, f"{path} {tok} -> {r.status_code} {r.text[:200]}"


# Non-admin episodes: published only, no scripts; draft 404
@pytest.mark.parametrize("tok", [FREE, PAY])
def test_nonadmin_episodes(tok):
    r = requests.get(f"{BASE_URL}/api/episodes?limit=100", headers=h(tok), timeout=30)
    assert r.status_code == 200
    eps = r.json()["episodes"]
    assert eps, "expected published episodes"
    assert all(e["status"] == "published" for e in eps)
    assert all("full_script" not in e for e in eps)
    r2 = requests.get(f"{BASE_URL}/api/episodes?status=draft", headers=h(tok), timeout=30)
    assert all(e["status"] == "published" for e in r2.json()["episodes"])
    assert requests.get(f"{BASE_URL}/api/episodes/{DRAFT_ID}", headers=h(tok), timeout=30).status_code == 404
    pub = requests.get(f"{BASE_URL}/api/episodes/{PUB_AUDIO_ID}", headers=h(tok), timeout=30)
    assert pub.status_code == 200 and pub.json()["status"] == "published"


@pytest.mark.parametrize("tok", [FREE, PAY])
def test_nonadmin_analytics_200(tok):
    r = requests.get(f"{BASE_URL}/api/analytics/overview", headers=h(tok), timeout=30)
    assert r.status_code == 200 and "totals" in r.json()


def test_nonadmin_analytics_no_draft_titles():
    # SEC-003 residual: recent_episodes should not expose draft titles to non-admins
    r = requests.get(f"{BASE_URL}/api/analytics/overview", headers=h(FREE), timeout=30)
    statuses = [e.get("status") for e in r.json().get("recent_episodes", [])]
    assert all(s == "published" for s in statuses), f"draft leaked in recent_episodes: {statuses}"


# Admin works
def test_admin_lists():
    for p in ["/api/topics", "/api/clips", "/api/analytics/overview"]:
        assert requests.get(f"{BASE_URL}{p}", headers=h(ADMIN), timeout=30).status_code == 200, p
    eps = requests.get(f"{BASE_URL}/api/episodes?limit=100", headers=h(ADMIN), timeout=30).json()["episodes"]
    assert any(e["status"] == "draft" for e in eps)
    assert any("full_script" in e for e in eps)
    d = requests.get(f"{BASE_URL}/api/episodes/{DRAFT_ID}", headers=h(ADMIN), timeout=30)
    assert d.status_code == 200 and "full_script" in d.json()


def test_admin_tts_maxlen_422():
    r = requests.post(f"{BASE_URL}/api/tts/generate", json={"text": "a" * 5001}, headers=h(ADMIN), timeout=30)
    assert r.status_code == 422


def test_admin_generate_topics():
    r = requests.post(f"{BASE_URL}/api/topics/generate", json={"count": 1, "categories": ["AI"]},
                      headers=h(ADMIN), timeout=120)
    assert r.status_code == 200, r.text[:300]
    t = r.json()["topics"]
    assert len(t) >= 1 and t[0]["title"]
    print("CREATED_TOPIC_IDS", [x["topic_id"] for x in t])


# CORS
def test_cors_evil_rejected():
    r = requests.options(f"{BASE_URL}/api/auth/me", headers={
        "Origin": "https://evil.com", "Access-Control-Request-Method": "GET"}, timeout=30)
    assert r.headers.get("access-control-allow-origin") not in ("https://evil.com", "*"), dict(r.headers)
    g = requests.get(f"{BASE_URL}/api/health", headers={"Origin": "https://evil.com"}, timeout=30)
    assert g.headers.get("access-control-allow-origin") not in ("https://evil.com", "*"), dict(g.headers)


def test_cors_preview_allowed():
    o = "https://intelligence-network.preview.emergentagent.com"
    r = requests.options(f"{BASE_URL}/api/auth/me", headers={"Origin": o, "Access-Control-Request-Method": "GET"}, timeout=30)
    assert r.headers.get("access-control-allow-origin") == o
    assert r.headers.get("access-control-allow-credentials") == "true"


# Public endpoints anonymous
@pytest.mark.parametrize("path", ["/api/podcast/feed.xml", "/api/markets/ticker", "/api/health",
                                  f"/api/media/episodes/{PUB_AUDIO_ID}.mp3"])
def test_public_ok(path):
    r = requests.get(f"{BASE_URL}{path}", timeout=60, stream=True)
    assert r.status_code == 200, f"{path} {r.status_code}"
    r.close()


def test_landing_page():
    r = requests.get(BASE_URL, timeout=30)
    assert r.status_code == 200 and "<div id=\"root\">" in r.text
