# Shopper recommendation with discount targeting

For a fashion retailer, this project answers three questions from what customers bought:

1. Who is likely to buy more?
2. What should we show them?
3. Who really needs a discount? The answer is yes or no, never a percentage.

The aim is more sales without wasted discounts. The result is written as a tool that the
retailer's marketing team would use.

This is a personal learning project. It uses data that H&M published for a competition on
Kaggle. H&M has no part in it.

## Status

The setup and the first of seven stages are finished, and the design is frozen. Stage 1 made
the data clean, answered ten business questions and ran one check. Stage 2 has begun: its
first step says what a model will predict and from which facts about a customer, and makes
sure that none of those facts looks ahead. There are no models yet.

One point waits for the owner. The coupon test cannot be used, because its authors withdrew
public access to it, and its agreed replacement waits for the owner's confirmation. A second
point waits for stage 3: the markdown check said "no", so one part of a later step is not built
as it was designed, and the owner decides there what takes its place.

The H&M data is in BigQuery, counted and cleaned: 31,788,324 purchases, 1,371,980 customers and
105,542 products. Every count equals the file from Kaggle and the published figure. Four clean
tables are built from the raw data, and 23 small result tables from those. 126 automatic checks
pass. One of them proves that the clean purchases are exactly the raw purchases: every purchase
as often as in the raw table, and nothing else.

**The first findings are on one page: [What the purchases say](docs/findings.md).** It answers
ten business questions in SQL on the full data, with ten charts. When do sales peak in the
year? How much of the spend comes from the best customers? How many customers come back, and
how soon? How quickly does the range change?

[![Line chart of the pieces sold in each full week of the data, as an index. It is the first chart of the findings page, which describes it.](reports/business_questions/charts/sales_by_week.png)](docs/findings.md)

**One check has its own page: [Can a markdown be read from the prices?](docs/markdown_check.md)**
H&M's data does not say whether a piece was sold at a reduced price, and a later step wanted
to build on that. What a "yes" needs was written down before the prices were looked at. The
answer is no. Reduced prices show in the data, but they cannot be told apart from lower prices
that only some buyers got.

**Stage 2 begins with a page as well:
[Who buys next week: the target and the features](docs/target_and_features.md).** A model will
say for each customer how likely they are to buy in the coming week. This page fixes what
"buys" means, who gets a score, and the 16 facts about a customer that a model may use. A check
at every build makes sure that no fact uses a purchase from the week it predicts or from later.
The last 12 weeks of the data are kept for judging the model. Until then nothing is looked at
about what happened in them. A first look shows that the facts carry a lot before any model:

[![Bar chart of the share of customers who bought in the following week, by the number of weeks with a purchase in the last 52 weeks. The page on the target and the features describes it.](reports/target_and_features/charts/bought_by_weeks_with_purchase.png)](docs/target_and_features.md)

This page becomes the case study once the models have results.

- [What the purchases say: ten business questions](docs/findings.md)
- [The markdown check: can a reduced price be read from the prices?](docs/markdown_check.md)
- [Who buys next week: the target and the features of stage 2](docs/target_and_features.md)
- [The result tables behind these pages, and how they are checked](docs/result_tables.md)
- [What the data holds and what it does not](docs/data_card.md)
- [The clean tables and how they are checked](docs/clean_tables.md)
- [The tables and how they connect: the ERD](docs/erd.md)
- [What was decided, and why](docs/decisions.md)
- [A plain walkthrough of the setup](docs/walkthroughs/stage_0.md)
- [A plain walkthrough of stage 1, the first findings](docs/walkthroughs/stage_1.md)

## Data

Real data only.

| Question | Data | What it holds |
| --- | --- | --- |
| Who buys, and what to show | [H&M Personalized Fashion Recommendations](https://www.kaggle.com/competitions/h-and-m-personalized-fashion-recommendations/data) | 31.8 million purchases by 1.36 million customers on 734 days, from 20 Sep 2018 to 22 Sep 2020 |
| Who needs a discount | [MT-LIFT](https://github.com/MTDJDSP/MT-LIFT) | 5.5 million rows from a two-month random coupon test for food delivery in the Meituan app, by its authors' figures. **It cannot be used:** its authors withdrew public access in November 2026. The agreed replacement is the Hillstrom e-mail test, once the owner has confirmed it. |

The coupon test comes from a different company. It shows that the method works. It says nothing
about H&M's customers.

H&M allows its data for non-commercial use, such as education, and forbids passing it on. So
this repository holds no raw data, and everything public shows results only. No keys are stored
here either.

## What is where

| Folder | What it holds |
| --- | --- |
| `docs/` | The design, the decisions, the data card and a walkthrough of each finished stage |
| `dbt/` | SQL that builds and checks the tables |
| `src/retail/` | Python jobs: loading, the three pages of results and their charts, scoring, the discount rule, product picks, the weekly brief, the assistant |
| `app/` | The Streamlit app |
| `reports/` | Small result tables and charts. `business_questions` holds the 14 tables and ten charts of the findings page, `markdown_check` the seven tables and three charts of the markdown check, and `target_and_features` the two tables and five charts of the first page of stage 2 |
| `briefs/` | Weekly briefs |
| `tests/` | Automatic tests |
| `.github/workflows/` | The checks GitHub runs on every change, the job that loads the raw data, the job that prints facts about it, the job that builds the clean tables and the result tables, the job that prints the result tables, a check that the keys and the billing work, and a check of the coupon test's files, which could not fetch them |
| `.claude/skills/` | Two third-party guides for building recommenders, with their licences |

Most folders are still empty. They fill up step by step.

## Run the checks

With [uv](https://docs.astral.sh/uv/) installed:

    uv sync
    uv run ruff check .
    uv run ruff format --check .
    uv run pytest
    uv run dbt parse --project-dir dbt --profiles-dir dbt

`uv run pytest` also builds every table in a small local database from made-up rows. Then it
breaks 43 rules on purpose and makes sure that their checks fail. It also works out every result
table a second time in plain Python and compares the two. For the model of stage 2 it removes
every purchase from a cut-off date on and makes sure that no fact about a customer before that
date changes. Those rows feed no result. Three more tests write the three pages of results once
more from the saved result tables and make sure that the pages in `docs` are the same, so no
number on them can be changed by hand.

On every change to `main`, GitHub runs these and then one more: dbt builds and checks everything
in BigQuery on a sample of about one customer in ten. That check needs the Google key, so it
runs only on GitHub. The full tables are built by the job "Build the tables", started by hand.
The job "Print the answers" then prints the result tables. Before it prints, it makes sure that
each one is a small table of totals. [docs/result_tables.md](docs/result_tables.md) shows the
way of a number from BigQuery onto the three pages of results.

The design and the build steps are in [docs/design.md](docs/design.md). The accounts, the keys
and the billing set-up the project needs are in [docs/setup.md](docs/setup.md). How the raw data
was loaded and counted is in [docs/raw_data.md](docs/raw_data.md). What the clean tables hold is
in [docs/clean_tables.md](docs/clean_tables.md). A picture of the tables with all their columns
and the links between them, an ERD, is in [docs/erd.md](docs/erd.md).

## Sources

- H&M Hennes & Mauritz GBC AB, "H&M Personalized Fashion Recommendations", a competition on
  Kaggle. The data is used under the competition's rules.
- Huang and others, "Entire Chain Uplift Modeling with Context-Enhanced Learning for Intelligent
  Marketing", Companion Proceedings of the ACM Web Conference 2024,
  [doi.org/10.1145/3589335.3648320](https://doi.org/10.1145/3589335.3648320). The coupon test
  MT-LIFT belongs to this paper.
