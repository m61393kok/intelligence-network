# Investor Vault (vault.py) regression tests: admin auth, provider filters/approve, company matches, intros, contact gating
# Requires: python /app/backend/tests/vault_seed.py seed  (TEST_ users w/ fake seeker subs); clean afterwards.
import os
import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
API = f"{BASE_URL}/api"
NORRSKEN, TLCOM = "cp_f410f15e8746", "cp_50b8fab06d94"
CONTACT_KEYS = {"contact", "contact_checks", "email", "phone"}


def s(tok):
    x = requests.Session()
    x.headers.update({"Authorization": f"Bearer {tok}", "Content-Type": "application/json"})
    return x


ADMIN, PAY, FREE = s("test_admin_token"), s("test_pay_token"), s("test_free_token")
CO1, CO2, INV, CUST = s("test_vault_co1_token"), s("test_vault_co2_token"), s("test_vault_inv_token"), s("test_vault_cust_token")


# --- admin endpoint authorization ---
class TestAdminAuth:
    @pytest.mark.parametrize("who", [PAY, FREE, CO1])
    def test_non_admin_403(self, who):
        assert who.get(f"{API}/vault/admin/jobs").status_code == 403
        assert who.get(f"{API}/vault/admin/providers").status_code == 403
        assert who.get(f"{API}/vault/admin/intros").status_code == 403
        assert who.post(f"{API}/vault/admin/research", json={"category": "Venture Capital", "industry": "Fintech"}).status_code == 403
        assert who.patch(f"{API}/vault/admin/providers/{NORRSKEN}", json={"status": "approved"}).status_code == 403
        assert who.post(f"{API}/vault/admin/providers/{NORRSKEN}/reverify").status_code == 403
        assert who.post(f"{API}/vault/admin/intros/vi_x", json={"decision": "approved"}).status_code == 403

    def test_unauth_401(self):
        assert requests.get(f"{API}/vault/admin/providers").status_code == 401
        assert requests.get(f"{API}/vault/matches").status_code == 401

    def test_research_validation(self):
        assert ADMIN.post(f"{API}/vault/admin/research", json={"category": "Bogus", "industry": "Fintech"}).status_code == 422
        assert ADMIN.post(f"{API}/vault/admin/research", json={"category": "Venture Capital", "industry": "Fintech", "count": 50}).status_code == 422

    def test_options(self):
        d = requests.get(f"{API}/vault/options").json()
        assert "Hedge Fund" in d["categories"] and "Africa" in d["continents"] and "Fintech" in d["industries"]


# --- admin list + filters ---
class TestAdminProviders:
    def test_list_counts_and_jobs(self):
        d = ADMIN.get(f"{API}/vault/admin/providers").json()
        names = {p["name"] for p in d["providers"]}
        assert {"Norrsken22", "Partech Africa", "Janngo Capital"} <= names
        assert sum(d["counts"].values()) >= 4
        assert all("_id" not in p for p in d["providers"])
        jobs = ADMIN.get(f"{API}/vault/admin/jobs").json()["jobs"]
        assert any(j["job_id"] == "vj_3a18035981" and j["status"] == "done" and j["added"] == 4 for j in jobs)

    @pytest.mark.parametrize("params,expect_in,expect_out", [
        ({"industry": "Healthcare"}, "Norrsken22", "Partech Africa"),
        ({"continent": "Europe"}, "TLCOM (TLcom Capital)", "Norrsken22"),
        ({"country": "senegal"}, "Partech Africa", "Norrsken22"),
        ({"city": "Abidjan"}, "Janngo Capital", "Partech Africa"),
        ({"q": "norr"}, "Norrsken22", "Janngo Capital"),
        ({"category": "Venture Capital", "country": "South Africa"}, "Norrsken22", "Janngo Capital"),
    ])
    def test_filters(self, params, expect_in, expect_out):
        names = {p["name"] for p in ADMIN.get(f"{API}/vault/admin/providers", params=params).json()["providers"]}
        assert expect_in in names and expect_out not in names

    def test_country_and_city_combined(self):
        r = ADMIN.get(f"{API}/vault/admin/providers", params={"country": "Senegal", "city": "Dakar"}).json()["providers"]
        assert [p["name"] for p in r] == ["Partech Africa"]

    def test_patch_404_and_validation(self):
        assert ADMIN.patch(f"{API}/vault/admin/providers/cp_nope", json={"status": "approved"}).status_code == 404
        assert ADMIN.patch(f"{API}/vault/admin/providers/{NORRSKEN}", json={"status": "live"}).status_code == 422

    def test_approve_two(self):
        for pid in (NORRSKEN, TLCOM):
            assert ADMIN.patch(f"{API}/vault/admin/providers/{pid}", json={"status": "approved"}).status_code == 200
        appr = ADMIN.get(f"{API}/vault/admin/providers", params={"status": "approved"}).json()["providers"]
        ids = {p["provider_id"] for p in appr}
        assert {NORRSKEN, TLCOM} <= ids and all(p["status"] == "approved" for p in appr)


# --- company matching + intros ---
class TestMatchesAndIntros:
    def test_role_gating(self):
        for who in (PAY, FREE, INV, CUST):
            assert who.get(f"{API}/vault/matches").status_code == 403
        assert PAY.post(f"{API}/vault/providers/{NORRSKEN}/intro", json={}).status_code == 403

    def test_matches_ranked_no_contact(self):
        m = CO1.get(f"{API}/vault/matches").json()["matches"]
        ids = [x["provider_id"] for x in m]
        assert NORRSKEN in ids and TLCOM in ids
        assert [x["score"] for x in m] == sorted([x["score"] for x in m], reverse=True)
        for x in m:
            assert not (CONTACT_KEYS & set(x)), f"contact leaked: {x.keys()}"
            assert isinstance(x["reasons"], list) and x["reasons"] and 40 <= x["score"] <= 100
        assert "info@" not in CO1.get(f"{API}/vault/matches").text

    def test_no_industry_overlap(self):
        assert CO2.get(f"{API}/vault/matches").json()["matches"] == []
        assert CO2.post(f"{API}/vault/providers/{NORRSKEN}/intro", json={}).status_code == 404

    def test_intro_flow(self):
        assert CO1.post(f"{API}/vault/providers/cp_nope/intro", json={}).status_code == 404
        r = CO1.post(f"{API}/vault/providers/{NORRSKEN}/intro", json={"note": "TEST_ intro"})
        assert r.status_code == 200, r.text
        assert CO1.post(f"{API}/vault/providers/{NORRSKEN}/intro", json={}).status_code == 409
        item = next(x for x in CO1.get(f"{API}/vault/matches").json()["matches"] if x["provider_id"] == NORRSKEN)
        assert item["intro_status"] == "requested" and "contact" not in item
        intro = next(i for i in ADMIN.get(f"{API}/vault/admin/intros").json()["intros"]
                     if i["profile_id"] == "TEST_prof_test-vault-co1" and i["provider_id"] == NORRSKEN)
        assert intro["status"] == "requested" and intro["provider"] == "Norrsken22"
        assert ADMIN.post(f"{API}/vault/admin/intros/{intro['intro_id']}", json={"decision": "maybe"}).status_code == 422
        assert ADMIN.post(f"{API}/vault/admin/intros/{intro['intro_id']}", json={"decision": "approved"}).status_code == 200
        assert ADMIN.post(f"{API}/vault/admin/intros/{intro['intro_id']}", json={"decision": "declined"}).status_code == 404
        item = next(x for x in CO1.get(f"{API}/vault/matches").json()["matches"] if x["provider_id"] == NORRSKEN)
        assert item["intro_status"] == "approved"
        assert item["contact"]["email"] == "info@norrsken22.com"
        # other provider still locked
        other = next(x for x in CO1.get(f"{API}/vault/matches").json()["matches"] if x["provider_id"] == TLCOM)
        assert "contact" not in other
