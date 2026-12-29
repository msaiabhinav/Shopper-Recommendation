"""Step 3.2: the page of the yes or no rule for vouchers, written from made-up tables.

The page of the step (docs/voucher_rule.md) is written by code, from the six result tables
of the step. The code was written before those tables were built from the real test, so it
has a sentence for every outcome of the check. These tests write the page from made-up
tables for each outcome:

- the rule finds the customers for whom a voucher does more, it picks those for whom a
  voucher does less, or the range of the check holds zero
- the answer of the rule hangs together with who got a voucher: beyond the line, which
  fails step one, or within the line and beyond chance, which is a caution
- the rule cannot be judged, because an answer is too small to be shown, because nobody is
  without a voucher, or because nobody is in the test
- a tenth or another order is not shown, the voucher lowered the response, the rule keeps
  more than all or less than nothing of what vouchers add

They change a figure of the tables on purpose, one at a time, and the page has to refuse to
be written each time. They write the page from the tables of the made-up voucher tests of
the test bench, as the second calculation of tests/test_voucher_rule.py gives them: that
file makes sure that dbt builds the same tables. They work the figures of the page out a
second time, compare the rules on the page with the decisions page, and draw every chart
for every outcome.

The made-up tables feed no result, no chart and no example of the project.
"""

from __future__ import annotations

import copy
import math
import re
import struct
from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path

import pytest
from scipy.stats import norm
from test_voucher_readout import counted
from test_voucher_rule import (
    RUN_ON,
    WORLDS,
    a_group,
    second_calculation,
    the_check_row,
)

from retail.discount import rule_plan, voucher_test
from retail.discount.voucher_test import Published
from retail.reports import (
    charts,
    final_charts,
    groups_charts,
    judged_charts,
    lists_charts,
    markdown_charts,
    model_charts,
    moves_charts,
    ranked_charts,
    replay_charts,
    score_charts,
    target_charts,
    voucher_charts,
    voucher_page,
    voucher_rule,
    voucher_rule_charts,
    voucher_rule_page,
)
from retail.reports.answers import SMALLEST_GROUP, VOUCHER_RULE
from retail.reports.findings import REPOSITORY, FindingsError
from retail.reports.groups_charts import NOT_SHOWN
from retail.reports.voucher_readout import BALANCE_LINE, newcombe_range, wilson_range
from retail.reports.voucher_rule import (
    CANNOT_SAY,
    CANNOT_TELL,
    FINDS,
    LIKELY_TO_RESPOND,
    NOT_ALIKE,
    RULES,
    THE_RULE,
    TWO_MODELS,
    WRONG_WAY,
    X_LEARNER,
)

ROOT = Path(__file__).parents[1]
PNG_START = b"\x89PNG\r\n\x1a\n"
MINUS = "\u2212"
# A run on GitHub has a number. The made-up tables come from no run.
NO_RUN = "1"
VERDICTS = (FINDS, WRONG_WAY, CANNOT_TELL, NOT_ALIKE, CANNOT_SAY)

TITLE = "# Who gets a voucher: a yes or no rule, tried on a real test"
HEADINGS = [
    "## In short",
    "## The rules were written first",
    "## How the rule is made",
    "## Step one of the check: does the answer hang together with who got a voucher?",
    "## The customers with a yes and the customers with a no",
    "## Step two of the check: does a voucher do more for the customers with a yes?",
    "## What the rule saves and keeps",
    "## Tenth by tenth: where another line would lie",
    "## The two other orders, next to the rule",
    "## Three readings of the caution of step 3.1",
    "## What this page cannot say",
    "## What the owner of the project can change",
    "## What comes next",
    "## How this page is made",
]

Row = dict[str, object]
Tables = dict[str, list[Row]]
# A group of made-up customers: those with a voucher, how many of them responded, those
# without one, and how many of them responded.
Counts = tuple[int, int, int, int]
# An order of the customers: ten groups, one for each tenth, the highest scores first.
Order = tuple[Counts, ...]


# ----------------------------------------------------------------------------------------
# Made-up tables
# ----------------------------------------------------------------------------------------

# Ten groups of made-up customers. In the first five a voucher does much, in the others
# little. Every made-up order of the default world holds these ten groups, so every order
# is about the same customers, as on the real test.
GROUPS: Order = (
    (1000, 90, 1000, 30),
    (1000, 80, 1000, 30),
    (1000, 70, 1000, 30),
    (1000, 60, 1000, 30),
    (1000, 55, 1000, 30),
    (1000, 40, 1000, 35),
    (1000, 36, 1000, 34),
    (1000, 34, 1000, 34),
    (1000, 30, 1000, 32),
    (1000, 28, 1000, 30),
)


def in_order(*places: int) -> Order:
    """The ten groups in another order: what another order of the customers would find."""
    assert sorted(places) == list(range(1, 11))
    return tuple(GROUPS[place - 1] for place in places)


def halves(with_a_yes: Counts, with_a_no: Counts | None = None) -> Order:
    """An order whose first five tenths are alike, and whose last five are alike."""
    return (with_a_yes,) * 5 + (with_a_yes if with_a_no is None else with_a_no,) * 5


def added(groups: Order) -> Counts:
    return tuple(sum(group[place] for group in groups) for place in range(4))


def members(counts: Counts) -> list[Row]:
    """The customers of a group, one row each, as the second calculation of the step reads
    them."""
    with_voucher, with_responded, without, without_responded = counts
    return (
        [{"got_voucher": 1, "responded": 1}] * with_responded
        + [{"got_voucher": 1, "responded": 0}] * (with_voucher - with_responded)
        + [{"got_voucher": 0, "responded": 1}] * without_responded
        + [{"got_voucher": 0, "responded": 0}] * (without - without_responded)
    )


# The order of a rule that works: the voucher does most in the first tenths.
SORTED = in_order(1, 2, 3, 4, 5, 6, 7, 8, 9, 10)
# Nearly the same order: two tenths at the line have changed places.
NEARLY_SORTED = in_order(1, 2, 3, 4, 6, 5, 7, 8, 9, 10)
# An order that finds a little: its range holds zero.
MIXED = in_order(6, 1, 7, 2, 8, 3, 9, 4, 5, 10)
# An order that finds nothing: the voucher does a little less with a yes than with a no.
EVEN = in_order(1, 10, 9, 4, 6, 2, 3, 5, 7, 8)
# The order of a rule that works the wrong way round.
TURNED_ROUND = in_order(10, 9, 8, 7, 6, 5, 4, 3, 2, 1)
# The ten groups again, but more of the customers with a yes got a voucher than of those
# with a no: 52 against 48 of 100. That is beyond chance and within the line of the check.
UNEVEN: Order = tuple(
    (1040, with_responded, 960, without_responded)
    if place < 5
    else (960, with_responded, 1040, without_responded)
    for place, (_, with_responded, _, without_responded) in enumerate(GROUPS)
)
# Three of four customers with a yes got a voucher, and one of four with a no: far beyond
# the line of the check.
FAR_APART = halves((1500, 90, 500, 15), (500, 20, 1500, 45))
# Every tenth alike: the voucher does the same everywhere.
FLAT = halves((1000, 50, 1000, 30))
# The same customers as in GROUPS in all, but only 5 customers with a yes responded
# without a voucher: a count that no table shows.
A_HIDDEN_YES: Order = (
    *((1000, 60, 1000, 1),) * 5,
    *((1000, 45, 1000, 62),) * 4,
    (1000, 43, 1000, 62),
)
# The first tenth is not shown, and both answers are.
A_HIDDEN_TENTH: Order = ((1000, 90, 1000, 5), *GROUPS[1:])
# The same customers as in GROUPS in all, and both answers are shown. But in the first
# tenth only 5 customers without a voucher responded, so that one tenth is not shown.
ONE_SMALL_TENTH: Order = (
    (1000, 90, 1000, 5),
    *GROUPS[1:5],
    (1000, 40, 1000, 60),
    *GROUPS[6:],
)
# Small tenths, of which none is shown, and two answers that are.
SMALL_TENTHS = halves((40, 12, 40, 4), (40, 3, 40, 12))


def sharing_of(customers: int) -> tuple[int, int, int, int]:
    """Made-up counts of the customers who are written alike: pairs, and three sets of
    twelve. The sets that are shared, the customers in them, of those the customers in a
    set with both voucher groups, and the customers in a set of ten or more."""
    if customers < 200:
        return 0, 0, 0, 0
    pairs = customers // 20
    return pairs + 3, 2 * pairs + 36, 2 * (pairs // 2) + 36, 36


@dataclass(frozen=True)
class World:
    """A made-up voucher test, with the three orders of its customers.

    Each order is ten groups of customers, one for each tenth. The first five tenths get a
    yes. The counts of the test are those of the order "Two models".
    """

    two_models: Order = SORTED
    x_learner: Order = NEARLY_SORTED
    likely_to_respond: Order = MIXED
    # The rule on small groups, as dbt applies it. 1 switches it off.
    smallest_group: int = SMALLEST_GROUP
    # The second look at the effect: the difference among customers who are alike in three
    # facts, with its range. Nothing where no cell can be compared.
    within: tuple[float, float, float] | None = (0.021, 0.012, 0.030)
    # The cells of that look, how many of them can be compared, and the customers in the
    # others, which the table leaves empty if they are 1 to 9.
    cells: tuple[int, int, int | None] = (8, 8, 0)
    # The customers who are written alike. Left out, they follow from the size of the test.
    sharing: tuple[int | None, int | None, int | None, int | None] | None = None

    @property
    def orders(self) -> dict[int, Order]:
        return {
            TWO_MODELS: self.two_models,
            X_LEARNER: self.x_learner,
            LIKELY_TO_RESPOND: self.likely_to_respond,
        }

    @property
    def published(self) -> Published:
        """What the "authors" of this made-up test would publish: its own counts."""
        return Published(*added(self.two_models))

    @property
    def tables(self) -> Tables:
        """The six result tables, as dbt would build them."""
        the_rule, by_tenth, the_check = [], [], []
        for rule, groups in self.orders.items():
            name = {"rule_order": rule, "rule_name": RULES[rule]}
            of_an_answer = {
                voucher_rule.YES: a_group(members(added(groups[:5])), self.smallest_group, True),
                voucher_rule.NO: a_group(members(added(groups[5:])), self.smallest_group, True),
            }
            for answer, row in of_an_answer.items():
                the_rule.append(
                    {
                        **name,
                        "answer_order": answer,
                        "answer": voucher_rule.ANSWERS[answer],
                        **row,
                    }
                )
            the_check.append(
                {
                    **name,
                    **the_check_row(of_an_answer[voucher_rule.YES], of_an_answer[voucher_rule.NO]),
                }
            )
            for tenth, counts in enumerate(groups, start=1):
                by_tenth.append(
                    {**name, "tenth": tenth, **a_group(members(counts), self.smallest_group, False)}
                )
        customers = self.published.rows
        part = {"part_order": voucher_rule.RANDOM_PART, "part": voucher_rule.PART}
        apart = min(30, customers // 40)
        shared, sharing, both, large = self.sharing or sharing_of(customers)
        within = self.within or (None, None, None)
        return {
            "voucher_rule": the_rule,
            "voucher_rule_check": the_check,
            "voucher_rule_by_tenth": by_tenth,
            "voucher_rule_model": [
                {
                    **part,
                    "run_on": RUN_ON,
                    "customers": customers,
                    "quarters": rule_plan.QUARTERS,
                    "inputs": len(rule_plan.INPUT_FACTS),
                    "customers_in_the_smallest_quarter": customers // 4 - apart,
                    "customers_in_the_largest_quarter": customers // 4 + apart,
                    "trees": rule_plan.TREES,
                    "leaves": rule_plan.LEAVES,
                }
            ],
            "voucher_same_facts": [
                {
                    **part,
                    "customers": customers,
                    "sets_of_facts": None if sharing is None else customers - sharing + shared,
                    "sets_of_facts_shared": shared,
                    "customers_sharing_their_facts": sharing,
                    "share_of_customers_sharing_their_facts": (
                        sharing / customers if customers and sharing is not None else None
                    ),
                    "customers_in_sets_with_both_groups": both,
                    "customers_in_sets_of_ten_or_more": large,
                }
            ],
            "voucher_effect_within_facts": [
                {
                    **part,
                    "facts_held_fixed": len(rule_plan.FACTS_HELD_FIXED),
                    "cells": self.cells[0],
                    "cells_compared": self.cells[1],
                    "customers": customers,
                    "customers_left_out": self.cells[2],
                    "difference": within[0],
                    "difference_lowest": within[1],
                    "difference_highest": within[2],
                }
            ],
        }


def everywhere(order: Order, **more) -> World:
    """A made-up test whose three orders are one and the same order."""
    return World(two_models=order, x_learner=order, likely_to_respond=order, **more)


def in_one_line(text: str) -> str:
    return " ".join(text.split())


def written(world: World) -> str:
    """The page of a made-up test, as it is written."""
    return voucher_rule_page.render(world.tables, NO_RUN, world.published)


def page_of(world: World) -> str:
    return in_one_line(written(world))


def part_of(page: str, heading: str) -> str:
    """One part of a page that is written in one line: from its heading to the next."""
    start = page.index(heading)
    following = HEADINGS[HEADINGS.index(heading) + 1 :]
    return page[start : page.index(following[0], start)] if following else page[start:]


def fits_the_width(line: str) -> bool:
    """A line is at most 100 characters long, unless it is a row of a table, a picture, or one
    link that cannot be broken: the address of a commit is longer than that by itself, also
    where it starts an entry of a list."""
    word = line.strip().removeprefix("- ")
    return len(line) <= 100 or line.startswith(("|", "![")) or " " not in word


def table_rows(world: World) -> list[str]:
    """The rows of the tables of the page, each as it is written: on one line."""
    return [line for line in written(world).splitlines() if line.startswith("|")]


def width_and_height(picture: Path) -> tuple[int, int]:
    """The size of a PNG picture in dots. It is written right after the start of the file."""
    start = picture.read_bytes()[:24]
    assert start[:8] == PNG_START, f"{picture.name} is not a PNG picture"
    return struct.unpack(">II", start[16:24])


def as_percent(value: float, digits: int = 2) -> str:
    """A share as these tests write it, without the helpers of the page."""
    return f"{100 * value:.{digits}f}%"


def as_points(value: float, digits: int = 2) -> str:
    return f"{100 * value:.{digits}f}".replace("-", MINUS)


# One world for each thing that the check can say, and for each thing that can be missing.
OUTCOMES = {
    "the rule finds the customers for whom a voucher does more": (World(), FINDS),
    "the rule picks the customers for whom a voucher does less": (
        World(two_models=TURNED_ROUND),
        WRONG_WAY,
    ),
    "the range of the check holds zero, a little above": (World(two_models=MIXED), CANNOT_TELL),
    "the range of the check holds zero, a little below": (
        World(two_models=EVEN, likely_to_respond=SORTED),
        CANNOT_TELL,
    ),
    "the voucher does the same in every tenth": (everywhere(FLAT), CANNOT_TELL),
    "the answer hangs together with the voucher, within the line": (everywhere(UNEVEN), FINDS),
    "the answer hangs together with the voucher, beyond the line": (
        everywhere(FAR_APART),
        NOT_ALIKE,
    ),
    "an answer of the rule is too small to be shown": (World(two_models=A_HIDDEN_YES), CANNOT_SAY),
    "an answer of another order is too small to be shown": (World(x_learner=A_HIDDEN_YES), FINDS),
    "a tenth of the rule is too small to be shown": (everywhere(A_HIDDEN_TENTH), FINDS),
    "a tenth of the rule alone is too small to be shown": (
        World(two_models=ONE_SMALL_TENTH),
        FINDS,
    ),
    "a tenth of the simple order alone is too small to be shown": (
        World(likely_to_respond=ONE_SMALL_TENTH),
        FINDS,
    ),
    "no tenth is large enough to be shown": (everywhere(SMALL_TENTHS), FINDS),
    "the rule keeps more than all that vouchers add": (
        everywhere(halves((1000, 90, 1000, 30), (1000, 20, 1000, 40))),
        FINDS,
    ),
    "the rule keeps less than nothing of what vouchers add": (
        everywhere(halves((1000, 20, 1000, 40), (1000, 90, 1000, 30))),
        WRONG_WAY,
    ),
    "the rule loses no response at all": (
        everywhere(halves((1000, 60, 1000, 30), (1000, 30, 1000, 30))),
        FINDS,
    ),
    "the voucher lowered the response": (everywhere(halves((1000, 20, 1000, 40))), CANNOT_TELL),
    "nobody responded with a voucher": (everywhere(halves((1000, 0, 1000, 30))), CANNOT_TELL),
    "most responses need a voucher": (
        everywhere(halves((1000, 90, 1000, 30), (1000, 50, 1000, 30))),
        FINDS,
    ),
    "some customers cannot be compared in the second look": (
        World(cells=(8, 6, 120), within=(0.004, -0.002, 0.010)),
        FINDS,
    ),
    "the second looks leave counts empty": (
        World(cells=(8, 7, None), sharing=(None, None, None, None)),
        FINDS,
    ),
    "nobody is without a voucher": (
        everywhere(halves((1000, 50, 0, 0)), cells=(8, 0, 10000), within=None),
        CANNOT_SAY,
    ),
    "nobody is in the test at all": (
        everywhere(halves((0, 0, 0, 0)), cells=(0, 0, 0), within=None),
        CANNOT_SAY,
    ),
}


@pytest.fixture
def found() -> Tables:
    """The tables of the made-up test in which the rule finds its customers."""
    return World().tables


# ----------------------------------------------------------------------------------------
# The page for every outcome
# ----------------------------------------------------------------------------------------


@pytest.mark.parametrize("name", OUTCOMES)
def test_the_page_can_be_written_for_every_outcome(name):
    world, verdict = OUTCOMES[name]
    tables = world.tables
    assert voucher_rule.the_check(tables).verdict == verdict
    page = voucher_rule_page.render(tables, NO_RUN, world.published)
    assert page.startswith(f"{TITLE}\n")
    assert [line for line in page.splitlines() if line.startswith("## ")] == HEADINGS
    assert all(fits_the_width(line) for line in page.splitlines())
    text = in_one_line(page)
    # The list at the top starts with what the check says, in bold, and says nothing else.
    assert f"## In short - **{verdict}.**" in text
    for other in VERDICTS:
        if other != verdict:
            assert f"**{other}.**" not in text
            assert f". {other}.**" not in text
    # A figure that is missing is never written as a word of the program.
    assert not re.search(r"\bNone\b(?! of (these figures|them changed))", text)
    assert not re.search(r"\b(nan|inf)\b", text.lower())
    # Every chart has its place on the page, whatever the tables hold.
    assert page.count("![") == len(voucher_rule_charts.CHARTS) == 6


def test_the_made_up_tables_have_the_columns_of_the_result_tables():
    """The second calculation of the step gives the tables as dbt builds them, column by
    column: tests/test_voucher_rule.py compares the two on every made-up voucher test."""
    (random_part, _), _ = WORLDS["rich"]
    built = second_calculation([tuple(row) for row in random_part], SMALLEST_GROUP)
    tables = World().tables
    assert set(tables) == set(built) == {table.name for table in VOUCHER_RULE.tables}
    for name, rows in tables.items():
        assert list(rows[0]) == list(built[name][0]), name
        assert len(rows) == len(built[name]), name
        for column, value in built[name][0].items():
            if value is not None and rows[0][column] is not None:
                assert type(rows[0][column]) is type(value), (name, column)


def small_counts_that_a_table_shows(tables: Tables) -> list[int]:
    """Every count of 1 to 9 customers that the tables show or that follows from two counts
    of one row: what the rule on small groups forbids, said once more in these tests."""
    counts: list[int | None] = []
    for name in ("voucher_rule", "voucher_rule_by_tenth"):
        for row in tables[name]:
            if row["customers"] is None:
                continue
            with_voucher = row["customers_with_voucher"]
            with_responded = row["customers_with_voucher_who_responded"]
            without = row["customers_without_voucher"]
            without_responded = row["customers_without_voucher_who_responded"]
            counts += [with_voucher, with_responded, with_voucher - with_responded]
            counts += [without, without_responded, without - without_responded]
    run = tables["voucher_rule_model"][0]
    counts += [
        run["customers"],
        run["customers_in_the_smallest_quarter"],
        run["customers_in_the_largest_quarter"],
    ]
    same = tables["voucher_same_facts"][0]
    sharing = same["customers_sharing_their_facts"]
    if sharing is not None:
        counts += [sharing, same["customers"] - sharing]
        for column in ("customers_in_sets_with_both_groups", "customers_in_sets_of_ten_or_more"):
            if same[column] is not None:
                counts += [same[column], sharing - same[column]]
    counts.append(tables["voucher_effect_within_facts"][0]["customers_left_out"])
    return [count for count in counts if count is not None and 0 < count < SMALLEST_GROUP]


@pytest.mark.parametrize("name", list(WORLDS))
def test_the_page_can_be_written_from_the_tables_of_the_made_up_voucher_tests(name, tmp_path):
    """The made-up voucher tests of the test bench, with their real scores and tenths.

    The tables are those of the second calculation, which tests/test_voucher_rule.py
    compares with what dbt builds. With the rule on small groups switched off, they show
    counts of 1 to 9 customers. The page has to refuse those, whatever the tables say.
    """
    (random_part, _), smallest_group = WORLDS[name]
    rows = [tuple(row) for row in random_part]
    tables = second_calculation(rows, smallest_group)
    published = Published(*counted(rows, 1), *counted(rows, 0))
    small = small_counts_that_a_table_shows(tables)
    if smallest_group == SMALLEST_GROUP:
        assert not small
    if small:
        with pytest.raises(FindingsError, match="The tables of the rule do not fit together"):
            voucher_rule_page.render(tables, NO_RUN, published)
        return
    page = voucher_rule_page.render(tables, NO_RUN, published)
    assert [line for line in page.splitlines() if line.startswith("## ")] == HEADINGS
    assert "None" not in in_one_line(page).replace("None of these figures", "")
    drawn = voucher_rule_charts.draw_all(tables, tmp_path)
    assert len(drawn) == page.count("![") == 6


def test_the_made_up_voucher_tests_show_the_page_both_ways():
    """Some of the made-up voucher tests are refused and some are written, so the test
    above tries both."""
    refused = []
    for name, ((random_part, _), smallest_group) in WORLDS.items():
        tables = second_calculation([tuple(row) for row in random_part], smallest_group)
        if small_counts_that_a_table_shows(tables):
            refused.append(name)
    assert "rich" in refused and "tiny" in refused
    assert "rich, small groups hidden" not in refused and "nobody" not in refused
    assert 2 <= len(refused) <= len(WORLDS) - 4


def test_the_page_says_whose_project_it_is_and_what_the_data_is():
    page = written(World())
    text = in_one_line(page)
    # The paper is named, with a link, and the page says where the test comes from.
    assert f"[DESCN (Zhong and others, KDD 2022)]({voucher_page.PAPER})" in text
    assert voucher_page.PAPER == "https://arxiv.org/abs/2207.09920"
    assert "Lazada, an online shop in Southeast Asia" in text
    # It is a personal project, and the voucher test is kept apart from H&M's data.
    assert "This is a personal project. Neither Lazada nor H&M has a part in it" in text
    assert "it says nothing about H&M's customers" in text
    assert "No table joins the voucher test with an H&M table." in text
    # Nothing is ever sent to anybody, and the page cannot be read as a plan to send.
    assert "The project sends nothing to anybody. No voucher, no e-mail and no message goes" in text
    assert "It only reads results that a shop published about a past test of its own." in text
    assert "e-mail test" not in text.lower() and "we send" not in text.lower()
    # The discount answer is yes or no. No percentage off and no amount is named.
    assert not re.search(r"[0-9]+ ?% (off|discount)", text)
    assert '"Give a discount" or "No discount needed"' in text
    assert "The answer is never a percentage and never an amount." in text
    assert "Nothing is counted in money." in text
    # Totals only: no number of a row, no name of a column that holds one, and the answer
    # is judged for groups.
    assert "data_id" not in text
    assert "The tables and views about single customers of the test are read by nothing" in text
    assert "The answer is judged for groups of customers and never for a single one." in text
    # No commit is named but the two that the page knows, once it knows them.
    assert set(re.findall(r"[0-9a-f]{40,}", page)) <= {
        voucher_rule_page.RULES_COMMIT,
        voucher_rule_page.PAGE_CODE_COMMIT,
    }


def test_every_picture_has_words_for_readers_who_cannot_see_it():
    page = written(World())
    words = re.findall(r"!\[([^\]]*)\]\(([^)]+)\)", page)
    assert sorted(Path(target).stem for _, target in words) == sorted(
        chart.__name__ for chart in voucher_rule_charts.CHARTS
    )
    for said, target in words:
        assert len(said) > 40
        assert target.startswith(f"../{voucher_rule_charts.FOLDER.as_posix()}/")


# ----------------------------------------------------------------------------------------
# The rules of the page
# ----------------------------------------------------------------------------------------

THE_STEP = (
    "**Step 3.2: a yes or no rule for vouchers, tried on the customers of the voucher test.**"
)
THE_NEXT_STAGE = "### During stage 5"


def rules_of_the_step() -> str:
    """What the decisions page says about step 3.2, in one line."""
    decisions = in_one_line((ROOT / "docs" / "decisions.md").read_text(encoding="utf-8"))
    start = decisions.index(THE_STEP)
    return decisions[start : decisions.index(THE_NEXT_STAGE, start)]


def test_the_rules_of_the_page_are_those_of_the_decisions_page():
    rules = rules_of_the_step()
    page = page_of(World())
    # Written down before a model had learned from the test.
    before = "before a model had learned from the test and before any customer of the test had a"
    assert before in rules and before in page
    assert '[the decisions page](decisions.md#during-stage-3), under "Step 3.2"' in page
    decisions = (ROOT / "docs" / "decisions.md").read_text(encoding="utf-8")
    assert decisions.index("### During stage 3") < decisions.index(THE_STEP)
    # Who is judged, the quarters and the facts that a model may read.
    assert "**Who is judged: every customer of the random part of the test.**" in rules
    assert "**Who is judged.** Every customer of the random part of the test" in page
    assert rule_plan.QUARTERS == 4 and len(rule_plan.INPUT_FACTS) == 57 and rule_plan.FACTS == 83
    assert "**Held out: the test is cut into four quarters, and each quarter is scored by" in rules
    assert "**Four quarters.** A fixed draw cuts the test into four parts." in page
    assert "Each quarter is scored by models that learned from the other three" in page
    assert "**A model may read 57 of the 83 facts.**" in rules
    assert "each of the 25 facts that differ between the customers with a voucher" in rules
    assert "**57 of the 83 facts.** A model may not read the fact that has one value only" in page
    assert "nor the 25 facts that differ between the customers with a voucher" in page
    assert voucher_rule_page.FACTS_LEFT_OUT == 26 and voucher_rule_page.FACTS_THAT_DIFFERED == 25
    assert "Leaving out the 25 facts is meant to prevent that" in rules
    assert "Leaving out the 25 facts that differed in step 3.1 is meant to prevent that" in page
    # The rule of the step, and the settings of every model.
    assert '**The rule of the step is called "Two models".**' in rules
    assert RULES[THE_RULE] == "Two models"
    assert '**The rule of the step: "Two models".**' in page
    settings = (
        "200 trees, 15 leaves, a learning rate of 0.05, at least 200 customers in a leaf, "
        "0.8 of the rows and"
    )
    assert f"{settings} of the inputs for each tree, and the seed 20261229" in rules
    assert f"{settings} 0.8 of the inputs for each tree, and the seed 20261229" in page
    assert (
        rule_plan.TREES,
        rule_plan.LEAVES,
        rule_plan.LEARNING_RATE,
        rule_plan.SMALLEST_LEAF,
        rule_plan.SHARE_OF_ROWS_PER_TREE,
        rule_plan.SHARE_OF_INPUTS_PER_TREE,
        rule_plan.SEED,
    ) == (200, 15, 0.05, 200, 0.8, 0.8, 20261229)
    assert "No model is tuned, and none is chosen among candidates." in rules
    assert "Nothing is tuned, and no model is chosen among candidates." in page
    # The two other orders decide nothing.
    assert "and they decide nothing:" in rules
    assert '"X-learner" is the second way of learning that the design names' in page
    assert 'The verdict of the step comes from "Two models" alone' in rules
    assert 'The verdict of the step comes from "Two models" alone.' in page
    # The answer, and the line between yes and no.
    assert rule_plan.TENTHS == 10 and rule_plan.TENTHS_WITH_A_YES == 5
    assert (
        'The answer is yes, "Give a discount", in the tenths 1 to 5, and no, "No discount '
        'needed", in the tenths 6 to 10.' in rules
    )
    assert (
        'The answer is yes, "Give a discount", in the tenths 1 to 5, and no, "No discount '
        'needed", in the others.' in page
    )
    assert "are cut into ten tenths by place" in page
    assert "The check of the step is made at the half and nowhere else." in rules
    assert "The check of this step is made at the half and nowhere else" in page
    assert "what each of the nine possible lines would save and keep" in rules
    assert "what each of the nine possible lines would save and keep" in page
    assert "If the owner moves the line, the page names the day, and the verdict stays" in rules
    assert "this page names the day, and the verdict stays the one of the half" in page
    # The two steps of the check, the line of step one and the rule of the caution.
    assert "**The check has two steps, and the balance comes first, as in step 3.1.**" in rules
    assert f"do not differ by more than {BALANCE_LINE}, measured as in step 3.1" in rules
    assert f"The line of the check is {BALANCE_LINE} in either direction, measured as in" in page
    assert (
        "If it lies beyond 1.96 in either direction while the line of 0.1 is not crossed" in rules
    )
    assert "The last column has a rule of its own, fixed before the result." in page
    assert voucher_rule_page.the_check is voucher_rule.the_check
    # Step two: the range, and the sentences that it can end with.
    assert "Its range puts the two ranges together by squaring and adding." in rules
    assert "puts the two ranges of the last table together by squaring and adding" in page
    for verdict in VERDICTS:
        assert f'"{verdict}"' in rules
    assert 'which is not the same as "the rule does not work"' in rules
    assert "the rule finds the customers for whom a voucher does more if the whole 95" in page
    # The likely outcome was named in advance, on both pages.
    assert "one outcome is likely: that the test cannot tell" in rules
    assert "roughly three quarters or more of everything that the voucher did" in rules
    assert "**One outcome was called likely before any result: that the test cannot tell.**" in (
        page
    )
    assert 'in rougher words ("roughly three quarters or more")' in page
    # The second looks at the caution of step 3.1.
    assert rule_plan.FACTS_HELD_FIXED == (43, 44, 57)
    assert "The three are `f43`, `f44` and `f57`" in rules
    assert "among customers who are alike in `f43`, `f44` and `f57`" in page
    assert "It decides nothing, and it changes no figure of step 3.1." in rules
    assert "No figure of step 3.1 is changed." in page
    assert "The page gives the counts and corrects no range with them." in rules
    assert "This page gives the counts and corrects no range with them." in page
    # What the owner can change.
    assert (
        "the four quarters and how they are cut, which facts a model may read, the learner "
        "and its settings, which of the orders is the rule of the step, the line at the half"
    ) in rules
    for choice in (
        "- The four quarters and how they are cut.",
        "- Which facts a model may read.",
        "- The learner and its settings.",
        "- Which of the orders is the rule of the step.",
        "- The line between yes and no, which the check puts at the half.",
        f"- The line of step one, {BALANCE_LINE}, and whether step one comes first.",
        "- What counts as passed in the table of the tests.",
        "- Whether the part of the files in which the shop chose is used.",
    ):
        assert choice in page


def test_what_the_page_cannot_say_was_written_down_before_any_result():
    """The limits of the step are those of the decisions page."""
    rules = rules_of_the_step()
    page = part_of(page_of(World()), "## What this page cannot say")
    assert "**What the step cannot say, written down before any result.**" in rules
    for limit_in_the_rules, limit_on_the_page in (
        (
            "it proves a method and says nothing about H&M's customers",
            "It proves a method. A retailer would have to run such a test on its own customers.",
        ),
        (
            "The 57 facts have no names, so nobody can say what kind of customer gets a yes",
            "The 57 facts that a model reads have no names.",
        ),
        (
            "A yes or no is judged for groups of customers and never for one customer",
            "A yes or no is judged for groups of customers.",
        ),
        (
            "The half is a line for the check, and no advice on how many vouchers to hand out",
            "The half is a line for the check, and no advice.",
        ),
        (
            "The caution of step 3.1 goes with every effect of this step too.",
            "The caution of step 3.1 goes with every effect on this page too.",
        ),
        ("A score is an order and never a chance.", "A score is an order of the customers"),
        (
            "No single model for new customers is built.",
            "No single model for new customers is built.",
        ),
        ("so nothing is counted in money", "Nothing on this page is counted in money."),
    ):
        assert limit_in_the_rules in rules, limit_in_the_rules
        assert limit_on_the_page in page, limit_on_the_page


def test_the_page_knows_the_counts_that_the_authors_publish():
    """The counts of the page's own check are those of the job that loads the files, and
    those of the page of step 3.1."""
    published = voucher_rule_page.PUBLISHED
    assert published == voucher_test.RANDOM_PART.published
    assert published == voucher_page.PUBLISHED[voucher_rule.RANDOM_PART]
    assert voucher_rule_page.THE_READ_OUT == voucher_page.PAGE.name


def test_tables_with_other_counts_than_the_authors_publish_are_refused(found):
    world = World()
    voucher_rule_page.render(found, NO_RUN, world.published)
    # Without the counts of the made-up test, the page compares with the real authors'.
    with pytest.raises(FindingsError, match="the test that the authors publish"):
        voucher_rule_page.render(found, NO_RUN)
    for count in (
        "with_voucher",
        "with_voucher_responded",
        "without_voucher",
        "without_voucher_responded",
    ):
        published = replace(world.published, **{count: getattr(world.published, count) + 1})
        with pytest.raises(FindingsError, match="the test that the authors publish"):
            voucher_rule_page.render(found, NO_RUN, published)


def test_the_likely_outcome_is_worked_out_from_the_counts_that_the_authors_publish():
    """What the rules called likely, with the figures of the real test: they follow from the
    four counts that the authors publish, and from no result of this step."""
    published = voucher_rule_page.PUBLISHED
    with_voucher, without = published.with_voucher, published.without_voucher
    share_with = published.with_voucher_responded / with_voucher
    share_without = published.without_voucher_responded / without
    effect = share_with - share_without
    error = math.sqrt(
        share_with * (1 - share_with) / with_voucher + share_without * (1 - share_without) / without
    )
    # Two halves of a random choice: each difference has twice the variance of the whole
    # test's, and the difference of the two has four times that variance.
    reach = norm.ppf(0.975) * 2 * error
    # The half with a yes carries half of the effect, plus half of what it is ahead by.
    needed = 0.5 + reach / (4 * effect)
    text = in_one_line(voucher_rule_page.likely_outcome(published))
    assert f"The whole effect of the voucher is {as_points(effect)} percentage points" in text
    assert f"by about {as_points(reach)} percentage points to either side" in text
    assert f"carries about {100 * needed:.0f}% or more of everything that the voucher did" in text
    # The rules had said it in rougher words: "about a third of a percentage point" and
    # "roughly three quarters or more".
    rules = rules_of_the_step()
    assert "by about a third of a percentage point to either side" in rules
    assert 0.30 < 100 * reach < 0.37 and 0.70 < needed < 0.80
    assert voucher_rule_page.reach_of_chance(published) == pytest.approx(reach, rel=1e-9)
    assert voucher_rule_page.share_that_passes(published) == pytest.approx(needed, rel=1e-9)


def test_the_likely_outcome_says_less_where_the_test_shows_less():
    # A test in which the voucher lowered the response: no share of the effect is named.
    lowered = Published(1000, 20, 1000, 40)
    text = in_one_line(voucher_rule_page.likely_outcome(lowered))
    assert "The whole effect of the voucher is \u22122.00 percentage points" in text
    assert "So the check can only be passed" not in text
    assert voucher_rule_page.share_that_passes(lowered) is None
    # A test without one of its groups: no figure at all.
    one_group = Published(1000, 20, 0, 0)
    text = in_one_line(voucher_rule_page.likely_outcome(one_group))
    assert "The rules said so because the whole effect of the voucher is small" in text
    assert "percentage points" not in text
    assert voucher_rule_page.reach_of_chance(one_group) is None


def test_the_sentences_about_the_commits_wait_for_them(monkeypatch):
    world = World()
    # As the code was pushed: it could not yet name its own commit or a run.
    for name in ("RULES_COMMIT", "FIRST_TRIAL", "FIRST_BUILD", "PAGE_CODE_COMMIT"):
        monkeypatch.setattr(voucher_rule_page, name, "")
    monkeypatch.setattr(voucher_rule_page, "COMMITS_BETWEEN", ())
    page = page_of(world)
    assert 'on [the decisions page](decisions.md#during-stage-3), under "Step 3.2".' in page
    assert "/commit/" not in page and "these checks" not in page
    assert "The code that writes this page was pushed" not in page
    monkeypatch.setattr(voucher_rule_page, "RULES_COMMIT", "a" * 40)
    monkeypatch.setattr(voucher_rule_page, "FIRST_TRIAL", "111")
    # All three have to be there before a sentence names one of them.
    assert "/commit/" not in page_of(world)
    monkeypatch.setattr(voucher_rule_page, "FIRST_BUILD", "222")
    page = page_of(world)
    assert f"[this commit]({REPOSITORY}/commit/{'a' * 40})" in page
    assert f"[these checks]({REPOSITORY}/actions/runs/111)" in page
    assert f"[this run]({REPOSITORY}/actions/runs/222)" in page
    assert "nobody looked at those tables" in page
    assert "No rule, setting, line or read-out was changed because of a result." in page
    assert "commit lies between" not in page and "commits lie between" not in page
    monkeypatch.setattr(voucher_rule_page, "COMMITS_BETWEEN", (("b" * 40, "A word was mended."),))
    page = page_of(world)
    assert "One commit lies between the rules and that run. None of them changed a rule:" in page
    assert f"[{'b' * 7}]({REPOSITORY}/commit/{'b' * 40}): A word was mended." in page
    # The commit with the code of the page is named last, and with it the place where
    # everything is listed that was changed afterwards.
    assert voucher_rule_page.WHAT_HAPPENED == "What happened when the rule for vouchers was tried"
    assert voucher_rule_page.WHAT_HAPPENED not in page
    monkeypatch.setattr(voucher_rule_page, "PAGE_CODE_COMMIT", "c" * 40)
    page = page_of(world)
    assert "The code that writes this page was pushed before any result was printed as well" in page
    assert f"in [this commit]({REPOSITORY}/commit/{'c' * 40})" in page
    assert f'under "{voucher_rule_page.WHAT_HAPPENED}"' in page
    # The page stays in its lines with the long addresses on it.
    assert all(fits_the_width(line) for line in written(world).splitlines())


# ----------------------------------------------------------------------------------------
# The figures of the page, worked out a second time
# ----------------------------------------------------------------------------------------


def difference_and_range(counts: Counts) -> tuple[float, float, float]:
    """What a voucher did in a group of customers, with its 95 percent range."""
    with_voucher, with_responded, without, without_responded = counts
    difference = with_responded / with_voucher - without_responded / without
    lowest, highest = newcombe_range((with_responded, with_voucher), (without_responded, without))
    return difference, lowest, highest


def figure_of_the_check(order: Order) -> tuple[float, float, float]:
    """The figure of the check of an order: what a voucher did with a yes minus what it did
    with a no. Its range puts the two ranges together by squaring and adding."""
    yes, no = difference_and_range(added(order[:5])), difference_and_range(added(order[5:]))
    difference = yes[0] - no[0]
    return (
        difference,
        difference - math.hypot(yes[0] - yes[1], no[2] - no[0]),
        difference + math.hypot(yes[2] - yes[0], no[0] - no[1]),
    )


def of_a_line(order: Order, tenths_with_a_yes: int) -> dict[str, float | None]:
    """What a line between yes and no saves and keeps, straight from the ten groups."""
    above, below = added(order[:tenths_with_a_yes]), added(order[tenths_with_a_yes:])
    customers_above, customers_below = above[0] + above[2], below[0] + below[2]
    everybody = customers_above + customers_below

    def responding(share_above: float, share_below: float) -> float:
        return (customers_above * share_above + customers_below * share_below) / everybody

    for_all = responding(above[1] / above[0], below[1] / below[0])
    with_the_line = responding(above[1] / above[0], below[3] / below[2])
    with_none = responding(above[3] / above[2], below[3] / below[2])
    return {
        "saved": customers_below / everybody,
        "for all": for_all,
        "with the line": with_the_line,
        "with none": with_none,
        "kept": with_the_line / for_all if for_all else None,
        "extra kept": (
            (with_the_line - with_none) / (for_all - with_none) if for_all > with_none else None
        ),
    }


def test_the_figures_of_the_made_up_test_are_worked_out_a_second_time():
    """Every figure of the list at the top, from the ten made-up groups and by another route
    than the tables take."""
    world = World()
    short = part_of(page_of(world), "## In short")
    yes, no = added(SORTED[:5]), added(SORTED[5:])
    assert (yes, no) == ((5000, 355, 5000, 150), (5000, 168, 5000, 165))
    of_yes, of_no = difference_and_range(yes), difference_and_range(no)
    figure, lowest, highest = figure_of_the_check(SORTED)
    assert (
        f"Among the 10,000 customers with a yes, {as_percent(355 / 5000)} responded with a "
        f"voucher and {as_percent(150 / 5000)} without one: a difference of "
        f"{as_points(of_yes[0])} percentage points. Among the 10,000 customers with a no it was "
        f"{as_percent(168 / 5000)} and {as_percent(165 / 5000)}: a difference of "
        f"{as_points(of_no[0])} points. The first difference minus the second is "
        f"{as_points(figure)} percentage points, and with 95 percent confidence the true "
        f"figure lies in the range from {as_points(lowest)} to {as_points(highest)}, so the "
        "whole range lies above zero."
    ) in short
    # The same sentence as the page writes it, typed here by hand.
    assert (
        "7.10% responded with a voucher and 3.00% without one: a difference of 4.10 "
        "percentage points. Among the 10,000 customers with a no it was 3.36% and 3.30%: a "
        "difference of 0.06 points. The first difference minus the second is 4.04 percentage "
        "points, and with 95 percent confidence the true figure lies in the range from 2.93 "
        "to 5.16"
    ) in short
    half = of_a_line(SORTED, 5)
    assert (
        f"so it saves {as_percent(half['saved'], 1)} of the vouchers. As far as the test can "
        f"say, {as_percent(half['for all'])} of all customers respond if everybody gets a "
        f"voucher, {as_percent(half['with the line'])} with the rule and "
        f"{as_percent(half['with none'])} if nobody gets one. So the rule keeps "
        f"{as_percent(half['kept'], 1)} of the responses."
    ) in short
    assert (
        "it saves 50.0% of the vouchers. As far as the test can say, 5.23% of all customers "
        "respond if everybody gets a voucher, 5.20% with the rule and 3.15% if nobody gets "
        "one. So the rule keeps 99.4% of the responses."
    ) in short
    assert (
        f"Of the extra responses that vouchers bring, the rule keeps "
        f"{as_percent(half['extra kept'], 1)}, where customers picked by chance would keep "
        "50.0% on average. By the check above, that gap is more than chance."
    ) in short
    assert "the rule keeps 98.6%, where customers picked by chance would keep 50.0%" in short
    # The two other orders.
    for rule, order, typed in (
        (X_LEARNER, NEARLY_SORTED, "3.24 percentage points, with a range from 2.13 to 4.36"),
        (
            LIKELY_TO_RESPOND,
            MIXED,
            f"0.52 percentage points, with a range from {MINUS}0.59 to 1.63",
        ),
    ):
        figure, lowest, highest = figure_of_the_check(order)
        where = "lies above zero" if lowest > 0 else "holds zero"
        sentence = (
            f"the figure of the check is {as_points(figure)} percentage points, with a range "
            f"from {as_points(lowest)} to {as_points(highest)} percentage points that {where}."
        )
        assert f'For "{RULES[rule]}", ' in short and sentence in short and typed in sentence
    # The effect of the voucher among all customers of the test, as step 3.1 would read it.
    effect, lowest, highest = difference_and_range(added(SORTED))
    assert (
        f"For all customers of the test together it is {as_points(effect)}, with a range from "
        f"{as_points(lowest)} to {as_points(highest)} percentage points."
    ) in short
    assert "it is 2.08, with a range from 1.53 to 2.64 percentage points." in short
    assert (
        "the voucher made a difference of 2.10 percentage points, with a range from 1.20 to "
        "3.00 percentage points."
    ) in short
    shared, sharing, _, _ = sharing_of(20000)
    assert (shared, sharing) == (1003, 2036)
    assert (
        f"2,036 of the 20,000 customers of the test, {as_percent(sharing / 20000, 1)}, are "
        "written exactly like at least one other customer in all 83 facts."
    ) in short
    # The second paragraph of the page says what step 3.1 found.
    assert (
        f"the share who responded was {as_points(effect)} percentage points higher with a "
        f"voucher than without one, with a range from {as_points(lowest)} to "
        f"{as_points(highest)} percentage points."
    ) in page_of(world)


def cells_of(row: str) -> list[str]:
    """The cells of a row of a table of the page."""
    return [one.strip() for one in row.strip().strip("|").split("|")]


def tables_of(world: World) -> list[tuple[list[str], list[list[str]]]]:
    """Every table of the page of a made-up test: its headings and its rows."""
    lines = written(world).splitlines()
    found = []
    for place, line in enumerate(lines[:-1]):
        below = lines[place + 1]
        if not (line.startswith("|") and below.startswith("|") and set(below) <= set("|-: ")):
            continue
        rows = []
        for row in lines[place + 2 :]:
            if not row.startswith("|"):
                break
            rows.append(cells_of(row))
        found.append((cells_of(line), rows))
    return found


def rows_below(world: World, *headings: str) -> list[list[str]]:
    """The rows of the one table of the page whose first headings are these."""
    fitting = [rows for found, rows in tables_of(world) if found[: len(headings)] == list(headings)]
    assert len(fitting) == 1, headings
    return fitting[0]


def test_the_table_of_the_two_answers_gives_the_counts_and_the_ranges():
    world = World()
    yes, no = added(SORTED[:5]), added(SORTED[5:])
    assert rows_below(world, "Answer of the rule") == [
        ["Yes: Give a discount", "10,000", "5,000", "355", "5,000", "150"],
        ["No: No discount needed", "10,000", "5,000", "168", "5,000", "165"],
    ]
    expected = []
    for name, (with_voucher, with_responded, without, without_responded) in (
        ("Yes", yes),
        ("No", no),
    ):
        of_those_with = wilson_range(with_responded, with_voucher)
        of_those_without = wilson_range(without_responded, without)
        difference, lowest, highest = difference_and_range(
            (with_voucher, with_responded, without, without_responded)
        )
        expected.append(
            [
                name,
                as_percent(with_responded / with_voucher),
                f"{as_percent(of_those_with[0])} to {as_percent(of_those_with[1])}",
                as_percent(without_responded / without),
                f"{as_percent(of_those_without[0])} to {as_percent(of_those_without[1])}",
                as_points(difference),
                f"{as_points(lowest)} to {as_points(highest)}",
            ]
        )
    assert rows_below(world, "Answer") == expected
    assert expected[0][5:] == ["4.10", "3.25 to 4.96"]
    assert expected[1][5:] == ["0.06", f"{MINUS}0.65 to 0.77"]
    text = part_of(page_of(world), "## The customers with a yes and the customers with a no")
    assert (
        "For the customers with a yes the difference is 4.10 percentage points, and its range "
        "runs from 3.25 to 4.96 percentage points: it lies above zero. For the customers with "
        f"a no the difference is 0.06 percentage points, and its range runs from {MINUS}0.65 to "
        "0.77 percentage points: it holds zero."
    ) in text


def test_the_table_of_the_tenths_is_worked_out_a_second_time():
    world = World()
    expected = []
    for tenth, counts in enumerate(SORTED, start=1):
        difference, lowest, highest = difference_and_range(counts)
        expected.append(
            [
                str(tenth),
                "Yes" if tenth <= 5 else "No",
                "2,000",
                as_percent(counts[1] / counts[0]),
                as_percent(counts[3] / counts[2]),
                as_points(difference),
                f"{as_points(lowest)} to {as_points(highest)}",
            ]
        )
    assert rows_below(world, "Tenth", "Answer at the half") == expected
    holding = sum(
        1
        for counts in SORTED
        if difference_and_range(counts)[1] <= 0 <= difference_and_range(counts)[2]
    )
    assert holding == 5
    text = part_of(page_of(world), "## Tenth by tenth: where another line would lie")
    assert "Of the ten ranges, five hold zero. A single tenth is a small test of its own" in text


def test_the_table_of_the_lines_is_worked_out_a_second_time():
    """What each of the nine lines saves and keeps, from the ten made-up groups."""
    world = World()
    expected = []
    for tenths_with_a_yes in range(1, 10):
        line = of_a_line(SORTED, tenths_with_a_yes)
        expected.append(
            [
                "5: the line of the check" if tenths_with_a_yes == 5 else str(tenths_with_a_yes),
                as_percent(line["saved"], 1),
                as_percent(line["with the line"]),
                as_percent(line["kept"], 1),
                as_percent(line["extra kept"], 1),
                as_percent(1 - line["saved"], 1),
            ]
        )
    assert rows_below(world, "Yes for the first ... tenths") == expected
    assert expected[4] == ["5: the line of the check", "50.0%", "5.20%", "99.4%", "98.6%", "50.0%"]
    assert expected[0] == ["1", "90.0%", "3.75%", "71.7%", "28.8%", "10.0%"]
    # The line at the half is the rule of the step: the same figures as in the part before.
    kept = part_of(page_of(world), "## What the rule saves and keeps")
    assert "The rule saves 50.0% of the vouchers" in kept
    assert "It keeps 99.4% of the responses: the second row divided by the first." in kept
    assert rows_below(world, "Who gets a voucher") == [
        ["A voucher for everybody", "100.0%", "5.23%"],
        ["The rule: a voucher only with a yes", "50.0%", "5.20%"],
        ["No vouchers", "0.0%", "3.15%"],
    ]
    half = of_a_line(SORTED, 5)
    lost = 1000 * (half["for all"] - half["with the line"])
    assert (
        "for every 1,000 customers of the test the rule hands out 500 vouchers fewer than a "
        f"voucher for everybody, and {lost:.1f} responses fewer come in."
    ) in kept
    assert f"{lost:.1f}" == "0.3"
    without_any = as_percent(half["with none"] / half["for all"], 1)
    assert (
        f"The responses kept flatter every rule. {without_any} of the responses come without "
        "any voucher: the last row divided by the first. So even a rule that gives nobody a "
        "voucher keeps that much."
    ) in kept
    added_by_all = half["for all"] - half["with none"]
    added_by_the_rule = half["with the line"] - half["with none"]
    assert (
        f"A voucher for everybody adds {as_points(added_by_all)} percentage points to no "
        f"vouchers at all. The rule adds {as_points(added_by_the_rule)} points, which is "
        f"{as_percent(half['extra kept'], 1)} of that."
    ) in kept
    assert (
        "Customers picked by chance would keep as large a share of the extra responses as "
        "their share of all customers, on average: 50.0%. The rule keeps more than that. By "
        "the check above, that gap is more than chance."
    ) in kept
    assert "None of these figures has a range of its own." in kept


def test_the_table_of_the_three_orders_is_worked_out_a_second_time():
    world = World()
    expected = []
    for rule, order in world.orders.items():
        yes, no = difference_and_range(added(order[:5])), difference_and_range(added(order[5:]))
        figure, lowest, highest = figure_of_the_check(order)
        expected.append(
            [
                f"{RULES[rule]}: the rule of the step" if rule == THE_RULE else RULES[rule],
                as_points(yes[0]),
                as_points(no[0]),
                as_points(figure),
                f"{as_points(lowest)} to {as_points(highest)}",
                as_percent(of_a_line(order, 5)["extra kept"], 1),
            ]
        )
    assert rows_below(world, "Order", "What a voucher did with a yes") == expected
    assert expected[0] == [
        "Two models: the rule of the step",
        "4.10",
        "0.06",
        "4.04",
        "2.93 to 5.16",
        "98.6%",
    ]
    # Tenth by tenth, for each of the three orders.
    assert rows_below(world, "Tenth", "Two models") == [
        [
            str(tenth),
            *(
                as_points(difference_and_range(order[tenth - 1])[0])
                for order in world.orders.values()
            ),
        ]
        for tenth in range(1, 11)
    ]
    text = part_of(page_of(world), "## The two other orders, next to the rule")
    assert (
        'In the first tenth of "Likely to respond", '
        f"{as_percent(MIXED[0][3] / MIXED[0][2])} of the customers without a voucher responded, "
        f"and in its last tenth {as_percent(MIXED[9][3] / MIXED[9][2])}. For the rule of the "
        f"step the two shares are {as_percent(SORTED[0][3] / SORTED[0][2])} and "
        f"{as_percent(SORTED[9][3] / SORTED[9][2])}."
    ) in text


def test_step_one_is_worked_out_a_second_time():
    """The two shares with a yes, their standardised difference and how far they lie apart
    in standard errors, for an order whose answer hangs together with the voucher."""
    world = everywhere(UNEVEN)
    yes, no = added(UNEVEN[:5]), added(UNEVEN[5:])
    with_voucher, without = yes[0] + no[0], yes[2] + no[2]
    among_with, among_without = yes[0] / with_voucher, yes[2] / without
    assert (among_with, among_without) == (0.52, 0.48)
    variances = among_with * (1 - among_with), among_without * (1 - among_without)
    standardised = (among_with - among_without) / math.sqrt(sum(variances) / 2)
    in_errors = (among_with - among_without) / math.sqrt(
        variances[0] / with_voucher + variances[1] / without
    )
    assert abs(standardised) < BALANCE_LINE and in_errors > norm.ppf(0.975)
    row = [
        "Two models: the rule of the step",
        as_percent(among_with),
        as_percent(among_without),
        f"{standardised:.3f}",
        f"+{in_errors:.2f}",
    ]
    in_step_one = rows_below(world, "Order", "Share with a yes among the customers with a voucher")
    # The three orders are one and the same order in this made-up test.
    assert in_step_one[0] == row and [found[1:] for found in in_step_one] == [row[1:]] * 3
    assert row[1:] == ["52.00%", "48.00%", "0.080", "+5.66"]
    text = part_of(
        page_of(world),
        "## Step one of the check: does the answer hang together with who got a voucher?",
    )
    spread = math.sqrt(sum(variances) / 2)
    assert (
        "Here the line is crossed if the two shares lie more than about "
        f"{100 * BALANCE_LINE * spread:.1f} percentage points apart. For the rule of the step "
        f"the measure is {standardised:.3f}."
    ) in text
    assert (
        f"For the rule of the step it is {in_errors:.2f} standard errors, which is beyond that."
    ) in text
    assert (
        "**So a caution is written.** The share of customers with a yes is 52.00% among the "
        "customers with a voucher and 48.00% among those without. The two differ by "
        f"{in_errors:.2f} standard errors, where chance alone stays within 1.96 in 95 of 100 "
        f"draws. The line of the check, {BALANCE_LINE}, is not crossed. But the answer hangs "
        "together with who got a voucher by more than chance gives, and the figures of step "
        "two are less sure for it."
    ) in text


# ----------------------------------------------------------------------------------------
# A sentence for every outcome
# ----------------------------------------------------------------------------------------

STEP_ONE = "## Step one of the check: does the answer hang together with who got a voucher?"
STEP_TWO = "## Step two of the check: does a voucher do more for the customers with a yes?"
KEEPS = "## What the rule saves and keeps"
THE_TENTHS = "## Tenth by tenth: where another line would lie"
OTHER_ORDERS = "## The two other orders, next to the rule"
READINGS = "## Three readings of the caution of step 3.1"

# What the list at the top says after the figures of the check, for each verdict.
IN_SHORT = {
    FINDS: "so the whole range lies above zero.",
    WRONG_WAY: (
        "so the whole range lies below zero. The voucher did more for the customers to whom "
        "the rule says no. Turning the rule round now would be a new rule, chosen on the result."
    ),
    CANNOT_TELL: (
        "That range holds zero, so the test cannot tell the two halves apart. It does not say "
        "that the rule does not work. The rules of the step had said before any result that "
        "this test is small for the question, and that this was the likely outcome."
    ),
    NOT_ALIKE: "The owner of the project is asked how to go on.",
    CANNOT_SAY: (
        "The tables leave a figure empty that the check needs: a group of customers that it "
        "compares has 1 to 9 customers, or nobody is in it. No page of this project shows a "
        "count that small."
    ),
}
# What step two says in bold, for each verdict.
IN_STEP_TWO = {
    FINDS: f"**Step two: the whole range lies above zero. {FINDS}.**",
    WRONG_WAY: f"**Step two: the whole range lies below zero. {WRONG_WAY}.**",
    CANNOT_TELL: f"**Step two: the range holds zero. {CANNOT_TELL}.**",
    NOT_ALIKE: "**Step two is not read as a finding about the rule.**",
    CANNOT_SAY: f"**{CANNOT_SAY}.** The check has no figures to be read from.",
}


@pytest.mark.parametrize("name", OUTCOMES)
def test_every_part_of_the_page_gives_the_verdict_of_the_check(name):
    world, verdict = OUTCOMES[name]
    page = page_of(world)
    short = part_of(page, "## In short")
    assert set(IN_SHORT) == set(IN_STEP_TWO) == set(VERDICTS)
    for one, sentence in IN_SHORT.items():
        assert (sentence in short) == (one == verdict), one
    step_two = part_of(page, STEP_TWO)
    for one, sentence in IN_STEP_TWO.items():
        assert (sentence in step_two) == (one == verdict), one
    # Step one says whether the line is crossed, or that it cannot be read.
    step_one = part_of(page, STEP_ONE)
    crossed = f"**Step one fails: the line is crossed. {NOT_ALIKE}.**"
    not_crossed = (
        "**Step one: the line is not crossed. The answer of the rule does not hang together "
        "with who got a voucher beyond the line.**"
    )
    unreadable = "The figures of step one cannot be read for the rule of the step"
    assert (crossed in step_one) == (verdict == NOT_ALIKE)
    assert (unreadable in step_one) == (verdict == CANNOT_SAY)
    assert (not_crossed in step_one) == (verdict not in (NOT_ALIKE, CANNOT_SAY))
    # A range that holds zero is never read as "the rule does not work".
    not_the_same = 'That is not the same as "the rule does not work".'
    assert (not_the_same in step_two) == (verdict == CANNOT_TELL)
    limits = part_of(page, "## What this page cannot say")
    assert ("**That the rule does not work.**" in limits) == (verdict == CANNOT_TELL)
    # What comes next: the owner places the line, unless the rule cannot be judged.
    following = part_of(page, "## What comes next")
    cannot_be_judged = "By the check of this page the rule cannot be judged as it stands."
    assert (cannot_be_judged in following) == (verdict in (NOT_ALIKE, CANNOT_SAY))
    assert ("The line between yes and no is the owner's to place" in following) == (
        verdict not in (NOT_ALIKE, CANNOT_SAY)
    )
    # What the gap to customers picked by chance means goes by the verdict as well.
    keeps = part_of(page, KEEPS)
    gap = {
        FINDS: "By the check above, that gap is more than chance.",
        WRONG_WAY: "it goes the wrong way: the rule keeps less than customers picked by chance.",
        CANNOT_TELL: "By the check above, the test cannot tell that gap from chance.",
        NOT_ALIKE: "Step one of the check failed, so nothing is concluded from that gap.",
    }
    for one, sentence in gap.items():
        if one != verdict:
            assert sentence not in keeps and sentence not in short, one


def test_step_two_reads_the_range_of_the_check():
    """The figure of step two and its range, for a range above zero, below zero and around
    zero."""
    for world, order, where in (
        (World(), SORTED, "above"),
        (World(two_models=TURNED_ROUND), TURNED_ROUND, "below"),
        (World(two_models=MIXED), MIXED, "around"),
    ):
        figure, lowest, highest = figure_of_the_check(order)
        assert {"above": lowest > 0, "below": highest < 0, "around": lowest <= 0 <= highest}[where]
        step_two = part_of(page_of(world), STEP_TWO)
        assert (
            f"The figure is {as_points(figure)} percentage points. Its range runs from "
            f"{as_points(lowest)} to {as_points(highest)} percentage points."
        ) in step_two
    # Turned round, the rule gives the same figures with the other sign.
    figure, lowest, highest = figure_of_the_check(SORTED)
    assert figure_of_the_check(TURNED_ROUND) == pytest.approx((-figure, -highest, -lowest))
    step_two = part_of(page_of(World(two_models=TURNED_ROUND)), STEP_TWO)
    assert (
        "The voucher did more for the customers to whom the rule says no. A rule that is "
        "turned round afterwards would be a new rule, chosen on the result."
    ) in step_two
    assert f"The figure is {MINUS}4.04 percentage points." in step_two


def test_a_rule_that_cannot_be_judged_shows_no_figure_of_the_check():
    world = World(two_models=A_HIDDEN_YES)
    page = page_of(world)
    step_two = part_of(page, STEP_TWO)
    assert (
        "The figure is not shown: it needs a figure that rests on a count of 1 to 9 "
        "customers, or on a group that nobody is in."
    ) in step_two
    assert "The figure is " in step_two and "Its range runs" not in step_two
    step_one = part_of(page, STEP_ONE)
    assert (
        "The figures of step one cannot be read for the rule of the step: a group that they "
        f"need has 1 to 9 customers, or nobody is in it. **{CANNOT_SAY}.**"
    ) in step_one
    # The answer that is too small is written as "not shown", and so is all that needs it.
    assert rows_below(world, "Answer of the rule") == [
        ["Yes: Give a discount", *[NOT_SHOWN] * 5],
        ["No: No discount needed", "10,000", "5,000", "223", "5,000", "310"],
    ]
    assert rows_below(world, "Answer")[0] == ["Yes", *[NOT_SHOWN] * 6]
    # What a voucher did with a no is shown: it follows from the row of the answer no alone.
    with_a_no = as_points(difference_and_range(added(A_HIDDEN_YES[5:]))[0])
    assert rows_below(world, "Order", "What a voucher did with a yes")[0] == [
        "Two models: the rule of the step",
        NOT_SHOWN,
        with_a_no,
        *[NOT_SHOWN] * 3,
    ]
    assert with_a_no == f"{MINUS}1.74"
    assert rows_below(world, "Order", "Share with a yes among the customers with a voucher")[0] == [
        "Two models: the rule of the step",
        *[NOT_SHOWN] * 4,
    ]
    keeps = part_of(page, KEEPS)
    assert (
        "These figures are not shown: a figure that they need is missing. It rests on a count "
        "of 1 to 9 customers or on a group that nobody is in, or nobody at all responded with "
        "a voucher."
    ) in keeps
    assert "**What the rule saves and keeps.**" not in part_of(page, "## In short")
    # The count that is hidden is 5 customers. Nothing on the page lets a reader work it
    # out: the page gives no count of the whole test by voucher and response.
    assert A_HIDDEN_YES[0][3] * 5 == 5
    assert "315" not in page and "| 300 |" not in page
    # The other two orders are read as before, and one of them cannot take the place of
    # the rule of the step.
    others = part_of(page, OTHER_ORDERS)
    assert 'For "X-learner" the figure of the check is 3.24 percentage points' in others
    assert voucher_rule_page.NAMED_IN_ADVANCE in others


def test_a_caution_is_written_only_where_it_belongs():
    """Within the line of step one and beyond chance: the verdict of step two stands, and a
    caution goes with it in three places."""
    in_short = "**A caution goes with that.**"
    in_step_one = "**So a caution is written.**"
    in_step_two = "The caution of step one goes with this verdict"
    for world, written_out in (
        (everywhere(UNEVEN), True),
        (World(), False),
        # Beyond the line there is no verdict of step two that a caution could go with.
        (everywhere(FAR_APART), False),
        # The answer of another order hangs together with the voucher: no caution about the rule.
        (World(x_learner=UNEVEN), False),
        (World(two_models=A_HIDDEN_YES), False),
    ):
        page = page_of(world)
        assert (in_short in part_of(page, "## In short")) == written_out
        assert (in_step_one in part_of(page, STEP_ONE)) == written_out
        assert (in_step_two in part_of(page, STEP_TWO)) == written_out
        assert page.count(in_short) + page.count(in_step_one) + page.count(in_step_two) == (
            3 if written_out else 0
        )
    # The check itself is not changed by the caution.
    check = voucher_rule.the_check(everywhere(UNEVEN).tables)
    assert check.verdict == FINDS and check.passed and check.needs_a_caution and check.alike
    assert not voucher_rule.the_check(World().tables).needs_a_caution
    assert not voucher_rule.the_check(everywhere(FAR_APART).tables).needs_a_caution
    step_one = part_of(page_of(World()), STEP_ONE)
    assert (
        "For the rule of the step it is 0.00 standard errors, which is within that. So no "
        "caution is written."
    ) in step_one
    # Beyond the line: the two shares are named in the list at the top.
    far = everywhere(FAR_APART)
    yes, no = added(FAR_APART[:5]), added(FAR_APART[5:])
    among_with, among_without = yes[0] / (yes[0] + no[0]), yes[2] / (yes[2] + no[2])
    assert (among_with, among_without) == (0.75, 0.25)
    variances = among_with * (1 - among_with), among_without * (1 - among_without)
    standardised = (among_with - among_without) / math.sqrt(sum(variances) / 2)
    short = part_of(page_of(far), "## In short")
    assert (
        f"**{NOT_ALIKE}.** The share of customers with a yes is 75.00% among the customers "
        "with a voucher and 25.00% among those without. Measured as in step 3.1 that is a "
        f"standardised difference of {standardised:.3f}, beyond the line of {BALANCE_LINE}. "
        "Chance decided who got a voucher"
    ) in short
    assert standardised > BALANCE_LINE
    step_one = part_of(page_of(far), STEP_ONE)
    assert "which is beyond that." in step_one
    assert (
        "The figures further down are shown all the same. No difference among them is called "
        "a finding about the rule, and the owner of the project is asked how to go on."
    ) in step_one
    figure, lowest, highest = figure_of_the_check(FAR_APART)
    assert lowest > 0
    assert (
        "**Step two is not read as a finding about the rule.** The range lies above zero. But "
        "step one failed"
    ) in part_of(page_of(far), STEP_TWO)


def test_the_page_says_whether_another_order_hangs_together_with_the_voucher():
    within = "the two shares lie within 1.96 standard errors of each other."
    assert f'For "X-learner" and "Likely to respond" {within}' in part_of(
        page_of(World()), STEP_ONE
    )
    one = part_of(page_of(World(x_learner=UNEVEN)), STEP_ONE)
    assert f'For "Likely to respond" {within}' in one
    assert (
        'For "X-learner" they lie further apart than that, so the figures of that order are '
        "less sure as well."
    ) in one
    both = part_of(page_of(World(x_learner=UNEVEN, likely_to_respond=UNEVEN)), STEP_ONE)
    assert within not in both
    assert (
        'For "X-learner" and "Likely to respond" they lie further apart than that, so the '
        "figures of those orders are less sure as well."
    ) in both
    # An order whose answer is not shown is left out of both sentences.
    hidden = part_of(page_of(World(x_learner=A_HIDDEN_YES)), STEP_ONE)
    assert f'For "Likely to respond" {within}' in hidden
    assert "they lie further apart" not in hidden
    # And where no other order can be read, nothing is said.
    none = part_of(page_of(World(x_learner=A_HIDDEN_YES, likely_to_respond=A_HIDDEN_YES)), STEP_ONE)
    assert within not in none and "they lie further apart" not in none


def test_the_simple_order_is_set_against_the_rule():
    ahead = "the rule of the step lies ahead of the simple order"
    behind = "lies ahead of the rule of the step"
    level = "are level"
    no_range = (
        "All orders are tried on the same customers, and this step has no range for the gap "
        "between two orders, so nothing here says whether that gap is more than chance."
    )
    for world, said, figures in (
        (World(), ahead, '"Likely to respond": 4.04 against 0.52 percentage points.'),
        (
            World(two_models=EVEN, likely_to_respond=SORTED),
            behind,
            f"of the step: 4.04 against {MINUS}0.52 percentage points.",
        ),
        (everywhere(FLAT), level, "are level, at 0.00 percentage points."),
    ):
        page = page_of(world)
        for part in (part_of(page, "## In short"), part_of(page, OTHER_ORDERS)):
            for one in (ahead, behind, level):
                assert (one in part) == (one == said), one
            assert figures in part and no_range in part
    assert as_points(figure_of_the_check(EVEN)[0]) == f"{MINUS}0.52"
    assert as_points(figure_of_the_check(SORTED)[0]) == "4.04"
    assert figure_of_the_check(FLAT)[0] == 0
    # Without the figure of one of the two, nothing is compared.
    for world, name in (
        (World(likely_to_respond=A_HIDDEN_YES), "Likely to respond"),
        (World(x_learner=A_HIDDEN_YES), "X-learner"),
    ):
        page = page_of(world)
        assert f'For "{name}" the figure of the check is not shown.' in part_of(page, OTHER_ORDERS)
        assert f'For "{name}", ' in part_of(
            page, "## In short"
        ) and "the figure of the check is not shown." in part_of(page, "## In short")
        compared = name == "X-learner"
        for part in (part_of(page, "## In short"), part_of(page, OTHER_ORDERS)):
            assert (ahead in part) == compared and (no_range in part) == compared


def test_an_order_that_looks_better_afterwards_does_not_become_the_rule():
    """The verdict comes from the rule that was named in advance. The list at the top says
    so where another order passed the check and the rule of the step did not."""
    named = voucher_rule_page.NAMED_IN_ADVANCE
    assert named == (
        'The verdict of the step comes from "Two models" alone. It was named as the rule of '
        "the step before any result, and an order that is picked afterwards because it looks "
        "best was chosen on the result."
    )
    for world, in_short in (
        (World(), False),
        (World(two_models=MIXED), True),
        (World(two_models=EVEN, likely_to_respond=SORTED), True),
        (World(two_models=TURNED_ROUND), True),
        (everywhere(MIXED), False),
        (everywhere(FAR_APART), False),
        (World(two_models=A_HIDDEN_YES), True),
        (World(two_models=A_HIDDEN_YES, x_learner=MIXED), False),
    ):
        page = page_of(world)
        tables = world.tables
        by_rule = voucher_rule.checks(tables)
        assert in_short == (
            not by_rule[THE_RULE].passed
            and (by_rule[X_LEARNER].passed or by_rule[LIKELY_TO_RESPOND].passed)
        )
        assert (named in part_of(page, "## In short")) == in_short
        # The part on the other orders always says it.
        assert named in part_of(page, OTHER_ORDERS)
        assert page.count(named) == 1 + in_short
        # Whatever the other orders show, the verdict is the one of the rule of the step.
        assert f"## In short - **{by_rule[THE_RULE].verdict}.**" in page


# ----------------------------------------------------------------------------------------
# What the rule saves and keeps
# ----------------------------------------------------------------------------------------

MORE_THAN_ALL = everywhere(halves((1000, 90, 1000, 30), (1000, 20, 1000, 40)))
LESS_THAN_NOTHING = everywhere(halves((1000, 20, 1000, 40), (1000, 90, 1000, 30)))
LOSES_NOTHING = everywhere(halves((1000, 60, 1000, 30), (1000, 30, 1000, 30)))
LOWERED = everywhere(halves((1000, 20, 1000, 40)))
NOBODY_RESPONDED = everywhere(halves((1000, 0, 1000, 30)))
MOST_NEED_A_VOUCHER = everywhere(halves((1000, 90, 1000, 30), (1000, 50, 1000, 30)))


def test_the_made_up_tests_of_this_part_are_among_the_outcomes():
    among = [world for world, _ in OUTCOMES.values()]
    for world in (
        MORE_THAN_ALL,
        LESS_THAN_NOTHING,
        LOSES_NOTHING,
        LOWERED,
        NOBODY_RESPONDED,
        MOST_NEED_A_VOUCHER,
    ):
        assert world in among


def test_the_page_says_how_many_responses_come_in_with_the_rule():
    """Fewer, more or as many as with a voucher for everybody."""
    fewer, more, as_many = (
        "responses fewer come in.",
        "responses more come in.",
        "and as many responses come in.",
    )
    for world, said, typed in (
        (World(), fewer, "and 0.3 responses fewer come in."),
        (MOST_NEED_A_VOUCHER, fewer, "and 10.0 responses fewer come in."),
        (MORE_THAN_ALL, more, "and 10.0 responses more come in."),
        (LOSES_NOTHING, as_many, as_many),
    ):
        keeps = part_of(page_of(world), KEEPS)
        for one in (fewer, more, as_many):
            assert (one in keeps) == (one == said), one
        half = of_a_line(world.two_models, 5)
        lost = 1000 * (half["for all"] - half["with the line"])
        if said != as_many:
            assert f"and {abs(lost):.1f} {said}" in keeps
        assert typed in keeps
        assert (
            f"for every 1,000 customers of the test the rule hands out "
            f"{1000 * half['saved']:.0f} vouchers fewer than a voucher for everybody"
        ) in keeps


def test_two_shares_that_differ_in_their_last_digits_are_as_many_responses(found):
    """A share that a computer adds up in another order is still the same share."""
    row = found["voucher_rule_check"][0]
    row["share_responding_with_the_rule"] = row["share_responding_with_vouchers_for_all"] * (
        1 + 1e-15
    )
    check = voucher_rule.checks(found)[THE_RULE]
    assert check.responding_with_the_rule != check.responding_with_vouchers_for_all
    assert "and as many responses come in." in voucher_rule_page.in_customers(check)


def test_the_page_says_when_the_responses_kept_flatter_a_rule():
    flatter = "The responses kept flatter every rule."
    in_short = (
        "That figure flatters every rule, because most customers who respond do so without a "
        "voucher."
    )
    for world, most_respond_anyway in ((World(), True), (MOST_NEED_A_VOUCHER, False)):
        page = page_of(world)
        half = of_a_line(world.two_models, 5)
        assert (half["with none"] / half["for all"] > 0.5) == most_respond_anyway
        keeps = part_of(page, KEEPS)
        assert (flatter in keeps) == most_respond_anyway
        assert (in_short in part_of(page, "## In short")) == most_respond_anyway
        assert (
            f"{as_percent(half['with none'] / half['for all'], 1)} of the responses come "
            "without any voucher: the last row divided by the first."
        ) in keeps
    assert "42.9% of the responses come without any voucher" in part_of(
        page_of(MOST_NEED_A_VOUCHER), KEEPS
    )


def test_a_rule_can_keep_more_than_all_that_vouchers_add():
    """Among the customers with a no, fewer responded with a voucher than without one. So
    leaving them out brings in more responses than a voucher for everybody."""
    page = page_of(MORE_THAN_ALL)
    half = of_a_line(MORE_THAN_ALL.two_models, 5)
    assert half["extra kept"] == pytest.approx(1.5) and half["kept"] > 1
    keeps = part_of(page, KEEPS)
    assert (
        "The rule adds 3.00 points, which is 150.0% of that. That is more than all of it: "
        "among the customers with a no, fewer responded with a voucher than without one."
    ) in keeps
    assert "That is less than nothing" not in keeps
    assert "It keeps 118.2% of the responses" in keeps
    lines = part_of(page, THE_TENTHS)
    assert (
        "Where the table shows more than 100%, fewer of the customers below that line "
        "responded with a voucher than without one, all of them taken together. Leaving them "
        "out then brings in more responses than a voucher for everybody does. Such a "
        "difference can come from chance alone. No figure of this table has a range, and this "
        "page draws no conclusion from a single line."
    ) in lines
    assert "Where the table shows a share below zero" not in lines
    # The line at the half is one of those lines.
    row = rows_below(MORE_THAN_ALL, "Yes for the first ... tenths")[4]
    assert row == ["5: the line of the check", "50.0%", "6.50%", "118.2%", "150.0%", "50.0%"]


def test_a_rule_can_keep_less_than_nothing_of_what_vouchers_add():
    page = page_of(LESS_THAN_NOTHING)
    half = of_a_line(LESS_THAN_NOTHING.two_models, 5)
    assert half["extra kept"] == pytest.approx(-0.5)
    keeps = part_of(page, KEEPS)
    assert (
        f"The rule adds {MINUS}1.00 points, which is {MINUS}50.0% of that. That is less than "
        "nothing: among the customers with a yes, fewer responded with a voucher than without "
        "one."
    ) in keeps
    assert "That is more than all of it" not in keeps
    assert (
        "The rule keeps less than that. By the check above, that gap is more than chance, and "
        "it goes the wrong way: the rule keeps less than customers picked by chance."
    ) in keeps
    assert f"the rule keeps {MINUS}50.0%, where customers picked" in part_of(page, "## In short")
    lines = part_of(page, THE_TENTHS)
    assert (
        "Where the table shows a share below zero, fewer of the customers above that line "
        "responded with a voucher than without one, all of them taken together. Such a "
        "difference can come from chance alone."
    ) in lines
    assert "Where the table shows more than 100%" not in lines
    row = rows_below(LESS_THAN_NOTHING, "Yes for the first ... tenths")[4]
    assert row == ["5: the line of the check", "50.0%", "2.50%", "45.5%", f"{MINUS}50.0%", "50.0%"]
    # No plain hyphen stands for a minus anywhere in the figures of the page.
    assert not re.search(r"(?<![\w)])-[0-9]", written(LESS_THAN_NOTHING))


def test_no_note_is_written_under_lines_that_keep_between_nothing_and_all():
    lines = part_of(page_of(MOST_NEED_A_VOUCHER), THE_TENTHS)
    assert "Where the table shows" not in lines and "Such a difference can come" not in lines
    for row in rows_below(MOST_NEED_A_VOUCHER, "Yes for the first ... tenths"):
        assert all(0 <= float(cell.rstrip("%")) <= 100 for cell in row[1:])


def test_a_rule_that_keeps_what_chance_keeps_is_said_to_keep_as_much():
    """Where the two shares read the same, no sentence says "more" or "less"."""
    page = page_of(everywhere(FLAT))
    assert of_a_line(FLAT, 5)["extra kept"] == pytest.approx(0.5)
    keeps = part_of(page, KEEPS)
    assert (
        "on average: 50.0%. The rule keeps as much as that, to the one digit that this page "
        "shows. None of these figures"
    ) in keeps
    assert "The rule keeps more than that" not in keeps
    assert "The rule keeps less than that" not in keeps
    short = part_of(page, "## In short")
    assert (
        "the rule keeps 50.0%, where customers picked by chance would keep 50.0% on average. - "
    ) in short
    assert "that gap" not in keeps and "that gap from chance" not in short.split("Two more")[0]


def test_a_voucher_that_adds_nothing_leaves_no_extra_responses_to_keep():
    page = page_of(LOWERED)
    keeps = part_of(page, KEEPS)
    assert (
        "In this test a voucher for everybody brings no more responses than no vouchers at "
        "all, so there are no extra responses of which a rule could keep a share."
    ) in keeps
    assert "The page shows the extra responses kept as well" not in keeps
    assert "Customers picked by chance would keep as large a share" not in keeps
    short = part_of(page, "## In short")
    assert "**What the rule saves and keeps.**" in short
    assert "Of the extra responses that vouchers bring" not in short
    # The table of the lines leaves the column blank, and the table of the orders as well.
    for row in rows_below(LOWERED, "Yes for the first ... tenths"):
        assert row[4] == "" and row[3] != ""
    for row in rows_below(LOWERED, "Order", "What a voucher did with a yes"):
        assert row[5] == ""
    # The second paragraph of the page says that the voucher lowered the response.
    assert (
        "the share who responded was 2.00 percentage points lower with a voucher than without one."
    ) in page
    # And the rules had named no share of the effect for such a test.
    assert "So the check can only be passed if the half with a yes carries" not in page


def test_no_figure_of_what_is_kept_is_shown_if_nobody_responded_with_a_voucher():
    page = page_of(NOBODY_RESPONDED)
    keeps = part_of(page, KEEPS)
    assert "These figures are not shown: a figure that they need is missing." in keeps
    assert "or nobody at all responded with a voucher." in keeps
    assert "| A voucher for everybody |" not in written(NOBODY_RESPONDED)
    assert "**What the rule saves and keeps.**" not in part_of(page, "## In short")
    assert "The table of the lines is not shown" not in part_of(page, THE_TENTHS)
    for row in rows_below(NOBODY_RESPONDED, "Yes for the first ... tenths"):
        assert row[3] == "" and row[4] == ""


# ----------------------------------------------------------------------------------------
# Tenth by tenth
# ----------------------------------------------------------------------------------------


def test_a_tenth_that_is_too_small_is_not_shown_and_takes_the_lines_with_it():
    world = everywhere(A_HIDDEN_TENTH)
    page = page_of(world)
    rows = rows_below(world, "Tenth", "Answer at the half")
    assert rows[0] == ["1", "Yes", *[NOT_SHOWN] * 5]
    assert all(NOT_SHOWN not in row for row in rows[1:])
    tenths = part_of(page, THE_TENTHS)
    assert (
        "The table of the lines is not shown: a tenth of the order is not shown or holds "
        "nobody to compare, and every line needs every tenth. A count that the tables leave "
        "empty is never worked out from the others."
    ) in tenths
    assert not [found for found, _ in tables_of(world) if found[0].startswith("Yes for the first")]
    assert "Of the nine ranges, " in tenths
    # The two answers are shown, so the check is read as ever.
    assert rows_below(world, "Answer of the rule")[0][1:] == [
        "10,000",
        "5,000",
        "355",
        "5,000",
        "125",
    ]
    assert "the first ... tenths" not in page
    # The tenth by tenth of the three orders shows the tenth as "not shown" as well.
    assert rows_below(world, "Tenth", "Two models")[0] == ["1", *[NOT_SHOWN] * 3]
    # Without the first tenth, the page does not compare how the orders sort the customers.
    assert "One more thing can be read from the tenths" not in part_of(page, OTHER_ORDERS)
    assert "One more thing can be read from the tenths" in part_of(page_of(World()), OTHER_ORDERS)
    # The count that hides this made-up tenth could be worked out from the row of its answer
    # and from the other tenths. The same would be true of a hidden tenth of the real
    # tables: the stricter rule on small groups is in docs/improvements.md and waits for
    # the owner, and no page writes such a number.
    assert 0 < A_HIDDEN_TENTH[0][3] < SMALLEST_GROUP
    improvements = in_one_line((ROOT / "docs" / "improvements.md").read_text(encoding="utf-8"))
    assert "A stricter rule on small counts." in improvements


def test_one_hidden_tenth_takes_away_the_lines_of_its_own_order_only():
    """On the real test a tenth of the simple order can be small: it sorts the customers
    by who responds, so few respond in its last tenth."""
    assert added(ONE_SMALL_TENTH) == added(GROUPS)
    simple = World(likely_to_respond=ONE_SMALL_TENTH)
    page = page_of(simple)
    assert "The table of the lines is not shown" not in part_of(page, THE_TENTHS)
    assert len(rows_below(simple, "Yes for the first ... tenths")) == 9
    assert rows_below(simple, "Tenth", "Two models")[0] == ["1", "6.00", "6.00", NOT_SHOWN]
    others = part_of(page, OTHER_ORDERS)
    assert "One more thing can be read from the tenths" not in others
    # Both answers of the simple order are shown, so its figure of the check is read.
    figure, lowest, highest = figure_of_the_check(ONE_SMALL_TENTH)
    assert (
        f'For "Likely to respond" the figure of the check is {as_points(figure)} percentage '
        f"points, with a range from {as_points(lowest)} to {as_points(highest)} percentage points"
    ) in others
    rule = World(two_models=ONE_SMALL_TENTH)
    page = page_of(rule)
    assert "The table of the lines is not shown" in part_of(page, THE_TENTHS)
    assert rows_below(rule, "Tenth", "Two models")[0] == ["1", NOT_SHOWN, "6.00", "0.50"]
    assert rows_below(rule, "Tenth", "Answer at the half")[0] == ["1", "Yes", *[NOT_SHOWN] * 5]
    assert "Of the nine ranges, " in part_of(page, THE_TENTHS)
    assert f"## In short - **{FINDS}.**" in page
    assert "**What the rule saves and keeps.**" in part_of(page, "## In short")


def test_tenths_that_are_all_too_small_leave_the_answers_to_be_read():
    world = everywhere(SMALL_TENTHS)
    page = page_of(world)
    rows = rows_below(world, "Tenth", "Answer at the half")
    assert [row[2:] for row in rows] == [[NOT_SHOWN] * 5] * 10
    tenths = part_of(page, THE_TENTHS)
    assert "The table of the lines is not shown" in tenths
    assert "ranges, " not in tenths
    assert tenths.count("A single tenth is a small test of its own") == 1
    assert rows_below(world, "Answer of the rule") == [
        ["Yes: Give a discount", "400", "200", "60", "200", "20"],
        ["No: No discount needed", "400", "200", "15", "200", "60"],
    ]
    assert f"## In short - **{FINDS}.**" in page


def test_how_many_ranges_hold_zero_is_said_in_words():
    said = voucher_rule_page.ranges_that_hold_zero
    above, around, below = (0.02, 0.01, 0.03), (0.0, -0.01, 0.01), (-0.02, -0.03, -0.01)
    assert said([above] * 10) == "Of the ten ranges, none hold zero."
    assert said([above] * 9 + [around]) == "Of the ten ranges, one holds zero."
    assert said([around] * 10) == "Of the ten ranges, ten hold zero."
    assert said([above, None, around, below, None]) == "Of the three ranges, one holds zero."
    # A range that ends at zero holds it.
    assert said([(0.01, 0.0, 0.02), (-0.01, -0.02, 0.0)]) == "Of the two ranges, two hold zero."
    assert said([None, None]) is None and said([]) is None


def test_the_helpers_write_small_numbers_and_shares_as_the_page_needs_them():
    assert [voucher_rule_page.as_a_word(number) for number in (0, 1, 5, 9, 10)] == [
        "none",
        "one",
        "five",
        "nine",
        "ten",
    ]
    one_digit = voucher_rule_page.one_digit
    assert one_digit(0.5) == "50.0%" and one_digit(1.0) == "100.0%" and one_digit(0.0) == "0.0%"
    assert one_digit(1.0149) == "101.5%" and one_digit(0.98558) == "98.6%"
    # A real minus, and no minus in front of a share that rounds to zero.
    assert one_digit(-0.5) == f"{MINUS}50.0%"
    assert one_digit(-0.0004) == "0.0%" and one_digit(0.0004) == "0.0%"
    assert one_digit(-0.0006) == f"{MINUS}0.1%"
    tenths = voucher_rule_page.tenths_of_a_percent
    assert [tenths(value) for value in (0.5, 1.0, 1.0004, 1.0006, -0.0004, -0.0006)] == [
        500,
        1000,
        1000,
        1001,
        0,
        -1,
    ]
    # What a sentence says goes by what the page shows.
    assert not voucher_rule_page.more_than_all(1.0004) and voucher_rule_page.more_than_all(1.0006)
    assert not voucher_rule_page.less_than_nothing(-0.0004)
    assert voucher_rule_page.less_than_nothing(-0.0006)
    assert voucher_rule_page.read_the_same(0.5, 0.5004)
    assert not voucher_rule_page.read_the_same(0.5, 0.5006)
    assert voucher_rule_page.where_it_lies(0.01, 0.02) == "lies above zero"
    assert voucher_rule_page.where_it_lies(-0.02, -0.01) == "lies below zero"
    assert voucher_rule_page.where_it_lies(-0.01, 0.02) == "holds zero"
    assert voucher_rule_page.where_it_lies(0.0, 0.02) == "holds zero"
    assert voucher_rule_page.in_standard_errors(-2.314) == "2.31"
    assert voucher_rule_page.chance_line() == "1.96"


def test_a_line_that_keeps_more_than_all_is_explained_only_where_the_tenths_say_so(found):
    """The sentence under the table of the lines is tested before it is written."""
    of_the_rule = voucher_rule.lines(found, THE_RULE)
    assert len(of_the_rule) == 9
    note = voucher_rule_page.beyond_all_or_nothing(of_the_rule)
    assert note is not None and note.startswith("Where the table shows more than 100%")
    assert "below zero" not in note
    # A line that is said to keep more than all, though the voucher did not lower the
    # response of the customers below it: the page refuses the sentence.
    broken = [replace(line, difference_with_a_no=0.001) for line in of_the_rule]
    with pytest.raises(FindingsError, match="The tables no longer support this sentence"):
        voucher_rule_page.beyond_all_or_nothing(broken)
    assert voucher_rule_page.beyond_all_or_nothing(of_the_rule[:5]) is None
    assert voucher_rule_page.beyond_all_or_nothing([]) is None


# ----------------------------------------------------------------------------------------
# The three readings of the caution of step 3.1
# ----------------------------------------------------------------------------------------


def test_the_second_look_at_the_effect_stands_next_to_the_effect_of_the_test():
    world = World()
    effect, lowest, highest = difference_and_range(added(SORTED))
    assert rows_below(world, "The effect of the voucher") == [
        [
            "All customers of the test, as [step 3.1](voucher_test.md) read it out",
            as_points(effect),
            f"{as_points(lowest)} to {as_points(highest)}",
        ],
        ["Customers who are alike in `f43`, `f44` and `f57`", "2.10", "1.20 to 3.00"],
    ]
    readings = part_of(page_of(world), READINGS)
    assert (
        "The three facts take 8 combinations of values among the customers of the test, and 8 "
        "of them hold both customers with a voucher and customers without. No customer stands "
        "in a combination that cannot be compared. Both ranges lie above zero."
    ) in readings
    assert (
        "So the two figures stand next to each other, and this page does not say which is "
        "right. No figure of step 3.1 is changed."
    ) in readings
    # The first reading: which facts no model reads.
    assert (
        "the 26 facts that are left out are the one with a single value and every fact that "
        "differed by more than 1.96 standard errors."
    ) in readings


def test_the_second_look_says_who_is_left_out_of_it():
    some = World(cells=(8, 6, 120), within=(0.004, -0.002, 0.010))
    readings = part_of(page_of(some), READINGS)
    assert (
        "and 6 of them hold both customers with a voucher and customers without. 120 "
        "customers stand in a combination that cannot be compared, and they are left out. The "
        "range of the first figure lies above zero, and the range of the second holds zero."
    ) in readings
    assert rows_below(some, "The effect of the voucher")[1][1:] == ["0.40", f"{MINUS}0.20 to 1.00"]
    assert "Both ranges lie above zero." not in readings
    # A count of 1 to 9 customers who are left out is not in the table, and the page says so.
    hidden = World(cells=(8, 7, None), sharing=(None, None, None, None))
    readings = part_of(page_of(hidden), READINGS)
    assert (
        "and 7 of them hold both customers with a voucher and customers without. How many "
        "customers stand in a combination that cannot be compared is not shown. Both ranges "
        "lie above zero."
    ) in readings
    # One combination of values, said in the singular.
    one = World(cells=(1, 1, 0))
    assert "The three facts take 1 combination of values among" in part_of(page_of(one), READINGS)


def test_the_second_look_shows_nothing_where_nothing_can_be_compared():
    world = OUTCOMES["nobody is without a voucher"][0]
    page = page_of(world)
    assert rows_below(world, "The effect of the voucher") == [
        ["All customers of the test, as [step 3.1](voucher_test.md) read it out", "", ""],
        ["Customers who are alike in `f43`, `f44` and `f57`", "", ""],
    ]
    readings = part_of(page, READINGS)
    assert (
        "and 0 of them hold both customers with a voucher and customers without. 10,000 "
        "customers stand in a combination that cannot be compared, and they are left out. How "
        "to read the second figure"
    ) in readings
    assert "Both ranges" not in readings and "The range of the first figure" not in readings
    short = part_of(page, "## In short")
    assert "Among customers who are alike in the three facts" not in short
    # The customers who are written alike are still counted.
    assert "**Two second looks at the caution of step 3.1.** 1,036 of the 10,000 customers" in short
    # The page gives no effect of the whole test either, and names no share of it.
    assert "The rules said so because the whole effect of the voucher is small" in page
    assert "[Step 3.1](voucher_test.md) read that test out. That is one average" in page


def test_the_customers_who_are_written_alike_are_counted_or_not_shown():
    world = World()
    shared, sharing, both, large = sharing_of(20000)
    assert rows_below(world, "Written alike") == [
        ["Customers of the random part", "20,000"],
        ["Different sets of 83 facts among them", f"{20000 - sharing + shared:,}"],
        ["Sets that stand in two or more rows", f"{shared:,}"],
        ["Customers who are written like at least one other customer", f"{sharing:,}"],
        ["The same as a share of all customers", as_percent(sharing / 20000, 1)],
        [
            "Of them: in a set that holds both a customer with a voucher and one without",
            f"{both:,}",
        ],
        ["Of them: in a set of ten or more customers", f"{large:,}"],
    ]
    # Too few to be shown: every figure that would give the count away is left out with it.
    hidden = World(cells=(8, 7, None), sharing=(None, None, None, None))
    rows = rows_below(hidden, "Written alike")
    assert rows[0] == ["Customers of the random part", "20,000"]
    assert [row[1] for row in rows[1:]] == [NOT_SHOWN] * 6
    page = page_of(hidden)
    assert "are written exactly like at least one other customer" not in page
    short = part_of(page, "## In short")
    assert "**Two second looks at the caution of step 3.1.** Among customers who are alike" in short
    assert (
        'A figure that is "not shown" rests on a count of 1 to 9 customers. No page of this '
        "project shows a count that small"
    ) in part_of(page, READINGS)
    # Only one of the last two counts is too small: the other one is shown.
    one = World(sharing=(1003, 2036, None, 36))
    rows = rows_below(one, "Written alike")
    assert [row[1] for row in rows[5:]] == [NOT_SHOWN, "36"]
    # Nobody shares their facts: a count of nobody is shown as it is.
    nobody = World(sharing=(0, 0, 0, 0))
    rows = rows_below(nobody, "Written alike")
    assert [row[1] for row in rows] == ["20,000", "20,000", "0", "0", "0.0%", "0", "0"]
    assert (
        "0 of the 20,000 customers of the test, 0.0%, are written exactly like at least one "
        "other customer in all 83 facts."
    ) in part_of(page_of(nobody), "## In short")


def test_a_test_that_nobody_is_in_gives_a_page_without_figures():
    world = OUTCOMES["nobody is in the test at all"][0]
    page = page_of(world)
    assert f"## In short - **{CANNOT_SAY}.**" in page
    assert rows_below(world, "The run of the job") == [
        ["Customers of the random part, who all got their scores", "0"],
        ["Quarters", "4"],
        ["Customers in the smallest quarter", "0"],
        ["Customers in the largest quarter", "0"],
        ["Facts that a model may read, of the 83", "57"],
        ["Trees of a model", "200"],
        ["Leaves of a tree, at most", "15"],
        ["Day of the run, in world time", "29 Dec 2026"],
    ]
    assert rows_below(world, "Answer of the rule") == [
        ["Yes: Give a discount", "0", "0", "0", "0", "0"],
        ["No: No discount needed", "0", "0", "0", "0", "0"],
    ]
    # Nobody to count is a blank, and no "not shown": nothing is hidden.
    assert rows_below(world, "Answer") == [["Yes", *[""] * 6], ["No", *[""] * 6]]
    assert [row[1] for row in rows_below(world, "Written alike")] == [
        "0",
        "0",
        "0",
        "0",
        "",
        "0",
        "0",
    ]
    assert "**Two second looks" not in part_of(page, "## In short")
    assert "The three facts take 0 combinations of values" in part_of(page, READINGS)
    assert NOT_SHOWN not in page.replace("is not shown", "").replace("are not shown", "")


def test_the_run_of_the_job_is_shown_as_the_table_gives_it():
    world = World()
    assert rows_below(world, "The run of the job") == [
        ["Customers of the random part, who all got their scores", "20,000"],
        ["Quarters", "4"],
        ["Customers in the smallest quarter", "4,970"],
        ["Customers in the largest quarter", "5,030"],
        ["Facts that a model may read, of the 83", "57"],
        ["Trees of a model", "200"],
        ["Leaves of a tree, at most", "15"],
        ["Day of the run, in world time", "29 Dec 2026"],
    ]
    assert RUN_ON.isoformat() == "2026-12-29"
    made = part_of(page_of(world), "## How the rule is made")
    assert (
        "The scores are an order and no chance: the four quarters are scored by four sets of "
        "models, so a customer is only ever set against the other customers of their own "
        "quarter."
    ) in made


# ----------------------------------------------------------------------------------------
# Tables that do not fit together stop the page
# ----------------------------------------------------------------------------------------

DO_NOT_FIT = "The tables of the rule do not fit together."


def row_of(tables: Tables, name: str, **keys: object) -> Row:
    """The one row of a table with these values."""
    (row,) = [row for row in tables[name] if all(row[key] == value for key, value in keys.items())]
    return row


def answer_row(tables: Tables, answer: int = voucher_rule.YES, rule: int = TWO_MODELS) -> Row:
    return row_of(tables, "voucher_rule", rule_order=rule, answer_order=answer)


def tenth_row(tables: Tables, tenth: int, rule: int = TWO_MODELS) -> Row:
    return row_of(tables, "voucher_rule_by_tenth", rule_order=rule, tenth=tenth)


def check_row(tables: Tables, rule: int = TWO_MODELS) -> Row:
    return row_of(tables, "voucher_rule_check", rule_order=rule)


def the_run(tables: Tables) -> Row:
    return tables["voucher_rule_model"][0]


def same_facts(tables: Tables) -> Row:
    return tables["voucher_same_facts"][0]


def within_facts(tables: Tables) -> Row:
    return tables["voucher_effect_within_facts"][0]


def put(row: Row, **values: object) -> None:
    for column in values:
        assert column in row, column
    row.update(values)


def add(row: Row, column: str, more: float) -> None:
    assert row[column] is not None, column
    row[column] += more


def rebuilt(row: Row, counts: Counts, smallest_group: int, ranges: bool) -> None:
    """Put the counts of another group into a row, with the shares that those counts give."""
    row.update(a_group(members(counts), smallest_group, ranges))


def hide_but_keep(row: Row, column: str) -> None:
    """A row that is not shown, but still gives one of its figures."""
    kept = row[column]
    for name in row:
        if name.startswith(("customers", "share_", "difference")):
            row[name] = None
    row[column] = kept


def two_tenths_of_other_sizes(tables: Tables) -> None:
    rebuilt(tenth_row(tables, 1), (995, 90, 1000, 30), SMALLEST_GROUP, False)
    rebuilt(tenth_row(tables, 2), (1005, 80, 1000, 30), SMALLEST_GROUP, False)


Change = tuple[str, Callable[[Tables], None], str]

# Each of these changes one thing in the tables of the made-up test in which the rule finds
# its customers. The third entry is what the page says when it refuses to be written.
CHANGES: list[Change] = [
    # --- the two answers of an order ---
    (
        "one more customer of the answer yes responded",
        lambda t: add(answer_row(t), "customers_with_voucher_who_responded", 1),
        "a share or the difference is not what the counts give",
    ),
    (
        "the answer yes has one more customer than its two groups",
        lambda t: add(answer_row(t), "customers", 1),
        "the customers are not those with a voucher plus those without",
    ),
    (
        "more customers responded than the group has",
        lambda t: put(answer_row(t), customers_without_voucher_who_responded=5001),
        "more customers responded than the group has",
    ),
    (
        "a share of the answer no is another one",
        lambda t: add(answer_row(t, voucher_rule.NO), "share_with_voucher", 0.001),
        "Two models, the customers with a no: a share or the difference is not what the counts",
    ),
    (
        "the difference of the answer yes is another one",
        lambda t: add(answer_row(t), "difference", 0.001),
        "a share or the difference is not what the counts give",
    ),
    (
        "the range of a share is another one",
        lambda t: add(answer_row(t), "share_with_voucher_lowest", 0.001),
        "a range is not the range that the counts give",
    ),
    (
        "the range of the difference is another one",
        lambda t: add(answer_row(t, voucher_rule.NO), "difference_highest", 0.001),
        "a range is not the range that the counts give",
    ),
    (
        "the range of a share is missing",
        lambda t: put(answer_row(t), share_without_voucher_highest=None),
        "a range is not the range that the counts give",
    ),
    (
        "an answer that is not shown gives a share",
        lambda t: hide_but_keep(answer_row(t), "share_with_voucher"),
        "is not shown and gives a figure all the same",
    ),
    (
        "an answer that is not shown gives a count",
        lambda t: hide_but_keep(answer_row(t), "customers_with_voucher"),
        "is not shown and gives a figure all the same",
    ),
    (
        "an answer that is not shown gives a range",
        lambda t: hide_but_keep(answer_row(t), "difference_lowest"),
        "is not shown and gives a range all the same",
    ),
    (
        "an answer lacks a count",
        lambda t: put(answer_row(t), customers_without_voucher=None),
        "lacks a count",
    ),
    (
        "a count of an answer is no whole number",
        lambda t: put(answer_row(t), customers_with_voucher=5000.0),
        "lacks a count",
    ),
    (
        "an answer shows a count of 1 to 9 customers",
        lambda t: rebuilt(answer_row(t), (5000, 355, 5000, 5), 1, True),
        "Two models, the customers with a yes shows a count of 1 to 9 customers",
    ),
    (
        "an answer shows that 1 to 9 customers did not respond",
        lambda t: rebuilt(answer_row(t), (5000, 4995, 5000, 150), 1, True),
        "shows a count of 1 to 9 customers",
    ),
    (
        "the two answers hold other customers than the test",
        lambda t: rebuilt(answer_row(t), (5000, 356, 5000, 150), SMALLEST_GROUP, True),
        "Two models: the two answers together do not hold the customers of the test that the",
    ),
    (
        "the two answers of another order hold other customers than the test",
        lambda t: rebuilt(
            answer_row(t, voucher_rule.NO, X_LEARNER), (5000, 183, 5010, 165), SMALLEST_GROUP, True
        ),
        "X-learner: the two answers together do not hold the customers of the test that the",
    ),
    (
        "an answer is missing",
        lambda t: t["voucher_rule"].remove(answer_row(t, voucher_rule.NO, LIKELY_TO_RESPOND)),
        "voucher_rule does not have each order with each answer once",
    ),
    (
        "an answer stands in the table twice",
        lambda t: t["voucher_rule"].append(dict(answer_row(t))),
        "voucher_rule does not have each order with each answer once",
    ),
    (
        "an order has another name",
        lambda t: put(answer_row(t), rule_name="Another order"),
        "voucher_rule names an order or an answer that the rules lack",
    ),
    (
        "an answer has other words",
        lambda t: put(answer_row(t), answer="Give 10 percent off"),
        "voucher_rule names an order or an answer that the rules lack",
    ),
    # --- the tenths of an order ---
    (
        "the tenths with a yes are not the customers with a yes",
        lambda t: rebuilt(tenth_row(t, 1), (990, 90, 1000, 30), SMALLEST_GROUP, False),
        "Two models: the tenths with a yes together are not the customers with a yes",
    ),
    (
        "the tenths with a no are not the customers with a no",
        lambda t: rebuilt(tenth_row(t, 10), (1000, 29, 1000, 30), SMALLEST_GROUP, False),
        "Two models: the tenths with a no together are not the customers with a no",
    ),
    (
        "the tenths of another order are not the customers of its answers",
        lambda t: rebuilt(
            tenth_row(t, 3, LIKELY_TO_RESPOND), (1000, 37, 1000, 35), SMALLEST_GROUP, False
        ),
        "Likely to respond: the tenths with a yes together are not the customers with a yes",
    ),
    (
        "the tenths are not equally large",
        two_tenths_of_other_sizes,
        "Two models: the tenths are not equally large",
    ),
    (
        "a share of a tenth is another one",
        lambda t: add(tenth_row(t, 7), "share_without_voucher", 0.001),
        "Two models, tenth 7: a share or the difference is not what the counts give",
    ),
    (
        "the difference of a tenth is another one",
        lambda t: add(tenth_row(t, 2, X_LEARNER), "difference", -0.001),
        "X-learner, tenth 2: a share or the difference is not what the counts give",
    ),
    (
        "a tenth that is not shown gives a figure",
        lambda t: hide_but_keep(tenth_row(t, 4), "difference"),
        "Two models, tenth 4 is not shown and gives a figure all the same",
    ),
    (
        "a tenth shows a count of 1 to 9 customers",
        lambda t: rebuilt(tenth_row(t, 1), (1000, 90, 1000, 5), 1, False),
        "Two models, tenth 1 shows a count of 1 to 9 customers",
    ),
    (
        "a tenth is missing",
        lambda t: t["voucher_rule_by_tenth"].remove(tenth_row(t, 6)),
        "voucher_rule_by_tenth does not have each order with each tenth once",
    ),
    (
        "there is an eleventh tenth",
        lambda t: put(tenth_row(t, 10), tenth=11),
        "voucher_rule_by_tenth does not have each order with each tenth once",
    ),
    (
        "a tenth stands in the table twice",
        lambda t: t["voucher_rule_by_tenth"].append(dict(tenth_row(t, 5))),
        "voucher_rule_by_tenth does not have each order with each tenth once",
    ),
    (
        "a tenth names another order",
        lambda t: put(tenth_row(t, 5), rule_name="Another order"),
        "voucher_rule_by_tenth names an order that the rules lack",
    ),
    # --- the check of an order ---
    (
        "the check of an order is missing",
        lambda t: t["voucher_rule_check"].remove(check_row(t, X_LEARNER)),
        "voucher_rule_check does not have each order once",
    ),
    (
        "the check of an order stands in the table twice",
        lambda t: t["voucher_rule_check"].append(dict(check_row(t))),
        "voucher_rule_check does not have each order once",
    ),
    (
        "the check names another order",
        lambda t: put(check_row(t), rule_name="Another order"),
        "voucher_rule_check names an order that the rules lack",
    ),
    (
        "the range of the check is missing",
        lambda t: put(check_row(t), difference_of_differences_lowest=None),
        "Two models: difference_of_differences_lowest of the check is not what the two answers",
    ),
    (
        "the check of another order has another figure",
        lambda t: add(check_row(t, LIKELY_TO_RESPOND), "difference_of_differences", 0.01),
        "Likely to respond: difference_of_differences of the check is not what the two answers",
    ),
    # --- the run of the job ---
    ("the run has five quarters", lambda t: put(the_run(t), quarters=5), "settings of the plan"),
    ("the run read 56 facts", lambda t: put(the_run(t), inputs=56), "settings of the plan"),
    ("the run grew 201 trees", lambda t: put(the_run(t), trees=201), "settings of the plan"),
    ("the run has 16 leaves", lambda t: put(the_run(t), leaves=16), "settings of the plan"),
    (
        "the day of the run is no day",
        lambda t: put(the_run(t), run_on="2026-12-29"),
        "The run of the job has no day",
    ),
    (
        "the run scored one customer more",
        lambda t: add(the_run(t), "customers", 1),
        "The job did not score the customers of the test that the authors publish",
    ),
    (
        "the run does not say how many customers it scored",
        lambda t: put(the_run(t), customers=None),
        "The run of the job does not say how many customers it scored",
    ),
    (
        "the run gives the size of one quarter only",
        lambda t: put(the_run(t), customers_in_the_smallest_quarter=None),
        "The run of the job gives the size of one quarter only",
    ),
    (
        "the smallest quarter is larger than a quarter of the test",
        lambda t: put(the_run(t), customers_in_the_smallest_quarter=5001),
        "The sizes of the quarters do not fit the customers of the test",
    ),
    (
        "the largest quarter is smaller than a quarter of the test",
        lambda t: put(the_run(t), customers_in_the_largest_quarter=4999),
        "The sizes of the quarters do not fit the customers of the test",
    ),
    (
        "a quarter of 1 to 9 customers is shown",
        lambda t: put(the_run(t), customers_in_the_smallest_quarter=5),
        "The sizes of the quarters do not fit the customers of the test",
    ),
    (
        "the row of the run is about another part",
        lambda t: put(the_run(t), part="Targeted part"),
        "voucher_rule_model does not have one row about the random part",
    ),
    (
        "the row of the run has another number of its part",
        lambda t: put(the_run(t), part_order=2),
        "voucher_rule_model does not have one row about the random part",
    ),
    (
        "the run has two rows",
        lambda t: t["voucher_rule_model"].append(dict(the_run(t))),
        "voucher_rule_model does not have one row about the random part",
    ),
    # --- the customers who are written alike ---
    (
        "the table of the same facts counts another test",
        lambda t: add(same_facts(t), "customers", 1),
        "voucher_same_facts does not count the customers that the authors publish",
    ),
    (
        "the table of the same facts does not count the test",
        lambda t: put(same_facts(t), customers=None),
        "voucher_same_facts does not say how many customers the test has",
    ),
    (
        "there is one more set of facts",
        lambda t: add(same_facts(t), "sets_of_facts", 1),
        "The counts of the customers who are written alike do not fit together",
    ),
    (
        "one more set is shared",
        lambda t: add(same_facts(t), "sets_of_facts_shared", 1),
        "The counts of the customers who are written alike do not fit together",
    ),
    (
        "one more customer shares their facts",
        lambda t: add(same_facts(t), "customers_sharing_their_facts", 1),
        "The counts of the customers who are written alike do not fit together",
    ),
    (
        "fewer customers share their facts than two for each shared set",
        lambda t: put(
            same_facts(t),
            sets_of_facts_shared=1500,
            sets_of_facts=20000 - 2036 + 1500,
        ),
        "The counts of the customers who are written alike do not fit together",
    ),
    (
        "the customers who share their facts are hidden in part only",
        lambda t: put(same_facts(t), customers_sharing_their_facts=None),
        "voucher_same_facts hides the customers who share their facts in part only",
    ),
    (
        "the sets of facts are not counted",
        lambda t: put(same_facts(t), sets_of_facts=None),
        "voucher_same_facts lacks a count",
    ),
    (
        "the share of the customers who share their facts is another one",
        lambda t: add(same_facts(t), "share_of_customers_sharing_their_facts", 0.01),
        "The share of the customers who are written alike is not its count",
    ),
    (
        "more customers stand in a set with both groups than share their facts",
        lambda t: put(same_facts(t), customers_in_sets_with_both_groups=2037),
        "A count of the customers who are written alike does not fit the others",
    ),
    (
        "1 to 9 customers stand in a set with both groups",
        lambda t: put(same_facts(t), customers_in_sets_with_both_groups=5),
        "A count of the customers who are written alike does not fit the others",
    ),
    (
        "all but 1 to 9 customers stand in a set with both groups",
        lambda t: put(same_facts(t), customers_in_sets_with_both_groups=2031),
        "A count of the customers who are written alike does not fit the others",
    ),
    (
        "1 to 9 customers stand in a set of ten or more",
        lambda t: put(same_facts(t), customers_in_sets_of_ten_or_more=9),
        "A count of the customers who are written alike does not fit the others",
    ),
    (
        "1 to 9 customers share their facts",
        lambda t: put(
            same_facts(t),
            sets_of_facts=19998,
            sets_of_facts_shared=3,
            customers_sharing_their_facts=5,
            share_of_customers_sharing_their_facts=5 / 20000,
            customers_in_sets_with_both_groups=0,
            customers_in_sets_of_ten_or_more=0,
        ),
        "The counts of the customers who are written alike do not fit together",
    ),
    (
        "all but 1 to 9 customers share their facts",
        lambda t: put(
            same_facts(t),
            sets_of_facts=1003 + 5,
            sets_of_facts_shared=1003,
            customers_sharing_their_facts=19995,
            share_of_customers_sharing_their_facts=19995 / 20000,
        ),
        "The counts of the customers who are written alike do not fit together",
    ),
    (
        "the table of the same facts has two rows",
        lambda t: t["voucher_same_facts"].append(dict(same_facts(t))),
        "voucher_same_facts does not have one row about the random part",
    ),
    # --- the effect among customers who are alike in three facts ---
    (
        "two facts are held fixed",
        lambda t: put(within_facts(t), facts_held_fixed=2),
        "voucher_effect_within_facts holds other facts fixed than the plan names",
    ),
    (
        "more cells are compared than there are",
        lambda t: put(within_facts(t), cells_compared=9),
        "The cells of voucher_effect_within_facts do not fit together",
    ),
    (
        "the cells are not counted",
        lambda t: put(within_facts(t), cells=None),
        "The cells of voucher_effect_within_facts do not fit together",
    ),
    (
        "the second look counts another test",
        lambda t: add(within_facts(t), "customers", -1),
        "voucher_effect_within_facts does not count the customers of the test",
    ),
    (
        "the second look does not count the test",
        lambda t: put(within_facts(t), customers=None),
        "voucher_effect_within_facts does not say how many customers there are",
    ),
    (
        "the second look has customers and no cell",
        lambda t: put(within_facts(t), cells=0, cells_compared=0),
        "voucher_effect_within_facts does not count the customers of the test",
    ),
    (
        "1 to 9 customers are left out of the second look",
        lambda t: put(within_facts(t), cells_compared=7, customers_left_out=5),
        "The customers that voucher_effect_within_facts leaves out do not fit",
    ),
    (
        "customers are left out though every cell can be compared",
        lambda t: put(within_facts(t), customers_left_out=100),
        "The customers that voucher_effect_within_facts leaves out do not fit",
    ),
    (
        "nobody is left out though a cell cannot be compared",
        lambda t: put(within_facts(t), cells_compared=7),
        "The customers that voucher_effect_within_facts leaves out do not fit",
    ),
    (
        "more customers are left out than the test has",
        lambda t: put(within_facts(t), cells_compared=7, customers_left_out=20001),
        "The customers that voucher_effect_within_facts leaves out do not fit",
    ),
    (
        "the second difference lies above its range",
        lambda t: put(within_facts(t), difference=0.031),
        "The difference of voucher_effect_within_facts does not lie in its range",
    ),
    (
        "the second difference lies below its range",
        lambda t: put(within_facts(t), difference_lowest=0.022),
        "The difference of voucher_effect_within_facts does not lie in its range",
    ),
    (
        "the second difference is missing",
        lambda t: put(within_facts(t), difference=None),
        "The difference of voucher_effect_within_facts does not lie in its range",
    ),
    (
        "a difference is given though no cell can be compared",
        lambda t: put(within_facts(t), cells_compared=0, customers_left_out=20000),
        "voucher_effect_within_facts gives a difference without a cell to compare",
    ),
    (
        "the row of the second look is about another part",
        lambda t: put(within_facts(t), part="Targeted part"),
        "voucher_effect_within_facts does not have one row about the random part",
    ),
    # --- a table that is not there ---
    (
        "a table is missing",
        lambda t: t.pop("voucher_same_facts"),
        "voucher_same_facts is missing",
    ),
    (
        "two tables are missing",
        lambda t: [t.pop("voucher_rule_by_tenth"), t.pop("voucher_rule_model")],
        "voucher_rule_by_tenth and voucher_rule_model are missing",
    ),
]


def test_every_change_has_a_name_of_its_own():
    names = [name for name, _, _ in CHANGES]
    assert len(set(names)) == len(names) == 85


@pytest.mark.parametrize("change", CHANGES, ids=[name for name, _, _ in CHANGES])
def test_a_changed_figure_stops_the_page(change, found):
    _, make, reason = change
    make(found)
    with pytest.raises(FindingsError) as stopped:
        voucher_rule_page.render(found, NO_RUN, World().published)
    said = str(stopped.value)
    assert said.startswith(DO_NOT_FIT) or said.startswith("voucher_"), said
    assert reason in said, said


# The columns of the check of an order: each is worked out again from the two answers.
COLUMNS_OF_THE_CHECK = (
    "customers",
    "customers_with_voucher",
    "customers_without_voucher",
    "share_with_a_yes_with_voucher",
    "share_with_a_yes_without_voucher",
    "standardised_difference",
    "difference_in_standard_errors",
    "difference_with_a_yes",
    "difference_with_a_no",
    "difference_of_differences",
    "difference_of_differences_lowest",
    "difference_of_differences_highest",
    "share_of_vouchers_saved",
    "share_responding_with_vouchers_for_all",
    "share_responding_with_the_rule",
    "share_responding_with_no_vouchers",
    "share_of_responses_kept",
)


@pytest.mark.parametrize("column", COLUMNS_OF_THE_CHECK)
def test_every_figure_of_the_check_is_worked_out_again_before_the_page_is_written(column, found):
    assert set(COLUMNS_OF_THE_CHECK) == set(check_row(found)) - {"rule_order", "rule_name"}
    add(check_row(found), column, 1 if column.startswith("customers") else 0.0001)
    with pytest.raises(FindingsError) as stopped:
        voucher_rule_page.render(found, NO_RUN, World().published)
    assert f"Two models: {column} of the check is not what the two answers give." in str(
        stopped.value
    )


def test_a_count_of_one_to_nine_customers_stops_the_page_even_if_the_tables_show_it():
    """With the rule on small groups switched off, the tables show tenths in which 3, 4 and
    12 customers responded. The page refuses them, whatever the tables say."""
    world = everywhere(SMALL_TENTHS, smallest_group=1)
    tables = world.tables
    assert tenth_row(tables, 1)["customers_without_voucher_who_responded"] == 4
    with pytest.raises(FindingsError, match="tenth 1 shows a count of 1 to 9 customers"):
        voucher_rule_page.render(tables, NO_RUN, world.published)
    # With the rule switched on, the same test gives a page.
    assert f"**{FINDS}.**" in page_of(everywhere(SMALL_TENTHS))


def test_the_line_at_the_half_has_to_give_the_figures_of_the_check(found, monkeypatch):
    """The figures of what the rule saves and keeps reach the page by two routes: from the
    two answers and from the ten tenths. The page compares them before it is written."""
    real_lines = voucher_rule.lines

    def other_lines(tables: Tables, rule: int):
        found_lines = real_lines(tables, rule)
        found_lines[4] = replace(found_lines[4], responding_with_the_line=0.0519)
        return found_lines

    voucher_rule_page.render(found, NO_RUN, World().published)
    monkeypatch.setattr(voucher_rule_page, "lines", other_lines)
    with pytest.raises(
        FindingsError, match="Two models: the line at the half does not give the figures"
    ):
        voucher_rule_page.render(found, NO_RUN, World().published)


def test_two_figures_that_differ_in_their_last_digits_are_the_same_figure(found):
    """BigQuery and Python do not add up decimal numbers in the same order."""
    page = voucher_rule_page.render(found, NO_RUN, World().published)
    for rows in found.values():
        for row in rows:
            for column, value in row.items():
                if isinstance(value, float):
                    row[column] = value * (1 + 2e-13) + 1e-15
    assert voucher_rule_page.render(found, NO_RUN, World().published) == page


def test_writing_the_page_changes_nothing_in_the_tables():
    for world, _ in OUTCOMES.values():
        tables = world.tables
        before = copy.deepcopy(tables)
        voucher_rule_page.render(tables, NO_RUN, world.published)
        voucher_rule.the_check(tables)
        assert tables == before


def test_a_page_that_is_stopped_says_so_and_writes_nothing(found, monkeypatch, tmp_path, capsys):
    """The command of the page: it stops with one line, and leaves page and charts alone."""
    add(answer_row(found), "difference", 0.001)
    page = tmp_path / "voucher_rule.md"
    monkeypatch.setattr(voucher_rule_page, "PAGE", page)
    monkeypatch.setattr(voucher_rule_charts, "FOLDER", tmp_path / "charts")
    monkeypatch.setattr(voucher_rule_page, "saved_tables", lambda: (found, NO_RUN))
    monkeypatch.setattr(voucher_rule_page, "PUBLISHED", World().published)
    assert voucher_rule_page.main() == 1
    assert capsys.readouterr().out.startswith(f"Stopped: {DO_NOT_FIT}")
    assert not page.exists() and not (tmp_path / "charts").exists()


# ----------------------------------------------------------------------------------------
# The charts
# ----------------------------------------------------------------------------------------


@pytest.mark.parametrize("name", OUTCOMES)
def test_every_chart_can_be_drawn_for_every_outcome(name, tmp_path):
    world, _ = OUTCOMES[name]
    tables = world.tables
    drawn = voucher_rule_charts.draw_all(tables, tmp_path)
    assert [path.stem for path in drawn] == [chart.__name__ for chart in voucher_rule_charts.CHARTS]
    for path in drawn:
        width, height = width_and_height(path)
        assert width == voucher_charts.WIDTH_IN_DOTS == round(charts.WIDTH * charts.DPI)
        assert 300 < height < 1500, path.stem
    # Drawn twice from the same tables, a picture is the same file.
    again = voucher_rule_charts.draw_all(tables, tmp_path / "again")
    for picture, same_picture in zip(drawn, again, strict=True):
        assert picture.read_bytes() == same_picture.read_bytes()
    # Drawing changes nothing in the tables.
    assert tables == world.tables


def test_the_page_shows_every_chart_once_and_in_the_order_of_its_parts():
    page = written(World())
    shown = [Path(target).stem for target in re.findall(r"!\[[^\]]*\]\(([^)]+)\)", page)]
    assert shown == [
        "the_voucher_by_answer",
        "yes_against_no",
        "three_ways_to_hand_out_vouchers",
        "the_voucher_by_tenth",
        "what_each_line_keeps",
        "the_effect_two_ways",
    ]
    assert sorted(shown) == sorted(chart.__name__ for chart in voucher_rule_charts.CHARTS)


def test_the_charts_of_the_pages_do_not_share_a_folder_or_a_name():
    others = (
        charts,
        markdown_charts,
        target_charts,
        model_charts,
        replay_charts,
        groups_charts,
        moves_charts,
        lists_charts,
        ranked_charts,
        judged_charts,
        voucher_charts,
        score_charts,
        final_charts,
    )
    folders = [module.FOLDER for module in others] + [voucher_rule_charts.FOLDER]
    assert len(set(folders)) == len(others) + 1
    assert voucher_rule_charts.FOLDER.parent == VOUCHER_RULE.folder
    assert voucher_rule_page.PAGE == Path("docs/voucher_rule.md")
    names = {chart.__name__ for chart in voucher_rule_charts.CHARTS}
    assert len(names) == len(voucher_rule_charts.CHARTS) == 6
    for other in others:
        assert not names & {chart.__name__ for chart in other.CHARTS}


def test_a_chart_with_a_line_of_words_under_it_is_higher(tmp_path):
    """A row that has no mark is explained in a line under the chart."""
    voucher_rule_charts.draw_all(World().tables, tmp_path / "all shown")
    for world, chart in (
        (World(two_models=A_HIDDEN_YES), "the_voucher_by_answer"),
        (World(x_learner=A_HIDDEN_YES), "yes_against_no"),
        (everywhere(A_HIDDEN_TENTH), "the_voucher_by_tenth"),
    ):
        voucher_rule_charts.draw_all(world.tables, tmp_path / chart)
        with_a_line = width_and_height(tmp_path / chart / f"{chart}.png")[1]
        without = width_and_height(tmp_path / "all shown" / f"{chart}.png")[1]
        assert with_a_line > without, chart


def test_what_the_charts_read_from_the_tables(found):
    """The charts take the counts of the test from the two answers of the rule, and work
    out the range of a tenth as the page does."""
    assert voucher_rule_charts.counts_of_the_test(found) == added(SORTED)
    hidden = World(two_models=A_HIDDEN_YES).tables
    # A count that a table leaves empty is never worked out.
    assert voucher_rule_charts.counts_of_the_test(hidden) is None
    by_tenth = voucher_rule.tenths(found)
    for tenth, counts in enumerate(SORTED, start=1):
        assert voucher_rule_charts.difference_in(by_tenth[TWO_MODELS, tenth]) == pytest.approx(
            difference_and_range(counts)
        )
    assert voucher_rule_charts.difference_of_counts(1000, 50, 0, 0) is None
    assert voucher_rule_charts.difference_of_counts(0, 0, 1000, 30) is None
    shown, not_shown = (
        by_tenth[TWO_MODELS, 1],
        voucher_rule.tenths(everywhere(A_HIDDEN_TENTH).tables)[TWO_MODELS, 1],
    )
    assert voucher_rule_charts.difference_in(not_shown) is None
    assert voucher_rule_charts.words_without_a_figure(not_shown) == NOT_SHOWN
    nobody = voucher_rule.tenths(OUTCOMES["nobody is in the test at all"][0].tables)[TWO_MODELS, 1]
    assert voucher_rule_charts.words_without_a_figure(nobody) == voucher_rule_charts.NO_CUSTOMERS
    one_sided = voucher_rule.tenths(OUTCOMES["nobody is without a voucher"][0].tables)[
        TWO_MODELS, 1
    ]
    assert (
        voucher_rule_charts.words_without_a_figure(one_sided)
        == voucher_rule_charts.NOTHING_TO_COMPARE
    )
    assert shown.is_shown and voucher_rule_charts.difference_in(shown) is not None
    assert voucher_rule_charts.lines_below(["a", "b", "a"]) == ["a", "b"]


def test_the_scale_of_what_is_kept_always_holds_nothing_and_all():
    scale = voucher_rule_charts.scale_of_what_is_kept
    assert scale([10.0, 50.0, 98.6]) == [0, 25, 50, 75, 100]
    assert scale([]) == [0, 25, 50, 75, 100]
    # A line that keeps more than all, or less than nothing, makes the scale grow.
    assert scale([150.0]) == [0, 25, 50, 75, 100, 125, 150]
    assert scale([-50.0, 150.0]) == [-50, -25, 0, 25, 50, 75, 100, 125, 150]
    wide = scale([-300.0, 420.0])
    assert wide[0] <= -300 and wide[-1] >= 420 and 0 in wide and 100 in wide
    assert len(wide) <= voucher_rule_charts.MOST_STEPS_UPWARDS + 1
