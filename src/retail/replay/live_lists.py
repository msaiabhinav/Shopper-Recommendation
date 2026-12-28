"""The lists of the live weeks (step 4.3): a ranked list for each buyer of each live week.

    uv run python -m retail.replay.live_lists --target bigquery

Step 4.2 built the what-to-show job (src/retail/recommend) and made a ranked list for the
buyers of 12 weeks before the live weeks. Those weeks were not unseen, so what they said was
a first look. Step 4.3 is the judgement: the same kind of list is made for the buyers of the
12 live weeks, on which no list of products had been tried before.

This job makes those lists. It has no rule of its own for a list. The sources, the inputs,
the filter, the model with its settings and the selector are the ones of step 4.2, and this
file calls that program as it is (pipeline.py, plan.py and rank_products.py in
src/retail/recommend). Only the weeks are others.

What it does, in this order:

1. It reads the products, every purchase before the last live week, and who bought in each
   live week.
2. For every week to learn from, the weeks before the live weeks, it gathers the candidates
   of the week's buyers and reads which of them were bought in the week. The model learns
   from that, once. It is not trained again as the live weeks go by.
3. For every live week it gathers the candidates of the week's buyers from what was known
   before the week, and the model puts them in order. The first twelve are the list. A
   later live week may use what was bought in an earlier one: by then that is the past.
   Nothing about what was bought in the week of a list is used for that list.
4. It writes the lists and says what it did.

What it writes: three tables in the dataset "ml" (dbt/models/ml/sources.yml describes them).

    replay_recommendations         one row per buyer and live week, with the twelve products
    replay_recommendation_inputs   one row per input of the model: how much the model uses it
    replay_recommendation_run      one row about the run: what the model learned from

The job does not count a single hit. dbt does that afterwards, in SQL: it compares the lists
with what the customers bought (dbt/models/reporting, the tables that start with "judged").

The job prints how many rows it read and how long each part took. It prints nothing about
how good a list is. The log of a public repository is public, and a result is shown only
after its table has passed the checks.

If nothing has changed since the last run, the job does nothing. It works out one short code
from its own program, the program of step 4.2 and the versions of the libraries, and one
from what it would read. "--run-again" runs it anyway.

Every rule in this file was written down before the job ran on real data for the first time
(docs/decisions.md, "Step 4.3"). Changing one after a result is known is a new decision of
the owner, and the page of the step has to say so.
"""

from __future__ import annotations

import argparse
import importlib.metadata
import sys
import time
from collections.abc import Callable
from datetime import date
from pathlib import Path

from retail.propensity.compare_models import JobError, code_of_the_recipe, columns_of
from retail.propensity.plan import the_plan
from retail.propensity.warehouse import Warehouse, as_table, the_warehouse
from retail.recommend import rank_products
from retail.recommend.plan import Weeks
from retail.replay.live_weeks import live_weeks_of, weeks_before_the_live_weeks
from retail.reports.answers import fingerprint

# The tables the job writes. They have the columns of the three tables of step 4.2.
LISTS = "replay_recommendations"
MODEL_INPUTS = "replay_recommendation_inputs"
RUN = "replay_recommendation_run"
TABLES = (LISTS, MODEL_INPUTS, RUN)
COLUMNS = {
    LISTS: rank_products.COLUMNS[rank_products.LISTS],
    MODEL_INPUTS: rank_products.COLUMNS[rank_products.MODEL_INPUTS],
    RUN: rank_products.COLUMNS[rank_products.RUN],
}
WHAT_IT_HOLDS = {
    LISTS: (
        "The ranked list on the live weeks, step 4.3: for each customer who bought in a live "
        "week, the twelve products that the model put first, made from purchases before the "
        "week. The job of the lists of the live weeks wrote it."
    ),
    MODEL_INPUTS: (
        "What the model behind the ranked lists of the live weeks is told about a candidate, "
        "and how much it uses each input: how often it split on it and how much that helped."
    ),
    RUN: (
        "One row about the last run of the job that makes the ranked lists of the live weeks "
        "(step 4.3): when it ran, the codes of its program and of what it read, and what "
        "the model learned from."
    ),
}

# The files that decide what the job writes: this one, and the program of step 4.2, which
# does all the work. A change to one of them makes the job run again.
THE_PROGRAM = ("live_lists.py",)
THE_PROGRAM_OF_THE_LISTS = rank_products.THE_PROGRAM

# What the model learns from before the live weeks. True: once more from the buyers of all
# weeks before the live weeks, the 40 weeks from 25 Sep 2019 to 30 Jun 2020. False: from the
# 28 weeks that the model of step 4.2 learned from, and from nothing after them. The owner
# chose the first on 27 Dec 2026 (docs/decisions.md, "Step 4.3"). dbt/dbt_project.yml holds
# the same choice as "judged_model_learns_from_all_weeks_before", and a test makes sure that
# the two agree.
LEARNS_FROM_ALL_WEEKS_BEFORE = True


def the_weeks() -> Weeks:
    """The weeks of the step: what the model learns from, and the live weeks of the lists."""
    plan = the_plan()
    if LEARNS_FROM_ALL_WEEKS_BEFORE:
        to_learn_from = weeks_before_the_live_weeks(plan)
    else:
        to_learn_from = plan.weeks_to_learn_from
    return Weeks(to_learn_from, live_weeks_of(plan))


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
    # What decides the lists: the weeks, the products, the purchases before the last live
    # week, and who bought in the live weeks.
    what_is_read = rank_products.code_of_what_is_read(warehouse, weeks)
    if not run_again and nothing_changed(warehouse, recipe, what_is_read):
        say(
            "Nothing has changed since the last run: the same program, the same libraries, "
            "the same products, purchases and buyers. The stored tables are kept."
        )
        return 0

    started = time.monotonic()
    learn_from, of_the_lists = weeks.to_learn_from, weeks.of_the_lists
    say(
        f"The lists of the live weeks: the model learns from the buyers of {len(learn_from)} "
        f"weeks, {learn_from[0]} to {learn_from[-1]}, and then makes a list for every buyer "
        f"of the {len(of_the_lists)} live weeks from {of_the_lists[0]}."
    )
    products = rank_products.read_products(warehouse)
    purchases = rank_products.read_purchases(
        warehouse, products, rank_products.first_day_not_read(weeks), say
    )
    buyers = rank_products.read_buyers(warehouse, of_the_lists, say)
    model, facts_of_the_model = rank_products.learn(purchases, products, weeks, say)
    lists, facts_of_the_lists = rank_products.make_the_lists(
        model, purchases, products, buyers, say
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
        MODEL_INPUTS: rank_products.what_the_model_uses(model),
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
    parser = argparse.ArgumentParser(description="Make the ranked lists of the live weeks.")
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
