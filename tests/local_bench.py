"""The local test bench: raw tables filled with made-up rows, and dbt run on them.

Every customer, product and purchase that the tests put into this bench is made up. The rows
only have the form of the real files: the same columns, every value as text, ids of the same
length. They feed no result, no chart and no example of the project.

The bench is a DuckDB database in a temporary file. BigQuery stays the reference: after every
change GitHub builds the same tables from real data there.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import warnings
from collections.abc import Iterable
from datetime import date, timedelta
from pathlib import Path

import duckdb

from retail.ingest.raw_files import ARTICLES, CUSTOMERS, TRANSACTIONS

ROOT = Path(__file__).parents[1]
DBT_PROJECT = ROOT / "dbt"

# The same two days as in dbt/dbt_project.yml.
FIRST_DAY = date(2018, 9, 20)
LAST_DAY = date(2020, 9, 22)


def made_up_id(number: int) -> str:
    """A code of 64 characters, like a customer id or a postal code in the files."""
    return f"{number:064x}"


def made_up_product(
    article_id: str,
    name: str,
    description: str | None,
    product_group: str = "Made-up group",
    index_group: str = "Made-up index group",
) -> tuple:
    """One row of the products file. The id, the name, the description and two groups differ."""
    return (
        article_id,
        article_id[:7],
        name,
        "253",
        "Made-up type",
        product_group,
        "1010016",
        "Made-up pattern",
        # In the real file this code is written with a 0 in front, like the ids.
        "09",
        "Made-up colour",
        "4",
        "Made-up shade",
        "5",
        "Made-up main colour",
        "1676",
        "Made-up department",
        "A",
        "Made-up index",
        "1",
        index_group,
        "16",
        "Made-up section",
        "1002",
        "Made-up garment group",
        description,
    )


# What dbt can build only after the four model jobs have run: the tables in the dataset
# "ml", which the job of step 2.2, the replay of step 2.3, the what-to-show job of step 4.2
# and the job of the live lists of step 4.3 write, and everything that reads them. The first
# two give the customers a score, and the name of this setting dates from then.
NEEDS_THE_SCORES = "source:ml+"


def all_days() -> list[date]:
    return [FIRST_DAY + timedelta(days=n) for n in range((LAST_DAY - FIRST_DAY).days + 1)]


def wednesday_on_or_before(day: date) -> date:
    """The start of a Wednesday-to-Tuesday week, worked out with Python's calendar."""
    # Monday is 0 in Python, so Wednesday is 2.
    return day - timedelta(days=(day.weekday() - 2) % 7)


def fill_raw_tables(
    database: Path,
    customers: Iterable[tuple],
    products: Iterable[tuple],
    purchases: Iterable[tuple],
) -> None:
    """Create the three raw tables as the load job does: every column is text."""
    with duckdb.connect(str(database)) as bench:
        # BigQuery calls a number with decimals "float64". DuckDB calls it "double". This
        # teaches the test bench the BigQuery word, so the SQL files need no second spelling.
        bench.execute("create type float64 as double")
        bench.execute("create schema raw")
        for raw_file, rows in (
            (CUSTOMERS, customers),
            (ARTICLES, products),
            (TRANSACTIONS, purchases),
        ):
            columns = ", ".join(f'"{name}" varchar' for name in raw_file.columns)
            bench.execute(f"create table raw.{raw_file.table} ({columns})")
            marks = ", ".join("?" for _ in raw_file.columns)
            bench.executemany(f"insert into raw.{raw_file.table} values ({marks})", list(rows))


def run_dbt(
    command: str,
    database: Path,
    work: Path,
    smallest_group: int = 1,
    select: str | None = None,
    exclude: str | None = None,
) -> dict[str, str]:
    """Run dbt on the test bench. Returns the status of every table and check by its name.

    smallest_group replaces the setting of the same name in dbt_project.yml. The real tables
    say nothing about a group of fewer than ten customers. A made-up world is far smaller
    than the real data, so a test can use a smaller number. 1 switches the rule off.

    select names the one table or check to run. Without it dbt runs everything. exclude names
    what to leave out.
    """
    dbt = Path(sys.executable).with_name("dbt")
    only = ["--select", select] if select else []
    only += ["--exclude", exclude] if exclude else []
    done = subprocess.run(
        [
            str(dbt),
            command,
            "--project-dir",
            str(DBT_PROJECT),
            "--profiles-dir",
            str(DBT_PROJECT),
            "--target",
            "test_bench",
            "--target-path",
            str(work / "target"),
            "--log-path",
            str(work / "logs"),
            "--vars",
            json.dumps({"smallest_group": smallest_group}),
            *only,
        ],
        env={**os.environ, "RETAIL_TEST_BENCH": str(database)},
        capture_output=True,
        text=True,
        check=False,
    )
    results_file = work / "target" / "run_results.json"
    assert results_file.exists(), f"dbt did not get as far as running anything:\n{done.stdout}"
    results = json.loads(results_file.read_text(encoding="utf-8"))["results"]
    # "test.retail.prices_are_above_zero" becomes "prices_are_above_zero". A check that is
    # written next to a column also carries a code at the end, which is cut off here.
    return {result["unique_id"].split(".")[2]: result["status"] for result in results}


def build_with_scores(database: Path, work: Path, smallest_group: int = 1) -> dict[str, str]:
    """Build everything on the test bench, in the six parts that GitHub runs.

    1. dbt builds the clean tables, the features, the labels and every result table that
       needs no table of a model job.
    2. The job of step 2.2 compares the models on those made-up rows and writes its tables.
    3. The replay of step 2.3 lets the best model score the live weeks, then counts who
       bought in them, and writes its tables.
    4. The what-to-show job of step 4.2 makes a ranked list of products for every buyer of
       a judging week and writes its tables.
    5. The job of the live lists of step 4.3 makes a ranked list for every buyer of a live
       week and writes its tables.
    6. dbt checks the tables of the four jobs and builds the result tables that read them.

    Returns the status of every table and check of the two dbt runs, by its name.
    """
    # The jobs are loaded here and not at the top: they bring the model libraries with them,
    # and most tests do not need them.
    from retail.propensity.compare_models import run as compare_the_models
    from retail.propensity.warehouse import TestBench
    from retail.recommend.rank_products import run as rank_the_products
    from retail.replay.live_lists import run as list_for_the_live_weeks
    from retail.replay.live_weeks import run as replay_the_live_weeks

    statuses = run_dbt("build", database, work, smallest_group, exclude=NEEDS_THE_SCORES)
    bench = TestBench(database)
    try:
        with warnings.catch_warnings():
            # A made-up world is tiny, and one of the libraries remarks on that.
            warnings.filterwarnings("ignore", message="Using the fractional value max_samples")
            assert compare_the_models(bench, say=lambda line: None) == 0
            assert replay_the_live_weeks(bench, say=lambda line: None) == 0
            assert rank_the_products(bench, say=lambda line: None) == 0
            assert list_for_the_live_weeks(bench, say=lambda line: None) == 0
    finally:
        bench.close()
    statuses.update(run_dbt("build", database, work, smallest_group, select=NEEDS_THE_SCORES))
    return statuses
