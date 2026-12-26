# THE WALL STREET INTELLIGENCE - Product Requirements Document

## Project Overview
**Name:** THE WALL STREET INTELLIGENCE  
**Type:** AI-Powered Podcast Network Platform  
**Created:** March 19, 2026  
**Last Updated:** March 19, 2026

## Original Problem Statement
Build "THE WALL STREET INTELLIGENCE" - a 24/7 AI-powered podcast network for elite listeners (founders, investors, AI operators, global strategists). Features include:
- AI topic generation and ranking
- Episode script generation with dual hosts (Alex Mercer & Sophie Kade)
- Viral clip extraction for social media
- Premium deep dive content for subscribers
- ElevenLabs TTS integration
- Multi-platform publishing automation
- User authentication
- Analytics dashboard

## User Personas
1. **Content Creator/Podcaster** - Wants to automate podcast production
2. **Media Company** - Needs scalable content generation
3. **Individual Creator** - Seeking AI assistance for quality content
4. **Premium Subscriber** - Wants exclusive insights and frameworks

## Core Requirements (Static)
- GPT-5.2 via Emergent LLM for content generation
- ElevenLabs for voice synthesis (when API key provided)
- Google OAuth via Emergent Auth
- MongoDB for data persistence
- React frontend with Tailwind CSS
- FastAPI backend

## What's Been Implemented ✅
### March 19, 2026 - MVP Release
- **Landing Page:** Premium Wall Street aesthetic with hero, features, hosts, CTA
- **Authentication:** Google OAuth via Emergent Auth with session management
- **Topic Generator:** AI-powered trending topic generation with virality/strategic scoring
- **Script Studio:** Dual-host episode script generation (Alex Mercer & Sophie Kade)
- **Clip Lab:** Viral clip extraction with hooks and hashtags
- **Voice Studio:** TTS interface with ElevenLabs integration (preset voices without API)
- **Publishing Hub:** Multi-platform publishing queue (Spotify, YouTube, TikTok, etc.)
- **Premium Vault:** Deep dive content generation with frameworks and insights
- **Analytics Dashboard:** Content overview with charts and metrics
- **Dashboard:** Command center with quick actions and workflow guide

### March 19, 2026 - Design Update
- **Black & White Theme:** Pure monochrome color scheme (black background, white/gray text)
- **Animated AI Hosts:** Realistic movement animations using Framer Motion
  - Breathing animations (subtle scale)
  - Eye blinking (random intervals)
  - Head tilts (subtle rotation)
  - Speaking animations (mouth movement simulation)
  - Live indicator with pulse effect
- **Host Avatars:** Alex Mercer & Sophie Kade with grayscale filters
- **Interactive Demo:** Play button activates host conversation simulation

## Tech Stack
- **Frontend:** React 19, Tailwind CSS, Framer Motion, Recharts, Shadcn/UI
- **Backend:** FastAPI, Motor (async MongoDB), httpx
- **AI:** OpenAI GPT-5.2 via Emergent LLM Key
- **Voice:** ElevenLabs (mocked without API key)
- **Auth:** Emergent Google OAuth
- **Database:** MongoDB

## Architecture
```
/app
├── backend/
│   ├── server.py          # FastAPI app with all endpoints
│   ├── requirements.txt   # Python dependencies
│   └── .env               # Environment variables
├── frontend/
│   ├── src/
│   │   ├── App.js         # Main app with routing & auth
│   │   ├── pages/         # All page components
│   │   └── components/    # Shared components
│   └── package.json
└── memory/
    └── PRD.md             # This file
```

## API Endpoints
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | /api/health | Health check |
| POST | /api/auth/session | Exchange OAuth session |
| GET | /api/auth/me | Get current user |
| POST | /api/auth/logout | Logout user |
| POST | /api/topics/generate | Generate AI topics |
| GET | /api/topics | List topics |
| POST | /api/episodes/generate | Generate episode script |
| GET | /api/episodes | List episodes |
| GET | /api/episodes/{id} | Get single episode |
| POST | /api/clips/extract | Extract viral clips |
| GET | /api/clips | List clips |
| POST | /api/premium/generate | Generate premium content |
| GET | /api/premium | List premium content |
| POST | /api/tts/generate | Generate TTS audio |
| GET | /api/voices | List available voices |
| POST | /api/publish | Queue for publishing |
| GET | /api/publish/queue | Get publishing queue |
| GET | /api/analytics/overview | Analytics overview |

## Prioritized Backlog

### P0 - Critical (Completed)
- [x] Landing page
- [x] User authentication
- [x] Topic generation
- [x] Script generation
- [x] Clip extraction
- [x] Basic analytics

### P1 - Important (Next Phase)
- [ ] ElevenLabs API key configuration UI
- [ ] Audio file storage in MongoDB GridFS
- [ ] Episode audio generation workflow
- [ ] Real-time progress indicators for AI generation

### P2 - Nice to Have
- [ ] Spotify API integration for actual publishing
- [ ] YouTube API integration
- [ ] TikTok API integration
- [ ] Patreon/Substack integration for premium delivery
- [ ] Real engagement analytics from platforms
- [ ] Custom voice cloning
- [ ] Scheduled episode generation
- [ ] Multi-language support

## Next Action Items
1. Add ElevenLabs API key configuration in settings
2. Implement full audio generation pipeline
3. Add episode audio player in dashboard
4. Connect real platform APIs for publishing
5. Add engagement tracking from Spotify/YouTube


### Nov 29, 2026 - Stripe Payments
- Stripe claimable sandbox (test mode) with 2 membership tiers: WSI Insider ($19/mo, $190/yr), WSI Inner Circle ($49/mo, $490/yr)
- Endpoints: /api/payments/plans, /payments/checkout (auth), /payments/status/{id}, /payments/membership (auth), /api/stripe/webhook
- Pages: /membership, /payment/success (polls status), /payment/cancel; sidebar nav item
- Tax mode: Stripe manages everything (managed payments), falls back to Stripe Tax calc if ineligible
- Catalog script: backend/setup_stripe.py (idempotent)
- Blocks a second checkout when a membership is already active (409)

### Nov 29, 2026 - Vault, Plans, Founding Offer, Real Publishing
- Members-only Premium Vault: locked teasers for non-members; full content for members + admin (ADMIN_EMAILS=m61393@gmail.com); only admin generates deep dives
- Stripe billing portal (upgrade/downgrade/cancel at period end), membership synced from Stripe subscription
- Founding offer: 30-day free trial on first subscription until FOUNDING_OFFER_ENDS (2026-12-06), live countdown on landing + membership
- Episode audio: OpenAI TTS (tts-1-hd, onyx=Alex, nova=Sophie) via Emergent key, stored in Emergent object storage
- Public podcast RSS feed /api/podcast/feed.xml (+ cover, range-enabled MP3) for Spotify/Apple submission
- YouTube: Google OAuth connect + video render (ffmpeg cover+audio) + resumable upload. NEEDS user YOUTUBE_CLIENT_ID / YOUTUBE_CLIENT_SECRET
- TikTok/X/LinkedIn/Shorts remain manual

### Nov 29, 2026 - Markets & News + NYSE hero
- Finnhub (FINNHUB_API_KEY) live quotes: SPY/QQQ/DIA/IWM + 16-stock universe, market status, company news/profile; 45s cache + 55/min budget, stale-on-throttle
- News: CNBC, MarketWatch, Yahoo Finance RSS + Finnhub general news (5 min cache); SEC EDGAR live 8-K/10-Q feed + per-company filings
- /markets page: index cards, per-user watchlist (max 12, `watchlists` collection), gainers/losers (pct>0 / pct<0), news tabs, SEC tabs, company sheet
- Landing: scrolling ticker in nav; hero background = NYSE facade (generated B&W image)
- Topic generation grounded in top 25 live headlines (use_headlines default true)

### Nov 29, 2026 - Briefings, Price Alerts, Earnings, Filing Explainers
- Platform crons (.emergent/crons.yml, America/New_York, weekdays): briefing-0830 (Market Open Briefing ~650 words), briefing-0900 (Pre-Bell Update ~380 words), price-alerts-close 16:20
- Cron endpoints /api/cron/briefing, /api/cron/price-alerts: Bearer WEBHOOK_CRON_SECRET, idempotent via automation_runs (unique key slot:date), background work; skip market holidays
- Briefing: headlines + index/mover quotes + today's earnings -> GPT-5.2 script -> OpenAI TTS -> auto-published to podcast feed; admin "Record briefing now" (/api/briefings/run)
- Price alerts: members/admin opt-in (alert_settings), one summary email after close for watchlist moves >=5% (alert_log per day); "Send preview" (10-min cooldown). Email via Emergent managed Resend (mailer.py with guardrail gate, EMAIL_FROM_NAME)
- Earnings calendar for watchlist (Finnhub /calendar/earnings, 6h cache)
- Filing explainers: POST /api/markets/filings/explain (SEC EDGAR URLs only), plain-English JSON summary cached in filing_explainers, 25/day per non-admin user
- Test user test-pay-user email changed to delivered@resend.dev

### Nov 29, 2026 - Mobile Markets, Briefing Clips, Earnings Previews, Briefing Email
- Markets page mobile layout (min-w-0 grids, wrapping watchlist header, main pt-14 under hamburger), EPS 2 decimals
- Briefing clips: after each briefing, LLM picks strongest moment -> 70-80 word 2-host clip -> TTS -> 1080x1920 MP4 (cover art, hook, 3-word ASS captions, bundled FreeSansBold font) stored in object storage; download /api/media/clips/{id}.mp4; auto-upload to YouTube Shorts when YouTube connected; admin "Make 30-second clip"
- Earnings previews: AI preview (setup, what to watch, bull/bear) cached in earnings_previews; on-demand Preview button in Earnings card; cron earnings-previews 6pm ET Sun-Thu emails opted-in members for watchlist stocks reporting tomorrow
- Morning briefing email (8:30 slot, cron runs only) to opted-in members: title, summary, top 5 headlines (text only), Play link to app
- Alert settings: enabled (price), briefing_email, earnings_email; httpx logs silenced (Finnhub token leak in logs)
- crons.yml now 4 entries

### Nov 29, 2026 - Security audit fixes
- SEC-001: studio generation (topics, scripts, clips, TTS) + topics/clips lists admin-only (studio_admin); TTS text max 5000
- SEC-002: CORS_ORIGINS explicit (preview, wallstreetterminal.net, www); no wildcard fallback
- SEC-003: episodes list/get require auth, non-admins see published only w/o full_script; analytics auth + published-only recent list; publish queue admin-only
- Studio nav items hidden for non-admins

### Nov 29, 2026 - Weekly Wrap + Earnings Recaps
- Weekly Wrap: cron weekly-wrap Fri 16:30 ET (/api/cron/weekly-wrap), ~1100-word 2-host episode from the week's briefings, earnings recaps, today's quotes and headlines -> TTS -> auto-published to feed -> 30s clip (+Shorts when connected); admin "Record weekly wrap now"; WeeklyWrapCard on Markets
- Earnings Recaps: run inside 8:30 briefing cron (before the script, so briefing mentions overnight results) for watched symbols that reported prev trading day after close or today bmo with actuals; cached earnings_recaps; email to earnings_email opt-ins (kind recap); on-demand /api/markets/earnings/{sym}/recap (watchlist only); Recap button + Latest recaps list in Earnings card
- crons.yml now 5 entries (max)

### Dec 1, 2026 - NYSE homepage market screen + fixes
- Landing hero: NYSE facade background + MarketScreen big board (status, NY clock, 4 index tiles, 16 stock cells) from public /api/markets/ticker (now returns status)
- Recaps now catch any watched report from last 4 days with actuals not yet recapped (holiday/late-data safe); weekly-wrap cron skips market holidays
- Mobile dashboard: fixed top bar behind hamburger; Finnhub errors no longer log URL/token

### Dec 1, 2026 - Public episode pages, sector heatmap, listener questions
- Public /episode/:id page (briefings & weekly wraps in feed): title, summary, audio, vertical clip, share (copy/X/LinkedIn), answered listener questions, member CTA, more episodes; APIs /api/public/episodes, /api/public/episodes/{id}, /api/public/clips/{id}.mp4; briefing email play link -> episode page; share links on Markets cards
- Sector heatmap (11 SPDR sector ETFs) in homepage market screen via /api/markets/ticker "sectors"; quote cache 60s
- Listener questions: members POST /api/questions (10-280 chars, 3/week), /questions/mine; admin queue + dismiss; Weekly Wrap answers 3 oldest pending in a Listener Questions segment and marks them answered
- YouTube keys saved but INVALID (Google: OAuth client not found) — user must re-enter Web OAuth client ID/secret

### Dec 1, 2026 - Security re-audit fixes
- get_episode strips full_script for non-admins; listener questions need admin approval (pending -> approved -> answered), Weekly Wrap uses approved only with escaped <question> tags; non-feed audio admin-only with private,no-store caching

### Dec 1, 2026 - Studio equipment section
- New StudioSection on landing (after hero, existing sections untouched): 3 generated B&W images (2-host studio desk w/ skyline, broadcast mic, headphones on mixing console) + 4 gear tiles

### Dec 1, 2026 - Episode archive + On-Air light
- LatestEpisodes row (6 cards) under studio photos + /episodes public archive page (filters All/Briefings/Weekly Wraps, load more); /api/public/episodes supports skip, kind, returns total
- On-air sign on studio desk photo lit (glow + pulsing ON AIR badge, "Recording · <show>") while a briefing/weekly-wrap automation run is running (<20 min) via public /api/public/on-air (polled 20s)

## Backlog
- P2: episode date shown in local tz vs title date; brighter on-air glow
- P3 hardening: pin public base URL (PUBLIC_BASE_URL) instead of Host header; SameSite=Lax session cookie
- P2: stale automation_runs 'running' expiry; weekly wrap card summary; market screen label contrast
- P2 security hardening: bind payments/status to owner, stream media instead of loading whole file, pin trusted base URL for emails/feed, generic error messages instead of str(e)
- P2: Round EPS in earnings-preview LLM facts; briefing email deep link to episode; cap /api/briefings limit; hamburger backdrop on scroll; 'No decliners today' empty text; has_preview badge
- P2: Preview email label, skip weekend manual cron briefings, round EPS, button-inside-link in CompanySheet, split server.py automation module
- P1: Markets UI polish: watchlist input width, duplicate row testids across lists, error state when overview fails; validate DELETE watchlist symbol
- P0: User adds YouTube Google Cloud keys, connects channel, test real upload
- P1: Low-contrast status badges, lock icon on unlocked vault items, green insight border (theme)
- P1: Async Stripe calls in checkout, membership caching, malformed Range -> 416, OAuth state TTL
- P2: TikTok/X/LinkedIn auto posting, real lip-sync video hosts, daily autonomous pipeline (cron)


## 2026-12-03 Matchmaking + Showcase (Hum Capital style, Match.com mutual-yes)
- backend/matchmaking.py: profiles (company/investor/customer), rule pre-rank + AI compatibility score (cached), mutual-yes matches with email, feature requests (live slot booking or AI Showcase episode), admin queue, public /showcase with listener follows
- Frontend: /match (Discover, Matches, My profile, admin Feature queue), public /showcase, landing promo, archive Showcase filter
- Fixed: TTS no longer blocks the server during audio production; showcase retry can't get stuck; atomic slot booking (unique index)
- Backlog: enforce match preferences in /match/decide API, unique follow index, hide Follow on own card, mobile match row truncation, showcase empty-state copy, mobile nav Showcase link, N+1 interest counts

## 2026-12-03 (cont.) Findings fixed, Paid Spotlight, Messaging
- Fixed: match preferences enforced in decide API, unique follows, own-card label, mobile match rows, showcase archive filter/copy, mobile Showcase nav link, aggregated follow counts
- Paid Spotlight: Stripe one-time checkout $299.99/7 days, $499.99/30 days; pins company card to top of /showcase; extends from current end; webhook + status polling activation
- In-app messaging between matched parties (no emails), unread counts, 5s polling
- Redeploy to wallstreetterminal.net queued
- Backlog: poll match list for new-message badges, spotlight order (soonest-expiring first), message rate-limit race

## 2026-12-07 Homepage wording + tagline
- Hero copy updated; tagline "Where High Tech Meets High Touch." in hero, landing footer and appended to all emails (mailer.send_email)
- Hosts panel "Join the members" button -> /membership (login if signed out)
- Spotlight order: longest remaining spotlight first
- Redeploy queued

## 2026-12-07 Sign-in return, Spotlight revenue, Showcase Shorts, live unread
- login(next) + sessionStorage post_login_redirect; Join the members (desktop panel + mobile hero) returns to /membership
- Admin tab: Spotlight revenue panel (/api/spotlight/admin/summary); admin tab usable without a matchmaking profile
- Showcase episodes get vertical clips (download/share X, LinkedIn, Facebook; YouTube Short link when OAuth connected); clip runs even if email fails
- /match polls matches every 15s for unread badges
- Backlog from code review (unverified): stuck producing/processing after restart, clip retry button for admin, refunds not deducted from spotlight revenue, YouTube OAuth keys still invalid

## 2026-12-07 Rename + recovery
- Brand renamed to WALL STREET TERMINAL (frontend, emails, RSS PODCAST_TITLE, LLM prompts, page title). Stripe plan names still "WSI Insider/Inner Circle"; podcast cover art image still shows old name
- Startup recovery: matches producing->approved, showcase runs running->failed, clips processing->failed; admin Retry clip button
- Redeploy queued; YouTube keys re-requested (still invalid since Dec 1)

## 2026-12-07 Artwork, plan rename, spotlight refunds
- New 3000x3000 WST cover (backend/assets/cover.jpg; old kept as cover_old_wsi.jpg), shown on episode pages and used for feed + new clips
- Plans renamed WST Insider / WST Inner Circle; Stripe product names synced on backend startup (_sync_plan_names)
- Admin Spotlight refund: POST /api/spotlight/admin/refund/{session_id} (Stripe refund, revenue excludes refunded, spotlight time removed); charge.refunded webhook handled

## 2026-12-07 Clip refresh, share previews, refund emails
- Admin Publishing "Refresh clips" card: POST /api/clips/refresh-all, GET /api/clips/refresh-status (sequential re-cut with new artwork)
- Share previews: GET /api/share/episode/{id} returns OG/Twitter meta (title, summary, cover) then redirects to /episode/{id}; share buttons use it
- Spotlight refund email to company (amount + new end date or ended)
- YouTube keys requested again

## 2026-12-07 News network + Spotlight receipts
- markets.FEED_CATALOG: 41 RSS outlets in 5 categories (Wires & Papers, Markets Media, Blogs & Analysis, TV & Video via YouTube channel RSS, AI & Tech) + Finnhub; Google News site: feeds for Reuters/AP/Barrons/CNN/Motley Fool/Anthropic/VentureBeat
- /api/markets/news?category=; briefings/topics/weekly wrap use category "markets" (excludes TV & AI)
- Markets page: category tabs + outlet dropdown + Video badge
- Spotlight receipt email on activation (status poll or webhook)

## 2026-12-07 AI digest, favorites, breaking banner (backend/intel.py)
- AI on Wall Street: daily 7:30 ET cron /api/cron/ai-digest (crons.yml ai-digest), episode kind ai_digest (not in feed), members get stories/takeaway/audio, others locked teaser; admin "Write now"
- Outlet favorites: GET/PUT /api/markets/favorites, /api/markets/favorites/news; Markets news Favorites tab + star toggle
- Breaking banner: /api/public/breaking (same story in >=3 top outlets within 3h, cached 5 min), homepage white bar, dismissible

## 2026-12-14 Global Markets + Trade Settlement
- backend/global_markets.py: UN M49 roster (data/m49_roster.json, 190 entries Africa/Asia/Europe/Oceania, ISO 4217 currencies+minor units), migration global_markets_v1, Kush org profile (gm_org_profiles, internal id org-kingdom-of-kush), country pages (Finnhub ETF proxy, ECB reference FX + 90d history, World Bank WDI, commodity proxies, Google News), statuses + gaps, roster check
- backend/settlement.py: KYB orgs, capability matrix (ts_routes, Live guard + checklist), eligibility, quotes (60s expiry), FX/supplier payments with idempotency, sandbox provider (SIMULATED) + HMAC webhooks, dedupe/out-of-order, timeout reconcile, recon queue, encrypted invoices/accounts (TS_DOC_KEY), Stripe test card funding, simulated virtual cards, admin coverage matrix
- Frontend: /global-markets, /global-markets/:slug, /global-markets/org/:id, /trade-settlement (+Admin tab); nav Global Markets / Australia / Trade Settlement
- Tests: backend/tests/test_global_markets_settlement.py (15 pass)
- Activation doc: memory/TRADE_SETTLEMENT_ACTIVATION.md
- KYB approval now requires explicit sanctions/PEP clear + jurisdiction + provider entity checks
- Open review findings (iteration_1 run-report, 52 app-wide): spotlight refund/activation races, clip route auth, membership checkout guards, forwarded-host email links, settlement indexes, zero-decimal display in history, card session overwrite

## 2026-12-14 Services navigation
- components/ServicesNav.jsx: dropdown menus (Podcast, Markets, Network, Studio[admin], Membership) on Landing, Showcase, Episodes, Episode page; mobile full menu; locked items sign in then return to the chosen page

## 2026-12-14 Review fixes + menu search/featured
- Spotlight: atomic idempotent activation (spotlight_sessions) and refund (spotlight_refunds, removes only unused part of that purchase); Stripe refund status respected (refund_pending, refund.updated webhook)
- Clip download /api/media/clips: non-admins only for published feed episodes
- Membership: open checkout sessions expired before new one; paid only when complete + paid/no_payment_required; plan buttons all disabled while one loads
- Menu: search (services + 190 countries + Kush via public /api/gm/search-index), latest-episode card with play in Podcast dropdown
- frontend/.env preview URL finding = false positive (deploy injects production URL)

## 2026-12-14 Email safety, / search, watchlist
- SITE_URL env (https://wallstreetterminal.net): _email_shell/_alert_email always use it; mailer rejects any <a href> not on SITE_URL host
- EMAIL_FROM_NAME renamed to WALL STREET TERMINAL
- GlobalSearch dialog (components/nav/GlobalSearch.jsx) opens on "/" anywhere (not while typing); event wst:open-search
- Country watchlist: /api/gm/favorites GET, POST/DELETE /{slug} (max 50, db.gm_favorites); star on country page + menu search results; starred pinned at top
- YouTube: YOUTUBE_CLIENT_ID/SECRET exist (saved 2026-12-01) but earlier gave invalid_client; re-requested via secure card
- Note: deploy notification shows production at wallstreetterminal.tv

## 2026-12-14 Watchlist strip + country alerts
- GET /api/gm/favorites/strip (USD cross day-over-day from ECB + ETF proxy move); dashboard WatchlistStrip (components/gm/WatchlistStrip.jsx)
- Country alerts: GET/PUT /api/gm/alerts/settings (members only to enable, threshold 0.25-10%), POST /api/gm/alerts/preview, cron country-alerts 11:30 NY weekdays -> /api/cron/country-alerts, dedupe alert_log kind country-fx per ECB date

## 2026-12-14 Sparkline, briefing mention, .tv
- SITE_URL now https://wallstreetterminal.tv (email links)
- Strip: spark = 30-day USD cross from ECB history (recharts, reversed axis so up = local stronger)
- Morning briefing prompt includes global_markets.starred_movers() (top 12 most-starred countries, |move| >= 0.75%, max 3, aggregate only, no member names)

## 2026-12-14 Pricing, Capital Seeker, Road Show, Investor Vault
- PLANS: Insider $50/mo $500/yr, Inner Circle $120/mo $1,200/yr; server.ensure_stripe_price() at startup creates new prices (transfer_lookup_key) and migrates subs (proration none) - user chose move everyone
- backend/seeker.py: Capital Seeker plans seeker_1 ($1M-$5M: 2500/mo, 25000/yr), seeker_2 ($5,000,001-$50M: 4500/mo, 45000/yr); companies need plan matching profile project_tier; Road Show one-time checkout, admin-set price (app_settings key roadshow), bookings admin statuses
- backend/vault.py: Investor Vault. Admin AI research (Claude sonnet-5-5 + web_search/web_fetch) -> capital_providers pending_review; server re-fetches source pages to verify email/phone/person; dedupe by domain; admin approves; vault_score mutual fit (industry, check size, stage, continent); company sees matches (no contact) -> request intro -> admin approves -> contact shown. Auto research queued when a seeker subscribes
- Frontend: Matchmaking tabs Investor Vault (VaultMatches) + Admin (VaultAdmin, RoadShowAdmin); components/match/Seeker.jsx, RoadShow.jsx
- emergentintegrations upgraded to 0.2.2

## 2026-12-14 Deal Room (Apollo-style)
- backend/crm.py: /crm/search (filters category/industry/continent/country/city/amount/stage, fit score), saved searches, lists + notes, pipeline (7 stages), email sequences (enroll only after approved intro; hourly cron crm-outreach; reply-to company email; HMAC unsubscribe -> crm_suppressions), meetings (emails both sides, cancel)
- mailer.send_email reply_to param
- Frontend Matchmaking tab Deal Room (components/match/DealRoom.jsx, DealSearch, DealLists, DealOutreach)
- Vault fixes: auto research once per 30 days per company; approval blocked when no contact; declined intro can be re-requested

## 2026-12-14 Deal Room v2
- Fixes: note reload, meeting email status returned/shown + retries, enroll message with first-email day + last_error shown, _advance_deal forward-only (meetings/enroll/replies never move deals backwards)
- AI Email Writer: POST /api/crm/ai/draft (Alex persona, gpt-5.2 via generate_with_llm), {{investor_name}}/{{company_name}} placeholders filled at send; remove step
- Inbox: crm_messages (email_out auto-logged, meeting, reply_in logged manually by company since no inbound email available); GET /api/crm/conversations, /{pid}; POST /{pid}/replies stops sequences

## 2026-12-14 Business guides + Deal Room v3
- backend/business_guide.py: GET /api/gm/countries/{slug}/business (10 World Bank WDI business indicators, business/investment news, cached guide); POST .../business/guide (members) -> Claude web-search guide (overview, setup steps, taxes, incentives, risks, trending sectors now, outlook 2026-2035/2035-2050/2050-2075 as scenarios, official links; every item has source URL), cached 30 days in business_guides; GET/POST /api/gm/global-outlook (global version). Doing Business indicators retired by World Bank (API rejects them)
- World Bank fetch: timeout 40s, error bodies not cached
- CRM: AI reply summary (summary, sentiment, next step, suggested stage) on logged replies + resummarize; daily cron crm-reminders 9:00 NY (7+ days no reply, once per deal per 7 days); pipeline amount per deal + stage totals + open total
- Vault: admin research schedules (weekly weekday / monthly 1st), cron vault-schedules 6:00 NY
- Frontend: components/gm/Business.jsx (BusinessSection on country page, GlobalOutlook on Global Markets), DealInbox summaries, DealPipeline totals, VaultAdmin Schedules

## 2026-12-14 Crypto
- backend/crypto.py: /api/crypto/markets (CoinGecko top 30, 60s cache, sparkline), /crypto/news, practice trading (pretend $100k wallet, atomic buy/sell, reset, history), KushKanda coming-soon + waitlist, paid promotion ($499.99/7d, $999.99/30d Stripe checkout kind crypto_promo, featured list labelled Sponsored), AI press releases (members, admin approve/publish), daily Crypto on Wall Street briefing (cron crypto-briefing 7:45 NY, kind crypto_briefing, members-only audio)
- Frontend /crypto page (pages/Crypto.jsx, components/crypto/Market.jsx, Services.jsx); nav entries

## 2026-12-14 Crypto v2
- Leaderboard GET /api/crypto/leaderboard (weekly ISO week, lazy week_start_value snapshot, first name + initial)
- KushKanda admin launch POST /api/crypto/kushkanda/admin/launch {buy_url}: app_settings kushkanda launched, emails waitlist once (notified_at claim); page shows Buy link after launch
- Crypto price alerts GET/PUT /api/crypto/alerts (members), hourly cron crypto-alerts (24h change >= threshold, once per coin per day via alert_log kind crypto)
- Top nav: Crypto Market dropdown (hash tabs on /crypto)

## 2026-12-14 Crypto v3
- Coin pages /crypto/coin/:id (GET /api/crypto/coins/{id}: 90-day CoinGecko daily chart, news), practice buy/sell deep link /crypto?coin=&side=#practice
- Weekly champion: cron crypto-champion Sun 23:50 UTC -> crypto_winners; /api/crypto/badges/me, /api/crypto/champions; badge on dashboard CoinStrip + leaderboard; crypto briefing shouts out champion within 7 days
- KushKanda countdown on homepage (components/crypto/Widgets.jsx), admin sets launch date PUT /api/crypto/kushkanda/admin/launch-date (no date set yet -> "Launch date to be announced")
- Dashboard CoinStrip (watched coins from crypto alerts) beside starred countries

## 2026-12-20 Services: AI Automation Agency + Commodity Brokerage
- backend/services.py: /api/agency (services, packages from app_settings agency_packages; default 3 packages with price null = "Pricing on request"), PUT /api/agency/admin/packages, POST /api/agency/enquiry (public, honeypot, 5/hour/IP throttle, emails owner), POST /api/agency/checkout (Stripe kind agency_package, only priced packages), status + webhook, GET /api/agency/admin; /api/commodities (Energy/Metals/Agriculture catalog, incoterms), POST /api/commodities/rfq (public), /rfq/mine, admin list + status
- Frontend public pages /services/ai-agency (pages/AiAgency.jsx), /services/commodities (pages/Commodities.jsx), components/svc/Shell.jsx; Services dropdown in top nav

## 2026-12-20 Agency prices, case studies, commodity prices
- Default agency package prices $2,500 / $7,500 / $15,000 (services.DEFAULT_PACKAGES; admin override in app_settings)
- Case studies: GET /api/agency/case-studies, admin POST/DELETE (soft); section hidden until first real one
- GET /api/commodities/prices: Yahoo Finance front-month futures GC, CL, BZ, HG, CC, KC (delayed, 120s cache) shown above RFQ form

## 2026-12-20 Professional Services directory (paid ads)
- /services/directory; backend/directory.py; plans listing $199 / featured $499 / premier "Site banner" $999 per 30 days (one-time Stripe, kind dir_listing, renew extends)
- Admin approves; reject auto-refunds. Premier = banner + sponsor mention in 8:30 briefing (next_sponsor rotation)
- Tested iteration_21 (19/19 backend, frontend pass)

## 2026-12-20 Directory upgrades
- Country pages: CountryProviders (GET /api/directory?country=), country field suggests GM roster names
- Stats: POST /api/directory/track (view/website/email/phone, deduped per IP/day via directory_seen TTL); shown in Your ads
- Emails: approve/reject/expiry (cron directory-reminders 10:00 NY, 3 days before end, once per term)
- Tested iteration_22 (16/16 backend)

## 2026-12-20 Directory: required country, multi-country, monthly report, sponsor proof
- Home country must be GM roster name or "Other (outside Global Markets)"; serves[] up to 15 (PUT /api/directory/mine/{id}/countries)
- Monthly report cron directory-monthly (1st, 09:00 NY) using monthly.<YYYY-MM> counters
- Episodes store sponsor_id when script contains the sponsor read; /directory/mine returns mentions with audio
- Tested iteration_23 (17/17 new + 35 regression). Not yet redeployed.

## 2026-12-20 Region packs, quote requests, Most contacted
- GET /api/directory/regions; serves max 30
- POST /api/directory/{id}/enquiry -> db.directory_leads + email to firm (reply_to enquirer)
- most_contacted = top 3 by last month clicks+leads
- Tested iteration_24

## 2026-12-20 Quote auto-reply, lead routing, regional banners, upgrade prompt
- Enquirer gets confirmation copy; PUT /api/directory/mine/{id}/leads (private lead_email, hidden publicly)
- CountrySponsors: premier banners on top of GM country pages they serve
- upgrade_hint (plan listing, >=50 views, <2% contact rate) -> POST /api/directory/upgrade/{id} ($499, plan->featured, +30 days)
- Self-tested (curl + screenshots). Not yet redeployed.

## 2026-12-21 Socials
- SocialLinks (footer, Network menu, mobile menu, email footer), JSON-LD sameAs
- Episode share: X intent via, Instagram share, story card PNG GET /api/public/episodes/{id}/story.png
- GET /api/public/youtube/latest (RSS) homepage section
- social.py: X OAuth2 PKCE (X_CLIENT_ID/X_CLIENT_SECRET), auto-post on briefing/weekly wrap publish, /x/post/{id}, one-tap intent fallback; follower counter (admin X/IG, YouTube auto via OAuth)

## 2026-12-21 Social automation v2
- X: clip attached (ffmpeg 720x1280, v2 chunked upload, scope media; reconnect needed for old tokens); auto_post runs after clip generation
- Instagram: INSTAGRAM_ACCESS_TOKEN (Instagram Login long-lived), story card JPEG posted as STORIES, follower count auto, weekly token refresh
- Weekly social recap cron social-weekly Mon 9am NY -> ADMIN_EMAILS; story downloads tracked in social_stats; follower_history snapshots
- Milestones (1k..10M) -> homepage MilestoneBanner 7 days + one-line thanks in 8:30 briefing

## 2026-12-21 AI Buyer Finder
- backend/buyer_finder (core/sources/service), page /services/buyer-finder (admin), skill package /app/skills/ai-buyer-finder (SKILL.md, CLI, docs), cron buyer-finder hourly
- Working sources: web (Claude search + live URL check), TED, Contracts Finder; need creds: SAM_GOV_API_KEY, Reddit (+approval), X connect, YouTube connect/API key

## 2026-12-21 Buyers pipeline + reply tracking
- Deal Room Buyers tab (admin): POST/DELETE /api/buyer-finder/leads/{id}/deal-room, GET /api/buyer-finder/deal-room (stages new..lost, totals, follow_up_due, unread_replies)
- Gmail connected (GMAIL_CONNECTION_ID); buyer_finder/mailbox.py matches replies by lead contact_email, AI summary, auto-moves new/contacted -> replied (not for automated senders); per-provider cursors; synced hourly via cron/buyer-finder and "Check replies now"
- Outlook supported in code (OUTLOOK_CONNECTION_ID) but user skipped connecting
- Tested iteration_26

## 2026-12-22
- Gmail drafts: approving outreach for a lead with email saves/updates a Gmail draft (POST /api/buyer-finder/leads/{id}/gmail-draft)
- Buyers board drag-and-drop between stages
- Socials: LinkedIn + Reddit added (footer, menu, email footer, JSON-LD)
- Google Calendar meeting booking pending (calendar connect card not completed)
- Google Calendar connected (GCAL_CONNECTION_ID); POST/DELETE /api/buyer-finder/leads/{id}/meeting books Meet event on primary calendar, optional invite to lead email; Buyers board "Book meeting"
- Follow-up Gmail drafts auto-created hourly when follow-up date passes (approved outreach, not replied)
- Episode page Share on LinkedIn
- Buyer self-booking: public /book/{token} (GET/POST /api/public/booking/{token}), 30-min slots Mon-Fri 9-5 New York, freeBusy check, Meet invite to buyer; link auto-appended to outreach email+follow-up; Copy booking link
- Morning digest cron buyer-meetings 07:00 NY -> ADMIN_EMAILS (today meetings, request, last reply)

## 2026-12-24
- Booking settings (hours/length/tz/days/holidays) + US federal holiday blocking + admin booking alert emails
- /services/all catalog picker (catalog.py) with per-service quote enquiries
- WST Institute (institute.py, institute_content.py): 26-course catalog, launch plan, Stripe per-course checkout (kind wsti_course), draft/approve lessons, quizzes, AI builder FULL/COURSE/MODULE, 24/7 AI Professor; SIE-M1-L1 seeded as draft
- WST Live /live (live.py): shared-clock 24/7 channel of published episodes; YouTube Live relay via ffmpeg RTMP needs YOUTUBE_STREAM_KEY (not set)
- Tested iteration_27; fixed midnight booking 500, unpublish status text, professor lesson/course check

## 2026-12-24
- WST Live chat beside the 24/7 broadcast (/live): public read, signed-in post (3s throttle, 300 chars), admin delete, "WST" host tag. Routes: GET /api/public/live/chat, POST /api/live/chat, DELETE /api/live/chat/{id}.
- WSTI admin "Build Phase N courses" button (POST /api/institute/admin/build-phase/{phase}) runs FULL AI builder for each course in that phase; seeded SIE lesson protected from overwrite. Builder verified in preview on WSTI-PT (25-lesson syllabus + draft lesson).
- YouTube relay: saved YOUTUBE_STREAM_KEY was a channel URL (rejected by YouTube); start now blocks link-like values. Real stream key still needed (user skipped).
- HubSpot connection skipped again; won-buyer CRM sync pending.
- 2026-12-24: WSTI review queue (/institute/review, bulk approve drafts only), Notify me per course, admin "Publish course & email members" (one-time launch email to all accounts + notify list, opt-outs excluded, HMAC unsubscribe link), live chat shout-outs (admin megaphone pick; else AI picks best question from last 24h; 08:30 briefing answers and marks "Read on air"). Tested iteration_28 (18/18 backend).
- 2026-12-24: Enroll hidden until course published (checkout also blocked server-side); Notify me shown instead. Admin waitlist counts on catalog cards + course admin panel. Live chat pins last 3 answered-on-air questions with episode link (GET /api/public/live/shoutouts).
- 2026-12-24: Waitlist launch offer: $50 off for 48h after publish for signed-in users whose email is on the course notify list (auto-applied at checkout, shown on course page, mentioned in launch email). Unsubscribe now GET confirm page + POST action. Weekly Wrap answers best live-chat question of the week (admin picks first).
- 2026-12-24: WSTI certificates (pass all approved lesson quizzes at 80%+, enrolled only; /certificate/:id printable + public verify), live question archive pages (/live/question/:msgId, pins link there), waitlist offer countdown banner. Tested iteration_29 (13/13).
- 2026-12-24: Security fixes: cross-site write blocking middleware (Origin check), Stripe webhook fail-closed, AI Professor daily caps (5 preview / 60 enrolled), chat shout-outs only admin-approved (AI suggests via live.suggest_pick after 08:30 briefing or POST /api/live/chat/suggest). Quiz: full submission required, retakes within 10 min don't count. Waitlist: signed-out sign-ups confirm via emailed link (GET confirm page + POST). Weekly WSTI leaderboard (/api/public/institute/leaderboard). Tested iteration_30 (19/19).
- 2026-12-26: AUTH SWITCHED to Emergent-managed Clerk (email + password only), on-site /sign-in and /sign-up (no Emergent redirect). backend/clerk_auth.py; server.get_current_user verifies Clerk JWT (Bearer or __session), maps to users by clerk_id, else links existing user by verified email, else creates user. Frontend: ClerkAuthProvider (dark theme), window.fetch patch adds Bearer token to API calls, ProtectedRoute -> /sign-in?next=. Old Emergent session flow removed. Tested iteration_31.
- 2026-12-26: Google Drive (GDRIVE_CONNECTION_ID): drive_archive.py saves every daily briefing script as a Google Doc in "Wall Street Terminal — Daily Episode Scripts"; admin card on /publishing (open folder, save past 30).
- PENDING: default link preview (og:image + description "Wall Street Terminal combines financial market intelligence, AI-powered media, and business matchmaking.") waiting for user's image upload. Not yet published (auth switch).
- 2026-12-26: Drive archive extended to Friday Weekly Wrap + daily crypto briefing (server.py weekly wrap insert, crypto.py insert), backfill covers all three kinds. Google Sheets team tracker skipped by user (not connected). Link preview image still not uploaded.
- 2026-12-26: Google Sheets team tracker (GSHEETS_CONNECTION_ID, team_sheet.py): spreadsheet "Wall Street Terminal — Team Tracker" auto-created with tabs New members (new accounts + paid memberships), Spotlight sales, Quote requests (All Services, AI Agency, Commodity RFQ). Rows appended in background; admin "Open team sheet" on /publishing. Production creates its own sheet on first event.
- 2026-12-26: Team sheet: "Course sales" tab (row on each paid WSTI course, incl. waitlist-offer flag) and "Weekly summary" tab (cron team-sheet-weekly Mon 08:00 ET -> POST /api/cron/team-sheet-weekly, idempotent per week via automation_runs). Missing tabs auto-added to existing sheet. payment_transactions now store paid_at.
