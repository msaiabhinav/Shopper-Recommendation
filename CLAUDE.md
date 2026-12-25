# Shopper recommendation with discount targeting

For a fashion retailer, this project answers three questions: who is likely to buy more, what
to show them, and who really needs a discount. The design and the numbered build steps are in
`docs/design.md`. Read it before changing anything.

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
- For step 0.4 to raise with the owner: H&M's rules allow the data for non-commercial use,
  research and education and forbid passing it on, so the public app must not show raw rows.
- Next: step 0.4 (facts confirmed, data card written, design frozen). It waits for the owner's
  message.

Update this section with every step.

## How the work runs

- The owner starts each numbered step with a message. Do that one step, run the checks and push
  it straight to `main`. The owner does not want pull requests to approve. Then stop and explain
  in plain words what was made and what it means.
- After every push, read the result of GitHub's checks on `main` and fix whatever fails.
- Stop and ask before a choice that changes a result, before anything that needs an account or
  key only the owner can create, and before anything that costs money or becomes public.
- The design is frozen once step 0.4 is done. After that, do not switch data, tools or design.
  New ideas go in `docs/improvements.md` and wait until stage 7 is finished.
- If something breaks, fix it inside the design. If a fix needs a design change, stop and ask.
- Every stage ends with a plain walkthrough in `docs/walkthroughs/`.

## Rules

- Real data only. Never use synthetic data for a result, a chart or an example.
- This repository is public. Commit no raw data, no keys and no personal details about the
  owner. Never ask for a key in chat.
- The logs of the GitHub jobs are public too. A job prints counts, never rows of data, and keeps
  no data in an artifact or a cache.
- Every model input uses only data from before its cut-off date. Judge models on later weeks.
- Compare every model with a simple baseline, and report it plainly when the model does not win.
- The coupon test is another company's data. Keep it apart from H&M customers and present it as
  proof of the method.
- Only dbt builds warehouse tables. The app and the brief read only `reporting` and `ml`.
- BigQuery's result is the reference. DuckDB is a local test bench.
- Write for a reader who is learning: plain words in documents, comments and commit messages.

## Checks

Run these before every push. GitHub runs the same ones.

    uv sync
    uv run ruff check .
    uv run ruff format --check .
    uv run pytest
    uv run dbt parse --project-dir dbt --profiles-dir dbt

After these, GitHub runs one more check on every change to `main`: `dbt build` on the target
`bigquery_sample`, which reads `raw_sample`. It needs the Google key, so it runs only on GitHub.
Each dbt run in BigQuery ends with a line that says how much data it read.

## Skills

`.claude/skills/` holds two third-party skills under the MIT licence. `SOURCE.md` in each folder
says where it came from. `recsys-pipeline-architect` guides step 4.2.
`building-recommendation-systems` is general background.
