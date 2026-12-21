# Installation

## 1. Service (already installed in Wall Street Terminal)
- Backend package: `backend/buyer_finder/` (`core.py` pure scoring/dedupe/validation, `sources.py` connectors, `service.py` API, storage, alerts, exports).
- Frontend: `frontend/src/pages/BuyerFinder.jsx` + `frontend/src/components/bf/` — menu: Services → AI Buyer Finder (admins).
- Database (MongoDB): `bf_profiles`, `bf_leads`, `bf_runs`.
- Scheduler: `.emergent/crons.yml` entry `buyer-finder` (hourly) runs profiles whose hourly/daily/weekly interval is due.
- Dependency added: `openpyxl` (Excel export).

## 2. Credentials (secure environment variables — never in code)
| Variable | Used by | How to get |
|---|---|---|
| `EMERGENT_LLM_KEY` | intent analysis, outreach, web search | managed by Emergent |
| `SAM_GOV_API_KEY` | SAM.gov | sam.gov → sign in → Account Details → Public API Key |
| `REDDIT_CLIENT_ID`, `REDDIT_CLIENT_SECRET`, `REDDIT_USER_AGENT` | Reddit | reddit.com/prefs/apps (web app). User agent: `web:wst-buyer-finder:v1.0 (by /u/yourname)`. Commercial use needs Reddit's written approval |
| X connection | X search | Publishing → Connect X (uses `X_CLIENT_ID`/`X_CLIENT_SECRET`) |
| YouTube connection or `YOUTUBE_API_KEY` | YouTube comments | Publishing → Connect YouTube, or Google Cloud → APIs → Credentials → API key with YouTube Data API v3 |
| `ADMIN_EMAILS` | hot-lead alerts | already set |

## 3. CLI for Claude Code
```bash
export BF_API_URL=https://wallstreetterminal.tv
export BF_SESSION_TOKEN=<admin session_token cookie value>
python skills/ai-buyer-finder/scripts/bf.py sources
python skills/ai-buyer-finder/scripts/bf.py profile-create skills/ai-buyer-finder/config.example.json
python skills/ai-buyer-finder/scripts/bf.py run <profile_id> --wait
```
To install the skill in another Claude Code project, copy `skills/ai-buyer-finder/` into that project's `.claude/skills/`.

## 4. Tests
```bash
cd backend && python -m pytest tests/test_buyer_finder_core.py -q
```
Covers scoring weights and clamping, recency bands, tiers, URL canonicalisation, duplicate keys, the anti-fabrication
sanitiser and intent phrases. API flows are covered by the integration test suite run against the preview.

## 5. Compliance notes
Only public data from permitted APIs is collected. Respect each platform's terms (Reddit and X restrict commercial reuse),
GDPR/UK GDPR/CCPA when storing personal data, and anti-spam law (CAN-SPAM, PECR) when sending outreach. Archive leads you
no longer need (stage `archived`).
