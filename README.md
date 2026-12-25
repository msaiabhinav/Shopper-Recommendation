# Shopper recommendation with discount targeting

For a fashion retailer, this project answers three questions from what customers do:

1. Who is likely to buy more?
2. What should we show them?
3. Who really needs a discount?

The aim is more sales without wasted discounts.

## Status

Setup. The raw H&M data is in BigQuery and counted: 31,788,324 purchases, 1,371,980 customers
and 105,542 products. Every count equals the file from Kaggle and the published figure
([how it was loaded and checked](docs/raw_data.md)). There are no results yet. This page becomes
the case study once the results exist.

## Planned data

Real data only. Both choices are confirmed in step 0.4, before any analysis.

| Question | Data | What it holds |
| --- | --- | --- |
| Who buys, and what to show | [H&M Personalized Fashion Recommendations](https://www.kaggle.com/competitions/h-and-m-personalized-fashion-recommendations/data) | About 31.8 million purchases by 1.37 million customers, September 2018 to September 2020 |
| Who needs a discount | [MT-LIFT](https://github.com/MTDJDSP/MT-LIFT) | 5.5 million rows from a two-month random coupon test for food delivery in the Meituan app |

The coupon test comes from a different company. It shows that the method works. It says nothing
about H&M's customers.

No raw data and no keys are stored in this repository.

## What is where

| Folder | What it holds |
| --- | --- |
| `docs/` | The design, the build steps and, later, a walkthrough of each stage |
| `dbt/` | SQL that builds and checks the tables |
| `src/retail/` | Python jobs: loading, scoring, the discount rule, product picks, the weekly brief, the assistant |
| `app/` | The Streamlit app |
| `reports/` | Small result tables and charts |
| `briefs/` | Weekly briefs |
| `tests/` | Automatic tests |
| `.github/workflows/` | The checks GitHub runs on every change, the job that loads the raw data, and a check that the keys and the billing work |
| `.claude/skills/` | Two third-party guides for building recommenders, with their licences |

Most folders are still empty. They fill up step by step.

## Run the checks

With [uv](https://docs.astral.sh/uv/) installed:

    uv sync
    uv run ruff check .
    uv run ruff format --check .
    uv run pytest
    uv run dbt parse --project-dir dbt --profiles-dir dbt

On every change to `main`, GitHub runs these and then one more: dbt builds and checks everything
in BigQuery on a sample of about one customer in ten. That check needs the Google key, so it
runs only on GitHub.

The design and the build steps are in [docs/design.md](docs/design.md). The accounts, the keys
and the billing set-up the project needs are in [docs/setup.md](docs/setup.md). How the raw data
was loaded and counted is in [docs/raw_data.md](docs/raw_data.md).
