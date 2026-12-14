# Crypto module tests: live market, practice trading, KushKanda waitlist, promotions, press releases, briefings, cron
import os
import pytest
import requests

BASE_URL = os.environ.get('REACT_APP_BACKEND_URL').rstrip('/')
API = f"{BASE_URL}/api"
ADMIN = {"Authorization": "Bearer test_admin_token"}
PAY = {"Authorization": "Bearer test_pay_token"}
FREE = {"Authorization": "Bearer test_free_token"}
CREATED = {"promos": [], "press": []}


def _cron_secret():
    for line in open('/app/backend/.env'):
        if line.startswith('WEBHOOK_CRON_SECRET='):
            return line.split('=', 1)[1].strip().strip('"')


# ---- Live market ----
class TestMarket:
    def test_markets_live(self):
        r = requests.get(f"{API}/crypto/markets", timeout=30)
        assert r.status_code == 200
        d = r.json()
        assert d["status"] == "Live", d
        assert len(d["coins"]) >= 10
        btc = next(c for c in d["coins"] if c["id"] == "bitcoin")
        assert btc["price"] > 1000 and btc["symbol"] == "BTC"
        for k in ("change_24h", "change_7d", "market_cap", "spark"):
            assert k in btc
        assert len(btc["spark"]) > 5
        assert d["exchange_link"] == "https://www.coinbase.com/price/{id}"

    def test_news(self):
        r = requests.get(f"{API}/crypto/news", timeout=30)
        assert r.status_code == 200
        items = r.json().get("items", [])
        assert len(items) > 0 and "headline" in items[0] and "url" in items[0]


# ---- Practice trading ----
class TestPractice:
    def test_flow(self):
        assert requests.post(f"{API}/crypto/practice/reset", headers=FREE).status_code == 200
        w = requests.get(f"{API}/crypto/practice", headers=FREE, timeout=30).json()
        assert w["cash"] == 100000 and w["holdings"] == [] and "PRACTICE MODE" in w["note"]
        r = requests.post(f"{API}/crypto/practice/order", headers=FREE, json={"coin_id": "bitcoin", "side": "buy", "usd": 1000})
        assert r.status_code == 200, r.text
        assert r.json()["qty"] > 0
        w = requests.get(f"{API}/crypto/practice", headers=FREE).json()
        assert abs(w["cash"] - 99000) < 0.01
        assert w["holdings"][0]["coin_id"] == "bitcoin"
        assert len(w["orders"]) >= 1 and w["orders"][0]["side"] == "buy"
        # oversell
        r = requests.post(f"{API}/crypto/practice/order", headers=FREE, json={"coin_id": "bitcoin", "side": "sell", "usd": 5000})
        assert r.status_code == 400
        # overbuy
        r = requests.post(f"{API}/crypto/practice/order", headers=FREE, json={"coin_id": "ethereum", "side": "buy", "usd": 200000})
        assert r.status_code == 400
        # partial sell ok
        r = requests.post(f"{API}/crypto/practice/order", headers=FREE, json={"coin_id": "bitcoin", "side": "sell", "usd": 500})
        assert r.status_code == 200
        w = requests.get(f"{API}/crypto/practice", headers=FREE).json()
        assert abs(w["cash"] - 99500) < 0.01
        # reset
        requests.post(f"{API}/crypto/practice/reset", headers=FREE)
        w = requests.get(f"{API}/crypto/practice", headers=FREE).json()
        assert w["cash"] == 100000 and w["holdings"] == []

    def test_invalid(self):
        assert requests.post(f"{API}/crypto/practice/order", headers=FREE, json={"coin_id": "notacoin", "side": "buy", "usd": 10}).status_code == 400
        assert requests.post(f"{API}/crypto/practice/order", headers=FREE, json={"coin_id": "bitcoin", "side": "buy", "usd": 0}).status_code == 422
        assert requests.get(f"{API}/crypto/practice").status_code == 401


# ---- KushKanda ----
class TestKushKanda:
    def test_waitlist_idempotent(self):
        g = requests.get(f"{API}/crypto/kushkanda").json()
        assert g["status"] == "coming_soon"
        a = requests.post(f"{API}/crypto/kushkanda/waitlist", headers=FREE).json()
        b = requests.post(f"{API}/crypto/kushkanda/waitlist", headers=FREE).json()
        assert a["joined"] and a["waitlist"] == b["waitlist"]
        assert requests.post(f"{API}/crypto/kushkanda/waitlist").status_code == 401


# ---- Promotions ----
class TestPromote:
    def _req(self, plan, website="https://example.com"):
        return requests.post(f"{API}/crypto/promote/checkout", headers=FREE, json={
            "plan": plan, "name": "TEST_Coin", "ticker": "tst", "website": website,
            "pitch": "A test crypto project pitch for automation.", "origin_url": BASE_URL}, timeout=40)

    @pytest.mark.parametrize("plan,amount", [("week", 49999), ("month", 99999)])
    def test_checkout(self, plan, amount):
        import subprocess, json
        r = self._req(plan)
        assert r.status_code == 200, r.text
        url = r.json()["checkout_url"]
        assert "checkout.stripe.com" in url
        rec = json.loads(subprocess.check_output(["mongosh", "test_database", "--quiet", "--eval",
            'JSON.stringify(db.crypto_promos.find({name:"TEST_Coin",user_id:"test-free-user"},{_id:0}).sort({created_at:-1}).limit(1).toArray()[0])']))
        CREATED["promos"].append(rec["promo_id"])
        assert rec["status"] == "pending_payment" and rec["amount"] * 100 == amount and rec["ticker"] == "TST"
        st = requests.get(f"{API}/crypto/promote/status/{rec['session_id']}", headers=FREE).json()
        assert st["status"] == "pending_payment"
        assert requests.get(f"{API}/crypto/promote/status/{rec['session_id']}", headers=PAY).status_code == 404

    def test_invalid_website(self):
        assert self._req("week", "not a url").status_code == 422

    def test_featured(self):
        d = requests.get(f"{API}/crypto/featured").json()
        assert "Sponsored" in d["label"] and isinstance(d["items"], list)
        assert all(i["name"] != "TEST_Coin" for i in d["items"])  # unpaid not featured


# ---- Press releases ----
class TestPress:
    body = {"project": "TEST_ChainX", "website": "https://example.com", "contact_email": "press@example.com",
            "announcement": "TEST_ChainX today announced the launch of its public testnet with 50 validators across 12 countries."}

    def test_free_forbidden(self):
        assert requests.post(f"{API}/crypto/press", headers=FREE, json=self.body).status_code == 403

    def test_non_admin_queue(self):
        assert requests.get(f"{API}/crypto/press/admin", headers=PAY).status_code == 403

    def test_submit_publish_reject(self):
        ids = []
        for _ in range(2):
            r = requests.post(f"{API}/crypto/press", headers=PAY, json=self.body, timeout=120)
            assert r.status_code == 200, r.text
            d = r.json()
            assert d["status"] == "pending_review" and d["headline"] and len(d["body"]) > 200
            ids.append(d["release_id"]); CREATED["press"].append(d["release_id"])
        mine = requests.get(f"{API}/crypto/press/mine", headers=PAY).json()["releases"]
        assert {m["release_id"] for m in mine} >= set(ids)
        q = requests.get(f"{API}/crypto/press/admin", headers=ADMIN).json()["releases"]
        assert {x["release_id"] for x in q} >= set(ids)
        pub = requests.get(f"{API}/crypto/press").json()["releases"]
        assert ids[0] not in {x["release_id"] for x in pub}
        assert requests.post(f"{API}/crypto/press/admin/{ids[0]}", headers=ADMIN, json={"decision": "published"}).status_code == 200
        assert requests.post(f"{API}/crypto/press/admin/{ids[1]}", headers=ADMIN, json={"decision": "rejected"}).status_code == 200
        pub = requests.get(f"{API}/crypto/press").json()["releases"]
        pids = {x["release_id"] for x in pub}
        assert ids[0] in pids and ids[1] not in pids
        p = next(x for x in pub if x["release_id"] == ids[0])
        assert "contact_email" not in p and "user_id" not in p
        # double-decide -> 404
        assert requests.post(f"{API}/crypto/press/admin/{ids[0]}", headers=ADMIN, json={"decision": "rejected"}).status_code == 404


# ---- Briefings / cron ----
class TestBriefing:
    def test_member_list(self):
        r = requests.get(f"{API}/crypto/briefings", headers=PAY)
        assert r.status_code == 200 and isinstance(r.json()["episodes"], list)

    def test_free_locked(self):
        assert requests.get(f"{API}/crypto/briefings", headers=FREE).status_code == 403

    def test_run_requires_admin(self):
        assert requests.post(f"{API}/crypto/briefings/run", headers=PAY).status_code == 403

    def test_cron_auth(self):
        assert requests.post(f"{API}/cron/crypto-briefing").status_code == 401
        assert requests.post(f"{API}/cron/crypto-briefing", headers={"Authorization": "Bearer wrong"}).status_code == 401


def teardown_module(module):
    import subprocess
    if CREATED["promos"]:
        subprocess.run(["mongosh", "test_database", "--quiet", "--eval",
                        f'db.crypto_promos.deleteMany({{promo_id: {{$in: {CREATED["promos"]!r}}}}})'.replace("'", '"')])
    if CREATED["press"]:
        subprocess.run(["mongosh", "test_database", "--quiet", "--eval",
                        f'db.press_releases.deleteMany({{release_id: {{$in: {CREATED["press"]!r}}}}})'.replace("'", '"')])
