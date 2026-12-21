# Buyer Finder API regression tests: sources, profiles CRUD, runs + dedupe, manual posts, leads, outreach, stats, exports, cron
import io
import os
import time
import json
import csv

import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
API = f"{BASE_URL}/api"
ADMIN = {"Authorization": "Bearer test_admin_token"}
NONADMIN = {"Authorization": "Bearer test_pay_token"}
STATE = {}


def wait_run(run_id, timeout=420):
    t0 = time.time()
    while time.time() - t0 < timeout:
        runs = requests.get(f"{API}/buyer-finder/runs", headers=ADMIN, timeout=30).json()["runs"]
        r = next((x for x in runs if x["run_id"] == run_id), None)
        if r and r["status"] != "running":
            return r
        time.sleep(8)
    pytest.fail(f"run {run_id} did not finish in {timeout}s")


# Sources
class TestSources:
    def test_sources_admin(self):
        r = requests.get(f"{API}/buyer-finder/sources", headers=ADMIN, timeout=30)
        assert r.status_code == 200
        s = {x["id"]: x for x in r.json()["sources"]}
        for k in ("web", "ted", "contracts_finder"):
            assert s[k]["ready"] is True and s[k]["needs"] is None
        for k in ("sam_gov", "reddit", "x", "youtube"):
            assert s[k]["ready"] is False and s[k]["needs"]
        assert "linkedin" in r.json()["manual_platforms"]

    def test_sources_nonadmin_403(self):
        for path in ("sources", "profiles", "leads", "stats", "export?format=csv"):
            r = requests.get(f"{API}/buyer-finder/{path}", headers=NONADMIN, timeout=30)
            assert r.status_code == 403, path

    def test_cron_requires_secret(self):
        assert requests.post(f"{API}/cron/buyer-finder", timeout=30).status_code == 401
        assert requests.post(f"{API}/cron/buyer-finder", headers={"Authorization": "Bearer wrong"}, timeout=30).status_code == 401


PROFILE = {"name": "TEST_BF tenders", "company_name": "TEST_Co", "products": "software development, IT services, cloud hosting",
           "keywords": ["software", "IT services"], "platforms": ["ted", "contracts_finder"], "leads_per_run": 6, "frequency": "manual",
           "alert_min_score": 100}


# Profiles + runs + dedupe + manual + leads + outreach (sequential)
class TestFlow:
    def test_01_profile_validation(self):
        r = requests.post(f"{API}/buyer-finder/profiles", headers=ADMIN, json={**PROFILE, "platforms": ["myspace"]}, timeout=30)
        assert r.status_code == 422
        r = requests.post(f"{API}/buyer-finder/profiles", headers=ADMIN, json={**PROFILE, "products": "ab"}, timeout=30)
        assert r.status_code == 422
        r = requests.post(f"{API}/buyer-finder/profiles", headers=ADMIN, json={**PROFILE, "frequency": "monthly"}, timeout=30)
        assert r.status_code == 422

    def test_02_create_update_profile(self):
        r = requests.post(f"{API}/buyer-finder/profiles", headers=ADMIN, json=PROFILE, timeout=30)
        assert r.status_code == 200, r.text
        p = r.json()
        assert p["profile_id"].startswith("bfp_") and "_id" not in p
        STATE["pid"] = p["profile_id"]
        r = requests.put(f"{API}/buyer-finder/profiles/{p['profile_id']}", headers=ADMIN, json={**PROFILE, "target_customers": "councils"}, timeout=30)
        assert r.status_code == 200 and r.json()["target_customers"] == "councils"
        r = requests.put(f"{API}/buyer-finder/profiles/{p['profile_id']}", headers=ADMIN, json={**PROFILE, "platforms": ["bogus"]}, timeout=30)
        assert r.status_code == 422
        r = requests.put(f"{API}/buyer-finder/profiles/bfp_nope", headers=ADMIN, json=PROFILE, timeout=30)
        assert r.status_code == 404
        ids = [x["profile_id"] for x in requests.get(f"{API}/buyer-finder/profiles", headers=ADMIN, timeout=30).json()["profiles"]]
        assert p["profile_id"] in ids

    def test_03_run_and_409(self):
        r = requests.post(f"{API}/buyer-finder/profiles/{STATE['pid']}/run", headers=ADMIN, timeout=30)
        assert r.status_code == 200
        rid = r.json()["run_id"]
        r2 = requests.post(f"{API}/buyer-finder/profiles/{STATE['pid']}/run", headers=ADMIN, timeout=30)
        assert r2.status_code == 409
        run = wait_run(rid)
        print("RUN1", json.dumps({k: run.get(k) for k in ("status", "found", "analyzed", "new", "updated", "skipped", "by_source", "errors")}))
        assert run["status"] == "done"
        for k in ("found", "new", "updated", "skipped", "by_source", "errors"):
            assert k in run
        STATE["run1"] = run

    def test_04_rerun_dedupe(self):
        before = requests.get(f"{API}/buyer-finder/leads", headers=ADMIN, params={"profile_id": STATE["pid"]}, timeout=30).json()
        r = requests.post(f"{API}/buyer-finder/profiles/{STATE['pid']}/run", headers=ADMIN, timeout=30)
        run = wait_run(r.json()["run_id"])
        print("RUN2", json.dumps({k: run.get(k) for k in ("status", "found", "analyzed", "new", "updated", "skipped", "by_source", "errors")}))
        after = requests.get(f"{API}/buyer-finder/leads", headers=ADMIN, params={"profile_id": STATE["pid"]}, timeout=30).json()
        print("leads before/after", before["total"], after["total"], "seen", [l.get("seen_count") for l in after["leads"]])
        assert after["total"] == before["total"] + run["new"]
        urls = [l["canonical_url"] for l in after["leads"]]
        assert len(urls) == len(set(urls)), "duplicate leads"
        if before["total"] and run["updated"]:
            assert any(l.get("seen_count", 1) >= 2 for l in after["leads"])

    def test_05a_manual_linkedin_loginwall_422(self):
        # KNOWN BUG (iteration_25): LinkedIn redirects to signup page whose generic meta description is accepted as post text
        r = requests.post(f"{API}/buyer-finder/manual", headers=ADMIN, timeout=60, json={
            "profile_id": STATE["pid"], "platform": "linkedin", "url": "https://www.linkedin.com/feed/update/urn:li:activity:7000000000000000000/", "text": ""})
        if r.status_code == 200:
            wait_run(r.json()["run_id"], 240)
        assert r.status_code == 422, r.text

    def test_05b_manual_unreadable_422(self):
        r = requests.post(f"{API}/buyer-finder/manual", headers=ADMIN, timeout=60, json={
            "profile_id": STATE["pid"], "platform": "other", "url": "https://bf-test-unreachable.invalid/post/1", "text": "short"})
        assert r.status_code == 422, r.text
        r = requests.post(f"{API}/buyer-finder/manual", headers=ADMIN, timeout=30, json={
            "profile_id": STATE["pid"], "platform": "myspace", "url": "https://x.y", "text": "x" * 30})
        assert r.status_code == 422

    def test_06_manual_pasted(self):
        text = ("We are a 40-person logistics firm in Manchester and we're looking for a software development agency to build a custom "
                "cloud-hosted dispatch platform. Budget around $60,000, need to start this month. Recommendations welcome!")
        r = requests.post(f"{API}/buyer-finder/manual", headers=ADMIN, timeout=60, json={
            "profile_id": STATE["pid"], "platform": "linkedin", "url": "https://www.linkedin.com/posts/test-bf-post-12345", "text": text, "author": "TEST_Jane"})
        assert r.status_code == 200, r.text
        run = wait_run(r.json()["run_id"], 240)
        print("MANUAL RUN", json.dumps({k: run.get(k) for k in ("status", "found", "new", "updated", "skipped", "errors")}))
        assert run["status"] == "done" and run["new"] + run["updated"] == 1
        leads = requests.get(f"{API}/buyer-finder/leads", headers=ADMIN, params={"profile_id": STATE["pid"], "platform": "linkedin"}, timeout=30).json()["leads"]
        assert len(leads) == 1
        l = leads[0]
        STATE["lead"] = l["lead_id"]
        print("MANUAL LEAD", json.dumps({k: l.get(k) for k in ("score", "tier", "full_name", "company", "contact_email", "phone", "budget_text", "budget_usd", "country", "city", "evidence_verified")}))
        assert l["contact_email"] is None and l["phone"] is None and l["full_name"] in (None, "TEST_Jane")
        assert l["company"] is None

    def test_07_leads_filters(self):
        pid = STATE["pid"]
        g = lambda **p: requests.get(f"{API}/buyer-finder/leads", headers=ADMIN, params={"profile_id": pid, **p}, timeout=30)  # noqa: E731
        allr = g().json()
        assert all("_id" not in l and "keys" not in l and "text" not in l for l in allr["leads"])
        scores = [l["score"] for l in allr["leads"]]
        assert scores == sorted(scores, reverse=True)
        assert g(q="dispatch").json()["total"] >= 1
        assert g(q="zzzqqqnothing").json()["total"] == 0
        t = allr["leads"][0]["tier"]
        assert all(l["tier"] == t for l in g(tier=t).json()["leads"])
        assert all(l["platform"] == "linkedin" for l in g(platform="linkedin").json()["leads"])
        assert g(status="won").json()["total"] == 0
        assert g(sort="found_at").status_code == 200 and g(sort="bogus").status_code == 422
        assert g(page=2).json()["page"] == 2 and g(page=0).status_code == 422
        d = requests.get(f"{API}/buyer-finder/leads/{STATE['lead']}", headers=ADMIN, timeout=30)
        assert d.status_code == 200 and "text" in d.json() and "breakdown" in d.json()
        assert requests.get(f"{API}/buyer-finder/leads/lead_nope", headers=ADMIN, timeout=30).status_code == 404

    def test_08_patch_and_stats(self):
        lid, pid = STATE["lead"], STATE["pid"]
        r = requests.patch(f"{API}/buyer-finder/leads/{lid}", headers=ADMIN, timeout=30, json={
            "status": "won", "follow_up_at": "2020-01-01T00:00:00+00:00", "notes": "TEST note", "value_usd": 12345})
        assert r.status_code == 200
        d = r.json()
        assert d["status"] == "won" and d["follow_up_status"] == "scheduled" and d["notes"] == "TEST note" and d["value_usd"] == 12345
        assert requests.patch(f"{API}/buyer-finder/leads/{lid}", headers=ADMIN, json={"status": "bogus"}, timeout=30).status_code == 422
        assert requests.patch(f"{API}/buyer-finder/leads/lead_nope", headers=ADMIN, json={"notes": "x"}, timeout=30).status_code == 404
        s = requests.get(f"{API}/buyer-finder/stats", headers=ADMIN, params={"profile_id": pid}, timeout=30).json()
        for k in ("total", "new_today", "hot", "warm", "contacted", "won", "conversion_rate", "follow_ups_due", "opportunity_value",
                  "by_country", "by_industry", "by_platform", "by_tier", "pipeline"):
            assert k in s, k
        assert s["won"] == 1 and s["contacted"] >= 1 and s["follow_ups_due"] >= 1
        assert s["conversion_rate"] == round(1 / s["contacted"] * 100, 1)
        assert any(p["key"] == "won" and p["value"] == 12345 for p in s["pipeline"])
        print("STATS", json.dumps({k: s[k] for k in ("total", "new_today", "hot", "warm", "contacted", "won", "conversion_rate", "opportunity_value")}))

    def test_09_outreach(self):
        lid = STATE["lead"]
        assert requests.put(f"{API}/buyer-finder/leads/{lid}/outreach", headers=ADMIN, json={"approve": True}, timeout=30).status_code == 400
        r = requests.post(f"{API}/buyer-finder/leads/{lid}/outreach", headers=ADMIN, timeout=180)
        assert r.status_code == 200, r.text
        o = r.json()
        for k in ("email_subject", "email", "linkedin", "social_reply", "follow_up", "proposal"):
            assert o[k].strip(), k
        assert o["approved_at"] is None
        print("LINKEDIN len", len(o["linkedin"]), "SOCIAL len", len(o["social_reply"]))
        r = requests.put(f"{API}/buyer-finder/leads/{lid}/outreach", headers=ADMIN, timeout=30, json={**{k: o[k] for k in o if k in ("email_subject", "email", "linkedin", "social_reply", "follow_up", "proposal")}, "email_subject": "TEST edited", "approve": True})
        assert r.status_code == 200
        assert r.json()["approved_at"] and r.json()["email_subject"] == "TEST edited"
        lead = requests.get(f"{API}/buyer-finder/leads/{lid}", headers=ADMIN, timeout=30).json()
        assert lead["outreach"]["approved_at"] and lead["status"] == "won"

    def test_10_exports(self):
        pid = STATE["pid"]
        g = lambda f: requests.get(f"{API}/buyer-finder/export", headers=ADMIN, params={"format": f, "profile_id": pid}, timeout=60)  # noqa: E731
        r = g("csv")
        assert r.status_code == 200 and "text/csv" in r.headers["content-type"] and "attachment" in r.headers["content-disposition"]
        rows = list(csv.DictReader(io.StringIO(r.text)))
        assert rows and "score" in rows[0] and "post_url" in rows[0]
        r = g("xlsx")
        assert r.status_code == 200 and "spreadsheetml" in r.headers["content-type"]
        from openpyxl import load_workbook
        ws = load_workbook(io.BytesIO(r.content)).active
        assert ws.max_row == len(rows) + 1
        r = g("json")
        assert r.status_code == 200 and isinstance(r.json(), list) and len(r.json()) == len(rows)
        assert all("_id" not in x and "keys" not in x for x in r.json())
        r = g("hubspot")
        h = next(csv.reader(io.StringIO(r.text)))
        assert "First Name" in h and "Lead Score" in h
        r = g("salesforce")
        sf = list(csv.DictReader(io.StringIO(r.text)))
        assert "LastName" in sf[0] and all(x["LastName"] and x["Company"] for x in sf)
        assert g("pdf").status_code == 422

    def test_99_delete_profile(self):
        pid = STATE["pid"]
        r = requests.delete(f"{API}/buyer-finder/profiles/{pid}", headers=ADMIN, timeout=30)
        assert r.status_code == 200
        ids = [x["profile_id"] for x in requests.get(f"{API}/buyer-finder/profiles", headers=ADMIN, timeout=30).json()["profiles"]]
        assert pid not in ids
        assert requests.post(f"{API}/buyer-finder/profiles/{pid}/run", headers=ADMIN, timeout=30).status_code == 404
