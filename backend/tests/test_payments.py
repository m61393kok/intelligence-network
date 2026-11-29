# Stripe payments API regression tests (plans, checkout, status, membership, webhook)
import os
import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
TOKEN = "test_free_token"  # free user; paying member now gets 409 on checkout


@pytest.fixture
def auth():
    s = requests.Session()
    s.headers.update({"Authorization": f"Bearer {TOKEN}"})
    return s


# Plans
def test_plans():
    r = requests.get(f"{BASE_URL}/api/payments/plans")
    assert r.status_code == 200
    d = {p["lookup_key"]: p for p in r.json()}
    assert len(d) == 4
    assert d["insider_monthly"]["amount"] == 19.0
    assert d["insider_yearly"]["amount"] == 190.0
    assert d["inner_circle_monthly"]["amount"] == 49.0
    assert d["inner_circle_yearly"]["amount"] == 490.0
    assert d["inner_circle_yearly"]["interval"] == "year"


# Checkout
def test_checkout_unauth():
    r = requests.post(f"{BASE_URL}/api/payments/checkout",
                      json={"lookup_key": "insider_monthly", "origin_url": BASE_URL})
    assert r.status_code == 401


def test_checkout_unknown_plan(auth):
    r = auth.post(f"{BASE_URL}/api/payments/checkout",
                  json={"lookup_key": "bogus", "origin_url": BASE_URL})
    assert r.status_code == 400


@pytest.mark.parametrize("key", ["insider_monthly", "inner_circle_yearly"])
def test_checkout_and_status_pending(auth, key):
    r = auth.post(f"{BASE_URL}/api/payments/checkout",
                  json={"lookup_key": key, "origin_url": BASE_URL})
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["checkout_url"].startswith("https://checkout.stripe.com")
    assert d["session_id"].startswith("cs_test_")
    st = requests.get(f"{BASE_URL}/api/payments/status/{d['session_id']}")
    assert st.status_code == 200
    assert st.json()["payment_status"] == "pending"
    assert st.json()["status"] == "initiated"


# Status
def test_status_unknown():
    r = requests.get(f"{BASE_URL}/api/payments/status/cs_test_doesnotexist")
    assert r.status_code == 404


# Membership
def test_membership_requires_auth():
    assert requests.get(f"{BASE_URL}/api/payments/membership").status_code == 401


def test_membership_authed(auth):
    r = auth.get(f"{BASE_URL}/api/payments/membership")
    assert r.status_code == 200
    assert "active" in r.json()


# Webhook
def test_webhook_bad_signature():
    r = requests.post(f"{BASE_URL}/api/stripe/webhook", data=b"{}",
                      headers={"stripe-signature": "t=1,v1=bad"})
    assert r.status_code == 400
