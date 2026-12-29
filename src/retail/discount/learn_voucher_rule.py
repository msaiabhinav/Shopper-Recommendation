"""The job of step 3.2: learn the yes or no rule on the voucher test and score its customers.

The voucher test is not H&M's data. The online shop Lazada once gave vouchers to some of its
customers by chance and published what happened, with the research paper DESCN (KDD 2022).
docs/data_card.md has the source. The project sends nothing to anybody: it only reads those
published results. This job reads the tables of the voucher test and no table of H&M's.

Run it like this:

    python -m retail.discount.learn_voucher_rule --target bigquery

What it does, by the rules of docs/decisions.md, "Step 3.2":

1. It reads the customers of the random part of the test from the view voucher_model_inputs:
   the quarter of the test each belongs to, whether they got a voucher, whether they
   responded, and the 57 facts that a model may read.
2. For each of the four quarters, models learn from the customers of the other three
   quarters and score the customers of this one. So every customer gets scores, and no
   score comes from a model that saw the customer.
3. Each customer gets three scores, one for each order that the step tries:

     Two models          the rule of the step. One model learns who responds among the
                         customers with a voucher, one among those without. The score is
                         the first chance minus the second: what a voucher adds.
     X-learner           a second way to learn the same thing, which the design names.
                         It takes the two models above, works out for every customer to
                         learn from what the voucher seems to have added, and lets two more
                         models learn that number.
     Likely to respond   the plain way: one model of who responds at all. It says nothing
                         about what a voucher adds.

4. It writes the scores and one row about the run into the dataset of the model jobs.

The job turns no score into a yes or a no and counts no response among the customers it
scored: dbt does that (dbt/models/reporting, the tables whose names start with
"voucher_rule"). Its log shows counts and times, and nothing about how good a rule is.

The job does nothing if neither its program nor what it reads has changed since its last
run: it keeps two short codes with its tables, one from its own program and the versions of
the libraries, and one from what it would read.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import numpy as np

from retail.discount.rule_plan import (
    BILLION,
    INPUT_FACTS,
    LEARNING_RATE,
    LEAVES,
    LIKELY_TO_RESPOND,
    QUARTERS,
    SCORE_COLUMNS,
    SEED,
    SHARE_OF_INPUTS_PER_TREE,
    SHARE_OF_ROWS_PER_TREE,
    SMALLEST_LEAF,
    THREADS,
    TREES,
    TWO_MODELS,
    X_LEARNER,
)
from retail.discount.voucher_test import shown
from retail.propensity.compare_models import (
    LIBRARIES,
    JobError,
    code_of_the_recipe,
    columns_of,
)
from retail.propensity.warehouse import (
    DAY,
    TEXT,
    WHOLE_NUMBER,
    Warehouse,
    as_table,
    the_warehouse,
    unpacked,
)

SCORES = "voucher_scores"
RUN = "voucher_run"
TABLES = (SCORES, RUN)

# Every column of every table the job writes, and what it holds. dbt/models/ml/sources.yml
# describes the same columns in words, and a test makes sure that the two lists agree.
COLUMNS = {
    SCORES: {
        "data_id": TEXT,
        "test_quarter": WHOLE_NUMBER,
        SCORE_COLUMNS[TWO_MODELS]: WHOLE_NUMBER,
        SCORE_COLUMNS[X_LEARNER]: WHOLE_NUMBER,
        SCORE_COLUMNS[LIKELY_TO_RESPOND]: WHOLE_NUMBER,
    },
    RUN: {
        "run_on": DAY,
        "recipe_fingerprint": TEXT,
        "inputs_fingerprint": TEXT,
        "customers": WHOLE_NUMBER,
        "quarters": WHOLE_NUMBER,
        "inputs": WHOLE_NUMBER,
        "customers_in_the_smallest_quarter": WHOLE_NUMBER,
        "customers_in_the_largest_quarter": WHOLE_NUMBER,
        "trees": WHOLE_NUMBER,
        "leaves": WHOLE_NUMBER,
        "smallest_leaf": WHOLE_NUMBER,
        "seed": WHOLE_NUMBER,
        "scores_fingerprint": TEXT,
        **{f"version_of_{library.replace('-', '_')}": TEXT for library in LIBRARIES},
    },
}
WHAT_IT_HOLDS = {
    SCORES: (
        "The voucher test, step 3.2. Not H&M's data: the online shop Lazada published the "
        "test with the paper DESCN (KDD 2022). One row for each customer of the random part: "
        "three scores, each from models that learned from the other three quarters of the "
        "test. A score is an order of the customers of a quarter, never a chance. The job "
        "that learns the yes or no rule on the voucher test wrote it."
    ),
    RUN: (
        "One row about the last run of the job that learns the yes or no rule on the "
        "voucher test (step 3.2): when it ran, the codes of its program and of what it "
        "read, how many customers it scored and with which settings."
    ),
}

# The files that decide what the job writes. A change to one of them makes the job run again.
THE_PROGRAM = ("learn_voucher_rule.py", "rule_plan.py")

# The view with everything the job may read.
INPUTS = "voucher_model_inputs"

# The customers travel from the warehouse in groups of this many, each group as one row with
# one long piece of text for each column (src/retail/propensity/warehouse.py explains why).
# A group is small enough for a row to stay near one megabyte, however long the file writes
# a number.
CUSTOMERS_IN_A_GROUP = 1_000


@dataclass(frozen=True)
class Customers:
    """The customers of the random part, in the order of their row numbers read as text."""

    data_ids: list[str]
    quarters: np.ndarray
    got_voucher: np.ndarray
    responded: np.ndarray
    # One row per customer and one column per fact of INPUT_FACTS, in that order.
    inputs: np.ndarray

    def __len__(self) -> int:
        return len(self.data_ids)


# ----------------------------------------------------------------------------------------
# Reading
# ----------------------------------------------------------------------------------------


def query_for_the_customers(marts: str) -> str:
    """Everything the job reads, one packed row for each group of customers.

    The customers are put in groups by the order of their row numbers. That order is worked
    out on the row numbers alone, so that the warehouse sorts one short column and not all
    the facts, and each customer then finds their group by their row number.
    """
    facts = [f"f{number}" for number in INPUT_FACTS]

    def packed(value: str) -> str:
        return f"string_agg({value}, ',' order by inputs.data_id)"

    columns = [
        f"{packed('inputs.data_id')} as data_ids",
        f"{packed('cast(inputs.test_quarter as string)')} as test_quarters",
        f"{packed('cast(inputs.got_voucher as string)')} as got_voucher",
        f"{packed('cast(inputs.responded as string)')} as responded",
        # The facts are text already: the file's own way of writing each number.
        *(f"{packed(f'inputs.{fact}')} as {fact}" for fact in facts),
    ]
    separator = ",\n            "
    return f"""
        with numbered as (
            select
                data_id,
                cast(
                    floor((row_number() over (order by data_id) - 1) / {CUSTOMERS_IN_A_GROUP})
                    as int64
                ) as travel_group
            from {marts}.{INPUTS}
        )
        select
            numbered.travel_group,
            count(*) as customers,
            {separator.join(columns)}
        from {marts}.{INPUTS} as inputs
        inner join numbered
            on inputs.data_id = numbered.data_id
        group by numbered.travel_group
    """


def read_the_customers(warehouse: Warehouse) -> Customers:
    """Read the view of the inputs and unpack it."""
    groups: dict[int, tuple] = {}

    def take(row: tuple) -> None:
        travel_group, customers, data_ids, quarters, got_voucher, responded, *facts = row
        unpacked_row = (
            data_ids.split(","),
            unpacked(quarters),
            unpacked(got_voucher),
            unpacked(responded),
            [unpacked(fact, np.float64) for fact in facts],
        )
        lengths = {len(unpacked_row[0]), *(len(part) for part in unpacked_row[1:4])}
        lengths |= {len(fact) for fact in unpacked_row[4]}
        if lengths != {customers} or len(facts) != len(INPUT_FACTS):
            raise JobError("A group of customers did not arrive whole from the warehouse.")
        groups[int(travel_group)] = unpacked_row

    warehouse.packed(query_for_the_customers(warehouse.marts), take)
    data_ids: list[str] = []
    for travel_group in sorted(groups):
        data_ids += groups[travel_group][0]

    def joined(place: int, kind: type) -> np.ndarray:
        parts = [groups[travel_group][place] for travel_group in sorted(groups)]
        return np.concatenate(parts).astype(kind) if parts else np.zeros(0, dtype=kind)

    inputs = np.zeros((len(data_ids), len(INPUT_FACTS)), dtype=np.float64)
    start = 0
    for travel_group in sorted(groups):
        facts = groups[travel_group][4]
        inputs[start : start + len(facts[0])] = np.column_stack(facts)
        start += len(facts[0])
    # The order of the customers decides which of them a tree leaves out, so it is part of
    # the recipe. It is the order of the row numbers read as text, and Python makes it here,
    # so that it does not hang on how a warehouse sorts text.
    order = sorted(range(len(data_ids)), key=data_ids.__getitem__)
    customers = Customers(
        data_ids=[data_ids[place] for place in order],
        quarters=joined(1, np.int64)[order],
        got_voucher=joined(2, np.int64)[order],
        responded=joined(3, np.int64)[order],
        inputs=inputs[order],
    )
    if len(set(customers.data_ids)) != len(customers):
        raise JobError("Two customers of the voucher test have the same row number.")
    if not np.isfinite(customers.inputs).all():
        raise JobError("A fact of a customer of the voucher test is not a plain number.")
    if not set(customers.quarters.tolist()) <= set(range(1, QUARTERS + 1)):
        raise JobError(f"A customer is in a quarter that is not one of the {QUARTERS}.")
    for flags in (customers.got_voucher, customers.responded):
        if not set(flags.tolist()) <= {0, 1}:
            raise JobError("The voucher or the response of a customer is neither 1 nor 0.")
    return customers


# ----------------------------------------------------------------------------------------
# Learning
# ----------------------------------------------------------------------------------------

Model = Callable[[np.ndarray], np.ndarray]


def the_same_for_everybody(number: float) -> Model:
    return lambda inputs: np.full(len(inputs), number, dtype=np.float64)


def learned(inputs: np.ndarray, numbers: np.ndarray, what: str) -> Model:
    """A model that learned to say the number of a customer from their facts.

    what is "binary" where the number is 1 or 0, and the model then gives a chance. It is
    "regression" where the number can be anything.

    A model needs customers to learn from. With fewer than two leaves' worth of them no tree
    can make a single cut, and with numbers that are all the same there is nothing to learn.
    In both cases the model says the average of the numbers for everybody, and 0 if there is
    nobody at all.
    """
    if len(numbers) == 0:
        return the_same_for_everybody(0.0)
    if len(numbers) < 2 * SMALLEST_LEAF or numbers.min() == numbers.max():
        return the_same_for_everybody(float(numbers.mean()))
    import lightgbm

    settings = {
        "objective": what,
        "learning_rate": LEARNING_RATE,
        "num_leaves": LEAVES,
        "min_data_in_leaf": SMALLEST_LEAF,
        "bagging_fraction": SHARE_OF_ROWS_PER_TREE,
        "bagging_freq": 1,
        "feature_fraction": SHARE_OF_INPUTS_PER_TREE,
        "seed": SEED,
        "deterministic": True,
        "force_col_wise": True,
        "num_threads": THREADS,
        "verbosity": -1,
    }
    rows = lightgbm.Dataset(
        np.ascontiguousarray(inputs, dtype=np.float64),
        label=np.ascontiguousarray(numbers, dtype=np.float64),
    )
    model = lightgbm.train(settings, rows, num_boost_round=TREES)
    return lambda inputs: np.asarray(model.predict(inputs, num_threads=THREADS), dtype=np.float64)


def in_billionths(scores: np.ndarray) -> np.ndarray:
    return np.rint(scores * BILLION).astype(np.int64)


def scores_of_a_quarter(customers: Customers, quarter: int) -> dict[int, np.ndarray]:
    """The three scores of the customers of one quarter, from models of the other quarters."""
    judged = customers.quarters == quarter
    with_voucher = ~judged & (customers.got_voucher == 1)
    without_voucher = ~judged & (customers.got_voucher == 0)
    inputs, responded = customers.inputs, customers.responded.astype(np.float64)

    # Two models: who responds with a voucher, and who responds without.
    responds_with = learned(inputs[with_voucher], responded[with_voucher], "binary")
    responds_without = learned(inputs[without_voucher], responded[without_voucher], "binary")
    two_models = responds_with(inputs[judged]) - responds_without(inputs[judged])

    # X-learner. For a customer to learn from who got a voucher: what they did, minus what
    # the model of the customers without a voucher expects of them. For one who got none:
    # what the model of the customers with a voucher expects of them, minus what they did.
    # Two more models learn those numbers, and the two are put together: each counts with
    # the share of the customers to learn from that the other one learned from.
    added_with = responded[with_voucher] - responds_without(inputs[with_voucher])
    added_without = responds_with(inputs[without_voucher]) - responded[without_voucher]
    adds_by_those_with = learned(inputs[with_voucher], added_with, "regression")
    adds_by_those_without = learned(inputs[without_voucher], added_without, "regression")
    learners = int(with_voucher.sum() + without_voucher.sum())
    share_with = float(with_voucher.sum()) / learners if learners else 0.0
    x_learner = share_with * adds_by_those_without(inputs[judged]) + (
        1 - share_with
    ) * adds_by_those_with(inputs[judged])

    # Likely to respond: one model of who responds, whether they got a voucher or not.
    responds = learned(inputs[~judged], responded[~judged], "binary")
    likely_to_respond = responds(inputs[judged])

    return {
        TWO_MODELS: in_billionths(two_models),
        X_LEARNER: in_billionths(x_learner),
        LIKELY_TO_RESPOND: in_billionths(likely_to_respond),
    }


def score_the_customers(customers: Customers, say: Callable[[str], None]) -> dict[int, np.ndarray]:
    """Three scores for every customer, quarter by quarter."""
    scores = {rule: np.zeros(len(customers), dtype=np.int64) for rule in SCORE_COLUMNS}
    for quarter in range(1, QUARTERS + 1):
        started = time.monotonic()
        judged = customers.quarters == quarter
        if judged.any():
            for rule, of_the_quarter in scores_of_a_quarter(customers, quarter).items():
                scores[rule][judged] = of_the_quarter
        say(
            f"  quarter {quarter}: {shown(int(judged.sum()))} customers scored by models "
            f"that learned from {shown(int((~judged).sum()))} others, in "
            f"{time.monotonic() - started:.0f} seconds"
        )
    return scores


# ----------------------------------------------------------------------------------------
# Running again only when something has changed
# ----------------------------------------------------------------------------------------


def code_of_the_job() -> str:
    """A short code worked out from the program of this job and the versions of the libraries."""
    return code_of_the_recipe(Path(__file__).parent, THE_PROGRAM)


def code_of_what_is_read(warehouse: Warehouse) -> str:
    """A short code worked out from every row of the view that the job reads."""
    return warehouse.code_of(f"select * from {warehouse.marts}.{INPUTS}")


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
    recipe = code_of_the_job()
    what_is_read = code_of_what_is_read(warehouse)
    if not run_again and nothing_changed(warehouse, recipe, what_is_read):
        say(
            "Nothing has changed since the last run: the same program, the same libraries, "
            "the same customers and facts of the voucher test. The stored tables are kept."
        )
        return 0

    started = time.monotonic()
    customers = read_the_customers(warehouse)
    sizes = [int((customers.quarters == quarter).sum()) for quarter in range(1, QUARTERS + 1)]
    say(
        f"The yes or no rule on the voucher test: {shown(len(customers))} customers of the "
        f"random part in {QUARTERS} quarters, with {len(INPUT_FACTS)} facts each, read in "
        f"{time.monotonic() - started:.0f} seconds."
    )
    scores = score_the_customers(customers, say)
    # A word stands in front, so that the code can never be read as a number.
    code = hashlib.sha256("\n".join(customers.data_ids).encode())
    for rule in sorted(scores):
        code.update(scores[rule].tobytes())

    run_row = {
        "run_on": today or date.today(),
        "recipe_fingerprint": recipe,
        "inputs_fingerprint": what_is_read,
        "customers": len(customers),
        "quarters": QUARTERS,
        "inputs": len(INPUT_FACTS),
        "customers_in_the_smallest_quarter": min(sizes),
        "customers_in_the_largest_quarter": max(sizes),
        "trees": TREES,
        "leaves": LEAVES,
        "smallest_leaf": SMALLEST_LEAF,
        "seed": SEED,
        "scores_fingerprint": "scores-" + code.hexdigest()[:16],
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
            "data_id": customers.data_ids,
            "test_quarter": customers.quarters,
            **{SCORE_COLUMNS[rule]: scores[rule] for rule in SCORE_COLUMNS},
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
        description="Learn the yes or no rule on the voucher test and score its customers."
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
