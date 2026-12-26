import sys, urllib.parse
exec(open("/tmp/clerk_t.py").read().split("u=test_user")[0])
who=sys.argv[1]
uid = bapi("/users?" + urllib.parse.urlencode({"email_address": who}))[0]["id"]
s=bapi("/sessions",{"user_id":uid}); print(bapi(f"/sessions/{s['id']}/tokens",{"expires_in_seconds":600})["jwt"])
