"""The one-page design of the test a retailer should run (step 3.3, second half).

The page is docs/retailer_test.md, and code writes it from saved result tables
(src/retail/reports/retailer_test_page.py). The step brings no result from data: its figures
are totals that earlier pages show, and arithmetic on them that says how small an effect a
test of that size could find. The project runs no test. These tests make sure of six things:

1. The page in the repository is exactly what the code writes from the saved tables today,
   and it is one page.
2. Every figure of the page follows from the saved totals, worked out a second time here.
3. The arithmetic is right. It is worked out a second time with another program, SciPy, and
   it is tried on made-up draws with the ranges that a test would really use.
4. A sentence that leans on the verdict of an earlier step refuses to be written when the
   tables no longer support it.
5. The page reads as a design on paper: no test of this project, nothing sent to anybody,
   no size of a discount, and another shop's data named as that.
6. The pages typed by hand repeat what the page says, and the walkthrough of stage 3 gives
   the verdict of each test of the stage.

The made-up draws are draws of a computer with a fixed seed. They check the arithmetic and
feed no figure of any page. The copies of the saved tables with a changed result feed no
page either: they only show that the code would refuse to write the page.
"""

from __future__ import annotations

import copy
import math
import re
from dataclasses import replace
from fractions import Fraction
from pathlib import Path

import numpy as np
import pytest
from scipy.optimize import brentq
from scipy.stats import norm
from scipy.stats.contingency import relative_risk

from retail import which_checks
from retail.reports import (
    discount_score,
    retailer_test_page,
    voucher_page,
    voucher_readout,
    voucher_rule,
)
from retail.reports.answers import (
    DISCOUNT_SCORE,
    FINAL_LIST,
    VOUCHER_RULE,
    VOUCHER_TEST,
    AnswersError,
)
from retail.reports.findings import FindingsError
from retail.reports.retailer_test_page import Side

ROOT = Path(__file__).parents[1]
PAGE = ROOT / retailer_test_page.PAGE

Row = dict[str, object]
Tables = dict[str, list[Row]]

# A percentage such as 11.2%, or a count with a comma in it such as 31,788,324.
FIGURE = re.compile(r"(?<![0-9.,])(?:[0-9]+(?:\.[0-9]+)?%|[0-9]{1,3}(?:,[0-9]{3})+)(?![0-9])")

# Where the part of this step starts and ends on the decisions page.
THE_STEP = "**Step 3.3, second half: the one-page design of the test a retailer should run.**"
AFTER_THE_STEP = "### During stage 5"
# The head of the paragraph on the front page, and what follows it.
ON_THE_FRONT_PAGE = "**Only a test can say what a discount changes, and its design is one page.**"
# The head of the paragraph that follows it since 30 Dec 2026: the one on the ask-the-data
# assistant, which has figures of its own.
AFTER_IT_ON_THE_FRONT_PAGE = (
    "**A small AI model can turn a question into a query, and code decides whether the query "
    "may run.**"
)

# The walkthrough of the stage that ends with this step. It is typed by hand.
WALKTHROUGH = "docs/walkthroughs/stage_3.md"
# The parts of the walkthrough on the four steps of the stage, by the page of each step,
# in the order in which the steps were built, and the heading that follows the last of them.
STEPS_OF_THE_WALKTHROUGH = {
    "docs/voucher_test.md": "## Step 3.1: the read-out of the voucher test",
    "docs/discount_score.md": "## Step 3.3, first half: a discount score for H&M's customers",
    "docs/voucher_rule.md": "## Step 3.2: a yes or no rule for vouchers",
    "docs/retailer_test.md": "## Step 3.3, second half: the test a retailer should run",
}
AFTER_THE_STEPS = "## What a marketing team can take from this"

# The made-up draws: how many made-up tests are drawn, and the seed of the draw. With this
# many, a share of four in five is known to about a tenth of a percentage point.
DRAWS = 100_000
SEED = 20261230
Z = voucher_readout.Z_OF_95_PERCENT


def in_one_line(text: str) -> str:
    """A text in one line, so that a sentence is found across line breaks."""
    return " ".join(text.split())


def text_of(name: str) -> str:
    return in_one_line((ROOT / name).read_text(encoding="utf-8"))


def piece_of(text: str, start: str, end: str) -> str:
    """The piece of a page from some words up to other words that follow them."""
    assert text.count(start) == 1, f"the words {start!r} do not stand on the page exactly once"
    begin = text.index(start)
    return text[begin : text.index(end, begin)]


def part_of(page: str, heading: str) -> str:
    """One part of a page in one line: from its heading up to the next heading of its kind."""
    lines = page.splitlines()
    start = lines.index(heading)
    end = next(
        (n for n in range(start + 1, len(lines)) if lines[n].startswith("## ")),
        len(lines),
    )
    return in_one_line("\n".join(lines[start:end]))


def cells_of(row: str) -> list[str]:
    """The cells of one row of a Markdown table."""
    return [cell.strip() for cell in row.strip().strip("|").split("|")]


def as_percent(value: float, digits: int = 1) -> str:
    """A share as the pages write it."""
    return f"{100 * value:.{digits}f}%"


def as_points(value: float) -> str:
    """A difference of two shares in percentage points, as the pages write it."""
    return f"{100 * value:.2f}"


def more_buyers(value: float) -> str:
    """ "27%" from a tenth on and "3.5%" below it, as the page writes how many more buy."""
    return as_percent(value, 0 if value >= 0.1 else 1)


# ----------------------------------------------------------------------------------------
# The saved tables, the page in the repository and the two sides of the test
# ----------------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def saved() -> Tables:
    """The saved tables of the four steps that the page reads."""
    return retailer_test_page.saved_tables()


@pytest.fixture
def tables(saved) -> Tables:
    """A copy of the saved tables, which a test may change."""
    return copy.deepcopy(saved)


@pytest.fixture(scope="module")
def real_page() -> str:
    return PAGE.read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def sides(saved) -> tuple[Side, Side]:
    """The customers with a yes and those with a no, as the test would draw them."""
    return retailer_test_page.the_sides(saved)


def the_decisions() -> str:
    """What the decisions page says about this step, in one line."""
    return piece_of(text_of("docs/decisions.md"), THE_STEP, AFTER_THE_STEP)


# ----------------------------------------------------------------------------------------
# A second calculation of the arithmetic, with another program
# ----------------------------------------------------------------------------------------


def chance_by_scipy(buys: float, rise: float, offered: int, held_back: int) -> float:
    """The chance that a test finds a rise, written out once more with SciPy's bell curve."""
    with_the_offer = buys + rise
    spread = math.sqrt(
        with_the_offer * (1 - with_the_offer) / offered + buys * (1 - buys) / held_back
    )
    needed = norm.ppf(1 - (1 - voucher_readout.CONFIDENCE / 100) / 2)
    return float(norm.sf(needed - rise / spread))


def smallest_rise_by_scipy(buys: float, offered: int, held_back: int) -> float:
    """The rise that is found in four of five tests, by SciPy's own search for it."""
    return float(
        brentq(
            lambda rise: chance_by_scipy(buys, rise, offered, held_back) - 4 / 5,
            1e-12,
            1 - buys - 1e-12,
            xtol=1e-15,
            rtol=1e-14,
        )
    )


def chance_of_telling_apart_by_scipy(
    yes: Side, no: Side, lift_of_yes: float, lift_of_no: float
) -> float:
    """The chance that the lift of a yes, divided by the lift of a no, is seen to be above 1."""
    variance = 0.0
    for side, lift in ((yes, lift_of_yes), (no, lift_of_no)):
        offered_who_buy = side.offered * side.buys * lift
        held_back_who_buy = side.held_back * side.buys
        # On the log scale a share scatters by 1 / buyers - 1 / customers.
        variance += 1 / offered_who_buy - 1 / side.offered
        variance += 1 / held_back_who_buy - 1 / side.held_back
    return float(
        norm.sf(norm.ppf(0.975) - math.log(lift_of_yes / lift_of_no) / math.sqrt(variance))
    )


def smallest_factor_by_scipy(yes: Side, no: Side, lift_of_no: float = 1.0) -> float:
    return float(
        brentq(
            lambda factor: (
                chance_of_telling_apart_by_scipy(yes, no, lift_of_no * factor, lift_of_no) - 4 / 5
            ),
            1 + 1e-9,
            1 / (yes.buys * lift_of_no) - 1e-9,
            xtol=1e-14,
            rtol=1e-13,
        )
    )


def lowest_of_many_differences(
    bought_offered: np.ndarray, offered: int, bought_held_back: np.ndarray, held_back: int
) -> np.ndarray:
    """The lower end of Newcombe's range for many made-up tests at once.

    It is the formula of step 3.1, written for whole columns of counts. A test further down
    compares it with the function of step 3.1, test by test.
    """

    def wilson(bought: np.ndarray, customers: int):
        share = bought / customers
        middle = (share + Z * Z / (2 * customers)) / (1 + Z * Z / customers)
        reach = (
            Z
            * np.sqrt(share * (1 - share) / customers + Z * Z / (4 * customers * customers))
            / (1 + Z * Z / customers)
        )
        return share, np.maximum(middle - reach, 0.0), np.minimum(middle + reach, 1.0)

    share_offered, lowest_offered, _ = wilson(bought_offered, offered)
    share_held_back, _, highest_held_back = wilson(bought_held_back, held_back)
    return (share_offered - share_held_back) - np.sqrt(
        (share_offered - lowest_offered) ** 2 + (highest_held_back - share_held_back) ** 2
    )


def made_up_tests(draw: np.random.Generator, side: Side, lift: float) -> tuple:
    """Many made-up tests of one side: how many of the offered and of the held back buy."""
    return (
        draw.binomial(side.offered, side.buys * lift, DRAWS),
        draw.binomial(side.held_back, side.buys, DRAWS),
    )


def log_lift_and_its_scatter(side: Side, bought_offered: np.ndarray, bought_held_back: np.ndarray):
    """The lift of many made-up tests on the log scale, and the variance that goes with it."""
    lift = (bought_offered / side.offered) / (bought_held_back / side.held_back)
    variance = 1 / bought_offered - 1 / side.offered + 1 / bought_held_back - 1 / side.held_back
    return np.log(lift), variance


# ----------------------------------------------------------------------------------------
# 1. The page is what the code writes, and it is one page
# ----------------------------------------------------------------------------------------


def test_the_page_is_exactly_what_the_code_writes_from_the_saved_tables(saved, real_page):
    """If this fails, run: uv run python -m retail.reports.retailer_test_page"""
    before = copy.deepcopy(saved)
    assert retailer_test_page.render(saved) == real_page
    # Writing the page changes nothing in the tables.
    assert saved == before


def test_the_page_reads_four_sets_of_saved_tables_from_one_print(monkeypatch):
    assert retailer_test_page.TABLE_SETS_OF_THE_PAGE == (
        FINAL_LIST,
        DISCOUNT_SCORE,
        VOUCHER_TEST,
        VOUCHER_RULE,
    )
    # Tables from two prints may describe two builds, so they are refused.
    runs = iter(range(100))
    monkeypatch.setattr(
        retailer_test_page,
        "saved_answers",
        lambda table_set: ({table_set.name: []}, str(next(runs))),
    )
    with pytest.raises(AnswersError, match="do not come from the same run"):
        retailer_test_page.saved_tables()
    monkeypatch.setattr(
        retailer_test_page, "saved_answers", lambda table_set: ({table_set.name: []}, "7")
    )
    assert sorted(retailer_test_page.saved_tables()) == sorted(
        table_set.name for table_set in retailer_test_page.TABLE_SETS_OF_THE_PAGE
    )


def test_the_page_names_no_run_so_it_changes_only_with_its_figures(real_page):
    """Fourteen pages name the run that printed their tables, and are written again after
    every print. This page shows no result of a build, so it names none."""
    assert "/actions/runs/" not in real_page
    assert "github.com" not in real_page
    assert "retailer_test.md names no run" in text_of("docs/result_tables.md").replace(
        "[retailer_test.md](retailer_test.md)", "retailer_test.md"
    )


def test_the_page_is_one_page(real_page):
    """The design asks for one page. That is taken as a number of words, which a test can
    hold: docs/decisions.md says how a page of this length was printed and measured."""
    words = retailer_test_page.words_of(real_page)
    assert retailer_test_page.MOST_WORDS == 730
    assert 600 < words <= retailer_test_page.MOST_WORDS
    decisions = the_decisions()
    assert "One page is taken as at most 730 words that show, and the code refuses more." in (
        decisions
    )
    assert f"The page has {words}." in decisions
    assert "That was measured once, by hand, on 30 Dec 2026." in decisions
    status = text_of("CLAUDE.md")
    done = piece_of(status, "- Done: step 3.3, second half", "- **Say this wherever the design")
    assert f"one small table of arithmetic and {words} words" in done
    # One table, no picture and no chart.
    assert real_page.count("| --- |") == 1
    assert "![" not in real_page and ".png" not in real_page
    # Every line fits the width of the other pages, the two lines of the table apart.
    for line in real_page.splitlines():
        assert len(line) <= 100 or line.startswith("| "), line


def test_a_page_that_grows_past_one_page_is_refused(saved, monkeypatch):
    words = retailer_test_page.words_of(retailer_test_page.render(saved))
    monkeypatch.setattr(retailer_test_page, "MOST_WORDS", words)
    assert retailer_test_page.render(saved)
    monkeypatch.setattr(retailer_test_page, "MOST_WORDS", words - 1)
    with pytest.raises(FindingsError, match="The design fits on one page"):
        retailer_test_page.render(saved)


def test_the_words_of_a_page_are_the_words_that_show():
    page = (
        "# One two\n\n<!-- not shown\n     at all -->\n\n[three four](five.md) and\n| 6 | --- |\n"
    )
    assert retailer_test_page.words_of(page) == 6
    assert retailer_test_page.words_of("") == 0
    # A number counts as a word, a mark by itself does not.
    assert retailer_test_page.words_of("0.35 points, or 27% more - buyers") == 6


def test_the_command_writes_the_page_or_stops(saved, monkeypatch, tmp_path, capsys):
    (tmp_path / "docs").mkdir()
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(retailer_test_page, "saved_tables", lambda: saved)
    assert retailer_test_page.main() == 0
    written = (tmp_path / retailer_test_page.PAGE).read_text(encoding="utf-8")
    assert written == retailer_test_page.render(saved)
    said = capsys.readouterr().out
    assert said == (
        f"Wrote {retailer_test_page.PAGE} ({retailer_test_page.words_of(written)} words).\n"
    )
    # Tables that no longer support a sentence stop the command before anything is written.
    (tmp_path / retailer_test_page.PAGE).unlink()
    wrong = copy.deepcopy(saved)
    wrong["final_list_totals"][0]["customers_with_a_yes"] = 0
    monkeypatch.setattr(retailer_test_page, "saved_tables", lambda: wrong)
    assert retailer_test_page.main() == 1
    assert not (tmp_path / retailer_test_page.PAGE).exists()
    assert capsys.readouterr().out.startswith("Stopped: The tables no longer support")


def test_the_step_reads_nothing_in_bigquery():
    """The step changes pages, tests and the code of one page. So GitHub's checks do not
    build the sample in BigQuery for it, and the decisions page can say that it cost nothing."""
    for path in (
        "src/retail/reports/retailer_test_page.py",
        "docs/retailer_test.md",
        "docs/walkthroughs/stage_3.md",
        "tests/test_retailer_test_page.py",
    ):
        assert which_checks.may_be_skipped(path), path
    assert "**What the step cost: nothing in BigQuery.**" in the_decisions()


def test_no_name_of_the_module_starts_like_a_test():
    """pytest runs every name of a test file that starts with "test". So no name of the
    module may start that way, or a test file that imports it would run it as a test."""
    assert not [name for name in vars(retailer_test_page) if name.lower().startswith("test")]
    assert retailer_test_page.PAGE.name == "retailer_test.md"


# ----------------------------------------------------------------------------------------
# 2. The figures of the page follow from the saved totals
# ----------------------------------------------------------------------------------------


def test_the_sides_of_the_test_follow_from_the_saved_totals(saved, sides):
    yes, no = sides
    totals = saved["final_list_totals"]
    assert len(totals) == 1
    assert yes.customers == totals[0]["customers_with_a_yes"]
    assert yes.customers + no.customers == totals[0]["customers"]
    # One in two of the customers with a yes and one in ten of those with a no are offered
    # the discount. Half a customer is no customer, and everybody else is held back.
    assert (retailer_test_page.YES_OFFERED_ONE_IN, retailer_test_page.NO_OFFERED_ONE_IN) == (2, 10)
    assert (yes.offered, yes.held_back) == (yes.customers // 2, yes.customers - yes.customers // 2)
    assert (no.offered, no.held_back) == (no.customers // 10, no.customers - no.customers // 10)
    # What such customers do in a week without the test: the share who bought in their
    # week over the 12 live weeks, from the table of the score's test.
    by_who = {row["who"]: row for row in saved["discount_score"]}
    for side, who in (
        (yes, discount_score.YES_BY_THE_SCORE),
        (no, discount_score.NO_BY_THE_SCORE),
    ):
        bought = Fraction(by_who[who]["customer_weeks_that_bought"], by_who[who]["customer_weeks"])
        assert side.buys == float(bought)
        assert math.isclose(side.buys, by_who[who]["share_that_bought"], rel_tol=1e-12)
    # The two answers carry the words of the score.
    assert (yes.answer, no.answer) == ("give a discount", "no discount needed")
    # A side that cannot be cut evenly holds back the customer who is left over.
    odd = Side(answer="made up", customers=1_001, offered_one_in=2, buys=0.5)
    assert (odd.offered, odd.held_back) == (500, 501)


def test_the_table_of_the_page_is_worked_out_a_second_time(saved, real_page):
    lines = real_page.splitlines()
    header = (
        "| Answer | Customers | Offered | Held back | Bought in their week "
        "| Smallest rise it would find |"
    )
    place = lines.index(header)
    assert lines[place + 1] == "| --- | ---: | ---: | ---: | ---: | ---: |"
    assert lines[place + 4] == ""
    rows = [cells_of(line) for line in lines[place + 2 : place + 4]]
    # The same six cells of each row, from the saved totals and with SciPy's own search.
    totals = saved["final_list_totals"][0]
    with_a_yes = totals["customers_with_a_yes"]
    by_who = {row["who"]: row for row in saved["discount_score"]}
    expected = []
    for name, customers, one_in, who in (
        ("Yes", with_a_yes, 2, "Yes by the score"),
        ("No", totals["customers"] - with_a_yes, 10, "No by the score"),
    ):
        offered = customers // one_in
        held_back = customers - offered
        buys = by_who[who]["customer_weeks_that_bought"] / by_who[who]["customer_weeks"]
        rise = smallest_rise_by_scipy(buys, offered, held_back)
        expected.append(
            [
                name,
                f"{customers:,}",
                f"{offered:,}",
                f"{held_back:,}",
                as_percent(buys),
                f"{as_points(rise)} points, or {more_buyers(rise / buys)} more buyers",
            ]
        )
    assert rows == expected
    # The words above the table say where its figures come from.
    part = part_of(real_page, "## How small an effect one week could find")
    assert (
        "The customers of [the final list](final_list.md) and their buying in the 12 weeks of "
        "[the score's test](discount_score.md) stand in for a retailer's own:"
    ) in part
    assert discount_score.LIVE_WEEKS == 12


def test_the_sentences_of_the_arithmetic_are_worked_out_a_second_time(sides, real_page):
    yes, no = sides
    part = part_of(real_page, "## How small an effect one week could find")
    assert retailer_test_page.FOUND_IN == (4, 5)
    assert '"Would find" means in four of five such tests.' in part
    # How many of the held-back customers with a yes buy in a week, to two leading digits.
    held_back_who_buy = yes.held_back * yes.buys
    assert 235 < held_back_who_buy < 245
    assert (
        f"The side with a yes is the weak one: about 240 of its {yes.held_back:,} held-back "
        "customers buy in a week."
    ) in part
    # In proportion the side with a yes needs by far the larger rise.
    yes_needs = smallest_rise_by_scipy(yes.buys, yes.offered, yes.held_back) / yes.buys
    no_needs = smallest_rise_by_scipy(no.buys, no.offered, no.held_back) / no.buys
    assert yes_needs > 5 * no_needs
    # The second question: how many times the lift of a no the lift of a yes has to be.
    factor = smallest_factor_by_scipy(yes, no)
    assert (
        f"So question 2 is settled only if the offer lifts buying about {factor:.1f} times as "
        "much for a yes as for a no."
    ) in part
    assert f"{factor:.1f}" == "1.3"
    # Four times as many customers find a rise half as large, to within a few hundredths.
    assert retailer_test_page.TIMES_AS_MANY == 4
    with_more = smallest_rise_by_scipy(yes.buys, 4 * yes.offered, 4 * yes.held_back)
    assert 0.48 < with_more / (yes_needs * yes.buys) < 0.5
    assert "Four times as many customers would find a rise half as large." in part


def test_the_second_question_is_asked_in_proportion_and_the_page_says_why(sides, real_page):
    yes, no = sides
    part = part_of(real_page, "## The two questions")
    times = no.buys / yes.buys
    assert (
        "The comparison is in proportion, because customers with a no buy "
        f"{times:.1f} times as often on their own."
    ) in part
    assert f"{times:.1f}" == "5.7"
    # The first question is read as step 3.1 read its test, with the same confidence.
    assert retailer_test_page.CONFIDENCE == voucher_readout.CONFIDENCE == 95
    assert retailer_test_page.Z_OF_THE_RANGE == voucher_readout.Z_OF_95_PERCENT
    assert math.isclose(retailer_test_page.Z_OF_THE_RANGE, norm.ppf(0.975), rel_tol=1e-12)
    assert "with its 95 percent range ([as in step 3.1](voucher_test.md))" in part
    assert "It does if the whole range lies above zero." in part
    assert (
        "A range that holds zero means that no effect was found, not that there is none."
    ) in part
    assert "It is if that figure is lower for a yes, by the whole 95 percent range." in part
    # The words of the second question and the lift of the decisions page are one thing:
    # of 100 customers who bought with the offer, 100 divided by the lift would have
    # bought without it. A larger lift is a lower figure.
    decisions = the_decisions()
    assert "That figure is 100 divided by the lift" in decisions
    assert "the method of Katz, Baptista, Azen and Pike, Biometrics 1978" in decisions


def test_numbers_are_written_as_the_page_needs_them():
    assert retailer_test_page.one_in(2) == "one in two"
    assert retailer_test_page.one_in(10) == "one in ten"
    assert retailer_test_page.one_in(25) == "one in 25"
    assert retailer_test_page.in_points(0.003457) == "0.35 points"
    assert retailer_test_page.more_buyers(0.2718) == "27% more buyers"
    assert retailer_test_page.more_buyers(0.0346) == "3.5% more buyers"
    # A number that is only roughly known keeps two leading digits.
    assert retailer_test_page.about(237.8) == "240"
    assert retailer_test_page.about(6_936.2) == "6,900"
    assert retailer_test_page.about(1_387.1) == "1,400"
    assert retailer_test_page.about(18_700) == "19,000"
    assert retailer_test_page.about(7.4) == "7"


# ----------------------------------------------------------------------------------------
# 3. The arithmetic: a second program, and made-up draws
# ----------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("buys", "rise", "offered", "held_back"),
    [
        (0.0127, 0.0035, 18_700, 18_700),
        (0.0726, 0.0025, 95_513, 859_619),
        (0.5, 0.01, 1_000, 3_000),
        (0.03, 0.0, 500, 500),
        (0.2, 0.3, 40, 60),
    ],
)
def test_the_chance_of_finding_a_rise_is_that_of_a_second_program(buys, rise, offered, held_back):
    ours = retailer_test_page.chance_of_finding(buys, rise, offered, held_back)
    assert math.isclose(ours, chance_by_scipy(buys, rise, offered, held_back), rel_tol=1e-9)


def test_a_test_finds_a_rise_that_is_not_there_in_one_of_forty_tests(sides):
    """A 95 percent range misses the truth in one of twenty tests: half of the misses lie
    above it and half below. So with no real rise the whole range lies above zero in 2.5 of
    100 tests, whatever the customers are."""
    for side in sides:
        assert math.isclose(
            retailer_test_page.chance_of_finding(side.buys, 0.0, side.offered, side.held_back),
            0.025,
            rel_tol=1e-9,
        )


def test_the_smallest_rise_is_the_one_found_in_four_of_five_tests(sides):
    assert retailer_test_page.CHANCE_OF_FINDING == 0.8
    for side in sides:
        rise = side.smallest_rise
        chance = retailer_test_page.chance_of_finding(side.buys, rise, side.offered, side.held_back)
        assert math.isclose(chance, 0.8, rel_tol=1e-9)
        # A slightly smaller rise is found less often, so this one is the smallest.
        below = retailer_test_page.chance_of_finding(
            side.buys, 0.999 * rise, side.offered, side.held_back
        )
        assert below < 0.8
        # SciPy's own search finds the same rise.
        by_scipy = smallest_rise_by_scipy(side.buys, side.offered, side.held_back)
        assert math.isclose(rise, by_scipy, rel_tol=1e-9)
        assert math.isclose(side.more_buyers, rise / side.buys, rel_tol=1e-12)


def test_halving_finds_the_smallest_value_that_is_enough():
    assert math.isclose(
        retailer_test_page.halve(0.0, 10.0, lambda value: value >= 3.25), 3.25, rel_tol=1e-12
    )
    # If nothing in the stretch is enough, the end of the stretch comes back.
    assert retailer_test_page.halve(0.0, 10.0, lambda value: False) == 10.0


def test_more_customers_find_a_smaller_rise(sides):
    yes, _ = sides
    rises = [
        retailer_test_page.smallest_rise(yes.buys, times * yes.offered, times * yes.held_back)
        for times in (1, 2, 4, 16)
    ]
    assert rises == sorted(rises, reverse=True)
    # The rise falls with the square root of the customers, a little faster for a share
    # as small as this one: the spread of a share shrinks as the share itself does.
    assert 0.48 < rises[2] / rises[0] < 0.5
    assert 0.23 < rises[3] / rises[0] < 0.25


def test_the_chance_of_telling_a_yes_from_a_no_is_that_of_a_second_program(sides):
    yes, no = sides
    for lift_of_yes, lift_of_no in ((1.3, 1.0), (1.0, 1.0), (1.5, 1.2), (1.1, 1.3)):
        ours = retailer_test_page.chance_of_telling_apart(yes, no, lift_of_yes, lift_of_no)
        theirs = chance_of_telling_apart_by_scipy(yes, no, lift_of_yes, lift_of_no)
        assert math.isclose(ours, theirs, rel_tol=1e-9)
    # With no difference between the two lifts the test sees one in 2.5 of 100 tests.
    assert math.isclose(
        retailer_test_page.chance_of_telling_apart(yes, no, 1.2, 1.2), 0.025, rel_tol=1e-9
    )


def test_the_smallest_factor_is_the_one_seen_in_four_of_five_tests(sides):
    yes, no = sides
    for lift_of_no in (1.0, 1.1, 1.2):
        factor = retailer_test_page.smallest_factor(yes, no, lift_of_no)
        chance = retailer_test_page.chance_of_telling_apart(
            yes, no, lift_of_no * factor, lift_of_no
        )
        assert math.isclose(chance, 0.8, rel_tol=1e-9)
        assert math.isclose(factor, smallest_factor_by_scipy(yes, no, lift_of_no), rel_tol=1e-9)
        # The factor changes little with what the offer does for the customers with a no,
        # so the page can name one figure: about 1.3.
        assert f"{factor:.1f}" == "1.3"


def test_the_scatter_of_a_lift_is_the_one_that_scipy_uses():
    """The range of a ratio of two shares on the log scale: the method of Katz, Baptista,
    Azen and Pike (1978), which SciPy names as its own. Here on one made-up test: 30 of 250
    offered customers buy, and 60 of 750 held-back ones."""
    side = Side(answer="made up", customers=1_000, offered_one_in=4, buys=60 / 750)
    assert (side.offered, side.held_back) == (250, 750)
    result = relative_risk(30, 250, 60, 750)
    lift = result.relative_risk
    assert math.isclose(lift, 1.5, rel_tol=1e-12)
    lowest, highest = result.confidence_interval(confidence_level=0.95)
    by_scipy = ((math.log(highest) - math.log(lowest)) / (2 * norm.ppf(0.975))) ** 2
    assert math.isclose(retailer_test_page.spread_of_a_lift(side, lift), by_scipy, rel_tol=1e-9)


def test_the_range_of_many_made_up_tests_is_the_range_of_step_3_1(sides):
    """The made-up draws further down work out Newcombe's range for whole columns of
    counts. Here the first of them are compared with the function of step 3.1, one by one."""
    yes, _ = sides
    draw = np.random.default_rng(SEED)
    bought_offered, bought_held_back = made_up_tests(draw, yes, 1 + yes.more_buyers)
    lowest = lowest_of_many_differences(
        bought_offered, yes.offered, bought_held_back, yes.held_back
    )
    for test in range(200):
        by_step_3_1 = voucher_readout.newcombe_range(
            (int(bought_offered[test]), yes.offered),
            (int(bought_held_back[test]), yes.held_back),
        )[0]
        assert math.isclose(lowest[test], by_step_3_1, rel_tol=1e-9, abs_tol=1e-12)


@pytest.mark.parametrize("answer", ["yes", "no"])
def test_made_up_draws_find_the_smallest_rise_in_about_four_of_five_tests(sides, answer):
    """The arithmetic of the page uses the plain bell curve, and a test would use the range
    of step 3.1, which is built a little differently. So many made-up tests are drawn with
    a real rise of exactly the size that the page names, and the range of step 3.1 is laid
    on each. It lies above zero in about 80 of 100 of them. With no real rise it does so in
    about 2.5 of 100. The decisions page says both."""
    side = sides[0] if answer == "yes" else sides[1]
    draw = np.random.default_rng(SEED)
    found = {}
    for name, lift in (("a real rise", 1 + side.more_buyers), ("no rise", 1.0)):
        bought_offered, bought_held_back = made_up_tests(draw, side, lift)
        lowest = lowest_of_many_differences(
            bought_offered, side.offered, bought_held_back, side.held_back
        )
        found[name] = float(np.mean(lowest > 0))
    assert 0.79 < found["a real rise"] < 0.82
    assert 0.022 < found["no rise"] < 0.028
    assert (
        "with a real rise of the stated size, the range of step 3.1 lies above zero in about "
        "80 of 100 made-up tests, and with no real rise in about 2.5 of 100"
    ) in the_decisions()
    assert "The made-up draws check the arithmetic and feed no figure of the page." in (
        the_decisions()
    )


def test_made_up_draws_tell_a_yes_from_a_no_in_about_four_of_five_tests(sides):
    """The same for the second question. The lift among the customers with a yes is the
    smallest factor times the lift among those with a no, and the range of the ratio of the
    two lifts is laid on each made-up test, on the log scale."""
    yes, no = sides
    draw = np.random.default_rng(SEED)

    def share_above_one(lift_of_yes: float, lift_of_no: float) -> float:
        of_yes = made_up_tests(draw, yes, lift_of_yes)
        of_no = made_up_tests(draw, no, lift_of_no)
        log_of_yes, scatter_of_yes = log_lift_and_its_scatter(yes, *of_yes)
        log_of_no, scatter_of_no = log_lift_and_its_scatter(no, *of_no)
        lowest = np.exp(log_of_yes - log_of_no - Z * np.sqrt(scatter_of_yes + scatter_of_no))
        # The range of one side alone is the one that SciPy gives, on the first tests.
        for test in range(20):
            by_scipy = relative_risk(
                int(of_yes[0][test]), yes.offered, int(of_yes[1][test]), yes.held_back
            ).confidence_interval(confidence_level=0.95)
            ours = math.exp(log_of_yes[test] - Z * math.sqrt(scatter_of_yes[test]))
            assert math.isclose(ours, by_scipy.low, rel_tol=1e-9)
        return float(np.mean(lowest > 1))

    # The offer does nothing for the customers with a no, or brings a tenth more buyers.
    for lift_of_no in (1.0, 1.1):
        factor = retailer_test_page.smallest_factor(yes, no, lift_of_no)
        assert 0.79 < share_above_one(lift_of_no * factor, lift_of_no) < 0.82
    # The offer does the same for both, in proportion: no difference to find.
    assert 0.022 < share_above_one(1.2, 1.2) < 0.028


# ----------------------------------------------------------------------------------------
# 4. A sentence that leans on an earlier verdict is guarded
# ----------------------------------------------------------------------------------------


def score_row(tables: Tables, who: str) -> Row:
    return next(row for row in tables["discount_score"] if row["who"] == who)


def rule_row(tables: Tables, rule: int) -> Row:
    return next(row for row in tables["voucher_rule_check"] if row["rule_order"] == rule)


def the_score_passes_both_pass_lines(tables: Tables) -> None:
    for week in tables["discount_score_weekly"]:
        week["yes_reduced_pieces"] = week["yes_pieces"]


def the_score_misses_its_first_pass_line(tables: Tables) -> None:
    for week in tables["discount_score_weekly"]:
        week["yes_customers_who_bought"] = week["yes_customers"]


def the_voucher_test_shows_no_effect(tables: Tables) -> None:
    random_part = next(row for row in tables["discount_effect"] if row["part_order"] == 1)
    random_part["difference_lowest"] = -random_part["difference_lowest"]


def the_rule_for_vouchers_passes_its_test(tables: Tables) -> None:
    row = rule_row(tables, voucher_rule.THE_RULE)
    row["difference_of_differences_lowest"] = row["difference_of_differences"] / 2


def the_simple_order_is_no_longer_ahead(tables: Tables) -> None:
    row = rule_row(tables, voucher_rule.LIKELY_TO_RESPOND)
    row["difference_of_differences_lowest"] = -row["difference_of_differences_lowest"]


def nobody_on_the_list_has_a_yes(tables: Tables) -> None:
    tables["final_list_totals"][0]["customers_with_a_yes"] = 0


def everybody_on_the_list_has_a_yes(tables: Tables) -> None:
    totals = tables["final_list_totals"][0]
    totals["customers_with_a_yes"] = totals["customers"]


def the_buyers_with_a_yes_are_not_shown(tables: Tables) -> None:
    score_row(tables, discount_score.YES_BY_THE_SCORE)["customer_weeks_that_bought"] = None


def no_customer_with_a_no_bought(tables: Tables) -> None:
    score_row(tables, discount_score.NO_BY_THE_SCORE)["customer_weeks_that_bought"] = 0


def the_table_of_the_score_lacks_the_customers_with_a_yes(tables: Tables) -> None:
    tables["discount_score"] = [
        row for row in tables["discount_score"] if row["who"] != discount_score.YES_BY_THE_SCORE
    ]


def the_customers_with_a_yes_buy_more_often(tables: Tables) -> None:
    row = score_row(tables, discount_score.YES_BY_THE_SCORE)
    row["customer_weeks_that_bought"] = row["customer_weeks"] // 5


def the_side_with_a_no_is_the_small_one(tables: Tables) -> None:
    totals = tables["final_list_totals"][0]
    totals["customers_with_a_yes"] = totals["customers"] - 2_000


def the_list_has_two_rows_of_totals(tables: Tables) -> None:
    tables["final_list_totals"] = 2 * tables["final_list_totals"]


PASSED_ONE = "The discount score passed one of its two pass lines, the one on who buys anyway"
# Each change of the saved tables, and the sentence that the tables then no longer support.
CHANGES = [
    (the_score_passes_both_pass_lines, PASSED_ONE),
    (the_score_misses_its_first_pass_line, PASSED_ONE),
    (the_voucher_test_shows_no_effect, "the voucher raised the response"),
    (the_rule_for_vouchers_passes_its_test, "could not tell the yes or no rule for vouchers"),
    (the_simple_order_is_no_longer_ahead, "The simple order by who responds came out ahead"),
    (nobody_on_the_list_has_a_yes, "The final list shows how many of its customers have a yes"),
    (everybody_on_the_list_has_a_yes, "The final list shows how many of its customers have a yes"),
    (the_buyers_with_a_yes_are_not_shown, 'how many of "Yes by the score" bought in their week'),
    (no_customer_with_a_no_bought, 'how many of "No by the score" bought in their week'),
    (
        the_table_of_the_score_lacks_the_customers_with_a_yes,
        'The table of the discount score has one row for "Yes by the score"',
    ),
    (the_customers_with_a_yes_buy_more_often, "The customers with a no buy more often"),
    (the_side_with_a_no_is_the_small_one, "The side with a yes is the weak one"),
    (the_list_has_two_rows_of_totals, "The table final_list_totals has exactly one row"),
]


@pytest.mark.parametrize("change", CHANGES, ids=[change.__name__ for change, _ in CHANGES])
def test_a_changed_table_stops_the_page(change, tables):
    """The saved tables are copied and one thing is changed on purpose. The page has to
    refuse to be written, with the sentence that the copy no longer supports."""
    assert retailer_test_page.render(tables)
    change, sentence = change
    change(tables)
    with pytest.raises(retailer_test_page.PROBLEMS) as stopped:
        retailer_test_page.render(tables)
    assert isinstance(stopped.value, FindingsError)
    assert str(stopped.value).startswith("The tables no longer support this sentence: ")
    assert sentence in str(stopped.value)


def test_the_changes_really_change_the_verdicts_that_the_page_leans_on(saved, tables):
    """Each change above stands for a verdict of an earlier step that came out another way.
    Here the checks of those steps are asked directly, before and after."""
    score = discount_score.the_check(saved)
    assert score.bought_anyway.holds and not score.reduced_share_later.holds
    assert voucher_readout.the_check(saved).verdict == voucher_readout.RAISED
    by_rule = voucher_rule.checks(saved)
    assert by_rule[voucher_rule.THE_RULE].verdict == voucher_rule.CANNOT_TELL
    assert not by_rule[voucher_rule.THE_RULE].passed
    assert by_rule[voucher_rule.LIKELY_TO_RESPOND].passed
    # After the changes: the score passes, the voucher shows no effect, the rule passes,
    # and the simple order does not.
    the_score_passes_both_pass_lines(tables)
    assert discount_score.the_check(tables).passes
    the_voucher_test_shows_no_effect(tables)
    assert voucher_readout.the_check(tables).verdict == voucher_readout.NO_EFFECT
    the_rule_for_vouchers_passes_its_test(tables)
    assert voucher_rule.checks(tables)[voucher_rule.THE_RULE].passed
    the_simple_order_is_no_longer_ahead(tables)
    assert not voucher_rule.checks(tables)[voucher_rule.LIKELY_TO_RESPOND].passed
    # And a score that misses its first pass line as well, on a fresh copy.
    fresh = copy.deepcopy(saved)
    the_score_misses_its_first_pass_line(fresh)
    assert not discount_score.the_check(fresh).bought_anyway.holds


def test_the_caution_of_step_3_1_is_written_under_the_condition_of_its_own_page(
    saved, tables, real_page
):
    """The page of step 3.1 carries a caution where the two groups of the test count as
    alike and a single fact lies far from zero. This page says "with a caution" under the
    same condition, and not otherwise."""
    assert voucher_page.is_cautioned(saved, voucher_readout.the_check(saved))
    with_a_caution = "([step 3.1](voucher_test.md), with a caution; paper:"
    assert with_a_caution in in_one_line(real_page)
    # A made-up read-out in which no fact lies far from zero.
    for row in tables["discount_balance"]:
        if row["difference_in_standard_errors"] is not None:
            row["difference_in_standard_errors"] = math.copysign(
                min(abs(row["difference_in_standard_errors"]), 1.0),
                row["difference_in_standard_errors"],
            )
    assert not voucher_page.is_cautioned(tables, voucher_readout.the_check(tables))
    without = in_one_line(retailer_test_page.render(tables))
    assert "([step 3.1](voucher_test.md); paper:" in without
    assert "with a caution" not in without
    # Nothing else on the page changes with it.
    assert without.replace(
        "([step 3.1](voucher_test.md);", "([step 3.1](voucher_test.md), with a caution;"
    ) == in_one_line(real_page)


# ----------------------------------------------------------------------------------------
# 5. The page reads as a design on paper
# ----------------------------------------------------------------------------------------


def test_the_page_says_first_that_it_is_a_design_on_paper_and_that_nothing_is_sent(real_page):
    text = in_one_line(real_page)
    first = text[: text.index("**Why a test.**")]
    assert (
        "**This page is a design on paper. The project runs no test:** it has no customers, "
        "offers no discount and sends nothing to anybody."
    ) in first
    assert "This is how a retailer with customers of its own would run it." in first
    # Why the data is not enough, in the words of the limits of the discount score.
    assert (
        "H&M's data never says who was offered a discount, so it cannot show what a discount "
        "changes. Only a test in which chance decides who is offered one can."
    ) in first
    # Nothing on the page speaks as somebody who is about to do it: no "we" and no "will",
    # and no word for something that is sent.
    lowered = f" {text.lower()} "
    for word in (
        " we ",
        " our ",
        " us ",
        " will ",
        " plan ",
        " planned ",
        "e-mail",
        "email",
        "newsletter",
        "campaign",
        "message",
        "send ",
        "sent ",
    ):
        assert word not in lowered, word
    assert lowered.count("sends nothing to anybody") == 1
    # Whose project it is, and that H&M has no part in it.
    assert text.endswith(
        "A personal project on H&M's public competition data. H&M has no part in it."
    )


def test_the_page_names_no_size_of_a_discount_and_no_currency(real_page):
    text = in_one_line(real_page)
    assert (
        "**The offer.** One discount for everybody who is drawn, of a size that a person decides."
        in text
    )
    for sign in "$€£¥":
        assert sign not in real_page
    lowered = text.lower()
    for word in ("dollar", "euro", "usd", "eur ", "percent off", "% off", "coupon"):
        assert word not in lowered, word
    # Every percentage on the page is a share of customers who bought, or of buyers more:
    # the four of the table.
    assert re.findall(r"[0-9.]+%", real_page) == ["1.3%", "27%", "7.3%", "3.5%"]
    # Money is the retailer's to count, and the page says so.
    assert "The retailer counts that in its own money." in text
    assert "**A rise in buyers is no gain by itself.**" in text


def test_another_shops_test_is_named_as_that_and_kept_out_of_the_arithmetic(saved, real_page):
    text = in_one_line(real_page)
    why = text[text.index("**Why a test.**") : text.index("## The design")]
    customers = voucher_rule.checks(saved)[voucher_rule.THE_RULE].customers
    assert customers == saved["discount_effect"][0]["customers"]
    assert "On another shop's real test, where a voucher did raise the response" in why
    assert f"[DESCN]({voucher_page.PAPER}), KDD 2022" in why
    assert voucher_page.PAPER == "https://arxiv.org/abs/2207.09920"
    assert (
        "a yes or no rule could not be told from a random choice with "
        f"{customers:,} customers, and a simple order by who responds came out ahead of it "
        "([step 3.2](voucher_rule.md))."
    ) in why
    assert (
        "That shop says nothing about H&M's customers, only that a rule needs a large test "
        "of its own."
    ) in why
    # No figure and no word of that shop stands anywhere else on the page.
    rest = text[text.index("## The design") :]
    assert f"{customers:,}" not in rest
    assert "voucher" not in rest.replace("voucher_test.md", "").lower()
    assert "shop" not in rest.lower()


def test_what_has_to_be_said_of_the_score_is_said(real_page):
    text = in_one_line(real_page)
    assert (
        "The [discount score](discount_score.md) passed one of its two pass lines and missed "
        "the other, so a yes is a hint for a person and no finding that a discount works."
    ) in text


def test_the_design_is_the_one_of_the_decisions_page(real_page):
    """The page has room for the design alone, and the decisions page has each choice with
    its reason. The two have to describe the same test."""
    design = part_of(real_page, "## The design")
    fixed = part_of(real_page, "## What is fixed, and what the test cannot say")
    decisions = the_decisions()
    # Who is drawn, and that the list comes first.
    assert "**Who.** Every customer of the week's list, once." in design
    assert "The list and each yes or no are fixed before the draw." in design
    assert "**Who is in the test: every customer of the week's list, once.**" in decisions
    assert "the score and each yes or no are fixed before the draw" in decisions
    # The draw.
    assert (
        "**The draw.** Inside each answer chance alone decides: one in two of the customers "
        "with a yes is offered the discount, and one in ten of those with a no. The others "
        "are held back and get no offer."
    ) in design
    assert "**The draw: chance alone decides, inside each answer.**" in decisions
    assert (
        "One in two of the customers with a yes is offered the discount, and one in ten of "
        "those with a no."
    ) in decisions
    # What is counted, and who counts.
    assert (
        "**Counted.** Whether a customer bought at least one piece in the week of the test, "
        "a week without a price cut for everybody. Everybody drawn counts, whether they "
        "used the offer or not."
    ) in design
    assert (
        "**What is counted: whether a customer bought at least one piece in the week of the test.**"
    ) in decisions
    assert "Everybody who was drawn counts, whether they used the offer or not." in decisions
    # What is shown next to it. The four weeks are those of "steady" in step 3.3.
    assert retailer_test_page.WEEKS_AFTER == discount_score.STEADY_WEEKS_LATER == 4
    assert (
        "**Shown next to it.** Pieces bought, what the customers paid after the discount, "
        "and the purchases of the four weeks after."
    ) in design
    assert 'They are the four weeks that step 3.3 used for "steady".' in decisions
    # The check: the balance first, one reading, and everything written down first.
    assert "**The balance first:**" in fixed
    assert "**The check has three steps, and the balance comes first.**" in decisions
    assert f"a standardised difference of at most {voucher_readout.BALANCE_LINE}" in decisions
    assert "**One reading**, when the week and the four weeks after it are over" in fixed
    assert "**One reading, and everything written down before the first offer.**" in decisions
    assert (
        "**Written down first:** the customers, the draw, the questions, the ranges and the "
        "words of every verdict."
    ) in fixed
    # What the test answers for.
    assert (
        "**One discount, one week, one season, one retailer's customers:** the test answers "
        "for nothing else."
    ) in fixed
    # The words of every verdict stand on the decisions page, which the page sends to.
    for verdict in (
        "The offered and the held-back customers are not alike",
        "The offer raised the share of buyers among the customers with a yes",
        "The offer lowered the share of buyers among the customers with a yes",
        "The test shows no effect of the offer on the customers with a yes",
        "A discount is better spent on a yes than on a no",
        "A discount is better spent on a no than on a yes",
        "The test cannot tell a yes from a no",
    ):
        assert f'"{verdict}"' in decisions, verdict
    assert (
        'Every choice and the arithmetic: [decisions.md](decisions.md), "Step 3.3, second half".'
    ) in in_one_line(real_page)


def test_every_link_of_the_page_leads_somewhere(real_page):
    targets = re.findall(r"\]\(([^)]+)\)", real_page)
    assert targets.count(voucher_page.PAPER) == 1
    for target in targets:
        if target != voucher_page.PAPER:
            assert (ROOT / "docs" / target).is_file(), target
    # The pages of the four steps that the design leans on, and the decisions.
    assert set(targets) - {voucher_page.PAPER} == {
        "discount_score.md",
        "voucher_test.md",
        "voucher_rule.md",
        "final_list.md",
        "decisions.md",
    }


# ----------------------------------------------------------------------------------------
# 6. The pages typed by hand
# ----------------------------------------------------------------------------------------


def test_the_decisions_page_tells_the_step_and_marks_whose_choice_each_one_is():
    decisions = (ROOT / "docs" / "decisions.md").read_text(encoding="utf-8")
    assert decisions.index("### During stage 3") < decisions.index(THE_STEP)
    assert decisions.index(THE_STEP) < decisions.index(AFTER_THE_STEP)
    part = the_decisions()
    assert "**The project does not run that test.**" in part
    assert "it sends nothing to anybody: the page is a design on paper" in part
    assert "**This step looks at no data anew.**" in part
    assert "The page of the step is [retailer_test.md](retailer_test.md): code wrote it." in part
    # Every row is dated by the day of the step and says who decided.
    lines = decisions.splitlines()
    start = next(n for n, line in enumerate(lines) if line.startswith(THE_STEP))
    end = next(n for n, line in enumerate(lines) if line.startswith(AFTER_THE_STEP))
    rows = [line for line in lines[start:end] if line.startswith("| ") and "Dec 2026" in line[:15]]
    assert len(rows) == 20
    assert all(row.startswith("| 30 Dec 2026 | **") for row in rows)
    by = [cells_of(row)[-1] for row in rows]
    assert set(by) == {"Claude", "Claude, the owner can change it", "Claude, by the owner's rule"}
    # The choices of the design are the owner's to change, and the row that lists them says so.
    assert by.count("Claude, the owner can change it") == 12
    owners = next(row for row in rows if "**What the owner can change.**" in row)
    for choice in (
        "The two questions and their order.",
        "Who is in the test and the two shares of the draw.",
        "The 95 percent and the four of five.",
        "Whether the second question is asked in proportion.",
        "The limit of one page.",
    ):
        assert choice in owners, choice
    # The three that follow from a rule of the owner: nothing is sent, a person decides the
    # size of a discount, and another shop's data is kept apart and named.
    ruled = [row for row in rows if row.endswith("| Claude, by the owner's rule |")]
    assert len(ruled) == 3
    assert "**The page is a design on paper, and its first sentence says so.**" in ruled[0]
    assert "**The offer has no size on the page.**" in ruled[1]
    assert "**The other shop is named as what a real test showed elsewhere" in ruled[2]
    # No chart, no table in the warehouse and no row in the table of the tests.
    assert "**No chart, no table in BigQuery, and no row in the table of the tests.**" in part
    assert "here nothing was judged" in part


def test_what_the_decisions_page_says_of_the_figures_is_worked_out_again(saved, sides):
    yes, no = sides
    part = the_decisions()
    list_customers = saved["final_list_totals"][0]["customers"]
    assert (
        f"With the customers of the final list that is {yes.offered:,} offered and "
        f"{yes.held_back:,} held back with a yes, and {no.offered:,} offered and "
        f"{no.held_back:,} held back with a no."
    ) in part
    assert (
        f"the customers with a yes are the small group, {yes.customers:,} of {list_customers:,}"
    ) in part
    assert no.customers // yes.customers == 25
    assert "The customers with a no are more than 25 times as many" in part
    # The stand-ins and what one week would find.
    assert (
        f"{as_percent(yes.buys)} of the customers with a yes bought in their week, and "
        f"{as_percent(no.buys)} of those with a no."
    ) in part
    yes_rise = smallest_rise_by_scipy(yes.buys, yes.offered, yes.held_back)
    no_rise = smallest_rise_by_scipy(no.buys, no.offered, no.held_back)
    assert (
        f"one week would find a rise of {as_points(yes_rise)} points among the customers with "
        f"a yes, which is {more_buyers(yes_rise / yes.buys)} more buyers, and a rise of "
        f"{as_points(no_rise)} points among those with a no, which is "
        f"{more_buyers(no_rise / no.buys)} more buyers."
    ) in part
    assert (
        f"about {retailer_test_page.about(yes.held_back * yes.buys)} of its "
        f"{yes.held_back:,} held-back customers buy in a week."
    ) in part
    # The second question, with and without something for the customers with a no.
    nothing_for_a_no = smallest_factor_by_scipy(yes, no)
    a_fifth_more = smallest_factor_by_scipy(yes, no, 1.2)
    assert (
        f"about {nothing_for_a_no:.1f} times the lift among those with a no: "
        f"{nothing_for_a_no:.2f} if the offer does nothing for the customers with a no, and "
        f"{a_fifth_more:.2f} if it brings a fifth more buyers there."
    ) in part
    assert (
        "With four times as many customers the side with a yes would find a rise half as large."
        in part
    )
    # Why in proportion: how much more often the customers with a no buy on their own.
    times = no.buys / yes.buys
    assert (
        f"By the stand-ins the customers with a no buy {times:.1f} times as often on their "
        "own as those with a yes."
    ) in part
    assert f"would then add {times:.1f} times as many percentage points" in part
    # Other shares for the customers with a no.
    twenty = replace(no, offered_one_in=20)
    fifty = replace(no, offered_one_in=50)
    assert (
        "with one in twenty offered the test would find "
        f"{more_buyers(twenty.more_buyers)} more buyers among them, and with one in fifty "
        f"{more_buyers(fifty.more_buyers)}, and the second question would need a factor of "
        f"{smallest_factor_by_scipy(yes, twenty):.2f} and of "
        f"{smallest_factor_by_scipy(yes, fifty):.2f}."
    ) in part
    assert (
        f"about {retailer_test_page.about(no.offered * no.buys)} of the {no.offered:,} offered "
        "customers with a no would have bought anyway, and about "
        f"{retailer_test_page.about(fifty.offered * fifty.buys)} with one in fifty"
    ) in part
    # The other shop: one figure, and it is the number of its customers.
    customers = voucher_rule.checks(saved)[voucher_rule.THE_RULE].customers
    assert f"could not be told from a random choice with {customers:,} customers" in part
    assert "It names the paper, DESCN (KDD 2022)" in part
    assert "No figure of that shop goes into the arithmetic." in part


def test_every_figure_that_a_page_typed_by_hand_repeats_stands_on_the_page(real_page):
    """The front page and the status repeat figures of the design. Each of them stands on
    the page that code writes, so nobody typed a figure that the tables do not give. The
    decisions page also has the figures of the choices that were not made: a test above
    works those out again."""
    on_the_page = set(FIGURE.findall(in_one_line(real_page)))
    assert on_the_page == {
        "181,669",
        "37,400",
        "18,700",
        "955,132",
        "95,513",
        "859,619",
        "1.3%",
        "7.3%",
        "27%",
        "3.5%",
    }
    front = piece_of(text_of("README.md"), ON_THE_FRONT_PAGE, AFTER_IT_ON_THE_FRONT_PAGE)
    status = text_of("CLAUDE.md")
    found = piece_of(
        status, "- Found in the second half of step 3.3", "- The code of step 3.3, second half"
    )
    for name, piece in (("README.md", front), ("CLAUDE.md", found)):
        typed = set(FIGURE.findall(piece))
        assert len(typed) >= 5, f"{name} names hardly any figure of the design"
        assert sorted(typed - on_the_page) == [], name
    # The decisions page: the figures of the page, those of the choices that were not made,
    # the customers of the final list, the month's free reading and the first drafts.
    typed = set(FIGURE.findall(the_decisions()))
    assert on_the_page - {"955,132"} <= typed
    assert typed - on_the_page == {"992,532", "4.8%", "7.6%", "6,900", "1,400", "1,024", "1,100"}


def test_the_front_page_tells_the_design_and_leads_to_the_page(saved, sides, real_page):
    yes, no = sides
    front_page = (ROOT / "README.md").read_text(encoding="utf-8")
    front = piece_of(in_one_line(front_page), ON_THE_FRONT_PAGE, AFTER_IT_ON_THE_FRONT_PAGE)
    assert "[the design of the test](docs/retailer_test.md)" in front
    assert (
        "The project runs no test: it has no customers, offers no discount and sends nothing "
        "to anybody."
    ) in front
    assert "the discount score passed one of its two pass lines and missed the other" in front
    assert "the voucher test of another shop says nothing about H&M's customers" in front
    assert (
        "one in two of the customers with a yes is offered a discount, and one in ten of "
        "those with a no. The others are held back and get no offer"
    ) in front
    assert (
        "The second is asked in proportion, because customers with a no buy "
        f"{no.buys / yes.buys:.1f} times as often on their own."
    ) in front
    assert (
        f"{yes.offered:,} customers with a yes would be offered the discount and "
        f"{yes.held_back:,} held back."
    ) in front
    assert (
        f"Over the {discount_score.LIVE_WEEKS} weeks of the score's test, "
        f"{as_percent(yes.buys)} of the customers with a yes bought in their week."
    ) in front
    assert (
        f"one week would find a rise of {as_points(yes.smallest_rise)} points, which is "
        f"{more_buyers(yes.more_buyers)} more buyers, in four of five such tests"
    ) in front
    assert (
        f"Among the customers with a no it would find {more_buyers(no.more_buyers)} more buyers."
    ) in front
    customers = voucher_rule.checks(saved)[voucher_rule.THE_RULE].customers
    assert f"where {customers:,} customers were not enough to judge a rule" in front
    assert "The page names no size of a discount, which stays a person's decision." in front
    assert "whether an offer pays is counted in a retailer's own money" in front
    # The paragraph follows the one on the final list, whose customers it uses.
    assert front_page.index("**The final list puts the three answers into one table.**") < (
        front_page.index(ON_THE_FRONT_PAGE)
    )
    # The page is on the three lists of pages, and the walkthrough among the guides.
    lines = front_page.splitlines()
    assert "[the test a retailer should run](docs/retailer_test.md) ·" in lines
    assert "[The test a retailer should run](docs/retailer_test.md)" in front_page
    assert "[Walkthrough of stage 3](docs/walkthroughs/stage_3.md)" in front_page
    assert front_page.count("(docs/retailer_test.md)") == 4
    # The status block at the top, which is a quotation: every line starts with a mark.
    at_the_top = " ".join(line.removeprefix(">").strip() for line in lines if line.startswith(">"))
    assert (
        "The discount part ends with the design of the test that a retailer would have to "
        "run, on one page: only a test in which chance decides who is offered a discount can "
        "show what a discount changes. The project itself runs no test and sends nothing to "
        "anybody."
    ) in at_the_top
    # The roadmap: the stage is done. The row of step 3.2 in the table of the tests, which
    # the roadmap had said to follow in January 2027, was written on 30 Dec 2026 as well.
    stage = [line for line in lines if line.startswith("| 3. Who needs a discount")]
    assert len(stage) == 1
    assert cells_of(stage[0])[1] == (
        "Test read-out, a yes or no targeting rule and the design of a test"
    )
    assert cells_of(stage[0])[2].startswith(
        "Done on 30 Dec 2026. Done: the read-out of a real voucher test"
    )
    assert "apart from one row" not in stage[0]
    assert stage[0].endswith(
        "Done as well: [the design of the test](docs/retailer_test.md) that a retailer would "
        "have to run, on one page. The project itself runs no test and sends nothing to "
        "anybody |"
    )


def test_the_status_tells_the_step_and_keeps_its_parts_in_order(saved, sides):
    yes, no = sides
    status = text_of("CLAUDE.md")
    heads = (
        "- Done: step 3.3, second half",
        "- **Say this wherever the design of the test is shown",
        "- The design of the test, as the page has it.",
        "- Found in the second half of step 3.3",
        "- The code of step 3.3, second half:",
        "- Since 28 Dec 2026 GitHub's checks build the sample",
    )
    places = [status.index(head) for head in heads]
    assert places == sorted(places)
    assert all(status.count(head) == 1 for head in heads)
    assert status.index("- The row of step 3.2 in the table of the tests:") < places[0]
    assert "In progress: step 3.3" not in status
    # Done: what the step is, and that it is a design on paper.
    done = piece_of(status, heads[0], heads[1])
    assert 'on 30 Dec 2026, started by the owner\'s "continue" of that day' in done
    assert "**The step has no test and no verdict, and it brings no result from data**" in done
    assert (
        "**The project runs no test.** It has no customers, it offers no discount, and it "
        "sends nothing to anybody."
    ) in done
    assert "`docs/retailer_test.md` is the page of the step. It has no chart" in done
    assert "**Stage 3 is finished:** `docs/walkthroughs/stage_3.md` is the walkthrough." in done
    assert "The row of step 3.2 in the table of the tests was written later on that day." in done
    assert "The step read nothing in BigQuery and stored nothing" in done
    # What has to be said wherever the design is shown.
    say_this = piece_of(status, heads[1], heads[2])
    assert (
        "it is a design on paper, and the project runs no test and sends nothing to anybody.**"
    ) in say_this
    assert "Name no size of a discount: a person decides that." in say_this
    assert "passed one of its two pass lines and missed the other" in say_this
    # The design, as on the page.
    design = piece_of(status, heads[2], heads[3])
    assert (
        "one in two of the customers with a yes is offered the discount, and one in ten of "
        "those with a no"
    ) in design
    assert "the method of Katz, Baptista, Azen and Pike, Biometrics 1978" in design
    assert "The check has three steps, and the balance comes first." in design
    # Found: every figure, worked out again.
    found = piece_of(status, heads[3], heads[4])
    assert (
        f"{yes.customers:,} customers have a yes: {yes.offered:,} would be offered the discount "
        f"and {yes.held_back:,} held back. Of the {no.customers:,} customers with a no, "
        f"{no.offered:,} would be offered it and {no.held_back:,} held back."
    ) in found
    assert (
        f"Over the {discount_score.LIVE_WEEKS} live weeks {as_percent(yes.buys)} of the "
        f"customers with a yes bought in their week and {as_percent(no.buys)} of those with a "
        f"no, so the customers with a no buy {no.buys / yes.buys:.1f} times as often on their "
        "own."
    ) in found
    yes_rise = smallest_rise_by_scipy(yes.buys, yes.offered, yes.held_back)
    no_rise = smallest_rise_by_scipy(no.buys, no.offered, no.held_back)
    assert (
        f"One week would find a rise of {as_points(yes_rise)} points among the customers with "
        f"a yes, which is {more_buyers(yes_rise / yes.buys)} more buyers, and a rise of "
        f"{as_points(no_rise)} points among those with a no, which is "
        f"{more_buyers(no_rise / no.buys)} more buyers."
    ) in found
    assert (
        f"About {retailer_test_page.about(yes.held_back * yes.buys)} of the "
        f"{yes.held_back:,} held-back customers with a yes buy in a week."
    ) in found
    assert (
        "The second question is settled only if the offer lifts buying about "
        f"{smallest_factor_by_scipy(yes, no):.1f} times as much for a yes as for a no."
    ) in found
    customers = voucher_rule.checks(saved)[voucher_rule.THE_RULE].customers
    assert f"where {customers:,} customers were not enough to judge a rule" in found
    # The code: what guards the page, and how long it may be.
    code = piece_of(status, heads[4], heads[5])
    assert "`src/retail/reports/retailer_test_page.py` is all of it." in code
    assert f"The page also refuses to grow past {retailer_test_page.MOST_WORDS} words" in code
    assert "It has no row in the table of the tests: nothing was judged." in code
    for setting in (
        "YES_OFFERED_ONE_IN",
        "NO_OFFERED_ONE_IN",
        "FOUND_IN",
        "WEEKS_AFTER",
        "MOST_WORDS",
    ):
        assert f"`{setting}`" in code and hasattr(retailer_test_page, setting)
    # How the page is written, and the rule that goes with it.
    assert (
        "**A sixteenth page, `docs/retailer_test.md`, is written from the saved tables as "
        "well, since the second half of step 3.3:** `python -m "
        "retail.reports.retailer_test_page`."
    ) in status
    assert (
        "- The design of the test of step 3.3 is a design on paper, and code writes its page. "
        "Never type into `docs/retailer_test.md`."
    ) in status
    # The checks: the status says how the page is tested.
    checks = piece_of(
        status,
        "The page of the test design of step 3.3, second half, is tested in "
        "`tests/test_retailer_test_page.py`.",
        "`docs/erd.md` has two pictures",
    )
    assert f"at most {retailer_test_page.MOST_WORDS} words long" in checks
    assert "about 80 of 100 made-up tests, and with no real rise in about 2.5 of 100" in checks
    assert "run `uv run python -m retail.reports.retailer_test_page`" in checks
    assert (
        "`README.md`, this file, `docs/decisions.md` and `docs/walkthroughs/stage_3.md`"
    ) in checks


def test_the_design_page_and_the_how_to_follow_the_step():
    design = text_of("docs/design.md")
    assert (
        "The second half was read on 30 Dec 2026 as: one page, "
        "[retailer_test.md](retailer_test.md), that says whom a retailer would draw by chance"
    ) in design
    assert "It is a design on paper: the project runs no test and sends nothing to anybody." in (
        design
    )
    assert '[decisions.md](decisions.md) has each choice under "Step 3.3, second half"' in design
    how_to = text_of("docs/result_tables.md")
    assert (
        "**Write the design of a test.** `retailer_test_page.py` reads the saved totals" in how_to
    )
    assert "uv run python -m retail.reports.retailer_test_page" in how_to
    # The ideas that came up in the step wait on the page of ideas, in words and without a
    # figure: the page of ideas is typed by hand and no test compares its figures.
    ideas = text_of("docs/improvements.md")
    noted = ideas[ideas.index("Noted in step 3.3, second half, the design of a test:") :]
    assert FIGURE.findall(noted) == []
    for idea in (
        "- A test over several weeks.",
        "- The voucher test read in proportion.",
        "- Several sizes of a discount.",
        "- A line in money.",
        "- The page printed by a job.",
    ):
        assert idea in noted, idea
    assert '"The effect counted as a share, not in points"' in noted
    assert "- The effect counted as a share, not in points." in ideas


def steps_in_the_walkthrough() -> dict[str, str]:
    """The part of the walkthrough on each step of the stage, by the page of the step."""
    walkthrough = text_of(WALKTHROUGH)
    headings = (*STEPS_OF_THE_WALKTHROUGH.values(), AFTER_THE_STEPS)
    return {
        page: piece_of(walkthrough, heading, headings[place + 1])
        for place, (page, heading) in enumerate(STEPS_OF_THE_WALKTHROUGH.items())
    }


def test_the_walkthrough_of_stage_3_tells_the_four_steps_and_what_is_still_open(saved, sides):
    """The walkthrough sums up the four steps of the stage. So it sends its reader to the
    page of each step and to the decisions, it gives the verdict of each of the three tests
    as the saved tables give it, and every figure of a step stands on the page of that step."""
    walkthrough = text_of(WALKTHROUGH)
    for page_of_a_step in STEPS_OF_THE_WALKTHROUGH:
        assert f"(../{page_of_a_step.removeprefix('docs/')})" in walkthrough
    assert "(../decisions.md#during-stage-3)" in walkthrough
    assert "(../project_tests.md)" in walkthrough
    # The four steps are told one after the other, in the order in which they were built.
    headings = (*STEPS_OF_THE_WALKTHROUGH.values(), AFTER_THE_STEPS)
    places = [walkthrough.index(heading) for heading in headings]
    assert places == sorted(places)
    table = piece_of(walkthrough, "## The four steps", "## What exists now")
    for row in (
        "| 3.1 | The read-out of a real voucher test of another shop | 28 Dec 2026 |",
        "| 3.3, first half | A discount score for H&M's customers, with a yes or a no, and "
        "its test | 28 Dec 2026 |",
        "| 3.2 | A yes or no rule for vouchers, made from the voucher test and judged on its "
        "customers | 29 Dec 2026 |",
        "| 3.3, second half | The one-page design of the test a retailer should run | "
        "30 Dec 2026 |",
    ):
        assert row in table, row
    steps = steps_in_the_walkthrough()
    # The verdict of each of the three tests, as its check gives it from the saved tables.
    verdicts = {
        "docs/voucher_test.md": voucher_readout.the_check(saved).verdict,
        "docs/discount_score.md": discount_score.the_check(saved).verdict,
        "docs/voucher_rule.md": voucher_rule.the_check(saved).verdict,
    }
    assert list(verdicts.values()) == [
        voucher_readout.RAISED,
        discount_score.DOES_NOT_PASS,
        voucher_rule.CANNOT_TELL,
    ]
    for page_of_a_step, said in steps.items():
        if page_of_a_step in verdicts:
            assert f"**{verdicts[page_of_a_step]}.**" in said, page_of_a_step
        # Every figure of the part stands on the page of its step.
        on_the_page = set(FIGURE.findall((ROOT / page_of_a_step).read_text(encoding="utf-8")))
        figures = set(FIGURE.findall(said))
        assert len(figures) >= 3, f"the part on {page_of_a_step} names hardly any figure"
        assert sorted(figures - on_the_page) == [], page_of_a_step
    # Three questions were put to a test: one passed with a caution, and two did not pass.
    assert (
        "Three questions were put to a test in it. One passed with a caution, and two did not pass."
    ) in walkthrough
    assert voucher_page.is_cautioned(saved, voucher_readout.the_check(saved))
    assert "One caution goes with it." in steps["docs/voucher_test.md"]
    assert not discount_score.the_check(saved).passes
    assert (
        "It passed one of its two pass lines and missed the other."
        in steps["docs/discount_score.md"]
    )
    assert not voucher_rule.the_check(saved).passed
    assert voucher_rule.the_check(saved).needs_a_caution
    assert "A caution goes with it." in steps["docs/voucher_rule.md"]
    assert "**The simple order came out ahead of the rule.**" in steps["docs/voucher_rule.md"]
    # The last step has no verdict, and its part says what it is.
    design = steps["docs/retailer_test.md"]
    yes, no = sides
    assert "The page names no size of a discount: a person decides that." in design
    assert "The step brings no result." in design
    assert "The project runs no test" in design
    assert (
        f"{yes.customers:,} customers have a yes, so {yes.offered:,} would be offered the "
        f"discount and {yes.held_back:,} held back."
    ) in design
    assert (
        f"one week would find a rise of {as_points(yes.smallest_rise)} points, which is "
        f"{more_buyers(yes.more_buyers)} more buyers, in four of five such tests"
    ) in design
    assert (
        f"where {as_percent(no.buys)} bought in their week, the test would find "
        f"{more_buyers(no.more_buyers)} more buyers"
    ) in design
    assert f"buy {no.buys / yes.buys:.1f} times as often on their own" in design
    # Nothing is sent, and the other shop says nothing about H&M's customers.
    assert "**Nothing is sent to anybody.** The project has no customers." in walkthrough
    assert (
        "It proves the method and says nothing about H&M's customers."
        in (steps["docs/voucher_test.md"])
    )
    assert "[DESCN](https://arxiv.org/abs/2207.09920) (KDD 2022)" in walkthrough
    # What was still open: the row of step 3.2 in BigQuery, and the owner's answer on the
    # score. The row came to BigQuery with the load of 31 Dec 2026, and the list says so.
    still_open = piece_of(walkthrough, "## What is still open", "## Words used in this stage")
    assert "**The row of step 3.2 is in BigQuery since 31 Dec 2026.**" in still_open
    assert (
        "Code wrote the row of the test of step 3.2 in the table of all tests on 30 Dec 2026."
    ) in still_open
    assert 'its outcome is "failed"' in still_open
    assert "BigQuery got the row when the table was loaded again." in still_open
    assert "**How to go on with the discount score.**" in still_open
    assert "Until the owner answers, it stays as it was tested." in still_open
    assert "before about 24 Mar 2027" in still_open


def test_what_the_walkthrough_counts_is_counted_again(saved):
    """The walkthrough says how many result tables and data checks the stage added. The
    tables are counted from the lists of the print job, and the checks add up to the number
    that the status gives."""
    walkthrough = text_of(WALKTHROUGH)
    exists = piece_of(walkthrough, "## What exists now", "## See it yourself")
    tables_of_the_stage = [
        len(table_set.tables) for table_set in (VOUCHER_TEST, DISCOUNT_SCORE, VOUCHER_RULE)
    ]
    assert tables_of_the_stage == [3, 6, 6]
    assert len(FINAL_LIST.tables) == 6
    assert (
        "**15 more result tables**, 78 in all with the six of the final list: three of step "
        "3.1, six of the discount score and six of step 3.2."
    ) in exists
    assert (
        "**855 data checks.** Stage 4 ended with 541. Step 3.1 added 40, the discount score "
        "54 and step 3.2 added 82. The others belong to stage 5."
    ) in exists
    # The status gives the same numbers where it tells each step.
    status = text_of("CLAUDE.md")
    for said in (
        "116 new checks, 541 in all",
        "40 new checks, 581 in all",
        "54 new checks, 635 in all",
        "102 new checks, 737 in all",
        "36 new checks, 773 in all",
        "82 new checks, 855 in all",
        "which makes 78 result tables",
    ):
        assert said in status, said
    assert 541 + 40 + 54 + 102 + 36 + 82 == 855
    # The pages of the stage and their charts.
    assert (
        "[The voucher test](../voucher_test.md) is the page of step 3.1, with four charts. "
        "[The discount score](../discount_score.md) is the page of the first half of step "
        "3.3, with five charts. [The yes or no rule for vouchers](../voucher_rule.md) is the "
        "page of step 3.2, with six charts. The design of the test has no chart."
    ) in exists
    for folder, charts in (("voucher_test", 4), ("discount_score", 5), ("voucher_rule", 6)):
        drawn = list((ROOT / "reports" / folder / "charts").glob("*.png"))
        assert len(drawn) == charts, folder
    # What the walkthrough says in words about the size of the voucher test.
    random_part, targeted_part = saved["discount_effect"]
    assert (
        f"The part of the test in which chance decided has {random_part['customers']:,} "
        f"customers, and the part in which the shop chose has {targeted_part['customers']:,}."
    ) in exists
