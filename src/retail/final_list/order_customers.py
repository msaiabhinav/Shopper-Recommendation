"""The order of the customers of the final list (step 5.1).

    uv run python -m retail.final_list.order_customers --target bigquery

The final list has one row for each customer for the week from 23 Sep 2020, the first week
after the data ends. This job gives every customer of the list a score of the purchase
model, so that the list can say who is most likely to buy in that week.

It has no rule of its own for a model. The model is the one that the comparison of step 2.2
named the best, with the settings of that step, and this file calls the program of the
comparison as it is (src/retail/propensity). Only the weeks are others.

What it does, in this order:

1. It reads which model the comparison named. It compares nothing itself.
2. It reads the features and the answers of the 40 weeks before the week of the list, and
   the model learns from them, once.
3. It reads the features of the week of the list. They are counted by the same query as
   all other features, from purchases before 23 Sep 2020 (the view features_final_week).
   There are no answers for that week, and there never will be: the data ends the day
   before.
4. The model gives every customer of that week a score, and the job writes the scores.

What it writes: two tables in the dataset "ml" (dbt/models/ml/sources.yml describes them).

    final_scores      one row per customer of the list, with the score in millionths
    final_score_run   one row about the run: what the model learned from

The score is used as an order of the customers and never shown as a chance: step 2.3 found
that the scores of this model are good as an order and less sure as chances. dbt turns the
order into a place, into the top tenth and into the first part of the discount score
(dbt/models/marts/fct_final_list.sql).

The job prints how many rows it read and how long each part took. It prints nothing about
the model: no name and no number that says how well it fits.

If nothing has changed since the last run, the job does nothing. It works out one short code
from its own program and the versions of the libraries, and one from what it would read.
"--run-again" runs it anyway.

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

from retail.final_list.plan import the_final_week, weeks_to_learn_from
from retail.propensity.candidates import CANDIDATES, trained
from retail.propensity.compare_models import (
    LIBRARIES,
    JobError,
    chance_of_several,
    code_of_the_recipe,
    columns_of,
    read_customer_weeks,
)
from retail.propensity.measure import in_millionths
from retail.propensity.warehouse import (
    DAY,
    TEXT,
    WHOLE_NUMBER,
    Warehouse,
    as_table,
    day,
    the_warehouse,
)
from retail.replay.live_weeks import BestModel, the_best_model_of_the_comparison
from retail.reports.answers import fingerprint

# The tables the job writes.
SCORES = "final_scores"
RUN = "final_score_run"
TABLES = (SCORES, RUN)

# Every column of every table the job writes, and what it holds. dbt/models/ml/sources.yml
# describes the same columns in words, and a test makes sure that the two lists agree.
COLUMNS = {
    SCORES: {
        "customer_key": WHOLE_NUMBER,
        "week_start": DAY,
        "score_in_millionths": WHOLE_NUMBER,
    },
    RUN: {
        "run_on": DAY,
        "recipe_fingerprint": TEXT,
        "inputs_fingerprint": TEXT,
        "model": TEXT,
        "models_in_the_blend": WHOLE_NUMBER,
        "first_training_week": DAY,
        "last_training_week": DAY,
        "training_customer_weeks": WHOLE_NUMBER,
        "training_customer_weeks_that_bought": WHOLE_NUMBER,
        "customer_weeks_learned_from": WHOLE_NUMBER,
        "list_week": DAY,
        "scored_customers": WHOLE_NUMBER,
        "scores_fingerprint": TEXT,
        **{f"version_of_{library.replace('-', '_')}": TEXT for library in LIBRARIES},
    },
}
WHAT_IT_HOLDS = {
    SCORES: (
        "The final list, step 5.1: the score that the best model of step 2.2 gives each "
        "customer of the list for the week after the data ends, as a whole number of "
        "millionths. It is used as an order of the customers, never as a chance. The job "
        "that puts the customers of the final list in order wrote it."
    ),
    RUN: (
        "One row about the last run of the job that puts the customers of the final list "
        "in order (step 5.1): when it ran, the codes of its program and of what it read, "
        "the model and the weeks it learned from."
    ),
}

# The files that decide what the job writes. A change to one of them makes the job run again.
# The job also uses the program of the comparison (src/retail/propensity). A change there
# changes the code of the comparison's own run, which is part of what this job reads.
THE_PROGRAM = ("order_customers.py", "plan.py")

# The view with the features of year 2, and the view with the same features for the week of
# the list.
FEATURES_OF_YEAR_2 = "features_customer_week"
FEATURES_OF_THE_FINAL_WEEK = "features_final_week"


class WithTheFinalWeek:
    """The warehouse, with one table read under another name.

    The program of the comparison asks for the features by the name of the view of year 2,
    features_customer_week. The features of the week of the list are in a view of their own,
    features_final_week, with the same columns. This wrapper passes a question on as it is,
    but for that one name. So the features of the final week are read, checked and turned
    into the inputs of a model by the very code that read all other weeks.
    """

    def __init__(self, warehouse: Warehouse):
        self.inner = warehouse
        self.marts = warehouse.marts
        self.ml = warehouse.ml

    def renamed(self, query: str) -> str:
        asked_for = f"{self.marts}.{FEATURES_OF_YEAR_2}"
        if asked_for not in query or "labels_customer_week" in query:
            raise JobError("A question about the final week asks for something else than features.")
        return query.replace(asked_for, f"{self.marts}.{FEATURES_OF_THE_FINAL_WEEK}")

    def ask(self, query: str) -> list[tuple]:
        return self.inner.ask(self.renamed(query))

    def packed(self, query: str, take: Callable[[tuple], None]) -> None:
        self.inner.packed(self.renamed(query), take)


def score_the_final_week(
    warehouse: Warehouse, best: BestModel, say: Callable[[str], None]
) -> tuple[np.ndarray, np.ndarray, dict]:
    """Let the best model learn from the weeks before, then score the week of the list.

    Returns the customer numbers in their order, the score of each in millionths, and what
    the model learned from, for the row about the run.
    """
    learn_from, final = weeks_to_learn_from(), the_final_week()
    rows = read_customer_weeks(warehouse, learn_from, answers=True, say=say)

    started = time.monotonic()
    by_name = {candidate.name: candidate for candidate in CANDIDATES}
    models, learned_from = [], 0
    for name in best.members:
        model, rows_used = trained(by_name[name], rows.inputs, rows.bought)
        models.append(model)
        learned_from = max(learned_from, rows_used)
    # One line for the whole of it, and no number of rows: the log says nothing about the
    # model.
    say(f"  The model learned in {time.monotonic() - started:.0f} seconds")
    facts = {
        "model": best.name,
        "models_in_the_blend": len(best.members),
        "first_training_week": learn_from[0],
        "last_training_week": learn_from[-1],
        "training_customer_weeks": len(rows),
        "training_customer_weeks_that_bought": int(rows.bought.sum()),
        "customer_weeks_learned_from": learned_from,
    }
    # The rows to learn from are not needed any more. The week of the list takes their place.
    del rows

    to_score = read_customer_weeks(WithTheFinalWeek(warehouse), (final,), answers=False, say=say)
    started = time.monotonic()
    scores = in_millionths(chance_of_several(models)(to_score.inputs))
    say(
        f"Scored {len(scores):,} customers of the list in {time.monotonic() - started:.0f} "
        "seconds. The scores are fixed now."
    )
    return to_score.customer_keys, scores, facts


# ----------------------------------------------------------------------------------------
# Has anything changed since the last run?
# ----------------------------------------------------------------------------------------


def code_of_the_job() -> str:
    """A short code worked out from the program of this job and the versions of the libraries."""
    return code_of_the_recipe(Path(__file__).parent, THE_PROGRAM)


def code_of_what_is_read(warehouse: Warehouse, best: BestModel) -> str:
    """A short code worked out from everything that decides the scores.

    These are the features and the answers of the weeks the model learns from, the features
    of the week of the list, and what the comparison wrote about the run that named the
    model.
    """
    learn_from = weeks_to_learn_from()
    between = f"where week_start between {day(learn_from[0])} and {day(learn_from[-1])}"
    features = warehouse.code_of(f"select * from {warehouse.marts}.{FEATURES_OF_YEAR_2} {between}")
    answers = warehouse.code_of(f"select * from {warehouse.marts}.labels_customer_week {between}")
    of_the_list = warehouse.code_of(f"select * from {warehouse.marts}.{FEATURES_OF_THE_FINAL_WEEK}")
    comparison = " ".join((best.recipe, best.what_was_read, best.name, *best.members))
    return fingerprint(f"{features} {answers} {of_the_list} {comparison}")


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
    best = the_best_model_of_the_comparison(warehouse)
    recipe = code_of_the_job()
    what_is_read = code_of_what_is_read(warehouse, best)
    if not run_again and nothing_changed(warehouse, recipe, what_is_read):
        say(
            "Nothing has changed since the last run: the same program, the same libraries, "
            "the same features and answers, the same best model. The stored tables are kept."
        )
        return 0

    started = time.monotonic()
    learn_from, final = weeks_to_learn_from(), the_final_week()
    say(
        f"The order of the final list: the best model of the comparison learns from "
        f"{len(learn_from)} weeks, {learn_from[0]} to {learn_from[-1]}, and then scores the "
        f"customers of the week from {final}."
    )
    customer_keys, scores, facts = score_the_final_week(warehouse, best, say)
    # A word stands in front, so that the code can never be read as a number.
    code = "scores-" + hashlib.sha256(customer_keys.tobytes() + scores.tobytes()).hexdigest()[:16]

    run_row = {
        "run_on": today or date.today(),
        "recipe_fingerprint": recipe,
        "inputs_fingerprint": what_is_read,
        **facts,
        "list_week": final,
        "scored_customers": len(scores),
        "scores_fingerprint": code,
        # The name stands in front, so that a version like 2.5 is never read as a number.
        **{
            f"version_of_{library.replace('-', '_')}": (
                f"{library} {importlib.metadata.version(library)}"
            )
            for library in LIBRARIES
        },
    }
    writing = time.monotonic()
    tables = {
        SCORES: {
            "customer_key": customer_keys,
            "week_start": np.full(len(scores), np.datetime64(final, "D")),
            "score_in_millionths": scores.astype(np.int64),
        },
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
    parser = argparse.ArgumentParser(
        description="Put the customers of the final list in the order of the purchase model."
    )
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
