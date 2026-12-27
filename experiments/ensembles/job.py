"""One round of the ensemble experiment.

    uv run python -m experiments.ensembles.job --target bigquery --round 1

plan.py says what a round is, which single models there are and which combinations. What
the job does in a round, in this order:

1. It reads the features of the scored customers for the weeks to learn from, with the answer
   to "did the customer buy in the week?".
2. The practice. The eight models of the pool learn from the weeks before the practice weeks
   and give every customer of the practice weeks a chance. From those chances and the
   answers of the practice weeks, each stack learns its weights. The second model of each
   cascade learns from the practice weeks, with the score of the first model as one more
   input.
3. Every single model learns once more, now from all weeks to learn from: the eight models
   of the pool, and the network and XGBoost from further random starts.
4. It reads the features of the weeks to score, without the answers. Every single model and
   every cascade gives each scored customer a chance. From here on nothing learns any more:
   a combination is a sum of these chances, with weights that are fixed.
5. Only now it reads who bought in the scored weeks.
6. It builds every line of the plan and counts the buyers in the top tenth of each line,
   week by week, as step 2.2 counts them.
7. It prints five small tables of totals (tables.py), after each has passed the rules on
   what a public log may show.

The job writes nothing into the warehouse and saves nothing as a file. It reads the views
"features_customer_week" and "labels_customer_week" and the table "fct_customer_week", which
dbt builds, through the code of the product (src/retail/propensity, src/retail/replay). It
changes none of that code.

Before the tables, the log shows how many rows were read, how long each part took and how
much memory was in use. On a tenth of the customers ("--target bigquery_sample") the job is
a trial: it does everything and prints no table, because a number from the sample is not a
result.
"""

from __future__ import annotations

import argparse
import importlib.metadata
import resource
import sys
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import date

import numpy as np

from experiments.ensembles import tables
from experiments.ensembles.combine import Measured, measured_by_week, places_in_the_line, the_score
from experiments.ensembles.members import Cascade, Stack, learn, learn_cascade, learn_stack
from experiments.ensembles.plan import (
    A_RULE,
    BY_CODE,
    CASCADE,
    POOL,
    STACK,
    Line,
    Round,
    code_and_seed,
    single_models,
    the_lines,
    the_rounds,
)
from retail.propensity.candidates import THREADS, Model
from retail.propensity.compare_models import CustomerWeeks, JobError, read_customer_weeks
from retail.propensity.inputs import place_of
from retail.propensity.measure import MILLION, rule_score
from retail.propensity.plan import customers_in_top_tenth
from retail.propensity.warehouse import Warehouse, the_warehouse
from retail.replay.live_weeks import Scored, read_what_happened
from retail.reports.answers import SMALLEST_GROUP, AnswersError, Rows


def most_memory_so_far() -> str:
    """The most memory that the job has held at one time, in GiB."""
    # Linux counts this in blocks of 1024 bytes.
    return f"{resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024**2:.1f} GiB"


def name_of(model: str) -> str:
    """How a single model is called in the log: "XGBoost, 500 trees, start 2"."""
    code, start = code_and_seed(model)
    return BY_CODE[code].name if start == 1 else f"{BY_CODE[code].name}, start {start}"


# ----------------------------------------------------------------------------------------
# Everything that learns
# ----------------------------------------------------------------------------------------


@dataclass
class Learned:
    """What a round has learned. After this, chances are worked out and nothing learns."""

    # Every single model, by its code, after it has learned from all weeks to learn from.
    models: dict[str, Model]
    # The stacks and the cascades, by the order of their line.
    stacks: dict[int, Stack]
    cascades: dict[int, Cascade]
    # How many customer-weeks there were to learn from, for the table about the round.
    facts: dict[str, int]


def learn_everything(
    rows: CustomerWeeks, the_round: Round, lines: tuple[Line, ...], say: Callable[[str], None]
) -> Learned:
    """The practice, the stacks, the cascades, and then every single model on all weeks.

    rows holds the weeks to learn from and nothing later. This function is the only place
    of the job in which anything learns.
    """
    inputs, bought = rows.inputs, rows.bought
    # The row at which the practice weeks begin.
    cut = int(rows.starts[len(the_round.before_the_practice)])
    in_practice = len(rows) - cut
    say(
        f"The practice: the {len(POOL)} models of the pool learn from the "
        f"{len(the_round.before_the_practice)} weeks before the practice weeks "
        f"({cut:,} customer-weeks) and score the {the_round.practice_weeks} practice weeks "
        f"({in_practice:,})."
    )
    practice: dict[str, np.ndarray] = {}
    for member in POOL:
        started = time.monotonic()
        model, learned_from = learn(member.code, inputs[:cut], bought[:cut])
        learned = time.monotonic()
        practice[member.code] = model.chance(inputs[cut:])
        say(
            f"  {member.name}: learned from {learned_from:,} customer-weeks in "
            f"{learned - started:.0f} seconds, scored {in_practice:,} in "
            f"{time.monotonic() - learned:.0f} seconds"
        )
        del model

    started = time.monotonic()
    stacks = {
        line.order: learn_stack(line.members, practice, bought[cut:])
        for line in lines
        if line.way == STACK
    }
    say(
        f"  {len(stacks)} stacks learned their weights from the practice weeks in "
        f"{time.monotonic() - started:.0f} seconds"
    )
    cascades = {}
    for line in lines:
        if line.way != CASCADE:
            continue
        started = time.monotonic()
        first, second = line.members
        cascades[line.order] = learn_cascade(
            first, second, inputs[cut:], practice[first], bought[cut:]
        )
        say(
            f"  {line.name}: learned from {in_practice:,} customer-weeks in "
            f"{time.monotonic() - started:.0f} seconds"
        )
    del practice

    say(
        f"The round: {len(single_models())} single models learn from all "
        f"{len(the_round.learn)} weeks to learn from ({len(rows):,} customer-weeks). "
        f"Most memory in use so far: {most_memory_so_far()}."
    )
    models: dict[str, Model] = {}
    for model in single_models():
        started = time.monotonic()
        models[model], learned_from = learn(model, inputs, bought)
        say(
            f"  {name_of(model)}: learned from {learned_from:,} customer-weeks in "
            f"{time.monotonic() - started:.0f} seconds"
        )
    facts = {
        "customer_weeks_learned_from": len(rows),
        "customer_weeks_learned_from_that_bought": int(bought.sum()),
        "practice_customer_weeks": in_practice,
        "practice_customer_weeks_that_bought": int(bought[cut:].sum()),
    }
    return Learned(models, stacks, cascades, facts)


# ----------------------------------------------------------------------------------------
# Chances first, then what happened
# ----------------------------------------------------------------------------------------


@dataclass
class Chances:
    """The scored weeks after every single model and cascade has given its chances.

    Nothing in here was made with an answer of a scored week: the rows carry none.
    """

    # The scored customers of the weeks with their features. No answers.
    rows: CustomerWeeks
    # The chance that each single model gives each row, by the code of the model.
    of_models: dict[str, np.ndarray]
    # The chance that each cascade gives each row, by the order of its line.
    of_cascades: dict[int, np.ndarray]
    # The stacks with the weights they learned in the practice, by the order of their line.
    stacks: dict[int, Stack]
    facts: dict[str, int]


def learn_and_score(
    warehouse: Warehouse, the_round: Round, lines: tuple[Line, ...], say: Callable[[str], None]
) -> Chances:
    """Everything up to the point at which the chances are fixed.

    This function reads the answers of the weeks to learn from and never an answer of a
    scored week: the query for the scored weeks does not touch the table of the answers.
    """
    rows = read_customer_weeks(warehouse, the_round.learn, answers=True, say=say)
    learned = learn_everything(rows, the_round, lines, say)
    # The rows to learn from are not needed any more. The weeks to score take their place.
    del rows
    say(f"Everything has learned. Most memory in use so far: {most_memory_so_far()}.")

    to_score = read_customer_weeks(warehouse, the_round.scored, answers=False, say=say)
    started = time.monotonic()
    of_models = {code: model.chance(to_score.inputs) for code, model in learned.models.items()}
    of_cascades = {
        order: cascade.chance(to_score.inputs, of_models[cascade.first])
        for order, cascade in learned.cascades.items()
    }
    say(
        f"{len(of_models)} single models and {len(of_cascades)} cascades scored "
        f"{len(to_score):,} customer-weeks in {time.monotonic() - started:.0f} seconds. "
        "Their chances are fixed now."
    )
    return Chances(to_score, of_models, of_cascades, learned.stacks, learned.facts)


def measure_everything(
    lines: tuple[Line, ...], chances: Chances, bought: np.ndarray, say: Callable[[str], None]
) -> list[Measured]:
    """Build every line and count the buyers in its top tenth, week by week.

    Nothing learns here. A combination is worked out from the chances that were fixed
    before the answers were read, with weights that were fixed before as well.
    """
    started = time.monotonic()
    rows = chances.rows
    places = {
        member.code: places_in_the_line(chances.of_models[member.code], rows.starts)
        for member in POOL
    }
    weeks_with_purchase = rows.inputs[:, place_of("weeks_with_purchase_last_52")]
    days_since_last = rows.inputs[:, place_of("days_since_last_purchase")]

    def one(line: Line) -> list[Measured]:
        if line.kind == A_RULE:
            score = rule_score(line.name, weeks_with_purchase, days_since_last)
        else:
            score = the_score(line, chances.of_models, places, chances.stacks, chances.of_cascades)
        return measured_by_week(line, score, rows.weeks, rows.starts, bought)

    # Several lines at a time. The sorting inside leaves the other cores free to work.
    with ThreadPoolExecutor(max_workers=THREADS) as workers:
        measured = [row for of_line in workers.map(one, lines) for row in of_line]
    say(
        f"Measured {len(lines)} lines in {len(rows.weeks)} weeks in "
        f"{time.monotonic() - started:.0f} seconds"
    )
    return measured


# ----------------------------------------------------------------------------------------
# The tables
# ----------------------------------------------------------------------------------------


def millionths(value: float | None) -> int | None:
    return None if value is None else int(round(value * MILLION))


def tables_of(
    the_round: Round,
    lines: tuple[Line, ...],
    chances: Chances,
    bought: np.ndarray,
    buying_customers: dict[date, int],
    measured: list[Measured],
    minutes: int,
    today: date,
) -> dict[str, Rows]:
    """The five tables of a round, as rows in the order of their columns."""
    rows, facts = chances.rows, chances.facts
    of_lines = [
        {
            "line_order": line.order,
            "kind": line.kind,
            "way": line.way,
            "line_name": line.name,
            "models": " ".join(line.members) or None,
            "how_many_models": len(line.members),
            "gives_a_chance": line.gives_a_chance,
        }
        for line in lines
    ]
    of_weeks = []
    for number, week in enumerate(rows.weeks):
        answers = bought[rows.of_week(number)]
        of_weeks.append(
            {
                "week_start": week,
                "scored_customers": len(answers),
                "scored_customers_who_bought": int(answers.sum()),
                "buying_customers": buying_customers[week],
                "customers_in_top_tenth": customers_in_top_tenth(len(answers)),
            }
        )
    weekly = [
        {
            "line_order": one.line_order,
            "week_start": one.week_start,
            "top_tenth_customers_who_bought": one.top_tenth_customers_who_bought,
            "area_under_the_curve_in_millionths": millionths(one.area_under_the_curve),
            "log_loss_in_millionths": millionths(one.log_loss),
            "sum_of_scores_in_millionths": one.sum_of_scores_in_millionths,
            "top_tenth_sum_of_scores_in_millionths": one.top_tenth_sum_of_scores_in_millionths,
        }
        for one in measured
    ]
    weights = []
    for order, stack in chances.stacks.items():
        numbers = (stack.starting_point, *stack.weights)
        names = (tables.STARTING_POINT, *stack.members)
        for place, (name, number) in enumerate(zip(names, numbers, strict=True)):
            weights.append(
                {
                    "line_order": order,
                    "input_order": place,
                    "input_name": name,
                    "weight_in_millionths": millionths(number),
                }
            )
    about_the_round = {
        "round_number": the_round.number,
        "round_name": the_round.name,
        "run_on": today,
        "first_week_learned_from": the_round.learn[0],
        "last_week_learned_from": the_round.learn[-1],
        "weeks_learned_from": len(the_round.learn),
        "customer_weeks_learned_from": facts["customer_weeks_learned_from"],
        "customer_weeks_learned_from_that_bought": facts["customer_weeks_learned_from_that_bought"],
        "first_practice_week": the_round.practice[0],
        "practice_weeks": the_round.practice_weeks,
        "practice_customer_weeks": facts["practice_customer_weeks"],
        "practice_customer_weeks_that_bought": facts["practice_customer_weeks_that_bought"],
        "first_scored_week": the_round.scored[0],
        "last_scored_week": the_round.scored[-1],
        "scored_weeks": len(the_round.scored),
        "scored_customer_weeks": len(rows),
        "scored_customer_weeks_that_bought": int(bought.sum()),
        "lines": len(lines),
        "minutes_the_job_took": minutes,
        # The name stands in front, so that a version like 2.5 is never read as a number.
        **{
            f"version_of_{library.replace('-', '_')}": (
                f"{library} {importlib.metadata.version(library)}"
            )
            for library in tables.LIBRARIES
        },
    }
    return {
        tables.LINES: tables.as_rows(tables.LINES, of_lines),
        tables.WEEKS: tables.as_rows(tables.WEEKS, of_weeks),
        tables.WEEKLY: tables.as_rows(tables.WEEKLY, weekly),
        tables.WEIGHTS: tables.as_rows(tables.WEIGHTS, weights),
        tables.RUN: tables.as_rows(tables.RUN, [about_the_round]),
    }


# ----------------------------------------------------------------------------------------
# The whole job
# ----------------------------------------------------------------------------------------


def count_and_tabulate(
    warehouse: Warehouse,
    the_round: Round,
    lines: tuple[Line, ...],
    chances: Chances,
    started: float,
    say: Callable[[str], None] = print,
    today: date | None = None,
) -> dict[str, Rows]:
    """Read who bought in the scored weeks, measure every line, and fill the five tables.

    started is the moment the round began, as time.monotonic gave it.
    """
    say("Only now the job reads who bought in the scored weeks.")
    # The reader of the replay of step 2.3. It wants the scored rows in the form of the
    # replay, and it uses their weeks and their customers. It calls every week a live
    # week, which is right only in round 3, so its line of the log is put right.
    happened = read_what_happened(
        warehouse,
        Scored(the_round.scored, chances.rows, np.zeros(0, dtype=np.int32), "", {}),
        lambda line: say(line.replace(" live weeks", " scored weeks")),
    )
    measured = measure_everything(lines, chances, happened.bought, say)
    minutes = int(round((time.monotonic() - started) / 60))
    say(
        f"The round took {minutes} minutes. Most memory in use at one time: {most_memory_so_far()}."
    )
    return tables_of(
        the_round,
        lines,
        chances,
        happened.bought,
        happened.buying_customers,
        measured,
        minutes,
        today or date.today(),
    )


def work_out(
    warehouse: Warehouse,
    number: int,
    say: Callable[[str], None] = print,
    today: date | None = None,
) -> dict[str, Rows]:
    """Do one round and return its five tables, unchecked."""
    started = time.monotonic()
    the_round = the_rounds()[number]
    lines = the_lines()
    say(
        f"Round {number}: learn from {len(the_round.learn)} weeks, {the_round.learn[0]} to "
        f"{the_round.learn[-1]}. The last {the_round.practice_weeks} of them are the "
        f"practice weeks. Then score {len(the_round.scored)} weeks, {the_round.scored[0]} to "
        f"{the_round.scored[-1]}, and measure {len(lines)} lines."
    )
    chances = learn_and_score(warehouse, the_round, lines, say)
    return count_and_tabulate(warehouse, the_round, lines, chances, started, say, today)


def run(
    warehouse: Warehouse,
    number: int,
    say: Callable[[str], None] = print,
    show: bool = True,
    smallest_group: int = SMALLEST_GROUP,
    today: date | None = None,
) -> int:
    """Do one round, check its tables, and print them if show says so. All or nothing."""
    checked = tables.check_all(work_out(warehouse, number, say, today), smallest_group)
    if not show:
        for name, rows in checked.items():
            say(f"{name}: {len(rows)} rows and {len(tables.COLUMNS[name])} columns. Safe to print.")
        say(
            f"All {len(checked)} tables are tables of totals. No number was printed: a number "
            "from a tenth of the customers is not a result."
        )
        return 0
    for name, rows in checked.items():
        say(tables.as_log_text(name, rows))
    say(f"Printed {len(checked)} tables of round {number}.")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="One round of the ensemble experiment.")
    parser.add_argument(
        "--target",
        required=True,
        choices=["bigquery", "bigquery_sample", "test_bench"],
        help="the warehouse, by its name in dbt/profiles.yml",
    )
    parser.add_argument(
        "--round",
        required=True,
        type=int,
        choices=sorted(the_rounds()),
        help="1 scores the selection weeks, 2 the judging weeks, 3 the live weeks",
    )
    args = parser.parse_args(argv)
    try:
        warehouse = the_warehouse(args.target)
        # Only the full data gives a result that may be shown.
        code = run(warehouse, args.round, show=args.target == "bigquery")
    except (JobError, AnswersError) as problem:
        print(f"Stopped: {problem}")
        return 1
    read = getattr(warehouse, "bytes_read", None)
    if read is not None:
        print(f"BigQuery read {read / 1024**3:.2f} GiB for this round.")
    return code


if __name__ == "__main__":
    sys.exit(main())
