"""Print a 10-minute Clerk session JWT for a preview test user: python3 clerk_token.py <email>"""
import json
import os
import sys
import urllib.parse
import urllib.request


def _secret():
    if os.environ.get("CLERK_SECRET_KEY"):
        return os.environ["CLERK_SECRET_KEY"]
    for line in open("/app/backend/.env"):
        if line.startswith("CLERK_SECRET_KEY="):
            return line.split("=", 1)[1].strip().strip('"')
    raise SystemExit("CLERK_SECRET_KEY is not set")


SK = _secret()


def bapi(path, body=None):
    req = urllib.request.Request("https://api.clerk.com/v1" + path, None if body is None else json.dumps(body).encode(),
                                 headers={"Authorization": "Bearer " + SK, "Content-Type": "application/json", "User-Agent": "emergent-test"})
    return json.load(urllib.request.urlopen(req))


if __name__ == "__main__":
    email = sys.argv[1]
    found = bapi("/users?" + urllib.parse.urlencode({"email_address": email}))
    uid = found[0]["id"] if found else bapi("/users", {"email_address": [email], "password": "Test-pass-12345!", "skip_password_checks": True})["id"]
    s = bapi("/sessions", {"user_id": uid})
    print(bapi(f"/sessions/{s['id']}/tokens", {"expires_in_seconds": 600})["jwt"])
