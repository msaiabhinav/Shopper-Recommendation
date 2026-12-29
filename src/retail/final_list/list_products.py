"""The products of the final list (step 5.1): twelve products for each customer of the list.

    uv run python -m retail.final_list.list_products --target bigquery

The final list has one row for each customer for the week from 23 Sep 2020, the first week
after the data ends. This job makes the ranked list of products for every customer of it.

It has no rule of its own for a list. The sources, the inputs, the filter, the model with
its settings and the selector are the ones of step 4.2, and this file calls that program as
it is (pipeline.py, plan.py and rank_products.py in src/retail/recommend). Two things are
others: the weeks, and who gets a list.

Who gets a list. Steps 4.2 and 4.3 made a list for each customer who bought in a week,
because a list can be tried only on a buyer. Nobody can know who will buy in the week after
the data. So this job makes a list for every customer of the final list: everybody who
bought at least one piece in the 52 weeks before the week.

What it does, in this order:

1. It reads the products and every purchase before the week of the list. That is every
   purchase of the data.
2. For every week to learn from, the 40 weeks before the week of the list, it gathers the
   candidates of the week's buyers and reads which of them were bought in the week. The
   model learns from that, once.
3. It gathers the candidates of every customer of the list from what was bought before the
   week, and the model puts them in order. The first twelve are the list. This is done for
   100,000 customers at a time, so that the job needs no more memory than the job of the
   live lists. The lists are the same as if all customers were taken at once: what a
   customer's list holds depends on that customer's purchases and on what all customers
   bought before the week, and never on who else gets a list.
4. It writes the lists and says what it did.

What it writes: two tables in the dataset "ml" (dbt/models/ml/sources.yml describes them).

    final_recommendations      one row per customer of the list, with the twelve products
    final_recommendation_run   one row about the run: what the model learned from

Nothing here can be counted as a hit: the week of the list lies after the data. How well a
list of this kind finds what a buyer buys was judged on the 12 live weeks, in step 4.3. That
judgement looked at buyers only. Most customers of the final list will not buy in the week,
and what a list is worth for them was never judged.

The job prints how many rows it read and how long each part took.

If nothing has changed since the last run, the job does nothing. It works out one short code
from its own program, the program of step 4.2 and the versions of the libraries, and one
from what it would read. "--run-again" runs it anyway.

Every rule in this file was written down before the job ran on real data for the first time
(docs/decisions.md, "Step 5.1"). Changing one after the list is made is a new decision of
the owner, and the page of the step has to say so.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import sys
import time
from collections.abc import Callable
from datetime import date
from pathlib import Path

import numpy as np

from retail.final_list.plan import (
    CUSTOMERS_AT_A_TIME,
    ON_THE_LIST_WEEKS,
    the_final_week,
    weeks_to_learn_from,
)
from retail.propensity.compare_models import JobError, code_of_the_recipe, columns_of
from retail.propensity.warehouse import Warehouse, as_table, the_warehouse
from retail.recommend import rank_products
from retail.recommend.pipeline import NO_PRODUCT, Products, Purchases
from retail.recommend.plan import Weeks, day_number
from retail.reports.answers import fingerprint

# The tables the job writes. They have the columns of two tables of step 4.2. The third
# table of that step, what the model leans on, is not written here: this model is the model
# of step 4.3 once more, and nothing new would be read from it.
LISTS = "final_recommendations"
RUN = "final_recommendation_run"
TABLES = (LISTS, RUN)
COLUMNS = {
    LISTS: rank_products.COLUMNS[rank_products.LISTS],
    RUN: rank_products.COLUMNS[rank_products.RUN],
}
WHAT_IT_HOLDS = {
    LISTS: (
        "The final list, step 5.1: for each customer who bought in the 52 weeks before the "
        "week after the data ends, the twelve products that the model put first, made from "
        "purchases before that week. The job of the products of the final list wrote it."
    ),
    RUN: (
        "One row about the last run of the job that makes the products of the final list "
        "(step 5.1): when it ran, the codes of its program and of what it read, and what "
        "the model learned from."
    ),
}

# The files that decide what the job writes: these two, and the program of step 4.2, which
# does all the work. A change to one of them makes the job run again.
THE_PROGRAM = ("list_products.py", "plan.py")
THE_PROGRAM_OF_THE_LISTS = rank_products.THE_PROGRAM


def the_weeks() -> Weeks:
    """The weeks of the step: what the model learns from, and the one week of the lists."""
    return Weeks(weeks_to_learn_from(), (the_final_week(),))


def customers_of_the_list(purchases: Purchases) -> np.ndarray:
    """Everybody who bought in the 52 weeks before the week of the list, by customer number."""
    cut_off = day_number(the_final_week())
    return np.unique(
        purchases.customer[purchases.between(cut_off - 7 * ON_THE_LIST_WEEKS, cut_off)]
    )


def make_the_lists(
    model,
    purchases: Purchases,
    products: Products,
    customers: np.ndarray,
    say: Callable[[str], None],
    at_a_time: int = CUSTOMERS_AT_A_TIME,
) -> tuple[dict[str, np.ndarray], dict]:
    """The twelve products of every customer of the list, made for some customers at a time.

    Each portion goes through the program of step 4.2 as the buyers of a week do. Then the
    portions are put together, in the order of the customer numbers.
    """
    started = time.monotonic()
    final = the_final_week()
    portions, candidates = [], 0
    for start in range(0, len(customers), at_a_time):
        columns, facts = rank_products.make_the_lists(
            model,
            purchases,
            products,
            {final: customers[start : start + at_a_time]},
            # The program of step 4.2 says one line for each call. One line for all of them
            # follows below.
            lambda line: None,
        )
        portions.append(columns)
        candidates += facts["candidates_of_the_lists"]
    if not portions:
        raise JobError("Nobody bought in the 52 weeks before the week of the list.")
    lists = {
        "week_start": np.concatenate([portion["week_start"] for portion in portions]),
        "customer_key": np.concatenate([portion["customer_key"] for portion in portions]),
        # A place without a product is left empty in the table.
        **{
            name: np.ma.concatenate([portion[name] for portion in portions])
            for name in rank_products.PLACES
        },
    }
    filled = np.column_stack(
        [np.ma.filled(lists[name], NO_PRODUCT) for name in rank_products.PLACES]
    )
    # A word stands in front, so that the code can never be read as a number.
    code = (
        "lists-"
        + hashlib.sha256(
            lists["customer_key"].tobytes() + np.ascontiguousarray(filled).tobytes()
        ).hexdigest()[:16]
    )
    say(
        f"Made {len(customers):,} lists for the week from {final} in "
        f"{time.monotonic() - started:.0f} seconds, {at_a_time:,} customers at a time. "
        "The lists are fixed now."
    )
    facts = {
        "first_list_week": final,
        "last_list_week": final,
        "lists": len(customers),
        "candidates_of_the_lists": candidates,
        "lists_fingerprint": code,
    }
    return lists, facts


# ----------------------------------------------------------------------------------------
# Has anything changed since the last run?
# ----------------------------------------------------------------------------------------


def code_of_the_job() -> str:
    """A short code worked out from this file, the program of step 4.2 and the libraries."""
    own = code_of_the_recipe(Path(__file__).parent, THE_PROGRAM)
    return fingerprint(f"{own} {rank_products.code_of_the_job()}")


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
    # What decides the lists: the weeks, the products and the purchases before the week of
    # the list. Who gets a list follows from those purchases.
    what_is_read = rank_products.code_of_what_is_read(warehouse, weeks)
    if not run_again and nothing_changed(warehouse, recipe, what_is_read):
        say(
            "Nothing has changed since the last run: the same program, the same libraries, "
            "the same products and purchases. The stored tables are kept."
        )
        return 0

    started = time.monotonic()
    learn_from, final = weeks.to_learn_from, weeks.of_the_lists[0]
    say(
        f"The products of the final list: the model learns from the buyers of "
        f"{len(learn_from)} weeks, {learn_from[0]} to {learn_from[-1]}, and then makes a "
        f"list for every customer who bought in the {ON_THE_LIST_WEEKS} weeks before {final}."
    )
    products = rank_products.read_products(warehouse)
    purchases = rank_products.read_purchases(
        warehouse, products, rank_products.first_day_not_read(weeks), say
    )
    model, facts_of_the_model = rank_products.learn(purchases, products, weeks, say)
    lists, facts_of_the_lists = make_the_lists(
        model, purchases, products, customers_of_the_list(purchases), say
    )

    run_row = {
        "run_on": today or date.today(),
        "recipe_fingerprint": recipe,
        "inputs_fingerprint": what_is_read,
        **facts_of_the_model,
        **facts_of_the_lists,
        # The name stands in front, so that a version like 2.5 is never read as a number.
        **{
            f"version_of_{library}": f"{library} {importlib.metadata.version(library)}"
            for library in rank_products.LIBRARIES
        },
    }
    writing = time.monotonic()
    tables = {
        LISTS: lists,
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
    parser = argparse.ArgumentParser(description="Make the products of the final list.")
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
