---
name: ai-buyer-finder
description: Find, qualify, score and manage real buyers who are publicly asking for products, services, suppliers or investment that the user's company offers. Use when the user asks to find leads, buyers, RFQs, tenders, procurement notices, "people looking for" a product, or to run, schedule, export or review Buyer Finder searches on Wall Street Terminal.
---

# AI Buyer Finder & Lead Intelligence Agent

Drives the Buyer Finder service that runs inside Wall Street Terminal (`/services/buyer-finder`). The service does the
searching, AI qualification, scoring, de-duplication, storage, alerts and exports; this skill tells Claude Code how to
configure and operate it through its HTTP API with `scripts/bf.py`.

## Non-negotiable rules
1. **Never fabricate.** Every lead must come from a real public URL returned by a connector. Never invent names, emails,
   phones, companies, budgets or posts. Fields the source does not show stay empty ("Not public").
2. **Never send outreach automatically.** Drafts are generated for review; a human approves and sends them.
3. **Respect platform rules.** Use only the connectors below. Do not scrape LinkedIn, Facebook, Instagram or TikTok;
   for those, the user pastes a post link (and text) via `bf.py add-post`.
4. **Say which sources ran.** After every run, report sources that were skipped and the credential each one needs.

## Sources and their status
| Source | Status | Needs |
|---|---|---|
| Web, forums, directories, marketplaces (Claude web search + live-URL check) | Working | Emergent LLM key (managed) |
| EU tenders — TED API v3 | Working | nothing |
| UK tenders — Contracts Finder | Working | nothing |
| US federal tenders — SAM.gov | Needs key | `SAM_GOV_API_KEY` |
| Reddit | Needs key + approval | `REDDIT_CLIENT_ID`, `REDDIT_CLIENT_SECRET`, `REDDIT_USER_AGENT` and Reddit's written approval for commercial use |
| X recent search | Needs connection | X account connected on Publishing (pay-per-read X credits) |
| YouTube comments | Needs connection | YouTube connected on Publishing, or `YOUTUBE_API_KEY` |
| LinkedIn / Facebook / Instagram / TikTok | Manual only | user pastes post links |

Check live status with `python scripts/bf.py sources`.

## Workflow
1. **Configure** — collect from the user (ask only what is missing): company name and website, products/services,
   target customers, industries, countries, minimum deal value, preferred sources, leads per run, frequency
   (hourly/daily/weekly/manual), languages, alert threshold. Write them to a JSON file shaped like
   `config.example.json`, then `python scripts/bf.py profile-create config.json`.
2. **Run** — `python scripts/bf.py run <profile_id> --wait`. Runs take 1–5 minutes.
3. **Review** — `python scripts/bf.py leads <profile_id> --tier hot` and `bf.py lead <lead_id>`.
4. **Outreach** — `python scripts/bf.py outreach <lead_id>` writes email, LinkedIn message, social reply, follow-up and
   proposal. Show them to the user; approval happens in the dashboard or with `bf.py approve <lead_id>`.
5. **Pipeline** — `bf.py update <lead_id> --status contacted --follow-up 2027-01-05 --value 25000`.
6. **Export** — `bf.py export <profile_id> --format csv|xlsx|json|hubspot|salesforce`.
7. **Monitor** — profiles with hourly/daily/weekly frequency run automatically (platform cron `buyer-finder`, hourly);
   leads at or above the alert score are emailed to the admins.

## Scoring (0–100), computed in code
Buying intent 35 · Product fit 25 · Urgency 15 · Purchasing authority 15 · Recency 10 (≤24h 10, ≤3d 8, ≤7d 6, ≤30d 3).
Hot 85–100 · Warm 65–84 · Potential 40–64 · Low <40. If the model's evidence quote is not found word-for-word in the
post, intent is capped at 10. Contact details not present in the source are discarded.

## De-duplication
A lead is the same lead when its canonical URL matches (tracking params, `www.`, `m.`, `old.` and twitter.com/x.com
normalised) or when the same author on the same platform posts the same text. Repeat sightings update the lead.

## Files
- `config.example.json` — profile template
- `scripts/bf.py` — CLI (stdlib only)
- `docs/API.md` — endpoint reference
- `docs/INSTALL.md` — installation, credentials, scheduling, tests
