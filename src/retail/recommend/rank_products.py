"""The what-to-show job of step 4.2: a ranked list of twelve products for each buyer.

    uv run python -m retail.recommend.rank_products --target bigquery

Step 4.1 made two lists of products by one rule each. This job makes a third one, "the
ranked list", in the six stages of plan.py: it gathers products from three sources, adds
what is known about each, drops what is no longer sold, lets a model give each one a chance
of being bought, and keeps the twelve with the highest chance.

What it does, in this order:

1. It reads the products, every purchase before the last week of the lists, and who bought
   in each week of the lists. It never reads what was bought in the last week of the lists
   or in a live week, and of the weeks of the lists it uses only what lies before each one.
2. For every week to learn from, the 28 weeks before the weeks of the lists, it gathers the
   candidates of the week's buyers and reads which of them were bought in the week. The
   model learns from that.
3. For every week of the lists, the 12 judging weeks of stage 2, it gathers the candidates
   of the week's buyers from what was known before the week, and the model puts them in
   order. The first twelve are the list. Nothing about what was bought in that week is read.
4. It writes the lists and says what it did.

What it writes: three tables in the dataset "ml" (dbt/models/ml/sources.yml describes them).

    recommendations         one row per buyer and week of the lists, with the twelve products
    recommendation_inputs   one row per input of the model: how much the model uses it
    recommendation_run      one row about the run: what the model learned from, the libraries

The job does not count a single hit. dbt does that afterwards, in SQL: it compares the lists
with what the customers bought (dbt/models/reporting, the tables that start with "ranked").

The job prints how many rows it read and how long each part took. It prints nothing about
how good the list is, and it could not: it never reads what was bought in a week of the
lists. The log of a public repository is public, and a result is shown only after its table
has passed the checks.

If nothing has changed since the last run, the job does nothing. It works out one short code
from its own program and the versions of the libraries, and one from what it would read.
"--run-again" runs it anyway.

Every rule in this file was written down before the job ran on real data for the first time
(docs/decisions.md, "Step 4.2"). Changing one after a result is known is a new decision of
the owner, and the page of the step has to say so.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import sys
import threading
import time
from collections.abc import Callable
from datetime import date
from pathlib import Path

import numpy as np

from retail.propensity.compare_models import JobError, code_of_the_recipe, columns_of
from retail.propensity.warehouse import (
    DAY,
    TEXT,
    WHOLE_NUMBER,
    Warehouse,
    as_table,
    day,
    the_warehouse,
    unpacked,
)
from retail.recommend.pipeline import (
    GROUPS,
    INPUT_NAMES,
    INPUTS,
    NO_PRODUCT,
    Products,
    Purchases,
    chances,
    gather_candidates,
    still_on_sale,
    the_lists,
    the_products,
    the_purchases,
    to_learn_from,
    train,
    was_bought,
)
from retail.recommend.plan import (
    FIRST_DAY_OF_DATA,
    LIST_PLACES,
    TREES,
    Weeks,
    day_number,
    the_weeks,
)
from retail.reports.answers import fingerprint

# The tables the job writes.
LISTS = "recommendations"
MODEL_INPUTS = "recommendation_inputs"
RUN = "recommendation_run"
TABLES = (LISTS, MODEL_INPUTS, RUN)

# The columns of the twelve places of a list: product_01 to product_12.
PLACES = tuple(f"product_{place:02d}" for place in range(1, LIST_PLACES + 1))
LIBRARIES = ("numpy", "lightgbm")
THE_MODEL = "LightGBM"

# Every column of every table the job writes, and what it holds. dbt/models/ml/sources.yml
# describes the same columns in words, and a test makes sure that the two lists agree.
COLUMNS = {
    LISTS: {
        "week_start": DAY,
        "customer_key": WHOLE_NUMBER,
        **dict.fromkeys(PLACES, WHOLE_NUMBER),
    },
    MODEL_INPUTS: {
        "input_order": WHOLE_NUMBER,
        "input_name": TEXT,
        "group_order": WHOLE_NUMBER,
        "group_name": TEXT,
        "splits": WHOLE_NUMBER,
        "gain": WHOLE_NUMBER,
    },
    RUN: {
        "run_on": DAY,
        "recipe_fingerprint": TEXT,
        "inputs_fingerprint": TEXT,
        "model": TEXT,
        "trees": WHOLE_NUMBER,
        "first_training_week": DAY,
        "last_training_week": DAY,
        "training_customer_weeks": WHOLE_NUMBER,
        "training_candidates": WHOLE_NUMBER,
        "training_candidates_bought": WHOLE_NUMBER,
        "candidates_learned_from": WHOLE_NUMBER,
        "first_list_week": DAY,
        "last_list_week": DAY,
        "lists": WHOLE_NUMBER,
        "candidates_of_the_lists": WHOLE_NUMBER,
        "lists_fingerprint": TEXT,
        **{f"version_of_{library}": TEXT for library in LIBRARIES},
    },
}
WHAT_IT_HOLDS = {
    LISTS: (
        "The ranked list of step 4.2: for each customer who bought in a judging week, the "
        "twelve products that the model put first, made from purchases before the week. "
        "The what-to-show job wrote it."
    ),
    MODEL_INPUTS: (
        "What the model of the ranked list of step 4.2 is told about a candidate, and how "
        "much it uses each input: how often it split on it and how much that helped."
    ),
    RUN: (
        "One row about the last run of the what-to-show job of step 4.2: when it ran, the "
        "codes of its program and of what it read, and what the model learned from."
    ),
}

# The files that decide what the job writes. A change to one of them makes the job run again.
THE_PROGRAM = ("pipeline.py", "plan.py", "rank_products.py")

# The purchases travel in groups of this many customer numbers, and the buyers of a week in
# groups of this many, each group as one row of long pieces of text (see warehouse.py of the
# likely-buyer job, which reads its features in the same way).
CUSTOMERS_IN_A_GROUP_OF_PURCHASES = 1_000
CUSTOMERS_IN_A_GROUP_OF_BUYERS = 10_000


# ----------------------------------------------------------------------------------------
# Reading
# ----------------------------------------------------------------------------------------


def query_for_products(marts: str) -> str:
    """Every product with the three codes that say what kind of product it is."""
    return (
        f"select article_id, product_code, product_type_no, department_no from {marts}.dim_articles"
    )


def purchases_before(marts: str, first_day_not_read: date) -> str:
    """The purchases that the job may read: one row per piece, before the given day."""
    return (
        "select customer_key, article_id, purchase_date "
        f"from {marts}.fct_purchases where purchase_date < {day(first_day_not_read)}"
    )


def query_for_packed_purchases(marts: str, first_day_not_read: date) -> str:
    """The purchases before a day, one packed row per group of customers.

    A day travels as a whole number: the year times 1000 plus the day of the year, which
    both BigQuery and DuckDB write in the same way.
    """
    in_order = "order by purchases.customer_key, purchases.purchase_date, purchases.article_id"

    def packed(value: str) -> str:
        return f"string_agg(cast({value} as string), ',' {in_order})"

    year_and_day = (
        "extract(year from purchases.purchase_date) * 1000 "
        "+ extract(dayofyear from purchases.purchase_date)"
    )
    return f"""
        select
            cast(floor(purchases.customer_key / {CUSTOMERS_IN_A_GROUP_OF_PURCHASES}) as int64)
                as customer_group,
            count(*) as pieces,
            {packed("purchases.customer_key")} as customer_keys,
            {packed("purchases.article_id")} as article_ids,
            {packed(year_and_day)} as days
        from ({purchases_before(marts, first_day_not_read)}) as purchases
        group by 1
    """


def buyers_of(marts: str, first_week: date, last_week: date) -> str:
    """Who bought in each of some weeks. fct_customer_week has a row only for a buyer."""
    return (
        f"select week_start, customer_key from {marts}.fct_customer_week "
        f"where week_start between {day(first_week)} and {day(last_week)}"
    )


def query_for_packed_buyers(marts: str, first_week: date, last_week: date) -> str:
    """The buyers of some weeks, one packed row per week and group of customers.

    The query names who bought in a week and nothing about what they bought.
    """
    return f"""
        select
            buyers.week_start,
            cast(floor(buyers.customer_key / {CUSTOMERS_IN_A_GROUP_OF_BUYERS}) as int64)
                as customer_group,
            count(*) as customers,
            string_agg(cast(buyers.customer_key as string), ',' order by buyers.customer_key)
                as customer_keys
        from ({buyers_of(marts, first_week, last_week)}) as buyers
        group by 1, 2
    """


def days_since_the_first_day(year_and_day: np.ndarray) -> np.ndarray:
    """Turn "year times 1000 plus day of the year" into days since the first day of the data."""
    years = year_and_day // 1000
    found = np.zeros(len(year_and_day), dtype=np.int64)
    for year in np.unique(years):
        new_year = (date(int(year), 1, 1) - FIRST_DAY_OF_DATA).days
        of_year = years == year
        found[of_year] = new_year + year_and_day[of_year] % 1000 - 1
    return found


def read_products(warehouse: Warehouse) -> Products:
    rows = warehouse.ask(query_for_products(warehouse.marts))
    if not rows:
        raise JobError("The products table is empty.")
    columns = [np.array(column, dtype=np.int64) for column in zip(*rows, strict=True)]
    return the_products(*columns)


def read_purchases(
    warehouse: Warehouse, products: Products, first_day_not_read: date, say: Callable[[str], None]
) -> Purchases:
    """Read every piece bought before a day. Nothing from that day on reaches the job."""
    started = time.monotonic()
    pieces: list[tuple[np.ndarray, np.ndarray, np.ndarray]] = []
    lock = threading.Lock()

    def take(row: tuple) -> None:
        how_many = int(row[1])
        customer_keys, article_ids, days = unpacked(row[2]), unpacked(row[3]), unpacked(row[4])
        if not len(customer_keys) == len(article_ids) == len(days) == how_many:
            raise JobError("A group of purchases arrived in another form than it was asked for.")
        with lock:
            pieces.append((customer_keys, article_ids, days))

    warehouse.packed(query_for_packed_purchases(warehouse.marts, first_day_not_read), take)
    if not pieces:
        raise JobError("There is no purchase to read.")
    customer_keys, article_ids, days = (
        np.concatenate(column) for column in zip(*pieces, strict=True)
    )
    days = days_since_the_first_day(days)
    if days.max() >= day_number(first_day_not_read):
        raise JobError("A purchase arrived from a day that the job must not read.")
    purchases = the_purchases(customer_keys, article_ids, days, products)
    say(
        f"Read {len(products):,} products and {len(days):,} purchases from before "
        f"{first_day_not_read} in {time.monotonic() - started:.0f} seconds"
    )
    return purchases


def read_buyers(
    warehouse: Warehouse, weeks: tuple[date, ...], say: Callable[[str], None]
) -> dict[date, np.ndarray]:
    """For each week of the lists: the customers who bought in it, in the order of their numbers."""
    started = time.monotonic()
    groups: dict[date, list[np.ndarray]] = {week: [] for week in weeks}
    lock = threading.Lock()

    def take(row: tuple) -> None:
        week, how_many, customer_keys = row[0], int(row[2]), unpacked(row[3])
        if week not in groups or len(customer_keys) != how_many:
            raise JobError("A group of buyers arrived in another form than it was asked for.")
        with lock:
            groups[week].append(customer_keys)

    warehouse.packed(query_for_packed_buyers(warehouse.marts, weeks[0], weeks[-1]), take)
    buyers = {
        week: np.sort(np.concatenate(found)) if found else np.zeros(0, dtype=np.int64)
        for week, found in groups.items()
    }
    say(
        f"Read who bought in {len(weeks)} weeks of the lists: "
        f"{sum(len(found) for found in buyers.values()):,} buyers, "
        f"in {time.monotonic() - started:.0f} seconds"
    )
    return buyers


# ----------------------------------------------------------------------------------------
# Learning, then the lists
# ----------------------------------------------------------------------------------------


def learn(
    purchases: Purchases, products: Products, weeks: Weeks, say: Callable[[str], None]
) -> tuple[object, dict]:
    """Let the model learn from the buyers of the weeks to learn from.

    For each of those weeks the candidates of its buyers are gathered from what was known
    before the week, and then it is read which of them were bought in the week.
    """
    started = time.monotonic()
    inputs, answers = [], []
    buyers_so_far = candidates_so_far = bought_so_far = 0
    for week in weeks.to_learn_from:
        cut_off = day_number(week)
        buyers = np.unique(purchases.customer[purchases.between(cut_off, cut_off + 7)])
        candidates = still_on_sale(gather_candidates(purchases, products, cut_off, buyers))
        bought = was_bought(purchases, products, cut_off, candidates)
        chosen = to_learn_from(cut_off, candidates, products, bought)
        inputs.append(candidates.inputs[chosen])
        answers.append(bought[chosen])
        buyers_so_far += len(buyers)
        candidates_so_far += len(candidates)
        bought_so_far += int(bought.sum())
    say(
        f"Gathered the candidates of {len(weeks.to_learn_from)} weeks to learn from in "
        f"{time.monotonic() - started:.0f} seconds: {buyers_so_far:,} buyers, "
        f"{candidates_so_far:,} candidates"
    )
    inputs, answers = np.concatenate(inputs), np.concatenate(answers)
    if len(answers) == 0:
        raise JobError("There is no candidate to learn from.")
    started = time.monotonic()
    model = train(inputs, answers)
    # No number of rows here: with the candidates above it would tell how many were bought.
    say(f"The model learned in {time.monotonic() - started:.0f} seconds")
    facts = {
        "model": THE_MODEL,
        "trees": TREES,
        "first_training_week": weeks.to_learn_from[0],
        "last_training_week": weeks.to_learn_from[-1],
        "training_customer_weeks": buyers_so_far,
        "training_candidates": candidates_so_far,
        "training_candidates_bought": bought_so_far,
        "candidates_learned_from": len(answers),
    }
    return model, facts


def make_the_lists(
    model,
    purchases: Purchases,
    products: Products,
    buyers: dict[date, np.ndarray],
    say: Callable[[str], None],
) -> tuple[dict[str, np.ndarray], dict]:
    """For every week of the lists and every buyer of it: the twelve products of the list.

    Everything here comes from purchases before the week. What was bought in the week is
    not read: this function has no way to ask for it.
    """
    started = time.monotonic()
    weeks_of_rows, customers, lists, how_many_candidates = [], [], [], 0
    for week, buyers_of_week in buyers.items():
        cut_off = day_number(week)
        candidates = still_on_sale(gather_candidates(purchases, products, cut_off, buyers_of_week))
        lists.append(the_lists(candidates, chances(model, candidates), products))
        customers.append(buyers_of_week)
        weeks_of_rows.append(np.full(len(buyers_of_week), np.datetime64(week, "D")))
        how_many_candidates += len(candidates)
    customers, lists = np.concatenate(customers), np.concatenate(lists)
    # A word stands in front, so that the code can never be read as a number.
    code = "lists-" + hashlib.sha256(customers.tobytes() + lists.tobytes()).hexdigest()[:16]
    columns = {
        "week_start": np.concatenate(weeks_of_rows),
        "customer_key": customers,
        # A place without a product is left empty in the table.
        **{
            name: np.ma.masked_equal(lists[:, place], NO_PRODUCT)
            for place, name in enumerate(PLACES)
        },
    }
    say(
        f"Made {len(customers):,} lists for {len(buyers)} weeks in "
        f"{time.monotonic() - started:.0f} seconds. The lists are fixed now."
    )
    facts = {
        "first_list_week": min(buyers),
        "last_list_week": max(buyers),
        "lists": len(customers),
        "candidates_of_the_lists": how_many_candidates,
        "lists_fingerprint": code,
    }
    return columns, facts


def what_the_model_uses(model) -> dict[str, list]:
    """For each input: how often the model split on it, and how much that helped in all.

    "Gain" is LightGBM's own measure: how much better the model fitted what it learned from
    after each split on the input, added up. It is rounded to a whole number here.
    """
    splits = model.feature_importance(importance_type="split")
    gain = model.feature_importance(importance_type="gain")
    return {
        "input_order": list(range(1, len(INPUT_NAMES) + 1)),
        # In words, as a page shows it: "own pieces" for own_pieces.
        "input_name": [name.replace("_", " ") for name in INPUT_NAMES],
        "group_order": [GROUPS.index(INPUTS[name]) + 1 for name in INPUT_NAMES],
        "group_name": [INPUTS[name] for name in INPUT_NAMES],
        "splits": [int(number) for number in splits],
        "gain": [int(round(float(number))) for number in gain],
    }


# ----------------------------------------------------------------------------------------
# Has anything changed since the last run?
# ----------------------------------------------------------------------------------------


def first_day_not_read(weeks: Weeks) -> date:
    """The first day of the last week of the lists. The job reads no purchase from it on."""
    return weeks.of_the_lists[-1]


def code_of_the_job() -> str:
    """A short code worked out from the program of this job and the versions of the libraries."""
    return code_of_the_recipe(Path(__file__).parent, THE_PROGRAM)


def code_of_what_is_read(warehouse: Warehouse, weeks: Weeks) -> str:
    """A short code worked out from everything that decides the lists.

    These are the weeks, the products, the purchases before the last week of the lists, and
    who bought in the weeks of the lists.
    """
    the_weeks_themselves = " ".join(
        week.isoformat() for week in weeks.to_learn_from + weeks.of_the_lists
    )
    products = warehouse.code_of(query_for_products(warehouse.marts))
    purchases = warehouse.code_of(purchases_before(warehouse.marts, first_day_not_read(weeks)))
    buyers = warehouse.code_of(
        buyers_of(warehouse.marts, weeks.of_the_lists[0], weeks.of_the_lists[-1])
    )
    return fingerprint(f"{the_weeks_themselves} {products} {purchases} {buyers}")


def nothing_changed(warehouse: Warehouse, recipe: str, what_is_read: str) -> bool:
    """True if the stored tables are what a new run would write."""
    if not set(TABLES) <= warehouse.tables_of_the_job():
        return False
    last = warehouse.ask(f"select recipe_fingerprint, inputs_fingerprint from {warehouse.ml}.{RUN}")
    return last == [(recipe, what_is_read)]


# ----------------------------------------------------------------------------------------
# The whole job
# ----------------------------------------------------------------------------------------


def run(
    warehouse: Warehouse,
    say: Callable[[str], None] = print,
    run_again: bool = False,
    today: date | None = None,
) -> int:
    weeks = the_weeks()
    recipe = code_of_the_job()
    what_is_read = code_of_what_is_read(warehouse, weeks)
    if not run_again and nothing_changed(warehouse, recipe, what_is_read):
        say(
            "Nothing has changed since the last run: the same program, the same libraries, "
            "the same products, purchases and buyers. The stored tables are kept."
        )
        return 0

    started = time.monotonic()
    learn_from, of_the_lists = weeks.to_learn_from, weeks.of_the_lists
    say(
        f"The ranked list: the model learns from the buyers of {len(learn_from)} weeks, "
        f"{learn_from[0]} to {learn_from[-1]}, and then makes a list for every buyer of the "
        f"{len(of_the_lists)} weeks from {of_the_lists[0]}."
    )
    products = read_products(warehouse)
    purchases = read_purchases(warehouse, products, first_day_not_read(weeks), say)
    buyers = read_buyers(warehouse, of_the_lists, say)
    model, facts_of_the_model = learn(purchases, products, weeks, say)
    lists, facts_of_the_lists = make_the_lists(model, purchases, products, buyers, say)

    run_row = {
        "run_on": today or date.today(),
        "recipe_fingerprint": recipe,
        "inputs_fingerprint": what_is_read,
        **facts_of_the_model,
        **facts_of_the_lists,
        # The name stands in front, so that a version like 2.5 is never read as a number.
        **{
            f"version_of_{library}": f"{library} {importlib.metadata.version(library)}"
            for library in LIBRARIES
        },
    }
    writing = time.monotonic()
    tables = {
        LISTS: lists,
        MODEL_INPUTS: what_the_model_uses(model),
        # This table is written last. If the job stops before, the next run starts over.
        RUN: columns_of([run_row]),
    }
    for table in TABLES:
        warehouse.write(table, WHAT_IT_HOLDS[table], as_table(tables[table], COLUMNS[table]))
    say(
        f"Wrote {len(TABLES)} tables to the dataset {warehouse.ml} in "
        f"{time.monotonic() - writing:.0f} seconds. The whole job took "
        f"{(time.monotonic() - started) / 60:.0f} minutes."
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Make the ranked list of products.")
    parser.add_argument(
        "--target",
        required=True,
        choices=["bigquery", "bigquery_sample", "test_bench"],
        help="the warehouse, by its name in dbt/profiles.yml",
    )
    parser.add_argument(
        "--run-again",
        action="store_true",
        help="run even if nothing has changed since the last run",
    )
    args = parser.parse_args(argv)
    try:
        warehouse = the_warehouse(args.target)
        code = run(warehouse, run_again=args.run_again)
    except JobError as problem:
        print(f"Stopped: {problem}")
        return 1
    read = getattr(warehouse, "bytes_read", None)
    if read is not None:
        print(f"BigQuery read {read / 1024**3:.2f} GiB for this job.")
    return code


if __name__ == "__main__":
    sys.exit(main())
