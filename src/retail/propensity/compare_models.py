"""The likely-buyer job of step 2.2: compare the models, name the best one, store its scores.

    uv run python -m retail.propensity.compare_models --target bigquery

What it does, in this order:

1. It reads the features of the scored customers for the 28 weeks to learn from, with the
   answer to "did the customer buy in the week?". These are the 20 training weeks and the
   8 selection weeks of the plan (plan.py).
2. The comparison. Every model of the list (candidates.py) learns from the training weeks
   and gives every scored customer of the selection weeks a chance to buy. Each is measured
   by the buyers it finds in the top tenth of the customers of a week (measure.py). The two
   simple rules and the three blends are measured the same way.
3. It names the best model by the rule that was written down in advance (the_best).
4. It measures what the best model leans on: for each input, the values are shuffled among
   the customers of a week, and the buyers that are no longer found are counted.
5. The best model learns once more, now from all 28 weeks.
6. It reads the features of the 12 judging weeks, without the answers, and stores the chance
   that the best model gives each customer.

The job never reads the answers of the judging weeks, so it cannot fit itself to them. The
result tables that say how many buyers the best model and the simple rules found in those
weeks are built by dbt afterwards, in SQL (dbt/models/reporting). The job never reads a live
week at all.

What it writes: five tables in the dataset "ml" (dbt/models/ml/sources.yml describes them).

It prints how many rows it read and how long each part took. It prints nothing about how
good a model is, and not which one is the best. The log of a public repository is public, and
a result is shown only after its table has passed the checks.

If nothing has changed since the last run, the job does nothing. It works out one short code
from its own program and the versions of the libraries, and one from the features and the
answers it would read. If both are the codes of the last run, the stored tables are what a
new run would write. "--train-again" runs it anyway.
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import importlib.metadata
import sys
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import numpy as np

from retail.propensity.candidates import (
    A_BLEND,
    A_MODEL,
    A_RULE,
    BLEND,
    BLENDS,
    CANDIDATES,
    SIMPLE_RULE,
    Model,
    blended,
    members_of,
    the_best,
    trained,
)
from retail.propensity.inputs import GROUPS, INPUTS, SQL_FEATURES, model_inputs, place_of
from retail.propensity.measure import (
    MILLION,
    SIMPLE_RULES,
    WeekResult,
    in_millionths,
    measured,
    rule_score,
    top_tenth,
)
from retail.propensity.plan import ROWS_FOR_IMPORTANCE, SEED, Plan, the_plan
from retail.propensity.warehouse import (
    DAY,
    TEXT,
    WHOLE_NUMBER,
    YES_OR_NO,
    Warehouse,
    as_table,
    day,
    query_for_counts,
    query_for_packed_rows,
    the_warehouse,
    unpacked,
)
from retail.reports.answers import fingerprint

# The tables the job writes.
SCORES = "propensity_scores"
SCORED_WEEKS = "propensity_scored_weeks"
CONTEST = "propensity_contest"
IMPORTANCE = "propensity_importance"
RUN = "propensity_run"
TABLES = (SCORES, SCORED_WEEKS, CONTEST, IMPORTANCE, RUN)

# The libraries whose version can change what a model learns.
LIBRARIES = ("numpy", "scipy", "scikit-learn", "lightgbm", "xgboost-cpu")

# Every column of every table the job writes, and what it holds. dbt/models/ml/sources.yml
# describes the same columns in words, and a test makes sure that the two lists agree.
COLUMNS = {
    SCORES: {
        "customer_key": WHOLE_NUMBER,
        "week_start": DAY,
        "score_in_millionths": WHOLE_NUMBER,
    },
    SCORED_WEEKS: {
        "week_start": DAY,
        "model": TEXT,
        "models_in_the_blend": WHOLE_NUMBER,
        "first_training_week": DAY,
        "last_training_week": DAY,
        "training_customer_weeks": WHOLE_NUMBER,
        "training_customer_weeks_that_bought": WHOLE_NUMBER,
        "customer_weeks_learned_from": WHOLE_NUMBER,
        "scored_customers": WHOLE_NUMBER,
        "scores_fingerprint": TEXT,
    },
    CONTEST: {
        "candidate_order": WHOLE_NUMBER,
        "candidate": TEXT,
        "family": TEXT,
        "kind": TEXT,
        "settings": TEXT,
        "inputs": WHOLE_NUMBER,
        "customer_weeks_learned_from": WHOLE_NUMBER,
        "member_1": TEXT,
        "member_2": TEXT,
        "member_3": TEXT,
        "week_start": DAY,
        "scored_customers": WHOLE_NUMBER,
        "scored_customers_who_bought": WHOLE_NUMBER,
        "customers_in_top_tenth": WHOLE_NUMBER,
        "top_tenth_customers_who_bought": WHOLE_NUMBER,
        "area_under_the_curve_in_millionths": WHOLE_NUMBER,
        "log_loss_in_millionths": WHOLE_NUMBER,
        "is_the_best": YES_OR_NO,
    },
    IMPORTANCE: {
        "kind": TEXT,
        "input_order": WHOLE_NUMBER,
        "input_name": TEXT,
        "group_name": TEXT,
        "customer_weeks": WHOLE_NUMBER,
        "customer_weeks_that_bought": WHOLE_NUMBER,
        "top_tenth_customer_weeks_that_bought": WHOLE_NUMBER,
        "top_tenth_customer_weeks_that_bought_when_shuffled": WHOLE_NUMBER,
    },
    RUN: {
        "run_on": DAY,
        "recipe_fingerprint": TEXT,
        "inputs_fingerprint": TEXT,
        "best_candidate": TEXT,
        "first_training_week": DAY,
        "last_training_week": DAY,
        "training_customer_weeks": WHOLE_NUMBER,
        "training_customer_weeks_that_bought": WHOLE_NUMBER,
        "first_selection_week": DAY,
        "last_selection_week": DAY,
        "selection_customer_weeks": WHOLE_NUMBER,
        "selection_customer_weeks_that_bought": WHOLE_NUMBER,
        **{f"version_of_{library.replace('-', '_')}": TEXT for library in LIBRARIES},
    },
}
WHAT_IT_HOLDS = {
    SCORES: (
        "The chance to buy in a judging week that the best model of step 2.2 gives each "
        "scored customer, as a whole number of millionths."
    ),
    SCORED_WEEKS: (
        "One row per week that was scored: which model gave the scores and what it had "
        "learned from."
    ),
    CONTEST: (
        "The comparison of step 2.2: every model, blend and simple rule in each selection "
        "week, with the buyers it found in the top tenth of the customers."
    ),
    IMPORTANCE: (
        "What the best model of step 2.2 leans on: the buyers it finds in the top tenth of "
        "the selection weeks, before and after an input is shuffled among the customers."
    ),
    RUN: (
        "One row about the last run of the likely-buyer job: when it ran, the codes of its "
        "program and of what it read, and the weeks of the comparison."
    ),
}

ONE_INPUT = "One input"
A_GROUP_OF_INPUTS = "A group of inputs"


class JobError(Exception):
    """The warehouse does not hold what the job needs."""


# ----------------------------------------------------------------------------------------
# Reading
# ----------------------------------------------------------------------------------------


@dataclass
class CustomerWeeks:
    """The scored customers of some weeks, week after week, each week by customer number."""

    weeks: tuple[date, ...]
    # The row at which each week starts, and one more number: the row after the last week.
    starts: np.ndarray
    customer_keys: np.ndarray
    # One row of 55 numbers per customer and week (inputs.py).
    inputs: np.ndarray
    # 1 if the customer bought in the week. Nothing for weeks whose answers are not read.
    bought: np.ndarray | None

    def __len__(self) -> int:
        return len(self.customer_keys)

    def of_week(self, number: int) -> slice:
        return slice(int(self.starts[number]), int(self.starts[number + 1]))

    def from_week(self, number: int) -> slice:
        """All rows from one week on."""
        return slice(int(self.starts[number]), len(self))


def read_customer_weeks(
    warehouse: Warehouse, weeks: tuple[date, ...], answers: bool, say: Callable[[str], None]
) -> CustomerWeeks:
    """Read the features of every scored customer of the weeks, and the answers if asked."""
    started = time.monotonic()
    first, last = weeks[0], weeks[-1]
    counts = {
        (week, int(group)): int(customers)
        for week, group, customers in warehouse.ask(query_for_counts(warehouse.marts, first, last))
    }
    if sorted({week for week, _ in counts}) != list(weeks):
        raise JobError("The features do not hold exactly the weeks of the plan.")
    # Where the rows of each group of customers go: week after week, and within a week in
    # the order of the customer numbers. Known in advance, so the groups can arrive in any
    # order.
    place, rows = {}, 0
    for key in sorted(counts):
        place[key] = rows
        rows += counts[key]
    starts = np.array(
        [min(place[key] for key in counts if key[0] == week) for week in weeks] + [rows]
    )

    customer_keys = np.zeros(rows, dtype=np.int64)
    inputs = np.empty((rows, len(INPUTS)), dtype=np.float32)
    bought = np.zeros(rows, dtype=np.uint8) if answers else None
    arrived = set()
    lock = threading.Lock()

    def take(row: tuple) -> None:
        key, customers = (row[0], int(row[1])), int(row[2])
        numbers = [unpacked(text) for text in row[3:]]
        if customers != counts.get(key) or any(len(column) != customers for column in numbers):
            raise JobError("A group of customers arrived with another number of rows.")
        where = slice(place[key], place[key] + customers)
        customer_keys[where] = numbers[0]
        features = dict(zip(SQL_FEATURES, numbers[1 : 1 + len(SQL_FEATURES)], strict=True))
        inputs[where] = model_inputs(features)
        if bought is not None:
            bought[where] = numbers[-1]
        with lock:
            arrived.add(key)

    warehouse.packed(query_for_packed_rows(warehouse.marts, first, last, answers), take)
    if arrived != set(counts):
        raise JobError("Not every group of customers arrived.")
    read = CustomerWeeks(tuple(weeks), starts, customer_keys, inputs, bought)
    for number in range(len(weeks)):
        if np.any(np.diff(customer_keys[read.of_week(number)]) <= 0):
            raise JobError("The customers of a week are not in the order of their numbers.")
    what = "features and answers" if answers else "features, without the answers"
    say(
        f"Read {rows:,} customer-weeks of {len(weeks)} weeks ({what}) "
        f"in {time.monotonic() - started:.0f} seconds"
    )
    return read


# ----------------------------------------------------------------------------------------
# The comparison
# ----------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Standing:
    """How one model, blend or simple rule did in one selection week."""

    order: int
    name: str
    family: str
    kind: str
    settings: str
    how_many_inputs: int
    # How many rows it learned from. Nothing for a blend or a rule.
    learned_from: int | None
    # The models that a blend averages.
    members: tuple[str, ...]
    week: date
    result: WeekResult


@dataclass
class Comparison:
    standings: list[Standing]
    # The buyers each model and blend found in the top tenth over all selection weeks.
    found: dict[str, int]
    # How many scored customers bought in the selection weeks.
    buyers: int
    best: str
    models: dict[str, Model]


def compare(rows: CustomerWeeks, plan: Plan, say: Callable[[str], None]) -> Comparison:
    """Let every model learn from the training weeks and measure it on the selection weeks."""
    training_weeks = len(plan.training_weeks)
    selection = range(training_weeks, len(rows.weeks))
    learn = slice(0, int(rows.starts[training_weeks]))
    judge = rows.from_week(training_weeks)
    inputs_to_judge, answers_to_judge = rows.inputs[judge], rows.bought[judge]
    offset = int(rows.starts[training_weeks])

    def of_week(number: int) -> slice:
        """The rows of a selection week, counted from the first selection week."""
        return slice(int(rows.starts[number]) - offset, int(rows.starts[number + 1]) - offset)

    def by_week(chance: np.ndarray) -> list[WeekResult]:
        return [
            measured(
                in_millionths(chance[of_week(number)]),
                answers_to_judge[of_week(number)],
                chance[of_week(number)],
            )
            for number in selection
        ]

    standings: list[Standing] = []
    found: dict[str, int] = {}
    models: dict[str, Model] = {}
    chances: dict[str, np.ndarray] = {}

    def record(
        name: str,
        family: str,
        kind: str,
        settings: str,
        how_many_inputs: int,
        learned_from: int | None,
        members: tuple[str, ...],
        results: list[WeekResult],
    ) -> None:
        order = len({standing.name for standing in standings}) + 1
        for number, result in zip(selection, results, strict=True):
            standings.append(
                Standing(
                    order,
                    name,
                    family,
                    kind,
                    settings,
                    how_many_inputs,
                    learned_from,
                    members,
                    rows.weeks[number],
                    result,
                )
            )
        found[name] = sum(result.top_tenth_customers_who_bought for result in results)

    for candidate in CANDIDATES:
        started = time.monotonic()
        model, learned_from = trained(candidate, rows.inputs[learn], rows.bought[learn])
        learned = time.monotonic()
        chance = model.chance(inputs_to_judge)
        say(
            f"  {candidate.name}: learned from {learned_from:,} customer-weeks in "
            f"{learned - started:.0f} seconds, scored {len(chance):,} in "
            f"{time.monotonic() - learned:.0f} seconds"
        )
        models[candidate.name], chances[candidate.name] = model, chance
        record(
            candidate.name,
            candidate.family,
            A_MODEL,
            candidate.settings,
            candidate.how_many_inputs,
            learned_from,
            (),
            by_week(chance),
        )

    for blend in BLENDS:
        members = members_of(blend, found)
        chance = blended([chances[member.name] for member in members])
        record(
            blend.name,
            BLEND,
            A_BLEND,
            blend.settings,
            max(member.how_many_inputs for member in members),
            None,
            tuple(member.name for member in members),
            by_week(chance),
        )

    weeks_with_purchase = inputs_to_judge[:, place_of("weeks_with_purchase_last_52")]
    days_since_last = inputs_to_judge[:, place_of("days_since_last_purchase")]
    for rule in SIMPLE_RULES:
        score = rule_score(rule, weeks_with_purchase, days_since_last)
        results = [
            measured(score[of_week(number)], answers_to_judge[of_week(number)])
            for number in selection
        ]
        record(rule, SIMPLE_RULE, A_RULE, "No model, two features", 2, None, (), results)

    buyers = int(answers_to_judge.sum())
    in_the_running = {name: found[name] for name in found if name not in SIMPLE_RULES}
    best = the_best(in_the_running, buyers)
    return Comparison(standings, found, buyers, best, models)


# ----------------------------------------------------------------------------------------
# The best model
# ----------------------------------------------------------------------------------------


def members_of_the_best(comparison: Comparison) -> tuple[str, ...]:
    """The single models behind the best one: itself, or the models that a blend averages."""
    for standing in comparison.standings:
        if standing.name == comparison.best:
            return standing.members or (standing.name,)
    raise JobError("The best model is not among the models that were compared.")


def chance_of_several(models: list[Model]) -> Callable[[np.ndarray], np.ndarray]:
    def chance(inputs: np.ndarray) -> np.ndarray:
        return blended([model.chance(inputs) for model in models])

    return chance


def what_the_best_leans_on(
    rows: CustomerWeeks, plan: Plan, comparison: Comparison, say: Callable[[str], None]
) -> list[dict]:
    """Shuffle each input among the customers of a week and count the buyers no longer found.

    This is measured on the selection weeks, with the best model as it stood in the
    comparison: it had not learned from these weeks. If shuffling an input changes nothing,
    the model does not lean on it. If many buyers drop out of the top tenth, it does.

    Several inputs say similar things, such as the pieces and the spend. Shuffle one of them
    and the model still has the other. So each group of inputs is also shuffled as a whole.
    """
    started = time.monotonic()
    names = members_of_the_best(comparison)
    chance_of = chance_of_several([comparison.models[name] for name in names])
    by_name = {candidate.name: candidate for candidate in CANDIDATES}
    how_many_inputs = max(by_name[name].how_many_inputs for name in names)

    training_weeks = len(plan.training_weeks)
    judge = rows.from_week(training_weeks)
    keys = rows.customer_keys[judge]
    # At most a million rows: every k-th customer, by customer number.
    every = max(1, -(-len(keys) // ROWS_FOR_IMPORTANCE))
    taken = np.flatnonzero(keys % every == 0)
    inputs = rows.inputs[judge][taken]
    bought = rows.bought[judge][taken]
    # The week of every row that was taken, counted from the first selection week.
    starts = rows.starts[training_weeks:] - rows.starts[training_weeks]
    week_of = np.searchsorted(starts, taken, side="right") - 1
    weeks = [np.flatnonzero(week_of == number) for number in range(len(plan.selection_weeks))]

    def found(chance: np.ndarray) -> int:
        score = in_millionths(chance)
        return sum(int(bought[week][top_tenth(score[week])].sum()) for week in weeks)

    before = found(chance_of(inputs))

    def after_shuffling(columns: list[int], order: int) -> int:
        dice = np.random.default_rng([SEED, order])
        kept = inputs[:, columns].copy()
        for week in weeks:
            # The same new order for all columns, so that the inputs of a group still
            # belong to one customer. Only who they belong to is changed.
            inputs[np.ix_(week, columns)] = kept[week][dice.permutation(len(week))]
        after = found(chance_of(inputs))
        inputs[:, columns] = kept
        return after

    measured_rows = []
    order = 0
    in_use = INPUTS[:how_many_inputs]
    for group, title in GROUPS.items():
        columns = [place for place, one in enumerate(in_use) if one.group == group]
        if not columns:
            continue
        order += 1
        after = after_shuffling(columns, order)
        measured_rows.append((A_GROUP_OF_INPUTS, order, title, title, after))
    for place, one in enumerate(in_use):
        order += 1
        after = after_shuffling([place], order)
        measured_rows.append(
            (ONE_INPUT, order, one.name.replace("_", " "), GROUPS[one.group], after)
        )
    # How many inputs the best model has would tell which one it is, so it is not printed.
    say(
        f"Measured what the best model leans on, on {len(taken):,} customer-weeks, "
        f"in {time.monotonic() - started:.0f} seconds"
    )
    return [
        {
            "kind": kind,
            "input_order": order,
            "input_name": name,
            "group_name": group,
            "customer_weeks": len(taken),
            "customer_weeks_that_bought": int(bought.sum()),
            "top_tenth_customer_weeks_that_bought": before,
            "top_tenth_customer_weeks_that_bought_when_shuffled": after,
        }
        for kind, order, name, group, after in measured_rows
    ]


def train_the_best(
    rows: CustomerWeeks, comparison: Comparison, say: Callable[[str], None]
) -> tuple[Callable[[np.ndarray], np.ndarray], int]:
    """The best model learns once more, from the training and the selection weeks together.

    Returns what gives a chance to every row of inputs, and the largest number of rows that
    one of its models learned from.
    """
    started = time.monotonic()
    by_name = {candidate.name: candidate for candidate in CANDIDATES}
    models, learned_from = [], 0
    for name in members_of_the_best(comparison):
        model, rows_used = trained(by_name[name], rows.inputs, rows.bought)
        models.append(model)
        learned_from = max(learned_from, rows_used)
    # One line for the whole of it. A line for each model would tell whether the best one
    # is a blend, and the number of rows whether it is one of the slower methods.
    say(f"  The best model learned once more in {time.monotonic() - started:.0f} seconds")
    return chance_of_several(models), learned_from


# ----------------------------------------------------------------------------------------
# Has anything changed since the last run?
# ----------------------------------------------------------------------------------------


# The files that decide what the job writes. A change to one of them makes the job run again.
# A file that is added to the folder later does not, as long as none of these files uses it.
THE_PROGRAM = (
    "candidates.py",
    "compare_models.py",
    "inputs.py",
    "measure.py",
    "network.py",
    "plan.py",
    "warehouse.py",
)


def code_of_the_recipe(
    folder: Path = Path(__file__).parent, files: tuple[str, ...] = THE_PROGRAM
) -> str:
    """A short code worked out from the program of the job and the versions of the libraries.

    The program is the Python files that are named. Comments and the texts that explain a
    file or a function are left out: they do not change what the job does.
    """
    parts = []
    for path in sorted(folder / name for name in files):
        program = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(program):
            body = getattr(node, "body", None)
            if (
                isinstance(body, list)
                and body
                and isinstance(body[0], ast.Expr)
                and isinstance(body[0].value, ast.Constant)
                and isinstance(body[0].value.value, str)
            ):
                body[0] = ast.Pass()
        parts.append(path.name + ast.dump(program))
    parts += [f"{library}=={importlib.metadata.version(library)}" for library in LIBRARIES]
    return fingerprint("\n".join(parts))


def code_of_what_is_read(warehouse: Warehouse, plan: Plan) -> str:
    """A short code worked out from every feature and every answer that the job would read."""
    first = day(plan.training_weeks[0])
    features = warehouse.code_of(
        f"select * from {warehouse.marts}.features_customer_week "
        f"where week_start between {first} and {day(plan.judging_weeks[-1])}"
    )
    answers = warehouse.code_of(
        f"select * from {warehouse.marts}.labels_customer_week "
        f"where week_start between {first} and {day(plan.selection_weeks[-1])}"
    )
    return fingerprint(f"{features} {answers}")


def nothing_changed(warehouse: Warehouse, recipe: str, what_is_read: str) -> bool:
    """True if the stored tables are what a new run would write."""
    if not set(TABLES) <= warehouse.tables_of_the_job():
        return False
    last = warehouse.ask(f"select recipe_fingerprint, inputs_fingerprint from {warehouse.ml}.{RUN}")
    return last == [(recipe, what_is_read)]


# ----------------------------------------------------------------------------------------
# Writing
# ----------------------------------------------------------------------------------------


def millionths(value: float | None) -> int | None:
    return None if value is None else int(round(value * MILLION))


def contest_columns(comparison: Comparison) -> dict[str, list]:
    standings = comparison.standings

    def member(place: int) -> list:
        return [
            standing.members[place] if len(standing.members) > place else None
            for standing in standings
        ]

    return {
        "candidate_order": [standing.order for standing in standings],
        "candidate": [standing.name for standing in standings],
        "family": [standing.family for standing in standings],
        "kind": [standing.kind for standing in standings],
        "settings": [standing.settings for standing in standings],
        "inputs": [standing.how_many_inputs for standing in standings],
        "customer_weeks_learned_from": [standing.learned_from for standing in standings],
        "member_1": member(0),
        "member_2": member(1),
        "member_3": member(2),
        "week_start": [standing.week for standing in standings],
        "scored_customers": [standing.result.scored_customers for standing in standings],
        "scored_customers_who_bought": [
            standing.result.scored_customers_who_bought for standing in standings
        ],
        "customers_in_top_tenth": [
            standing.result.customers_in_top_tenth for standing in standings
        ],
        "top_tenth_customers_who_bought": [
            standing.result.top_tenth_customers_who_bought for standing in standings
        ],
        "area_under_the_curve_in_millionths": [
            millionths(standing.result.area_under_the_curve) for standing in standings
        ],
        "log_loss_in_millionths": [millionths(standing.result.log_loss) for standing in standings],
        "is_the_best": [standing.name == comparison.best for standing in standings],
    }


def columns_of(rows: list[dict]) -> dict[str, list]:
    return {name: [row[name] for row in rows] for name in rows[0]}


def run(
    warehouse: Warehouse,
    say: Callable[[str], None] = print,
    train_again: bool = False,
    today: date | None = None,
) -> int:
    plan = the_plan()
    recipe = code_of_the_recipe()
    what_is_read = code_of_what_is_read(warehouse, plan)
    if not train_again and nothing_changed(warehouse, recipe, what_is_read):
        say(
            "Nothing has changed since the last run: the same program, the same libraries, "
            "the same features and answers. The stored tables are kept."
        )
        return 0

    started = time.monotonic()
    say(
        f"The plan: {len(plan.training_weeks)} training weeks from {plan.training_weeks[0]}, "
        f"{len(plan.selection_weeks)} selection weeks from {plan.selection_weeks[0]}, "
        f"{len(plan.judging_weeks)} judging weeks from {plan.judging_weeks[0]}. "
        f"The live weeks begin on {plan.first_live_week} and are never read."
    )
    rows = read_customer_weeks(warehouse, plan.weeks_to_learn_from, answers=True, say=say)
    training_weeks = len(plan.training_weeks)
    in_training = int(rows.starts[training_weeks])
    say(
        f"The comparison: {len(CANDIDATES)} models, {len(BLENDS)} blends and "
        f"{len(SIMPLE_RULES)} simple rules. Each model learns from the training weeks "
        f"({in_training:,} customer-weeks) and is measured on the selection weeks "
        f"({len(rows) - in_training:,})."
    )
    comparison = compare(rows, plan, say)
    importance = what_the_best_leans_on(rows, plan, comparison, say)
    members = members_of_the_best(comparison)
    # The models of the comparison are not needed any more. This frees their memory.
    comparison.models.clear()
    say("The best model learns once more, from the training and the selection weeks together.")
    chance_of, learned_from = train_the_best(rows, comparison, say)
    facts = {
        "model": comparison.best,
        "models_in_the_blend": len(members),
        "first_training_week": rows.weeks[0],
        "last_training_week": rows.weeks[-1],
        "training_customer_weeks": len(rows),
        "training_customer_weeks_that_bought": int(rows.bought.sum()),
        "customer_weeks_learned_from": learned_from,
    }
    run_row = {
        "run_on": today or date.today(),
        "recipe_fingerprint": recipe,
        "inputs_fingerprint": what_is_read,
        "best_candidate": comparison.best,
        "first_training_week": plan.training_weeks[0],
        "last_training_week": plan.training_weeks[-1],
        "training_customer_weeks": in_training,
        "training_customer_weeks_that_bought": int(rows.bought[:in_training].sum()),
        "first_selection_week": plan.selection_weeks[0],
        "last_selection_week": plan.selection_weeks[-1],
        "selection_customer_weeks": len(rows) - in_training,
        "selection_customer_weeks_that_bought": comparison.buyers,
        # The name stands in front, so that a version like 2.5 is never read as a number.
        **{
            f"version_of_{library.replace('-', '_')}": (
                f"{library} {importlib.metadata.version(library)}"
            )
            for library in LIBRARIES
        },
    }
    # The rows to learn from are not needed any more. The judging weeks take their place.
    del rows

    to_score = read_customer_weeks(warehouse, plan.judging_weeks, answers=False, say=say)
    scoring = time.monotonic()
    scores = in_millionths(chance_of(to_score.inputs))
    say(f"Scored {len(scores):,} customer-weeks in {time.monotonic() - scoring:.0f} seconds")
    customers_of = np.diff(to_score.starts)
    weeks = np.array(plan.judging_weeks, dtype="datetime64[D]")
    # A word stands in front, so that the code can never be read as a number.
    code = (
        "scores-"
        + (hashlib.sha256(to_score.customer_keys.tobytes() + scores.tobytes()).hexdigest()[:16])
    )

    writing = time.monotonic()
    tables = {
        SCORES: {
            "customer_key": to_score.customer_keys,
            "week_start": np.repeat(weeks, customers_of),
            "score_in_millionths": scores.astype(np.int64),
        },
        SCORED_WEEKS: columns_of(
            [
                {
                    "week_start": week,
                    **facts,
                    "scored_customers": int(customers),
                    "scores_fingerprint": code,
                }
                for week, customers in zip(plan.judging_weeks, customers_of, strict=True)
            ]
        ),
        CONTEST: contest_columns(comparison),
        IMPORTANCE: columns_of(importance),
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
    parser = argparse.ArgumentParser(description="Compare the models and score the customers.")
    parser.add_argument(
        "--target",
        required=True,
        choices=["bigquery", "bigquery_sample", "test_bench"],
        help="the warehouse, by its name in dbt/profiles.yml",
    )
    parser.add_argument(
        "--train-again",
        action="store_true",
        help="run even if nothing has changed since the last run",
    )
    args = parser.parse_args(argv)
    try:
        warehouse = the_warehouse(args.target)
        code = run(warehouse, train_again=args.train_again)
    except JobError as problem:
        print(f"Stopped: {problem}")
        return 1
    read = getattr(warehouse, "bytes_read", None)
    if read is not None:
        print(f"BigQuery read {read / 1024**3:.2f} GiB for this job.")
    return code


if __name__ == "__main__":
    sys.exit(main())
