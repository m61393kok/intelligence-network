# Clerk auth (email+password) migration + Google Drive scripts archive regression tests
import os
import subprocess
import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "").rstrip("/")
if not BASE_URL:
    for line in open("/app/frontend/.env"):
        if line.startswith("REACT_APP_BACKEND_URL="):
            BASE_URL = line.split("=", 1)[1].strip().rstrip("/")

_cache = {}


def tok(email):
    if email not in _cache:
        out = subprocess.run(["python3", "/app/backend/tests/clerk_token.py", email], capture_output=True, text=True, timeout=60)
        t = out.stdout.strip()
        if not t:
            pytest.skip(f"could not mint Clerk token for {email}")
        _cache[email] = t
    return _cache[email]


def h(email):
    return {"Authorization": f"Bearer {tok(email)}"}


ADMIN = "admin+clerk_test@example.com"
PAY = "pay+clerk_test@example.com"
FREE = "freetest@example.com"
MEMBER = "member+clerk_test@example.com"


# Clerk config endpoint
def test_clerk_config():
    r = requests.get(f"{BASE_URL}/api/clerk/config")
    assert r.status_code == 200
    d = r.json()
    assert d["enabled"] is True and d["publishable_key"].startswith("pk_test_")


# /auth/me without / bad / old tokens
@pytest.mark.parametrize("hdr", [None, "Bearer test_admin_token", "Bearer test_pay_token", "Bearer a.b.c"])
def test_me_unauthorized(hdr):
    r = requests.get(f"{BASE_URL}/api/auth/me", headers={"Authorization": hdr} if hdr else {})
    assert r.status_code == 401


def test_old_session_cookie_rejected():
    r = requests.get(f"{BASE_URL}/api/auth/me", cookies={"session_token": "test_admin_token"})
    assert r.status_code == 401


# Clerk user mapping
def test_me_admin():
    d = requests.get(f"{BASE_URL}/api/auth/me", headers=h(ADMIN)).json()
    assert d["user_id"] == "admin-m61393" and d["is_admin"] is True


def test_me_pay():
    d = requests.get(f"{BASE_URL}/api/auth/me", headers=h(PAY)).json()
    assert d["user_id"] == "test-pay-user" and d["is_admin"] is False


def test_me_free_linked():
    d = requests.get(f"{BASE_URL}/api/auth/me", headers=h(FREE)).json()
    assert d["user_id"] == "test-free-user" and d["is_admin"] is False


def test_me_new_member():
    r = requests.get(f"{BASE_URL}/api/auth/me", headers=h(MEMBER))
    assert r.status_code == 200
    d = r.json()
    assert d["user_id"].startswith("user_") and d["is_admin"] is False and d.get("role") == "user"
    # stable on repeat
    assert requests.get(f"{BASE_URL}/api/auth/me", headers=h(MEMBER)).json()["user_id"] == d["user_id"]


def test_session_cookie_works():
    r = requests.get(f"{BASE_URL}/api/auth/me", cookies={"__session": tok(PAY)})
    assert r.status_code == 200 and r.json()["user_id"] == "test-pay-user"


def test_logout():
    r = requests.post(f"{BASE_URL}/api/auth/logout")
    assert r.status_code == 200


# Admin gating
def test_drive_admin_status():
    r = requests.get(f"{BASE_URL}/api/admin/drive/scripts", headers=h(ADMIN))
    assert r.status_code == 200
    d = r.json()
    assert d["connected"] is True and d["folder_link"].startswith("https://drive.google.com/drive/folders/") and d["saved"] >= 1


@pytest.mark.parametrize("who", [PAY, FREE, MEMBER])
def test_drive_non_admin_403(who):
    assert requests.get(f"{BASE_URL}/api/admin/drive/scripts", headers=h(who)).status_code == 403
    assert requests.post(f"{BASE_URL}/api/admin/drive/scripts/backfill?limit=1", headers=h(who)).status_code == 403


def test_drive_no_token_401():
    assert requests.get(f"{BASE_URL}/api/admin/drive/scripts").status_code == 401


# Paying member data
def test_pay_membership():
    r = requests.get(f"{BASE_URL}/api/membership/me", headers=h(PAY))
    print(r.status_code, r.text[:300])
    assert r.status_code in (200, 404)
