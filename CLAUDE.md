# Shopper recommendation with discount targeting

For a fashion retailer, this project answers three questions: who is likely to buy more, what
to show them, and who really needs a discount. The design and the numbered build steps are in
`docs/design.md`. Read it before changing anything. `docs/decisions.md` says why the design is
as it is, and `docs/data_card.md` says what the data holds and what it does not. `docs/erd.md`
shows the tables and how they connect.

## Status

- Done: step 0.1 (repository and skeleton).
- Done: step 0.2 (accounts and keys). Both keys work: the "Check access" job passed on
  24 Dec 2026. `docs/setup.md` says where each key is stored.
- Decided on 24 Dec 2026: the warehouse stays BigQuery and the owner adds a payment card.
  BigQuery without a billing account (the "sandbox") is too small for this data. It stores
  10 GiB in total, ever, and deletes tables after 60 days. `docs/setup.md` has the details.
- Billing is switched on. The "Check access" job ends with a billing test. It failed twice and
  then passed on 24 Dec 2026, once the owner had finished the billing set-up. Run that job again
  whenever BigQuery behaves as if it had no billing.
- Done: step 0.3 (raw data loaded into BigQuery and counted) on 24 Dec 2026. The dataset `raw`
  holds 31,788,324 purchases, 1,371,980 customers and 105,542 products, every column as text.
  Each count equals the Kaggle file and the published figure. `raw_sample` holds the same tables
  for about one customer in ten. Eleven dbt checks pass on both. `docs/raw_data.md` has the
  counts, the sizes and how the load job works. The job is started by hand: "Load raw data".
- Open for the owner, not needed for step 0.4: the daily limit on queries. Google blocks it
  while the billing account is a free trial account: on 24 Dec 2026 the owner found the Edit
  button greyed out. The card is not charged during the trial. Before about 24 Mar 2027 the owner
  must activate the full account. Otherwise Google stops the project and later deletes it. Right
  after activating, set the daily limit (`docs/setup.md`, step 7). The $1 budget alert (step 8)
  is optional. Not yet confirmed by the owner: that the billing overview says "Free Trial
  account".
- Open on Claude's build machine, not needed by the GitHub jobs: the owner's approval for the
  Google Drive addresses, and the Kaggle token as a network secret. Only the owner can paste
  that token. Without it there is no local copy of the H&M files, so SQL is tested on GitHub,
  on the sample.
- Done: step 0.4 (facts confirmed, data card written, design frozen) on 25 Dec 2026, with one
  point open. Stage 0 is finished. `docs/decisions.md` records the freeze, each decision and the
  confirmed limits of BigQuery, GitHub and Streamlit. `docs/data_card.md` describes both data
  sets. `docs/walkthroughs/stage_0.md` is the walkthrough.
- Decided by the owner on 25 Dec 2026: H&M's data stays, because the project is personal
  learning and sells nothing. Everything public shows results only. The discount answer is yes
  or no for each customer. The app is written as an internal tool of the retailer's marketing
  team and says that it is a personal project.
- The open point: the coupon test (MT-LIFT) cannot be used. On 25 Dec 2026 the owner chose to
  have its files fetched and checked at once. The job "Check the coupon test" ran twice that
  day, and Google Drive did not hand out the file: it asks for a signed-in account. A notice on
  the authors' page, dated 13 Nov 2026, says they withdrew public access because of their
  company's privacy rules. Nothing was downloaded. Do not start that job again, and do not look
  for a copy of the files anywhere else.
- Asked of the owner on 25 Dec 2026, not yet answered: confirm the agreed switch to the
  Hillstrom e-mail test and allow a GitHub job to fetch its file from its author's site, or
  look for another real random discount test first, or leave the point open until step 3.1.
  Fetch no file for the discount question before the owner has answered. Until then the pages
  still speak of the coupon test, and the code of the old check stays in
  `src/retail/discount/`.
- The facts in the data card come from the job "Describe raw data", started by hand. Its
  questions are the SQL files in `dbt/analyses/`. It prints totals only.
- Known gaps in the H&M data: no browsing, no discounts, no returns, no currency (the price is a
  scaled number), no order number. Equal purchase rows are real purchases, one row per piece.
  Which sales channel is the shop and which is online is not confirmed.
- Done: step 1.1 (clean tables with tests) on 25 Dec 2026. dbt builds three cleaned views in
  `staging` and four tables in `marts`: `fct_purchases` (31,788,324 rows, exactly the raw
  purchases), `fct_customer_week` (8,076,318), `dim_customers` (1,371,980) and `dim_articles`
  (105,542). 50 dbt checks pass on the full tables and on the sample: the eleven from step 0.3
  and 39 new ones. A customer has a short number, `customer_key`. A week runs from Wednesday to
  Tuesday and is named by its first day, `week_start`. `docs/clean_tables.md` has the columns,
  the checks and the costs.
- The full tables are built by hand: "Build the tables". Start that job after a change to the
  SQL has passed on the sample. Every result comes from the full tables, never from the sample.
- BigQuery stores 6.36 GiB of its free 10 GiB: raw 3.63, clean 2.08, sample 0.65. About 3.6 GiB
  are left for the tables of the later stages. The 21 result tables of stage 1 are too small to
  show in that figure. "Build the tables" prints the total and fails above 10 GiB. Ask the
  owner before anything would go above it.
- Done: step 1.2 (ten business questions answered in SQL, with a findings page) on 25 Dec 2026.
  dbt builds 14 small result tables in `reporting` (`dbt/models/reporting`) and runs 36 new
  checks: 86 in all, and they pass on the full tables and on the sample. `docs/findings.md` has
  the ten answers with ten charts. `docs/result_tables.md` has the tables, the checks and the
  costs. `docs/decisions.md` says how each answer is counted. The owner saw the list of the ten
  questions and can swap any of them.
- How an answer gets onto a page: "Build the tables", then "Print the answers", then
  `python -m retail.reports.collect_answers` saves the printed tables in
  `reports/business_questions` and `reports/markdown_check`, then
  `python -m retail.reports.findings` and `python -m retail.reports.markdown_page` draw the
  charts and write the two pages. `docs/result_tables.md` has the steps. Never type a result
  into `docs/findings.md` or `docs/markdown_check.md`: code writes those pages, and tests
  compare them with the saved tables.
- Found in step 1.2, and to keep in mind later: sales peak in the second half of June, in the
  week with Black Friday and in late September. Year 2 sold fewer pieces than year 1 in every
  quarter. Nothing was sold through channel 1 from 25 Mar to 28 Apr 2020, and the split of the
  week from 29 Apr 2020 is not shown. Half of the spend comes from the best tenth of the
  customers. Almost half of year 2's pieces came from products first sold under 13 weeks before.
- Done: step 1.3 (markdown check: can a reduced price be read from the prices?) on
  25 Dec 2026. **The answer is "no".** Two of the four pass lines hold: enough pieces are
  reduced, and three ways of finding the regular price agree. Two do not: on the busy days of a
  product too many reduced pieces were bought while its most common price was not reduced, and
  new products are reduced too often in their first four weeks. `docs/markdown_check.md` has
  the figures and three charts. Stage 1 is finished: `docs/walkthroughs/stage_1.md` is the
  walkthrough.
- What "reduced" means and what a "yes" needs is in `docs/decisions.md`, and the four pass
  lines are settings in `src/retail/reports/markdown_check.py`. Both were pushed before the
  price tables were built from the full data for the first time. Do not change a limit after the
  result is known: a new limit is a new decision of the owner, and the page has to say so.
- The SQL of step 1.3: seven tables `markdown_*` in `reporting`, built from three shared steps
  in `dbt/models/intermediate`. Those three are not stored. dbt pastes them into each table.
  22 new checks, 108 in all. They pass on the full tables and on the sample.
- What follows from the "no": the markdown habit of step 3.3 is not built as designed. The other
  half of step 3.3, the one-page design of a test, stays. Decided by the owner on 25 Dec 2026:
  what takes the place of the habit is decided when stage 3 is reached. Ask again before
  step 3.3, with the same two ways: leave the habit out, or try a narrower label as a second
  attempt, with its rule written down before its result is looked at. Until then build nothing
  on the labels of the check, and use no label for reduced prices as an input of a model in
  stage 2.
- Found in step 1.3, and to keep in mind later: the price column mixes price cuts for everybody
  with lower prices that only some buyers got on a day. 42.8% of all pieces cost 95 percent of
  their product's regular price or less. The share is highest in the weeks with Black Friday.
- Found in step 1.3 as well: `spend_by_customer_percentile` did not come out the same on every
  build, because it sorted by a sum of decimal numbers. It now sorts by a sum of whole numbers.
  After the fix two builds gave the same counts in all 21 tables. `collect_answers` prints how
  each newly printed table differs from the saved copy.

- In work since 25 Dec 2026: step 2.1 (target and features). What is predicted, for whom and
  from which sixteen features is written down in `docs/decisions.md`, under "During stage 2".
  It was pushed before the two new tables were built from the full data for the first time.
  `features_customer_week` and `labels_customer_week` are views in `marts`, and two small
  result tables `target_*` are in `reporting`. Still to do: build from the full data, print
  the two result tables, and write the page of the step.

Update this section with every step.

## How the work runs

- The owner starts each numbered step with a message. Do that one step, run the checks and push
  it straight to `main`. The owner does not want pull requests to approve. Then stop and explain
  in plain words what was made and what it means.
- After every push, read the result of GitHub's checks on `main` and fix whatever fails.
- Stop and ask before a choice that changes a result, before anything that needs an account or
  key only the owner can create, and before anything that costs money or becomes public.
- The design is frozen since 25 Dec 2026. Do not switch data, tools or design. New ideas go in
  `docs/improvements.md` and wait until stage 7 is finished.
- If something breaks, fix it inside the design. If a fix needs a design change, stop and ask.
- Every stage ends with a plain walkthrough in `docs/walkthroughs/`.

## Rules

- Real data only. Never use synthetic data for a result, a chart or an example.
- This repository is public. Commit no raw data, no keys and no personal details about the
  owner. Never ask for a key in chat.
- Everything public shows results only: charts, scores, summaries and recommended products by
  name. Never purchase rows, raw files, customer ids, exact ages, postal codes or product
  pictures, and no download of data. Example customers appear under neutral labels.
- The discount answer is yes or no for each customer: "give a discount" or "no discount
  needed". Never a percentage or an amount.
- The app speaks to the retailer's marketing team as an internal tool. Its first page says that
  it is a personal project on H&M's public competition data and that H&M has no part in it. No
  H&M logo and no H&M brand design.
- Speak of purchases, never of browsing or app activity. The data holds purchases only.
- Report sales as shares, index numbers or in the data's price units, never in a currency.
- The logs of the GitHub jobs are public too. A job prints counts, never rows of data, and keeps
  no data in an artifact or a cache.
- No public table, chart or log shows a count of 1 to 9 customers, shopping days or
  customer-weeks. A count of nobody is fine. The limit is `smallest_group` in
  `dbt/dbt_project.yml` and `SMALLEST_GROUP` in `src/retail/reports/answers.py`. Step 1.2 set
  this rule: `docs/decisions.md` has the reason and what the rule does not cover.
- Every model input uses only data from before its cut-off date. Judge models on later weeks.
- Compare every model with a simple baseline, and report it plainly when the model does not win.
- The coupon test is another company's data. Keep it apart from H&M customers and present it as
  proof of the method.
- Only dbt builds warehouse tables. The app and the brief read only `reporting` and `ml`.
- BigQuery's result is the reference. DuckDB is a local test bench.
- Never sort, rank or cut by a sum of decimal numbers. BigQuery adds in another order on every
  build, so the last digits of such a sum change, and rows that are level change places. Sort by
  a sum of whole numbers, as `spend_by_customer_percentile.sql` does. Found on 25 Dec 2026.
  `collect_answers` prints how each table differs from the copy saved before: read that list.
- Write for a reader who is learning: plain words in documents, comments and commit messages.

## Checks

Run these before every push. GitHub runs the same ones.

    uv sync
    uv run ruff check .
    uv run ruff format --check .
    uv run pytest
    uv run dbt parse --project-dir dbt --profiles-dir dbt

`uv run pytest` also builds the whole dbt project on the DuckDB test bench, from made-up rows,
and breaks 43 rules on purpose to see their checks fail (`tests/test_clean_tables.py`). A new
check in `dbt/tests/` needs its own fault in that test, or the test fails. A second test works
out every result table once more in plain Python, straight from the made-up raw rows, and
compares the two (`tests/test_result_tables.py`). A new result table needs its second
calculation there and its line in `src/retail/reports/answers.py`. The made-up rows feed no
result.

The tables of the markdown check are compared a second time, on made-up rows that sit on each
side of every limit (`tests/test_markdown_check.py`). The same file tests the four pass lines.
The limits are in `dbt/dbt_project.yml` and in `src/retail/reports/markdown_check.py`, and a
test makes sure that the two agree.

The features and the labels of stage 2 are tested in `tests/test_target_and_features.py`, on
made-up rows that sit on each side of every limit. Every feature, every label and the two
result tables `target_*` are worked out a second time in plain Python, day by day. The same
file removes every purchase from a cut-off date on and makes sure that no feature up to that
week changes. It also makes a copy of the features look ahead on purpose, and both guards have
to catch that. A new feature needs its line in the second calculation there, in the check
`dbt/tests/feature_figures_fit_together.sql` and on `docs/erd.md`.

A third test writes the findings page once more from the saved result tables and compares it
with `docs/findings.md`, and draws every chart (`tests/test_findings.py`). After a change to
`src/retail/reports/findings.py` or `charts.py`, run `uv run python -m retail.reports.findings`
and commit the page and the charts with the code.

The page of the markdown check is tested in the same way (`tests/test_markdown_page.py`). After
a change to `src/retail/reports/markdown_page.py` or `markdown_charts.py`, run
`uv run python -m retail.reports.markdown_page` and commit the page and the charts with the
code. A change to `charts.py` or to the helpers of `findings.py` can change both pages, so run
both. Every percentage and every large count in a walkthrough has to stand on another page as
well (`tests/test_pages.py`).

`docs/erd.md` has two pictures: the tables of `marts` with all their columns and links (the
ERD), and which table is built from which. The owner asked for the ERD on 25 Dec 2026. Four
tests in `tests/test_clean_tables.py` compare the pictures with what dbt builds. A new column,
key, link, table or dataset has to be drawn on that page as well, or those tests fail.

After these, GitHub runs two more checks on every change to `main`. First `dbt build` on the
target `bigquery_sample`, which reads `raw_sample` and writes `sample_staging`, `sample_marts`
and `sample_reporting`. Then it reads the result tables of the sample and applies the rules on
what may be printed in a public log, without printing a number. Both need the Google key, so
they run only on GitHub. Each dbt run in BigQuery ends with a line that says how much data it
read. A run on the sample reads about 4.2 GiB and a full build about 31.7 GiB, of the 1,024 GiB
that are free each month.

## Skills

`.claude/skills/` holds two third-party skills under the MIT licence. `SOURCE.md` in each folder
says where it came from. `recsys-pipeline-architect` guides step 4.2.
`building-recommendation-systems` is general background.
