"""The tables of a round: what may be printed, and how a printed table is saved.

Every number here is made up.
"""

from __future__ import annotations

from datetime import date, timedelta

import pytest

from experiments.ensembles import tables
from experiments.ensembles.plan import the_lines
from experiments.ensembles.tables import (
    COLUMNS,
    LINES,
    RUN,
    WEEKLY,
    WEEKS,
    WEIGHTS,
    as_log_text,
    as_rows,
    check_all,
    checked,
    save,
    saved,
    tables_in_log,
)
from retail.reports.answers import MAX_ROWS, AnswersError, check_table

WEEK = date(2020, 2, 12)


def a_round(weeks: int = 3) -> dict[str, list[tuple]]:
    """The five tables of a made-up round, with large counts everywhere."""
    lines = the_lines()
    of_weeks = [WEEK + timedelta(weeks=number) for number in range(weeks)]
    made = {
        LINES: [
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
        ],
        WEEKS: [
            {
                "week_start": week,
                "scored_customers": 100_000 + number,
                "scored_customers_who_bought": 7_000 + number,
                "buying_customers": 8_000 + number,
                "customers_in_top_tenth": 10_000,
            }
            for number, week in enumerate(of_weeks)
        ],
        WEEKLY: [
            {
                "line_order": line.order,
                "week_start": week,
                "top_tenth_customers_who_bought": 2_000 + line.order + number,
                "area_under_the_curve_in_millionths": 760_000 + line.order,
                "log_loss_in_millionths": 195_000 if line.gives_a_chance else None,
                "sum_of_scores_in_millionths": 7_000_000_000 if line.gives_a_chance else None,
                "top_tenth_sum_of_scores_in_millionths": (
                    2_000_000_000 if line.gives_a_chance else None
                ),
            }
            for line in lines
            for number, week in enumerate(of_weeks)
        ],
        WEIGHTS: [
            {"line_order": 527, "input_order": 0, "input_name": "Starting point",
             "weight_in_millionths": -120_000},
            {"line_order": 527, "input_order": 1, "input_name": "N3",
             "weight_in_millionths": 600_000},
            {"line_order": 527, "input_order": 2, "input_name": "XG",
             "weight_in_millionths": 450_000},
        ],
        RUN: [
            {
                "round_number": 1,
                "round_name": "Selection weeks",
                "run_on": date(2026, 12, 27),
                "first_week_learned_from": date(2019, 9, 25),
                "last_week_learned_from": date(2020, 2, 5),
                "weeks_learned_from": 20,
                "customer_weeks_learned_from": 2_000_000,
                "customer_weeks_learned_from_that_bought": 140_000,
                "first_practice_week": date(2019, 12, 18),
                "practice_weeks": 8,
                "practice_customer_weeks": 800_000,
                "practice_customer_weeks_that_bought": 56_000,
                "first_scored_week": WEEK,
                "last_scored_week": of_weeks[-1],
                "scored_weeks": weeks,
                "scored_customer_weeks": 300_003,
                "scored_customer_weeks_that_bought": 21_003,
                "lines": len(lines),
                "minutes_the_job_took": 90,
                "version_of_numpy": "numpy 2.5.5",
                "version_of_scipy": "scipy 1.18.1",
                "version_of_scikit_learn": "scikit-learn 1.10.0",
                "version_of_lightgbm": "lightgbm 4.7.0",
                "version_of_xgboost_cpu": "xgboost-cpu 3.5.0",
            }
        ],
    }  # fmt: skip
    return {name: as_rows(name, rows) for name, rows in made.items()}


def changed(found: dict, name: str, row: int, column: str, value: object) -> dict:
    """The tables with one value replaced."""
    place = COLUMNS[name].index(column)
    rows = list(found[name])
    rows[row] = (*rows[row][:place], value, *rows[row][place + 1 :])
    return {**found, name: rows}


def test_a_round_of_large_counts_may_be_printed():
    found = a_round()
    passed = check_all(found)
    assert list(passed) == [LINES, WEEKS, WEEKLY, WEIGHTS, RUN]
    assert {name: len(rows) for name, rows in passed.items()} == {
        LINES: 533,
        WEEKS: 3,
        WEEKLY: 1599,
        WEIGHTS: 3,
        RUN: 1,
    }
    # The rows come out in the order of their key, whatever order they went in.
    turned = {name: rows[::-1] for name, rows in found.items()}
    assert check_all(turned) == passed


def test_the_one_rule_of_the_product_that_is_left_out_is_its_limit_of_rows():
    found = a_round()
    assert len(found[WEEKLY]) > MAX_ROWS
    with pytest.raises(AnswersError, match="more than 120 rows"):
        check_table(tables.BY_NAME[WEEKLY], list(COLUMNS[WEEKLY]), found[WEEKLY], 10)
    assert len(checked(WEEKLY, list(COLUMNS[WEEKLY]), found[WEEKLY])) == len(found[WEEKLY])


@pytest.mark.parametrize(
    ("name", "row", "column", "value", "why"),
    [
        # A small count, far down a long table.
        (WEEKLY, 1500, "top_tenth_customers_who_bought", 9, "fewer than 10 customers"),
        (WEEKS, 1, "scored_customers_who_bought", 1, "fewer than 10 customers"),
        (RUN, 0, "practice_customer_weeks_that_bought", 5, "fewer than 10 customers"),
        # Two rows with the same key, more than 120 rows apart.
        (LINES, 400, "line_order", 7, "same key"),
        (WEEKS, 2, "week_start", WEEK, "same key"),
        # Text that is no plain label, or that looks like the id of a customer.
        (LINES, 30, "line_name", "Chances: N3 + XG", "not a plain label"),
        (LINES, 30, "models", "0f" * 32, "not a plain label"),
        (WEIGHTS, 1, "input_name", None, "same key, or a key is empty"),
        # A number that is not finite is no total.
        (WEIGHTS, 1, "weight_in_millionths", float("inf"), "not finite"),
    ],
)
def test_a_table_that_breaks_a_rule_is_refused(name, row, column, value, why):
    found = changed(a_round(), name, row, column, value)
    if column == "input_name":
        # An empty name is fine by itself. An empty key is not.
        found = changed(a_round(), name, row, "input_order", None)
    with pytest.raises(AnswersError, match=why):
        check_all(found)


def test_a_count_of_nobody_is_fine():
    found = changed(a_round(), WEEKLY, 700, "top_tenth_customers_who_bought", 0)
    assert check_all(found)[WEEKLY][700][2] == 0


def test_a_round_has_exactly_its_five_tables_with_their_columns():
    found = a_round()
    with pytest.raises(AnswersError, match="exactly five tables"):
        check_all({name: rows for name, rows in found.items() if name != WEIGHTS})
    with pytest.raises(AnswersError, match="exactly five tables"):
        check_all({**found, "ensemble_scores": found[WEEKS]})
    with pytest.raises(AnswersError, match="columns it is declared with"):
        checked(WEEKS, list(COLUMNS[WEEKS][::-1]), found[WEEKS])
    with pytest.raises(AnswersError, match="does not have the columns"):
        as_rows(WEEKS, [{"week_start": WEEK, "customer_key": 1}])
    # No table names a customer or a product.
    for name, columns in COLUMNS.items():
        assert not [column for column in columns if column.endswith(("_id", "_key", "_code"))]
        assert tables.BY_NAME[name].keys == tuple(columns[: len(tables.BY_NAME[name].keys)])


def as_github_shows_it(text: str) -> str:
    """GitHub puts the time in front of every line of a log."""
    return "".join(f"2026-12-27T20:00:00.1234567Z {line}\n" for line in text.splitlines())


def the_log_of(found: dict[str, list[tuple]]) -> str:
    passed = check_all(found)
    printed = "Read 300,003 customer-weeks\n" + "".join(
        as_log_text(name, rows) + "\n" for name, rows in passed.items()
    )
    return as_github_shows_it(printed + "Printed 5 tables of round 1.\n")


def test_the_tables_are_read_out_of_the_log_as_they_were_printed():
    found = a_round()
    log = the_log_of(found)
    assert log.count("BEGIN TABLE ensemble_") == log.count("END TABLE ensemble_") == 5
    assert tables_in_log(log) == check_all(found)


def test_a_log_that_was_cut_or_changed_is_refused():
    log = the_log_of(a_round())
    # One digit of one count.
    with pytest.raises(AnswersError, match="did not arrive as it was printed"):
        tables_in_log(log.replace(",100001,7001,", ",100001,7002,"))
    # The last table is missing.
    cut = log[: log.index("BEGIN TABLE ensemble_run") - len("2026-12-27T20:00:00.1234567Z ")]
    with pytest.raises(AnswersError, match="all five tables"):
        tables_in_log(cut)
    # A table that no round prints.
    other = log.replace("TABLE ensemble_run", "TABLE ensemble_scores")
    with pytest.raises(AnswersError, match="no round prints"):
        tables_in_log(other)
    # A small count is refused when the tables are read, too.
    with pytest.raises(AnswersError, match="fewer than 20000 customers"):
        tables_in_log(log, smallest_group=20_000)


def test_saved_tables_come_back_as_they_were_and_a_changed_file_is_noticed(tmp_path):
    found = check_all(a_round())
    folder = tmp_path / "round_1_selection"
    save(folder, found, {"github_run": "123", "github_job": "456", "round": 1})
    assert sorted(path.name for path in folder.iterdir()) == sorted(
        [f"{name}.csv" for name in COLUMNS] + ["source.json"]
    )
    back, source = saved(folder)
    assert source["github_run"] == "123" and source["round"] == 1
    assert set(source["tables"]) == set(COLUMNS)
    for name, rows in found.items():
        assert [tuple(row.values()) for row in back[name]] == rows
        assert all(tuple(row) == COLUMNS[name] for row in back[name])

    # Someone types another number into a file.
    file = folder / f"{WEEKS}.csv"
    file.write_text(file.read_text().replace(",7001,", ",7999,"), encoding="utf-8")
    with pytest.raises(AnswersError, match="is not the file that was saved"):
        saved(folder)
    with pytest.raises(AnswersError, match="holds no saved tables yet"):
        saved(tmp_path / "round_2_judging")
