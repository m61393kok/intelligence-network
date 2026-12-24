"""WSTI seed content: course map and the first SIE lesson (Draft — not yet approved for publication)."""

CHECKED = "2026-12-22"
SRC = {
    "finra_quals": {"url": "https://www.finra.org/registration-exams-ce/qualification-exams", "title": "FINRA — Qualification Exams"},
    "finra_sie": {"url": "https://www.finra.org/registration-exams-ce/qualification-exams/securities-industry-essentials-exam", "title": "FINRA — Securities Industry Essentials (SIE) Exam"},
    "msrb": {"url": "https://www.msrb.org/", "title": "MSRB — Municipal Securities Rulemaking Board"},
    "nasaa": {"url": "https://www.nasaa.org/exams/general-exam-information/", "title": "NASAA — General Exam Information"},
    "nfa": {"url": "https://www.nfa.futures.org/faqs/registrants-membership-app/futures-forex-proficiency-examinations.html", "title": "NFA — Futures & Forex Proficiency Examinations"},
    "cfa": {"url": "https://www.cfainstitute.org/programs/cfa-program/curriculum", "title": "CFA Institute — CFA Program Curriculum"},
    "cfp": {"url": "https://www.cfp.net/certification-process/exam-requirement/about-the-cfp-exam/what-youll-be-tested-on", "title": "CFP Board — What You'll Be Tested On"},
}
NV = "Needs verification against the official source before publication."

ROUTES = {
    "brokerage": "Brokerage", "advisory": "Advisory & planning", "research": "Research", "banking": "Investment banking",
    "municipal": "Municipal finance", "trading": "Trading", "operations": "Operations", "supervision": "Supervision & compliance",
}


def _c(cid, code, title, group, routes, learner, role, prep, reqs, workload, outcomes, final, price, src, phase, summary, org=None):
    return {"course_id": cid, "code": code, "title": title, "group": group, "routes": routes, "target_learner": learner, "job_role": role,
            "recommended_prep": prep, "official_requirements": reqs, "workload": workload, "outcomes": outcomes, "final_assessment": final,
            "price_usd": price, "sources": [{**SRC[s], "checked": CHECKED} for s in src], "launch_phase": phase, "summary": summary, "organization": org}


A, B, C = "Securities & futures exam preparation", "Independent credential exam preparation", "Professional skills & career development"
EXAM_FINAL = "Diagnostic, module quizzes, cumulative reviews and two non-overlapping WSTI mock exams aligned to the verified outline"
SERIES = 299.99

COURSES = [
    _c("WSTI-SIE", "SIE", "Securities Industry Essentials (SIE)", A, ["brokerage", "advisory", "research", "banking", "trading", "operations"],
       "Students and career changers entering the securities industry", "Entry point for most FINRA representative roles", "None",
       "FINRA exam; open to anyone 18 or older, no firm sponsorship required. 75 scored multiple-choice questions, 1 hour 45 minutes, passing score 70 "
       "(checked 2026-12-22; FINRA lists a content outline effective January 19, 2027 — confirm the version for your test date). Passing the SIE alone does "
       "not qualify you to register; you also need a representative-level exam and an association with a FINRA member firm.",
       "WSTI estimate: 40–60 hours over 4–6 weeks", ["Explain how capital markets, products and trading work at an entry level", "Apply customer-account and prohibited-activity rules to short scenarios",
       "Identify the regulators and the basic regulatory framework"], EXAM_FINAL, 299.99, ["finra_sie", "finra_quals"], 1,
       "Learn the language of the securities industry: markets, products, trading, accounts and regulation.", "FINRA"),
    _c("WSTI-S7", "Series 7", "Series 7 — General Securities Representative", A, ["brokerage", "trading"], "SIE candidates with a sponsoring firm",
       "General securities registered representative", "WSTI-SIE", f"FINRA representative exam; firm sponsorship and the SIE as a co-requisite. {NV}",
       "WSTI estimate: 80–120 hours over 8–12 weeks", ["Recommend suitable products across equities, debt, options and packaged products", "Process accounts and orders correctly"],
       EXAM_FINAL, 499.99, ["finra_quals"], 1, "Prepare for the general securities representative exam with scenario-based practice.", "FINRA"),
    _c("WSTI-S63", "Series 63", "Series 63 — Uniform Securities Agent State Law", A, ["brokerage"], "Representatives registering with states",
       "State-registered securities agent", "WSTI-SIE", f"NASAA exam administered by FINRA; sponsorship rules and timing vary. {NV}", "WSTI estimate: 15–25 hours",
       ["Apply the Uniform Securities Act to agent conduct scenarios"], EXAM_FINAL, SERIES, ["nasaa"], 1, "State securities law for agents, taught through realistic cases.", "NASAA"),
    _c("WSTI-S6", "Series 6", "Series 6 — Investment Company & Variable Contracts Products", A, ["brokerage", "advisory"], "Representatives selling packaged products",
       "Investment company / variable contracts representative", "WSTI-SIE", f"FINRA representative exam; firm sponsorship and the SIE as a co-requisite. {NV}", "WSTI estimate: 40–60 hours",
       ["Explain mutual funds, variable annuities and related customer obligations"], EXAM_FINAL, SERIES, ["finra_quals"], 2, "Mutual funds, variable products and the rules that govern selling them.", "FINRA"),
    _c("WSTI-S65", "Series 65", "Series 65 — Uniform Investment Adviser Law", A, ["advisory"], "Aspiring investment adviser representatives", "Investment adviser representative",
       "Basic finance knowledge", f"NASAA exam administered by FINRA. {NV}", "WSTI estimate: 60–90 hours", ["Apply adviser law, ethics and portfolio concepts to client cases"],
       EXAM_FINAL, SERIES, ["nasaa"], 2, "Investment adviser law, ethics and client strategy.", "NASAA"),
    _c("WSTI-S66", "Series 66", "Series 66 — Uniform Combined State Law", A, ["advisory", "brokerage"], "Series 7 candidates who also want adviser registration",
       "Combined agent and adviser representative", "WSTI-S7", f"NASAA exam administered by FINRA; registration generally also requires the Series 7. {NV}", "WSTI estimate: 40–60 hours",
       ["Apply combined agent and adviser state-law rules"], EXAM_FINAL, SERIES, ["nasaa"], 2, "State law for professionals who act as both agent and adviser.", "NASAA"),
    _c("WSTI-S3", "Series 3", "Series 3 — National Commodities Futures", A, ["trading"], "Futures and commodities professionals", "Futures associated person",
       "Basic markets knowledge", f"NFA proficiency requirement; exam administered by FINRA. {NV}", "WSTI estimate: 50–80 hours", ["Price, hedge and margin futures and options on futures"],
       EXAM_FINAL, SERIES, ["nfa"], 2, "Futures, options on futures, hedging and the rules of the futures industry.", "NFA"),
    _c("WSTI-S57", "Series 57", "Series 57 — Securities Trader", A, ["trading"], "Trainee equity traders", "Securities trader representative", "WSTI-SIE",
       f"FINRA representative exam; firm sponsorship and the SIE as a co-requisite. {NV}", "WSTI estimate: 40–60 hours", ["Apply trading rules, order handling and market structure"],
       EXAM_FINAL, SERIES, ["finra_quals"], 2, "Market structure, order handling and trading rules.", "FINRA"),
    _c("WSTI-S79", "Series 79", "Series 79 — Investment Banking Representative", A, ["banking"], "Investment banking analysts", "Investment banking representative", "WSTI-SIE",
       f"FINRA representative exam; firm sponsorship and the SIE as a co-requisite. {NV}", "WSTI estimate: 60–90 hours", ["Analyse offerings, M&A and valuation under the rules"],
       EXAM_FINAL, SERIES, ["finra_quals"], 3, "Offerings, M&A, valuation and the rules of investment banking.", "FINRA"),
    _c("WSTI-S82", "Series 82", "Series 82 — Private Securities Offerings", A, ["banking"], "Private placement representatives", "Private securities offerings representative", "WSTI-SIE",
       f"FINRA representative exam; firm sponsorship and the SIE as a co-requisite. {NV}", "WSTI estimate: 30–45 hours", ["Apply private placement exemptions and sales rules"],
       EXAM_FINAL, SERIES, ["finra_quals"], 3, "Private placements, exemptions and offering documents.", "FINRA"),
    _c("WSTI-S86", "Series 86", "Series 86 — Research Analyst: Analysis", A, ["research"], "Equity research associates", "Research analyst", "WSTI-SIE",
       f"FINRA exam; firm sponsorship; usually taken with the Series 87. {NV}", "WSTI estimate: 60–90 hours", ["Analyse financial statements and value companies"],
       EXAM_FINAL, SERIES, ["finra_quals"], 3, "Financial statement analysis and valuation for research analysts.", "FINRA"),
    _c("WSTI-S87", "Series 87", "Series 87 — Research Analyst: Regulatory Administration", A, ["research"], "Equity research associates", "Research analyst", "WSTI-SIE",
       f"FINRA exam; firm sponsorship; usually taken with the Series 86. {NV}", "WSTI estimate: 20–30 hours", ["Apply research analyst conduct and disclosure rules"],
       EXAM_FINAL, SERIES, ["finra_quals"], 3, "Rules, disclosures and conflicts for research analysts.", "FINRA"),
    _c("WSTI-S99", "Series 99", "Series 99 — Operations Professional", A, ["operations"], "Operations staff at broker-dealers", "Operations professional", "WSTI-SIE",
       f"FINRA representative exam; firm sponsorship and the SIE as a co-requisite. {NV}", "WSTI estimate: 30–45 hours", ["Explain clearing, settlement, books and records"],
       EXAM_FINAL, SERIES, ["finra_quals"], 3, "Clearing, settlement, custody and books-and-records for operations teams.", "FINRA"),
    _c("WSTI-S52", "Series 52", "Series 52 — Municipal Securities Representative", A, ["municipal"], "Municipal securities sales and underwriting staff",
       "Municipal securities representative", "WSTI-SIE", f"MSRB exam administered by FINRA; firm sponsorship. {NV}", "WSTI estimate: 50–70 hours",
       ["Explain municipal securities, underwriting and MSRB rules"], EXAM_FINAL, SERIES, ["msrb"], 3, "Municipal bonds, underwriting and MSRB rules.", "MSRB"),
    _c("WSTI-S50", "Series 50", "Series 50 — Municipal Advisor Representative", A, ["municipal"], "Municipal advisory staff", "Municipal advisor representative",
       "Basic fixed-income knowledge", f"MSRB exam administered by FINRA. {NV}", "WSTI estimate: 50–70 hours", ["Apply municipal advisor duties and rules to engagements"],
       EXAM_FINAL, SERIES, ["msrb"], 3, "Duties and rules for municipal advisors.", "MSRB"),
    _c("WSTI-S24", "Series 24", "Series 24 — General Securities Principal", A, ["supervision"], "Registered representatives moving into supervision",
       "General securities principal", "WSTI-S7", f"FINRA principal exam; firm sponsorship and a qualifying representative registration as a prerequisite. {NV}",
       "WSTI estimate: 60–90 hours", ["Design supervisory procedures and escalate issues"], EXAM_FINAL, SERIES, ["finra_quals"], 3, "Supervision of a broker-dealer's people, accounts and communications.", "FINRA"),
    _c("WSTI-S27", "Series 27", "Series 27 — Financial & Operations Principal", A, ["operations", "supervision"], "Finance and operations managers at broker-dealers",
       "Financial and operations principal", "Accounting fundamentals", f"FINRA principal exam; firm sponsorship. {NV}", "WSTI estimate: 60–90 hours",
       ["Compute net capital and reserve requirements", "Prepare regulatory financial reports"], EXAM_FINAL, SERIES, ["finra_quals"], 3, "Net capital, customer protection and financial reporting.", "FINRA"),
    _c("WSTI-CFA1", "CFA Level I", "CFA Program — Level I", B, ["research", "advisory", "banking"], "Graduates and early-career investment professionals",
       "Analyst, portfolio and research roles", "Quantitative basics", f"CFA Institute program; enrollment, eligibility and exam windows set by CFA Institute. {NV}",
       "WSTI estimate: 250–300 hours", ["Apply investment tools, asset valuation and ethics at Level I depth"], EXAM_FINAL, 599.99, ["cfa"], 2,
       "Structured review for CFA Level I with original practice and mock exams.", "CFA Institute"),
    _c("WSTI-CFA2", "CFA Level II", "CFA Program — Level II", B, ["research", "advisory"], "Level I passers", "Analyst and portfolio roles", "WSTI-CFA1",
       f"CFA Institute program. {NV}", "WSTI estimate: 300+ hours", ["Apply valuation and analysis in item-set cases"], EXAM_FINAL, None, ["cfa"], 3,
       "Item-set practice and valuation depth for Level II.", "CFA Institute"),
    _c("WSTI-CFA3", "CFA Level III", "CFA Program — Level III (with applicable pathway)", B, ["advisory"], "Level II passers", "Portfolio management and wealth roles", "WSTI-CFA2",
       f"CFA Institute program, including the Level III pathway options. {NV}", "WSTI estimate: 300+ hours", ["Construct and defend portfolio solutions"], EXAM_FINAL, None, ["cfa"], 3,
       "Portfolio management and pathway-specific review for Level III.", "CFA Institute"),
    _c("WSTI-CFP", "CFP exam", "CFP Certification Exam Review", B, ["advisory"], "Candidates who have completed or are completing CFP Board education",
       "Financial planner", "Formal education requirement", "CFP Board certification also requires education, experience and ethics; this course is exam review only and is not "
       f"a CFP Board-registered education program. {NV}", "WSTI estimate: 150–250 hours", ["Integrate planning domains in client cases"], EXAM_FINAL, None, ["cfp"], 3,
       "Integrated financial planning cases for the CFP exam.", "CFP Board"),
]
SKILLS = [
    ("WSTI-FM", "Financial Modeling", ["banking", "research"], "Build and audit a linked three-statement model", 1),
    ("WSTI-IB", "Investment Banking", ["banking"], "Prepare a valuation, transaction summary and pitch", 2),
    ("WSTI-AM", "Asset Management", ["advisory", "research"], "Develop an investment policy statement and defend a portfolio allocation", 2),
    ("WSTI-CMP", "Compliance", ["supervision"], "Review a simulated case, document issues and recommend escalation", 3),
    ("WSTI-PT", "Professional Trading", ["trading"], "Trade with simulated orders, risk limits and a trade journal — no real money", 2),
]
for cid, title, routes, task, phase in SKILLS:
    COURSES.append(_c(cid, title, f"{title} (Skills)", C, routes, "Students and analysts building practical skills", f"Entry-level {title.lower()} roles", "Spreadsheet basics",
                      "No licensing exam; this is a practical skills course.", "WSTI estimate: 30–50 hours", [task], "Beginner project and advanced project graded with a rubric",
                      399.99, [], phase, f"{task}. Beginner and advanced projects with rubrics and sample solutions."))

LAUNCH_PLAN = [
    {"phase": 1, "label": "Phase 1 — Foundations", "why": "The SIE opens almost every FINRA route and has no sponsorship requirement, so it reaches the widest audience. "
     "Series 7 and Series 63 are the most common next steps, and Financial Modeling serves learners who are not yet sponsored."},
    {"phase": 2, "label": "Phase 2 — Advisory, futures and credentials", "why": "Adds the adviser route (65/66), packaged products (6), futures (3), trading (57), "
     "CFA Level I and the most-requested skills courses once Phase 1 assessment quality is proven."},
    {"phase": 3, "label": "Phase 3 — Specialist and supervisory", "why": "Banking, research, municipal, operations and principal exams have smaller audiences and need "
     "specialist subject-matter reviewers before launch."},
]
PROPOSED = ["Series 62/Series 22 style limited-representative routes are not in the WSTI catalog — proposed addition only if demand appears.",
            "Series 4 (registered options principal) and Series 9/10 (general securities sales supervisor) would complete the supervision route — proposed additions."]

HOMEPAGE_INTRO = ("Wall Street Terminal Institute teaches the knowledge and the judgment behind a finance career. Every lesson starts with a realistic situation, "
                  "shows the working step by step and asks you to explain your decision — the way the job does. Prepare for securities and credential exams, "
                  "or build practical skills in modeling, banking, asset management, compliance and trading. WSTI is an independent education provider: our "
                  "courses do not confer a license, designation or job, and practice scores do not predict official results.")

SIE_MODULES = [
    {"module_id": "SIE-M1", "title": "Knowledge of Capital Markets", "official_topic": "Knowledge of Capital Markets (16%)", "order": 1},
    {"module_id": "SIE-M2", "title": "Understanding Products and Their Risks", "official_topic": "Understanding Products and Their Risks (44%)", "order": 2},
    {"module_id": "SIE-M3", "title": "Trading, Customer Accounts and Prohibited Activities", "official_topic": "Understanding Trading, Customer Accounts and Prohibited Activities (31%)", "order": 3},
    {"module_id": "SIE-M4", "title": "Overview of the Regulatory Framework", "official_topic": "Overview of Regulatory Framework (9%)", "order": 4},
]

SIE_L1_STUDENT = r"""# SIE-M1-L1 · Primary and Secondary Markets: Where the Money Goes

**Estimated time:** 45 minutes (WSTI estimate) · **Module:** SIE-M1 Knowledge of Capital Markets · **Status:** Draft — not yet approved for publication

**Objective.** By the end of this lesson you can tell a primary-market transaction from a secondary-market transaction, say who receives the money in each, and calculate an underwriting spread.

## Opening scenario
Maya works at a brokerage firm. On Monday, a software company called *Northbeam Inc.* (fictional) sells new shares to the public for the first time. On Tuesday, Maya's client Daniel buys 100 Northbeam shares from another investor through an exchange. Daniel asks: *"Did my money go to Northbeam?"* By the end of this lesson you will be able to answer him — and explain why.

## Teaching text

### 1. What a capital market does
A **capital market** is where businesses and governments raise long-term money by selling **securities** — investments such as stocks (ownership) and bonds (loans). Capital markets have two parts that do very different jobs.

### 2. The primary market — new securities, money to the issuer
The **primary market** is where an **issuer** (the company or government creating the security) sells *newly created* securities to investors. The issuer receives the money.
- An **initial public offering (IPO)** is the first time a company sells its stock to the public.
- A **follow-on (secondary) offering** is a later sale of new shares by a company that is already public. *Watch the wording:* a "secondary offering" can still be a primary-market transaction when the company sells newly issued shares.
- Issuers usually hire an **underwriter** — a broker-dealer that helps price the securities and sells them to investors. In a **firm-commitment** underwriting the underwriter buys the whole issue and resells it, taking the risk of unsold shares. In a **best-efforts** underwriting it simply tries its best to sell and does not buy what it cannot sell.
- The **Securities Act of 1933** is the main federal law for new issues. It generally requires registration with the SEC and delivery of a **prospectus** (the disclosure document) unless an exemption applies.

### 3. The secondary market — existing securities, money between investors
The **secondary market** is where investors buy and sell securities that already exist. The issuer is **not** a party to the trade and receives nothing.
- Trades happen on **exchanges** (centralized markets with listing standards) or **over the counter (OTC)**, where dealers trade directly through networks.
- The **Securities Exchange Act of 1934** governs secondary trading. It created the **SEC** (Securities and Exchange Commission) and regulates exchanges, broker-dealers and trading practices.
- Secondary markets matter to issuers anyway: **liquidity** (how easily you can sell) makes investors willing to buy new issues in the first place.

### 4. Brokers and dealers
A firm acts as a **broker** (agent) when it arranges a trade for a customer and charges a **commission**. It acts as a **dealer** (principal) when it buys or sells from its own inventory and earns a **markup** or **markdown**. Most firms can do both, so they are called **broker-dealers** — but in any single trade they act in one capacity.

## Worked example — the underwriting spread
Northbeam's IPO: 10,000,000 new shares at a **public offering price (POP)** of $20.00. The underwriters pay Northbeam $18.60 per share.

| Step | Calculation | Result |
|---|---|---|
| 1. Spread per share | $20.00 − $18.60 | **$1.40** |
| 2. Spread as % of POP | $1.40 ÷ $20.00 × 100 | **7.0%** |
| 3. Money raised by the issuer | 10,000,000 × $18.60 | **$186,000,000** |
| 4. Gross spread to underwriters | 10,000,000 × $1.40 | **$14,000,000** |
| 5. Check | $186,000,000 + $14,000,000 | $200,000,000 = 10,000,000 × $20.00 ✓ |

*Units and rounding:* keep dollars to the cent per share; round percentages to one decimal place.

**Tuesday's trade:** Daniel buys 100 shares at $23.00 from another investor on an exchange. Total = 100 × $23.00 = $2,300 (before any commission). Northbeam receives **$0** — the money goes to the selling investor.

## Common mistake
Thinking that a rising share price on the exchange sends more money to the company. After the IPO, trading prices move between investors only. The issuer benefits indirectly (for example, it may later sell new shares at a higher price in a follow-on offering), but it receives nothing from secondary trades.

## Guided exercise
A city sells $50,000,000 of new bonds through an underwriter at a price of 100 (par). The underwriter pays the city 99.25.
1. Is this a primary- or secondary-market transaction? *Hint: is the security new, and who sells it?*
2. What is the spread in points and in dollars? *Hint: 1 point = 1% of par.*

## Independent task
Write two sentences you could say to Daniel explaining where his $2,300 went and why Northbeam still cares about Tuesday's market price. Then list one fact from this lesson that would change if Northbeam had sold *new* shares on Tuesday.

## Recap
- Primary market: **new** securities, money to the **issuer**; mainly the Securities Act of **1933**.
- Secondary market: **existing** securities, money between **investors**; mainly the Securities Exchange Act of **1934**, which created the SEC.
- Underwriting spread = POP − price paid to the issuer.
- Broker = agent, commission. Dealer = principal, markup/markdown.

## Worksheet
| Transaction | New or existing security? | Who receives the money? | Market | Main federal law |
|---|---|---|---|---|
| Company's first sale of stock to the public | | | | |
| Investor sells shares to another investor on an exchange | | | | |
| Public company sells newly issued shares | | | | |
| Dealer sells a bond from its inventory to a customer | | | | |

## Knowledge check (answer key provided after you submit)
Answer the five questions below, then check your answers.

---

## Video script (≈4 minutes)
**[0:00] Host on camera:** "When you buy a stock, does the company get your money? Usually — no. Let's see why."
**[0:15] Slide 1:** Title card "Primary vs. Secondary Markets."
**[0:25]** "In the primary market, a company or government sells brand-new securities. The money goes to them…" *(continues through sections 2–4, then walks through the worked example table line by line.)*
**[3:30]** "Remember: new securities, money to the issuer. Existing securities, money between investors."

## Slide-by-slide visual directions
1. Title — black background, white type: "Primary vs. Secondary Markets."
2. Two-column diagram: left "Primary — Issuer → Investors (new securities, money to issuer)"; right "Secondary — Investor ↔ Investor (existing securities)".
3. IPO timeline: issuer → underwriter → investors, with "$18.60 to issuer / $1.40 spread / $20.00 POP".
4. Worked-example table (as above), revealed one row at a time.
5. Broker vs. dealer comparison table.
6. Recap — four bullets.

## Transcript
The transcript matches the video script above word for word; it will be published with the final recording.

## Accessible chart description
Slide 2 diagram: two side-by-side boxes. The left box, labelled "Primary market", shows an arrow from "Issuer" to "Investors" carrying "new securities" and an arrow back carrying "cash to issuer". The right box, labelled "Secondary market", shows a two-way arrow between "Investor A" and "Investor B" carrying "existing securities" and "cash"; the issuer is shown outside the box with no arrow.

## Career application
- **Job task:** A client emails: "Why didn't the company get richer when its stock doubled?" Draft a three-sentence reply in plain English.
- **Interview question:** "What is the difference between the primary and secondary markets, and why does an issuer care about the secondary market?"
- **Portfolio artifact:** Your completed worksheet and a one-paragraph client explanation, with any client names removed.
"""

SIE_L1_QUESTIONS = [
    {"id": "SIE-M1-L1-Q1", "objective": "Identify primary-market transactions", "topic": "Primary vs. secondary markets", "difficulty": "easy",
     "question": "A privately owned manufacturer sells shares to the public for the first time. This is best described as:",
     "options": {"A": "A secondary-market transaction on an exchange", "B": "A primary-market transaction (an IPO)", "C": "An over-the-counter dealer trade", "D": "A best-efforts resale by existing shareholders"},
     "answer": "B", "explanation": "The company is selling newly issued shares to the public for the first time, so the money goes to the issuer: a primary-market IPO.",
     "distractors": {"A": "Secondary trades are between investors in existing shares; the issuer receives nothing.", "C": "OTC describes where existing securities trade, not a first-time issuance.",
                     "D": "Best-efforts describes an underwriting commitment, and the sellers here are the company, not existing shareholders."},
     "source": "WSTI lesson SIE-M1-L1 §2; SIE outline section 'Knowledge of Capital Markets' (FINRA, checked 2026-12-22)", "remediation": "Re-read §2 and §3, then redo worksheet rows 1–2."},
    {"id": "SIE-M1-L1-Q2", "objective": "Calculate an underwriting spread", "topic": "Underwriting", "difficulty": "medium",
     "question": "An issuer sells 2,000,000 new shares at a public offering price of $15.00. The underwriter pays the issuer $14.10 per share. What is the total gross spread?",
     "options": {"A": "$900,000", "B": "$1,800,000", "C": "$28,200,000", "D": "$30,000,000"},
     "answer": "B", "explanation": "Spread per share = $15.00 − $14.10 = $0.90. Total = 2,000,000 × $0.90 = $1,800,000.",
     "distractors": {"A": "Uses only 1,000,000 shares or halves the spread.", "C": "This is the money the issuer receives (2,000,000 × $14.10), not the spread.",
                     "D": "This is total proceeds at the public offering price (2,000,000 × $15.00)."},
     "source": "WSTI lesson SIE-M1-L1, worked example", "remediation": "Redo the worked example table steps 1 and 4 with these numbers."},
    {"id": "SIE-M1-L1-Q3", "objective": "Identify who receives money in a secondary trade", "topic": "Secondary market", "difficulty": "easy",
     "question": "An investor buys 500 shares of a listed company from another investor on an exchange. Who receives the investor's payment, ignoring commissions?",
     "options": {"A": "The issuing company", "B": "The underwriter of the company's IPO", "C": "The investor who sold the shares", "D": "The SEC"},
     "answer": "C", "explanation": "In the secondary market the buyer pays the seller. The issuer is not a party to the trade.",
     "distractors": {"A": "The issuer only receives money when it sells new securities in the primary market.", "B": "The underwriter's role ended with the original offering.",
                     "D": "The SEC is a regulator and is not a party to trades."},
     "source": "WSTI lesson SIE-M1-L1 §3", "remediation": "Review the 'Common mistake' section."},
    {"id": "SIE-M1-L1-Q4", "objective": "Match laws to markets", "topic": "Regulatory framework", "difficulty": "medium",
     "question": "Which federal law created the SEC and primarily governs secondary-market trading?",
     "options": {"A": "Securities Act of 1933", "B": "Securities Exchange Act of 1934", "C": "Investment Company Act of 1940", "D": "Trust Indenture Act of 1939"},
     "answer": "B", "explanation": "The Securities Exchange Act of 1934 created the SEC and regulates exchanges, broker-dealers and trading.",
     "distractors": {"A": "The 1933 Act focuses on registering and disclosing new issues in the primary market.", "C": "The 1940 Act regulates investment companies such as mutual funds.",
                     "D": "The 1939 Act deals with indentures for certain debt offerings."},
     "source": "WSTI lesson SIE-M1-L1 §2–3", "remediation": "Review the recap bullets on the 1933 and 1934 Acts."},
    {"id": "SIE-M1-L1-Q5", "objective": "Distinguish broker and dealer capacity", "topic": "Market participants", "difficulty": "medium",
     "question": "A firm sells a customer a corporate bond from the firm's own inventory and adds a markup. In this trade the firm is acting as:",
     "options": {"A": "A broker, because it charged the customer", "B": "An agent, because it represented the customer", "C": "A dealer (principal)", "D": "An underwriter in a best-efforts offering"},
     "answer": "C", "explanation": "Selling from its own inventory with a markup is dealer (principal) capacity.",
     "distractors": {"A": "Brokers act as agents and charge commissions; charging the customer alone does not make the firm a broker.",
                     "B": "An agent arranges a trade with someone else; here the firm itself is the other side.", "D": "The bond is an existing security sold from inventory, not a new issue."},
     "source": "WSTI lesson SIE-M1-L1 §4", "remediation": "Review §4 and complete worksheet row 4."},
]

SIE_L1_INSTRUCTOR = r"""# Instructor guide · SIE-M1-L1 (Draft — not yet approved for publication)

## Guided exercise — answer key
1. **Primary market** — the bonds are newly issued and the city (the issuer) receives the money.
2. Spread = 100 − 99.25 = **0.75 point** = 0.75% of par. In dollars: $50,000,000 × 0.0075 = **$375,000**. The city receives $50,000,000 × 0.9925 = $49,625,000.

## Independent task — model answer
"Your $2,300 went to the investor who sold you the shares — Northbeam isn't part of that trade. Northbeam still cares about the price because a healthy, liquid market makes it easier and cheaper to raise money if it sells new shares later."
If Northbeam had sold *new* shares on Tuesday, the money would have gone to Northbeam and the sale would be a primary-market (follow-on) transaction governed mainly by the Securities Act of 1933.

## Worksheet — answer key
| Transaction | New or existing? | Who receives the money? | Market | Main law |
|---|---|---|---|---|
| First sale of stock to the public | New | Issuer | Primary (IPO) | Securities Act of 1933 |
| Investor sells to investor on an exchange | Existing | Selling investor | Secondary | Securities Exchange Act of 1934 |
| Public company sells newly issued shares | New | Issuer | Primary (follow-on) | Securities Act of 1933 |
| Dealer sells a bond from inventory | Existing | Dealer (principal) | Secondary | Securities Exchange Act of 1934 |

## Interview question — model answer
"The primary market is where issuers sell new securities and receive the proceeds; the secondary market is where investors trade existing securities with each other. Issuers care about the secondary market because liquidity and price discovery there determine how easily, and at what price, they can raise capital in future offerings."

## Review notes
- Accuracy: definitions are standard; outline section and weight checked against FINRA's SIE page on 2026-12-22. FINRA lists an outline effective January 19, 2027 — confirm the section name and weight are unchanged for that version.
- Needs a qualified subject-matter reviewer before publication.
"""

SIE_L1 = {"lesson_id": "SIE-M1-L1", "course_id": "WSTI-SIE", "module_id": "SIE-M1", "order": 1, "title": "Primary and Secondary Markets: Where the Money Goes",
          "est_min": 45, "student_md": SIE_L1_STUDENT, "instructor_md": SIE_L1_INSTRUCTOR, "questions": SIE_L1_QUESTIONS,
          "sources": [{**SRC["finra_sie"], "checked": CHECKED, "section": "Content outline — Knowledge of Capital Markets"}]}
