# AI Automation Agency + Commodity Brokerage RFQ desk (services.py) regression tests
import os
import uuid
import subprocess
import json
import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
ADMIN = {"Authorization": "Bearer test_admin_token"}
PAY = {"Authorization": "Bearer test_pay_token"}
FREE = {"Authorization": "Bearer test_free_token"}

CREATED = {"enquiries": [], "rfqs": [], "orders_sessions": [], "ips": []}


def _ip():
    ip = f"198.51.100.{uuid.uuid4().int % 250 + 1}-{uuid.uuid4().hex[:6]}"
    CREATED["ips"].append(ip)
    return ip


def _xff(ip, extra=None):
    h = {"X-Forwarded-For": ip}
    if extra:
        h.update(extra)
    return h


def enquiry(**kw):
    d = {"name": "TEST_Agent", "organisation": "TEST_Org", "org_type": "business", "email": "test_agency@example.com",
         "services": ["Workflow automation"], "message": "We want to automate document intake for invoices."}
    d.update(kw)
    return d


def rfq(**kw):
    d = {"side": "buy", "commodity": "Copper", "quantity": 500, "unit": "MT", "incoterm": "CIF", "location": "Rotterdam",
         "delivery_window": "Mar-Apr 2027", "company": "TEST_Commodities", "contact_name": "TEST_Buyer",
         "email": "test_rfq@example.com", "country": "Netherlands"}
    d.update(kw)
    return d


def teardown_module(module):
    script = f"""
    db.agency_enquiries.deleteMany({{enquiry_id: {{$in: {json.dumps(CREATED['enquiries'])}}}}});
    db.commodity_rfqs.deleteMany({{rfq_id: {{$in: {json.dumps(CREATED['rfqs'])}}}}});
    db.agency_orders.deleteMany({{session_id: {{$in: {json.dumps(CREATED['orders_sessions'])}}}}});
    db.lead_throttle.deleteMany({{ip: {{$in: {json.dumps(CREATED['ips'])}}}}});
    """
    subprocess.run(["mongosh", "test_database", "--quiet", "--eval", script], check=False)
    # reset package prices to null
    pk = requests.get(f"{BASE_URL}/api/agency").json()["packages"]
    requests.put(f"{BASE_URL}/api/agency/admin/packages", headers=ADMIN,
                 json={"packages": [{**p, "price_usd": None} for p in pk]})


# ---- public info ----
class TestPublicInfo:
    def test_agency_info(self):
        r = requests.get(f"{BASE_URL}/api/agency")
        assert r.status_code == 200
        d = r.json()
        assert len(d["services"]) == 6 and "AI call centres" in d["services"]
        ids = {p["package_id"] for p in d["packages"]}
        assert {"starter", "launch", "scale"} <= ids
        assert all(p["price_usd"] is None for p in d["packages"])

    def test_commodities_info(self):
        r = requests.get(f"{BASE_URL}/api/commodities")
        assert r.status_code == 200
        d = r.json()
        assert set(d["groups"].keys()) == {"Energy", "Metals", "Agriculture"}
        assert "CIF" in d["incoterms"]


# ---- agency enquiry ----
class TestAgencyEnquiry:
    def test_anon_submit(self):
        r = requests.post(f"{BASE_URL}/api/agency/enquiry", json=enquiry(org_type="government"), headers=_xff(_ip()))
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["ok"] and d["enquiry_id"].startswith("ae_")
        CREATED["enquiries"].append(d["enquiry_id"])
        adm = requests.get(f"{BASE_URL}/api/agency/admin", headers=ADMIN).json()
        row = next(e for e in adm["enquiries"] if e["enquiry_id"] == d["enquiry_id"])
        assert row["org_type"] == "government" and row["user_id"] is None and row["status"] == "new"

    def test_invalid_email_422(self):
        r = requests.post(f"{BASE_URL}/api/agency/enquiry", json=enquiry(email="not-an-email"), headers=_xff(_ip()))
        assert r.status_code == 422

    def test_short_message_422(self):
        r = requests.post(f"{BASE_URL}/api/agency/enquiry", json=enquiry(message="too short"), headers=_xff(_ip()))
        assert r.status_code == 422

    def test_honeypot_422(self):
        r = requests.post(f"{BASE_URL}/api/agency/enquiry", json=enquiry(website="http://spam"), headers=_xff(_ip()))
        assert r.status_code == 422

    def test_throttle_6th_429(self):
        ip = _ip()
        codes = []
        for _ in range(6):
            r = requests.post(f"{BASE_URL}/api/agency/enquiry", json=enquiry(), headers=_xff(ip))
            codes.append(r.status_code)
            if r.status_code == 200:
                CREATED["enquiries"].append(r.json()["enquiry_id"])
        assert codes[:5] == [200] * 5 and codes[5] == 429, codes

    def test_enquiry_status_change(self):
        r = requests.post(f"{BASE_URL}/api/agency/enquiry", json=enquiry(), headers=_xff(_ip(), PAY))
        eid = r.json()["enquiry_id"]
        CREATED["enquiries"].append(eid)
        s = requests.post(f"{BASE_URL}/api/agency/admin/enquiries/{eid}", headers=ADMIN, json={"status": "quoted"})
        assert s.status_code == 200
        adm = requests.get(f"{BASE_URL}/api/agency/admin", headers=ADMIN).json()
        row = next(e for e in adm["enquiries"] if e["enquiry_id"] == eid)
        assert row["status"] == "quoted" and row["user_id"] == "test-pay-user"
        assert requests.post(f"{BASE_URL}/api/agency/admin/enquiries/ae_nope", headers=ADMIN, json={"status": "new"}).status_code == 404
        assert requests.post(f"{BASE_URL}/api/agency/admin/enquiries/{eid}", headers=ADMIN, json={"status": "bogus"}).status_code == 422


# ---- packages & checkout ----
class TestPackages:
    def test_checkout_unpriced_400(self):
        r = requests.post(f"{BASE_URL}/api/agency/checkout", headers=PAY,
                          json={"package_id": "starter", "organisation": "TEST_Org", "origin_url": BASE_URL})
        assert r.status_code == 400

    def test_checkout_anon_401(self):
        r = requests.post(f"{BASE_URL}/api/agency/checkout",
                          json={"package_id": "starter", "organisation": "TEST_Org", "origin_url": BASE_URL})
        assert r.status_code == 401

    def test_set_price_and_checkout(self):
        pk = requests.get(f"{BASE_URL}/api/agency").json()["packages"]
        new = [{**p, "price_usd": 1500 if p["package_id"] == "starter" else None} for p in pk]
        r = requests.put(f"{BASE_URL}/api/agency/admin/packages", headers=ADMIN, json={"packages": new})
        assert r.status_code == 200
        got = {p["package_id"]: p for p in requests.get(f"{BASE_URL}/api/agency").json()["packages"]}
        assert got["starter"]["price_usd"] == 1500
        c = requests.post(f"{BASE_URL}/api/agency/checkout", headers=PAY,
                          json={"package_id": "starter", "organisation": "TEST_Org", "origin_url": BASE_URL})
        assert c.status_code == 200, c.text
        url = c.json()["checkout_url"]
        assert "checkout.stripe.com" in url
        sid = url.split("/pay/")[1].split("#")[0]
        CREATED["orders_sessions"].append(sid)
        st = requests.get(f"{BASE_URL}/api/agency/orders/status/{sid}", headers=PAY)
        assert st.status_code == 200 and st.json()["status"] == "pending_payment"
        # other user cannot see it
        assert requests.get(f"{BASE_URL}/api/agency/orders/status/{sid}", headers=FREE).status_code == 404
        # pending orders hidden from admin list
        adm = requests.get(f"{BASE_URL}/api/agency/admin", headers=ADMIN).json()
        assert all(o.get("status") != "pending_payment" for o in adm["orders"])

    def test_unknown_package_404(self):
        r = requests.post(f"{BASE_URL}/api/agency/checkout", headers=PAY,
                          json={"package_id": "nope", "organisation": "TEST_Org", "origin_url": BASE_URL})
        assert r.status_code == 404

    def test_packages_validation(self):
        pk = requests.get(f"{BASE_URL}/api/agency").json()["packages"]
        dup = [pk[0], pk[0]]
        assert requests.put(f"{BASE_URL}/api/agency/admin/packages", headers=ADMIN, json={"packages": dup}).status_code == 400
        bad = [{**pk[0], "price_usd": 0}]
        assert requests.put(f"{BASE_URL}/api/agency/admin/packages", headers=ADMIN, json={"packages": bad}).status_code == 422


# ---- commodities RFQ ----
class TestRFQ:
    def test_anon_submit(self):
        r = requests.post(f"{BASE_URL}/api/commodities/rfq", json=rfq(side="sell", commodity="LNG", unit="MMBtu"), headers=_xff(_ip()))
        assert r.status_code == 200, r.text
        rid = r.json()["rfq_id"]
        assert rid.startswith("rfq_")
        CREATED["rfqs"].append(rid)

    def test_invalid_commodity_422(self):
        assert requests.post(f"{BASE_URL}/api/commodities/rfq", json=rfq(commodity="Unobtainium"), headers=_xff(_ip())).status_code == 422

    def test_invalid_qty_422(self):
        assert requests.post(f"{BASE_URL}/api/commodities/rfq", json=rfq(quantity=0), headers=_xff(_ip())).status_code == 422

    def test_mine_and_admin_status(self):
        r = requests.post(f"{BASE_URL}/api/commodities/rfq", json=rfq(), headers=_xff(_ip(), FREE))
        rid = r.json()["rfq_id"]
        CREATED["rfqs"].append(rid)
        mine = requests.get(f"{BASE_URL}/api/commodities/rfq/mine", headers=FREE).json()["rfqs"]
        assert any(x["rfq_id"] == rid for x in mine)
        assert requests.get(f"{BASE_URL}/api/commodities/rfq/mine").status_code == 401
        s = requests.post(f"{BASE_URL}/api/commodities/admin/{rid}", headers=ADMIN, json={"status": "matching"})
        assert s.status_code == 200
        rows = requests.get(f"{BASE_URL}/api/commodities/admin", headers=ADMIN).json()["rfqs"]
        assert next(x for x in rows if x["rfq_id"] == rid)["status"] == "matching"
        assert requests.post(f"{BASE_URL}/api/commodities/admin/rfq_nope", headers=ADMIN, json={"status": "new"}).status_code == 404


# ---- RBAC ----
class TestRBAC:
    @pytest.mark.parametrize("hdr", [PAY, FREE])
    def test_non_admin_403(self, hdr):
        assert requests.get(f"{BASE_URL}/api/agency/admin", headers=hdr).status_code == 403
        assert requests.put(f"{BASE_URL}/api/agency/admin/packages", headers=hdr,
                            json={"packages": [{"package_id": "starter", "name": "X x", "summary": "0123456789", "price_usd": 1}]}).status_code == 403
        assert requests.get(f"{BASE_URL}/api/commodities/admin", headers=hdr).status_code == 403
        assert requests.post(f"{BASE_URL}/api/commodities/admin/rfq_x", headers=hdr, json={"status": "new"}).status_code == 403
        assert requests.post(f"{BASE_URL}/api/agency/admin/enquiries/ae_x", headers=hdr, json={"status": "new"}).status_code == 403

    def test_anon_401(self):
        assert requests.get(f"{BASE_URL}/api/agency/admin").status_code == 401
        assert requests.get(f"{BASE_URL}/api/commodities/admin").status_code == 401
