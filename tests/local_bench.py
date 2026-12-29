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
from collections.abc import Iterable, Sequence
from datetime import date, timedelta
from pathlib import Path

import duckdb

from retail.discount.voucher_test import COLUMNS as VOUCHER_COLUMNS
from retail.discount.voucher_test import FACTS, RANDOM_PART, TARGETED_PART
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


# What dbt can build only after the seven model jobs have run: the tables in the dataset
# "ml", which the job of step 2.2, the replay of step 2.3, the what-to-show job of step 4.2,
# the job of the live lists of step 4.3, the two jobs of the final list of step 5.1 and the
# job of the voucher rule of step 3.2 write, and everything that reads them. The first two
# give the customers a score, and the name of this setting dates from then.
NEEDS_THE_SCORES = "source:ml+"


def all_days() -> list[date]:
    return [FIRST_DAY + timedelta(days=n) for n in range((LAST_DAY - FIRST_DAY).days + 1)]


def wednesday_on_or_before(day: date) -> date:
    """The start of a Wednesday-to-Tuesday week, worked out with Python's calendar."""
    # Monday is 0 in Python, so Wednesday is 2.
    return day - timedelta(days=(day.weekday() - 2) % 7)


# The dataset of the voucher test of stage 3. It is another company's data, so it has a
# dataset of its own, also on the test bench.
VOUCHER_TEST_DATASET = "raw_voucher_test"
# One customer of the random part of a made-up voucher test: whether they got a voucher,
# whether they responded, and their 83 facts.
VoucherCustomer = tuple[int, int, Sequence[object]]


def made_up_facts(number: int) -> list[float]:
    """83 made-up facts about the customer with this number. Every fact has a pattern of its own.

    The last fact is the same for everybody, as a fact in a real file can be.
    """
    facts = [((number * (place + 3) + place) % (place % 7 + 4)) / 4 for place in range(len(FACTS))]
    facts[-1] = 1.0
    return facts


def voucher_rows(customers: Iterable[VoucherCustomer]) -> list[tuple[str, ...]]:
    """Rows of the random part as the load job writes them: 86 columns, every value as text."""
    return [
        (str(number), str(responded), str(got_voucher), *(repr(float(fact)) for fact in facts))
        for number, (got_voucher, responded, facts) in enumerate(customers)
    ]


def voucher_groups(
    with_voucher: int, with_voucher_responded: int, without: int, without_responded: int
) -> list[tuple[int, int]]:
    """Customers of a made-up voucher test, by the sizes of the four groups."""
    customers = [(1, 1)] * with_voucher_responded
    customers += [(1, 0)] * (with_voucher - with_voucher_responded)
    customers += [(0, 1)] * without_responded
    customers += [(0, 0)] * (without - without_responded)
    return customers


def made_up_voucher_test() -> tuple[list[tuple[str, ...]], list[tuple[str, ...]]]:
    """A small made-up voucher test: the rows of the random part and of the targeted part.

    Every group has at least ten customers who responded and ten who did not, so that the
    rule on small groups hides nothing of it. It feeds no result of the project.
    """
    random_part = voucher_rows(
        (got_voucher, responded, made_up_facts(number))
        for number, (got_voucher, responded) in enumerate(voucher_groups(24, 12, 22, 10))
    )
    targeted_part = [
        (str(number), str(responded), str(got_voucher))
        for number, (got_voucher, responded) in enumerate(voucher_groups(30, 20, 40, 10))
    ]
    return random_part, targeted_part


def fill_raw_tables(
    database: Path,
    customers: Iterable[tuple],
    products: Iterable[tuple],
    purchases: Iterable[tuple],
    voucher_test: tuple[Iterable[tuple], Iterable[tuple]] | None = None,
) -> None:
    """Create the raw tables as the two load jobs do: every column is text.

    The three H&M tables go into the dataset "raw". The two tables of the voucher test go
    into a dataset of their own. voucher_test holds the rows of its random part, with all
    86 columns, and of its targeted part, with three. Without it the bench gets the small
    made-up voucher test of made_up_voucher_test.
    """
    random_part, targeted_part = voucher_test or made_up_voucher_test()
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
            rows = list(rows)
            # A test of the voucher test alone needs no customer of H&M at all.
            if rows:
                marks = ", ".join("?" for _ in raw_file.columns)
                bench.executemany(f"insert into raw.{raw_file.table} values ({marks})", rows)
        bench.execute(f"create schema {VOUCHER_TEST_DATASET}")
        for part, names, rows in (
            (RANDOM_PART, VOUCHER_COLUMNS, random_part),
            (TARGETED_PART, TARGETED_PART.loaded, targeted_part),
        ):
            columns = ", ".join(f'"{name}" varchar' for name in names)
            bench.execute(f"create table {VOUCHER_TEST_DATASET}.{part.table} ({columns})")
            rows = list(rows)
            if rows:
                marks = ", ".join("?" for _ in names)
                bench.executemany(
                    f"insert into {VOUCHER_TEST_DATASET}.{part.table} values ({marks})", rows
                )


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
    """Build everything on the test bench, in the nine parts that GitHub runs.

    1. dbt builds the clean tables, the features, the labels and every result table that
       needs no table of a model job.
    2. The job of step 2.2 compares the models on those made-up rows and writes its tables.
    3. The replay of step 2.3 lets the best model score the live weeks, then counts who
       bought in them, and writes its tables.
    4. The what-to-show job of step 4.2 makes a ranked list of products for every buyer of
       a judging week and writes its tables.
    5. The job of the live lists of step 4.3 makes a ranked list for every buyer of a live
       week and writes its tables.
    6. The first job of the final list of step 5.1 puts every customer of the list in the
       order of the best model, for the week after the data ends.
    7. The second job of the final list makes a ranked list of products for each of them.
    8. The job of step 3.2 learns the yes or no rule on the made-up voucher test, which has
       nothing to do with the made-up customers of H&M, and scores its customers.
    9. dbt checks the tables of the seven jobs and builds the tables that read them.

    Returns the status of every table and check of the two dbt runs, by its name.
    """
    # The jobs are loaded here and not at the top: they bring the model libraries with them,
    # and most tests do not need them.
    from retail.discount.learn_voucher_rule import run as learn_the_voucher_rule
    from retail.final_list.list_products import run as list_the_final_products
    from retail.final_list.order_customers import run as order_the_final_customers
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
            assert order_the_final_customers(bench, say=lambda line: None) == 0
            assert list_the_final_products(bench, say=lambda line: None) == 0
            assert learn_the_voucher_rule(bench, say=lambda line: None) == 0
    finally:
        bench.close()
    statuses.update(run_dbt("build", database, work, smallest_group, select=NEEDS_THE_SCORES))
    return statuses
