"""Step 3.2: the yes or no rule on the voucher test, worked out a second time.

The voucher test is another company's data. Everything here runs on made-up rows with the 86
columns of the real files, and none of it feeds a result of the project.

What these tests make sure of:

- the settings of the job are those of dbt, and the facts that a model may read are the
  ones that step 3.1 found alike between the two groups of the test
- the quarters, the scores, the places and all six result tables come out the same when
  plain Python works them out a second time, row by row, with the rule on small groups
  switched off and switched on
- no score of a customer rests on that customer's own voucher or answer, and a job that is
  made to learn from the customers it scores is caught
- the job runs again only when something has changed, and its log names no result
- the check of the step says what the tables show, for every outcome
"""

from __future__ import annotations

import csv
import hashlib
import re
import shutil
from collections import Counter, defaultdict
from datetime import date
from math import sqrt
from pathlib import Path

import duckdb
import numpy as np
import pytest
import yaml
from local_bench import (
    DBT_PROJECT,
    NEEDS_THE_SCORES,
    ROOT,
    fill_raw_tables,
    made_up_facts,
    run_dbt,
    voucher_rows,
)
from test_voucher_readout import EMPTY_GROUP_WORLD, MAIN_WORLD, SMALL_GROUP_WORLD

from retail.discount import learn_voucher_rule, rule_plan
from retail.propensity.warehouse import TestBench
from retail.reports import voucher_rule
from retail.reports.answers import VOUCHER_RULE, AnswersError, check_table
from retail.reports.voucher_page import furthest_by_chance
from retail.reports.voucher_readout import Z_OF_95_PERCENT, newcombe_range, wilson_range

THE_VOUCHER_TEST = "source:voucher_test+"
THE_TABLES_OF_THE_JOB = "source:ml.voucher_scores+ source:ml.voucher_run+"
TABLES = tuple(table.name for table in VOUCHER_RULE.tables)
RUN_ON = date(2026, 12, 29)
RULES = (1, 2, 3)
SCORE_COLUMNS = {
    1: "two_models_in_billionths",
    2: "x_learner_in_billionths",
    3: "likely_to_respond_in_billionths",
}

Row = dict[str, object]

# ----------------------------------------------------------------------------------------
# Made-up voucher tests
# ----------------------------------------------------------------------------------------


def a_made_up_customer(number: int, facts: list[float]) -> tuple[int, int, list[float]]:
    """One made-up customer: whether they got a voucher, whether they responded, the facts.

    Three facts that a model may read decide how likely a response is, and one of them
    decides what a voucher adds. So a model has something to learn here.
    """
    got_voucher = 1 if (number * 7 + number // 13) % 100 < 52 else 0
    likely = 6 + 10 * (facts[1] > 0.5) + 8 * (facts[2] > 0.4)
    added = 14 * (facts[3] > 0.5) * got_voucher
    responded = 1 if (number * 31 + 17) % 100 < likely + added else 0
    return got_voucher, responded, facts


def the_rich_world() -> tuple[list[tuple[str, ...]], list]:
    """A made-up test that is large enough for a tree to make cuts.

    2,400 customers have facts of their own. Then come customers who are written exactly
    like an earlier one: 40 who make a pair, some with the same voucher as their twin and
    some not, 8 who make four sets of three, and 11 who make one set of twelve.
    """
    customers = [a_made_up_customer(number, made_up_facts(number)) for number in range(2400)]
    twins = [(first, 1) for first in range(40)]
    twins += [(first, 2) for first in range(100, 104)]
    twins += [(200, 11)]
    for first, copies in twins:
        for _ in range(copies):
            customers.append(a_made_up_customer(len(customers), made_up_facts(first)))
    return voucher_rows(customers), []


def with_copies(world: tuple[list, list], copies: dict[int, int]) -> tuple[list, list]:
    """A world with more rows: so many copies of the facts of the rows at these places.

    A copy has a row number of its own, the facts of its row, and the other voucher group
    than its row where its own number is odd.
    """
    random_part = list(world[0])
    for place, how_many in copies.items():
        _, responded, got_voucher, *facts = world[0][place]
        for _ in range(how_many):
            number = len(random_part)
            flag = got_voucher if number % 2 == 0 else str(1 - int(got_voucher))
            random_part.append((str(number), responded, flag, *facts))
    return random_part, world[1]


RICH_WORLD = the_rich_world()
# Three customers share their facts: fewer than ten, so the rule on small groups hides it.
FEW_SHARE_WORLD = with_copies(MAIN_WORLD, {0: 2})
# Fourteen customers share their facts. Two of them are a pair in one voucher group, and
# twelve are one set with both groups. So each of the two figures about the shared sets
# would leave 1 to 9 customers over.
UNEVEN_SHARE_WORLD = with_copies(MAIN_WORLD, {1: 1, 0: 11})
NOBODY = ([], [])

# The worlds that are built, each with the smallest group that may be shown.
WORLDS = {
    "rich": (RICH_WORLD, 1),
    "rich, small groups hidden": (RICH_WORLD, 10),
    "tiny": (MAIN_WORLD, 1),
    "tiny, small groups hidden": (MAIN_WORLD, 10),
    "a small group": (SMALL_GROUP_WORLD, 10),
    "nobody without a voucher": (EMPTY_GROUP_WORLD, 1),
    "few share their facts": (FEW_SHARE_WORLD, 10),
    "uneven shared sets": (UNEVEN_SHARE_WORLD, 10),
    "nobody": (NOBODY, 1),
}


class Built:
    """One made-up voucher test, built on the bench: the database and what the job said."""

    def __init__(self, folder: Path, world: tuple[list, list], smallest_group: int):
        self.rows = [tuple(row) for row in world[0]]
        self.smallest_group = smallest_group
        self.folder = folder
        folder.mkdir(parents=True, exist_ok=True)
        self.database = folder / "bench.duckdb"
        fill_raw_tables(self.database, [], [], [], voucher_test=world)
        self.statuses = run_dbt(
            "build",
            self.database,
            folder,
            smallest_group,
            select=THE_VOUCHER_TEST,
            exclude=NEEDS_THE_SCORES,
        )
        self.log: list[str] = []
        bench = TestBench(self.database)
        try:
            assert learn_voucher_rule.run(bench, say=self.log.append, today=RUN_ON) == 0
        finally:
            bench.close()
        self.statuses.update(
            run_dbt("build", self.database, folder, smallest_group, select=THE_TABLES_OF_THE_JOB)
        )

    def table(self, name: str, dataset: str = "reporting") -> list[Row]:
        with duckdb.connect(str(self.database), read_only=True) as bench:
            found = bench.execute(f"select * from {dataset}.{name}")
            names = [column[0] for column in found.description]
            return [dict(zip(names, row, strict=True)) for row in found.fetchall()]

    def tables(self) -> dict[str, list[Row]]:
        return {name: self.table(name) for name in TABLES}


@pytest.fixture(scope="module")
def worlds(tmp_path_factory) -> dict[str, Built]:
    folder = tmp_path_factory.mktemp("voucher_rule")
    return {
        name: Built(folder / re.sub(r"[^a-z]+", "_", name), world, smallest_group)
        for name, (world, smallest_group) in WORLDS.items()
    }


@pytest.fixture(scope="module")
def rich(worlds) -> Built:
    return worlds["rich"]


# ----------------------------------------------------------------------------------------
# The second calculation, in plain Python
# ----------------------------------------------------------------------------------------


def customers_of(rows: list[tuple[str, ...]]) -> list[Row]:
    """The customers of a made-up test with their codes and their quarter, straight from
    the raw rows."""
    found = []
    for data_id, responded, got_voucher, *facts in rows:
        code = hashlib.md5("|".join(facts).encode()).hexdigest()
        found.append(
            {
                "data_id": data_id,
                "got_voucher": int(float(got_voucher)),
                "responded": int(float(responded)),
                "facts": facts,
                "facts_code": code,
                "test_quarter": "0123456789abcdef".index(code[0]) // 4 + 1,
                "tie_code": hashlib.md5(f"voucher customer {data_id}".encode()).hexdigest(),
            }
        )
    sets_of_facts = Counter(customer["facts_code"] for customer in found)
    for customer in found:
        customer["customers_with_these_facts"] = sets_of_facts[customer["facts_code"]]
    return found


def a_second_model(inputs: list[list[float]], numbers: list[float], what: str):
    """A model by the recipe of the step, with every setting written out once more."""
    if not numbers:
        return lambda rows: [0.0] * len(rows)
    if len(numbers) < 400 or len(set(numbers)) == 1:
        average = float(np.mean(np.array(numbers, dtype=np.float64)))
        return lambda rows: [average] * len(rows)
    import lightgbm

    model = lightgbm.train(
        {
            "objective": what,
            "learning_rate": 0.05,
            "num_leaves": 15,
            "min_data_in_leaf": 200,
            "bagging_fraction": 0.8,
            "bagging_freq": 1,
            "feature_fraction": 0.8,
            "seed": 20261229,
            "deterministic": True,
            "force_col_wise": True,
            "num_threads": 4,
            "verbosity": -1,
        },
        lightgbm.Dataset(
            np.array(inputs, dtype=np.float64), label=np.array(numbers, dtype=np.float64)
        ),
        num_boost_round=200,
    )
    return lambda rows: [float(chance) for chance in model.predict(np.array(rows), num_threads=4)]


def billionths(number: float) -> int:
    return int(np.rint(number * 1_000_000_000))


def scores_of(customers: list[Row], learn_from_everybody: bool = False) -> dict[str, dict]:
    """The three scores of every customer, by the number of their row.

    learn_from_everybody is a fault made on purpose: the models then also learn from the
    customers they score.
    """
    ordered = sorted(customers, key=lambda customer: customer["data_id"])
    inputs = {
        customer["data_id"]: [float(customer["facts"][fact]) for fact in rule_plan.INPUT_FACTS]
        for customer in ordered
    }
    scores: dict[str, dict] = {}
    for quarter in (1, 2, 3, 4):
        judged = [customer for customer in ordered if customer["test_quarter"] == quarter]
        learners = [
            customer
            for customer in ordered
            if learn_from_everybody or customer["test_quarter"] != quarter
        ]
        if not judged:
            continue
        with_voucher = [customer for customer in learners if customer["got_voucher"] == 1]
        without = [customer for customer in learners if customer["got_voucher"] == 0]

        def facts_of(group):
            return [inputs[customer["data_id"]] for customer in group]

        def answers_of(group):
            return [float(customer["responded"]) for customer in group]

        responds_with = a_second_model(facts_of(with_voucher), answers_of(with_voucher), "binary")
        responds_without = a_second_model(facts_of(without), answers_of(without), "binary")
        added_with = [
            answer - expected
            for answer, expected in zip(
                answers_of(with_voucher),
                responds_without(facts_of(with_voucher)),
                strict=True,
            )
        ]
        added_without = [
            expected - answer
            for answer, expected in zip(
                answers_of(without), responds_with(facts_of(without)), strict=True
            )
        ]
        adds_by_those_with = a_second_model(facts_of(with_voucher), added_with, "regression")
        adds_by_those_without = a_second_model(facts_of(without), added_without, "regression")
        share_with = len(with_voucher) / len(learners) if learners else 0.0
        responds = a_second_model(facts_of(learners), answers_of(learners), "binary")

        rows = facts_of(judged)
        for customer, chance_with, chance_without, by_with, by_without, chance in zip(
            judged,
            responds_with(rows),
            responds_without(rows),
            adds_by_those_with(rows),
            adds_by_those_without(rows),
            responds(rows),
            strict=True,
        ):
            scores[customer["data_id"]] = {
                1: billionths(chance_with - chance_without),
                2: billionths(share_with * by_without + (1 - share_with) * by_with),
                3: billionths(chance),
            }
    return scores


def tenths_of(customers: list[Row], scores: dict[str, dict]) -> dict[tuple[int, str], int]:
    """The tenth of every customer in every order: the highest scores of a quarter first."""
    found = {}
    for rule in RULES:
        for quarter in (1, 2, 3, 4):
            members = [customer for customer in customers if customer["test_quarter"] == quarter]
            members.sort(
                key=lambda customer: (-scores[customer["data_id"]][rule], customer["tie_code"])
            )
            for place, customer in enumerate(members, start=1):
                found[rule, customer["data_id"]] = (place - 1) * 10 // len(members) + 1
    return found


def may_be_said(count: int, smallest_group: int) -> bool:
    return count == 0 or count >= smallest_group


def counts_of(members: list[Row]) -> tuple[int, int, int, int]:
    with_voucher = [customer for customer in members if customer["got_voucher"] == 1]
    without = [customer for customer in members if customer["got_voucher"] == 0]
    return (
        len(with_voucher),
        sum(customer["responded"] for customer in with_voucher),
        len(without),
        sum(customer["responded"] for customer in without),
    )


def a_group(members: list[Row], smallest_group: int, ranges: bool) -> Row:
    """The counts and figures of a group of customers, as a row of a result table has them.

    The table of the answers has a range next to each of its three figures, and the table
    of the tenths has none.
    """
    with_voucher, with_responded, without, without_responded = counts_of(members)
    names = [
        "customers",
        "customers_with_voucher",
        "customers_with_voucher_who_responded",
        "customers_without_voucher",
        "customers_without_voucher_who_responded",
    ]
    for figure in ("share_with_voucher", "share_without_voucher", "difference"):
        names += [figure, f"{figure}_lowest", f"{figure}_highest"] if ranges else [figure]
    row: Row = dict.fromkeys(names)
    shown = all(
        may_be_said(count, smallest_group)
        for count in (
            with_voucher,
            with_responded,
            with_voucher - with_responded,
            without,
            without_responded,
            without - without_responded,
        )
    )
    if not shown:
        return row
    row["customers"] = with_voucher + without
    row["customers_with_voucher"] = with_voucher
    row["customers_with_voucher_who_responded"] = with_responded
    row["customers_without_voucher"] = without
    row["customers_without_voucher_who_responded"] = without_responded
    if with_voucher:
        row["share_with_voucher"] = with_responded / with_voucher
    if without:
        row["share_without_voucher"] = without_responded / without
    if with_voucher and without:
        row["difference"] = row["share_with_voucher"] - row["share_without_voucher"]
    if ranges:
        if with_voucher:
            lowest, highest = wilson_range(with_responded, with_voucher)
            row["share_with_voucher_lowest"], row["share_with_voucher_highest"] = lowest, highest
        if without:
            lowest, highest = wilson_range(without_responded, without)
            row["share_without_voucher_lowest"] = lowest
            row["share_without_voucher_highest"] = highest
        if with_voucher and without:
            row["difference_lowest"], row["difference_highest"] = newcombe_range(
                (with_responded, with_voucher), (without_responded, without)
            )
    return row


def the_check_row(with_a_yes: Row, with_a_no: Row) -> Row:
    """One row of voucher_rule_check, from the two rows that voucher_rule has for an order."""

    def worked_out(function, *values):
        return None if any(value is None for value in values) else function(*values)

    def over(top, bottom):
        return worked_out(lambda a, b: a / b if b else None, top, bottom)

    yes, no = with_a_yes, with_a_no
    customers = worked_out(lambda a, b: a + b, yes["customers"], no["customers"])
    with_voucher = worked_out(
        lambda a, b: a + b, yes["customers_with_voucher"], no["customers_with_voucher"]
    )
    without = worked_out(
        lambda a, b: a + b, yes["customers_without_voucher"], no["customers_without_voucher"]
    )
    among_with = over(yes["customers_with_voucher"], with_voucher)
    among_without = over(yes["customers_without_voucher"], without)

    def standardised(p, q):
        spread = sqrt((p * (1 - p) + q * (1 - q)) / 2)
        return (p - q) / spread if spread else None

    def in_standard_errors(p, q, first, second):
        error = sqrt(p * (1 - p) / first + q * (1 - q) / second)
        return (p - q) / error if error else None

    difference = worked_out(lambda a, b: a - b, yes["difference"], no["difference"])
    reach_down = worked_out(
        lambda d_yes, low_yes, d_no, high_no: sqrt((d_yes - low_yes) ** 2 + (high_no - d_no) ** 2),
        yes["difference"],
        yes["difference_lowest"],
        no["difference"],
        no["difference_highest"],
    )
    reach_up = worked_out(
        lambda d_yes, high_yes, d_no, low_no: sqrt((high_yes - d_yes) ** 2 + (d_no - low_no) ** 2),
        yes["difference"],
        yes["difference_highest"],
        no["difference"],
        no["difference_lowest"],
    )

    def responding(share_of_yes, share_of_no):
        return worked_out(
            lambda n_yes, p_yes, n_no, p_no, everybody: (
                (n_yes * p_yes + n_no * p_no) / everybody if everybody else None
            ),
            yes["customers"],
            share_of_yes,
            no["customers"],
            share_of_no,
            customers,
        )

    for_all = responding(yes["share_with_voucher"], no["share_with_voucher"])
    with_the_rule = responding(yes["share_with_voucher"], no["share_without_voucher"])
    return {
        "customers": customers,
        "customers_with_voucher": with_voucher,
        "customers_without_voucher": without,
        "share_with_a_yes_with_voucher": among_with,
        "share_with_a_yes_without_voucher": among_without,
        "standardised_difference": worked_out(standardised, among_with, among_without),
        "difference_in_standard_errors": worked_out(
            in_standard_errors, among_with, among_without, with_voucher, without
        ),
        "difference_with_a_yes": yes["difference"],
        "difference_with_a_no": no["difference"],
        "difference_of_differences": difference,
        "difference_of_differences_lowest": worked_out(lambda a, b: a - b, difference, reach_down),
        "difference_of_differences_highest": worked_out(lambda a, b: a + b, difference, reach_up),
        "share_of_vouchers_saved": over(no["customers"], customers),
        "share_responding_with_vouchers_for_all": for_all,
        "share_responding_with_the_rule": with_the_rule,
        "share_responding_with_no_vouchers": responding(
            yes["share_without_voucher"], no["share_without_voucher"]
        ),
        "share_of_responses_kept": over(with_the_rule, for_all),
    }


def same_facts_row(customers: list[Row], smallest_group: int) -> Row:
    sets_of_facts = defaultdict(list)
    for customer in customers:
        sets_of_facts[customer["facts_code"]].append(customer["got_voucher"])
    shared = [flags for flags in sets_of_facts.values() if len(flags) >= 2]
    sharing = sum(len(flags) for flags in shared)
    in_both_groups = sum(len(flags) for flags in shared if len(set(flags)) == 2)
    in_large_sets = sum(len(flags) for flags in shared if len(flags) >= 10)

    def said(count: int) -> bool:
        return may_be_said(count, smallest_group)

    everybody = said(len(customers))
    about_sharing = everybody and said(sharing) and said(len(customers) - sharing)
    return {
        "part_order": 1,
        "part": "Random part",
        "customers": len(customers) if everybody else None,
        "sets_of_facts": len(sets_of_facts) if about_sharing else None,
        "sets_of_facts_shared": len(shared) if about_sharing else None,
        "customers_sharing_their_facts": sharing if about_sharing else None,
        "share_of_customers_sharing_their_facts": (
            sharing / len(customers) if about_sharing and customers else None
        ),
        "customers_in_sets_with_both_groups": (
            in_both_groups
            if about_sharing and said(in_both_groups) and said(sharing - in_both_groups)
            else None
        ),
        "customers_in_sets_of_ten_or_more": (
            in_large_sets
            if about_sharing and said(in_large_sets) and said(sharing - in_large_sets)
            else None
        ),
    }


def within_facts_row(customers: list[Row], smallest_group: int) -> Row:
    cells = defaultdict(list)
    for customer in customers:
        key = tuple(float(customer["facts"][fact]) for fact in rule_plan.FACTS_HELD_FIXED)
        cells[key].append(customer)
    compared, left_out = [], 0
    for members in cells.values():
        with_voucher, with_responded, without, without_responded = counts_of(members)
        if with_voucher and without:
            compared.append((with_voucher, with_responded, without, without_responded))
        else:
            left_out += len(members)
    difference = lowest = highest = None
    if compared:
        everybody = sum(cell[0] + cell[2] for cell in compared)
        weighted = down = up = 0.0
        for with_voucher, with_responded, without, without_responded in compared:
            size = with_voucher + without
            share_with, share_without = with_responded / with_voucher, without_responded / without
            low_with, high_with = wilson_range(with_responded, with_voucher)
            low_without, high_without = wilson_range(without_responded, without)
            weighted += size * (share_with - share_without)
            down += size**2 * ((share_with - low_with) ** 2 + (high_without - share_without) ** 2)
            up += size**2 * ((high_with - share_with) ** 2 + (share_without - low_without) ** 2)
        difference = weighted / everybody
        lowest = (weighted - sqrt(down)) / everybody
        highest = (weighted + sqrt(up)) / everybody
    all_said = may_be_said(len(customers), smallest_group)
    return {
        "part_order": 1,
        "part": "Random part",
        "facts_held_fixed": 3,
        "cells": len(cells),
        "cells_compared": len(compared),
        "customers": len(customers) if all_said else None,
        "customers_left_out": (
            left_out if all_said and may_be_said(left_out, smallest_group) else None
        ),
        "difference": difference,
        "difference_lowest": lowest,
        "difference_highest": highest,
    }


def second_calculation(rows: list[tuple[str, ...]], smallest_group: int) -> dict[str, list[Row]]:
    """All six result tables of the step, from the raw rows of a made-up voucher test."""
    customers = customers_of(rows)
    scores = scores_of(customers)
    tenth = tenths_of(customers, scores)
    names = {1: "Two models", 2: "X-learner", 3: "Likely to respond"}
    answers = {1: "Give a discount", 2: "No discount needed"}

    the_rule, by_tenth, the_check = [], [], []
    for rule in RULES:
        of_an_answer = {}
        for answer in (1, 2):
            members = [
                customer
                for customer in customers
                if (tenth[rule, customer["data_id"]] <= 5) == (answer == 1)
            ]
            of_an_answer[answer] = a_group(members, smallest_group, ranges=True)
            the_rule.append(
                {
                    "rule_order": rule,
                    "rule_name": names[rule],
                    "answer_order": answer,
                    "answer": answers[answer],
                    **of_an_answer[answer],
                }
            )
        the_check.append(
            {
                "rule_order": rule,
                "rule_name": names[rule],
                **the_check_row(of_an_answer[1], of_an_answer[2]),
            }
        )
        for number in range(1, 11):
            members = [
                customer for customer in customers if tenth[rule, customer["data_id"]] == number
            ]
            by_tenth.append(
                {
                    "rule_order": rule,
                    "rule_name": names[rule],
                    "tenth": number,
                    **a_group(members, smallest_group, ranges=False),
                }
            )

    sizes = Counter(customer["test_quarter"] for customer in customers)
    smallest = min(sizes.get(quarter, 0) for quarter in (1, 2, 3, 4))
    largest = max(sizes.get(quarter, 0) for quarter in (1, 2, 3, 4))
    sizes_said = all(
        may_be_said(count, smallest_group) for count in (len(customers), smallest, largest)
    )
    the_model = {
        "part_order": 1,
        "part": "Random part",
        "run_on": RUN_ON,
        "customers": len(customers) if may_be_said(len(customers), smallest_group) else None,
        "quarters": 4,
        "inputs": 57,
        "customers_in_the_smallest_quarter": smallest if sizes_said else None,
        "customers_in_the_largest_quarter": largest if sizes_said else None,
        "trees": 200,
        "leaves": 15,
    }
    return {
        "voucher_rule": the_rule,
        "voucher_rule_check": the_check,
        "voucher_rule_by_tenth": by_tenth,
        "voucher_rule_model": [the_model],
        "voucher_same_facts": [same_facts_row(customers, smallest_group)],
        "voucher_effect_within_facts": [within_facts_row(customers, smallest_group)],
    }


def assert_the_same(found: list[Row], expected: list[Row], table: str) -> None:
    """Two tables hold the same rows. Decimal numbers may differ by a hair."""
    keys = next(entry.keys for entry in VOUCHER_RULE.tables if entry.name == table)

    def in_order(rows: list[Row]) -> list[Row]:
        return sorted(rows, key=lambda row: tuple(row[key] for key in keys))

    assert len(found) == len(expected), table
    # voucher_effect_within_facts rounds its three figures to eight places.
    hair = 2e-8 if table == "voucher_effect_within_facts" else 1e-9
    for found_row, expected_row in zip(in_order(found), in_order(expected), strict=True):
        assert list(found_row) == list(expected_row), table
        for name, value in expected_row.items():
            where = f"{table}, {[found_row[key] for key in keys]}, {name}"
            if isinstance(value, float):
                assert found_row[name] == pytest.approx(value, abs=hair), where
            else:
                assert found_row[name] == value, where
                assert type(found_row[name]) is type(value), where


# ----------------------------------------------------------------------------------------
# The settings
# ----------------------------------------------------------------------------------------


def test_the_plan_of_the_job_is_the_plan_of_dbt():
    settings = yaml.safe_load((DBT_PROJECT / "dbt_project.yml").read_text(encoding="utf-8"))["vars"]
    assert tuple(settings["voucher_rule_inputs"]) == rule_plan.INPUT_FACTS
    assert tuple(settings["voucher_facts_held_fixed"]) == rule_plan.FACTS_HELD_FIXED
    assert settings["voucher_rule_tenths_with_a_yes"] == rule_plan.TENTHS_WITH_A_YES == 5
    assert settings["voucher_test_facts"] == rule_plan.FACTS == 83
    assert rule_plan.QUARTERS == 4 and rule_plan.TENTHS == 10
    assert len(rule_plan.INPUT_FACTS) == 57
    assert list(rule_plan.INPUT_FACTS) == sorted(set(rule_plan.INPUT_FACTS))
    # The rule of the step is the first order, and the words of the answers are the design's.
    assert rule_plan.THE_RULE == rule_plan.TWO_MODELS == 1
    assert rule_plan.RULES == {1: "Two models", 2: "X-learner", 3: "Likely to respond"}
    assert rule_plan.SCORE_COLUMNS == SCORE_COLUMNS
    assert voucher_rule.ANSWERS == {1: "Give a discount", 2: "No discount needed"}
    # The settings of every model, as docs/decisions.md names them.
    assert (rule_plan.TREES, rule_plan.LEAVES, rule_plan.SMALLEST_LEAF) == (200, 15, 200)
    assert (rule_plan.LEARNING_RATE, rule_plan.SEED) == (0.05, 20261229)
    assert rule_plan.SHARE_OF_ROWS_PER_TREE == rule_plan.SHARE_OF_INPUTS_PER_TREE == 0.8
    assert learn_voucher_rule.THE_PROGRAM == ("learn_voucher_rule.py", "rule_plan.py")


def test_the_inputs_are_the_facts_that_step_3_1_found_alike():
    """The saved table of step 3.1 decides which facts a model may read, and nothing else."""
    saved = ROOT / "reports" / "voucher_test" / "discount_balance.csv"
    with saved.open(encoding="utf-8") as file:
        balance = list(csv.DictReader(file))
    assert [row["fact"] for row in balance] == [f"f{number}" for number in range(83)]
    with_one_value, beyond_chance, far_out, alike = [], [], [], []
    compared = sum(1 for row in balance if row["difference_in_standard_errors"])
    for number, row in enumerate(balance):
        if not row["difference_in_standard_errors"]:
            with_one_value.append(number)
            continue
        distance = abs(float(row["difference_in_standard_errors"]))
        (beyond_chance if distance > Z_OF_95_PERCENT else alike).append(number)
        if distance > furthest_by_chance(compared):
            far_out.append(number)
    assert with_one_value == [70]
    assert len(beyond_chance) == 25
    assert tuple(alike) == rule_plan.INPUT_FACTS
    assert tuple(far_out) == rule_plan.FACTS_HELD_FIXED
    # No fact that is held fixed is an input.
    assert not set(rule_plan.FACTS_HELD_FIXED) & set(rule_plan.INPUT_FACTS)


def test_the_codes_follow_their_rule():
    facts = [repr(float(number)) for number in range(83)]
    code = rule_plan.facts_code(facts)
    assert code == hashlib.md5("|".join(facts).encode()).hexdigest()
    assert len(code) == 32
    # The same numbers written another way are another text, and so another code.
    assert rule_plan.facts_code(["0", *facts[1:]]) != code
    with pytest.raises(ValueError, match="83 facts"):
        rule_plan.facts_code(facts[:-1])
    assert [rule_plan.quarter_of(first + "0" * 31) for first in "0123456789abcdef"] == [
        *(1, 1, 1, 1),
        *(2, 2, 2, 2),
        *(3, 3, 3, 3),
        *(4, 4, 4, 4),
    ]
    assert rule_plan.tie_code("17") == hashlib.md5(b"voucher customer 17").hexdigest()
    # Ten customers: one in each tenth. Seven: the tenths 1, 2, 3, 5, 6, 8 and 9.
    assert [rule_plan.tenth_of(place, 10) for place in range(1, 11)] == list(range(1, 11))
    assert [rule_plan.tenth_of(place, 7) for place in range(1, 8)] == [1, 2, 3, 5, 6, 8, 9]
    # With an odd number of customers the one in the middle gets a yes.
    assert [rule_plan.tenth_of(place, 5) <= 5 for place in range(1, 6)] == [True] * 3 + [False] * 2


# ----------------------------------------------------------------------------------------
# The tables, set against the second calculation
# ----------------------------------------------------------------------------------------


def test_every_made_up_test_is_built_and_passes_its_checks(worlds):
    for name, world in worlds.items():
        failed = {
            check for check, status in world.statuses.items() if status not in ("success", "pass")
        }
        assert failed == set(), name
        for table in (*TABLES, "dim_voucher_customers", "voucher_model_inputs"):
            assert world.statuses[table] == "success", (name, table)
        for check in (
            "voucher_customers_follow_their_rule",
            "voucher_scores_fit_the_customers",
            "voucher_rule_counts_every_customer",
            "voucher_rule_figures_follow_their_rule",
            "voucher_second_looks_hold_a_second_count",
        ):
            assert world.statuses[check] == "pass", (name, check)


def test_the_rich_world_is_rich_enough(rich):
    """The made-up test has what the rules are about, so that the tests below mean something."""
    customers = customers_of(rich.rows)
    assert len(customers) == 2459
    sizes = Counter(customer["test_quarter"] for customer in customers)
    assert set(sizes) == {1, 2, 3, 4} and min(sizes.values()) > 500
    # Sets of two, of three and of twelve customers who are written alike.
    assert Counter(Counter(customer["facts_code"] for customer in customers).values()) == {
        1: 2355,
        2: 40,
        3: 4,
        12: 1,
    }
    # The models have enough customers to learn from to make cuts, in every quarter, so the
    # scores of a quarter are many different numbers and not one.
    scores = rich.table("voucher_scores", "ml")
    for column in SCORE_COLUMNS.values():
        for quarter in (1, 2, 3, 4):
            different = {row[column] for row in scores if row["test_quarter"] == quarter}
            assert len(different) > 50, (column, quarter)
    # And some customers of a quarter have the same score, so the tie code is needed.
    assert len({row["two_models_in_billionths"] for row in scores}) < len(scores)


@pytest.mark.parametrize("name", list(WORLDS))
def test_the_customers_have_the_quarter_that_their_facts_give(worlds, name):
    world = worlds[name]
    expected = {customer["data_id"]: customer for customer in customers_of(world.rows)}
    found = world.table("dim_voucher_customers", "marts")
    assert len(found) == len(expected)
    for row in found:
        customer = expected[row["data_id"]]
        for column in (
            "got_voucher",
            "responded",
            "facts_code",
            "customers_with_these_facts",
            "test_quarter",
            "tie_code",
        ):
            assert row[column] == customer[column], (row["data_id"], column)
    # Customers who are written alike are never split between two quarters.
    quarters = defaultdict(set)
    for row in found:
        quarters[row["facts_code"]].add(row["test_quarter"])
    assert all(len(of_a_set) == 1 for of_a_set in quarters.values())
    # The view of the inputs holds the same customers, with the 57 facts as written.
    inputs = world.table("voucher_model_inputs", "marts")
    assert len(inputs) == len(expected)
    if inputs:
        assert list(inputs[0]) == [
            "data_id",
            "test_quarter",
            "got_voucher",
            "responded",
            *(f"f{number}" for number in rule_plan.INPUT_FACTS),
        ]
    for row in inputs:
        customer = expected[row["data_id"]]
        assert row["test_quarter"] == customer["test_quarter"]
        assert (row["got_voucher"], row["responded"]) == (
            customer["got_voucher"],
            customer["responded"],
        )
        for number in rule_plan.INPUT_FACTS:
            assert row[f"f{number}"] == customer["facts"][number]


@pytest.mark.parametrize("name", ["rich", "tiny", "nobody without a voucher", "nobody"])
def test_the_scores_are_those_of_a_second_calculation(worlds, name):
    world = worlds[name]
    customers = customers_of(world.rows)
    expected = scores_of(customers)
    found = world.table("voucher_scores", "ml")
    assert sorted(row["data_id"] for row in found) == sorted(expected)
    quarter = {customer["data_id"]: customer["test_quarter"] for customer in customers}
    for row in found:
        assert row["test_quarter"] == quarter[row["data_id"]]
        for rule, column in SCORE_COLUMNS.items():
            assert row[column] == expected[row["data_id"]][rule], (row["data_id"], column)
    (about_the_run,) = world.table("voucher_run", "ml")
    assert about_the_run["customers"] == len(customers)
    assert about_the_run["run_on"] == RUN_ON
    assert (about_the_run["quarters"], about_the_run["inputs"]) == (4, 57)
    assert (about_the_run["trees"], about_the_run["leaves"]) == (200, 15)
    assert (about_the_run["smallest_leaf"], about_the_run["seed"]) == (200, 20261229)
    assert about_the_run["scores_fingerprint"].startswith("scores-")


@pytest.mark.parametrize("name", list(WORLDS))
def test_the_result_tables_are_those_of_a_second_calculation(worlds, name):
    world = worlds[name]
    expected = second_calculation(world.rows, world.smallest_group)
    found = world.tables()
    for table in TABLES:
        assert_the_same(found[table], expected[table], table)


def test_the_made_up_tests_show_every_case_of_the_rule_on_small_groups(worlds):
    """What the tables say and leave empty, case by case, so that no case goes untested."""
    rich = worlds["rich, small groups hidden"].tables()
    assert all(row["customers"] is not None for row in rich["voucher_rule"])
    # A tenth of this made-up test holds about 246 customers, and few of them responded. So
    # most tenths may be shown, and at least one may not: one of its counts is 1 to 9.
    shown_tenths = [row["customers"] is not None for row in rich["voucher_rule_by_tenth"]]
    assert len(shown_tenths) == 30
    assert sum(shown_tenths) >= 20
    assert not all(shown_tenths)
    # With the rule on small groups switched off, every row of both tables is shown.
    in_full = worlds["rich"].tables()
    assert all(row["customers"] is not None for row in in_full["voucher_rule"])
    assert all(row["customers"] is not None for row in in_full["voucher_rule_by_tenth"])
    (same,) = rich["voucher_same_facts"]
    assert (same["customers"], same["sets_of_facts"], same["sets_of_facts_shared"]) == (
        2459,
        2400,
        45,
    )
    assert same["customers_sharing_their_facts"] == 104
    assert same["customers_in_sets_of_ten_or_more"] == 12
    assert same["customers_in_sets_with_both_groups"] not in (None, 0, 104)

    # A tiny test: with the rule switched off every tenth is shown, and with it most are not.
    shown = worlds["tiny"].tables()
    hidden = worlds["tiny, small groups hidden"].tables()
    assert all(row["customers"] is not None for row in shown["voucher_rule_by_tenth"])
    assert any(row["customers"] is None for row in hidden["voucher_rule_by_tenth"])
    assert any(0 < row["customers"] < 10 for row in shown["voucher_rule_by_tenth"])
    # Where an answer is not shown, the check has no figure for its order.
    for row in hidden["voucher_rule_check"]:
        of_the_order = [
            answer for answer in hidden["voucher_rule"] if answer["rule_order"] == row["rule_order"]
        ]
        if any(answer["customers"] is None for answer in of_the_order):
            assert all(
                value is None
                for name, value in row.items()
                if name not in ("rule_order", "rule_name")
            )

    # Nobody without a voucher: no difference can be worked out, and the check says so.
    one_group = worlds["nobody without a voucher"].tables()
    assert all(row["difference"] is None for row in one_group["voucher_rule"])
    assert voucher_rule.the_check(one_group).verdict == voucher_rule.CANNOT_SAY
    (within,) = one_group["voucher_effect_within_facts"]
    assert (within["cells_compared"], within["difference"]) == (0, None)
    assert within["customers_left_out"] == within["customers"] == 30

    # Three customers share their facts: everything about shared sets is left empty.
    (few,) = worlds["few share their facts"].tables()["voucher_same_facts"]
    assert few["customers"] == 58
    assert [few[name] for name in list(few)[3:]] == [None] * 6
    # Fourteen share their facts, twelve of them in one set: the count itself is said, and
    # the two figures that would leave 1 to 9 customers over are not.
    (uneven,) = worlds["uneven shared sets"].tables()["voucher_same_facts"]
    assert (uneven["customers"], uneven["customers_sharing_their_facts"]) == (68, 14)
    assert uneven["sets_of_facts_shared"] == 2
    assert uneven["customers_in_sets_of_ten_or_more"] is None
    assert uneven["customers_in_sets_with_both_groups"] is None

    # Nobody at all: every table keeps its rows, with counts of nobody and no figure.
    nobody = worlds["nobody"].tables()
    assert [len(nobody[table]) for table in TABLES] == [6, 3, 30, 1, 1, 1]
    assert all(row["customers"] == 0 for row in nobody["voucher_rule"])
    assert voucher_rule.the_check(nobody).verdict == voucher_rule.CANNOT_SAY
    assert voucher_rule.lines(nobody, 1) == []


@pytest.mark.parametrize("name", [name for name, (_, smallest) in WORLDS.items() if smallest == 10])
def test_the_tables_may_be_printed_when_small_groups_are_hidden(worlds, name):
    for table in VOUCHER_RULE.tables:
        rows = worlds[name].table(table.name)
        check_table(table, list(rows[0]), [tuple(row.values()) for row in rows], 10)


def test_a_table_with_a_small_group_is_not_printed(worlds):
    """The print job refuses what the rule on small groups would have left empty."""
    table = next(entry for entry in VOUCHER_RULE.tables if entry.name == "voucher_rule_by_tenth")
    rows = worlds["tiny"].table(table.name)
    with pytest.raises(AnswersError, match="fewer than 10 customers"):
        check_table(table, list(rows[0]), [tuple(row.values()) for row in rows], 10)


# ----------------------------------------------------------------------------------------
# The job
# ----------------------------------------------------------------------------------------


def test_the_tables_of_the_job_are_the_ones_dbt_expects():
    """dbt/models/ml/sources.yml describes the tables in words. COLUMNS declares them."""
    file = DBT_PROJECT / "models" / "ml" / "sources.yml"
    described = {
        table["name"]: [column["name"] for column in table["columns"]]
        for table in yaml.safe_load(file.read_text(encoding="utf-8"))["sources"][0]["tables"]
    }
    assert set(learn_voucher_rule.COLUMNS) == set(learn_voucher_rule.TABLES)
    assert learn_voucher_rule.TABLES == ("voucher_scores", "voucher_run")
    for name, columns in learn_voucher_rule.COLUMNS.items():
        assert described[name] == list(columns), name


def test_the_job_reads_one_view_and_nothing_of_h_and_m():
    query = learn_voucher_rule.query_for_the_customers("marts")
    # The view of the inputs, twice: once for the order of the row numbers, once for the rows.
    assert re.findall(r"\bfrom\s+(\S+)", query) == ["marts.voucher_model_inputs"] * 2
    assert re.findall(r"\bjoin\s+(\S+)", query) == ["numbered"]
    # It asks for the 57 facts that a model may read, and for no other fact.
    asked = sorted(int(number) for number in re.findall(r"as f(\d+)\b", query))
    assert tuple(asked) == rule_plan.INPUT_FACTS
    assert learn_voucher_rule.INPUTS == "voucher_model_inputs"
    # The customers travel in several groups, also on a made-up test: the rich world has
    # more customers than one group holds.
    assert learn_voucher_rule.CUSTOMERS_IN_A_GROUP == 1000 < len(RICH_WORLD[0])


def copy_of(world: Built, folder: Path) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    database = folder / "bench.duckdb"
    shutil.copy(world.database, database)
    return database


def test_the_job_runs_again_only_when_something_has_changed(rich, tmp_path):
    database = copy_of(rich, tmp_path)
    later = date(2027, 1, 2)

    def run(**options) -> list[str]:
        bench = TestBench(database)
        try:
            said: list[str] = []
            assert learn_voucher_rule.run(bench, say=said.append, today=later, **options) == 0
            return said
        finally:
            bench.close()

    def about_the_run() -> Row:
        with duckdb.connect(str(database), read_only=True) as bench:
            found = bench.execute("select * from ml.voucher_run")
            names = [column[0] for column in found.description]
            (row,) = found.fetchall()
            return dict(zip(names, row, strict=True))

    before = about_the_run()
    (line,) = run()
    assert line.startswith("Nothing has changed since the last run")
    assert about_the_run() == before
    # Asked to run again, it does, and writes the same scores.
    assert len(run(run_again=True)) > 1
    again = about_the_run()
    assert again["run_on"] == later
    assert again["scores_fingerprint"] == before["scores_fingerprint"]
    # One customer of the file gives another answer: what the job reads has changed.
    with duckdb.connect(str(database)) as bench:
        bench.execute(
            "update marts.dim_voucher_customers set responded = 1 - responded where data_id = '5'"
        )
    assert len(run()) > 1
    changed = about_the_run()
    assert changed["inputs_fingerprint"] != before["inputs_fingerprint"]
    assert changed["recipe_fingerprint"] == before["recipe_fingerprint"]


def test_the_log_of_the_job_names_no_result(worlds):
    """The log is public. It shows how many customers were scored, and nothing they did."""
    allowed = [
        r"The yes or no rule on the voucher test: [\d,]+ customers of the random part in 4 "
        r"quarters, with 57 facts each, read in \d+ seconds\.",
        r"  quarter [1-4]: (fewer than 10|[\d,]+) customers scored by models that learned "
        r"from (fewer than 10|[\d,]+) others, in \d+ seconds",
        r"Wrote 2 tables to the dataset ml in \d+ seconds\. The whole job took \d+ minutes\.",
    ]
    for name, world in worlds.items():
        assert len(world.log) == 6, name
        for line in world.log:
            assert any(re.fullmatch(pattern, line) for pattern in allowed), line
            assert not re.search(r"respon|voucher[s]? (saved|kept)|score of|%", line), line
    # A count of 1 to 9 customers is not printed. The world with a small group has a
    # quarter of that size, and its line says "fewer than 10".
    small = worlds["a small group"]
    sizes = Counter(customer["test_quarter"] for customer in customers_of(small.rows))
    assert any(0 < sizes.get(quarter, 0) < 10 for quarter in (1, 2, 3, 4))
    for quarter in (1, 2, 3, 4):
        (line,) = [line for line in small.log if line.startswith(f"  quarter {quarter}:")]
        size = sizes.get(quarter, 0)
        said = "fewer than 10" if 0 < size < 10 else f"{size:,}"
        assert line.startswith(f"  quarter {quarter}: {said} customers scored by models")


def test_a_score_never_rests_on_the_customer_s_own_voucher_or_answer(rich):
    """Turn round the voucher and the answer of every customer of one quarter. The scores of
    that quarter stay as they are, and the scores of the other quarters move."""
    customers = customers_of(rich.rows)
    before = scores_of(customers)
    turned = [
        {
            **customer,
            "got_voucher": 1 - customer["got_voucher"],
            "responded": 1 - customer["responded"],
        }
        if customer["test_quarter"] == 1
        else customer
        for customer in customers
    ]
    after = scores_of(turned)
    first_quarter = [c["data_id"] for c in customers if c["test_quarter"] == 1]
    others = [c["data_id"] for c in customers if c["test_quarter"] != 1]
    assert all(after[data_id] == before[data_id] for data_id in first_quarter)
    assert any(after[data_id] != before[data_id] for data_id in others)

    # The same through the job itself, on the customers as it reads them.
    bench = TestBench(rich.database)
    try:
        read = learn_voucher_rule.read_the_customers(bench)
    finally:
        bench.close()
    assert read.data_ids == sorted(customer["data_id"] for customer in customers)
    job_before = learn_voucher_rule.score_the_customers(read, say=lambda line: None)
    in_first = read.quarters == 1
    turned_round = learn_voucher_rule.Customers(
        data_ids=read.data_ids,
        quarters=read.quarters,
        got_voucher=np.where(in_first, 1 - read.got_voucher, read.got_voucher),
        responded=np.where(in_first, 1 - read.responded, read.responded),
        inputs=read.inputs,
    )
    job_after = learn_voucher_rule.score_the_customers(turned_round, say=lambda line: None)
    for rule in RULES:
        assert (job_after[rule][in_first] == job_before[rule][in_first]).all()
        assert (job_after[rule][~in_first] != job_before[rule][~in_first]).any()
        # And the job gives the scores of the second calculation.
        assert job_before[rule].tolist() == [before[data_id][rule] for data_id in read.data_ids]


def test_a_job_that_learns_from_the_customers_it_scores_is_caught(rich):
    """A fault made on purpose: the models also learn from the quarter they score. Then the
    scores are no longer those of the second calculation, and they move with the customer's
    own answer, which the test above would notice."""
    customers = customers_of(rich.rows)
    honest = scores_of(customers)
    looking = scores_of(customers, learn_from_everybody=True)
    assert any(looking[data_id] != honest[data_id] for data_id in honest)
    turned = [
        {**customer, "responded": 1 - customer["responded"]}
        if customer["test_quarter"] == 1
        else customer
        for customer in customers
    ]
    looking_again = scores_of(turned, learn_from_everybody=True)
    first_quarter = [c["data_id"] for c in customers if c["test_quarter"] == 1]
    assert any(looking_again[data_id] != looking[data_id] for data_id in first_quarter)


def test_the_job_stops_when_what_it_reads_is_not_what_it_expects(rich, tmp_path):
    database = copy_of(rich, tmp_path)
    with duckdb.connect(str(database)) as bench:
        bench.execute("update marts.dim_voucher_customers set test_quarter = 5 where data_id = '7'")
    bench = TestBench(database)
    try:
        with pytest.raises(learn_voucher_rule.JobError, match="quarter"):
            learn_voucher_rule.run(bench, say=lambda line: None)
    finally:
        bench.close()


# ----------------------------------------------------------------------------------------
# The lines between yes and no
# ----------------------------------------------------------------------------------------


def test_the_lines_follow_from_the_tenths(worlds):
    rich = worlds["rich"]
    tables = rich.tables()
    customers = customers_of(rich.rows)
    tenth = tenths_of(customers, scores_of(customers))
    for rule in RULES:
        found = voucher_rule.lines(tables, rule)
        assert [line.tenths_with_a_yes for line in found] == list(range(1, 10))
        # The line of the rule itself gives the figures of the check, to the last digit.
        the_check = voucher_rule.checks(tables)[rule]
        half = found[4]
        assert half.vouchers_saved == pytest.approx(the_check.vouchers_saved, abs=1e-12)
        assert half.responding_with_the_line == pytest.approx(
            the_check.responding_with_the_rule, abs=1e-12
        )
        assert half.responding_with_vouchers_for_all == pytest.approx(
            the_check.responding_with_vouchers_for_all, abs=1e-12
        )
        assert half.responses_kept == pytest.approx(the_check.responses_kept, abs=1e-12)
        assert half.extra_responses_kept == pytest.approx(the_check.extra_responses_kept, abs=1e-9)
        assert half.difference_with_a_yes == pytest.approx(
            the_check.difference_with_a_yes, abs=1e-12
        )
        # Every other line, straight from the customers.
        for line in found:
            above = [c for c in customers if tenth[rule, c["data_id"]] <= line.tenths_with_a_yes]
            below = [c for c in customers if tenth[rule, c["data_id"]] > line.tenths_with_a_yes]
            yes_with, yes_responded, yes_without, yes_without_responded = counts_of(above)
            no_with, no_responded, no_without, no_without_responded = counts_of(below)
            assert line.vouchers_saved == pytest.approx(len(below) / len(customers))
            assert line.responding_with_the_line == pytest.approx(
                (
                    len(above) * yes_responded / yes_with
                    + len(below) * no_without_responded / no_without
                )
                / len(customers)
            )
            assert line.difference_with_a_no == pytest.approx(
                no_responded / no_with - no_without_responded / no_without
            )
            assert line.difference_with_a_yes == pytest.approx(
                yes_responded / yes_with - yes_without_responded / yes_without
            )
    # A tenth that is not shown: no line is worked out, because every line needs every tenth.
    assert voucher_rule.lines(worlds["tiny, small groups hidden"].tables(), 1) == []


# ----------------------------------------------------------------------------------------
# The check of the step
# ----------------------------------------------------------------------------------------


def a_check(**changed) -> voucher_rule.RuleCheck:
    figures = {
        "rule": 1,
        "customers": 2000,
        "yes_among_with": 0.5,
        "yes_among_without": 0.5,
        "standardised_difference": 0.0,
        "in_standard_errors": 0.0,
        "difference_with_a_yes": 0.03,
        "difference_with_a_no": 0.01,
        "difference": 0.02,
        "lowest": 0.005,
        "highest": 0.035,
        "vouchers_saved": 0.5,
        "responding_with_vouchers_for_all": 0.10,
        "responding_with_the_rule": 0.095,
        "responding_with_no_vouchers": 0.08,
        "responses_kept": 0.95,
    }
    return voucher_rule.RuleCheck(**{**figures, **changed})


def test_the_check_says_what_the_figures_show():
    finds = a_check()
    assert finds.verdict == voucher_rule.FINDS and finds.passed
    assert not finds.needs_a_caution
    assert finds.extra_responses_kept == pytest.approx(0.75)

    # Step two: where the range of the difference lies.
    assert a_check(lowest=-0.001).verdict == voucher_rule.CANNOT_TELL
    assert a_check(lowest=0.0).verdict == voucher_rule.CANNOT_TELL
    assert a_check(highest=0.0, lowest=-0.03, difference=-0.01).verdict == voucher_rule.CANNOT_TELL
    wrong = a_check(highest=-0.001, lowest=-0.03, difference=-0.015)
    assert wrong.verdict == voucher_rule.WRONG_WAY
    assert not wrong.passed and not a_check(lowest=-0.001).passed

    # Step one comes first: beyond the line, nothing is said about step two.
    assert a_check(standardised_difference=0.1).verdict == voucher_rule.FINDS
    assert a_check(standardised_difference=-0.1).verdict == voucher_rule.FINDS
    for beyond in (0.1001, -0.1001, 0.5):
        not_alike = a_check(standardised_difference=beyond, in_standard_errors=9.0)
        assert not_alike.verdict == voucher_rule.NOT_ALIKE
        assert not not_alike.passed and not not_alike.needs_a_caution

    # The caution: within the line, and still more than chance gives in 95 of 100 draws.
    for distance in (1.97, -1.97, 11.0):
        cautioned = a_check(standardised_difference=0.02, in_standard_errors=distance)
        assert cautioned.verdict == voucher_rule.FINDS and cautioned.needs_a_caution
    assert not a_check(in_standard_errors=1.95).needs_a_caution
    assert a_check(lowest=-0.001, in_standard_errors=3.0).needs_a_caution

    # Without a figure it needs, the check says that it cannot say.
    for missing in ("standardised_difference", "in_standard_errors", "difference", "lowest"):
        cannot = a_check(**{missing: None})
        assert cannot.verdict == voucher_rule.CANNOT_SAY
        assert not cannot.passed and not cannot.needs_a_caution and not cannot.alike

    # Vouchers that add nothing: no share of nothing is worked out.
    assert a_check(responding_with_no_vouchers=0.10).extra_responses_kept is None
    assert a_check(responding_with_no_vouchers=0.11).extra_responses_kept is None
    assert a_check(responding_with_the_rule=None).extra_responses_kept is None


def test_the_check_reads_the_row_of_the_rule_of_the_step(rich):
    tables = rich.tables()
    by_order = voucher_rule.checks(tables)
    assert set(by_order) == {1, 2, 3}
    assert voucher_rule.the_check(tables) == by_order[1]
    (row,) = [row for row in tables["voucher_rule_check"] if row["rule_order"] == 1]
    assert by_order[1].difference == row["difference_of_differences"]
    assert by_order[1].in_standard_errors == row["difference_in_standard_errors"]
    assert set(voucher_rule.answers(tables)) == {
        (rule, answer) for rule in RULES for answer in (1, 2)
    }
    assert len(voucher_rule.tenths(tables)) == 30
    # A table that lacks a row, or names an order that the rules lack, is refused.
    for name, read in (
        ("voucher_rule", voucher_rule.answers),
        ("voucher_rule_check", voucher_rule.checks),
        ("voucher_rule_by_tenth", voucher_rule.tenths),
    ):
        with pytest.raises(voucher_rule.RuleError, match="once"):
            read({**tables, name: tables[name][1:]})
        renamed = [{**tables[name][0], "rule_name": "Another order"}, *tables[name][1:]]
        with pytest.raises(voucher_rule.RuleError, match="lack"):
            read({**tables, name: renamed})
