# Design and build steps

This is the plan the project follows. The design is frozen once step 0.4 is done. After that,
the data, the tools and the design do not change. New ideas go in
[improvements.md](improvements.md) and wait until stage 7 is finished.

## What the project answers

For a fashion retailer, from what customers do:

1. Who is likely to buy more?
2. What should we show them?
3. Who really needs a discount?

The aim is more sales without wasted discounts. The work is analyst-first: SQL on real data,
money numbers, a real test read-out, a dashboard and one AI feature. Models stay simple and
proven.

## Decisions made

| Topic | Decision |
| --- | --- |
| Data | H&M purchases, plus a real random coupon test from Meituan for the discount question. Real data only. |
| Target | More purchases. Returns are accepted. |
| Warehouse | Google BigQuery. |
| Deliverables | Dashboard, weekly brief, ask-the-data assistant, customer look-up app, written case study. |
| Order | The three answers first, then the things people can open. |
| Step size | Small steps. Work stops after each numbered step. |
| AI model | Chosen at step 6.3 by a test. The model is one setting, so this choice does not change the system. |
| Cost | Free where possible. Any paid part gets a stated cap first. |

## System design

```
 Kaggle: H&M files                  Google Drive: coupon test files
        │                                      │
        ▼                                      ▼
 ┌──────────────────── GitHub Actions (runs every job) ────────────────────┐
 │  1 Load job ──► 2 SQL build (dbt) ──► 3 Model jobs ──► 4 Weekly brief    │
 └───────┬──────────────┬──────────────────┬─────────────────┬─────────────┘
         ▼              ▼                  ▼                 ▼
 ┌──────────────────────── BigQuery (the one database) ────────────────────┐
 │   raw ──► staging ──► marts ──► ml (scores, picks) ──► reporting         │
 └──────────────────────────────────────┬──────────────────────────────────┘
                                        ▼ read-only
                          5 Streamlit app (public link)
            dashboard · customer look-up · ask the data · weekly briefs
```

### Parts and their one job

| Part | Job | Runs on | Writes to |
| --- | --- | --- | --- |
| 1 Load job | Brings the raw H&M files into the warehouse and counts them. | GitHub Actions, on demand | `raw`, `raw_sample` |
| 2 SQL build (dbt) | Builds clean tables and checks them. | GitHub Actions, on every change | `staging`, `marts`, `reporting` |
| 3a Likely-buyer job | Scores each customer's chance to buy next week. | GitHub Actions | `ml.propensity_scores` |
| 3b Discount job | Reads the coupon test and builds the targeting rule. | GitHub Actions | `reporting.discount_*` |
| 3c What-to-show job | Picks 12 products per customer. | GitHub Actions | `ml.recommendations` |
| 3d Replay runner | Moves the "current week" forward and runs 3a and 3c for it. | GitHub Actions, weekly | `ops.replay_state`, `ml.evaluation_weekly` |
| 4 Weekly brief | Code computes the numbers, the model writes the text, code checks the text. | GitHub Actions, weekly | `briefs/` in the repository |
| 5 App | Shows everything. Includes the ask-the-data assistant. | Streamlit Community Cloud | Nothing |

The load job was first planned to run every month as well. That was for BigQuery without a card,
where tables delete themselves after 60 days. With billing switched on the tables stay, so the
job runs only when it is started. [raw_data.md](raw_data.md) explains the job and holds the row
counts.

### Warehouse layout

- `raw`: purchases, customers and products as delivered.
- `raw_sample`: the same three tables for about one customer in ten. The checks on every change
  use it. No result comes from it.
- `staging`: cleaned copies with proper types and short keys.
- `marts`: `fct_purchases`, `dim_customers`, `dim_articles`, `fct_customer_week`,
  `features_customer_week`, `labels_customer_week`.
- `ml`: `propensity_scores`, `recommendations`, `evaluation_weekly`.
- `reporting`: small tables behind the app and the brief, such as `kpi_weekly`,
  `propensity_lift`, `discount_readout`, `discount_policy`, `recommender_quality`,
  `customer_examples`.
- `ops`: `replay_state`, `run_log`.

### Fixed design rules

1. One database. Every project table lives in BigQuery. The app and the brief read only
   `reporting` and `ml`.
2. SQL lives in dbt files. Nobody edits warehouse tables by hand.
3. Time discipline. Every model input is computed as of a cut-off date and uses nothing after
   it. Models are judged on later weeks.
4. Replay. The last 12 weeks of the data are treated as live weeks. The weekly job moves forward
   one week of history per real week and starts over when the data ends.
5. The coupon test is another company's data. It is kept apart from H&M customers and is
   presented as proof of the method.
6. Public and private. The repository holds no raw data and no keys. The look-up page shows a
   fixed sample of example customers.
7. Spending limits. Every warehouse query has a size limit and the project has a daily limit.
   The app caches results.
8. One command rebuilds everything from the raw files.

### Technologies

| Job | Tool | Cost |
| --- | --- | --- |
| Code home | Public GitHub repository | $0 |
| Warehouse | Google BigQuery, free tier | $0 |
| SQL tables and data checks | dbt Core with the BigQuery adapter | $0 |
| Models | Python 3.12: scikit-learn, LightGBM; two-model and X-learner uplift | $0 |
| App | Streamlit on Streamlit Community Cloud | $0 |
| Checks and weekly run | GitHub Actions | $0 |
| AI features | A hosted model behind one setting (address, model name, key) | Cap set first |

- **Keys.** GitHub Actions secrets hold the Kaggle token and a Google service-account key.
  Streamlit secrets hold a second, read-only Google key. The model key is added at step 6.3. No
  key is stored in the repository or typed in chat. [setup.md](setup.md) says where each key
  is stored, how billing is set up and how to check that it all works.
- **Test bench.** While building, the same SQL is first run on a temporary copy of the raw files
  with DuckDB. This is a test bench, not part of the system. BigQuery's result is the reference.
- **How each step is delivered.** Each step is pushed straight to the `main` branch once the
  checks pass, and the owner gets a plain summary of what changed. The owner asked for this in
  place of pull requests to approve.
- **Checks on every change.** Code style, unit tests and a check that the SQL project is valid.
  From step 0.3 on, also a dbt build with tests on a 10% sample in BigQuery (`raw_sample`). The
  full tables are built only after that passes.

## Before building: stage 0 is the gate

Nothing in stages 1 to 7 starts until every line here is done.

| # | What | Who |
| --- | --- | --- |
| A | GitHub connected. Public repository created. | Owner |
| B | Kaggle account. H&M competition rules accepted on Kaggle. API token created. | Owner |
| C | Google account with a Google Cloud project that has billing switched on. | Owner, with click-by-click steps |
| D | Two secrets saved on GitHub: the Kaggle token and the Google key. | Owner |
| E | The build environment can reach Kaggle and Google Drive. | Owner approves, Claude sets up |
| F | Facts confirmed: H&M's rules text; the coupon test's terms and which group got no coupon; BigQuery's limits without a card; GitHub and Streamlit limits. | Claude, owner opens the Kaggle rules page |
| G | Raw data loaded. Row counts equal the published figures (31,788,324 purchases). | Claude |
| H | `docs/decisions.md` written. Design frozen. | Claude |

Pre-agreed switches, possible only at line F:

- H&M's rules do not allow this use: the main data becomes dunnhumby "The Complete Journey".
  Same design, smaller data.
- The coupon test cannot be used: the Hillstrom e-mail test replaces it.
- BigQuery without a card is too limited: the owner decides whether to add a card and stay
  inside the free allowance. This switch was used. Without a card, BigQuery stores 10 GiB in
  total, ever, and deletes tables after 60 days. On 24 Dec 2026 the owner decided to add a
  card. BigQuery stays the warehouse, and [setup.md](setup.md) lists the limits that keep the
  bill at $0.

## Build steps

**Stage 0. Setup (the gate)**

- 0.1 Repository and skeleton: folder structure, `CLAUDE.md`, the two skills, the checks.
- 0.2 Accounts and keys (lines B to E above).
- 0.3 Raw data loaded into BigQuery and counted.
- 0.4 Facts confirmed, data card written, design frozen.

**Stage 1. Data foundation and first findings**

- 1.1 Clean tables for customers, products, purchases and customer-weeks, with tests (unique
  keys, no orphan rows, totals equal the raw data).
- 1.2 Ten business questions answered in SQL (sales by week, repeat rate, channel mix), with a
  findings page.
- 1.3 Markdown check: can a markdown be read from the price column?

**Stage 2. Who is likely to buy**

- 2.1 Target and features. Target: buys in the next 7 days. Features use only data from before
  each cut-off date.
- 2.2 A simple rule as baseline against a LightGBM model, judged on later weeks never used in
  training.
- 2.3 Week-by-week replay, with a read-out in business terms, such as the share of next week's
  buyers found in the top 10%.

**Stage 3. Who really needs a discount**

- 3.1 Test read-out on the coupon test: conversion by coupon group with confidence intervals.
- 3.2 Uplift model, then a targeting rule against "a coupon for everyone" on held-out test data:
  conversions kept, coupons saved.
- 3.3 Markdown habit per H&M customer (only if step 1.3 passed) and a one-page design of the
  test a retailer should run.

**Stage 4. What to show**

- 4.1 Baselines: best-sellers and buy again.
- 4.2 Bought-together and a ranker, built in the six-stage shape from the
  `recsys-pipeline-architect` skill. Twelve items per customer.
- 4.3 Judged on later weeks against the baselines, with example customers.

**Stage 5. Things people can open**

- 5.1 Overview dashboard page in the Streamlit app.
- 5.2 Customer look-up page.
- 5.3 Deployment. The owner clicks deploy.

**Stage 6. Automation and AI**

- 6.1 Weekly job on GitHub: process the next week of history and refresh the tables.
- 6.2 Weekly brief.
- 6.3 Ask-the-data assistant: question, then SQL, then safety checks (read-only, `reporting`
  tables only, size limit), then the answer with the SQL shown. Model chosen here by a test on
  questions with known answers.

**Stage 7. Case study**

- 7.1 README case study with real results.
- 7.2 Material for presenting the project. It is kept outside this repository.

## How results are verified

- Row counts and totals in BigQuery equal the raw files. dbt tests pass on every change.
- A test fails the build if any feature uses data from after its cut-off date.
- Every model is judged on later weeks it never saw and is compared with a simple baseline. A
  model that does not beat the baseline is reported as such.
- Uplift results come from held-out random-test data. Coupon groups are checked for balance
  first.
- The app is opened in a clean browser by an automated test, with screenshots. Numbers on screen
  equal the warehouse.
- Every number in a weekly brief is checked by code against the data. If the check fails, the
  brief is published with numbers only.
- The assistant is scored on a question set with known answers.
- A fresh clone rebuilds the results with one documented command.
