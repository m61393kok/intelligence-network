# Markets & News feature regression tests (Finnhub quotes, RSS news, SEC filings, watchlist, topics)
import os
import pytest
import requests

BASE_URL = os.environ.get('REACT_APP_BACKEND_URL', '').rstrip('/')
if not BASE_URL:
    with open('/app/frontend/.env') as f:
        for line in f:
            if line.startswith('REACT_APP_BACKEND_URL='):
                BASE_URL = line.split('=', 1)[1].strip().rstrip('/')
API = f"{BASE_URL}/api"
FREE = {"Authorization": "Bearer test_free_token"}
PAY = {"Authorization": "Bearer test_pay_token"}


@pytest.fixture(scope="module", autouse=True)
def restore_free_watchlist():
    # Snapshot free user's watchlist and restore afterwards
    r = requests.get(f"{API}/markets/overview", headers=FREE, timeout=60)
    original = [q["symbol"] for q in r.json().get("watchlist", [])] if r.ok else None
    yield
    if original is None:
        return
    cur = [q["symbol"] for q in requests.get(f"{API}/markets/overview", headers=FREE, timeout=60).json()["watchlist"]]
    for s in cur:
        if s not in original:
            requests.delete(f"{API}/markets/watchlist/{s}", headers=FREE, timeout=30)


# Ticker (public)
def test_ticker_public():
    r = requests.get(f"{API}/markets/ticker", timeout=60)
    assert r.status_code == 200
    d = r.json()
    assert d["configured"] is True
    syms = [q["symbol"] for q in d["quotes"]]
    assert len(syms) == 20
    for s in ("SPY", "QQQ", "DIA", "IWM", "NVDA", "BRK.B"):
        assert s in syms
    priced = [q for q in d["quotes"] if q["price"] is not None]
    print("priced:", len(priced), "missing:", [q["symbol"] for q in d["quotes"] if q["price"] is None])
    assert len(priced) >= 18
    spy = next(q for q in d["quotes"] if q["symbol"] == "SPY")
    assert spy["exchange"] == "NYSE Arca" and isinstance(spy["price"], (int, float)) and "pct" in spy


# Auth gating
@pytest.mark.parametrize("path", ["/markets/overview", "/markets/news", "/markets/filings", "/markets/company/AAPL"])
def test_auth_required(path):
    r = requests.get(f"{API}{path}", timeout=30)
    assert r.status_code == 401


# Overview
def test_overview():
    r = requests.get(f"{API}/markets/overview", headers=PAY, timeout=60)
    assert r.status_code == 200
    d = r.json()
    assert [q["symbol"] for q in d["indexes"]] == ["SPY", "QQQ", "DIA", "IWM"]
    assert "is_open" in d["status"]
    assert len(d["gainers"]) == 5 and len(d["losers"]) == 5
    assert d["gainers"][0]["pct"] >= d["gainers"][-1]["pct"]
    assert d["losers"][0]["pct"] <= d["losers"][-1]["pct"]
    assert len(d["watchlist"]) >= 1


# Watchlist add / invalid / remove / persistence
def test_watchlist_flow():
    r = requests.post(f"{API}/markets/watchlist", json={"symbol": "amd"}, headers=FREE, timeout=60)
    assert r.status_code == 200, r.text
    assert "AMD" in r.json()["symbols"]
    ov = requests.get(f"{API}/markets/overview", headers=FREE, timeout=60).json()
    amd = next(q for q in ov["watchlist"] if q["symbol"] == "AMD")
    assert amd["price"] is not None
    print("AMD meta:", amd)
    # duplicate idempotent
    r = requests.post(f"{API}/markets/watchlist", json={"symbol": "AMD"}, headers=FREE, timeout=60)
    assert r.json()["symbols"].count("AMD") == 1
    # pay user's watchlist not affected
    pov = requests.get(f"{API}/markets/overview", headers=PAY, timeout=60).json()
    print("pay watchlist:", [q["symbol"] for q in pov["watchlist"]])
    # remove
    r = requests.delete(f"{API}/markets/watchlist/AMD", headers=FREE, timeout=30)
    assert r.status_code == 200 and "AMD" not in r.json()["symbols"]
    ov = requests.get(f"{API}/markets/overview", headers=FREE, timeout=60).json()
    assert "AMD" not in [q["symbol"] for q in ov["watchlist"]]


def test_watchlist_invalid():
    r = requests.post(f"{API}/markets/watchlist", json={"symbol": "ZZZZZZ"}, headers=FREE, timeout=60)
    assert r.status_code == 404
    assert "ZZZZZZ" in r.json()["detail"]
    r = requests.post(f"{API}/markets/watchlist", json={"symbol": "$$bad"}, headers=FREE, timeout=30)
    assert r.status_code == 400


# News
def test_news_all():
    r = requests.get(f"{API}/markets/news", headers=PAY, timeout=60)
    assert r.status_code == 200
    d = r.json()
    assert len(d["items"]) > 10
    srcs = {i["source"].split(" ·")[0] for i in d["items"]}
    print("sources in all:", srcs)
    assert d["sources"] == ["Finnhub", "CNBC", "MarketWatch", "Yahoo Finance"]
    ts = [i["datetime"] for i in d["items"]]
    assert ts == sorted(ts, reverse=True)


@pytest.mark.parametrize("source", ["CNBC", "MarketWatch", "Yahoo Finance", "Finnhub"])
def test_news_source(source):
    r = requests.get(f"{API}/markets/news", params={"source": source}, headers=PAY, timeout=60)
    assert r.status_code == 200
    items = r.json()["items"]
    print(source, len(items))
    assert len(items) > 0
    assert all(i["source"].startswith(source) for i in items)
    assert all(i["headline"] and i["url"] for i in items)


def test_news_unknown_source():
    r = requests.get(f"{API}/markets/news", params={"source": "Bloomberg"}, headers=PAY, timeout=30)
    assert r.status_code == 400


# SEC filings
@pytest.mark.parametrize("form", ["8-K", "10-Q"])
def test_filings(form):
    r = requests.get(f"{API}/markets/filings", params={"form": form}, headers=PAY, timeout=60)
    assert r.status_code == 200
    items = r.json()["items"]
    print(form, len(items), items[:1])
    assert len(items) > 0
    assert all("sec.gov" in i["url"] for i in items)
    assert items[0]["company"]


def test_filings_bad_form():
    r = requests.get(f"{API}/markets/filings", params={"form": "S-1"}, headers=PAY, timeout=30)
    assert r.status_code == 400


# Company detail
def test_company_nvda():
    r = requests.get(f"{API}/markets/company/NVDA", headers=PAY, timeout=60)
    assert r.status_code == 200
    d = r.json()
    assert d["quote"]["symbol"] == "NVDA" and d["quote"]["price"]
    print("filings", len(d["filings"]), "news", len(d["news"]))
    assert len(d["filings"]) > 0 and all(f["form"] in ("8-K", "10-Q", "10-K") for f in d["filings"])
    assert len(d["news"]) > 0


def test_company_brkb_filings():
    r = requests.get(f"{API}/markets/company/BRK.B", headers=PAY, timeout=60)
    assert r.status_code == 200
    print("BRK.B filings", len(r.json()["filings"]))
    assert len(r.json()["filings"]) > 0


# Topics grounded in headlines (LLM)
def test_topics_generate():
    r = requests.post(f"{API}/topics/generate", json={"count": 3}, headers=PAY, timeout=120)
    assert r.status_code == 200, r.text
    d = r.json()
    topics = d if isinstance(d, list) else d.get("topics", d)
    print(str(topics)[:1500])
    assert len(topics) >= 1
