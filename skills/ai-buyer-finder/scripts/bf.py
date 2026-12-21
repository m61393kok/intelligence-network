#!/usr/bin/env python3
"""Buyer Finder CLI. Env: BF_API_URL (e.g. https://wallstreetterminal.tv), BF_SESSION_TOKEN (admin session token)."""
import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request


def api(method, path, body=None, raw=False):
    base, token = os.environ.get("BF_API_URL"), os.environ.get("BF_SESSION_TOKEN")
    if not base or not token:
        sys.exit("Set BF_API_URL and BF_SESSION_TOKEN first (see docs/INSTALL.md).")
    req = urllib.request.Request(f"{base.rstrip('/')}/api{path}", method=method, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json", "User-Agent": "bf-cli/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            data = r.read()
    except urllib.error.HTTPError as e:
        sys.exit(f"HTTP {e.code}: {e.read().decode()[:400]}")
    return data if raw else json.loads(data or b"{}")


def show(x):
    print(json.dumps(x, indent=2, ensure_ascii=False))


def main():
    p = argparse.ArgumentParser(prog="bf")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("sources")
    sub.add_parser("profiles")
    c = sub.add_parser("profile-create"); c.add_argument("config")
    u = sub.add_parser("profile-update"); u.add_argument("profile_id"); u.add_argument("config")
    r = sub.add_parser("run"); r.add_argument("profile_id"); r.add_argument("--wait", action="store_true")
    lp = sub.add_parser("leads"); lp.add_argument("profile_id"); lp.add_argument("--tier"); lp.add_argument("--q"); lp.add_argument("--status")
    one = sub.add_parser("lead"); one.add_argument("lead_id")
    o = sub.add_parser("outreach"); o.add_argument("lead_id")
    a = sub.add_parser("approve"); a.add_argument("lead_id")
    up = sub.add_parser("update"); up.add_argument("lead_id"); up.add_argument("--status"); up.add_argument("--follow-up"); up.add_argument("--value", type=int); up.add_argument("--notes")
    m = sub.add_parser("add-post"); m.add_argument("profile_id"); m.add_argument("platform"); m.add_argument("url"); m.add_argument("--text", default=""); m.add_argument("--author", default="")
    s = sub.add_parser("stats"); s.add_argument("profile_id")
    e = sub.add_parser("export"); e.add_argument("profile_id"); e.add_argument("--format", default="csv"); e.add_argument("--out")
    x = p.parse_args()

    if x.cmd == "sources":
        for s_ in api("GET", "/buyer-finder/sources")["sources"]:
            print(f"{'OK  ' if s_['ready'] else 'NEED'} {s_['id']:<17} {s_['label']}" + ("" if s_["ready"] else f"  -> {s_['needs']}"))
    elif x.cmd == "profiles":
        show(api("GET", "/buyer-finder/profiles"))
    elif x.cmd == "profile-create":
        show(api("POST", "/buyer-finder/profiles", json.load(open(x.config))))
    elif x.cmd == "profile-update":
        show(api("PUT", f"/buyer-finder/profiles/{x.profile_id}", json.load(open(x.config))))
    elif x.cmd == "run":
        run_id = api("POST", f"/buyer-finder/profiles/{x.profile_id}/run")["run_id"]
        print("started", run_id)
        while x.wait:
            time.sleep(10)
            run = next((r_ for r_ in api("GET", f"/buyer-finder/runs?profile_id={x.profile_id}")["runs"] if r_["run_id"] == run_id), {})
            if run.get("status") != "running":
                show(run)
                break
    elif x.cmd == "leads":
        q = "&".join(f"{k}={v}" for k, v in (("profile_id", x.profile_id), ("tier", x.tier), ("q", x.q), ("status", x.status)) if v)
        for l_ in api("GET", f"/buyer-finder/leads?{q}")["leads"]:
            print(f"{l_['score']:>3} {l_['tier']:<9} {l_['platform']:<16} {l_['lead_id']}  {(l_.get('requested') or '')[:70]}  {l_['post_url']}")
    elif x.cmd == "lead":
        show(api("GET", f"/buyer-finder/leads/{x.lead_id}"))
    elif x.cmd == "outreach":
        show(api("POST", f"/buyer-finder/leads/{x.lead_id}/outreach"))
    elif x.cmd == "approve":
        o_ = api("GET", f"/buyer-finder/leads/{x.lead_id}").get("outreach")
        if not o_:
            sys.exit("Generate outreach first: bf.py outreach <lead_id>")
        show(api("PUT", f"/buyer-finder/leads/{x.lead_id}/outreach", {**{k: o_.get(k, "") for k in ("email_subject", "email", "linkedin", "social_reply", "follow_up", "proposal")}, "approve": True}))
    elif x.cmd == "update":
        body = {k: v for k, v in (("status", x.status), ("follow_up_at", x.follow_up and f"{x.follow_up}T09:00:00+00:00"), ("value_usd", x.value), ("notes", x.notes)) if v is not None}
        show(api("PATCH", f"/buyer-finder/leads/{x.lead_id}", body))
    elif x.cmd == "add-post":
        show(api("POST", "/buyer-finder/manual", {"profile_id": x.profile_id, "platform": x.platform, "url": x.url, "text": x.text, "author": x.author}))
    elif x.cmd == "stats":
        show(api("GET", f"/buyer-finder/stats?profile_id={x.profile_id}"))
    elif x.cmd == "export":
        data = api("GET", f"/buyer-finder/export?format={x.format}&profile_id={x.profile_id}", raw=True)
        out = x.out or f"buyer-leads.{ 'xlsx' if x.format == 'xlsx' else 'json' if x.format == 'json' else 'csv'}"
        open(out, "wb").write(data)
        print("saved", out)


if __name__ == "__main__":
    main()
