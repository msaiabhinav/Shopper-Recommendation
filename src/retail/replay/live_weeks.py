"""The replay of step 2.3: give the customers a score for each live week, then count who bought.

    uv run python -m retail.replay.live_weeks --target bigquery

The design treats the last 12 weeks of the data as live weeks. Nothing about what happened in
them was looked at while the model was built. This job replays them: it scores every week from
what was known before the week began, and only then reads who bought.

What it does, in this order:

1. It reads which model the comparison of step 2.2 named as the best one (the tables
   ml.propensity_run and ml.propensity_contest). It compares no models itself.
2. It reads the features of the scored customers for the 40 weeks before the live weeks, with
   the answer to "did the customer buy in the week?". The best model learns once more from all
   of them, with the settings it had in the comparison.
3. It reads the features of the 12 live weeks, without the answers, and gives every scored
   customer a score. From all the scores it works out a short code. The scores are fixed now.
4. Only now it reads what happened in the live weeks: who of the scored customers bought, and
   how many customers bought at all, with or without a score.
5. For each live week it puts the scored customers in a line in three ways, by the score of
   the model and by the two simple rules, and counts the buyers in the top tenth of each line.

The model is not trained again as the weeks go by. So what happened in one live week can reach
a later score in one way only: through the features, and a feature of a week holds nothing
from the first day of that week on.

What it writes: three tables in the dataset "ml" (dbt/models/ml/sources.yml describes them).

    replay_scores       one score for each scored customer and live week
    evaluation_weekly   for each live week and each of the three lines: the customers, the
                        buyers and the buyers in the top tenth, as this job counted them
    replay_run          one row about the run: the model, what it learned from, the libraries

dbt counts everything a second time afterwards, in SQL (dbt/models/reporting/replay_weekly.sql),
and a check compares the two counts for every week and line.

The job prints how many rows it read and how long each part took. It prints nothing about how
good the model is. The log of a public repository is public, and a result is shown only after
its table has passed the checks.

If nothing has changed since the last run, the job does nothing. It works out one short code
from its own program and the versions of the libraries, and one from what it would read: the
features, the answers of the 40 weeks, and what the comparison wrote about its last run.
"--run-again" runs it anyway.

Every rule in this file was written down before the replay ran on real data for the first
time (docs/decisions.md, "Step 2.3"). Changing one after a result is known is a new decision
of the owner, and the page of the step has to say so.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import sys
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

import numpy as np

from retail.propensity.candidates import A_BLEND, A_MODEL, A_RULE, CANDIDATES, trained
from retail.propensity.compare_models import (
    CONTEST,
    LIBRARIES,
    CustomerWeeks,
    JobError,
    chance_of_several,
    code_of_the_recipe,
    columns_of,
    read_customer_weeks,
)
from retail.propensity.compare_models import RUN as RUN_OF_THE_COMPARISON
from retail.propensity.compare_models import TABLES as TABLES_OF_THE_COMPARISON
from retail.propensity.inputs import place_of
from retail.propensity.measure import SIMPLE_RULES, in_millionths, rule_score, top_tenth
from retail.propensity.plan import LIVE_WEEKS, Plan, the_plan
from retail.propensity.warehouse import (
    DAY,
    TEXT,
    WHOLE_NUMBER,
    Warehouse,
    as_table,
    day,
    group_of_customer,
    the_warehouse,
    unpacked,
)
from retail.reports.answers import fingerprint

# The tables the job writes.
SCORES = "replay_scores"
EVALUATION = "evaluation_weekly"
RUN = "replay_run"
TABLES = (SCORES, EVALUATION, RUN)

# Every column of every table the job writes, and what it holds. dbt/models/ml/sources.yml
# describes the same columns in words, and a test makes sure that the two lists agree.
COLUMNS = {
    SCORES: {
        "customer_key": WHOLE_NUMBER,
        "week_start": DAY,
        "score_in_millionths": WHOLE_NUMBER,
    },
    EVALUATION: {
        "week_start": DAY,
        "line_order": WHOLE_NUMBER,
        "line_name": TEXT,
        "kind": TEXT,
        "scored_customers": WHOLE_NUMBER,
        "scored_customers_who_bought": WHOLE_NUMBER,
        "buying_customers": WHOLE_NUMBER,
        "customers_in_top_tenth": WHOLE_NUMBER,
        "top_tenth_customers_who_bought": WHOLE_NUMBER,
        "sum_of_scores_in_millionths": WHOLE_NUMBER,
        "top_tenth_sum_of_scores_in_millionths": WHOLE_NUMBER,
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
        "first_live_week": DAY,
        "last_live_week": DAY,
        "scored_customer_weeks": WHOLE_NUMBER,
        "scores_fingerprint": TEXT,
        **{f"version_of_{library.replace('-', '_')}": TEXT for library in LIBRARIES},
    },
}
WHAT_IT_HOLDS = {
    SCORES: (
        "The chance to buy in a live week that the best model of step 2.2 gives each scored "
        "customer, as a whole number of millionths. The replay of step 2.3 wrote it."
    ),
    EVALUATION: (
        "The replay of step 2.3, as the job counted it: for each live week and each of "
        "three lines of customers, the buyers in the top tenth of the line."
    ),
    RUN: (
        "One row about the last run of the replay: when it ran, the codes of its program "
        "and of what it read, the model and the weeks it learned from."
    ),
}

# The files that decide what the job writes. A change to one of them makes the job run again.
# The job also uses the program of the comparison (src/retail/propensity). A change there
# changes the code of the comparison's own run, which is part of what this job reads.
THE_PROGRAM = ("live_weeks.py",)


# ----------------------------------------------------------------------------------------
# The weeks, and the model that the comparison named
# ----------------------------------------------------------------------------------------


def live_weeks_of(plan: Plan) -> tuple[date, ...]:
    """The live weeks, each named by its first day: the last weeks of the data."""
    return tuple(plan.first_live_week + timedelta(weeks=number) for number in range(LIVE_WEEKS))


def weeks_before_the_live_weeks(plan: Plan) -> tuple[date, ...]:
    """Every week the model may learn from: the training, selection and judging weeks."""
    return plan.weeks_to_learn_from + plan.judging_weeks


@dataclass(frozen=True)
class BestModel:
    """What the last run of the comparison says about its best model."""

    name: str
    # A single model or a blend of models.
    kind: str
    # The single models behind it: itself, or the models that a blend averages.
    members: tuple[str, ...]
    # The two codes of the run that named it: of its program and of what it read.
    recipe: str
    what_was_read: str


def the_best_model_of_the_comparison(warehouse: Warehouse) -> BestModel:
    """Read which model the comparison of step 2.2 named. The replay picks nothing itself."""
    if not set(TABLES_OF_THE_COMPARISON) <= warehouse.tables_of_the_job():
        raise JobError("The comparison of the models has not written its tables yet.")
    runs = warehouse.ask(
        "select best_candidate, recipe_fingerprint, inputs_fingerprint "
        f"from {warehouse.ml}.{RUN_OF_THE_COMPARISON}"
    )
    marked = warehouse.ask(
        "select distinct candidate, kind, member_1, member_2, member_3 "
        f"from {warehouse.ml}.{CONTEST} where is_the_best"
    )
    if len(runs) != 1 or len(marked) != 1 or runs[0][0] != marked[0][0]:
        raise JobError("The tables of the comparison do not name exactly one best model.")
    name, recipe, what_was_read = runs[0]
    _, kind, *named = marked[0]
    members = tuple(member for member in named if member is not None) or (name,)
    known = {candidate.name for candidate in CANDIDATES}
    if kind not in (A_MODEL, A_BLEND) or not set(members) <= known:
        raise JobError("The best model of the comparison is not a model that this job knows.")
    return BestModel(name, kind, members, recipe, what_was_read)


# ----------------------------------------------------------------------------------------
# A score first
# ----------------------------------------------------------------------------------------


@dataclass
class Scored:
    """The live weeks after the model has given its scores, and before anything else."""

    weeks: tuple[date, ...]
    # The scored customers of the live weeks with their features. No answers.
    rows: CustomerWeeks
    # The chance to buy that the model gives each of them, in millionths.
    scores: np.ndarray
    # A short code worked out from every customer number and every score.
    code: str
    # What the model learned from, for the row about the run.
    facts: dict


def score_the_live_weeks(
    warehouse: Warehouse, plan: Plan, best: BestModel, say: Callable[[str], None]
) -> Scored:
    """Let the best model learn from the 40 weeks before, then score every live week.

    This function reads the answers of the 40 weeks and never an answer of a live week: the
    query for the live weeks does not touch the table of the answers at all.
    """
    learn_from = weeks_before_the_live_weeks(plan)
    live = live_weeks_of(plan)
    rows = read_customer_weeks(warehouse, learn_from, answers=True, say=say)

    started = time.monotonic()
    by_name = {candidate.name: candidate for candidate in CANDIDATES}
    models, learned_from = [], 0
    for name in best.members:
        model, rows_used = trained(by_name[name], rows.inputs, rows.bought)
        models.append(model)
        learned_from = max(learned_from, rows_used)
    # One line for the whole of it. A line for each model would tell whether the best one
    # is a blend, and the number of rows whether it is one of the slower methods.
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
    # The rows to learn from are not needed any more. The live weeks take their place.
    del rows

    to_score = read_customer_weeks(warehouse, live, answers=False, say=say)
    started = time.monotonic()
    scores = in_millionths(chance_of_several(models)(to_score.inputs))
    # A word stands in front, so that the code can never be read as a number.
    code = (
        "scores-"
        + hashlib.sha256(to_score.customer_keys.tobytes() + scores.tobytes()).hexdigest()[:16]
    )
    say(
        f"Scored {len(scores):,} customer-weeks in {time.monotonic() - started:.0f} seconds. "
        "The scores are fixed now."
    )
    return Scored(live, to_score, scores, code, facts)


# ----------------------------------------------------------------------------------------
# Then what happened
# ----------------------------------------------------------------------------------------


def query_for_the_answers(marts: str, first_week: date, last_week: date) -> str:
    """Who of the scored customers bought in each week, one packed row per group of customers.

    The customers travel in the same groups as their features (warehouse.py): each group is
    one row, with the customer numbers and the answers as two long pieces of text.
    """

    def packed(value: str) -> str:
        return f"string_agg(cast({value} as string), ',' order by labels.customer_key)"

    return f"""
        select
            labels.week_start,
            {group_of_customer("labels")} as customer_group,
            count(*) as customers,
            {packed("labels.customer_key")} as customer_keys,
            {packed("case when labels.bought then 1 else 0 end")} as bought
        from {marts}.labels_customer_week as labels
        where labels.week_start between {day(first_week)} and {day(last_week)}
        group by 1, 2
    """


def query_for_all_buyers(marts: str, first_week: date, last_week: date) -> str:
    """How many customers bought in each week at all, with or without a score.

    fct_customer_week has one row for a customer and a week if the customer bought in it.
    """
    return f"""
        select
            bought.week_start,
            count(*) as buying_customers
        from {marts}.fct_customer_week as bought
        where bought.week_start between {day(first_week)} and {day(last_week)}
        group by 1
    """


@dataclass
class WhatHappened:
    """What the live weeks hold, read after the scores were fixed."""

    # 1 if the customer bought in the week, for the same rows as the scores.
    bought: np.ndarray
    # How many customers bought in each live week at all.
    buying_customers: dict[date, int]


def read_what_happened(
    warehouse: Warehouse, scored: Scored, say: Callable[[str], None]
) -> WhatHappened:
    """Read the answers of the live weeks, for exactly the customers that have a score."""
    started = time.monotonic()
    first, last = scored.weeks[0], scored.weeks[-1]
    rows = scored.rows
    number_of = {week: number for number, week in enumerate(scored.weeks)}
    bought = np.zeros(len(rows), dtype=np.uint8)
    arrived = np.zeros(len(rows), dtype=bool)
    lock = threading.Lock()

    def take(row: tuple) -> None:
        week, customers = row[0], int(row[2])
        keys, answers = unpacked(row[3]), unpacked(row[4])
        if week not in number_of or len(keys) != customers or len(answers) != customers:
            raise JobError("A group of answers arrived in another form than it was asked for.")
        of_week = rows.of_week(number_of[week])
        # The customers of a week stand in the order of their numbers, so a group of them
        # stands in one piece. This finds where the piece begins.
        start = of_week.start + int(np.searchsorted(rows.customer_keys[of_week], keys[0]))
        where = slice(start, start + customers)
        if where.stop > of_week.stop or not np.array_equal(rows.customer_keys[where], keys):
            raise JobError("The answers are not for the customers that were given a score.")
        bought[where] = answers
        with lock:
            arrived[where] = True

    warehouse.packed(query_for_the_answers(warehouse.marts, first, last), take)
    if not arrived.all():
        raise JobError("Not every customer with a score has an answer.")

    buying_customers = dict.fromkeys(scored.weeks, 0)
    for week, customers in warehouse.ask(query_for_all_buyers(warehouse.marts, first, last)):
        buying_customers[week] = int(customers)
    say(
        f"Read who bought in {len(scored.weeks)} live weeks, for {len(rows):,} customer-weeks, "
        f"in {time.monotonic() - started:.0f} seconds"
    )
    return WhatHappened(bought, buying_customers)


def counted(scored: Scored, happened: WhatHappened, best: BestModel) -> list[dict]:
    """For each live week and each line of customers: the buyers in the top tenth.

    The three lines are the ones of step 2.2: by the score of the model, by "Bought most
    often" and by "Bought most recently". The model's scores of a week also add up to the
    number of buyers that it expects among the scored customers.
    """
    rows = scored.rows
    weeks_with_purchase = rows.inputs[:, place_of("weeks_with_purchase_last_52")]
    days_since_last = rows.inputs[:, place_of("days_since_last_purchase")]
    lines = [(best.name, best.kind, None)] + [(rule, A_RULE, rule) for rule in SIMPLE_RULES]
    found = []
    for number, week in enumerate(scored.weeks):
        of_week = rows.of_week(number)
        bought = happened.bought[of_week]
        scores = scored.scores[of_week].astype(np.int64)
        for order, (name, kind, rule) in enumerate(lines, start=1):
            by_the_model = rule is None
            sorted_by = (
                scores
                if by_the_model
                else rule_score(rule, weeks_with_purchase[of_week], days_since_last[of_week])
            )
            chosen = top_tenth(sorted_by)
            found.append(
                {
                    "week_start": week,
                    "line_order": order,
                    "line_name": name,
                    "kind": kind,
                    "scored_customers": len(bought),
                    "scored_customers_who_bought": int(bought.sum()),
                    "buying_customers": happened.buying_customers[week],
                    "customers_in_top_tenth": int(chosen.sum()),
                    "top_tenth_customers_who_bought": int(bought[chosen].sum()),
                    # A simple rule gives an order and no chance, so it expects nothing.
                    "sum_of_scores_in_millionths": int(scores.sum()) if by_the_model else None,
                    "top_tenth_sum_of_scores_in_millionths": (
                        int(scores[chosen].sum()) if by_the_model else None
                    ),
                }
            )
    return found


# ----------------------------------------------------------------------------------------
# Has anything changed since the last run?
# ----------------------------------------------------------------------------------------


def code_of_the_replay() -> str:
    """A short code worked out from the program of this job and the versions of the libraries."""
    return code_of_the_recipe(Path(__file__).parent, THE_PROGRAM)


def code_of_what_is_read(warehouse: Warehouse, plan: Plan, best: BestModel) -> str:
    """A short code worked out from everything that decides the scores.

    These are the features of all weeks, the answers of the weeks the model learns from, and
    what the comparison wrote about the run that named the model. The answers of the live
    weeks are no part of it: they are read only after the scores are fixed.
    """
    first = day(plan.training_weeks[0])
    features = warehouse.code_of(
        f"select * from {warehouse.marts}.features_customer_week "
        f"where week_start between {first} and {day(live_weeks_of(plan)[-1])}"
    )
    answers = warehouse.code_of(
        f"select * from {warehouse.marts}.labels_customer_week "
        f"where week_start between {first} and {day(plan.judging_weeks[-1])}"
    )
    comparison = " ".join((best.recipe, best.what_was_read, best.name, *best.members))
    return fingerprint(f"{features} {answers} {comparison}")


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
    plan = the_plan()
    best = the_best_model_of_the_comparison(warehouse)
    recipe = code_of_the_replay()
    what_is_read = code_of_what_is_read(warehouse, plan, best)
    if not run_again and nothing_changed(warehouse, recipe, what_is_read):
        say(
            "Nothing has changed since the last run: the same program, the same libraries, "
            "the same features and answers, the same best model. The stored tables are kept."
        )
        return 0

    started = time.monotonic()
    learn_from, live = weeks_before_the_live_weeks(plan), live_weeks_of(plan)
    say(
        f"The replay: the best model of the comparison learns from {len(learn_from)} weeks, "
        f"{learn_from[0]} to {learn_from[-1]}, and then scores the {len(live)} live weeks "
        f"from {live[0]}."
    )
    scored = score_the_live_weeks(warehouse, plan, best, say)
    say("Only now the job reads what happened in the live weeks.")
    happened = read_what_happened(warehouse, scored, say)
    evaluation = counted(scored, happened, best)

    run_row = {
        "run_on": today or date.today(),
        "recipe_fingerprint": recipe,
        "inputs_fingerprint": what_is_read,
        **scored.facts,
        "first_live_week": live[0],
        "last_live_week": live[-1],
        "scored_customer_weeks": len(scored.scores),
        "scores_fingerprint": scored.code,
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
            "customer_key": scored.rows.customer_keys,
            "week_start": np.repeat(
                np.array(live, dtype="datetime64[D]"), np.diff(scored.rows.starts)
            ),
            "score_in_millionths": scored.scores.astype(np.int64),
        },
        EVALUATION: columns_of(evaluation),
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
    parser = argparse.ArgumentParser(description="Replay the live weeks with the best model.")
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
