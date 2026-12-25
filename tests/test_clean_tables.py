"""The clean tables, built on the local test bench from a few made-up rows.

Every customer, product and purchase in this file is made up. The rows only have the form of
the real files: the same columns, every value as text, ids of the same length. They feed no
result, no chart and no example of the project. They are here to answer two questions before
anything is sent to BigQuery:

1. Does dbt build the clean tables, and do they hold what the SQL files promise?
2. Does each check really fail when the thing it guards against happens?

The test bench is a DuckDB database in a temporary file. BigQuery stays the reference: after
every change GitHub builds the same tables from real data there.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from datetime import date, timedelta
from pathlib import Path

import duckdb
import pytest

from retail.ingest.raw_files import ARTICLES, CUSTOMERS, TRANSACTIONS

ROOT = Path(__file__).parents[1]
DBT_PROJECT = ROOT / "dbt"

# The same two days as in dbt/dbt_project.yml.
FIRST_DAY = date(2018, 9, 20)
LAST_DAY = date(2020, 9, 22)


def made_up_id(number: int) -> str:
    """A code of 64 characters, like a customer id or a postal code in the files."""
    return f"{number:064x}"


# customer_id, FN, Active, club_member_status, fashion_news_frequency, age, postal_code
MADE_UP_CUSTOMERS = [
    (made_up_id(1), "1.0", "1.0", "ACTIVE", "Regularly", "25", made_up_id(7)),
    (made_up_id(2), None, None, "PRE-CREATE", "NONE", None, made_up_id(7)),
    (made_up_id(3), None, None, None, "None", "99", made_up_id(5)),
    # Customers 4 and 5 never buy anything.
    (made_up_id(4), "1.0", None, "LEFT CLUB", "Monthly", "16", made_up_id(9)),
    (made_up_id(5), None, "1.0", "ACTIVE", None, "40", made_up_id(5)),
]


def made_up_product(article_id: str, name: str, description: str | None) -> tuple:
    """One row of the products file. Only the id, the name and the description differ."""
    return (
        article_id,
        article_id[:7],
        name,
        "253",
        "Made-up type",
        "Made-up group",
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
        "Made-up index group",
        "16",
        "Made-up section",
        "1002",
        "Made-up garment group",
        description,
    )


SHIRT_BLUE = "0100000001"
SHIRT_RED = "0100000002"
TROUSERS = "0200000001"
NEVER_BOUGHT = "0300000001"

MADE_UP_PRODUCTS = [
    made_up_product(SHIRT_BLUE, "Made-up shirt", "A shirt that does not exist."),
    made_up_product(SHIRT_RED, "Made-up shirt", "The same shirt in another colour."),
    made_up_product(TROUSERS, "Made-up trousers", None),
    made_up_product(NEVER_BOUGHT, "Made-up scarf", "Nobody buys it in these rows."),
]

HIGH_PRICE = "0.050830508474576264"
LOW_PRICE = "0.0000169491525423729"


def all_days() -> list[date]:
    return [FIRST_DAY + timedelta(days=n) for n in range((LAST_DAY - FIRST_DAY).days + 1)]


def made_up_purchases() -> list[tuple]:
    """t_dat, customer_id, article_id, price, sales_channel_id."""
    one, two, three = made_up_id(1), made_up_id(2), made_up_id(3)
    # Customer 1 buys one blue shirt on every single day. So every day and every week of the
    # two years appears, and the weeks can be compared with a calendar.
    rows = [(day.isoformat(), one, SHIRT_BLUE, "0.01", "2") for day in all_days()]
    rows += [
        # Customer 2 buys three pairs of the same trousers on the last day: three equal rows.
        ("2020-09-22", two, TROUSERS, HIGH_PRICE, "1"),
        ("2020-09-22", two, TROUSERS, HIGH_PRICE, "1"),
        ("2020-09-22", two, TROUSERS, HIGH_PRICE, "1"),
        # And a red shirt on the Wednesday before. That is the same week.
        ("2020-09-16", two, SHIRT_RED, LOW_PRICE, "2"),
        # Customer 3 buys on a Tuesday, which is the last day of the week before ...
        ("2020-09-15", three, SHIRT_RED, HIGH_PRICE, "1"),
        # ... and on the two sides of the first change of week in the data.
        ("2018-09-25", three, SHIRT_BLUE, HIGH_PRICE, "2"),
        ("2018-09-26", three, SHIRT_BLUE, HIGH_PRICE, "2"),
    ]
    return rows


def wednesday_on_or_before(day: date) -> date:
    """The start of a Wednesday-to-Tuesday week, worked out with Python's calendar."""
    # Monday is 0 in Python, so Wednesday is 2.
    return day - timedelta(days=(day.weekday() - 2) % 7)


def fill_raw_tables(database: Path) -> None:
    """Create the three raw tables as the load job does: every column is text."""
    with duckdb.connect(str(database)) as bench:
        # BigQuery calls a number with decimals "float64". DuckDB calls it "double". This
        # teaches the test bench the BigQuery word, so the SQL files need no second spelling.
        bench.execute("create type float64 as double")
        bench.execute("create schema raw")
        for raw_file, rows in (
            (CUSTOMERS, MADE_UP_CUSTOMERS),
            (ARTICLES, MADE_UP_PRODUCTS),
            (TRANSACTIONS, made_up_purchases()),
        ):
            columns = ", ".join(f'"{name}" varchar' for name in raw_file.columns)
            bench.execute(f"create table raw.{raw_file.table} ({columns})")
            marks = ", ".join("?" for _ in raw_file.columns)
            bench.executemany(f"insert into raw.{raw_file.table} values ({marks})", rows)


def run_dbt(command: str, database: Path, work: Path) -> dict[str, str]:
    """Run dbt on the test bench. Returns the status of every table and check by its name."""
    dbt = Path(sys.executable).with_name("dbt")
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


@pytest.fixture(scope="module")
def built(tmp_path_factory) -> tuple[Path, dict[str, str]]:
    """The test bench after "dbt build": every table built and every check run, once."""
    work = tmp_path_factory.mktemp("bench")
    database = work / "bench.duckdb"
    fill_raw_tables(database)
    return database, run_dbt("build", database, work)


@pytest.fixture
def bench(built):
    database, _ = built
    with duckdb.connect(str(database), read_only=True) as connection:
        yield connection


def test_everything_builds_and_every_check_passes(built):
    _, statuses = built
    assert {name for name, status in statuses.items() if status not in ("success", "pass")} == set()
    for table in ("dim_customers", "dim_articles", "fct_purchases", "fct_customer_week"):
        assert statuses[table] == "success"
    # 14 checks are queries of their own, in dbt/tests.
    own_checks = {path.stem for path in (DBT_PROJECT / "tests").glob("*.sql")}
    assert len(own_checks) == 14
    assert own_checks <= set(statuses)


def test_no_purchase_is_lost_and_equal_rows_stay(bench):
    raw_rows = bench.execute("select count(*) from raw.transactions_train").fetchone()[0]
    assert raw_rows == len(all_days()) + 7
    assert bench.execute("select count(*) from marts.fct_purchases").fetchone()[0] == raw_rows
    three_equal_rows = bench.execute(
        "select count(*) from marts.fct_purchases where customer_key = 2 and article_id = 200000001"
    ).fetchone()[0]
    assert three_equal_rows == 3


def test_every_day_gets_the_wednesday_of_its_week(bench):
    found = dict(
        bench.execute(
            "select distinct purchase_date, week_start from marts.fct_purchases"
        ).fetchall()
    )
    assert found == {day: wednesday_on_or_before(day) for day in all_days()}
    # 104 full weeks, and the six days before them.
    assert len(set(found.values())) == 105
    assert found[LAST_DAY] == date(2020, 9, 16)
    assert found[FIRST_DAY] == date(2018, 9, 19)


def test_customers_get_short_keys_and_proper_types(bench):
    rows = bench.execute(
        "select customer_key, customer_id, fn_flag, active_flag, club_member_status, "
        "fashion_news_frequency, age, postal_code_key from marts.dim_customers order by 1"
    ).fetchall()
    assert rows == [
        (1, made_up_id(1), True, True, "ACTIVE", "REGULARLY", 25, 2),
        (2, made_up_id(2), False, False, "PRE-CREATE", "NONE", None, 2),
        (3, made_up_id(3), False, False, None, "NONE", 99, 1),
        (4, made_up_id(4), True, False, "LEFT CLUB", "MONTHLY", 16, 3),
        (5, made_up_id(5), False, True, "ACTIVE", None, 40, 1),
    ]


def test_products_get_numbers_for_ids_and_codes(bench):
    rows = bench.execute(
        "select article_id, product_code, prod_name, colour_group_code, detail_desc "
        "from marts.dim_articles order by 1"
    ).fetchall()
    assert rows == [
        (100000001, 100000, "Made-up shirt", 9, "A shirt that does not exist."),
        (100000002, 100000, "Made-up shirt", 9, "The same shirt in another colour."),
        (200000001, 200000, "Made-up trousers", 9, None),
        (300000001, 300000, "Made-up scarf", 9, "Nobody buys it in these rows."),
    ]


def test_customer_weeks_add_up_the_purchases_of_a_week(bench):
    rows = bench.execute(
        "select customer_key, week_start, pieces, shopping_days, different_articles, spend, "
        "pieces_channel_1, pieces_channel_2 from marts.fct_customer_week "
        "where customer_key in (2, 3) order by 1, 2"
    ).fetchall()
    high, low = float(HIGH_PRICE), float(LOW_PRICE)
    assert rows == [
        # Customer 2: three pairs of trousers on Tuesday and a shirt on the Wednesday before.
        (2, date(2020, 9, 16), 4, 2, 2, pytest.approx(3 * high + low), 3, 1),
        # Customer 3: the first, short week, the week after it, and one week in 2020.
        (3, date(2018, 9, 19), 1, 1, 1, pytest.approx(high), 0, 1),
        (3, date(2018, 9, 26), 1, 1, 1, pytest.approx(high), 0, 1),
        (3, date(2020, 9, 9), 1, 1, 1, pytest.approx(high), 1, 0),
    ]
    # Customer 1 bought on every day: six days in the first week, seven in every other week.
    days_per_week = bench.execute(
        "select shopping_days, count(*) from marts.fct_customer_week "
        "where customer_key = 1 group by 1 order by 1"
    ).fetchall()
    assert days_per_week == [(6, 1), (7, 104)]
    # Customers 4 and 5 bought nothing, so they have no row.
    assert bench.execute(
        "select count(*) from marts.fct_customer_week where customer_key in (4, 5)"
    ).fetchone() == (0,)


# One fault for every check that is a query of its own, and for three kinds of the short
# checks. Each line breaks one rule in the finished tables or in the raw tables.
FAULTS = {
    "clean_purchases_equal_the_raw_purchases": (
        # One of the three equal rows disappears from the clean purchases.
        "delete from marts.fct_purchases where rowid = (select min(rowid) from "
        "marts.fct_purchases where customer_key = 2 and article_id = 200000001)"
    ),
    "customer_weeks_add_up_to_the_purchases": (
        "update marts.fct_customer_week set pieces = pieces + 1, pieces_channel_2 = "
        "pieces_channel_2 + 1 where customer_key = 3 and week_start = date '2018-09-26'"
    ),
    "customer_weeks_have_one_row_per_customer_and_week": (
        "insert into marts.fct_customer_week select * from marts.fct_customer_week "
        "where customer_key = 3 and week_start = date '2020-09-09'"
    ),
    "customer_week_figures_fit_together": (
        "update marts.fct_customer_week set shopping_days = 8 "
        "where customer_key = 3 and week_start = date '2018-09-19'"
    ),
    "weeks_run_from_wednesday_to_tuesday": (
        "update marts.fct_purchases set week_start = week_start + 1 "
        "where customer_key = 3 and purchase_date = date '2020-09-15'"
    ),
    "purchases_start_and_end_on_the_expected_days": (
        "delete from marts.fct_purchases where purchase_date = date '2018-09-20'"
    ),
    "prices_are_above_zero": (
        "update marts.fct_purchases set price = 0 "
        "where customer_key = 3 and purchase_date = date '2018-09-25'"
    ),
    "clean_customers_equal_the_raw_customers": (
        "update marts.dim_customers set fashion_news_frequency = 'MONTHLY' where customer_key = 2"
    ),
    "postal_code_keys_stand_for_one_postal_code_each": (
        "update marts.dim_customers set postal_code_key = 3 where customer_key = 1"
    ),
    "ages_are_between_16_and_99": (
        "update marts.dim_customers set age = 15 where customer_key = 4"
    ),
    "clean_products_equal_the_raw_products": (
        # Two columns are swapped, as could happen when the table is written by hand.
        "update marts.dim_articles set department_no = section_no, section_no = department_no"
    ),
    "product_codes_are_the_start_of_the_product_ids": (
        "update marts.dim_articles set product_code = 100001 where article_id = 100000002"
    ),
    "only_the_description_of_a_product_may_be_missing": (
        "update marts.dim_articles set prod_name = null where article_id = 300000001"
    ),
    "raw_article_ids_have_ten_digits": (
        "update raw.articles set article_id = '300000001' where article_id = '0300000001'"
    ),
    # Three of the short checks that are written next to a column.
    "source_accepted_values_raw_customers_FN__1_0": (
        f"update raw.customers set \"FN\" = '0.0' where customer_id = '{made_up_id(3)}'"
    ),
    "relationships_fct_customer_week_customer_key__customer_key__ref_dim_customers_": (
        "update marts.fct_customer_week set customer_key = 77 "
        "where customer_key = 3 and week_start = date '2018-09-26'"
    ),
    "accepted_values_fct_purchases_sales_channel_id__False__1__2": (
        "update marts.fct_purchases set sales_channel_id = 3 "
        "where customer_key = 2 and purchase_date = date '2020-09-16'"
    ),
}


def test_every_check_fails_when_its_rule_is_broken(built, tmp_path):
    database, statuses_before = built
    assert set(FAULTS) <= set(statuses_before), "a check was renamed: update FAULTS"
    own_checks = {path.stem for path in (DBT_PROJECT / "tests").glob("*.sql")}
    assert own_checks <= set(FAULTS), "a check in dbt/tests has no fault yet: add one to FAULTS"
    broken = tmp_path / "broken.duckdb"
    shutil.copy(database, broken)
    with duckdb.connect(str(broken)) as bench:
        for fault in FAULTS.values():
            bench.execute(fault)

    statuses = run_dbt("test", broken, tmp_path)

    assert {name: statuses[name] for name in FAULTS} == dict.fromkeys(FAULTS, "fail")
    # The faults are small. Most of the checks have nothing to do with them and still pass.
    assert sum(status == "pass" for status in statuses.values()) >= 10
