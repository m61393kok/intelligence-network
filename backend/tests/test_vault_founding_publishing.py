# Iteration 4: Members-only vault, founding offer, plan management (portal), publishing/RSS/media, YouTube guards
import os
import xml.etree.ElementTree as ET
import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
READY_EP = "b489c877-fe02-4ada-85a9-3e5ea13eb0b8"
NOAUDIO_EP = "33b86791-313e-493c-807f-860274cc02dc"
ITUNES = "{http://www.itunes.com/dtds/podcast-1.0.dtd}"


def sess(token):
    s = requests.Session()
    s.headers.update({"Authorization": f"Bearer {token}", "Content-Type": "application/json"})
    return s


@pytest.fixture
def admin():
    return sess("test_admin_token")


@pytest.fixture
def member():
    return sess("test_pay_token")


@pytest.fixture
def free():
    return sess("test_free_token")


# ---- auth/me is_admin ----
class TestAuthMe:
    def test_admin_flag(self, admin, member, free):
        assert admin.get(f"{BASE_URL}/api/auth/me").json()["is_admin"] is True
        assert member.get(f"{BASE_URL}/api/auth/me").json()["is_admin"] is False
        assert free.get(f"{BASE_URL}/api/auth/me").json()["is_admin"] is False


# ---- Premium vault gating ----
class TestVault:
    def test_requires_auth(self):
        assert requests.get(f"{BASE_URL}/api/premium").status_code == 401

    def test_free_locked(self, free):
        d = free.get(f"{BASE_URL}/api/premium").json()
        assert d["has_access"] is False and d["is_admin"] is False
        for c in d["content"]:
            assert c["locked"] is True
            assert len(c["deep_dive"]) <= 280
            assert c["frameworks"] == [] and c["insights"] == []
            assert isinstance(c["frameworks_count"], int) and isinstance(c["insights_count"], int)

    def test_member_full(self, member):
        d = member.get(f"{BASE_URL}/api/premium").json()
        assert d["has_access"] is True and d["is_admin"] is False
        for c in d["content"]:
            assert "locked" not in c

    def test_admin_full(self, admin):
        d = admin.get(f"{BASE_URL}/api/premium").json()
        assert d["has_access"] is True and d["is_admin"] is True
        assert len(d["content"]) >= 1, "premium_content empty"
        assert len(d["content"][0]["deep_dive"]) > 280
        assert len(d["content"][0]["frameworks"]) > 0

    def test_generate_forbidden(self, free, member):
        body = {"episode_id": READY_EP}
        assert free.post(f"{BASE_URL}/api/premium/generate", json=body).status_code == 403
        assert member.post(f"{BASE_URL}/api/premium/generate", json=body).status_code == 403
        assert requests.post(f"{BASE_URL}/api/premium/generate", json=body).status_code == 401


# ---- Founding offer, checkout, portal ----
class TestPayments:
    def test_founding_offer(self):
        d = requests.get(f"{BASE_URL}/api/payments/founding-offer").json()
        assert d["active"] is True
        assert d["trial_days"] == 30
        assert d["ends_at"].startswith("2026-12-06T23:59:59")

    def test_free_membership_inactive(self, free):
        d = free.get(f"{BASE_URL}/api/payments/membership").json()
        assert d["active"] is False

    def test_member_membership_synced(self, member):
        d = member.get(f"{BASE_URL}/api/payments/membership").json()
        assert d["active"] is True
        assert d["tier"] in ("insider", "inner_circle")
        assert d["status"] in ("active", "trialing")
        assert d["can_manage"] is True

    def test_checkout_member_conflict(self, member):
        r = member.post(f"{BASE_URL}/api/payments/checkout",
                        json={"lookup_key": "inner_circle_monthly", "origin_url": BASE_URL})
        assert r.status_code == 409

    def test_checkout_free_trial(self, free):
        r = free.post(f"{BASE_URL}/api/payments/checkout",
                      json={"lookup_key": "insider_monthly", "origin_url": BASE_URL})
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["checkout_url"].startswith("https://checkout.stripe.com")
        import stripe
        from dotenv import dotenv_values
        stripe.api_key = dotenv_values("/app/backend/.env")["STRIPE_SECRET_KEY"]
        s = stripe.checkout.Session.retrieve(d["session_id"])
        assert s.mode == "subscription"
        sd = getattr(s, "subscription_data", None)
        # trial verification via line_items not exposed; check our DB flag through status endpoint at least
        st = requests.get(f"{BASE_URL}/api/payments/status/{d['session_id']}").json()
        assert st["payment_status"] == "pending"

    def test_portal_member(self, member):
        r = member.post(f"{BASE_URL}/api/payments/portal", json={"origin_url": BASE_URL})
        assert r.status_code == 200, r.text
        assert r.json()["url"].startswith("https://billing.stripe.com")

    def test_portal_free_404(self, free):
        assert free.post(f"{BASE_URL}/api/payments/portal", json={"origin_url": BASE_URL}).status_code == 404


# ---- Publishing ----
class TestPublishing:
    def test_non_admin_forbidden(self, member):
        assert member.post(f"{BASE_URL}/api/publish", json={"episode_id": READY_EP, "platforms": ["Spotify"]}).status_code == 403
        assert member.post(f"{BASE_URL}/api/episodes/{READY_EP}/audio").status_code == 403
        assert member.get(f"{BASE_URL}/api/youtube/status", params={"origin_url": BASE_URL}).status_code == 403
        assert member.post(f"{BASE_URL}/api/youtube/connect", json={"origin_url": BASE_URL}).status_code == 403

    def test_youtube_status_admin(self, admin):
        d = admin.get(f"{BASE_URL}/api/youtube/status", params={"origin_url": BASE_URL}).json()
        assert d["credentials_configured"] is False
        assert d["connected"] is False
        assert d["redirect_uri"] == f"{BASE_URL}/api/youtube/oauth/callback"

    def test_youtube_connect_keys_missing(self, admin):
        r = admin.post(f"{BASE_URL}/api/youtube/connect", json={"origin_url": BASE_URL})
        assert r.status_code == 400

    def test_publish_youtube_not_connected(self, admin):
        r = admin.post(f"{BASE_URL}/api/publish", json={"episode_id": READY_EP, "platforms": ["YouTube"]})
        assert r.status_code == 400
        assert "Connect your YouTube channel first" in r.json()["detail"]

    def test_publish_requires_audio(self, admin):
        r = admin.post(f"{BASE_URL}/api/publish", json={"episode_id": NOAUDIO_EP, "platforms": ["Spotify"]})
        assert r.status_code == 400

    def test_publish_empty_and_404(self, admin):
        assert admin.post(f"{BASE_URL}/api/publish", json={"episode_id": READY_EP, "platforms": []}).status_code == 400
        assert admin.post(f"{BASE_URL}/api/publish", json={"episode_id": "nope", "platforms": ["Spotify"]}).status_code == 404

    def test_publish_feed_and_manual(self, admin):
        r = admin.post(f"{BASE_URL}/api/publish",
                       json={"episode_id": READY_EP, "platforms": ["Spotify", "Apple Podcasts", "TikTok"]})
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["results"]["Spotify"]["status"] == "published"
        assert d["results"]["Apple Podcasts"]["via"] == "podcast_feed"
        assert d["results"]["TikTok"]["status"] == "manual"
        q = admin.get(f"{BASE_URL}/api/publish/queue").json()["queue"]
        rec = next(x for x in q if x["publish_id"] == d["publish_id"])
        assert rec["status"] == "published"
        info = admin.get(f"{BASE_URL}/api/podcast/feed-info").json()
        assert info["episodes_in_feed"] >= 1
        assert info["feed_url"].endswith("/api/podcast/feed.xml")


# ---- Public feed & media ----
class TestFeedMedia:
    def test_feed_valid_rss(self):
        r = requests.get(f"{BASE_URL}/api/podcast/feed.xml")
        assert r.status_code == 200
        assert "rss" in r.headers["content-type"]
        root = ET.fromstring(r.content)
        ch = root.find("channel")
        assert ch.find(f"{ITUNES}image").get("href").endswith("/api/podcast/cover.jpg")
        assert ch.find(f"{ITUNES}owner") is not None
        assert ch.find(f"{ITUNES}category") is not None
        items = ch.findall("item")
        assert len(items) >= 1
        enc = items[0].find("enclosure")
        assert enc.get("type") == "audio/mpeg" and int(enc.get("length")) > 0
        assert enc.get("url").startswith("https://")

    def test_media_range_head(self):
        url = f"{BASE_URL}/api/media/episodes/{READY_EP}.mp3"
        h = requests.head(url)
        assert h.status_code == 200 and h.headers.get("accept-ranges") == "bytes"
        total = int(h.headers["content-length"])
        assert total > 1000
        r = requests.get(url, headers={"Range": "bytes=0-1023"})
        assert r.status_code == 206 and len(r.content) == 1024
        assert r.headers["content-range"] == f"bytes 0-1023/{total}"
        r2 = requests.get(url, headers={"Range": "bytes=-100"})
        assert r2.status_code == 206 and len(r2.content) == 100
        r3 = requests.get(url, headers={"Range": f"bytes={total + 10}-"})
        assert r3.status_code == 416

    def test_media_missing(self):
        assert requests.get(f"{BASE_URL}/api/media/episodes/{NOAUDIO_EP}.mp3").status_code == 404

    def test_cover(self):
        r = requests.get(f"{BASE_URL}/api/podcast/cover.jpg")
        assert r.status_code == 200 and r.headers["content-type"].startswith("image/jpeg")
        assert r.content[:2] == b"\xff\xd8"
