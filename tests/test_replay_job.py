"""The replay of step 2.3 and the result tables that are built from what it writes.

Every customer, product and purchase in this file is made up. The rows feed no result, no
chart and no example of the project. The world is the one of tests/test_result_tables.py:
about 270 customers who buy by chance, of whom about 200 get a score in a week. On so few
rows no model learns anything worth knowing. The tests ask something else:

1. Does the replay take the model that the comparison of step 2.2 named, and no other?
2. Are the scores fixed before the answers are read? The answers of the live weeks are taken
   away, and then turned round, and the scores have to come out the same to the last digit.
3. Do the job (Python) and the result tables (SQL) count the same buyers in the top tenth?
   Both are compared with a third count, made here with plain lists from the raw rows.
4. Does a score of a live week change when later purchases are removed?
5. Does the job run again only when something that decides the scores has changed, and
   does its log stay silent on how good the model is?

tests/test_propensity_job.py tests the job of step 2.2, which the replay builds on.
tests/test_clean_tables.py breaks each rule of the four new checks on purpose.
"""

from __future__ import annotations

import hashlib
import importlib.metadata
import re
import shutil
from datetime import date, timedelta
from pathlib import Path

import duckdb
import numpy as np
import pytest
import yaml
from local_bench import DBT_PROJECT
from test_propensity_job import first_parts, how_many_bought, in_line
from test_propensity_job import tables_of_the_job as tables_of_the_comparison
from test_result_tables import Purchase, assert_same, built_table, by, in_billionths
from test_target_and_features import buyers_of, expected_features, without_the_purchases_from

from retail.discount import learn_voucher_rule
from retail.final_list import list_products, order_customers
from retail.propensity import compare_models
from retail.propensity.candidates import CANDIDATES
from retail.propensity.compare_models import COLUMNS as COLUMNS_OF_THE_COMPARISON
from retail.propensity.compare_models import LIBRARIES, JobError
from retail.propensity.measure import MOST_OFTEN, MOST_RECENT
from retail.propensity.plan import the_plan
from retail.propensity.warehouse import TestBench
from retail.recommend.rank_products import COLUMNS as COLUMNS_OF_THE_LISTS
from retail.replay import live_lists, live_weeks
from retail.replay.live_weeks import (
    COLUMNS,
    EVALUATION,
    RUN,
    SCORES,
    TABLES,
    THE_PROGRAM,
    live_weeks_of,
    query_for_all_buyers,
    query_for_the_answers,
    run,
    score_the_live_weeks,
    the_best_model_of_the_comparison,
    weeks_before_the_live_weeks,
)

PLAN = the_plan()
# The 12 live weeks, and the 40 weeks before them that the model learns from.
LIVE = live_weeks_of(PLAN)
BEFORE = weeks_before_the_live_weeks(PLAN)
LINES = ["model", "most_often", "most_recent"]
RULES = {"most_often": MOST_OFTEN, "most_recent": MOST_RECENT}


@pytest.fixture(scope="module")
def purchases(built_world) -> list[Purchase]:
    return [Purchase(row) for row in built_world[2]]


@pytest.fixture
def bench(built_world):
    with duckdb.connect(str(built_world[0]), read_only=True) as connection:
        yield connection


ORDER = {
    SCORES: "week_start, customer_key",
    EVALUATION: "week_start, line_order",
    RUN: "run_on",
}


def tables_of_the_replay(database: Path) -> dict[str, list[dict]]:
    """The three tables of the replay, each as a list of rows by the names of the columns."""
    found = {}
    with duckdb.connect(str(database), read_only=True) as connection:
        for name in TABLES:
            answer = connection.execute(f"select * from ml.{name} order by {ORDER[name]}")
            names = [column[0] for column in answer.description]
            found[name] = [dict(zip(names, row, strict=True)) for row in answer.fetchall()]
    return found


@pytest.fixture(scope="module")
def written(built_world) -> dict[str, list[dict]]:
    """The three tables that the replay wrote when the world was built."""
    return tables_of_the_replay(built_world[0])


def is_the_day_of_a_new_run(day: date) -> bool:
    """Today, or yesterday if midnight has passed since the job wrote the day.

    The job writes the date of its machine, and GitHub's machines keep world time. The
    made-up world is built once for all tests, so a test can read the day of a run a while
    after the run. When the tests run across midnight, that day is yesterday. Found on
    29 Dec 2026: the tests were started six minutes before midnight of world time, and ten
    of them failed for no other reason.
    """
    return date.today() - day in (timedelta(0), timedelta(days=1))


@pytest.fixture(scope="module")
def best(built_world) -> dict:
    """What the comparison of step 2.2 wrote about its best model, in this made-up world."""
    comparison = tables_of_the_comparison(built_world[0])
    name = comparison[compare_models.RUN][0]["best_candidate"]
    row = next(row for row in comparison[compare_models.CONTEST] if row["candidate"] == name)
    members = [row[f"member_{place}"] for place in (1, 2, 3) if row[f"member_{place}"]]
    return {"name": name, "kind": row["kind"], "models": max(1, len(members))}


# ----------------------------------------------------------------------------------------
# The second calculation. It reads the raw rows, never a table that dbt built, and it works
# with plain lists where the job works with arrays and the SQL with ntile(100).
# ----------------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def scored(purchases) -> dict[date, list[dict]]:
    """For each of the 52 weeks: the scored customers in the order of their numbers.

    Each customer comes with all features, worked out in plain Python, with the answer (did
    the customer buy in the week?) and with what they bought in the week: how many pieces,
    and for how many billionths of a price unit.
    """
    by_week = by(expected_features(purchases), lambda row: row["week_start"])
    bought_in = by(purchases, lambda p: (p.customer, p.week))
    found = {}
    for week in BEFORE + LIVE:
        buyers = buyers_of(purchases, week)
        rows = sorted(by_week[week], key=lambda row: row["customer_key"])
        found[week] = []
        for row in rows:
            own = bought_in.get((row["customer_key"], week), [])
            found[week].append(
                {
                    **row,
                    "bought": row["customer_key"] in buyers,
                    "pieces": len(own),
                    "spend_in_billionths": sum(in_billionths(p.price) for p in own),
                }
            )
    return found


@pytest.fixture(scope="module")
def scores(written) -> dict[tuple[int, date], int]:
    return {
        (row["customer_key"], row["week_start"]): row["score_in_millionths"]
        for row in written[SCORES]
    }


def rounded_to_a_customer(millionths: int) -> int:
    """A sum of scores as a whole number of customers. A half is rounded up."""
    return (millionths + 500_000) // 1_000_000


def expected_evaluation(scored: dict, scores: dict, purchases: list, best: dict) -> list[dict]:
    """ml.evaluation_weekly: every live week, and in it the three lines of customers."""
    names = {"model": (best["name"], best["kind"])}
    names.update({line: (rule, "A simple rule") for line, rule in RULES.items()})
    expected = []
    for week in LIVE:
        customers = scored[week]
        for order, line in enumerate(LINES, start=1):
            top = first_parts(in_line(customers, line, scores), 10)
            by_the_model = line == "model"
            expected.append(
                {
                    "week_start": week,
                    "line_order": order,
                    "line_name": names[line][0],
                    "kind": names[line][1],
                    "scored_customers": len(customers),
                    "scored_customers_who_bought": how_many_bought(customers),
                    "buying_customers": len(buyers_of(purchases, week)),
                    "customers_in_top_tenth": len(top),
                    "top_tenth_customers_who_bought": how_many_bought(top),
                    "sum_of_scores_in_millionths": (
                        sum(scores[row["customer_key"], week] for row in customers)
                        if by_the_model
                        else None
                    ),
                    "top_tenth_sum_of_scores_in_millionths": (
                        sum(scores[row["customer_key"], week] for row in top)
                        if by_the_model
                        else None
                    ),
                }
            )
    return expected


def expected_replay_weekly(scored: dict, scores: dict, purchases: list) -> list[dict]:
    """reporting.replay_weekly, counted with plain lists from the raw rows and the scores."""
    expected = []
    for week in LIVE:
        customers = scored[week]
        sold = [p for p in purchases if p.week == week]
        buyers = how_many_bought(customers)
        all_buyers = len({p.customer for p in sold})
        spend = sum(in_billionths(p.price) for p in sold)
        tops = {line: first_parts(in_line(customers, line, scores), 10) for line in LINES}
        found = {line: how_many_bought(tops[line]) for line in LINES}
        pieces = {line: sum(row["pieces"] for row in tops[line]) for line in LINES}
        spent = {line: sum(row["spend_in_billionths"] for row in tops[line]) for line in LINES}
        row = {
            "week_start": week,
            "last_day": week + timedelta(days=6),
            "scored_customers": len(customers),
            "scored_customers_who_bought": buyers,
            "buying_customers": all_buyers,
            "buying_customers_not_scored": all_buyers - buyers,
            "customers_in_top_tenth": len(tops["model"]),
        }
        row.update({f"top_tenth_customers_who_bought_{line}": found[line] for line in LINES})
        row.update(
            {f"share_of_all_buyers_found_{line}": found[line] / all_buyers for line in LINES}
        )
        row.update({f"share_of_scored_buyers_found_{line}": found[line] / buyers for line in LINES})
        row["scored_customers_expected_to_buy"] = rounded_to_a_customer(
            sum(scores[one["customer_key"], week] for one in customers)
        )
        row["top_tenth_customers_expected_to_buy"] = rounded_to_a_customer(
            sum(scores[one["customer_key"], week] for one in tops["model"])
        )
        row["pieces"] = len(sold)
        row.update({f"top_tenth_pieces_{line}": pieces[line] for line in LINES})
        row.update({f"share_of_pieces_{line}": pieces[line] / len(sold) for line in LINES})
        row["spend"] = spend / 1_000_000_000
        row.update({f"top_tenth_spend_{line}": spent[line] / 1_000_000_000 for line in LINES})
        row.update({f"share_of_spend_{line}": spent[line] / spend for line in LINES})
        expected.append(row)
    return expected


def test_the_made_up_world_is_rich_enough_for_the_replay(scored, purchases):
    """Enough customers for 100 parts of unequal size, both answers in every live week, and
    buyers who have no score."""
    for week in LIVE:
        customers = scored[week]
        assert len(customers) > 100, week
        assert 0 < how_many_bought(customers) < len(customers), week
    unequal = [week for week in LIVE if len(scored[week]) % 100 != 0]
    assert len(unequal) > len(LIVE) / 2
    # In some live week somebody buys who has not bought in the 52 weeks before it.
    without_a_score = [
        len(buyers_of(purchases, week)) - how_many_bought(scored[week]) for week in LIVE
    ]
    assert min(without_a_score) >= 0 and max(without_a_score) > 0
    # Customers of the top tenth bought more than one piece in a week, so pieces and buyers
    # are not the same count.
    assert any(row["pieces"] > 1 for week in LIVE for row in scored[week])


# ----------------------------------------------------------------------------------------
# The weeks, and what the replay reads
# ----------------------------------------------------------------------------------------


def test_the_weeks_of_the_replay_are_the_40_before_and_the_12_live_weeks():
    assert len(LIVE) == 12 and len(BEFORE) == 40
    assert LIVE[0] == PLAN.first_live_week == date(2020, 7, 1)
    assert LIVE[-1] == date(2020, 9, 16)
    assert BEFORE == PLAN.training_weeks + PLAN.selection_weeks + PLAN.judging_weeks
    assert (BEFORE[0], BEFORE[-1]) == (date(2019, 9, 25), date(2020, 6, 24))
    # Week after week, with no gap and no week twice.
    every = BEFORE + LIVE
    assert all(
        later - earlier == timedelta(weeks=1)
        for earlier, later in zip(every, every[1:], strict=False)
    )


def test_the_answers_of_the_live_weeks_are_read_by_queries_of_their_own():
    """The scores are given by one function, and what happened is read by another.

    The function that gives the scores asks for the features of the live weeks without the
    answers (tests/test_propensity_job.py shows that such a query does not name the labels).
    The two queries below are the only ones that read what happened in a live week, and the
    job runs them after the scores are fixed.
    """
    answers = query_for_the_answers("marts", LIVE[0], LIVE[-1])
    all_buyers = query_for_all_buyers("marts", LIVE[0], LIVE[-1])
    assert set(re.findall(r"\bmarts\.(\w+)", answers)) == {"labels_customer_week"}
    assert set(re.findall(r"\bmarts\.(\w+)", all_buyers)) == {"fct_customer_week"}
    for query in (answers, all_buyers):
        assert "between cast('2020-07-01' as date) and cast('2020-09-16' as date)" in query

    program = Path(live_weeks.__file__).read_text(encoding="utf-8")
    # Every table of the clean data that the program names itself.
    assert set(re.findall(r"\{(?:warehouse\.)?marts\}\.(\w+)", program)) == {
        "features_customer_week",
        "labels_customer_week",
        "fct_customer_week",
    }
    # The function that gives the scores stands before the one that reads what happened,
    # names neither of the two queries, and asks for the live weeks without their answers.
    scoring = program[
        program.index("def score_the_live_weeks(") : program.index("# Then what happened")
    ]
    assert "query_for_the_answers" not in scoring and "query_for_all_buyers" not in scoring
    assert "read_customer_weeks(warehouse, live, answers=False, say=say)" in scoring
    assert scoring.count("answers=True") == 1 and "learn_from, answers=True" in scoring
    # In the whole job, the scores are given first.
    whole_job = program[program.index("\ndef run(") :]
    assert whole_job.index("score_the_live_weeks(") < whole_job.index("read_what_happened(")
    # Every file of the folder is named as the program of a job. The folder holds two jobs
    # since step 4.3: the replay, and the job that makes the ranked lists of the live
    # weeks. Each has one file, and the replay reads nothing of the other one.
    folder = Path(live_weeks.__file__).parent
    assert set(THE_PROGRAM) == {"live_weeks.py"}
    assert set(live_lists.THE_PROGRAM) == {"live_lists.py"}
    assert {*THE_PROGRAM, *live_lists.THE_PROGRAM} == {
        path.name for path in folder.glob("*.py")
    } - {"__init__.py"}
    assert "live_lists" not in program


def test_the_replay_takes_the_model_that_the_comparison_named(built_world, best, tmp_path):
    warehouse = TestBench(built_world[0])
    try:
        found = the_best_model_of_the_comparison(warehouse)
    finally:
        warehouse.close()
    assert (found.name, found.kind, len(found.members)) == (
        best["name"],
        best["kind"],
        best["models"],
    )
    assert set(found.members) <= {one.name for one in CANDIDATES}
    assert re.fullmatch(r"[0-9a-f]{32}", found.recipe)
    assert re.fullmatch(r"[0-9a-f]{32}", found.what_was_read)

    # The replay picks nothing itself. If the tables of the comparison name another model,
    # the replay runs with that one.
    other = next(one.name for one in CANDIDATES if one.name != best["name"])
    copy = tmp_path / "another_best_model.duckdb"
    shutil.copy(built_world[0], copy)
    with duckdb.connect(str(copy)) as connection:
        connection.execute("update ml.propensity_run set best_candidate = ?", [other])
        connection.execute(
            "update ml.propensity_contest set is_the_best = (candidate = ?)", [other]
        )
    assert len(run_on(copy)) > 1
    found = tables_of_the_replay(copy)
    assert found[RUN][0]["model"] == other
    assert found[RUN][0]["models_in_the_blend"] == 1
    assert {row["line_name"] for row in found[EVALUATION] if row["line_order"] == 1} == {other}


@pytest.mark.parametrize(
    ("fault", "message"),
    [
        ("drop table ml.propensity_contest", "has not written its tables yet"),
        ("delete from ml.propensity_run", "do not name exactly one best model"),
        ("update ml.propensity_contest set is_the_best = true", "exactly one best model"),
        ("update ml.propensity_run set best_candidate = 'Another one'", "exactly one best model"),
        (
            # A simple rule is no model: it gives an order and no chance to buy.
            "update ml.propensity_contest set is_the_best = (candidate = 'Bought most often'); "
            "update ml.propensity_run set best_candidate = 'Bought most often'",
            "is not a model that this job knows",
        ),
    ],
)
def test_the_replay_stops_if_the_comparison_names_no_single_model(
    built_world, tmp_path, fault, message
):
    copy = tmp_path / "copy.duckdb"
    shutil.copy(built_world[0], copy)
    before = tables_of_the_replay(copy)
    with duckdb.connect(str(copy)) as connection:
        connection.execute(fault)
    warehouse = TestBench(copy)
    try:
        with pytest.raises(JobError, match=message):
            run(warehouse, say=lambda line: None, run_again=True)
    finally:
        warehouse.close()
    # Nothing was written: the stored tables are as they were.
    assert tables_of_the_replay(copy) == before


# ----------------------------------------------------------------------------------------
# What the replay writes
# ----------------------------------------------------------------------------------------


def test_the_tables_of_all_seven_jobs_are_the_ones_dbt_expects(bench):
    """dbt/models/ml/sources.yml describes the tables in words. COLUMNS declares them.

    The file describes the tables of seven jobs: the comparison of step 2.2, the replay of
    step 2.3, the what-to-show job of step 4.2, the job of the live lists of step 4.3, the
    two jobs of the final list of step 5.1 and the job of the voucher rule of step 3.2.
    tests/test_ranked_lists.py looks at the kinds of the columns of the third,
    tests/test_judged_lists.py at those of the fourth, tests/test_final_list.py at those of
    the next two, and tests/test_voucher_rule.py at those of the last.
    """
    file = DBT_PROJECT / "models" / "ml" / "sources.yml"
    described = yaml.safe_load(file.read_text(encoding="utf-8"))["sources"][0]["tables"]
    declared = {
        **COLUMNS_OF_THE_COMPARISON,
        **COLUMNS,
        **COLUMNS_OF_THE_LISTS,
        **live_lists.COLUMNS,
        **order_customers.COLUMNS,
        **list_products.COLUMNS,
        **learn_voucher_rule.COLUMNS,
    }
    assert len(COLUMNS_OF_THE_COMPARISON) + len(COLUMNS) == 8
    assert 8 + len(COLUMNS_OF_THE_LISTS) + len(live_lists.COLUMNS) == 14
    of_the_final_list = len(order_customers.COLUMNS) + len(list_products.COLUMNS)
    assert len(declared) == 14 + of_the_final_list + len(learn_voucher_rule.COLUMNS) == 20
    assert {
        table["name"]: [column["name"] for column in table["columns"]] for table in described
    } == {name: list(columns) for name, columns in declared.items()}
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


def test_every_scored_customer_of_a_live_week_has_a_score(written, scored):
    rows = written[SCORES]
    expected = [(week, row["customer_key"]) for week in LIVE for row in scored[week]]
    assert [(row["week_start"], row["customer_key"]) for row in rows] == expected
    assert all(0 <= row["score_in_millionths"] <= 1_000_000 for row in rows)
    # On these made-up rows the model tells some customers apart, if not many.
    assert len({row["score_in_millionths"] for row in rows}) > 1


def test_what_the_job_counted_equals_the_second_calculation(
    written, scored, scores, purchases, best
):
    """The job counted the buyers of the three lines with arrays. Here the same is counted
    with plain lists, straight from the raw rows."""
    found = written[EVALUATION]
    assert found == expected_evaluation(scored, scores, purchases, best)
    assert len(found) == 36
    # The three lines do not find the same buyers in every week, so the test can tell one
    # line from another.
    by_week = by(found, lambda row: row["week_start"])
    assert any(
        len({row["top_tenth_customers_who_bought"] for row in rows}) == 3
        for rows in by_week.values()
    )


def test_the_one_row_about_the_run_of_the_replay(written, scored, best):
    (last_run,) = written[RUN]
    learned_from = [row for week in BEFORE for row in scored[week]]
    to_score = [row for week in LIVE for row in scored[week]]
    assert is_the_day_of_a_new_run(last_run["run_on"])
    assert (last_run["model"], last_run["models_in_the_blend"]) == (best["name"], best["models"])
    assert (last_run["first_training_week"], last_run["last_training_week"]) == (
        BEFORE[0],
        BEFORE[-1],
    )
    assert last_run["training_customer_weeks"] == len(learned_from)
    assert last_run["training_customer_weeks_that_bought"] == how_many_bought(learned_from)
    # Fewer rows than two million, so even a slower method learned from all of them.
    assert last_run["customer_weeks_learned_from"] == len(learned_from)
    assert (last_run["first_live_week"], last_run["last_live_week"]) == (LIVE[0], LIVE[-1])
    assert last_run["scored_customer_weeks"] == len(to_score) == len(written[SCORES])
    for library in LIBRARIES:
        column = f"version_of_{library.replace('-', '_')}"
        assert last_run[column] == f"{library} {importlib.metadata.version(library)}"
    # Two codes of 32 characters. They can be told from a customer id, which has 64.
    for column in ("recipe_fingerprint", "inputs_fingerprint"):
        assert re.fullmatch(r"[0-9a-f]{32}", last_run[column])
    # The code of the scores is worked out from every customer number and every score.
    keys = np.array([row["customer_key"] for row in written[SCORES]], dtype=np.int64)
    values = np.array([row["score_in_millionths"] for row in written[SCORES]], dtype=np.int32)
    code = hashlib.sha256(keys.tobytes() + values.tobytes()).hexdigest()[:16]
    assert last_run["scores_fingerprint"] == f"scores-{code}"


# ----------------------------------------------------------------------------------------
# The result tables that dbt builds from the tables of the replay
# ----------------------------------------------------------------------------------------


def test_the_weekly_table_of_the_replay_equals_the_second_calculation(
    bench, scored, scores, purchases
):
    found = built_table(bench, "replay_weekly", "week_start")
    assert_same(found, expected_replay_weekly(scored, scores, purchases))
    assert len(found) == 12
    # The share of all buyers is the smaller one wherever a buyer has no score.
    assert any(
        row["share_of_all_buyers_found_model"] < row["share_of_scored_buyers_found_model"]
        for row in found
    )
    assert all(
        row["share_of_all_buyers_found_model"] <= row["share_of_scored_buyers_found_model"]
        for row in found
    )


def test_the_table_about_the_model_of_the_replay(bench, written, scored, best):
    (found,) = built_table(bench, "replay_model", "model")
    learned_from = [row for week in BEFORE for row in scored[week]]
    to_score = [row for week in LIVE for row in scored[week]]
    expected = {
        "model": best["name"],
        "models_in_the_blend": best["models"],
        "first_training_week": BEFORE[0],
        "last_training_week": BEFORE[-1],
        "training_weeks": 40,
        "training_customer_weeks": len(learned_from),
        "training_customer_weeks_that_bought": how_many_bought(learned_from),
        "customer_weeks_learned_from": len(learned_from),
        "first_scored_week": LIVE[0],
        "last_scored_week": LIVE[-1],
        "scored_weeks": 12,
        "scored_customer_weeks": len(to_score),
        "scores_fingerprint": written[RUN][0]["scores_fingerprint"],
        # The day that the replay wrote. That it is the day of the run is tested above.
        "run_on": written[RUN][0]["run_on"],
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


# ----------------------------------------------------------------------------------------
# A score first, then what happened
# ----------------------------------------------------------------------------------------


def run_on(database: Path, run_again: bool = False, today: date | None = None) -> list[str]:
    """Run the replay on a test bench. Returns the lines that it printed.

    A test that sets the new tables against the tables of the first run names the day of
    that first run. Then the two agree also when midnight lies between the two runs.
    """
    lines: list[str] = []
    warehouse = TestBench(database)
    try:
        assert run(warehouse, say=lines.append, run_again=run_again, today=today) == 0
    finally:
        warehouse.close()
    return lines


def labels_as_a_table(database: Path, where: str = "true") -> None:
    """The labels are a view. Turn it into a table that holds the rows of the condition."""
    with duckdb.connect(str(database)) as connection:
        connection.execute(
            "create table marts.as_a_table as "
            f"select * from marts.labels_customer_week where {where}"
        )
        connection.execute("drop view marts.labels_customer_week")
        connection.execute("alter table marts.as_a_table rename to labels_customer_week")


def test_the_scores_are_given_without_the_answers_of_the_live_weeks(built_world, written, tmp_path):
    """Take the answers of the live weeks away. The scores have to come out the same.

    In a copy of the test bench the labels hold only the 40 weeks before the live weeks. The
    function that gives the scores must not notice. The whole job then stops when it comes
    to reading what happened, and it has written nothing.
    """
    copy = tmp_path / "no_answers_for_the_live_weeks.duckdb"
    shutil.copy(built_world[0], copy)
    labels_as_a_table(copy, f"week_start < date '{LIVE[0].isoformat()}'")
    with duckdb.connect(str(copy), read_only=True) as connection:
        left = connection.execute(
            "select max(week_start) from marts.labels_customer_week"
        ).fetchone()[0]
    assert left == BEFORE[-1]

    warehouse = TestBench(copy)
    try:
        best = the_best_model_of_the_comparison(warehouse)
        scored = score_the_live_weeks(warehouse, PLAN, best, say=lambda line: None)
        assert scored.code == written[RUN][0]["scores_fingerprint"]
        assert scored.scores.tolist() == [row["score_in_millionths"] for row in written[SCORES]]
        assert scored.rows.customer_keys.tolist() == [
            row["customer_key"] for row in written[SCORES]
        ]
        assert scored.rows.bought is None
        with pytest.raises(JobError, match="Not every customer with a score has an answer"):
            run(warehouse, say=lambda line: None, run_again=True)
    finally:
        warehouse.close()
    assert tables_of_the_replay(copy) == written


def test_the_scores_stay_the_same_when_the_answers_are_turned_round(built_world, written, tmp_path):
    """Every answer of a live week is turned into its opposite, and the replay runs again.

    If a score depended on what happened in a live week, it would now be another one. The
    scores and their code stay as they were. Only what was counted afterwards changes.
    """
    copy = tmp_path / "answers_turned_round.duckdb"
    shutil.copy(built_world[0], copy)
    labels_as_a_table(copy)
    with duckdb.connect(str(copy)) as connection:
        connection.execute(
            "update marts.labels_customer_week set bought = not bought where week_start >= ?",
            [LIVE[0]],
        )
    # The answers of the live weeks decide no score, so they are no reason to run again.
    assert len(run_on(copy)) == 1
    assert len(run_on(copy, run_again=True, today=written[RUN][0]["run_on"])) > 1
    found = tables_of_the_replay(copy)
    assert found[SCORES] == written[SCORES]
    assert found[RUN] == written[RUN]
    assert found[EVALUATION] != written[EVALUATION]
    for after, before in zip(found[EVALUATION], written[EVALUATION], strict=True):
        assert after["scored_customers_who_bought"] == (
            before["scored_customers"] - before["scored_customers_who_bought"]
        )
        assert after["top_tenth_customers_who_bought"] == (
            before["customers_in_top_tenth"] - before["top_tenth_customers_who_bought"]
        )
        unchanged = (
            "week_start",
            "line_order",
            "line_name",
            "kind",
            "scored_customers",
            "buying_customers",
            "customers_in_top_tenth",
            "sum_of_scores_in_millionths",
            "top_tenth_sum_of_scores_in_millionths",
        )
        assert {name: after[name] for name in unchanged} == {
            name: before[name] for name in unchanged
        }


def test_the_scores_of_the_first_live_week_do_not_change_when_later_purchases_are_removed(
    built_world, written, tmp_path
):
    """Remove every purchase from the first live week on, and run the replay again.

    What the model learned from lies before, so the model is the same. The features of the
    first live week lie before it too, so its scores have to come out the same. Later weeks
    differ: fewer customers have bought in the 52 weeks before them.
    """
    copy = without_the_purchases_from(built_world[0], LIVE[0], tmp_path / "copy.duckdb")
    assert len(run_on(copy, today=written[RUN][0]["run_on"])) > 1
    found = tables_of_the_replay(copy)

    def of_the_first_week(rows: list[dict]) -> list[dict]:
        return [row for row in rows if row["week_start"] == LIVE[0]]

    assert of_the_first_week(found[SCORES]) == of_the_first_week(written[SCORES])
    assert len(of_the_first_week(found[SCORES])) > 100
    assert found[SCORES] != written[SCORES]

    about_the_scores = ("inputs_fingerprint", "scored_customer_weeks", "scores_fingerprint")
    (after,), (before,) = found[RUN], written[RUN]
    assert {name: value for name, value in after.items() if name not in about_the_scores} == {
        name: value for name, value in before.items() if name not in about_the_scores
    }
    assert after["inputs_fingerprint"] != before["inputs_fingerprint"]
    assert after["scores_fingerprint"] != before["scores_fingerprint"]
    # Nobody bought in a live week any more, and the job counts that without stopping.
    assert {row["scored_customers_who_bought"] for row in found[EVALUATION]} == {0}
    assert {row["buying_customers"] for row in found[EVALUATION]} == {0}
    assert {row["top_tenth_customers_who_bought"] for row in found[EVALUATION]} == {0}
    for after, before in zip(
        of_the_first_week(found[EVALUATION]), of_the_first_week(written[EVALUATION]), strict=True
    ):
        for name in ("scored_customers", "customers_in_top_tenth", "sum_of_scores_in_millionths"):
            assert after[name] == before[name]


def test_the_replay_changes_no_table_of_the_comparison(built_world, written, tmp_path):
    copy = tmp_path / "copy.duckdb"
    shutil.copy(built_world[0], copy)
    before = tables_of_the_comparison(copy)
    assert len(run_on(copy, run_again=True, today=written[RUN][0]["run_on"])) > 1
    assert tables_of_the_comparison(copy) == before
    # And the replay gives the same result twice: every table, every row, every digit.
    assert tables_of_the_replay(copy) == written


# ----------------------------------------------------------------------------------------
# When the replay runs, and what it prints
# ----------------------------------------------------------------------------------------

LONG_AGO = date(2000, 1, 1)


def set_the_day_of_the_run(database: Path, day: date) -> None:
    with duckdb.connect(str(database)) as connection:
        connection.execute("update ml.replay_run set run_on = ?", [day])


def day_of_the_run(database: Path) -> date:
    with duckdb.connect(str(database), read_only=True) as connection:
        return connection.execute("select run_on from ml.replay_run").fetchone()[0]


def test_the_replay_runs_again_only_if_something_has_changed(built_world, tmp_path, monkeypatch):
    copy = tmp_path / "copy.duckdb"
    shutil.copy(built_world[0], copy)
    # A mark on the stored tables: the day of the run is set far back. A run that writes
    # the tables again puts today's date in its place.
    set_the_day_of_the_run(copy, LONG_AGO)

    lines = run_on(copy)
    assert len(lines) == 1 and lines[0].startswith("Nothing has changed since the last run")
    assert day_of_the_run(copy) == LONG_AGO

    # Asked to run again, it does.
    run_on(copy, run_again=True)
    assert is_the_day_of_a_new_run(day_of_the_run(copy))

    # One customer bought one piece more in a live week: a feature of a later week changed.
    set_the_day_of_the_run(copy, LONG_AGO)
    with duckdb.connect(str(copy)) as connection:
        connection.execute(
            "update marts.fct_customer_week set pieces = pieces + 1 where week_start = "
            "(select max(week_start) from marts.fct_customer_week where week_start < ?)",
            [LIVE[5]],
        )
    assert len(run_on(copy)) > 1
    assert is_the_day_of_a_new_run(day_of_the_run(copy))

    # The program of the replay has changed.
    set_the_day_of_the_run(copy, LONG_AGO)
    assert len(run_on(copy)) == 1
    monkeypatch.setattr(live_weeks, "code_of_the_replay", lambda: "another program")
    assert len(run_on(copy)) > 1
    assert is_the_day_of_a_new_run(day_of_the_run(copy))
    monkeypatch.undo()

    # The comparison of the models ran again and wrote another code about itself.
    assert len(run_on(copy)) > 1
    set_the_day_of_the_run(copy, LONG_AGO)
    assert len(run_on(copy)) == 1
    with duckdb.connect(str(copy)) as connection:
        connection.execute("update ml.propensity_run set inputs_fingerprint = 'another one'")
    assert len(run_on(copy)) > 1
    assert is_the_day_of_a_new_run(day_of_the_run(copy))

    # A table of the replay is missing.
    with duckdb.connect(str(copy)) as connection:
        connection.execute("drop table ml.evaluation_weekly")
    assert len(run_on(copy)) > 1
    assert set(tables_of_the_replay(copy)) == set(TABLES)


# What a line of the log may look like, with every number replaced by N. A count of rows or
# of seconds is fine. A line that says how good the model is has no place in a public log,
# and neither has its name: the log of the comparison does not say which model is the best.
ALLOWED_LINES = [
    r"The replay: the best model of the comparison learns from N weeks, N-N-N to N-N-N, and "
    r"then scores the N live weeks from N-N-N\.",
    r"Read N customer-weeks of N weeks \(features and answers\) in N seconds",
    r"  The model learned in N seconds",
    r"Read N customer-weeks of N weeks \(features, without the answers\) in N seconds",
    r"Scored N customer-weeks in N seconds\. The scores are fixed now\.",
    r"Only now the job reads what happened in the live weeks\.",
    r"Read who bought in N live weeks, for N customer-weeks, in N seconds",
    r"Wrote N tables to the dataset ml in N seconds\. The whole job took N minutes\.",
]


def test_the_log_of_the_replay_says_nothing_about_how_good_the_model_is(
    built_world, best, tmp_path
):
    copy = tmp_path / "copy.duckdb"
    shutil.copy(built_world[0], copy)
    lines = run_on(copy, run_again=True)
    # A number, with or without commas between its thousands, becomes N.
    shapes = [re.sub(r"[0-9]+(,[0-9]{3})*", "N", line) for line in lines]
    # Each line is there once, in this order: the scores are fixed before anything is read
    # about what happened.
    assert len(shapes) == len(ALLOWED_LINES)
    for shape, allowed in zip(shapes, ALLOWED_LINES, strict=True):
        assert re.fullmatch(allowed, shape), shape
    # No line names the model, a candidate or a simple rule.
    names = [one.name for one in CANDIDATES] + [best["name"], MOST_OFTEN, MOST_RECENT]
    assert not [line for line in lines for name in names if name in line]


def test_the_replay_from_the_command_line(built_world, tmp_path, monkeypatch, capsys):
    copy = tmp_path / "copy.duckdb"
    shutil.copy(built_world[0], copy)
    monkeypatch.setenv("RETAIL_TEST_BENCH", str(copy))
    assert live_weeks.main(["--target", "test_bench"]) == 0
    assert capsys.readouterr().out.startswith("Nothing has changed since the last run")
    assert live_weeks.main(["--target", "test_bench", "--run-again"]) == 0
    assert "The scores are fixed now." in capsys.readouterr().out

    # The comparison has not run: the replay stops and says why.
    with duckdb.connect(str(copy)) as connection:
        connection.execute("drop table ml.propensity_run")
    assert live_weeks.main(["--target", "test_bench"]) == 1
    assert capsys.readouterr().out == (
        "Stopped: The comparison of the models has not written its tables yet.\n"
    )
