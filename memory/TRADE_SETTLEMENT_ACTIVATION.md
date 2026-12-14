# Global Markets & Trade Settlement — activation status

Everything below is **Sandbox / Partner Onboarding** today. No route can be set Live in the app: a Live route must have every checklist item verified (production credentials, corridor support, licensing and legal review, compliance workflows, end-to-end partner testing), and simulated providers can never be set Live.

## Market data
| Source | Use | Status | Still needed |
|---|---|---|---|
| UN M49 (unstats.un.org) | Country roster: 190 entries for Africa, Asia, Europe and Oceania | Loaded; retrieval date stored | Re-pull when UNSD revises the roster |
| ISO 4217 List One (SIX) | Currencies and their minor units | Loaded | — |
| World Bank WDI API | GDP, inflation, reserves, public debt, trade balance (historical) | Live, no key | — |
| ECB euro reference rates | Official reference FX; cross-rates shown as Indicative | Live, no key | Feeds for currencies the ECB doesn't cover (central-bank or licensed vendor) |
| Finnhub (configured key) | US-listed single-country ETF proxies and commodity ETFs | Live/Delayed/End of Day; redistribution rights unverified | Confirm display and redistribution rights on your Finnhub plan; premium plan for historical candles |
| Google News search RSS | Attributed headlines with links to the original publishers | Live | A licensed news vendor if redistribution rights are required |
| Local exchanges, order books, company fundamentals, bonds and auctions, policy rates | — | Unavailable (gaps shown on each country page) | Exchange or vendor licences, debt-office feeds, a central-bank or BIS policy-rate dataset |

## Payment routes
| Route | Status | Needed for Live |
|---|---|---|
| sbx-fx — FX conversion into a partner-held balance | Sandbox (SIMULATED) | An authorized FX provider contract (e.g. Currencycloud, Wise Platform, Flutterwave): production keys, executable-quote entitlement, safeguarding, a licence for each jurisdiction |
| sbx-bank — correspondent bank payout | Sandbox (SIMULATED) | A licensed payout partner: corridor list, Travel-Rule data spec, return codes, settlement webhooks |
| papss | Partner Onboarding | A PAPSS participant agreement, ISO 20022 access and a corridor list |
| visa-direct | Partner Onboarding | Program approval through an approved provider, project ID and mutual-TLS certificates |
| mc-move | Partner Onboarding | Program approval through an approved provider, partner ID and signing keys |
| stripe-card — card funding | Sandbox (real Stripe test mode, hosted card form, 3-D Secure) | Stripe live keys, approval for the FX/remittance use case, and network permission for card-funded transfers |
| sbx-vcard — virtual cards | Sandbox (SIMULATED issuer) | A contracted issuer or program manager (Stripe Issuing, Marqeta, Union54 …) and issuer-hosted card-detail display |
| unionpay / amex | Unavailable | A confirmed program and corridor |

## Security notes
- Invoices and beneficiary account numbers are encrypted with a Fernet key (`TS_DOC_KEY`). Every upload, download, approval and route change is written to the access log.
- Card data is entered only on Stripe's hosted page. The app stores just the PaymentIntent ID and brand/last4/expiry.
- Sandbox webhooks are signed with HMAC-SHA256 (`TS_SANDBOX_WEBHOOK_SECRET`). Events are de-duplicated by event ID, and an out-of-order status never moves a payment backwards.
- **Move `TS_DOC_KEY` and `TS_SANDBOX_WEBHOOK_SECRET` into the secrets manager before production use.**
