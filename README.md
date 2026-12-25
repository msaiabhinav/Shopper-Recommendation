# Shopper recommendation with discount targeting

For a fashion retailer, this project answers three questions from what customers do:

1. Who is likely to buy more?
2. What should we show them?
3. Who really needs a discount?

The aim is more sales without wasted discounts.

## Status

Setup. The project skeleton, its automatic checks and the keys for Kaggle and BigQuery are in
place. No data is loaded and there are no results yet. This page becomes the case study once the
results exist.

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
| `.github/workflows/` | The checks GitHub runs on every change, and a check that the keys and the billing work |
| `.claude/skills/` | Two third-party guides for building recommenders, with their licences |

Most folders are still empty. They fill up step by step.

## Run the checks

With [uv](https://docs.astral.sh/uv/) installed:

    uv sync
    uv run ruff check .
    uv run ruff format --check .
    uv run pytest
    uv run dbt parse --project-dir dbt --profiles-dir dbt

The design and the build steps are in [docs/design.md](docs/design.md). The accounts, the keys
and the billing set-up the project needs are in [docs/setup.md](docs/setup.md).
