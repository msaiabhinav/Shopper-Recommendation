# Design and build steps

This is the plan the project follows. **The design was frozen on 25 Dec 2026**, at the end of
step 0.4. Since then the data, the tools and the design do not change. New ideas go in
[improvements.md](improvements.md) and wait until stage 7 is finished.

One point was open at the freeze: the coupon test that the design named cannot be used,
because its authors withdrew public access to it. The owner closed that point on 28 Dec 2026
and chose a voucher test in its place (see below). Where this page said "coupon test", it
now says "voucher test", and each such place is marked.
[decisions.md](decisions.md) records the freeze, every decision with its reason, and the facts
the design rests on. [data_card.md](data_card.md) describes the data.

Six points were changed by the owner after the freeze: three on 26 Dec 2026, one on
27 Dec 2026 and two on 28 Dec 2026. The places they touch are marked on this page.

- **Step 2.2 was widened:** more features first, and then a comparison of many kinds of models
  in place of one LightGBM model. [decisions.md](decisions.md) has the rules under "Step 2.2".
- **The customers come first.** Before the discount question, the project identifies and
  understands the customers: it sorts them into plain groups and describes each group. That
  is the new stage 2B, and stage 3 waits behind it.
- **The dashboard is built in Power BI,** connected to BigQuery. It takes the place of the
  Streamlit app as the thing people open. What that means for the other parts of the app is
  decided with the owner before the dashboard is built (step 5.3).

- **Product suggestions come before the discount question.** On 27 Dec 2026 the owner chose
  what is built after stage 2B: stage 4, what to show each customer. The discount part comes
  later. So stage 4 is built before stage 3. Stage 3 stays as it is designed and waits until
  the owner takes it up.
- **The voucher test takes the place of the coupon test.** On 28 Dec 2026 the owner took up
  the discount part and chose the real test behind it: an online shop, Lazada, once gave
  vouchers to some of its customers by chance and published what happened with a research
  paper in 2022. The project reads those published results and sends nothing to anybody. The
  Hillstrom file, the replacement that this page had named for this case, is not used. The
  steps of stage 3 stay as they are designed.
- **H&M's own customers get a discount score.** On 28 Dec 2026 the owner asked for a yes or a
  no for H&M's own customers, from H&M's own data, with a score next to it, and approved a
  design for it together with the design of the dashboard. Every customer with a score of
  the purchase model gets a discount score from two things: how unlikely they are to buy on
  their own, and how much of what they bought was bought at a reduced price. It takes the
  place of the markdown habit of step 3.3, which could not be built as designed because the
  check of step 1.3 said "no". The score uses the label of that check as an exception that
  the owner allowed. It has a test of its own, and it is built before step 3.2.

[decisions.md](decisions.md) records the second and the third under "During stage 2B", the
fourth under "During stage 4", and the fifth and the sixth under "During stage 3".

On 30 Dec 2026 the owner asked for the rest of the project to be finished without waiting for
a word after every step. Since then three points of this page were decided by Claude, and
the owner can change each. **The AI model of stage 6 runs inside the GitHub job** and is not a
hosted one, so it needs no account and no key. **The ask-the-data assistant is a job on
GitHub** that is started by hand. And **no model learns in the weekly run of step 6.1**: the
run moves the replay by one week, checks the result tables and has a brief written from
figures that exist, which is less than the words of this page. The places are marked on this
page, and [decisions.md](decisions.md) records them under "During stage 6".

## What the project answers

For a fashion retailer, from what customers bought:

1. Who is likely to buy more?
2. What should we show them?
3. Who really needs a discount? The answer is yes or no for each customer, never a percentage.

The aim is more sales without wasted discounts. The work is analyst-first: SQL on real data,
plain business numbers, a real test read-out, a dashboard and one AI feature. Models stay simple
and proven.

The app is written as an internal tool of the retailer's marketing team. It is a personal
project on data that H&M published for a competition. H&M has no part in it.

## Decisions made

| Topic | Decision |
| --- | --- |
| Data | H&M purchases, plus a real random test for the discount question. Real data only. Since 28 Dec 2026, on the owner's word, that test is the voucher test of the online shop Lazada. The frozen design had a coupon test from Meituan here, which can no longer be fetched. |
| Target | More purchases. Returns are accepted. |
| Discount answer | Yes or no for each customer: "give a discount" or "no discount needed". Never a percentage or an amount. Since 28 Dec 2026, on the owner's word, a score from 0 to 100 stands next to the answer for H&M's customers. It says how strongly two known things speak for a yes. It is no percentage of anything, and a person decides on the discount. |
| Who the app is for | The retailer's marketing team, as an internal tool. It is labelled as a personal project. |
| What is public | Results only: charts, scores, summaries and recommended products by name. Never raw data. |
| Warehouse | Google BigQuery, with a payment card and a planned bill of $0. |
| Deliverables | Dashboard, weekly brief, ask-the-data assistant, customer look-up app, written case study. |
| Order | The three answers first, then the things people can open. Since 26 Dec 2026, on the owner's word, the customers are identified and understood (stage 2B) before the discount question. Since 27 Dec 2026, on the owner's word, what to show (stage 4) is built before the discount question (stage 3). The owner took up stage 3 on 28 Dec 2026. Since that day, on the owner's word, H&M's own customers get a discount score (step 3.3, first half), and it is built before step 3.2. |
| Step size | Small steps. Work stops after each numbered step. |
| AI model | Chosen at step 6.3 by a test. The model is one setting, so this choice does not change the system. |
| Cost | Free where possible. Any paid part gets a stated cap first. |

## System design

```
 Kaggle: H&M files                  GitHub: voucher test files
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
                    5 Power BI dashboard, connected to BigQuery
               customer look-up · ask the data · weekly briefs:
             their place is decided before the dashboard is built
```

The last box was "5 Streamlit app (public link)" until 26 Dec 2026, with the dashboard, the
customer look-up, the ask-the-data assistant and the weekly briefs as its pages. The words
at the top right were "Google Drive: coupon test files" until 28 Dec 2026.

### Parts and their one job

| Part | Job | Runs on | Writes to |
| --- | --- | --- | --- |
| 1 Load job | Brings the raw H&M files into the warehouse and counts them. Since 28 Dec 2026 a second load job does the same for the voucher test. | GitHub Actions, on demand | `raw`, `raw_sample`, and `raw_voucher_test` for the voucher test |
| 2 SQL build (dbt) | Builds clean tables and checks them. | GitHub Actions, on every change | `staging`, `marts`, `reporting` |
| 3a Likely-buyer job | Scores each customer's chance to buy next week. | GitHub Actions | `ml.propensity_scores` |
| 3b Discount job | Reads the voucher test and builds the targeting rule. Until 28 Dec 2026 this line named the coupon test. | GitHub Actions | `reporting.discount_*` |
| 3c What-to-show job | Picks 12 products per customer. | GitHub Actions | `ml.recommendations` |
| 3d Replay runner | Moves the "current week" forward and runs 3a and 3c for it. **Decided by Claude on 30 Dec 2026, and the owner can change it:** the weekly run of step 6.1 moves the current week forward and checks the result tables, and it does not run 3a and 3c again. The scores and the lists of every week of the replay exist since steps 2.3, 4.3 and 5.1, and the data is fixed, so a second run would write the same tables. | GitHub Actions, weekly | `ops.replay_state`, `ml.evaluation_weekly`. Since step 6.1 the weekly run writes `ops.replay_state` and `ops.run_log` and nothing else. |
| 4 Weekly brief | Code computes the numbers, the model writes the text, code checks the text. **Decided by Claude on 30 Dec 2026, and the owner can change it:** the text of the model is one opening paragraph. Code writes every figure, table and caution of a brief, and a brief whose paragraph fails the checks appears with numbers only. | GitHub Actions, weekly | `briefs/` in the repository |
| 5 Dashboard | Shows the results. Since 26 Dec 2026 it is a Power BI dashboard, connected to BigQuery. The frozen design had a Streamlit app here, which also held the customer look-up and the ask-the-data assistant. Where those two go is decided before the dashboard is built. **Decided by Claude on 30 Dec 2026, and the owner can change it:** the assistant is a job on GitHub that is started by hand. The customer look-up stays with the work on the dashboard, which the owner set aside on that day. | Power BI | Nothing |

Since step 2.2 the likely-buyer job writes five tables into `ml`, all named `propensity_`:
the scores, and four small tables about the comparison of the models and about the run. The
owner widened that step on 26 Dec 2026.

Step 2.3 builds the first half of the replay runner: a job that replays all 12 live weeks in
one run and writes `ml.evaluation_weekly`, together with the scores of those weeks
(`ml.replay_scores`) and one row about the run (`ml.replay_run`). The weekly schedule and
`ops.replay_state`, which remembers the current week, come with step 6.1.

Step 4.2 builds the what-to-show job. It writes `ml.recommendations` and two small tables
next to it: `ml.recommendation_inputs`, which says how much the model uses each thing it is
told, and `ml.recommendation_run`, one row about the run. In that step a list is made for
each customer who bought in one of 12 weeks, so that the list can be tried. A list for every
customer of the current week comes with the weekly run of step 6.1. **Decided by Claude on
30 Dec 2026, and the owner can change it:** the weekly run makes no such list. Step 5.1 made a
list for every customer for the week after the data ends, the last place of the replay, and
the buyers of each live week have their lists since step 4.3.

Step 4.3 adds a small job that makes the same kind of list for the buyers of the 12 live
weeks, with the program of step 4.2 as it is. It writes `ml.replay_recommendations`,
`ml.replay_recommendation_inputs` and `ml.replay_recommendation_run`.

The load job was first planned to run every month as well. That was for BigQuery without a card,
where tables delete themselves after 60 days. With billing switched on the tables stay, so the
job runs only when it is started. [raw_data.md](raw_data.md) explains the job and holds the row
counts.

### Warehouse layout

- `raw`: purchases, customers and products as delivered.
- `raw_sample`: the same three tables for about one customer in ten. The checks on every change
  use it. No result comes from it.
- `raw_voucher_test`, since 28 Dec 2026: the voucher test as delivered. It is another
  company's data, so it has a dataset of its own and is never joined with an H&M table.
- `staging`: cleaned copies with proper types and short keys.
- `marts`: `fct_purchases`, `dim_customers`, `dim_articles`, `fct_customer_week`,
  `features_customer_week`, `labels_customer_week`. Since stage 2B also `dim_customer_groups`
  and `dim_customer_moves`, and since step 4.1 `fct_best_sellers` and `fct_list_hits`. Since
  step 4.3 also `fct_judged_best_sellers`, the best-sellers of the live weeks. Since step 3.3
  also `fct_discount_scores` and `fct_discount_outcomes`, for the discount score of H&M's
  customers and its test.
- `ml`: `propensity_scores`, `recommendations`, `evaluation_weekly`. Since step 2.2 also
  `propensity_scored_weeks`, `propensity_contest`, `propensity_importance` and
  `propensity_run`. The likely-buyer job writes them, and dbt reads and checks them. Since
  step 2.3 also `replay_scores` and `replay_run`, which the replay writes together with
  `evaluation_weekly`. Since step 4.2 also `recommendation_inputs` and `recommendation_run`,
  which the what-to-show job writes together with `recommendations`. Since step 4.3 also
  `replay_recommendations`, `replay_recommendation_inputs` and `replay_recommendation_run`,
  which the job of the live lists writes.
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
5. The voucher test is another company's data. It is kept apart from H&M customers and is
   presented as proof of the method. Until 28 Dec 2026 this rule named the coupon test.
6. Public and private. The repository holds no raw data and no keys. Everything public shows
   results only: charts, scores, summaries and recommended products by name. It never shows
   purchase rows, raw files, customer ids or product pictures, and it offers no download of
   data. The look-up page shows a small fixed set of example customers under neutral labels,
   each with scores, recommended products and a short summary of earlier purchases.
7. Spending limits. Every warehouse query has a size limit and the project has a daily limit.
   The app caches results.
8. One command rebuilds everything from the raw files.
9. Yes or no on discounts. For each customer the tool says "give a discount" or "no discount
   needed". It never proposes a percentage or an amount. The owner picks where the line between
   yes and no lies, from numbers that show vouchers saved against sales kept.
10. An internal tool, honestly labelled. The app speaks to the retailer's marketing team. Its
    first page says that it is a personal project on H&M's public competition data and that H&M
    has no part in it. It uses no H&M logo and no H&M brand design.

Since 26 Dec 2026 "the app" in these rules is the Power BI dashboard. The rules hold for it as
they stand: it reads only `reporting` and `ml`, it shows results only, and its first page
carries the label of rule 10. A dashboard file holds the data it has loaded. So the dashboard
loads the small tables of totals and never the purchases.

**Decided by Claude on 30 Dec 2026, and the owner can change it:** in rule 4 the replay has
13 places since step 6.1. They are the 12 live weeks and the week after the data ends, for
which step 5.1 made the final list. After the thirteenth place the replay starts over at the
first. It moves one place in a real week, which runs from Wednesday to Tuesday, and no model
learns as it moves. The weekly brief keeps rule 1: its figures are those of tables of totals
in `reporting`. The machine that writes a brief holds no key for BigQuery, so it reads the
copies of those tables that are saved in this repository, and before the replay moves, the
weekly run compares each copy with the table that BigQuery holds.

### Technologies

| Job | Tool | Cost |
| --- | --- | --- |
| Code home | Public GitHub repository | $0 |
| Warehouse | Google BigQuery, free tier | $0 |
| SQL tables and data checks | dbt Core with the BigQuery adapter | $0 |
| Models | Python 3.12: scikit-learn, LightGBM; two-model and X-learner uplift. Since 26 Dec 2026 also XGBoost, on the owner's ask | $0 |
| Dashboard | Power BI, connected to BigQuery. Changed by the owner on 26 Dec 2026: the frozen design had Streamlit on Streamlit Community Cloud | Confirmed before stage 5 |
| Checks and weekly run | GitHub Actions | $0 |
| AI features | A hosted model behind one setting (address, model name, key). **Decided by Claude on 30 Dec 2026, and the owner can change it:** a small open model that runs inside the GitHub job, behind the same one setting, with no key. A hosted model can take its place by changing that setting | $0. Cap set first for a hosted model |

- **Keys.** GitHub Actions secrets hold the Kaggle token and a Google service-account key.
  The frozen design kept a second, read-only Google key in Streamlit's secrets. How the
  Power BI dashboard signs in to BigQuery is settled before the dashboard is built, and
  only the owner enters a key. The model key is added at step 6.3. **Since 30 Dec 2026 no
  model key is needed:** the model of step 6.3 runs inside the GitHub job. A key is added
  only if the owner chooses a hosted model. No key is stored in the
  repository or typed in chat. [setup.md](setup.md) says where each key is stored, how
  billing is set up and how to check that it all works.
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

| # | What | Who | State |
| --- | --- | --- | --- |
| A | GitHub connected. Public repository created. | Owner | Done |
| B | Kaggle account. H&M competition rules accepted on Kaggle. API token created. | Owner | Done, 24 Dec 2026 |
| C | Google account with a Google Cloud project that has billing switched on. | Owner, with click-by-click steps | Done, 24 Dec 2026 |
| D | Two secrets saved on GitHub: the Kaggle token and the Google key. | Owner | Done, 24 Dec 2026 |
| E | The build environment can reach Kaggle and Google Drive. | Owner approves, Claude sets up | Replaced. The jobs on GitHub reach Kaggle, and SQL is tested there on the sample. Claude's own build machine reaches neither. Google Drive was tried on 25 Dec 2026 and did not hand out the coupon test's file. |
| F | Facts confirmed: H&M's rules text; the coupon test's terms and which group got no coupon; BigQuery's limits without a card; GitHub and Streamlit limits. | Claude, owner opens the Kaggle rules page | Done, 25 Dec 2026, except for the coupon test. Its files could not be fetched: the authors withdrew public access on 13 Nov 2026. |
| G | Raw data loaded. Row counts equal the published figures (31,788,324 purchases). | Claude | Done, 24 Dec 2026 |
| H | `docs/decisions.md` written. Design frozen. | Claude | Done, 25 Dec 2026 |

Two lines did not end as planned. Line E: the SQL is tested by the jobs on GitHub, so Claude's
own machine needs no copy of the data. Line F: which group of the coupon test got no coupon is
not written down anywhere, so the files had to show it. On 25 Dec 2026 they could not be
fetched, because the authors have withdrawn public access. Only stage 3 needs this data, and
on 28 Dec 2026 the owner chose the voucher test in its place.

Pre-agreed switches, possible only at line F:

- H&M's rules do not allow this use: the main data becomes dunnhumby "The Complete Journey".
  Same design, smaller data. This switch was not needed. The rules allow non-commercial use
  for education, and the owner confirmed on 25 Dec 2026 that the project is exactly that.
- The coupon test cannot be used: the Hillstrom file replaces it, the published results of
  mailings that a shop sent to its own customers in 2008. This case arrived on 25 Dec 2026,
  when the coupon test's files could not be fetched. The owner did not take this switch. On
  28 Dec 2026 the owner chose another real test in place of the coupon test: the voucher test
  of the online shop Lazada, which is about a discount and not about mailings.
  [decisions.md](decisions.md) has it under "During stage 3".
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
  training. **Widened by the owner on 26 Dec 2026:** more features are engineered first. Then
  many kinds of models are compared on weeks none of them has seen: logistic and polynomial
  regression, decision trees, a random forest, three kinds of gradient boosting (LightGBM
  and XGBoost among them), a neural network with ReLU and dropout, and blends of them. The
  best one is then tried against the simple rule, once, on still later weeks.
- 2.3 Week-by-week replay, with a read-out in business terms, such as the share of next week's
  buyers found in the top 10%.

**Stage 2B. Who the customers are** (put in front of stage 3 by the owner on 26 Dec 2026)

- 2B.1 Customer groups by plain rules that are written down before any result, such as new,
  occasional, regular, best, slipping away and gone. A profile of each group: how many
  customers, their share of the sales, how often they buy, what they buy, their age band, and
  how many of them are likely to buy next week.
- 2B.2 How customers move between the groups over a year. Read on 27 Dec 2026 as: the group
  of every customer on two days that lie a year apart, 25 Sep 2019 and 23 Sep 2020, and how
  many customers went from each group to each group. [decisions.md](decisions.md) has the
  rules under "Step 2B.2", and the owner can change the reading.
- 2B.3 Only if the owner asks for it: groups found by a model, compared with the rule groups.

The owner asked for this stage in a few words: first the identification and understanding of
the customers, then anything else. The three steps are how those words were read, and the
owner can change them.

**Stage 3. Who really needs a discount** (built after stage 4: the owner chose that order on
27 Dec 2026 and took up the discount part on 28 Dec 2026. Since that day the steps speak of
the voucher test and of vouchers, where the frozen design had the coupon test and coupons)

- 3.1 Test read-out on the voucher test: conversion by voucher group with confidence
  intervals. Read on 28 Dec 2026 as: the part of the test in which chance decided who got a
  voucher is read out group by group, with a 95 percent range for each share and for the
  difference of the two, after a check that the two groups are alike in the 83 facts that the
  files hold about a customer. The part in which the shop chose is shown next to it and
  decides nothing. No model is built. [decisions.md](decisions.md) has the rules under
  "Step 3.1", and the owner can change the reading.
- 3.2 Uplift model, then a yes or no targeting rule against "a voucher for everyone" on
  held-out test data: conversions kept, vouchers saved. Read on 29 Dec 2026 as: the part of
  the test in which chance decided is cut into four quarters, and each quarter is scored by
  models that learned from the other three, so that every customer is judged and nobody by
  a model that had seen them. The rule says yes to the upper half of each quarter by the
  difference of two models, one of who responds with a voucher and one of who responds
  without. A check with two steps, written down before any result, says whether the voucher
  did more for the customers with a yes. The X-learner and a plain model of who responds
  are shown next to the rule and decide nothing. The line between yes and no is the owner's
  to move, from a table that shows what each line would save and keep.
  [decisions.md](decisions.md) has the rules under "Step 3.2", and the owner can change the
  reading.
- 3.3 Markdown habit per H&M customer as a yes or no (only if step 1.3 passed) and a one-page
  design of the test a retailer should run. **Changed by the owner on 28 Dec 2026:** step 1.3
  did not pass, so the habit is not built. In its place every customer of H&M who has a score
  of the purchase model gets a discount score for a week. Part 1 says how unlikely they are
  to buy in the week on their own, by the order of the purchase model. Part 2 says how much
  of what they bought in the 52 weeks before was bought at a reduced price. The score is the
  two parts multiplied and divided by 100, and the answer is yes from a score of 50 on. It is
  tested on the 12 live weeks, by two pass lines that were written down before any result.
  This first half of the step is built before step 3.2. The one-page design of a test is the
  second half and closes the stage. [decisions.md](decisions.md) has the rules under
  "Step 3.3", and the owner can change them. The second half was read on 30 Dec 2026 as:
  one page, [retailer_test.md](retailer_test.md), that says whom a retailer would draw by
  chance, what would be counted, which two questions would decide, and how small an effect
  one week could find. It is a design on paper: the project runs no test and sends nothing
  to anybody. [decisions.md](decisions.md) has each choice under "Step 3.3, second half",
  and the owner can change the reading.

**Stage 4. What to show** (built before stage 3 since 27 Dec 2026, on the owner's word)

- 4.1 Baselines: best-sellers and buy again. Read on 27 Dec 2026 as: two lists of twelve
  products for a customer and a week, made without a model. The best-sellers of the week
  before, the same for every customer, and the customer's own products of the 52 weeks
  before, the most recent first, filled up with best-sellers. Both are tried on the buyers
  of the 40 weeks before the live weeks. [decisions.md](decisions.md) has the rules under
  "Step 4.1", and the owner can change the reading.
- 4.2 Bought-together and a ranker, built in the six-stage shape from the
  `recsys-pipeline-architect` skill. Twelve items per customer. Read on 27 Dec 2026 as: a
  third list, "the ranked list". Products are gathered for a customer from three sources:
  what the customer bought before, what other customers bought on the same day as those
  products, and the best-sellers. A model puts them in order, and the first twelve are the
  list. It is made for the buyers of the 12 weeks from 8 Apr 2020 and set against "Buy
  again", the better of the two simple lists. [decisions.md](decisions.md) has the rules
  under "Step 4.2", and the owner can change the reading.
- 4.3 Judged on later weeks against the baselines, with example customers. Read on
  27 Dec 2026 as: all three lists are made for the buyers of the 12 live weeks, by the
  unchanged rules of steps 4.1 and 4.2, and the ranked list has to find more buyers than
  "Buy again" there. Six example customers at most, one from each of six customer groups,
  are picked by a fixed draw and shown under neutral labels, with the products of their
  ranked list by name. The owner chose on 27 Dec 2026 that the model learns once more
  from all 40 weeks before the live weeks. [decisions.md](decisions.md) has the rules
  under "Step 4.3", and the owner can change the reading.

**Stage 5. Things people can open** (on 28 Dec 2026 the owner approved a design for this
stage: a final list with one row for each customer, a Power BI dashboard that reads only
small tables of totals, and a customer look-up page. The steps below are in line with it
since 28 Dec 2026, when the stage was begun. The frozen design had three steps: an overview
dashboard, a customer look-up page and the deployment. They are steps 5.3 to 5.5 now)

- 5.1 The final list. **Added by the owner's approved design of 28 Dec 2026:** one row for
  each customer for the week from 23 Sep 2020, the first week after the data ends. A row
  holds where the customer stands in the order of the purchase model, the discount score of
  step 3.3 with its yes or no and a note, and 12 products by the rules of step 4.2. Nothing
  about that week can be checked, so the step has no test. The list is about single
  customers and is never public: only small tables of totals are.
  [decisions.md](decisions.md) has the rules under "Step 5.1", and the owner can change
  them.
- 5.2 The small result tables that the dashboard still lacks. **Added by the same design.**
  One was lacking: a table with every test of the project and its outcome, for the page of
  the dashboard that says what was tested. It decides nothing: code copies each verdict from
  the check of its step. The voucher test has a small table of its own, because it is the
  data of another shop. [decisions.md](decisions.md) has the rules under "Step 5.2", and the
  owner can change them.
- 5.3 Overview dashboard. **Changed by the owner on 26 Dec 2026:** it is built in Power BI,
  connected to BigQuery. The frozen design had a page of a Streamlit app. It reads only the
  small tables of totals.
- 5.4 Customer look-up page. What its public version may show is the owner's decision.
- 5.5 Deployment, and the check of the figures on screen. The owner clicks deploy. How a
  Power BI dashboard is shown in public is confirmed before that.

**Stage 6. Automation and AI**

- 6.1 Weekly job on GitHub: process the next week of history and refresh the tables.
  **Decided by Claude on 30 Dec 2026, and the owner can change it:** the weekly run moves the
  replay to the next week and remembers where it stands, in the dataset `ops`. "Refresh the
  tables" is read as a check that the result tables in BigQuery are still the ones that the
  saved copies show. No model learns in the run, and no table is built anew: the data is
  fixed, so a new build would write the same tables.
- 6.2 Weekly brief. **Decided by Claude on 30 Dec 2026, and the owner can change it:** a brief
  is a page in the folder `briefs/`, for a person to read, and nothing is sent to anybody. It
  says what is known on the first morning of its week and how the week before turned out. Code
  writes every figure. The model writes one opening paragraph, code checks it, and a paragraph
  that fails twice is left out. A trial lets the model write for all 13 weeks of the replay
  once. It has no pass line: a brief without a paragraph is complete.
- 6.3 Ask-the-data assistant: question, then SQL, then safety checks (read-only, `reporting`
  tables only, size limit), then the answer with the SQL shown. Model chosen here by a test on
  questions with known answers. The frozen design had the assistant as a page of the Streamlit
  app. Where it lives now is decided before the dashboard is built. **Decided by Claude on
  30 Dec 2026, and the owner can change it:** the assistant is the job "Ask the data" on
  GitHub. A person starts it by hand with a question, and the answer appears on the page of
  that run. Step 6.3 is built before steps 6.1 and 6.2, because the brief is written by the
  model that the test of this step names.

**Stage 7. Case study**

- 7.1 README case study with real results.
- 7.2 Material for presenting the project. It is kept outside this repository.

## How results are verified

- Row counts and totals in BigQuery equal the raw files. dbt tests pass on every change.
- A test fails the build if any feature uses data from after its cut-off date.
- Every model is judged on later weeks it never saw and is compared with a simple baseline. A
  model that does not beat the baseline is reported as such.
- Uplift results come from held-out random-test data. Voucher groups are checked for balance
  first.
- The app is opened in a clean browser by an automated test, with screenshots. Numbers on screen
  equal the warehouse. This line was written for the Streamlit app. How the numbers on the
  Power BI dashboard are checked is settled before the dashboard is built.
- Every number in a weekly brief is checked by code against the data. If the check fails, the
  brief is published with numbers only. Since step 6.2 this holds in a stricter way: code
  writes every number of a brief itself, and a number in the paragraph of the model has to be
  one of them, next to the words for what it counts.
- The assistant is scored on a question set with known answers.
- A fresh clone rebuilds the results with one documented command.
