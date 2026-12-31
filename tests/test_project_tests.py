"""The table of every test of the project and its outcome (step 5.2).

The table is two small files that dbt loads into the warehouse as they are, and a page.
Code writes all three from the checks of the steps (src/retail/reports/project_tests.py and
project_tests_page.py). These tests make sure of four things:

1. The files and the page in the repository are exactly what that code writes today, and
   every row repeats the verdict that the page of its step gives.
2. A row follows the check of its step. The saved tables are copied, a result is changed on
   purpose, and the row has to change with it.
3. dbt loads the files as they are, and its checks notice a table that does not fit.
4. The pages typed by hand say what the table holds.

The copies with a changed result feed no page and no table: they only show that the code
would say something else if a result were something else.
"""

from __future__ import annotations

import copy
import csv
import io
import json
import re
import shutil
from dataclasses import replace
from datetime import date
from pathlib import Path

import duckdb
import pytest
import yaml
from local_bench import DBT_PROJECT, run_dbt

from retail import which_checks
from retail.reports import (
    answers,
    customer_groups,
    customer_moves,
    discount_score,
    judged_lists,
    markdown_check,
    model_page,
    project_tests,
    project_tests_page,
    ranked_lists,
    replay_page,
    simple_lists,
    voucher_page,
    voucher_readout,
)
from retail.reports.customer_groups import FREQUENT, GONE, OCCASIONAL, REGULAR
from retail.reports.findings import FindingsError
from retail.reports.project_tests import (
    COLUMNS,
    FAILED,
    NOT_SHOWN,
    NUMBER_OF_TESTS,
    OUTCOMES,
    PARTS,
    PASSED,
    PASSED_WITH_A_CAUTION,
    PLACE_OF_THE_VOUCHER_TEST,
    SEED_OF_H_AND_M,
    SEED_OF_THE_VOUCHER_TEST,
    STEP_OF_THE_VOUCHER_TEST,
    STEPS,
    ProjectTest,
    ProjectTestsError,
    in_their_order,
)
from retail.reports.simple_lists import BEST_SELLERS, BUY_AGAIN

ROOT = Path(__file__).parents[1]
PAGE = ROOT / project_tests_page.PAGE
TABLE_OF_H_AND_M = SEED_OF_H_AND_M.stem
TABLE_OF_THE_VOUCHER_TEST = SEED_OF_THE_VOUCHER_TEST.stem

Row = dict[str, object]
Tables = dict[str, list[Row]]


def text_of(name: str) -> str:
    """A page of the repository in one line, so that a sentence is found across line breaks."""
    return " ".join((ROOT / name).read_text(encoding="utf-8").split())


def piece_of(text: str, start: str, end: str) -> str:
    """The text from one sentence up to another."""
    return text[text.index(start) : text.index(end, text.index(start))]


# ----------------------------------------------------------------------------------------
# The saved tables, and the rows that the code writes from them today
# ----------------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def saved() -> tuple[Tables, Tables, str]:
    """The saved tables of H&M's data, those of the voucher test, and the run they come from."""
    h_and_m, run = project_tests.saved(project_tests.SETS_OF_H_AND_M, ROOT)
    voucher_test, run_of_the_voucher_test = project_tests.saved(
        project_tests.SETS_OF_THE_VOUCHER_TEST, ROOT
    )
    assert run == run_of_the_voucher_test, "the saved tables come from different runs"
    return h_and_m, voucher_test, run


@pytest.fixture
def h_and_m(saved) -> Tables:
    """A copy of the saved tables of H&M's data, which a test may change."""
    return copy.deepcopy(saved[0])


@pytest.fixture
def voucher_test(saved) -> Tables:
    """A copy of the saved tables of the voucher test, which a test may change."""
    return copy.deepcopy(saved[1])


@pytest.fixture(scope="module")
def today(saved) -> list[ProjectTest]:
    """All ten tests as the saved tables give them today, in their order."""
    h_and_m, voucher_test, _ = saved
    return in_their_order(
        project_tests.tests_on_h_and_m(h_and_m),
        project_tests.test_on_the_voucher_shop(voucher_test),
    )


def by_step(tests: list[ProjectTest]) -> dict[str, ProjectTest]:
    return {row.step: row for row in tests}


def rows_of(text: str) -> list[dict[str, str]]:
    """The rows of one of the two files, every value as the text that the file holds."""
    return list(csv.DictReader(io.StringIO(text)))


# ----------------------------------------------------------------------------------------
# 1. The files and the page are what the code writes, and repeat the verdicts of the steps
# ----------------------------------------------------------------------------------------


def test_the_two_files_are_what_the_code_writes_from_the_saved_tables():
    files = project_tests.the_two_files(ROOT)
    assert list(files) == [SEED_OF_H_AND_M, SEED_OF_THE_VOUCHER_TEST]
    for path, text in files.items():
        assert (ROOT / path).read_text(encoding="utf-8") == text, (
            f"{path} is not what the saved tables give: "
            "run `uv run python -m retail.reports.project_tests`"
        )


def test_the_page_is_what_the_code_writes_from_the_saved_tables(saved, today):
    _, _, run = saved
    assert PAGE.read_text(encoding="utf-8") == project_tests_page.render(today, run), (
        "docs/project_tests.md is not what the saved tables give: "
        "run `uv run python -m retail.reports.project_tests_page`"
    )
    # The page names the run that printed the saved tables, as every page does.
    assert f"/actions/runs/{run})" in PAGE.read_text(encoding="utf-8")


def test_the_files_hold_the_ten_tests_in_the_order_of_the_steps(today):
    assert [row.step for row in today] == list(STEPS)
    assert [row.test_order for row in today] == list(range(1, NUMBER_OF_TESTS + 1))
    h_and_m = rows_of((ROOT / SEED_OF_H_AND_M).read_text(encoding="utf-8"))
    voucher_test = rows_of((ROOT / SEED_OF_THE_VOUCHER_TEST).read_text(encoding="utf-8"))
    # Nine tests on H&M's data in one file, and the one test on another shop's data in the
    # other. No test is in both, and none is missing.
    assert [row["step"] for row in voucher_test] == [STEP_OF_THE_VOUCHER_TEST]
    assert [row["step"] for row in h_and_m] == [
        step for step in STEPS if step != STEP_OF_THE_VOUCHER_TEST
    ]
    assert int(voucher_test[0]["test_order"]) == PLACE_OF_THE_VOUCHER_TEST
    for row in (*h_and_m, *voucher_test):
        assert tuple(row) == COLUMNS


def passed_by_the_check_of_its_step(h_and_m: Tables, voucher_test: Tables) -> dict[str, bool]:
    """Whether each test passed, asked of the check of its step and of nothing else."""
    return {
        "1.3": markdown_check.verdict(markdown_check.pass_lines(h_and_m)),
        "2.2": model_page.verdict(h_and_m),
        "2.3": replay_page.holds_up(h_and_m),
        "2B.1": customer_groups.the_check(h_and_m).holds,
        "2B.2": customer_moves.the_check(h_and_m).holds,
        "3.1": voucher_readout.the_check(voucher_test).verdict == voucher_readout.RAISED,
        "3.3": discount_score.the_check(h_and_m).passes,
        "4.1": simple_lists.the_check(h_and_m).holds,
        "4.2": ranked_lists.the_check(h_and_m).holds,
        "4.3": judged_lists.the_check(h_and_m).holds,
    }


def test_every_outcome_is_the_verdict_of_the_check_of_its_step(saved, today):
    h_and_m, voucher_test, _ = saved
    by_its_step = passed_by_the_check_of_its_step(h_and_m, voucher_test)
    assert set(by_its_step) == set(STEPS)
    assert {row.step: row.outcome != FAILED for row in today} == by_its_step
    for row in today:
        assert (row.conditions_that_hold == row.conditions) == by_its_step[row.step]


# The sentence with which the page of each step gives its verdict: first the one of a test
# that passed, then every sentence that the page has for a test that did not.
VERDICTS_OF_THE_PAGES = {
    "2.2": (
        project_tests.THE_MODEL_BEATS_THE_RULE,
        (project_tests.THE_MODEL_DOES_NOT_BEAT_THE_RULE,),
    ),
    "2.3": (replay_page.HOLDS_UP, (replay_page.DID_NOT_HOLD_UP,)),
    "2B.1": (
        customer_groups.THE_GROUPS_TELL_APART,
        (customer_groups.THE_GROUPS_DO_NOT_TELL_APART,),
    ),
    "2B.2": (customer_moves.THE_ORDER_LASTS, (customer_moves.THE_ORDER_DOES_NOT_LAST,)),
    "3.1": (
        voucher_readout.RAISED,
        (
            voucher_readout.LOWERED,
            voucher_readout.NO_EFFECT,
            voucher_readout.NOT_ALIKE,
            voucher_readout.CANNOT_SAY,
        ),
    ),
    "3.3": (discount_score.PASSES, (discount_score.DOES_NOT_PASS,)),
    "4.1": (simple_lists.BUY_AGAIN_FINDS_MORE, (simple_lists.BUY_AGAIN_DOES_NOT_FIND_MORE,)),
    "4.3": (judged_lists.HOLDS_UP, (judged_lists.DOES_NOT_HOLD_UP,)),
}


def test_every_verdict_stands_on_the_page_of_its_step(today):
    """The words of a verdict are the words of the page of the step, in bold there."""
    for row in today:
        page = text_of(f"docs/{row.page}")
        if row.step == "1.3":
            # The page of the markdown check answers the question of its title with one
            # word, and the table writes that word out as a sentence.
            assert "# Can a markdown be read from the prices?" in page
            word = "No" if row.outcome == FAILED else "Yes"
            assert f"**{word}.**" in page and row.verdict.startswith(f"{word}: ")
            continue
        assert f"**{row.verdict}" in page, row.step
        if row.step in VERDICTS_OF_THE_PAGES:
            passes, does_not = VERDICTS_OF_THE_PAGES[row.step]
            assert row.verdict == passes if row.outcome != FAILED else row.verdict in does_not
            # The page gives one verdict, and not the other one as well.
            others = [passes, *does_not]
            others.remove(row.verdict)
            assert not [other for other in others if f"**{other}" in page], row.step
    # Step 4.2 names the list to beat in its verdict, so its sentence is made of two parts.
    first_look = by_step(today)["4.2"]
    assert first_look.verdict == ranked_lists.finds_more(BUY_AGAIN)
    assert f"**{ranked_lists.does_not_find_more(BUY_AGAIN)}" not in text_of(
        f"docs/{first_look.page}"
    )


def test_today_seven_tests_passed_one_with_a_caution_and_two_failed(today):
    """What the pages typed by hand say about the table, held in place."""
    assert {row.step: row.outcome for row in today} == {
        "1.3": FAILED,
        "2.2": PASSED,
        "2.3": PASSED,
        "2B.1": PASSED,
        "2B.2": PASSED,
        "3.1": PASSED_WITH_A_CAUTION,
        "3.3": FAILED,
        "4.1": PASSED,
        "4.2": PASSED,
        "4.3": PASSED,
    }
    assert {row.step: (row.conditions_that_hold, row.conditions) for row in today} == {
        "1.3": (2, 4),
        "2.2": (2, 2),
        "2.3": (2, 2),
        "2B.1": (1, 1),
        "2B.2": (2, 2),
        "3.1": (2, 2),
        "3.3": (1, 2),
        "4.1": (2, 2),
        "4.2": (2, 2),
        "4.3": (2, 2),
    }
    assert project_tests_page.counted(today) == (
        "Seven tests passed, one passed with a caution and two failed."
    )
    # Only the voucher test carries a caution, and no other row has a word in that column.
    assert [row.step for row in today if row.caution] == [STEP_OF_THE_VOUCHER_TEST]


def test_every_figure_of_a_row_stands_on_the_page_of_its_step(saved, today):
    """A row brings no figure of its own: each percentage is one that the page shows."""
    found = 0
    for row in today:
        page = text_of(f"docs/{row.page}")
        figures = re.findall(r"\d+(?:\.\d+)?%", row.result)
        if row.step == STEP_OF_THE_VOUCHER_TEST:
            # The difference and its range are in percentage points, and the largest
            # difference of a fact is a plain number.
            figures += re.findall(r"\b\d\.\d{2,3}\b(?!%)", row.result)
            assert len(figures) == 6
        for figure in figures:
            assert figure in page, f"step {row.step}: {figure} is not on {row.page}"
        found += len(figures)
        # "12 of the 12 weeks": the numbers of weeks stand on the page as well.
        for weeks in re.findall(r"\d+ of the \d+ weeks", row.result):
            assert weeks in page, (row.step, weeks)
            found += 1
    assert found >= 30
    # The page of the markdown check counts its pass lines in words, and its table says
    # for each line whether it holds.
    markdown = by_step(today)["1.3"]
    page = text_of(f"docs/{markdown.page}")
    assert markdown.result.startswith("2 of the 4 pass lines hold.")
    assert "Two of the four pass lines hold" in page
    for line in markdown_check.pass_lines(saved[0]):
        assert (f'"{line.name}"' in markdown.result) == (not line.holds)
        assert f'"{line.name}"' in markdown.what_had_to_hold
        assert re.search(
            rf"\| {line.number} \| {re.escape(line.name)} \| [^|]+ \| [^|]+ \| "
            rf"{'Yes' if line.holds else 'No'} \|",
            page,
        ), line.name


def test_no_row_holds_a_count_of_customers(today):
    """The sentences hold shares and numbers of weeks. No count of people is in them."""
    years = {"2019", "2020", "2022"}
    for row in today:
        for name in ("test", "judged_on", "what_had_to_hold", "result", "verdict", "caution"):
            text = getattr(row, name)
            # No number with a comma for the thousands, and no whole number from 1,000 on
            # that is not a year.
            assert not re.search(r"\d,\d{3}", text), (row.step, name)
            large = [n for n in re.findall(r"\b\d{4,}\b", text) if n not in years]
            assert large == [], (row.step, name, large)
            # No number stands in front of customers or buyers.
            assert not re.search(r"\d+ (?:customers|buyers|customer-weeks)", text), (row.step, name)
            assert NOT_SHOWN not in text, "today every figure of a row is shown"


def test_every_cell_is_one_line_of_plain_characters():
    """The files go into a warehouse and from there onto a dashboard, so a cell holds
    nothing that a program on the way could read as something else."""
    for path in (SEED_OF_H_AND_M, SEED_OF_THE_VOUCHER_TEST):
        text = (ROOT / path).read_text(encoding="utf-8")
        assert text.isascii() and text.endswith("\n") and "\r" not in text
        for row in rows_of(text):
            for name, cell in row.items():
                assert "\n" not in cell and cell == " ".join(cell.split()), (path, name)
                # Not a day in the form that a warehouse turns into a date by itself, no
                # sign that starts a formula in a spreadsheet, and no bar, which would
                # break a table of a page.
                assert not re.search(r"\d{4}-\d{2}-\d{2}", cell), (path, name)
                assert not cell.startswith(("=", "+", "-", "@")), (path, name)
                assert "|" not in cell, (path, name)
                assert cell or name == "caution", (path, name)
                # dbt reads the word "null" in a cell as an empty cell.
                assert cell.lower() != "null", (path, name)


# ----------------------------------------------------------------------------------------
# 2. A row follows the check of its step: a result is changed on purpose
# ----------------------------------------------------------------------------------------


def one_row(tables: Tables, step: str) -> ProjectTest:
    """The row of one test on H&M's data, from tables that a test has changed."""
    return by_step(project_tests.tests_on_h_and_m(tables))[step]


def test_a_markdown_check_that_says_yes_passes(h_and_m, monkeypatch):
    lines = markdown_check.pass_lines(h_and_m)
    assert [line.holds for line in lines] == [True, True, False, False]
    monkeypatch.setattr(
        markdown_check, "pass_lines", lambda tables: [replace(line, holds=True) for line in lines]
    )
    row = one_row(h_and_m, "1.3")
    assert (row.outcome, row.conditions_that_hold, row.conditions) == (PASSED, 4, 4)
    assert row.verdict == project_tests.A_MARKDOWN_CAN_BE_READ
    assert row.result == "4 of the 4 pass lines hold."
    # And with one line that does not hold, the row names that line.
    monkeypatch.setattr(
        markdown_check,
        "pass_lines",
        lambda tables: [replace(line, holds=line.number != 2) for line in lines],
    )
    row = one_row(h_and_m, "1.3")
    assert (row.outcome, row.conditions_that_hold) == (FAILED, 3)
    assert row.result == '3 of the 4 pass lines hold. Not held: "The same in three ways".'
    assert row.verdict == project_tests.A_MARKDOWN_CANNOT_BE_READ


@pytest.mark.parametrize(
    ("step", "table", "verdict"),
    [
        ("2.2", "propensity_lift_weekly", project_tests.THE_MODEL_DOES_NOT_BEAT_THE_RULE),
        ("2.3", "replay_weekly", replay_page.DID_NOT_HOLD_UP),
    ],
)
def test_a_model_that_finds_fewer_buyers_than_the_rule_fails(h_and_m, step, table, verdict):
    model, rule = (
        "top_tenth_customers_who_bought_model",
        "top_tenth_customers_who_bought_most_often",
    )
    before = one_row(h_and_m, step)
    assert (before.outcome, before.conditions_that_hold) == (PASSED, 2)
    weeks = sorted(h_and_m[table], key=lambda week: week["week_start"])
    # Behind the rule in three of the twelve weeks: still ahead over all weeks together,
    # but in nine weeks only, and ten were asked for.
    for week in weeks[:3]:
        week[model] = week[rule] - 1
    row = one_row(h_and_m, step)
    assert (row.outcome, row.conditions_that_hold, row.conditions) == (FAILED, 1, 2)
    assert row.verdict == verdict and "ahead in 9 of the 12 weeks" in row.result
    # Behind the rule in every week: neither condition holds.
    for week in weeks:
        week[model] = week[rule] - 1
    row = one_row(h_and_m, step)
    assert (row.outcome, row.conditions_that_hold) == (FAILED, 0)
    assert row.verdict == verdict and "ahead in 0 of the 12 weeks" in row.result


def test_groups_that_are_out_of_order_fail(h_and_m):
    rows = customer_groups.group_rows(h_and_m)
    share = "share_who_bought_afterwards"
    rows[REGULAR][share], rows[OCCASIONAL][share] = rows[OCCASIONAL][share], rows[REGULAR][share]
    row = one_row(h_and_m, "2B.1")
    assert (row.outcome, row.conditions_that_hold, row.conditions) == (FAILED, 0, 1)
    assert row.verdict == customer_groups.THE_GROUPS_DO_NOT_TELL_APART
    assert "Regular 31.0%, Occasional 66.7%" in row.result
    # A share that the table does not show breaks the order as well, and the row says so
    # without working the share out.
    rows[OCCASIONAL][share] = None
    row = one_row(h_and_m, "2B.1")
    assert row.outcome == FAILED and f"Occasional {NOT_SHOWN}" in row.result


def test_an_order_that_does_not_last_a_year_fails(h_and_m):
    moves = {(row["earlier_group"], row["later_group"]): row for row in h_and_m["customer_moves"]}
    share = "share_of_the_earlier_group"
    # More of the Frequent customers than of the Regular ones would be Gone a year later.
    moves[FREQUENT, GONE][share] = moves[REGULAR, GONE][share] + 0.01
    row = one_row(h_and_m, "2B.2")
    assert (row.outcome, row.conditions_that_hold, row.conditions) == (FAILED, 1, 2)
    assert row.verdict == customer_moves.THE_ORDER_DOES_NOT_LAST
    # And fewer of them would be Frequent a year later than of the Regular ones.
    moves[FREQUENT, FREQUENT][share] = moves[REGULAR, FREQUENT][share] - 0.01
    row = one_row(h_and_m, "2B.2")
    assert (row.outcome, row.conditions_that_hold) == (FAILED, 0)


def test_a_discount_score_that_holds_both_lines_passes(h_and_m):
    before = one_row(h_and_m, "3.3")
    assert (before.outcome, before.conditions_that_hold) == (FAILED, 1)
    weeks = h_and_m["discount_score_weekly"]
    for week in weeks:
        # Every piece of the customers with a yes was reduced, and none of the others.
        week["yes_reduced_pieces"], week["no_reduced_pieces"] = week["yes_pieces"], 0
    row = one_row(h_and_m, "3.3")
    assert (row.outcome, row.conditions_that_hold, row.conditions) == (PASSED, 2, 2)
    assert row.verdict == discount_score.PASSES
    assert row.result == (
        '"Bought anyway" holds in 12 of the 12 weeks. '
        '"Reduced share later" holds in 12 of the 12 weeks.'
    )
    # A week in which a needed count is not shown cannot be judged and does not count.
    for week in weeks[:3]:
        week["yes_customers_who_bought"] = None
    row = one_row(h_and_m, "3.3")
    assert (row.outcome, row.conditions_that_hold) == (FAILED, 1)
    assert row.verdict == discount_score.DOES_NOT_PASS
    assert (
        '"Bought anyway" holds in 9 of the 12 weeks. 3 of the weeks could not be judged, '
        "because a count is not shown."
    ) in row.result


def test_a_buy_again_list_that_is_not_ahead_fails(h_and_m):
    rows = simple_lists.list_rows(h_and_m)
    # Ahead over all weeks together, but in too few single weeks.
    rows[BUY_AGAIN]["weeks_ahead"] = simple_lists.WEEKS_TO_BE_AHEAD - 1
    row = one_row(h_and_m, "4.1")
    assert (row.outcome, row.conditions_that_hold, row.conditions) == (FAILED, 1, 2)
    assert row.verdict == simple_lists.BUY_AGAIN_DOES_NOT_FIND_MORE
    assert '"Buy again" was ahead in 33 of the 40 weeks.' in row.result
    # And with fewer buyers with a hit than the best-seller list.
    rows[BUY_AGAIN]["customer_weeks_with_a_hit"] = rows[BEST_SELLERS]["customer_weeks_with_a_hit"]
    row = one_row(h_and_m, "4.1")
    assert (row.outcome, row.conditions_that_hold) == (FAILED, 0)


@pytest.mark.parametrize(
    ("step", "table", "module"),
    [("4.2", "ranked_lists", ranked_lists), ("4.3", "judged_lists", judged_lists)],
)
def test_a_ranked_list_that_is_not_ahead_fails(h_and_m, step, table, module):
    rows = {str(row["list_name"]): row for row in h_and_m[table]}
    ranked = rows[ranked_lists.RANKED_LIST]
    before = one_row(h_and_m, step)
    assert (before.outcome, before.conditions_that_hold) == (PASSED, 2)
    assert 'their "Buy again" list, which is the list to beat' in before.what_had_to_hold
    ranked["weeks_ahead_of_the_list_to_beat"] = module.WEEKS_TO_WIN - 1
    row = one_row(h_and_m, step)
    assert (row.outcome, row.conditions_that_hold, row.conditions) == (FAILED, 1, 2)
    assert row.verdict != before.verdict and "ahead in 9 of the 12 weeks" in row.result
    ranked["customer_weeks_with_a_hit"] = rows[BUY_AGAIN]["customer_weeks_with_a_hit"]
    row = one_row(h_and_m, step)
    assert (row.outcome, row.conditions_that_hold) == (FAILED, 0)
    # A count that the table does not show is not worked out: the row says "not shown".
    ranked["customer_weeks_with_a_hit"] = None
    row = one_row(h_and_m, step)
    assert row.outcome == FAILED and row.result.startswith(f"{NOT_SHOWN} of the buyers")


def test_the_row_names_the_list_to_beat_that_the_table_names(h_and_m):
    rows = {str(row["list_name"]): row for row in h_and_m["ranked_lists"]}
    rows[BUY_AGAIN]["is_the_list_to_beat"] = False
    rows[BEST_SELLERS]["is_the_list_to_beat"] = True
    row = one_row(h_and_m, "4.2")
    assert "than of the best-seller list, which is the list to beat" in row.what_had_to_hold
    assert "and 4.8% one of the best-seller list" in row.result
    assert row.verdict == ranked_lists.finds_more(BEST_SELLERS)


def the_voucher_row(tables: Tables) -> ProjectTest:
    (row,) = project_tests.test_on_the_voucher_shop(tables)
    return row


def a_compared_fact(tables: Tables) -> Row:
    """The first fact of the balance that has a difference, in the order of the file."""
    rows = sorted(tables["discount_balance"], key=lambda row: row["fact_order"])
    return next(row for row in rows if row["standardised_difference"] is not None)


def test_the_voucher_test_follows_its_read_out(voucher_test):
    before = the_voucher_row(voucher_test)
    assert (before.outcome, before.conditions_that_hold) == (PASSED_WITH_A_CAUTION, 2)
    assert before.verdict == voucher_readout.RAISED
    assert before.caution.startswith("Three of the 82 compared facts differ between")
    # Without a fact that lies far from zero there is no caution, and the pass is a plain one.
    far = {name for name, _, _ in voucher_page.far_from_zero(voucher_test)}
    assert len(far) == 3
    plain = copy.deepcopy(voucher_test)
    for fact in plain["discount_balance"]:
        if fact["fact"] in far:
            fact["difference_in_standard_errors"] = 0.5
    row = the_voucher_row(plain)
    assert (row.outcome, row.caution, row.verdict) == (PASSED, "", voucher_readout.RAISED)
    # With one such fact the caution speaks of one fact.
    one = copy.deepcopy(plain)
    a_compared_fact(one)["difference_in_standard_errors"] = 9.0
    row = the_voucher_row(one)
    assert row.outcome == PASSED_WITH_A_CAUTION
    assert row.caution.startswith("One of the 82 compared facts differs between")


@pytest.mark.parametrize(
    ("lowest", "highest", "verdict"),
    [
        (-0.001, 0.005, voucher_readout.NO_EFFECT),
        (-0.005, -0.002, voucher_readout.LOWERED),
    ],
)
def test_a_range_that_does_not_lie_above_zero_fails(voucher_test, lowest, highest, verdict):
    (effect,) = [row for row in voucher_test["discount_effect"] if row["part_order"] == 1]
    effect["difference_lowest"], effect["difference_highest"] = lowest, highest
    row = the_voucher_row(voucher_test)
    # The two groups still count as alike, so one of the two conditions holds. A test that
    # failed carries no caution: its page has everything.
    assert (row.outcome, row.conditions_that_hold, row.conditions) == (FAILED, 1, 2)
    assert (row.verdict, row.caution) == (verdict, "")


def test_groups_that_are_not_alike_fail_before_the_effect_is_looked_at(voucher_test):
    a_compared_fact(voucher_test)["standardised_difference"] = 0.2
    row = the_voucher_row(voucher_test)
    assert (row.outcome, row.conditions_that_hold) == (FAILED, 0)
    assert (row.verdict, row.caution) == (voucher_readout.NOT_ALIKE, "")
    assert "The largest standardised difference of a fact is 0.200." in row.result


def test_a_read_out_without_its_figures_fails_and_says_so(voucher_test):
    (effect,) = [row for row in voucher_test["discount_effect"] if row["part_order"] == 1]
    for name in ("share_with_voucher", "share_without_voucher", "difference"):
        effect[name] = None
    effect["difference_lowest"] = effect["difference_highest"] = None
    row = the_voucher_row(voucher_test)
    assert (row.outcome, row.verdict) == (FAILED, voucher_readout.CANNOT_SAY)
    assert row.result == "The tables do not show the figures that the read-out needs."


def a_row(**changes: object) -> ProjectTest:
    """A made-up row that fits together, with some of its values changed."""
    values: dict[str, object] = {
        "test_order": 2,
        "step": "2.2",
        "part": project_tests.WHO_IS_LIKELY_TO_BUY,
        "test": "A made-up test",
        "judged_on": "Made-up weeks",
        "what_had_to_hold": "Something made up had to hold.",
        "result": "It held.",
        "conditions": 2,
        "conditions_that_hold": 2,
        "outcome": PASSED,
        "verdict": "A made-up verdict",
        "caution": "",
        "page": "made_up.md",
    }
    return ProjectTest(**{**values, **changes})


@pytest.mark.parametrize(
    "changes",
    [
        # A step at the place of another one, and a step that the project does not have.
        {"test_order": 3},
        {"step": "9.9"},
        {"part": "A part that the project does not have"},
        {"outcome": "passed, more or less"},
        # More conditions hold than there are, or there is none.
        {"conditions_that_hold": 3},
        {"conditions": 0, "conditions_that_hold": 0},
        # The outcome does not follow from the conditions.
        {"conditions_that_hold": 1},
        {"outcome": FAILED},
        # A caution without its outcome, and the outcome without a caution.
        {"caution": "A made-up caution."},
        {"outcome": PASSED_WITH_A_CAUTION},
        # A cell that is empty, or that runs over two lines.
        {"result": ""},
        {"verdict": "Two\nlines"},
        {"test": " A name with a space in front"},
    ],
)
def test_a_row_that_does_not_fit_is_refused(changes):
    assert a_row().outcome == PASSED
    with pytest.raises(ProjectTestsError):
        a_row(**changes)


def test_the_two_tables_together_have_to_hold_every_test_once(today):
    assert in_their_order(today[:5], today[5:]) == today
    with pytest.raises(ProjectTestsError):
        in_their_order(today[:5], today[6:])
    with pytest.raises(ProjectTestsError):
        in_their_order(today, today[:1])


# ----------------------------------------------------------------------------------------
# The page, for every outcome
# ----------------------------------------------------------------------------------------


def with_outcomes(today: list[ProjectTest], outcomes: dict[str, str]) -> list[ProjectTest]:
    """Today's rows with other outcomes for some steps, each made to fit together."""
    changed = []
    for row in today:
        outcome = outcomes.get(row.step, row.outcome)
        changed.append(
            replace(
                row,
                outcome=outcome,
                conditions_that_hold=row.conditions - (1 if outcome == FAILED else 0),
                caution="A made-up caution." if outcome == PASSED_WITH_A_CAUTION else "",
            )
        )
    return changed


def test_the_page_counts_the_tests_for_every_outcome(today):
    counted = project_tests_page.counted
    everything = dict.fromkeys(STEPS, PASSED)
    assert counted(with_outcomes(today, everything)) == "All ten tests passed."
    assert counted(with_outcomes(today, {**everything, "3.1": PASSED_WITH_A_CAUTION})) == (
        "All ten tests passed, one of them with a caution."
    )
    assert counted(with_outcomes(today, dict.fromkeys(STEPS, FAILED))) == "All ten tests failed."
    assert counted(with_outcomes(today, {**everything, "4.3": FAILED})) == (
        "Nine tests passed and one failed."
    )
    assert counted(with_outcomes(today, {**dict.fromkeys(STEPS, FAILED), "2.2": PASSED})) == (
        "One test passed and nine failed."
    )
    one_caution = {**dict.fromkeys(STEPS, FAILED), "3.1": PASSED_WITH_A_CAUTION}
    assert counted(with_outcomes(today, one_caution)) == (
        "One passed with a caution and nine failed."
    )


def test_the_page_is_written_for_every_outcome(today):
    render = project_tests_page.render
    # Nothing failed: the page says so, and says what that does not prove.
    page = " ".join(render(with_outcomes(today, dict.fromkeys(STEPS, PASSED)), "1").split())
    assert "**No test failed.**" in page and "**Failed: " not in page
    assert "**Passed with a caution: " not in page and "**The caution:**" not in page
    assert "| **failed** |" not in page
    # Everything failed: one line for each test at the top, and no caution anywhere.
    page = " ".join(render(with_outcomes(today, dict.fromkeys(STEPS, FAILED)), "1").split())
    assert page.count("**Failed: test ") == NUMBER_OF_TESTS and "**No test failed.**" not in page
    assert page.count("| **failed** |") == NUMBER_OF_TESTS
    assert (
        "One of the two conditions holds." in page and "Three of the four conditions hold." in page
    )
    assert "The one condition does not hold." in page
    # Two cautions: each has its line at the top and its line with the test.
    two = {"2.3": PASSED_WITH_A_CAUTION, "3.1": PASSED_WITH_A_CAUTION}
    page = " ".join(render(with_outcomes(today, two), "1").split())
    assert page.count("**Passed with a caution: test ") == 2
    assert page.count("**The caution:** A made-up caution.") == 2
    assert page.count("And the caution that goes with it: a made-up caution.") == 2


def test_the_page_as_it_is_today(today):
    page = text_of("docs/project_tests.md")
    assert "**The project put ten questions to a test.** Seven tests passed, one passed" in page
    assert "## The ten tests" in page
    # Every test has its row in the table, its heading and a link to the page of its step.
    for row in today:
        assert f"### {row.test_order}. {row.test} (step {row.step})" in page
        assert (
            f"| {row.test_order} | {row.step} | {row.part} | {row.test} | **{row.outcome}**" in page
        )
        assert page.count(f"[{row.page}]({row.page})") >= 2
        assert (ROOT / "docs" / row.page).is_file()
        assert row.what_had_to_hold in page and row.result in page and row.verdict in page
    # The two that failed and the one with a caution stand at the top.
    assert "**Failed: test 1, can a markdown be read from the prices (step 1.3).**" in page
    assert "**Failed: test 7, the discount score for H&M's customers (step 3.3).**" in page
    assert "**Passed with a caution: test 6, the voucher test of another shop (step 3.1).**" in page
    # What has to be said wherever the discount score is shown, in the words of the table.
    assert (
        '"Bought anyway" holds in 12 of the 12 weeks. "Reduced share later" holds in 8 of' in page
    )
    # What the page is not.
    assert "**This page brings no result of its own.**" in page
    assert "**The final list has no row.**" in page
    assert "**A pass is the pass of a rule, and no proof that something works in a shop.**" in page
    assert "The project sends nothing to anybody." in page
    assert "H&M has no part in it" in page
    assert "published with the paper DESCN (KDD 2022)" in page
    # The columns of the two tables, each with what it holds.
    assert tuple(project_tests_page.WHAT_A_COLUMN_HOLDS) == COLUMNS
    for name in COLUMNS:
        assert f"| `{name}` | " in page


def test_the_page_is_not_written_from_rows_that_are_not_whole(today):
    render = project_tests_page.render
    assert render(today, "1")
    with pytest.raises(FindingsError):
        render(today[1:], "1")
    with pytest.raises(FindingsError):
        render([*today[1:], today[0]], "1")
    with pytest.raises(FindingsError):
        render([replace(today[0], page=today[1].page), *today[1:]], "1")


# ----------------------------------------------------------------------------------------
# 3. dbt loads the two files as they are, and its checks notice a table that does not fit
# ----------------------------------------------------------------------------------------

THE_TWO_FILES = "resource_type:seed"


def settings_of_dbt() -> dict:
    return yaml.safe_load((DBT_PROJECT / "dbt_project.yml").read_text(encoding="utf-8"))


def described_by_dbt() -> dict[str, dict]:
    """What dbt/seeds/seeds.yml says about the two tables, by the name of the table."""
    described = yaml.safe_load((DBT_PROJECT / "seeds" / "seeds.yml").read_text(encoding="utf-8"))
    return {table["name"]: table for table in described["seeds"]}


def short_checks(column: dict) -> dict[str, dict]:
    """The short checks of a column by their kind, each with its settings."""
    found = {}
    for check in column.get("data_tests", []):
        if isinstance(check, str):
            found[check] = {}
        else:
            ((kind, settings),) = check.items()
            found[kind] = settings["arguments"]
    return found


def test_dbt_describes_every_column_and_names_its_kind():
    described = described_by_dbt()
    assert set(described) == {TABLE_OF_H_AND_M, TABLE_OF_THE_VOUCHER_TEST}
    # The two files are the only ones that dbt loads as they are.
    assert sorted(path.name for path in (DBT_PROJECT / "seeds").glob("*.csv")) == sorted(
        [SEED_OF_H_AND_M.name, SEED_OF_THE_VOUCHER_TEST.name]
    )
    for table in described.values():
        columns = {column["name"]: column for column in table["columns"]}
        assert tuple(columns) == COLUMNS
        assert all(column["description"].strip() for column in columns.values())
        assert table["description"].strip()
        # Every cell but a caution has to be filled, and no test stands in a table twice.
        for name, column in columns.items():
            assert ("not_null" in short_checks(column)) == (name != "caution"), name
        for name in ("test_order", "step", "page"):
            assert "unique" in short_checks(columns[name])
        assert short_checks(columns["outcome"])["accepted_values"]["values"] == list(OUTCOMES)
        assert short_checks(columns["part"])["accepted_values"]["values"] == list(PARTS)
    # dbt is told the kind of value of every column, and guesses none.
    settings = settings_of_dbt()
    kinds = settings["seeds"]["retail"]["+column_types"]
    whole_numbers = {"test_order", "conditions", "conditions_that_hold"}
    assert kinds == {name: "int64" if name in whole_numbers else "string" for name in COLUMNS}
    assert settings["seeds"]["retail"]["+schema"] == "reporting"
    assert settings["seed-paths"] == ["seeds"]


def test_dbt_and_the_code_count_the_tests_alike():
    variables = settings_of_dbt()["vars"]
    assert variables["project_tests"] == NUMBER_OF_TESTS == len(STEPS) == 10
    assert variables["place_of_the_voucher_test"] == PLACE_OF_THE_VOUCHER_TEST == 6


def checks_among(statuses: dict[str, str]) -> dict[str, str]:
    """The checks among everything that dbt ran, each with how it ended.

    dbt also reports the two tables themselves, and the line that it prints at the end of
    every run (the hook "on-run-end").
    """
    return {
        name: status
        for name, status in statuses.items()
        if name not in described_by_dbt() and not name.startswith("retail-on-run-end")
    }


@pytest.fixture(scope="module")
def loaded(tmp_path_factory) -> tuple[Path, Path, dict[str, str], dict[str, str]]:
    """A test bench into which dbt has loaded the two files, and nothing else.

    With the bench come the folder that dbt worked in, how every table and check ended, and
    the query of every check as dbt wrote it out for this bench.
    """
    work = tmp_path_factory.mktemp("project_tests")
    database = work / "bench.duckdb"
    statuses = run_dbt("build", database, work, select=THE_TWO_FILES)
    results = json.loads((work / "target" / "run_results.json").read_text(encoding="utf-8"))
    queries = {
        result["unique_id"].split(".")[2]: result["compiled_code"]
        for result in results["results"]
        if result["unique_id"].startswith("test.")
    }
    return database, work, statuses, queries


def test_dbt_loads_the_two_files_and_every_check_passes(loaded):
    _, _, statuses, queries = loaded
    assert statuses[TABLE_OF_H_AND_M] == statuses[TABLE_OF_THE_VOUCHER_TEST] == "success"
    checks = checks_among(statuses)
    assert set(checks.values()) == {"pass"}
    assert set(queries) == set(checks)
    # 17 short checks on each table, and one longer check on each.
    assert len(checks) == 36
    assert {"project_tests_fit_together", "project_tests_voucher_fit_together"} <= set(checks)


def test_the_tables_hold_exactly_what_the_files_hold(loaded):
    database, _, _, _ = loaded
    whole_numbers = ("test_order", "conditions", "conditions_that_hold")
    with duckdb.connect(str(database), read_only=True) as bench:
        for path in (SEED_OF_H_AND_M, SEED_OF_THE_VOUCHER_TEST):
            in_the_file = [
                tuple(
                    int(cell) if name in whole_numbers else (cell or None)
                    for name, cell in row.items()
                )
                for row in rows_of((ROOT / path).read_text(encoding="utf-8"))
            ]
            in_the_table = bench.execute(
                f"select {', '.join(COLUMNS)} from reporting.{path.stem} order by test_order"
            ).fetchall()
            assert in_the_table == in_the_file
            kinds = dict(
                bench.execute(
                    "select column_name, data_type from information_schema.columns "
                    f"where table_schema = 'reporting' and table_name = '{path.stem}'"
                ).fetchall()
            )
            assert kinds == {
                name: "BIGINT" if name in whole_numbers else "VARCHAR" for name in COLUMNS
            }
        # The step "3.1" stayed a text and did not become a number, and the cautions that
        # are empty in the file are empty in the table.
        assert bench.execute(
            f"select step, caution is null from reporting.{TABLE_OF_THE_VOUCHER_TEST}"
        ).fetchall() == [("3.1", False)]
        assert bench.execute(
            f"select count(*), count(caution) from reporting.{TABLE_OF_H_AND_M}"
        ).fetchone() == (NUMBER_OF_TESTS - 1, 0)


# One fault for each rule of the two longer checks, and for the short check on the outcome.
# Each line breaks one rule in the tables that dbt loaded, and names the check that has to
# notice it.
FAULTS_IN_THE_TABLES = {
    "a test is missing": (
        f"delete from reporting.{TABLE_OF_H_AND_M} where test_order = 10",
        "project_tests_fit_together",
    ),
    "a test stands at the place of the voucher test": (
        f"update reporting.{TABLE_OF_H_AND_M} set test_order = 6 where test_order = 7",
        "project_tests_fit_together",
    ),
    "more conditions hold than there are": (
        f"update reporting.{TABLE_OF_H_AND_M} set conditions_that_hold = 3 where test_order = 2",
        "project_tests_fit_together",
    ),
    "a test without a condition": (
        f"update reporting.{TABLE_OF_H_AND_M} set conditions = 0, conditions_that_hold = 0 "
        "where test_order = 4",
        "project_tests_fit_together",
    ),
    "passed although a condition does not hold": (
        f"update reporting.{TABLE_OF_H_AND_M} set outcome = 'passed' where test_order = 1",
        "project_tests_fit_together",
    ),
    "failed although every condition holds": (
        f"update reporting.{TABLE_OF_H_AND_M} set outcome = 'failed' where test_order = 3",
        "project_tests_fit_together",
    ),
    "a caution next to a plain pass": (
        f"update reporting.{TABLE_OF_H_AND_M} set caution = 'Made up.' where test_order = 2",
        "project_tests_fit_together",
    ),
    "a pass with a caution that has no caution": (
        f"update reporting.{TABLE_OF_H_AND_M} set outcome = 'passed with a caution' "
        "where test_order = 2",
        "project_tests_fit_together",
    ),
    "an outcome that the table does not know": (
        f"update reporting.{TABLE_OF_H_AND_M} set outcome = 'passed, more or less' "
        "where test_order = 2",
        "accepted_values_project_tests_outcome__passed__failed__passed_with_a_caution",
    ),
    "the voucher test is missing": (
        f"delete from reporting.{TABLE_OF_THE_VOUCHER_TEST}",
        "project_tests_voucher_fit_together",
    ),
    "a second row next to the voucher test": (
        f"insert into reporting.{TABLE_OF_THE_VOUCHER_TEST} "
        f"select * replace (7 as test_order, '3.3' as step, 'x.md' as page) "
        f"from reporting.{TABLE_OF_THE_VOUCHER_TEST}",
        "project_tests_voucher_fit_together",
    ),
    "the voucher test lost its caution": (
        f"update reporting.{TABLE_OF_THE_VOUCHER_TEST} set caution = null",
        "project_tests_voucher_fit_together",
    ),
}


def checks_on(table: str, queries: dict[str, str]) -> list[str]:
    """The names of the checks whose query reads one of the two tables."""
    return [name for name, query in queries.items() if f'"reporting"."{table}"' in query]


@pytest.mark.parametrize("fault", FAULTS_IN_THE_TABLES)
def test_a_check_notices_a_table_that_does_not_fit(loaded, tmp_path, fault):
    """Each rule of the two longer checks is broken by itself, and the check has to notice.

    A check of dbt is a query, and it fails when that query returns a row. This test runs
    the queries itself, as dbt wrote them out for the bench, which takes a moment where
    twelve runs of dbt would take minutes. tests/test_clean_tables.py lets dbt itself
    report a table that does not fit, once for each of the two longer checks.
    """
    database, _, before, queries = loaded
    change, check = FAULTS_IN_THE_TABLES[fault]
    assert before[check] == "pass"
    # The copy keeps the name of the file, because the queries name the bench by it.
    broken = tmp_path / database.name
    shutil.copy(database, broken)
    with duckdb.connect(str(broken)) as bench:
        assert bench.execute(queries[check]).fetchall() == []
        bench.execute(change)
        assert bench.execute(queries[check]).fetchall() != [], fault
        # A fault in one of the two tables is none in the other: its checks still pass.
        other = (
            TABLE_OF_H_AND_M
            if f"reporting.{TABLE_OF_THE_VOUCHER_TEST}" in change
            else TABLE_OF_THE_VOUCHER_TEST
        )
        untouched = checks_on(other, queries)
        assert len(untouched) == 18 and check not in untouched
        for name in untouched:
            assert bench.execute(queries[name]).fetchall() == [], (fault, name)


def test_no_table_and_no_check_reads_both_tables(loaded):
    """The voucher test is another company's data. Its row is in a table of its own, and
    nothing that dbt builds or checks reads that table together with the other one."""
    _, work, _, _ = loaded
    plan = json.loads((work / "target" / "manifest.json").read_text(encoding="utf-8"))
    files = {
        name: about for name, about in plan["nodes"].items() if about["resource_type"] == "seed"
    }
    assert sorted(about["name"] for about in files.values()) == sorted(
        [TABLE_OF_H_AND_M, TABLE_OF_THE_VOUCHER_TEST]
    )
    readers = {name: 0 for name in files}
    for name, about in plan["nodes"].items():
        reads = set(about["depends_on"].get("nodes", []))
        read = reads & set(files)
        if not read:
            continue
        # Only a check reads one of the two tables: no table or view is built from them.
        assert about["resource_type"] == "test", name
        assert len(read) == 1, f"{name} reads both tables"
        # And a check on one of them reads nothing else at all.
        assert reads == read, name
        readers[read.pop()] += 1
    assert set(readers.values()) == {18}


def test_the_job_on_github_loads_the_two_files_and_nothing_else():
    file = ROOT / ".github" / "workflows" / "load_project_tests.yml"
    job = yaml.safe_load(file.read_text(encoding="utf-8"))
    assert job["name"] == "Load the table of tests"
    # yaml reads the word "on" as "true".
    assert job[True] == {"workflow_dispatch": None}
    assert job["permissions"] == {"contents": "read"}
    # It writes the dataset that "Build the tables" writes, so one waits for the other.
    assert job["concurrency"] == {"group": "build-tables", "cancel-in-progress": False}
    (steps,) = [the_job["steps"] for the_job in job["jobs"].values()]
    commands = [" ".join(step["run"].split()) for step in steps if "run" in step]
    assert (
        "uv run dbt build --project-dir dbt --profiles-dir dbt --target bigquery "
        f'--select "{THE_TWO_FILES}"'
    ) in commands
    assert sum("dbt " in command for command in commands) == 1
    # Nothing is kept: no artifact and no cache.
    text = file.read_text(encoding="utf-8")
    assert "upload-artifact" not in text and "actions/cache" not in text


def test_the_weeks_of_a_test_are_named_by_their_first_and_their_last_day():
    """A row names its weeks by two days, and refuses a week whose days are no days."""
    weeks = [
        {"week_start": date(2020, 7, 8), "last_day": date(2020, 7, 14)},
        {"week_start": date(2020, 7, 1), "last_day": date(2020, 7, 7)},
    ]
    assert project_tests.from_to(weeks) == "1 Jul 2020 to 14 Jul 2020"
    with pytest.raises(ProjectTestsError):
        project_tests.from_to([{"week_start": "2020-07-01", "last_day": "2020-07-07"}])


# ----------------------------------------------------------------------------------------
# 4. The pages typed by hand
# ----------------------------------------------------------------------------------------

# Where the part of this step starts and ends on the decisions page. Since 30 Dec 2026 the
# part on how the stage is summed up follows it there, and then stage 6: until then the
# part ended where the next heading stood.
THE_STEP_ON_THE_DECISIONS_PAGE = (
    "**Step 5.2: one table with every test of the project and its outcome.**"
)
AFTER_THE_STEP = "**How stage 5 is summed up.**"
# The commit with the rules of the step, GitHub's checks on it, and the run of the job "Load
# the table of tests" that put the two tables into BigQuery.
THE_PUSH = "f48996344371f1601bc75390dd55b1423feb1d7d"
CHECKS_ON_THE_PUSH = "52579713731"
THE_LOAD = "52580122273"
# What the logs of those two runs showed. dbt ends a run with the number of lines that
# passed: what it built, the checks, and one line about the data read.
LINES_OF_THE_LOAD = 39
FIRST_PART_ON_THE_SAMPLE = 398
LAST_PART_ON_THE_SAMPLE = 476
# The same line of the first part before this step, as the page on the raw data has it.
FIRST_PART_BEFORE_THE_STEP = 360
# BigQuery counts at least this much for every query that reads a table.
SMALLEST_QUERY = 10 * 2**20


def test_the_page_on_the_result_tables_says_what_the_two_tables_hold(today, loaded):
    counted = project_tests_page.counted(today)
    result_tables = text_of("docs/result_tables.md")
    part = piece_of(
        result_tables,
        "## The table of the tests",
        "## The tables of the yes or no rule for vouchers",
    )
    assert f"**What the two tables hold.** {counted}" in part
    rows = {TABLE_OF_H_AND_M: NUMBER_OF_TESTS - 1, TABLE_OF_THE_VOUCHER_TEST: 1}
    for name, number in rows.items():
        assert re.search(rf"\| `{name}` \| [^|]+ \| {number} \|", part), name
    assert "(project_tests.md)" in part and "**They are no result tables.**" in part
    assert "the result tables stay 72" in part
    assert "**They are two tables because the voucher test is another company's data**" in part
    # The two that failed and the one with a caution, as the rows say.
    markdown, score = by_step(today)["1.3"], by_step(today)["3.3"]
    assert [row.step for row in today if row.outcome == FAILED] == ["1.3", "3.3"]
    assert (markdown.conditions_that_hold, markdown.conditions) == (2, 4)
    assert (score.conditions_that_hold, score.conditions) == (1, 2)
    assert (
        "The two that failed are the markdown check of step 1.3, where two of the four pass "
        "lines hold, and the discount score of step 3.3, which passed one of its two pass "
        "lines and missed the other. The one with a caution is the voucher test of another "
        "shop."
    ) in part
    # The checks of dbt, counted in dbt's own list of everything it builds and checks. The
    # page gives the number of all checks as it stood when step 5.2 was built. Step 3.2 has
    # added 82 since, and its own part of the page says so.
    _, work, _, queries = loaded
    plan = json.loads((work / "target" / "manifest.json").read_text(encoding="utf-8"))
    all_checks = [about for about in plan["nodes"].values() if about["resource_type"] == "test"]
    assert f"**Checks in dbt.** {len(queries)} checks, which makes 773 in all." in part
    assert (len(queries), len(all_checks)) == (36, 773 + 82)
    # The lines of the two small tables of that part: the rows of the two tables of the
    # tests, and then the checks by what they look at.
    lines = (ROOT / "docs" / "result_tables.md").read_text(encoding="utf-8").splitlines()
    lines = lines[
        lines.index("## The table of the tests") : lines.index(
            "## The tables of the yes or no rule for vouchers"
        )
    ]
    numbers = [int(line.split("|")[-2]) for line in lines if re.fullmatch(r"\| .+ \| \d+ \|", line)]
    assert numbers == [NUMBER_OF_TESTS - 1, 1, 24, 6, 4, 2]
    assert sum(numbers[2:]) == len(queries)
    # The page is on the way that the head of the page describes, and in the steps.
    assert "Step 5.2 added no result table." in result_tables
    assert "uv run python -m retail.reports.project_tests_page" in result_tables
    assert "`dbt/seeds`" in result_tables
    # The faults test breaks one rule in each of the two tables.
    can_fail = piece_of(result_tables, "### Checks that can fail", "## From BigQuery to the pages")
    own_checks = len(list((DBT_PROJECT / "tests").glob("*.sql")))
    assert f"That covers all {own_checks} longer checks of the project" in can_fail
    assert "the two of step 5.2 and the five of step 3.2 among them" in can_fail


def test_the_status_says_what_the_table_holds_and_how_the_step_was_started(today):
    status = text_of("CLAUDE.md")
    # The step is done, and the status says what arrived in BigQuery.
    assert "- Done: step 5.2 (one table with every test of the project and its outcome" in status
    assert "In progress: step 5.2" not in status
    # The step was started by Claude and not by the owner, and the status says so.
    started = piece_of(status, "step 5.2 (one table with every test", "- What step 5.2 built")
    assert 'the job "Load the table of tests" ran once' in started
    assert (
        f"`reporting.{TABLE_OF_H_AND_M}` has {NUMBER_OF_TESTS - 1} rows and "
        f"`reporting.{TABLE_OF_THE_VOUCHER_TEST}` has 1"
    ) in started
    assert '"What happened when the table of tests was built"' in started
    assert "**Decided by Claude, and the owner can stop it:**" in started
    assert 'without waiting for the owner\'s "next"' in started
    assert "The owner was told at once." in started
    built = piece_of(status, "- What step 5.2 built", "- The rules of step 5.2")
    assert project_tests_page.counted(today) in built
    passed = [row.step for row in today if row.outcome == PASSED]
    assert f"Passed: the tests of steps {', '.join(passed[:-1])} and {passed[-1]}." in built
    assert (
        "Failed: the markdown check of step 1.3, where 2 of the 4 pass lines hold, and the "
        "discount score of step 3.3, which passed one of its two pass lines and missed the "
        "other. Passed with a caution: the voucher test of step 3.1."
    ) in built
    assert "The step brings no result of its own" in built
    assert "The final list of step 5.1 has no row, because it has no test." in built
    rules = piece_of(status, "- The rules of step 5.2", "- What the table of the tests is not")
    assert f"in the order of the steps: {', '.join(STEPS[:-1])} and {STEPS[-1]}." in rules
    assert "**The rules could not be written before the results this time" in rules
    is_not = piece_of(status, "- What the table of the tests is not", "- The files, the SQL")
    assert "a pass is the pass of a rule, and no proof that something works in a shop" in is_not
    assert "nothing is sent to anybody" in is_not
    assert "the number of tests that passed is no score of the project" in is_not
    files = piece_of(status, "- The files, the SQL and the job of step 5.2", "- Since 28 Dec 2026")
    assert "36 new checks, 773 in all" in files
    assert "`project_tests` (10) and `place_of_the_voucher_test` (6)" in files
    assert "the result tables stay 72" in files
    assert "No table, view or check reads both" in files
    # The lines of the runs, as their logs showed them, and what the checks read.
    assert (
        f"ends with {FIRST_PART_ON_THE_SAMPLE} lines that passed, and the last part with "
        f"{LAST_PART_ON_THE_SAMPLE}, as before"
    ) in files
    assert f"and ends with {LINES_OF_THE_LOAD} lines that passed" in files
    assert "**The 36 checks read 0.35 GiB at every build and at every load**" in files
    # The comment was mended with the first push of step 3.2, and the status says so.
    assert 'The comment at the top of the job file said "next to nothing" until' in files
    workflow = (ROOT / ".github" / "workflows" / "load_project_tests.yml").read_text(
        encoding="utf-8"
    )
    assert "next to nothing" not in workflow
    # The order of the parts of the status.
    assert (
        status.index("- The jobs and the SQL of step 5.1:")
        < status.index("step 5.2 (one table with every test")
        < status.index("- What step 5.2 built")
        < status.index("- The rules of step 5.2")
        < status.index("- What the table of the tests is not")
        < status.index("- The files, the SQL and the job of step 5.2")
        < status.index("- Since 28 Dec 2026 GitHub")
    )
    # The checks of the project instructions: the faults, and the paragraph on this file.
    assert "and breaks 126 rules on purpose" in status
    assert (
        "The table of the tests of step 5.2 is tested in `tests/test_project_tests.py`." in status
    )
    assert "twelve faults in all" in status and len(FAULTS_IN_THE_TABLES) == 12


def test_the_front_page_leads_to_the_page_of_the_step(today):
    lines = (ROOT / "README.md").read_text(encoding="utf-8").splitlines()
    front_page = text_of("README.md")
    counted = project_tests_page.counted(today)
    in_a_sentence = (counted[0].lower() + counted[1:-1]).replace(" tests passed", " passed")
    assert in_a_sentence == "seven passed, one passed with a caution and two failed"
    at_the_top = " ".join(" ".join(line[1:] for line in lines if line.startswith(">")).split())
    assert (
        f"One page now sets every test of the project side by side: {in_a_sentence}." in at_the_top
    )
    honest = piece_of(front_page, "## How the results are kept honest", "## Run it yourself")
    assert f"[One page](docs/project_tests.md) sets them side by side: {in_a_sentence}." in honest
    assert "a test that failed is shown like one that passed" in honest
    assert "The number of tests that passed is no score" in honest
    assert front_page.count("(docs/project_tests.md)") == 4
    assert "[every test and its outcome](docs/project_tests.md)" in front_page
    assert "[Every test and its outcome](docs/project_tests.md)" in front_page
    stage = [line for line in lines if line.startswith("| 5. Final list and dashboard")]
    assert len(stage) == 1
    assert "[a page](docs/project_tests.md) that sets the ten tests side by side" in stage[0]


def test_the_decisions_page_has_the_rules_of_the_table():
    decisions = text_of("docs/decisions.md")
    piece = piece_of(decisions, THE_STEP_ON_THE_DECISIONS_PAGE, AFTER_THE_STEP)
    assert "[project_tests.md](project_tests.md)" in piece
    assert (
        "**They could not be written before the results this time: every verdict in the "
        "table was known before, from the page of its step.**"
    ) in piece
    leads = (
        'The step was started by Claude, without waiting for the owner\'s "next".',
        "What counts as a test: a question whose rule was written down before its result, "
        "and whose verdict a check in code decides.",
        "The table decides nothing.",
        "A test has one of three outcomes.",
        "What has to hold for a test is what its step set in advance, counted as conditions.",
        "A row has thirteen columns.",
        "The table is two tables, because the voucher test is another company's data.",
        "dbt loads the two tables from two files that code writes.",
        "The two tables are not counted among the result tables, and no job prints them.",
        "36 checks in dbt guard the two tables, which makes 773 in all.",
        "What the public log of a build gives away: nothing.",
        'A job of its own loads the two tables: "Load the table of tests".',
        "What the table is not, to say wherever it is shown.",
        "What the owner can change.",
    )
    for words in leads:
        assert f"**{words}**" in piece, words
    lines = (ROOT / "docs" / "decisions.md").read_text(encoding="utf-8").splitlines()
    start = lines.index(
        next(line for line in lines if line.startswith(THE_STEP_ON_THE_DECISIONS_PAGE))
    )
    end = lines.index(AFTER_THE_STEP)
    rules = [line for line in lines[start:end] if line.startswith("| ") and "Dec 2026" in line[:15]]
    assert all(line.startswith("| 29 Dec 2026 | **") for line in rules)
    assert len(rules) >= len(leads)
    for words, line in zip(leads, rules, strict=False):
        assert f"**{words}**" in line, words
    # Who started the step, and who can change what: the page says it where it matters.
    assert rules[0].endswith("| Claude, the owner can stop it |")
    for number in (1, 3, 4, 13):
        assert rules[number].endswith("| Claude, the owner can change it |"), leads[number]
    # The rules name the ten tests in their order, the columns of a row, and the two tables.
    steps = re.findall(r"\((?:step )?(\d[B\d]*\.\d)(?:, first half)?\)", rules[1])
    assert steps == list(STEPS)
    for name in COLUMNS:
        assert f"`{name}`" in rules[5], name
    assert len(COLUMNS) == 13
    for part in PARTS:
        assert f'"{part}"' in rules[5], part
    assert f"`reporting.{TABLE_OF_H_AND_M}`" in rules[6]
    assert f"`reporting.{TABLE_OF_THE_VOUCHER_TEST}`" in rules[6]
    assert (
        f"`test_order` runs through both: {PLACE_OF_THE_VOUCHER_TEST} is the voucher test"
        in rules[6]
    )
    assert "The result tables stay 72." in rules[8]
    assert "breaks 121 rules on purpose now, two of them in these tables" in rules[9]
    # The design names the step and sends its readers to these rules.
    design = text_of("docs/design.md")
    assert (
        "- 5.2 The small result tables that the dashboard still lacks. **Added by the same "
        "design.** One was lacking: a table with every test of the project and its outcome"
    ) in design
    assert 'has the rules under "Step 5.2"' in design


def test_the_pages_tell_what_happened_when_the_table_was_built(loaded):
    """The step has no build whose result was waited for. What its two runs showed is typed
    by hand on four pages, and this test holds it to what can be counted here."""
    decisions = text_of("docs/decisions.md")
    piece = piece_of(
        decisions, "**What happened when the table of tests was built.**", AFTER_THE_STEP
    )
    assert f"/commit/{THE_PUSH})" in piece
    assert f"/actions/runs/{THE_LOAD})" in piece
    assert f"/actions/runs/{CHECKS_ON_THE_PUSH})" in piece
    # The lines of the load: the two tables, their checks, and the line about the data read.
    _, _, statuses, queries = loaded
    assert LINES_OF_THE_LOAD == 2 + len(queries) + 1 == len(statuses)
    assert f"All {LINES_OF_THE_LOAD} lines of its run of dbt passed" in piece
    # The first part of a build has the two tables and their checks more than before.
    assert FIRST_PART_ON_THE_SAMPLE == FIRST_PART_BEFORE_THE_STEP + 2 + len(queries)
    assert (
        f"ended with {FIRST_PART_ON_THE_SAMPLE} lines that passed, where it had ended with "
        f"{FIRST_PART_BEFORE_THE_STEP} before the step"
    ) in piece
    assert f"The last part ended with {LAST_PART_ON_THE_SAMPLE}, as before." in piece
    assert (
        f"`{TABLE_OF_H_AND_M}` has {NUMBER_OF_TESTS - 1} rows and "
        f"`{TABLE_OF_THE_VOUCHER_TEST}` has 1"
    ) in piece
    # What the load read: every check is a query, and BigQuery counts no query as less.
    read = f"{len(queries) * SMALLEST_QUERY / 2**30:.2f}"
    assert read == "0.35"
    assert (
        f'**The load read {read} GiB, where the rule above had said "next to nothing".**' in piece
    )
    assert f"the {len(queries)} checks are {len(queries)} queries" in piece
    assert "**The two tables were loaded into `reporting` before the trial on the sample" in piece
    assert "**Nothing was mended on the page after the push.**" in piece
    assert "**Step 5.2 ends here.**" in piece
    assert "Everything in BigQuery together takes 8.57 GiB of the free 10 GiB" in piece
    # The same lines on the page about the raw data, where every step adds its own.
    raw_data = text_of("docs/raw_data.md")
    checks_before = 305
    assert (
        f'so it ends with "PASS={FIRST_PART_ON_THE_SAMPLE}": 8 views, 46 tables, 2 loaded files, '
        f"{checks_before + len(queries)} checks and that line"
    ) in raw_data
    assert 8 + 46 + 2 + checks_before + len(queries) + 1 == FIRST_PART_ON_THE_SAMPLE
    assert f'The last part still ends with "PASS={LAST_PART_ON_THE_SAMPLE}".' in raw_data
    assert "That makes 773 checks." in raw_data
    assert (
        f'ends with "PASS={LINES_OF_THE_LOAD}": 2 loaded files, {len(queries)} checks and that line'
    ) in raw_data
    # The page on the clean tables counts the checks of every step.
    clean_tables = text_of("docs/clean_tables.md")
    assert f"dbt runs {len(queries)} checks on them, which makes 773." in clean_tables
    assert "(result_tables.md#the-table-of-the-tests)" in clean_tables
    # What it costs, on the page on the result tables.
    result_tables = text_of("docs/result_tables.md")
    costs = piece_of(result_tables, "## What this costs", "## What these tables cannot tell")
    assert "With the 773 checks of step 5.2 one would read about 111.8 GiB" in costs
    assert f"{read} GiB for the {len(queries)} checks of the two tables of the tests" in costs
    assert f"/actions/runs/{THE_LOAD})" in costs
    assert f"/actions/runs/{CHECKS_ON_THE_PUSH})" in costs
    # Step 3.2 has put its own figure in front of this one since 29 Dec 2026.
    assert "In step 5.2 they read 17.03 GiB" in costs
    # The idea that would bring the figure down waits on the list of ideas.
    ideas = text_of("docs/improvements.md")
    noted = ideas[ideas.index("Noted in step 5.2, the table of the tests:") :]
    assert "Fewer checks on the two tables." in noted
    assert f"{2 * SMALLEST_QUERY / 2**30:.2f} GiB" in noted


def test_the_two_tables_are_no_result_tables(today):
    """They are made from the saved tables, so they are neither printed nor saved."""
    names = {table.name for table in answers.RESULT_TABLES}
    assert not names & {TABLE_OF_H_AND_M, TABLE_OF_THE_VOUCHER_TEST}
    # Step 5.2 left the result tables at 72, as its pages say. Step 3.2 has added six since.
    assert len(names) == 72 + 6
    # The print job lets only short labels through, and a row holds whole sentences.
    for row in today:
        assert answers.PLAIN_LABEL.fullmatch(row.result) is None
        assert answers.PLAIN_LABEL.fullmatch(row.what_had_to_hold) is None
    assert not (ROOT / "reports" / "project_tests").exists()


def test_a_change_to_the_table_runs_the_data_checks_and_a_change_to_its_page_does_not():
    """GitHub builds the sample in BigQuery only when a change touches what that build reads.
    dbt reads the two files and their checks, and the code that writes the files decides
    what is in them. The page and these tests are read by no build."""
    for path in (
        SEED_OF_H_AND_M.as_posix(),
        SEED_OF_THE_VOUCHER_TEST.as_posix(),
        "dbt/seeds/seeds.yml",
        "dbt/macros/tests_that_do_not_fit.sql",
        "dbt/tests/project_tests_fit_together.sql",
        "dbt/tests/project_tests_voucher_fit_together.sql",
        "src/retail/reports/project_tests.py",
        ".github/workflows/load_project_tests.yml",
    ):
        assert (ROOT / path).is_file(), path
        assert not which_checks.may_be_skipped(path), path
    for path in (
        "src/retail/reports/project_tests_page.py",
        project_tests_page.PAGE.as_posix(),
        "tests/test_project_tests.py",
    ):
        assert (ROOT / path).is_file(), path
        assert which_checks.may_be_skipped(path), path
