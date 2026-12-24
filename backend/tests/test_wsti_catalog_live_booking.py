# Iteration 27: Buyer Finder booking settings + holidays, All Services catalog/enquiry, WSTI institute, AI Professor, WST Live
import os
import subprocess
import uuid
import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
ADMIN = {"Authorization": "Bearer test_admin_token"}
PAY = {"Authorization": "Bearer test_pay_token"}
FREE = {"Authorization": "Bearer test_free_token"}
DEFAULTS = {"start_hour": 9, "end_hour": 17, "duration_min": 30, "timezone": "America/New_York", "days_ahead": 14,
            "weekdays": [0, 1, 2, 3, 4], "block_us_holidays": True}


def mongo(js):
    return subprocess.run(["mongosh", "test_database", "--quiet", "--eval", js], capture_output=True, text=True, timeout=60).stdout


def xff():
    return {"X-Forwarded-For": f"198.51.100.{uuid.uuid4().int % 250 + 1}"}


# ---------- Booking settings ----------
class TestBookingSettings:
    def test_get_settings_admin(self):
        r = requests.get(f"{BASE_URL}/api/buyer-finder/booking-settings", headers=ADMIN, timeout=30)
        assert r.status_code == 200, r.text
        d = r.json()
        for k, v in DEFAULTS.items():
            assert d[k] == v, (k, d[k])
        assert "America/New_York" in d["timezones"] and len(d["timezones"]) > 100
        names = [h["name"] for h in d["upcoming_holidays"]]
        dates = [h["date"] for h in d["upcoming_holidays"]]
        print("upcoming", d["upcoming_holidays"])
        assert "2026-12-25" in dates and "2027-01-01" in dates
        assert "Christmas Day" in names

    def test_non_admin_403(self):
        assert requests.get(f"{BASE_URL}/api/buyer-finder/booking-settings", headers=PAY, timeout=30).status_code == 403
        assert requests.put(f"{BASE_URL}/api/buyer-finder/booking-settings", headers=PAY, json=DEFAULTS, timeout=30).status_code == 403

    @pytest.mark.parametrize("patch", [{"end_hour": 9}, {"end_hour": 8}, {"timezone": "Mars/Base"}, {"weekdays": []}, {"weekdays": [7]},
                                       {"duration_min": 10}, {"days_ahead": 0}])
    def test_put_validation(self, patch):
        r = requests.put(f"{BASE_URL}/api/buyer-finder/booking-settings", headers=ADMIN, json={**DEFAULTS, **patch}, timeout=30)
        assert r.status_code == 422, (patch, r.status_code, r.text)

    def test_put_persists_and_restore(self):
        new = {**DEFAULTS, "start_hour": 10, "end_hour": 16, "duration_min": 45, "timezone": "Europe/London", "days_ahead": 21, "weekdays": [1, 3, 1]}
        try:
            r = requests.put(f"{BASE_URL}/api/buyer-finder/booking-settings", headers=ADMIN, json=new, timeout=30)
            assert r.status_code == 200, r.text
            g = requests.get(f"{BASE_URL}/api/buyer-finder/booking-settings", headers=ADMIN, timeout=30).json()
            assert g["start_hour"] == 10 and g["end_hour"] == 16 and g["duration_min"] == 45
            assert g["timezone"] == "Europe/London" and g["days_ahead"] == 21 and g["weekdays"] == [1, 3]
        finally:
            r = requests.put(f"{BASE_URL}/api/buyer-finder/booking-settings", headers=ADMIN, json=DEFAULTS, timeout=30)
            assert r.status_code == 200 and {k: r.json()[k] for k in DEFAULTS} == DEFAULTS


# ---------- Public booking excludes holidays ----------
@pytest.fixture(scope="module")
def test_lead():
    mongo("db.bf_leads.deleteOne({lead_id:'lead_TEST_bk'}); db.bf_leads.insertOne({lead_id:'lead_TEST_bk', profile_id:'bfp_3cd33457c7', status:'contacted', score:50,"
          " tier:'potential', platform:'web', post_url:'https://example.com', found_at:'2026-12-01', requested:'TEST'})")
    yield "lead_TEST_bk"
    requests.put(f"{BASE_URL}/api/buyer-finder/booking-settings", headers=ADMIN, json=DEFAULTS, timeout=30)
    mongo("db.bf_leads.deleteOne({lead_id:'lead_TEST_bk'})")


class TestPublicBooking:
    def test_slots_exclude_holidays(self, test_lead):
        r = requests.post(f"{BASE_URL}/api/buyer-finder/leads/{test_lead}/booking-link", headers=ADMIN, timeout=30)
        assert r.status_code == 200, r.text
        token = r.json()["url"].rsplit("/", 1)[-1]
        p = requests.get(f"{BASE_URL}/api/public/booking/{token}", timeout=60)
        assert p.status_code == 200, p.text
        d = p.json()
        slots = d["slots"]
        days = sorted({s[:10] for s in slots})
        print("slot days", days, "count", len(slots))
        assert slots, "no slots returned"
        assert not any(s.startswith(("2026-12-25", "2027-01-01")) for s in slots)
        assert d["duration_min"] == 30 and d["timezone"] == "America/New_York"
        TestPublicBooking.token = token

    def test_booking_link_non_admin_and_404(self, test_lead):
        assert requests.post(f"{BASE_URL}/api/buyer-finder/leads/{test_lead}/booking-link", headers=PAY, timeout=30).status_code == 403
        assert requests.post(f"{BASE_URL}/api/buyer-finder/leads/lead_nope_x/booking-link", headers=ADMIN, timeout=30).status_code == 404

    def test_end_hour_24_does_not_break_public_page(self, test_lead):
        # end_hour=24 passes validation (le=24); public slots should not 500
        r = requests.put(f"{BASE_URL}/api/buyer-finder/booking-settings", headers=ADMIN, json={**DEFAULTS, "start_hour": 20, "end_hour": 24}, timeout=30)
        try:
            assert r.status_code == 200, r.text
            p = requests.get(f"{BASE_URL}/api/public/booking/{TestPublicBooking.token}", timeout=60)
            assert p.status_code == 200, f"end_hour=24 -> {p.status_code} {p.text[:200]}"
        finally:
            requests.put(f"{BASE_URL}/api/buyer-finder/booking-settings", headers=ADMIN, json=DEFAULTS, timeout=30)


# ---------- Catalog ----------
class TestCatalog:
    def test_catalog(self):
        r = requests.get(f"{BASE_URL}/api/catalog", timeout=30)
        assert r.status_code == 200
        d = r.json()
        items = {i["id"]: i for i in d["items"]}
        print("catalog count", len(items))
        assert len(d["groups"]) == 5 and 38 <= len(items) <= 45
        assert {i["group"] for i in items.values()} == set(d["groups"])
        prices = sorted(i["price"] for i in items.values() if i["id"].startswith("agency_") and i["price"])
        assert set(prices) == {"$2,500", "$7,500", "$15,000"}, prices
        for i in items.values():
            if i["id"].startswith("agency_") and i["id"] != "agency_custom":
                assert i["action"] == "buy"
        for k in ("agency_custom", "commodities_rfq", "roadshow", "wsti_WSTI-CFA2", "wsti_WSTI-CFA3", "wsti_WSTI-CFP"):
            assert items[k]["action"] == "quote", k
        assert items["wsti_WSTI-SIE"]["action"] == "buy" and items["wsti_WSTI-SIE"]["href"] == "/institute/course/WSTI-SIE"
        assert items["wsti_WSTI-SIE"]["price"] == "$299.99"
        assert items["wsti_WSTI-S7"]["price"] == "$499.99" if "wsti_WSTI-S7" in items else True

    def test_enquiry_validation(self):
        base = {"service_id": "agency_custom", "name": "TEST_User", "email": "delivered@resend.dev", "message": "TEST enquiry message long enough"}
        assert requests.post(f"{BASE_URL}/api/catalog/enquiry", json={**base, "service_id": "nope"}, headers=xff(), timeout=30).status_code == 404
        assert requests.post(f"{BASE_URL}/api/catalog/enquiry", json={**base, "message": "short"}, headers=xff(), timeout=30).status_code == 422
        assert requests.post(f"{BASE_URL}/api/catalog/enquiry", json={**base, "website": "spam"}, headers=xff(), timeout=30).status_code == 422
        assert requests.post(f"{BASE_URL}/api/catalog/enquiry", json={**base, "email": "bad"}, headers=xff(), timeout=30).status_code == 422

    def test_enquiry_success(self):
        base = {"service_id": "commodities_rfq", "name": "TEST_User", "email": "delivered@resend.dev", "message": "TEST enquiry message from QA - ignore"}
        r = requests.post(f"{BASE_URL}/api/catalog/enquiry", json=base, headers=xff(), timeout=30)
        assert r.status_code == 200, r.text
        eid = r.json()["enquiry_id"]
        out = mongo(f"printjson(db.catalog_enquiries.findOne({{enquiry_id:'{eid}'}},{{_id:0,service_name:1,status:1}}))")
        assert "International Commodity Brokerage" in out
        mongo(f"db.catalog_enquiries.deleteOne({{enquiry_id:'{eid}'}})")


# ---------- WSTI ----------
class TestInstitute:
    def test_catalog(self):
        d = requests.get(f"{BASE_URL}/api/institute/catalog", timeout=30).json()
        c = {x["course_id"]: x for x in d["courses"]}
        print(sorted((k, v.get("price_usd")) for k, v in c.items()))
        assert len(c) == 26
        assert len(d["launch_plan"]) == 3 and d["intro"]
        assert c["WSTI-SIE"]["price_usd"] == 299.99
        assert c["WSTI-CFA1"]["price_usd"] == 599.99
        for k in ("WSTI-CFA2", "WSTI-CFA3", "WSTI-CFP"):
            assert not c[k].get("price_usd"), k
        assert all("modules" not in x for x in d["courses"])

    def test_course_public_vs_admin(self):
        p = requests.get(f"{BASE_URL}/api/institute/courses/WSTI-SIE", timeout=30).json()
        assert p["lessons"] == [] and p["is_admin"] is False and p["jobs"] == []
        a = requests.get(f"{BASE_URL}/api/institute/courses/WSTI-SIE", headers=ADMIN, timeout=30).json()
        assert a["is_admin"] is True and any(x["lesson_id"] == "SIE-M1-L1" and x["status"] == "draft" for x in a["lessons"])
        assert len(a["modules"]) == 4
        assert requests.get(f"{BASE_URL}/api/institute/courses/WSTI-NOPE", timeout=30).status_code == 404

    def test_lesson_draft_access_and_check(self):
        assert requests.get(f"{BASE_URL}/api/institute/lessons/SIE-M1-L1", timeout=30).status_code == 404
        assert requests.get(f"{BASE_URL}/api/institute/lessons/SIE-M1-L1", headers=PAY, timeout=30).status_code == 404
        a = requests.get(f"{BASE_URL}/api/institute/lessons/SIE-M1-L1", headers=ADMIN, timeout=30).json()
        assert a["draft_notice"] and len(a["questions"]) == 5 and len(a["answer_key"]) == 5
        assert all("answer" not in q and "explanation" not in q for q in a["questions"])
        q1 = a["answer_key"][0]
        wrong = next(k for k in q1["options"] if k != q1["answer"])
        c = requests.post(f"{BASE_URL}/api/institute/lessons/SIE-M1-L1/check", headers=ADMIN, json={"answers": {q1["id"]: wrong}}, timeout=30).json()
        assert c["total"] == 5 and c["score"] == 0
        assert c["results"][0]["why_wrong"] and c["results"][0]["correct"] == q1["answer"]

    def test_approve_preview_unpublish(self):
        try:
            r = requests.post(f"{BASE_URL}/api/institute/admin/lessons/SIE-M1-L1/approve", headers=ADMIN, timeout=30)
            assert r.status_code == 200 and r.json()["status"] == "approved"
            p = requests.get(f"{BASE_URL}/api/institute/courses/WSTI-SIE", timeout=30).json()
            assert p["preview_lesson"] == "SIE-M1-L1" and p["lessons"][0]["locked"] is False
            pl = requests.get(f"{BASE_URL}/api/institute/lessons/SIE-M1-L1", headers=PAY, timeout=30)
            assert pl.status_code == 200 and "answer_key" not in pl.json() and "draft_notice" not in pl.json()
            assert requests.get(f"{BASE_URL}/api/institute/lessons/SIE-M1-L1", timeout=30).status_code == 200
            assert requests.post(f"{BASE_URL}/api/institute/admin/lessons/SIE-M1-L1/approve", headers=PAY, timeout=30).status_code == 403
        finally:
            u = requests.post(f"{BASE_URL}/api/institute/admin/lessons/SIE-M1-L1/unpublish", headers=ADMIN, timeout=30)
            assert u.status_code == 200 and u.json()["status"] == "draft"
        assert requests.get(f"{BASE_URL}/api/institute/lessons/SIE-M1-L1", timeout=30).status_code == 404

    def test_checkout(self):
        r = requests.post(f"{BASE_URL}/api/institute/courses/WSTI-SIE/checkout", headers=PAY, timeout=60)
        assert r.status_code == 200, r.text
        assert r.json()["checkout_url"].startswith("https://checkout.stripe.com")
        r2 = requests.post(f"{BASE_URL}/api/institute/courses/WSTI-CFA2/checkout", headers=PAY, timeout=30)
        assert r2.status_code == 400 and "not on sale" in r2.text
        assert requests.post(f"{BASE_URL}/api/institute/courses/WSTI-SIE/checkout", timeout=30).status_code == 401

    def test_admin_price_edit(self):
        try:
            r = requests.put(f"{BASE_URL}/api/institute/admin/courses/WSTI-CFA2", headers=ADMIN, json={"price_usd": 650}, timeout=30)
            assert r.status_code == 200 and r.json()["price_usd"] == 650
            c = {x["course_id"]: x for x in requests.get(f"{BASE_URL}/api/institute/catalog", timeout=30).json()["courses"]}
            assert c["WSTI-CFA2"]["price_usd"] == 650
            assert requests.put(f"{BASE_URL}/api/institute/admin/courses/WSTI-CFA2", headers=PAY, json={"price_usd": 1}, timeout=30).status_code == 403
            assert requests.put(f"{BASE_URL}/api/institute/admin/courses/WSTI-CFA2", headers=ADMIN, json={"price_usd": -5}, timeout=30).status_code == 422
        finally:
            r = requests.put(f"{BASE_URL}/api/institute/admin/courses/WSTI-CFA2", headers=ADMIN, json={"price_usd": None}, timeout=30)
            assert r.json()["price_usd"] is None


# ---------- AI Professor ----------
class TestProfessor:
    def test_professor_flow(self):
        r = requests.post(f"{BASE_URL}/api/institute/professor", headers=ADMIN, timeout=180,
                          json={"course_id": "WSTI-SIE", "lesson_id": "SIE-M1-L1", "message": "In one sentence, what is a primary market? My name is TESTQA."})
        assert r.status_code == 200, r.text
        sid = r.json()["session_id"]
        assert r.json()["answer"]
        r2 = requests.post(f"{BASE_URL}/api/institute/professor", headers=ADMIN, timeout=180,
                           json={"course_id": "WSTI-SIE", "lesson_id": "SIE-M1-L1", "session_id": sid, "message": "What name did I tell you? Answer in one word."})
        assert r2.status_code == 200 and r2.json()["session_id"] == sid
        print("followup:", r2.json()["answer"][:200])
        assert "TESTQA" in r2.json()["answer"].upper()
        h = requests.get(f"{BASE_URL}/api/institute/professor/WSTI-SIE", headers=ADMIN, timeout=30).json()
        assert h["session_id"] == sid and len(h["messages"]) >= 4

    def test_professor_access(self):
        r = requests.post(f"{BASE_URL}/api/institute/professor", headers=PAY, json={"course_id": "WSTI-SIE", "message": "hi"}, timeout=30)
        assert r.status_code == 403
        r = requests.post(f"{BASE_URL}/api/institute/professor", headers=PAY, json={"course_id": "WSTI-SIE", "lesson_id": "SIE-M1-L1", "message": "hi"}, timeout=30)
        assert r.status_code == 404  # draft lesson hidden
        assert requests.post(f"{BASE_URL}/api/institute/professor", json={"course_id": "WSTI-SIE", "message": "hi"}, timeout=30).status_code == 401
        r = requests.post(f"{BASE_URL}/api/institute/professor", headers=ADMIN, json={"course_id": "WSTI-SIE", "session_id": "prof_nope", "message": "hi"}, timeout=30)
        assert r.status_code == 404


# ---------- WST Live ----------
class TestLive:
    def test_live_now(self):
        d = requests.get(f"{BASE_URL}/api/public/live", timeout=30).json()
        assert d["on_air"] is True
        n = d["now"]
        assert n["title"] and 0 <= n["offset"] <= n["duration_seconds"] and n["audio_url"].startswith("/api/media/episodes/")
        assert n["lines"] and all({"speaker", "start", "end", "text"} <= set(x) for x in n["lines"])
        print("speakers", {x["speaker"] for x in n["lines"]}, "up_next", len(d["up_next"]))
        a = requests.get(f"{BASE_URL}{n['audio_url']}", headers={"Range": "bytes=0-100"}, timeout=30)
        assert a.status_code in (200, 206)

    def test_youtube_admin(self):
        s = requests.get(f"{BASE_URL}/api/live/youtube", headers=ADMIN, timeout=30)
        assert s.status_code == 200 and s.json()["key_configured"] is False
        r = requests.post(f"{BASE_URL}/api/live/youtube/start", headers=ADMIN, timeout=30)
        assert r.status_code == 400 and "Add your YouTube stream key first" in r.text
        assert requests.get(f"{BASE_URL}/api/live/youtube", headers=PAY, timeout=30).status_code == 403
        assert requests.post(f"{BASE_URL}/api/live/youtube/start", headers=PAY, timeout=30).status_code == 403
