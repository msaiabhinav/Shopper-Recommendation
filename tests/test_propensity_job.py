"""The job of step 2.2 and the result tables that are built from what it writes.

Every customer, product and purchase in this file is made up. The rows feed no result, no
chart and no example of the project. The world is the one of tests/test_result_tables.py:
about 270 customers who buy by chance, of whom about 200 get a score in a week. On so few
rows no model learns anything worth knowing. The tests ask something else:

1. Does the job read the features exactly as the second calculation in plain Python works
   them out from the raw rows, every customer in the right week and place?
2. Do the job (Python) and the result tables (SQL) count the same buyers in the top tenth?
   Both are compared with a third count, made here with plain lists.
3. Can the job see what it must not see? It is run on a copy of the tables from which the
   live weeks and the answers of the judging weeks have been taken away, and it has to
   write exactly the same tables.
4. Does anything it compares or learns change when later purchases are removed?
5. Does it run again only when its program or its inputs have changed, and does its log
   stay silent on how good a model is?

tests/test_propensity_models.py tests the parts of the job on their own.
tests/test_clean_tables.py breaks each rule of the new checks on purpose.
"""

from __future__ import annotations

import importlib.metadata
import re
import shutil
from datetime import date, timedelta
from pathlib import Path

import duckdb
import numpy as np
import pytest
import yaml
from local_bench import DBT_PROJECT, NEEDS_THE_SCORES
from test_result_tables import Purchase, assert_same, built_table, by
from test_target_and_features import buyers_of, expected_features, without_the_purchases_from

from retail.propensity import compare_models
from retail.propensity.candidates import BLENDS, CANDIDATES, members_of, the_best
from retail.propensity.compare_models import (
    COLUMNS,
    CONTEST,
    IMPORTANCE,
    LIBRARIES,
    RUN,
    SCORED_WEEKS,
    SCORES,
    TABLES,
    THE_PROGRAM,
    code_of_the_recipe,
    read_customer_weeks,
    run,
)
from retail.propensity.inputs import GROUPS, INPUT_NAMES, INPUTS, SQL_FEATURES, model_inputs
from retail.propensity.measure import MOST_OFTEN, MOST_RECENT, SIMPLE_RULES
from retail.propensity.plan import the_plan
from retail.propensity.warehouse import (
    TestBench,
    query_for_counts,
    query_for_packed_rows,
    the_warehouse,
    unpacked,
)

PLAN = the_plan()
# Where the lift table cuts a line of customers, in percent of the line.
CUTS = [1, 2, 3, 4, 5, 10, 15, 20, 25, 30, 40, 50, 100]
LINES = ["model", "most_often", "most_recent"]


@pytest.fixture(scope="module")
def purchases(built_world) -> list[Purchase]:
    return [Purchase(row) for row in built_world[2]]


@pytest.fixture
def bench(built_world):
    with duckdb.connect(str(built_world[0]), read_only=True) as connection:
        yield connection


def table_of(connection, name: str, order_by: str) -> list[dict]:
    """One table of the job as a list of rows, each row by the names of its columns."""
    answer = connection.execute(f"select * from ml.{name} order by {order_by}")
    names = [column[0] for column in answer.description]
    return [dict(zip(names, row, strict=True)) for row in answer.fetchall()]


ORDER = {
    SCORES: "week_start, customer_key",
    SCORED_WEEKS: "week_start",
    CONTEST: "candidate_order, week_start",
    IMPORTANCE: "input_order",
    RUN: "run_on",
}


def tables_of_the_job(database: Path) -> dict[str, list[dict]]:
    with duckdb.connect(str(database), read_only=True) as connection:
        return {name: table_of(connection, name, ORDER[name]) for name in TABLES}


@pytest.fixture(scope="module")
def written(built_world) -> dict[str, list[dict]]:
    """The five tables that the job wrote when the world was built."""
    return tables_of_the_job(built_world[0])


def is_the_day_of_a_new_run(day: date) -> bool:
    """Today, or yesterday if midnight has passed since the job wrote the day.

    The job writes the date of its machine, and GitHub's machines keep world time. The
    made-up world is built once for all tests, so a test can read the day of a run a while
    after the run. When the tests run across midnight, that day is yesterday. Found on
    29 Dec 2026: the tests were started six minutes before midnight of world time, and ten
    of them failed for no other reason.
    """
    return date.today() - day in (timedelta(0), timedelta(days=1))


# ----------------------------------------------------------------------------------------
# The second calculation. It reads the raw rows, never a table that dbt built, and it works
# with plain lists where the job works with arrays and the SQL with ntile(100).
# ----------------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def scored(purchases) -> dict[date, list[dict]]:
    """For every week of the plan: the scored customers in the order of their numbers.

    Each customer comes with all features, worked out in plain Python, and with the answer:
    did the customer buy in the week?
    """
    weeks = PLAN.weeks_to_learn_from + PLAN.judging_weeks
    by_week = by(expected_features(purchases), lambda row: row["week_start"])
    found = {}
    for week in weeks:
        buyers = buyers_of(purchases, week)
        rows = sorted(by_week[week], key=lambda row: row["customer_key"])
        found[week] = [{**row, "bought": row["customer_key"] in buyers} for row in rows]
    return found


def first_parts(line: list, how_many: int) -> list:
    """The first so many of 100 equal parts of a line.

    The customers are dealt out to 100 parts. If they cannot be divided by 100, the first
    parts get one customer more. This is what ntile(100) does in SQL.
    """
    each, left_over = divmod(len(line), 100)
    sizes = [each + (1 if part < left_over else 0) for part in range(100)]
    return line[: sum(sizes[:how_many])]


def in_line(customers: list[dict], line: str, scores: dict | None = None) -> list[dict]:
    """The customers of a week, best first, as one of the three lines puts them."""
    if line == "most_often":
        return sorted(
            customers,
            key=lambda row: (
                -row["weeks_with_purchase_last_52"],
                row["days_since_last_purchase"],
                row["customer_key"],
            ),
        )
    if line == "most_recent":
        return sorted(
            customers,
            key=lambda row: (
                row["days_since_last_purchase"],
                -row["weeks_with_purchase_last_52"],
                row["customer_key"],
            ),
        )
    return sorted(
        customers,
        key=lambda row: (-scores[row["customer_key"], row["week_start"]], row["customer_key"]),
    )


def how_many_bought(customers: list[dict]) -> int:
    return sum(1 for row in customers if row["bought"])


def pairs_put_right(line: list[dict], level) -> float | None:
    """AUC counted pair by pair: one customer who bought against one who did not.

    level turns a customer into what the line sorts by, without the customer number. Two
    customers who are level there count as half a pair put right.
    """
    place = {row["customer_key"]: number for number, row in enumerate(line)}
    buyers = [row for row in line if row["bought"]]
    others = [row for row in line if not row["bought"]]
    if not buyers or not others:
        return None
    right = 0.0
    for buyer in buyers:
        for other in others:
            if level(buyer) == level(other):
                right += 0.5
            elif place[buyer["customer_key"]] < place[other["customer_key"]]:
                right += 1.0
    return right / len(buyers) / len(others)


def test_the_made_up_world_is_rich_enough_for_these_tests(scored):
    """Enough customers for 100 parts of unequal size, both answers in every week, and
    customers who are level at a cut, so that the order among equals matters."""
    for week, customers in scored.items():
        assert len(customers) > 100, week
        assert 0 < how_many_bought(customers) < len(customers), week
    # The lines of the selection weeks and of the judging weeks are cut into 100 parts. In
    # most of those weeks the customers cannot be divided by 100, so the parts are unequal.
    for weeks in (PLAN.selection_weeks, PLAN.judging_weeks):
        unequal = [week for week in weeks if len(scored[week]) % 100 != 0]
        assert len(unequal) > len(weeks) / 2
    level_at_the_cut = 0
    for week in PLAN.selection_weeks + PLAN.judging_weeks:
        for line in ("most_often", "most_recent"):
            ordered = in_line(scored[week], line)
            cut = len(first_parts(ordered, 10))
            last_in, first_out = ordered[cut - 1], ordered[cut]
            if (last_in["weeks_with_purchase_last_52"], last_in["days_since_last_purchase"]) == (
                first_out["weeks_with_purchase_last_52"],
                first_out["days_since_last_purchase"],
            ):
                level_at_the_cut += 1
    assert level_at_the_cut > 0


# ----------------------------------------------------------------------------------------
# What the job reads
# ----------------------------------------------------------------------------------------


def test_the_job_reads_the_features_and_the_labels_and_no_other_table():
    first, last = PLAN.training_weeks[0], PLAN.selection_weeks[-1]
    queries = [
        query_for_counts("marts", first, last),
        query_for_packed_rows("marts", first, last, answers=True),
        query_for_packed_rows(
            "marts", PLAN.judging_weeks[0], PLAN.judging_weeks[-1], answers=False
        ),
    ]
    read = [set(re.findall(r"\bmarts\.(\w+)", query)) for query in queries]
    assert read == [
        {"features_customer_week"},
        {"features_customer_week", "labels_customer_week"},
        # The judging weeks are read without their answers: the labels are not even named.
        {"features_customer_week"},
    ]
    assert "bought" not in queries[2]
    # Every table that a query names is one of those two, and no query is put together
    # anywhere else in the job.
    program = Path(compare_models.__file__).read_text(encoding="utf-8")
    assert set(re.findall(r"\{warehouse\.marts\}\.(\w+)", program)) == {
        "features_customer_week",
        "labels_customer_week",
    }


def test_packed_numbers_are_unpacked_as_they_were():
    assert unpacked("7").tolist() == [7]
    assert unpacked("1,22,333,0").tolist() == [1, 22, 333, 0]
    # The digits of 52 weeks, and a spend of many billionths: no digit may be lost.
    large = [2**52 - 1, 2**51, 9_007_199_254_740_993, 123_456_789_012]
    assert unpacked(",".join(str(number) for number in large)).tolist() == large
    assert unpacked("1,2,3").dtype == np.int64


@pytest.mark.parametrize("answers", [True, False])
def test_the_job_reads_what_the_second_calculation_works_out(built_world, scored, answers):
    weeks = PLAN.weeks_to_learn_from if answers else PLAN.judging_weeks
    warehouse = TestBench(built_world[0])
    try:
        read = read_customer_weeks(warehouse, weeks, answers=answers, say=lambda line: None)
    finally:
        warehouse.close()

    expected = [row for week in weeks for row in scored[week]]
    assert read.weeks == weeks
    assert read.customer_keys.tolist() == [row["customer_key"] for row in expected]
    assert read.starts.tolist() == [
        sum(len(scored[week]) for week in weeks[:number]) for number in range(len(weeks) + 1)
    ]
    # The 55 inputs of every row, from the features of the second calculation. This holds
    # only if the SQL counted every feature as the plain Python does, and if every packed
    # number came back to the right customer and week.
    by_hand = model_inputs(
        {name: np.array([row[name] for row in expected]) for name in SQL_FEATURES}
    )
    assert np.array_equal(read.inputs, by_hand)
    if answers:
        assert read.bought.tolist() == [int(row["bought"]) for row in expected]
    else:
        assert read.bought is None


# ----------------------------------------------------------------------------------------
# What the job writes
# ----------------------------------------------------------------------------------------


def test_the_tables_of_the_job_are_the_ones_dbt_expects(bench):
    """dbt/models/ml/sources.yml describes the tables in words. COLUMNS declares them."""
    file = DBT_PROJECT / "models" / "ml" / "sources.yml"
    described = yaml.safe_load(file.read_text(encoding="utf-8"))["sources"][0]["tables"]
    # The file also describes the three tables of the replay of step 2.3, the three of the
    # what-to-show job of step 4.2, the three of the job of the live lists of step 4.3, the
    # four of the two jobs of the final list of step 5.1 and the two of the job of the
    # voucher rule of step 3.2.
    # tests/test_replay_job.py compares the whole file with the tables of all seven jobs.
    assert {
        table["name"]: [column["name"] for column in table["columns"]]
        for table in described
        if table["name"] in COLUMNS
    } == {name: list(columns) for name, columns in COLUMNS.items()}
    assert set(TABLES) == set(COLUMNS)
    kinds = {"BIGINT": "int64", "VARCHAR": "string", "DATE": "date32[day]", "BOOLEAN": "bool"}
    for name, columns in COLUMNS.items():
        built = bench.execute(
            "select column_name, data_type from information_schema.columns "
            f"where table_schema = 'ml' and table_name = '{name}' order by ordinal_position"
        ).fetchall()
        assert [(column, kinds[kind]) for column, kind in built] == [
            (column, str(kind)) for column, kind in columns.items()
        ]


def test_every_scored_customer_of_a_judging_week_has_a_score(written, scored):
    scores = written[SCORES]
    expected = [(week, row["customer_key"]) for week in PLAN.judging_weeks for row in scored[week]]
    assert [(row["week_start"], row["customer_key"]) for row in scores] == expected
    assert all(0 <= row["score_in_millionths"] <= 1_000_000 for row in scores)
    # On these made-up rows the best model tells some customers apart, if not many.
    assert len({row["score_in_millionths"] for row in scores}) > 1


def test_the_simple_rules_of_the_comparison_equal_the_second_calculation(written, scored):
    """The job measured the two simple rules on the selection weeks, with arrays. Here the
    same is counted with plain lists, straight from the raw rows."""
    by_candidate = by(written[CONTEST], lambda row: row["candidate"])
    level = {
        MOST_OFTEN: lambda row: (
            row["weeks_with_purchase_last_52"],
            row["days_since_last_purchase"],
        ),
        MOST_RECENT: lambda row: (
            row["days_since_last_purchase"],
            row["weeks_with_purchase_last_52"],
        ),
    }
    for rule, line in ((MOST_OFTEN, "most_often"), (MOST_RECENT, "most_recent")):
        rows = by_candidate[rule]
        assert [row["week_start"] for row in rows] == list(PLAN.selection_weeks)
        for row in rows:
            ordered = in_line(scored[row["week_start"]], line)
            top = first_parts(ordered, 10)
            assert row["scored_customers"] == len(ordered)
            assert row["scored_customers_who_bought"] == how_many_bought(ordered)
            assert row["customers_in_top_tenth"] == len(top)
            assert row["top_tenth_customers_who_bought"] == how_many_bought(top)
            auc = pairs_put_right(ordered, level[rule])
            assert row["area_under_the_curve_in_millionths"] == pytest.approx(auc * 1e6, abs=1)
            assert row["log_loss_in_millionths"] is None
            assert (row["kind"], row["family"], row["inputs"]) == (
                "A simple rule",
                "Simple rule",
                2,
            )


def test_the_comparison_holds_every_model_blend_and_rule_in_every_selection_week(written):
    contest = written[CONTEST]
    names = [one.name for one in CANDIDATES] + [blend.name for blend in BLENDS] + list(SIMPLE_RULES)
    assert [row["candidate"] for row in contest] == [
        name for name in names for _ in PLAN.selection_weeks
    ]
    assert [row["candidate_order"] for row in contest[:: len(PLAN.selection_weeks)]] == list(
        range(1, len(names) + 1)
    )
    by_candidate = by(contest, lambda row: row["candidate"])
    training_rows = written[RUN][0]["training_customer_weeks"]
    for one in CANDIDATES:
        for row in by_candidate[one.name]:
            assert (row["kind"], row["family"]) == ("A single model", one.family)
            assert (row["settings"], row["inputs"]) == (one.settings, one.how_many_inputs)
            # Fewer rows than two million, so even a slower method learned from all of them.
            assert row["customer_weeks_learned_from"] == training_rows
            assert row["log_loss_in_millionths"] > 0
    # Every model was measured on the same customers of the same weeks.
    for week_rows in by(contest, lambda row: row["week_start"]).values():
        for column in ("scored_customers", "scored_customers_who_bought", "customers_in_top_tenth"):
            assert len({row[column] for row in week_rows}) == 1

    # A blend names the models it averages: the best of each kind, by the buyers found.
    found = {
        name: sum(row["top_tenth_customers_who_bought"] for row in rows)
        for name, rows in by_candidate.items()
    }
    for blend in BLENDS:
        members = [one.name for one in members_of(blend, found)]
        for row in by_candidate[blend.name]:
            assert [row[f"member_{place}"] for place in (1, 2, 3)] == (members + [None])[:3]
            assert (row["kind"], row["family"]) == ("A blend of models", "Blend")
            assert row["customer_weeks_learned_from"] is None

    # The best one is the one that the rule names, and only its rows are marked.
    buyers = sum(row["scored_customers_who_bought"] for row in by_candidate[MOST_OFTEN])
    in_the_running = {name: found[name] for name in found if name not in SIMPLE_RULES}
    best = the_best(in_the_running, buyers)
    assert {row["candidate"] for row in contest if row["is_the_best"]} == {best}
    assert written[RUN][0]["best_candidate"] == best
    assert written[RUN][0]["selection_customer_weeks_that_bought"] == buyers


def test_the_one_row_about_the_run(written, scored):
    (last_run,) = written[RUN]
    training = [row for week in PLAN.training_weeks for row in scored[week]]
    selection = [row for week in PLAN.selection_weeks for row in scored[week]]
    assert is_the_day_of_a_new_run(last_run["run_on"])
    assert (last_run["first_training_week"], last_run["last_training_week"]) == (
        PLAN.training_weeks[0],
        PLAN.training_weeks[-1],
    )
    assert (last_run["first_selection_week"], last_run["last_selection_week"]) == (
        PLAN.selection_weeks[0],
        PLAN.selection_weeks[-1],
    )
    assert last_run["training_customer_weeks"] == len(training)
    assert last_run["training_customer_weeks_that_bought"] == how_many_bought(training)
    assert last_run["selection_customer_weeks"] == len(selection)
    assert last_run["selection_customer_weeks_that_bought"] == how_many_bought(selection)
    for library in LIBRARIES:
        column = f"version_of_{library.replace('-', '_')}"
        assert last_run[column] == f"{library} {importlib.metadata.version(library)}"
    # Two codes of 32 characters. They can be told from a customer id, which has 64.
    for column in ("recipe_fingerprint", "inputs_fingerprint"):
        assert re.fullmatch(r"[0-9a-f]{32}", last_run[column])


# ----------------------------------------------------------------------------------------
# The result tables that dbt builds from the tables of the job
# ----------------------------------------------------------------------------------------


def share_or_nothing(top: float, bottom: float) -> float | None:
    return top / bottom if bottom else None


def expected_contest(contest: list[dict]) -> list[dict]:
    """reporting.propensity_contest: the selection weeks of every candidate added together."""
    expected = []
    for rows in by(contest, lambda row: row["candidate_order"]).values():
        first = rows[0]
        shares = [
            row["top_tenth_customers_who_bought"] / row["scored_customers_who_bought"]
            for row in rows
        ]
        buyers = sum(row["scored_customers_who_bought"] for row in rows)
        found = sum(row["top_tenth_customers_who_bought"] for row in rows)
        areas = [
            row["area_under_the_curve_in_millionths"]
            for row in rows
            if row["area_under_the_curve_in_millionths"] is not None
        ]
        with_loss = [row for row in rows if row["log_loss_in_millionths"] is not None]
        loss = share_or_nothing(
            sum(row["log_loss_in_millionths"] * row["scored_customers"] for row in with_loss),
            sum(row["scored_customers"] for row in with_loss),
        )
        expected.append(
            {
                "candidate_order": first["candidate_order"],
                "candidate": first["candidate"],
                "family": first["family"],
                "kind": first["kind"],
                "settings": first["settings"],
                "inputs": first["inputs"],
                "customer_weeks_learned_from": first["customer_weeks_learned_from"],
                "member_1": first["member_1"],
                "member_2": first["member_2"],
                "member_3": first["member_3"],
                "selection_weeks": len(rows),
                "customer_weeks": sum(row["scored_customers"] for row in rows),
                "customer_weeks_that_bought": buyers,
                "customer_weeks_in_top_tenth": sum(row["customers_in_top_tenth"] for row in rows),
                "top_tenth_customer_weeks_that_bought": found,
                "share_of_buyers_found": found / buyers,
                "lowest_weekly_share": min(shares),
                "highest_weekly_share": max(shares),
                "area_under_the_curve": sum(areas) / len(areas) / 1e6,
                "log_loss": None if loss is None else loss / 1e6,
                "is_the_best": first["is_the_best"],
            }
        )
    return expected


def test_the_contest_table_adds_up_the_selection_weeks(bench, written):
    found = built_table(bench, "propensity_contest", "candidate_order")
    assert_same(found, expected_contest(written[CONTEST]))
    assert len(found) == 18 and sum(row["is_the_best"] for row in found) == 1


def expected_lift_weekly(scored: dict, scores: dict) -> list[dict]:
    expected = []
    for week in PLAN.judging_weeks:
        customers = scored[week]
        buyers = how_many_bought(customers)
        found = {
            line: how_many_bought(first_parts(in_line(customers, line, scores), 10))
            for line in LINES
        }
        row = {
            "week_start": week,
            "last_day": week + timedelta(days=6),
            "scored_customers": len(customers),
            "scored_customers_who_bought": buyers,
            "customers_in_top_tenth": len(first_parts(customers, 10)),
        }
        row.update({f"top_tenth_customers_who_bought_{line}": found[line] for line in LINES})
        row.update({f"share_of_buyers_found_{line}": found[line] / buyers for line in LINES})
        expected.append(row)
    return expected


def expected_lift(scored: dict, scores: dict) -> list[dict]:
    lines = {
        (week, line): in_line(scored[week], line, scores)
        for week in PLAN.judging_weeks
        for line in LINES
    }
    all_buyers = sum(how_many_bought(scored[week]) for week in PLAN.judging_weeks)
    expected = []
    for cut in CUTS:
        found = {
            line: sum(
                how_many_bought(first_parts(lines[week, line], cut)) for week in PLAN.judging_weeks
            )
            for line in LINES
        }
        row = {
            "top_percent": cut,
            "customer_weeks": sum(
                len(first_parts(scored[week], cut)) for week in PLAN.judging_weeks
            ),
        }
        row.update({f"customer_weeks_that_bought_{line}": found[line] for line in LINES})
        row.update({f"share_of_buyers_found_{line}": found[line] / all_buyers for line in LINES})
        expected.append(row)
    return expected


@pytest.fixture(scope="module")
def scores(written) -> dict[tuple[int, date], int]:
    return {
        (row["customer_key"], row["week_start"]): row["score_in_millionths"]
        for row in written[SCORES]
    }


def test_the_weekly_lift_equals_the_second_calculation(bench, scored, scores):
    found = built_table(bench, "propensity_lift_weekly", "week_start")
    assert_same(found, expected_lift_weekly(scored, scores))
    # The three lines do not find the same buyers in every week, so the test can tell a
    # line from another.
    assert any(
        len({row[f"top_tenth_customers_who_bought_{line}"] for line in LINES}) == 3 for row in found
    )


def test_the_lift_by_cut_equals_the_second_calculation(bench, scored, scores):
    found = built_table(bench, "propensity_lift", "top_percent")
    assert_same(found, expected_lift(scored, scores))
    # The whole line holds every buyer, whatever its order.
    assert {found[-1][f"share_of_buyers_found_{line}"] for line in LINES} == {1.0}


def test_the_table_about_the_best_model(bench, written, scored):
    (found,) = built_table(bench, "propensity_model", "model")
    (last_run,) = written[RUN]
    learned_from = [row for week in PLAN.weeks_to_learn_from for row in scored[week]]
    to_score = [row for week in PLAN.judging_weeks for row in scored[week]]
    best = last_run["best_candidate"]
    members = next(row for row in written[CONTEST] if row["candidate"] == best)
    expected = {
        "model": best,
        "models_in_the_blend": max(1, sum(members[f"member_{n}"] is not None for n in (1, 2, 3))),
        # After the comparison the best model learns from the selection weeks as well.
        "first_training_week": PLAN.training_weeks[0],
        "last_training_week": PLAN.selection_weeks[-1],
        "training_weeks": 28,
        "training_customer_weeks": len(learned_from),
        "training_customer_weeks_that_bought": how_many_bought(learned_from),
        "customer_weeks_learned_from": len(learned_from),
        "first_scored_week": PLAN.judging_weeks[0],
        "last_scored_week": PLAN.judging_weeks[-1],
        "scored_weeks": 12,
        "scored_customer_weeks": len(to_score),
        "scores_fingerprint": written[SCORED_WEEKS][0]["scores_fingerprint"],
        # The day that the job wrote. That it is the day of the run is tested above.
        "run_on": last_run["run_on"],
    }
    expected.update(
        {
            f"version_of_{library.replace('-', '_')}": (
                f"{library} {importlib.metadata.version(library)}"
            )
            for library in LIBRARIES
        }
    )
    assert_same([found], [expected])
    assert re.fullmatch(r"scores-[0-9a-f]{16}", found["scores_fingerprint"])
    assert expected["last_training_week"] < expected["first_scored_week"]


def test_the_table_on_what_the_best_model_leans_on(bench, written):
    found = built_table(bench, "propensity_feature_importance", "input_order")
    importance = written[IMPORTANCE]
    expected = [
        {
            **row,
            "share_of_found_buyers_lost": share_or_nothing(
                row["top_tenth_customer_weeks_that_bought"]
                - row["top_tenth_customer_weeks_that_bought_when_shuffled"],
                row["top_tenth_customer_weeks_that_bought"],
            ),
        }
        for row in importance
    ]
    assert_same(found, expected)

    # The groups come first, then every input that the best model is given.
    best = next(one for one in CANDIDATES if one.name == written[RUN][0]["best_candidate"])
    in_use = INPUTS[: best.how_many_inputs]
    groups = [title for group, title in GROUPS.items() if any(one.group == group for one in in_use)]
    assert [row["input_name"] for row in importance] == groups + [
        one.name.replace("_", " ") for one in in_use
    ]
    assert [row["kind"] for row in importance] == ["A group of inputs"] * len(groups) + [
        "One input"
    ] * len(in_use)
    assert [row["group_name"] for row in importance] == groups + [
        GROUPS[one.group] for one in in_use
    ]
    assert [row["input_order"] for row in importance] == list(range(1, len(importance) + 1))
    # Measured on every scored customer of the selection weeks: fewer than a million.
    (last_run,) = written[RUN]
    assert {row["customer_weeks"] for row in importance} == {last_run["selection_customer_weeks"]}
    assert {row["customer_weeks_that_bought"] for row in importance} == {
        last_run["selection_customer_weeks_that_bought"]
    }
    # With nothing shuffled, the model finds what the comparison says it found.
    found_in_the_contest = sum(
        row["top_tenth_customers_who_bought"]
        for row in written[CONTEST]
        if row["candidate"] == best.name
    )
    assert {row["top_tenth_customer_weeks_that_bought"] for row in importance} == {
        found_in_the_contest
    }
    # Shuffling changes something for at least one group, so the measure is not blind.
    assert any(
        row["top_tenth_customer_weeks_that_bought_when_shuffled"] != found_in_the_contest
        for row in importance
    )
    assert set(INPUT_NAMES) >= {one.name for one in in_use}


# ----------------------------------------------------------------------------------------
# What the job must not see
# ----------------------------------------------------------------------------------------


def run_on(database: Path, train_again: bool = False, today: date | None = None) -> list[str]:
    """Run the job on a test bench. Returns the lines that it printed.

    A test that sets the new tables against the tables of the first run names the day of
    that first run. Then the two agree also when midnight lies between the two runs.
    """
    lines: list[str] = []
    warehouse = TestBench(database)
    try:
        assert run(warehouse, say=lines.append, train_again=train_again, today=today) == 0
    finally:
        warehouse.close()
    return lines


def test_the_job_does_not_need_what_it_must_not_see(built_world, written, tmp_path):
    """Take away the live weeks and the answers of the judging weeks. Nothing may change.

    The features and the labels are views. In a copy of the test bench each becomes a table
    that holds only what the job may read: the features of the 40 weeks before the live
    weeks, and the answers of the 28 weeks to learn from. If the job read anything else, it
    would now stop, or write other tables.
    """
    copy = tmp_path / "only_what_may_be_read.duckdb"
    shutil.copy(built_world[0], copy)
    with duckdb.connect(str(copy)) as connection:
        # The labels come first, because the view of the labels reads the features.
        for view, before in (
            ("labels_customer_week", PLAN.judging_weeks[0]),
            ("features_customer_week", PLAN.first_live_week),
        ):
            connection.execute(
                f"create table marts.as_a_table as select * from marts.{view} where week_start < ?",
                [before],
            )
            connection.execute(f"drop view marts.{view}")
            connection.execute(f"alter table marts.as_a_table rename to {view}")
        left = connection.execute(
            "select max(week_start) from marts.labels_customer_week"
        ).fetchone()[0]
        assert left == PLAN.selection_weeks[-1]

    lines = run_on(copy, train_again=True, today=written[RUN][0]["run_on"])
    assert any("are never read" in line for line in lines)
    # Every table, every row, every digit: also the two codes and the code of the scores.
    assert tables_of_the_job(copy) == written


def test_nothing_that_is_compared_or_learned_changes_when_later_purchases_are_removed(
    built_world, written, tmp_path
):
    """Remove every purchase from the first judging week on, and run the job again.

    The comparison, what the best model leans on and what it learned from use only the
    weeks before. They have to come out the same. So do the scores of the first judging
    week, whose features all lie before it.
    """
    first_judging_week = PLAN.judging_weeks[0]
    copy = without_the_purchases_from(built_world[0], first_judging_week, tmp_path / "copy.duckdb")
    run_on(copy, today=written[RUN][0]["run_on"])
    found = tables_of_the_job(copy)
    assert found[CONTEST] == written[CONTEST]
    assert found[IMPORTANCE] == written[IMPORTANCE]

    def without_the_code(row: dict) -> dict:
        return {name: value for name, value in row.items() if not name.endswith("_fingerprint")}

    assert without_the_code(found[RUN][0]) == without_the_code(written[RUN][0])
    # The features of the later judging weeks have changed, so the job saw other inputs.
    assert found[RUN][0]["inputs_fingerprint"] != written[RUN][0]["inputs_fingerprint"]
    assert found[RUN][0]["recipe_fingerprint"] == written[RUN][0]["recipe_fingerprint"]

    def of_the_first_week(rows: list[dict]) -> list[dict]:
        return [row for row in rows if row["week_start"] == first_judging_week]

    assert of_the_first_week(found[SCORES]) == of_the_first_week(written[SCORES])
    assert len(of_the_first_week(found[SCORES])) > 100
    # Later weeks do differ: fewer customers have bought in the 52 weeks before them.
    assert found[SCORES] != written[SCORES]
    assert without_the_code(of_the_first_week(found[SCORED_WEEKS])[0]) == without_the_code(
        of_the_first_week(written[SCORED_WEEKS])[0]
    )


# ----------------------------------------------------------------------------------------
# When the job runs, and what it prints
# ----------------------------------------------------------------------------------------

LONG_AGO = date(2000, 1, 1)


def set_the_day_of_the_run(database: Path, day: date) -> None:
    with duckdb.connect(str(database)) as connection:
        connection.execute("update ml.propensity_run set run_on = ?", [day])


def day_of_the_run(database: Path) -> date:
    with duckdb.connect(str(database), read_only=True) as connection:
        return connection.execute("select run_on from ml.propensity_run").fetchone()[0]


def test_the_job_runs_again_only_if_something_has_changed(built_world, tmp_path, monkeypatch):
    copy = tmp_path / "copy.duckdb"
    shutil.copy(built_world[0], copy)
    # A mark on the stored tables: the day of the run is set far back. A run that writes
    # the tables again puts today's date in its place.
    set_the_day_of_the_run(copy, LONG_AGO)

    lines = run_on(copy)
    assert len(lines) == 1 and lines[0].startswith("Nothing has changed since the last run")
    assert day_of_the_run(copy) == LONG_AGO

    # Asked to train again, it does.
    run_on(copy, train_again=True)
    assert is_the_day_of_a_new_run(day_of_the_run(copy))

    # One customer bought one piece more in a training week: the features have changed.
    set_the_day_of_the_run(copy, LONG_AGO)
    with duckdb.connect(str(copy)) as connection:
        connection.execute(
            "update marts.fct_customer_week set pieces = pieces + 1 where week_start = "
            "(select max(week_start) from marts.fct_customer_week where week_start < ?)",
            [PLAN.training_weeks[5]],
        )
    assert len(run_on(copy)) > 1
    assert is_the_day_of_a_new_run(day_of_the_run(copy))

    # The program of the job has changed.
    set_the_day_of_the_run(copy, LONG_AGO)
    assert len(run_on(copy)) == 1
    monkeypatch.setattr(compare_models, "code_of_the_recipe", lambda: "another program")
    assert len(run_on(copy)) > 1
    assert is_the_day_of_a_new_run(day_of_the_run(copy))

    # A table of the job is missing.
    monkeypatch.undo()
    with duckdb.connect(str(copy)) as connection:
        connection.execute("drop table ml.propensity_importance")
    assert len(run_on(copy)) > 1
    assert set(tables_of_the_job(copy)) == set(TABLES)


def test_the_code_of_the_program_ignores_words_and_notices_numbers(tmp_path):
    def code_of(text: str) -> str:
        (tmp_path / "program.py").write_text(text, encoding="utf-8")
        return code_of_the_recipe(tmp_path, ("program.py",))

    program = (
        '"""What it does."""\n\n# A remark.\nTREES = 100\n\n\n'
        'def grow():\n    """Grow."""\n    return TREES\n'
    )
    same_in_other_words = (
        '"""Said another way."""\n\nTREES = 100  # how many\n\n\n'
        'def grow():\n    """Grow them."""\n    return TREES\n'
    )
    assert code_of(program) == code_of(same_in_other_words)
    assert code_of(program) != code_of(program.replace("100", "101"))
    # The real program gives the same code every time, and it is a code of 32 characters.
    assert code_of_the_recipe() == code_of_the_recipe()
    assert re.fullmatch(r"[0-9a-f]{32}", code_of_the_recipe())
    # Another file in the folder changes the code only if it is named as part of the program.
    with_one_file = code_of(program)
    (tmp_path / "more.py").write_text("LEAVES = 31\n", encoding="utf-8")
    assert code_of_the_recipe(tmp_path, ("program.py",)) == with_one_file
    assert code_of_the_recipe(tmp_path, ("program.py", "more.py")) != with_one_file
    # Today every file of the job is named. A file that is added later has to be put on one
    # side or the other on purpose: naming it makes the job run again.
    folder = Path(compare_models.__file__).parent
    assert set(THE_PROGRAM) == {path.name for path in folder.glob("*.py")} - {"__init__.py"}


# What a line of the log may look like, with every number replaced by N. A count of rows or
# of seconds is fine. A line that says how good a model is has no place in a public log.
ALLOWED_LINES = [
    r"The plan: N training weeks from N-N-N, N selection weeks from N-N-N, N judging weeks "
    r"from N-N-N\. The live weeks begin on N-N-N and are never read\.",
    r"Read N customer-weeks of N weeks \(features and answers\) in N seconds",
    r"Read N customer-weeks of N weeks \(features, without the answers\) in N seconds",
    r"The comparison: N models, N blends and N simple rules\. Each model learns from the "
    r"training weeks \(N customer-weeks\) and is measured on the selection weeks \(N\)\.",
    r"  [A-Za-z0-9 ,-]+: learned from N customer-weeks in N seconds, scored N in N seconds",
    r"Measured what the best model leans on, on N customer-weeks, in N seconds",
    r"The best model learns once more, from the training and the selection weeks together\.",
    r"  The best model learned once more in N seconds",
    r"Scored N customer-weeks in N seconds",
    r"Wrote N tables to the dataset ml in N seconds\. The whole job took N minutes\.",
]


def test_the_log_says_nothing_about_how_good_a_model_is(built_world, written, tmp_path):
    copy = tmp_path / "copy.duckdb"
    shutil.copy(built_world[0], copy)
    lines = run_on(copy, train_again=True, today=written[RUN][0]["run_on"])
    # A number, with or without commas between its thousands, becomes N.
    shapes = [re.sub(r"[0-9]+(,[0-9]{3})*", "N", line) for line in lines]
    for shape in shapes:
        assert any(re.fullmatch(allowed, shape) for allowed in ALLOWED_LINES), shape
    # The models are named in the order of the list, each once, and never in the order of
    # how well they did. No line names the best one in any other way.
    named = [line.strip().split(":")[0] for line in lines if ": learned from" in line]
    assert named == [one.name for one in CANDIDATES]
    best = written[RUN][0]["best_candidate"]
    assert sum(best in line for line in lines) == (1 if best in named else 0)
    # The run wrote the same tables again: the job gives the same result twice.
    assert tables_of_the_job(copy) == written


def test_the_builds_on_github_have_the_same_nine_parts_as_the_test_bench():
    """dbt up to the features, the comparison of the models, the replay of the live weeks,
    the ranked lists of step 4.2, the ranked lists of the live weeks of step 4.3, the two
    jobs of the final list of step 5.1, the yes or no rule for vouchers of step 3.2, then
    dbt for everything that needs the scores or the lists."""
    workflows = DBT_PROJECT.parent / ".github" / "workflows"
    for file, target in (("ci.yml", "bigquery_sample"), ("build_tables.yml", "bigquery")):
        text = " ".join((workflows / file).read_text(encoding="utf-8").split())
        dbt = f"uv run dbt build --project-dir dbt --profiles-dir dbt --target {target}"
        parts = [
            f'{dbt} --exclude "{NEEDS_THE_SCORES}"',
            f"uv run python -m retail.propensity.compare_models --target {target} ",
            # The replay takes the best model from the comparison, so it comes after it.
            f"uv run python -m retail.replay.live_weeks --target {target} ",
            # The what-to-show job needs neither of the two.
            f"uv run python -m retail.recommend.rank_products --target {target} ",
            # The job of the live lists runs the program of the what-to-show job with other
            # weeks, so it stands behind it.
            f"uv run python -m retail.replay.live_lists --target {target} ",
            # The first job of the final list takes the best model from the comparison as
            # well, and the second runs the program of the what-to-show job once more.
            f"uv run python -m retail.final_list.order_customers --target {target} ",
            f"uv run python -m retail.final_list.list_products --target {target} ",
            # The job of step 3.2 reads the voucher test and nothing of H&M's, so it needs
            # none of the six before it. dbt needs all seven.
            f"uv run python -m retail.discount.learn_voucher_rule --target {target} ",
            f'{dbt} --select "{NEEDS_THE_SCORES}"',
        ]
        places = [text.find(part) for part in parts]
        assert -1 not in places, (file, places)
        assert places == sorted(places), file
        # No other build: each part is there once, and dbt builds nothing outside them.
        assert [text.count(part) for part in parts] == [1] * 9, file
        assert text.count("uv run dbt build") == 2, file
        # The ninth program is not a part of the build: the job that looks at the tables
        # afterwards, which is another one in each of the two files.
        assert text.count("uv run python -m retail.") == 8, file


def test_the_job_from_the_command_line(built_world, tmp_path, monkeypatch, capsys):
    copy = tmp_path / "copy.duckdb"
    shutil.copy(built_world[0], copy)
    monkeypatch.setenv("RETAIL_TEST_BENCH", str(copy))
    assert compare_models.main(["--target", "test_bench"]) == 0
    assert capsys.readouterr().out.startswith("Nothing has changed since the last run")

    # The features lack a week of the plan: the job stops and says why.
    with duckdb.connect(str(copy)) as connection:
        connection.execute(
            "create table marts.as_a_table as select * from marts.features_customer_week "
            "where week_start != ?",
            [PLAN.training_weeks[3]],
        )
        connection.execute("drop view marts.labels_customer_week")
        connection.execute("drop view marts.features_customer_week")
        connection.execute("alter table marts.as_a_table rename to features_customer_week")
        connection.execute(
            "create table marts.labels_customer_week as "
            "select customer_key, week_start, false as bought from marts.features_customer_week"
        )
    assert compare_models.main(["--target", "test_bench", "--train-again"]) == 1
    assert "Stopped: The features do not hold exactly the weeks of the plan." in (
        capsys.readouterr().out
    )
    with pytest.raises(ValueError, match="no target called"):
        the_warehouse("somewhere_else")
