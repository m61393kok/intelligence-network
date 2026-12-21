# Buyer Finder API

Base: `{SITE}/api`. All `/buyer-finder/*` routes require an admin session (cookie `session_token` or `Authorization: Bearer <token>`).

| Method | Path | Purpose |
|---|---|---|
| GET | `/buyer-finder/sources` | Connector status: `{sources:[{id,label,ready,needs,note}], manual_platforms}` |
| GET | `/buyer-finder/profiles` | List search profiles |
| POST | `/buyer-finder/profiles` | Create profile (body = `config.example.json`) |
| PUT | `/buyer-finder/profiles/{id}` | Replace profile |
| DELETE | `/buyer-finder/profiles/{id}` | Soft-delete profile |
| POST | `/buyer-finder/profiles/{id}/run` | Start a search → `{run_id}`; 409 if one is running |
| GET | `/buyer-finder/runs?profile_id=` | Last 20 runs: `status, found, analyzed, new, updated, skipped, by_source, errors` |
| POST | `/buyer-finder/manual` | `{profile_id, platform: linkedin|facebook|instagram|tiktok|other, url, text?, author?, published_at?}` → queues one post for scoring. 422 if the page needs a login and no text was pasted |
| GET | `/buyer-finder/leads` | Filters: `profile_id, q, tier, platform, country, industry, status, sort=score|found_at|published_at, page` (50/page) |
| GET | `/buyer-finder/leads/{id}` | Full lead incl. source text, breakdown, outreach |
| PATCH | `/buyer-finder/leads/{id}` | `{status, follow_up_at (ISO), follow_up_status: none|scheduled|done, notes, value_usd}` |
| POST | `/buyer-finder/leads/{id}/outreach` | Generate drafts `{email_subject, email, linkedin, social_reply, follow_up, proposal}` |
| PUT | `/buyer-finder/leads/{id}/outreach` | Save edits; `approve: true` records approval (nothing is sent) |
| GET | `/buyer-finder/stats?profile_id=` | Totals, new today, hot/warm, contacted, won, conversion %, follow-ups due, open opportunity value, breakdowns by country/industry/platform/tier/stage |
| GET | `/buyer-finder/export?format=csv|xlsx|json|hubspot|salesforce&profile_id=&tier=&status=` | File download. `hubspot`/`salesforce` are CSVs with those CRMs' import column names |
| POST | `/cron/buyer-finder` | Platform cron (Bearer `WEBHOOK_CRON_SECRET`); starts every due active profile |

## Lead object (main fields)
`lead_id, profile_id, platform, post_url, published_at, found_at, author, author_url, full_name, company, position, country, city,
industry, contact_email, phone, website, requested, budget_text, budget_usd, urgency_label, evidence, evidence_verified, approach,
language, score, tier, breakdown{intent,fit,urgency,authority,recency}, status, follow_up_status, follow_up_at, value_usd, notes,
seen_count, outreach{…, approved_at, approved_by}`. Missing details are `null` — never guessed.

## Errors
`401/403` not signed in / not admin · `404` unknown profile or lead · `409` run already in progress · `422` validation.
Connector failures never fail a run; they are listed in the run's `errors` with the reason or missing credential.
