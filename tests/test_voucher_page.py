"""Step 3.1: the page of the read-out of the voucher test, written from made-up tables.

The page of the step (docs/voucher_test.md) is written by code, from the three result tables
of the step. The code was written before those tables were built from the files of the
test, so it has a sentence for every outcome of the check. These tests write the page from
made-up tables for each outcome:

- the voucher raised the response, it lowered it, or the range of the difference holds zero
- the two groups are not alike, because a fact lies beyond the line or because a fact tells
  the two groups apart completely
- the test cannot be read out, because a group is too small to be shown or nobody is in it

They change a figure of the tables on purpose, one at a time, and the page has to refuse to
be written each time. They work the two rough figures out a second time. And they draw
every chart for every outcome.

The made-up tables feed no result, no chart and no example of the project.

The last two parts of the file were added after the result was known. One holds in place the
caution that the page got after its first reading: how far single facts lie from zero. The
other tests the real page: the saved tables, the page as the code writes it from them, the
verdict and every range worked out a second time with another program, and the pages typed
by hand that repeat a figure of the step.
"""

from __future__ import annotations

import copy
import math
import re
import shutil
import struct
from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path

import pytest
from local_bench import voucher_groups
from scipy.stats import binom, binomtest, norm
from test_voucher_readout import (
    EMPTY_GROUP_WORLD,
    MAIN_WORLD,
    SMALL_GROUP_WORLD,
    counted,
    second_effect,
    second_readout,
    worlds,  # noqa: F401  (a fixture: the made-up worlds as dbt builds them)
)

from retail.discount import voucher_test
from retail.discount.voucher_test import FACTS, Published
from retail.reports import (
    charts,
    groups_charts,
    judged_charts,
    lists_charts,
    markdown_charts,
    model_charts,
    moves_charts,
    ranked_charts,
    replay_charts,
    target_charts,
    voucher_charts,
    voucher_page,
)
from retail.reports.answers import SMALLEST_GROUP, VOUCHER_TEST, AnswersError, check_table
from retail.reports.collect_answers import SOURCE_FILE, saved_answers
from retail.reports.findings import FindingsError, whole
from retail.reports.groups_charts import NOT_SHOWN
from retail.reports.voucher_readout import (
    BALANCE_LINE,
    CANNOT_SAY,
    LOWERED,
    NO_EFFECT,
    NOT_ALIKE,
    PARTS,
    RAISED,
    RANDOM_PART,
    TARGETED_PART,
    VOUCHER_GROUPS,
    WITH_VOUCHER,
    WITHOUT_VOUCHER,
    most_by_chance,
    the_check,
)

ROOT = Path(__file__).parents[1]
PNG_START = b"\x89PNG\r\n\x1a\n"
# A run on GitHub has a number. The made-up tables come from no run.
NO_RUN = "1"
VERDICTS = (RAISED, LOWERED, NO_EFFECT, NOT_ALIKE, CANNOT_SAY)

HEADINGS = [
    "## In short",
    "## The rules were written first",
    "## The test and its two files",
    "## Step one of the check: are the two groups alike?",
    "## The two groups of the test",
    "## Step two of the check: did the voucher change the response?",
    "## The targeted part, next to the test",
    "## What this page cannot say",
    "## What the owner of the project can change",
    "## What comes next",
    "## How this page is made",
]

Row = dict[str, object]
Tables = dict[str, list[Row]]


# ----------------------------------------------------------------------------------------
# Made-up tables
# ----------------------------------------------------------------------------------------


@dataclass(frozen=True)
class World:
    """A made-up voucher test: each group as its customers and how many of them responded.

    "facts" names the facts that differ from the others: the standardised difference, the
    difference in standard errors and the number of different values. Every other fact
    differs by a hair, as chance would have it.
    """

    random_with: tuple[int, int] = (2000, 300)
    random_without: tuple[int, int] = (2000, 200)
    targeted_with: tuple[int, int] = (400, 200)
    targeted_without: tuple[int, int] = (600, 120)
    facts: tuple[tuple[str, tuple[float | None, float | None, int]], ...] = ()
    # The rule on small groups, as dbt applies it. 1 switches it off.
    smallest_group: int = SMALLEST_GROUP

    def rows(self, with_voucher: tuple[int, int], without: tuple[int, int]) -> list[tuple]:
        """A part of the files: the number of the row, the response and the group."""
        return [
            (str(number), str(responded), str(got_voucher))
            for number, (got_voucher, responded) in enumerate(
                voucher_groups(with_voucher[0], with_voucher[1], without[0], without[1])
            )
        ]

    @property
    def published(self) -> dict[int, Published]:
        """What the "authors" of this made-up test would publish: its own counts."""
        return {
            RANDOM_PART: Published(*self.random_with, *self.random_without),
            TARGETED_PART: Published(*self.targeted_with, *self.targeted_without),
        }

    @property
    def tables(self) -> Tables:
        """The three result tables, as dbt would build them."""
        parts = (
            self.rows(self.random_with, self.random_without),
            self.rows(self.targeted_with, self.targeted_without),
        )
        readout = second_readout(parts, self.smallest_group)
        sizes = (self.random_with[0], self.random_without[0])
        # The table of the facts says nothing if a group has 1 to 9 customers, and it has
        # no figure to give if a group holds nobody.
        hidden = any(0 < size < self.smallest_group for size in sizes)
        nobody = sum(sizes) == 0
        special = dict(self.facts)
        balance = []
        for number, fact in enumerate(FACTS):
            size, errors, values = special.get(fact, (0.004, 0.13, 7))
            if min(sizes) == 0:
                size = errors = None
            balance.append(
                {
                    "fact_order": number + 1,
                    "fact": fact,
                    "different_values": None if hidden or nobody else values,
                    "standardised_difference": None if hidden else size,
                    "difference_in_standard_errors": None if hidden else errors,
                }
            )
        return {
            "discount_readout": readout,
            "discount_effect": second_effect(readout),
            "discount_balance": balance,
        }


def in_one_line(text: str) -> str:
    return " ".join(text.split())


def page_of(world: World) -> str:
    return in_one_line(voucher_page.render(world.tables, NO_RUN, world.published))


def table_rows(world: World) -> list[str]:
    """The rows of the tables of the page, each as it is written: on one line."""
    page = voucher_page.render(world.tables, NO_RUN, world.published)
    return [line for line in page.splitlines() if line.startswith("|")]


def width_and_height(picture: Path) -> tuple[int, int]:
    """The size of a PNG picture in dots. It is written right after the start of the file."""
    start = picture.read_bytes()[:24]
    assert start[:8] == PNG_START, f"{picture.name} is not a PNG picture"
    return struct.unpack(">II", start[16:24])


# One world for each thing that the check can say.
A_FACT_BEYOND_THE_LINE = (("f7", (BALANCE_LINE + 0.01, 3.2, 40)),)
A_FACT_THAT_TELLS_THE_GROUPS_APART = (("f3", (None, None, 2)),)
OUTCOMES = {
    "the voucher raised the response": (World(), RAISED),
    "the voucher lowered the response": (
        World(random_with=(2000, 200), random_without=(2000, 300)),
        LOWERED,
    ),
    "a little more with a voucher, and the range holds zero": (
        World(random_with=(2000, 201), random_without=(2000, 200)),
        NO_EFFECT,
    ),
    "a little less with a voucher, and the range holds zero": (
        World(random_with=(2000, 200), random_without=(2000, 201)),
        NO_EFFECT,
    ),
    "a fact lies beyond the line": (World(facts=A_FACT_BEYOND_THE_LINE), NOT_ALIKE),
    "a fact tells the two groups apart": (
        World(facts=A_FACT_THAT_TELLS_THE_GROUPS_APART),
        NOT_ALIKE,
    ),
    "a group of the test is too small to be shown": (
        World(random_without=(5, 2)),
        CANNOT_SAY,
    ),
    "too few customers of a group responded": (World(random_with=(2000, 4)), CANNOT_SAY),
    "nobody is in a group of the test": (World(random_without=(0, 0)), CANNOT_SAY),
    "nobody is in the test at all": (
        World(random_with=(0, 0), random_without=(0, 0)),
        CANNOT_SAY,
    ),
}


@pytest.fixture
def raised() -> Tables:
    return World().tables


# ----------------------------------------------------------------------------------------
# The page for every outcome
# ----------------------------------------------------------------------------------------


@pytest.mark.parametrize("name", OUTCOMES)
def test_the_page_can_be_written_for_every_outcome(name):
    world, verdict = OUTCOMES[name]
    assert the_check(world.tables).verdict == verdict
    page = voucher_page.render(world.tables, NO_RUN, world.published)
    assert page.startswith("# What the vouchers did: the read-out of a real test\n")
    assert [line for line in page.splitlines() if line.startswith("## ")] == HEADINGS
    # A line is at most 100 characters long, unless it is a row of a table, a picture, or one
    # link that cannot be broken: the address of a commit is longer than that by itself.
    assert all(
        len(line) <= 100 or line.startswith(("|", "![")) or " " not in line.strip()
        for line in page.splitlines()
    )
    text = in_one_line(page)
    # The list at the top starts with what the check says, in bold, and says nothing else.
    assert f"## In short - **{verdict}.**" in text
    for other in VERDICTS:
        if other != verdict:
            assert f"**{other}.**" not in text
            assert f". {other}.**" not in text
    assert "None" not in text and "nan" not in text.lower()


def test_the_made_up_tables_have_the_columns_that_dbt_builds(worlds, raised):  # noqa: F811
    built = worlds["main", SMALLEST_GROUP]
    assert set(raised) == set(built) == {table.name for table in VOUCHER_TEST.tables}
    for name, rows in raised.items():
        assert list(rows[0]) == list(built[name][0]), name
        assert len(rows) == len(built[name]), name


def published_of(world: tuple[list, list]) -> dict[int, Published]:
    """The counts of a made-up world of the test bench, as its "authors" would publish them."""
    return {
        part: Published(*counted(rows, 1), *counted(rows, 0))
        for part, rows in zip((RANDOM_PART, TARGETED_PART), world, strict=True)
    }


@pytest.mark.parametrize(
    ("name", "world"),
    [("main", MAIN_WORLD), ("small_group", SMALL_GROUP_WORLD), ("empty_group", EMPTY_GROUP_WORLD)],
)
@pytest.mark.parametrize("smallest_group", [1, SMALLEST_GROUP])
def test_the_page_can_be_written_from_what_dbt_builds(worlds, name, world, smallest_group):  # noqa: F811
    """The tables of the made-up worlds of the test bench, read as dbt left them.

    With the rule on small groups switched off, the tables show counts of 1 to 9 customers.
    The page has to refuse those, whatever the tables say.
    """
    tables = worlds[name, smallest_group]
    small = [
        count
        for rows in world
        for got_voucher in (1, 0)
        for count in (
            counted(rows, got_voucher)[0],
            counted(rows, got_voucher)[1],
            counted(rows, got_voucher)[0] - counted(rows, got_voucher)[1],
        )
        if 0 < count < SMALLEST_GROUP
    ]
    if smallest_group == 1 and small:
        with pytest.raises(FindingsError, match="no count of 1 to 9 customers is shown"):
            voucher_page.render(tables, NO_RUN, published_of(world))
        return
    page = voucher_page.render(tables, NO_RUN, published_of(world))
    assert [line for line in page.splitlines() if line.startswith("## ")] == HEADINGS
    assert len(voucher_charts.CHARTS) == page.count("![")


def test_the_page_says_whose_project_it_is_and_what_the_data_is(raised):
    page = voucher_page.render(raised, NO_RUN, World().published)
    text = in_one_line(page)
    # The paper is named, with a link, and the page says where the test comes from.
    assert "[DESCN (Zhong and others, KDD 2022)](https://arxiv.org/abs/2207.09920)" in text
    assert "Lazada, an online shop in Southeast Asia" in text
    # It is a personal project, and the voucher test is kept apart from H&M's data.
    assert "This is a personal project. Neither Lazada nor H&M has a part in it" in text
    assert "it says nothing about H&M's customers" in text
    # Nothing is ever sent to anybody, and the page cannot be read as a plan to send.
    assert "The project sends nothing to anybody." in text
    assert "It only reads results that a shop published about a past test of its own." in text
    assert "e-mail test" not in text.lower() and "we send" not in text.lower()
    # The discount answer is yes or no. No percentage off and no amount is named.
    assert not re.search(r"[0-9]+ ?% (off|discount)", text)
    assert '"give a discount" or "no discount needed"' in text
    # Totals only: no number of a row, and no name of a column that holds one.
    assert "data_id" not in text
    assert "so nothing public reads them" in text
    # No commit is named but the one with the rules, once the page knows it.
    assert set(re.findall(r"[0-9a-f]{40,}", page)) <= {voucher_page.RULES_COMMIT}


def test_every_picture_has_words_for_readers_who_cannot_see_it(raised):
    page = voucher_page.render(raised, NO_RUN, World().published)
    words = re.findall(r"!\[([^\]]*)\]\(([^)]+)\)", page)
    assert sorted(Path(target).stem for _, target in words) == sorted(
        chart.__name__ for chart in voucher_charts.CHARTS
    )
    for said, target in words:
        assert len(said) > 40
        assert target.startswith(f"../{voucher_charts.FOLDER.as_posix()}/")


# ----------------------------------------------------------------------------------------
# The rules of the page
# ----------------------------------------------------------------------------------------


def test_the_rules_of_the_page_are_those_of_the_decisions_page():
    decisions = in_one_line((ROOT / "docs" / "decisions.md").read_text(encoding="utf-8"))
    start = decisions.index("**Step 3.1: the read-out of the voucher test.**")
    rules = decisions[start : decisions.index(THE_NEXT_STEP, start)]
    # Written down before a number of the project's own.
    assert "before the project worked out a number of its own from the files" in rules
    # The two ranges, the line and the second number.
    assert "The range is the Wilson score interval." in rules
    assert "The range is Newcombe's, built from the Wilson ranges of the two shares." in rules
    assert f"no fact differs by more than {BALANCE_LINE}" in rules
    assert "If the facts had nothing to do with each other, 99 of 100 draws would give 9 or" in (
        rules
    )
    assert voucher_page.the_check is the_check
    # The balance comes first, and each thing that the check can say is named.
    assert "The check has two steps, and the balance comes first." in rules
    assert f'"{NOT_ALIKE}"' in rules
    assert f'"{NO_EFFECT}"' in rules
    assert "the voucher raised the response if the whole 95 percent range" in rules
    # The two rough figures, and when they are shown.
    assert "Only if the check says that the voucher raised the response" in rules
    assert "one divided by the difference" in rules
    assert "the share without a voucher divided by the share with one" in rules
    assert "a voucher keeps nobody from responding who would have responded without one" in rules
    # What the owner can change.
    assert "the 95 percent, the two ways of working out a range, the line of 0.1" in rules
    # The second step was foreseeable, and both pages say so.
    assert "The second step of the check below was foreseeable" in rules
    assert "about four times as large as chance alone would make it" in rules
    page = page_of(World())
    assert "about four times as large as chance alone would make it" in page
    assert "One thing was known before, and no order of work can change that." in page


def test_the_page_knows_the_counts_that_the_authors_publish():
    """The counts of the page's own check are those of the job that loads the files, and
    those of the table on the data card."""
    assert voucher_page.PUBLISHED == {
        RANDOM_PART: voucher_test.RANDOM_PART.published,
        TARGETED_PART: voucher_test.TARGETED_PART.published,
    }
    card = (ROOT / "docs" / "data_card.md").read_text(encoding="utf-8")
    for part, name in ((RANDOM_PART, "Random part"), (TARGETED_PART, "Targeted part")):
        counts = voucher_page.PUBLISHED[part]
        for group, customers, responded in (
            ("With a voucher", counts.with_voucher, counts.with_voucher_responded),
            ("Without a voucher", counts.without_voucher, counts.without_voucher_responded),
        ):
            assert f"| {name} | {group} | {whole(customers)} | {whole(responded)} |" in card
    assert voucher_page.DATA_CARD.startswith("data_card.md#")
    assert "## 2. The voucher test (Lazada)" in card


def test_tables_with_other_counts_than_the_authors_publish_are_refused(raised):
    world = World()
    voucher_page.render(raised, NO_RUN, world.published)
    # Without the counts of the made-up test, the page compares with the real authors'.
    with pytest.raises(FindingsError, match="the counts are the counts that the authors publish"):
        voucher_page.render(raised, NO_RUN)
    for part in (RANDOM_PART, TARGETED_PART):
        for count in (
            "with_voucher",
            "with_voucher_responded",
            "without_voucher",
            "without_voucher_responded",
        ):
            published = dict(world.published)
            published[part] = replace(
                published[part], **{count: getattr(published[part], count) + 1}
            )
            with pytest.raises(FindingsError, match="the counts that the authors publish"):
                voucher_page.render(raised, NO_RUN, published)


def test_the_sentences_about_the_commit_wait_for_it(monkeypatch, raised):
    world = World()
    # As the code was pushed: it could not yet name its own commit or a run.
    for name in ("RULES_COMMIT", "FIRST_TRIAL", "FIRST_BUILD"):
        monkeypatch.setattr(voucher_page, name, "")
    page = page_of(world)
    assert 'on [the decisions page](decisions.md), under "Step 3.1".' in page
    assert "/commit/" not in page and "these checks" not in page
    monkeypatch.setattr(voucher_page, "RULES_COMMIT", "a" * 40)
    monkeypatch.setattr(voucher_page, "FIRST_TRIAL", "111")
    # All three have to be there before a sentence names one of them.
    assert "/commit/" not in page_of(world)
    monkeypatch.setattr(voucher_page, "FIRST_BUILD", "222")
    page = page_of(world)
    assert f"[this commit]({voucher_page.REPOSITORY}/commit/{'a' * 40})" in page
    assert f"[these checks]({voucher_page.REPOSITORY}/actions/runs/111)" in page
    assert f"[this run]({voucher_page.REPOSITORY}/actions/runs/222)" in page
    assert "nobody looked at them" in page
    assert "commit lies between" not in page and "commits lie between" not in page
    monkeypatch.setattr(voucher_page, "COMMITS_BETWEEN", (("b" * 40, "A word was mended."),))
    page = page_of(world)
    assert "One commit lies between the rules and that run. None of them changed a rule:" in page
    assert f"[{'b' * 7}]({voucher_page.REPOSITORY}/commit/{'b' * 40}): A word was mended." in page


def test_the_page_sends_its_readers_to_what_happened_afterwards():
    assert voucher_page.WHAT_HAPPENED == "What happened when the voucher test was read out"
    assert f'under "{voucher_page.WHAT_HAPPENED}"' in page_of(World())


# ----------------------------------------------------------------------------------------
# What the page says for each outcome
# ----------------------------------------------------------------------------------------


def test_the_page_says_so_when_the_voucher_raised_the_response():
    page = page_of(World())
    assert (
        "In the part of the test where chance decided who got a voucher, 15.00% of the 2,000 "
        "customers with a voucher responded, and 10.00% of the 2,000 customers without one. "
        "The difference is 5.00 percentage points."
    ) in page
    assert "so the whole range lies above zero." in page
    assert f"**Step two: the whole range lies above zero. {RAISED}.**" in page
    assert "**Step one holds: the two groups are alike.** No fact lies beyond the line." in page
    assert "Step 3.2 builds on this test." in page
    assert "is asked how to go on" not in page


def test_the_page_says_so_when_the_voucher_lowered_the_response():
    world, _ = OUTCOMES["the voucher lowered the response"]
    page = page_of(world)
    assert "The difference is \u22125.00 percentage points." in page
    assert "so the whole range lies below zero." in page
    assert f"**Step two: the whole range lies below zero. {LOWERED}.**" in page
    # The two rough figures belong to a voucher that raised the response.
    assert "One extra response takes" not in page and "would have responded without" not in page
    assert "\u221250.0 responses for every 1,000 customers with a voucher" in page
    assert "Step 3.2 builds on this test." in page


@pytest.mark.parametrize(
    ("name", "difference"),
    [
        ("a little more with a voucher, and the range holds zero", "0.05"),
        ("a little less with a voucher, and the range holds zero", "\u22120.05"),
    ],
)
def test_the_page_says_so_when_the_range_holds_zero(name, difference):
    world, _ = OUTCOMES[name]
    page = page_of(world)
    assert f"The difference is {difference} percentage points." in page
    assert "That range holds zero, so the test cannot tell this difference from chance." in page
    assert "It does not say that a voucher does nothing" in page
    assert f"**Step two: the range holds zero. {NO_EFFECT}.**" in page
    assert '"the voucher has no effect": a test can be too small to see one.' in page
    assert "**That a voucher does nothing.**" in page
    assert "One extra response takes" not in page
    # The other outcomes do not need that line among the things the page cannot say.
    assert "**That a voucher does nothing.**" not in page_of(World())


def test_the_balance_comes_first_on_the_page_too():
    """A clear difference is not called an effect when a fact lies beyond the line."""
    world, _ = OUTCOMES["a fact lies beyond the line"]
    page = page_of(world)
    assert (
        f"**{NOT_ALIKE}.** One fact of the 83 facts about a customer differs between the two "
        "groups by more than the line of 0.1."
    ) in page
    assert "does not call their difference an effect of the voucher" in page
    assert "**Step one fails: the two groups are not alike.** One fact lies beyond the line" in page
    assert "of 0.1: `f7`. The largest standardised difference is 0.110, in the fact `f7`." in page
    assert "**Step two is not read as an effect.** The range lies above zero." in page
    assert "no range can repair that" in page
    # Nothing is built on the difference: no figure in customers, and no next step as planned.
    assert "responses for every 1,000 customers" not in page
    assert "One extra response takes" not in page
    assert "the owner of the project is asked how to go on before step 3.2 is started" in page
    assert "Step 3.2 builds on this test." not in page
    # The line itself is still alike, in either direction.
    for size, errors in ((BALANCE_LINE, 3.2), (-BALANCE_LINE, -3.2)):
        on_the_line = World(facts=(("f7", (size, errors, 40)),))
        assert f"## In short - **{RAISED}.**" in page_of(on_the_line)
    # Below zero, a fact beyond the line breaks the balance in the same way.
    below = World(facts=(("f7", (-BALANCE_LINE - 0.01, -3.2, 40)),))
    assert f"## In short - **{NOT_ALIKE}.**" in page_of(below)
    assert "The largest standardised difference is 0.110, in the fact `f7`." in page_of(below)


def test_the_page_names_a_fact_that_tells_the_groups_apart():
    world, _ = OUTCOMES["a fact tells the two groups apart"]
    page = page_of(world)
    assert (
        f"**{NOT_ALIKE}.** One fact has one value among the customers with a voucher and "
        "another among those without."
    ) in page
    assert "another among those without: `f3`. Such a fact tells the two groups apart" in page
    assert "| Facts with one value in each group, and not the same one | 1 |" in table_rows(world)
    assert "| Facts that were compared | 82 |" in table_rows(world)
    # Both reasons can be there at once, and many facts are not all written out.
    many = tuple((f"f{number}", (0.2 + number / 100, 9.0, 30)) for number in range(15))
    page = page_of(World(facts=(*many, ("f40", (None, None, 2)), ("f41", (None, None, 2)))))
    assert (
        "15 facts of the 83 facts about a customer differ between the two groups by more "
        "than the line of 0.1, and two facts have one value among the customers with a "
        "voucher and another among those without."
    ) in page
    assert "15 facts lie beyond the line of 0.1: `f0`, `f1`, " in page
    assert "`f10` and `f11` and 3 more." in page
    assert "Two facts have one value among the customers with a voucher" in page
    assert "The largest standardised difference is 0.340, in the fact `f14`." in page


def test_a_fact_with_one_value_only_is_left_out_and_breaks_nothing():
    world = World(facts=(("f3", (None, None, 1)), ("f4", (None, None, 1))))
    page = page_of(world)
    assert f"## In short - **{RAISED}.**" in page
    rows = table_rows(world)
    assert "| Facts with one value only among all customers, which cannot differ | 2 |" in rows
    assert "| Facts that were compared | 81 |" in rows
    assert "which is about 4 of the 81 facts compared here" in page


@pytest.mark.parametrize(
    ("name", "why"),
    [
        ("a group of the test is too small to be shown", "small"),
        ("too few customers of a group responded", "few responded"),
        ("nobody is in a group of the test", "nobody"),
        ("nobody is in the test at all", "nobody"),
    ],
)
def test_the_page_says_so_when_the_test_cannot_be_read_out(name, why):
    world, _ = OUTCOMES[name]
    page = page_of(world)
    assert f"## In short - **{CANNOT_SAY}.** The tables leave a figure empty" in page
    assert "**Step one cannot be read.**" in page
    assert f"**{CANNOT_SAY}.** The check has no figures to be read from." in page
    assert "The difference is not shown" in page
    assert "the owner of the project is asked how to go on before step 3.2 is started" in page
    assert "responses for every 1,000 customers" not in page
    rows = table_rows(world)
    if why == "nobody":
        # A count of nobody is a count, and it is shown. There is no share of nobody.
        assert "| Without a voucher | 0 | 0 |  |  |" in rows
        assert not any(NOT_SHOWN in row for row in rows if row.startswith("| With"))
    else:
        hidden = "With a voucher" if why == "few responded" else "Without a voucher"
        assert f"| {hidden} | {NOT_SHOWN} | {NOT_SHOWN} | {NOT_SHOWN} | {NOT_SHOWN} |" in rows
        assert 'A figure that is "not shown" rests on a count of 1 to 9 customers.' in page
    # The targeted part is still shown, and it is not set against a difference that is not.
    assert "| Targeted part: the shop chose | 50.00% | 20.00% | 30.00 points |" in " ".join(rows)
    assert "A figure of that comparison is not shown here" in page


def test_a_count_of_1_to_9_customers_is_never_written():
    """The small group has 5 customers, 2 of whom responded. Neither number is on the page,
    and nothing that would give one away: not the customers of the part, and no share."""
    world, _ = OUTCOMES["a group of the test is too small to be shown"]
    page = voucher_page.render(world.tables, NO_RUN, world.published)
    rows = [line for line in page.splitlines() if line.startswith("|")]
    assert "| Random part: chance decided | 2,000 | not shown | not shown | not shown |" in rows
    assert not re.search(r"\| [1-9] \|", page)
    assert "2,005" not in page and "40.00%" not in page
    # Too few customers responded: the customers of the group are hidden with them, because
    # the two together give the count of those who did not respond.
    world, _ = OUTCOMES["too few customers of a group responded"]
    rows = table_rows(world)
    assert "| Random part: chance decided | not shown | 2,000 | not shown | not shown |" in rows
    assert "0.20%" not in " ".join(rows)


def test_the_tables_of_the_page_hold_the_figures_of_the_result_tables():
    world = World(random_with=(94000, 3500), random_without=(87000, 2900))
    rows = table_rows(world)
    assert "| Random part: chance decided | 94,000 | 87,000 | 181,000 | 51.9% |" in rows
    assert "| Targeted part: the shop chose | 400 | 600 | 1,000 | 40.0% |" in rows
    readout = {
        (row["part_order"], row["group_order"]): row for row in world.tables["discount_readout"]
    }
    for group, name in ((1, "With a voucher"), (2, "Without a voucher")):
        row = readout[RANDOM_PART, group]
        assert (
            f"| {name} | {whole(row['customers'])} | {whole(row['customers_who_responded'])} | "
            f"{100 * row['share_responded']:.2f}% | {100 * row['share_lowest']:.2f}% to "
            f"{100 * row['share_highest']:.2f}% |"
        ) in rows
    effect = {row["part_order"]: row for row in world.tables["discount_effect"]}
    for part, name in (
        (RANDOM_PART, "Random part: chance decided"),
        (TARGETED_PART, "Targeted part: the shop chose"),
    ):
        row = effect[part]
        assert (
            f"| {name} | {100 * row['share_with_voucher']:.2f}% | "
            f"{100 * row['share_without_voucher']:.2f}% | {100 * row['difference']:.2f} points "
            f"| {100 * row['difference_lowest']:.2f} to {100 * row['difference_highest']:.2f} "
            "points |"
        ) in rows
    assert "| Facts about a customer in the files | 83 |" in rows
    assert "| Largest standardised difference, without its sign | 0.004 (`f0`) |" in rows


def test_the_two_rough_figures_are_worked_out_from_the_difference():
    """A second calculation, straight from the four counts of the made-up test."""
    world = World(random_with=(94000, 3500), random_without=(87000, 2900))
    page = page_of(world)
    share_with, share_without = 3500 / 94000, 2900 / 87000
    difference = share_with - share_without
    effect = next(
        row for row in world.tables["discount_effect"] if row["part_order"] == RANDOM_PART
    )
    assert effect["difference"] == pytest.approx(difference)
    lowest, highest = effect["difference_lowest"], effect["difference_highest"]
    assert 0 < lowest < difference < highest

    def rough(number: float) -> str:
        """Two digits that count, as the page writes a rough figure of 100 or more."""
        assert 100 <= number < 1000
        return str(round(number / 10) * 10)

    assert (
        f"{1000 * difference:+.1f} responses for every 1,000 customers with a voucher, with a "
        f"range from {1000 * lowest:+.1f} to {1000 * highest:+.1f}."
    ) in page
    assert (
        f"**One extra response takes about {rough(1 / difference)} vouchers.** That is one "
        "divided by the difference. At the two ends of the range it is about "
        f"{rough(1 / highest)} and about {rough(1 / lowest)} vouchers."
    ) in page
    anyway = round(100 * share_without / share_with)
    assert 50 < anyway < 100
    assert (
        f"**About {anyway} of 100 customers who responded with a voucher would have responded "
        "without one.** That is the share of the customers without a voucher who responded, "
        "divided by the share with one."
    ) in page
    # That reading needs an assumption, and the page names it next to the figure.
    assert (
        "It rests on one assumption, which no test can check for a single customer: a voucher "
        "keeps nobody from responding who would have responded without one. If it keeps some, "
        "the true figure is lower."
    ) in page
    assert "So most of the customers who responded with a voucher would have responded" in page
    # The list at the top gives the same figures, and the assumption with them.
    assert (
        f"of every 1,000 customers with a voucher, about {1000 * difference:.1f} more responded "
        "than would have without one. That is one extra response for about "
        f"{rough(1 / difference)} vouchers. And about {anyway} of 100 customers who responded "
        "with a voucher would have responded without one, if a voucher keeps nobody from "
        "responding."
    ) in page


def test_most_is_said_only_of_more_than_a_half():
    """With a voucher 30% respond and without one 10%: a third would have responded anyway."""
    page = page_of(World(random_with=(2000, 600), random_without=(2000, 200)))
    assert "**About 33 of 100 customers who responded with a voucher would have" in page
    assert "So most of the customers" not in page
    # A share that would round to all 100 is not written as all.
    assert voucher_page.of_a_hundred(0.9951) == "more than 99 of 100"
    assert voucher_page.of_a_hundred(0.994) == "about 99 of 100"


def test_how_a_rough_figure_is_written():
    assert voucher_page.about(268.4) == "270"
    assert voucher_page.about(26.84) == "27"
    assert voucher_page.about(2.684) == "2.7"
    assert voucher_page.about(1234.5) == "1,200"
    assert voucher_page.about(99.6) == "100"
    assert voucher_page.about(10.0) == "10"


def test_a_difference_that_is_not_zero_is_not_written_as_zero():
    assert voucher_page.digits_for(0.0037, 0.002, 0.0054) == 2
    assert voucher_page.digits_for(0.00001) == 3
    assert voucher_page.digits_for(None, 0.0) == 2
    assert voucher_page.points(-0.0037) == "\u22120.37"
    assert voucher_page.small(0.0000042) == "0.000004"
    assert voucher_page.small(0.0123) == "0.012"
    # A hair of a difference between two large groups.
    world = World(random_with=(400000, 40012), random_without=(400000, 40000))
    page = page_of(world)
    assert "The difference is 0.003 percentage points." in page
    assert "The difference is 0.00 percentage points" not in page


@pytest.mark.parametrize(
    ("beyond", "said"),
    [
        (0, "No fact differs by more than chance gives in 95 of 100 draws."),
        (1, "One fact differs by more than chance gives in 95 of 100 draws."),
        (9, "Nine facts differ by more than chance gives in 95 of 100 draws."),
        (10, "10 facts differ by more than chance gives in 95 of 100 draws."),
    ],
)
def test_the_count_beyond_chance_gets_the_sentence_that_was_written_for_it(beyond, said):
    """Chance gives 9 or fewer of 83 facts in 99 of 100 draws. One sentence was written for
    a count up to there and one for a higher count."""
    facts = tuple((f"f{number}", (0.02, 2.5, 30)) for number in range(beyond))
    page = page_of(World(facts=facts))
    assert f"## In short - **{RAISED}.**" in page
    assert said in page
    assert f"| Facts that differ by more than chance gives in 95 of 100 draws | {beyond} |" in (
        table_rows(World(facts=facts))
    )
    assert "which is about 4 of the 83 facts compared here" in page
    assert "99 of 100 draws would give 9 or fewer." in page
    within = "That is a count that chance alone gives, so both yardsticks say the same"
    more = "which is more than that. The number has no line because nobody outside the shop"
    assert (within in page) is (beyond <= 9)
    assert (more in page) is (beyond > 9)
    if beyond > 9:
        assert "a fact that was measured after the vouchers went out can differ" in page
        assert "The line of the check is about the size of a difference, and no fact is" in page
        assert "So the count is higher than chance alone explains under that reading." in page
    # Exactly at the limit of chance is not beyond it.
    on_the_limit = World(facts=(("f0", (0.02, 1.959963984540054, 30)),))
    assert "No fact differs by more than chance gives" in page_of(on_the_limit)


@pytest.mark.parametrize(
    ("targeted_with", "targeted_without", "said"),
    [
        ((400, 200), (600, 120), "30.00 percentage points apart, and in the test 5.00: the gap "
         "is about 6.0 times as large where the shop chose."),
        ((400, 60), (600, 48), "7.00 percentage points apart, and in the test 5.00: the gap "
         "is larger where the shop chose."),
        ((400, 48), (600, 60), "2.00 percentage points apart, and in the test 5.00: in these "
         "files the gap is not larger where the shop chose."),
        ((400, 40), (600, 240), "30.00 percentage points apart, and in the test 5.00: the gap "
         "is about 6.0 times as large where the shop chose."),
    ],
)  # fmt: skip
def test_the_targeted_part_is_set_next_to_the_test(targeted_with, targeted_without, said):
    page = page_of(World(targeted_with=targeted_with, targeted_without=targeted_without))
    assert page.count(said) == 2
    assert "this page does not call the difference of the targeted part an effect" in page
    assert "The two parts hold different customers" in page
    assert "It decides nothing and has no check." in page


@pytest.mark.parametrize(
    ("random_with", "random_without", "apart"),
    [((2000, 300), (2000, 200), True), ((2000, 215), (2000, 200), False)],
)
def test_the_page_says_whether_the_two_ranges_overlap(random_with, random_without, apart):
    page = page_of(World(random_with=random_with, random_without=random_without))
    assert ("The two ranges do not overlap" in page) is apart
    assert ("The two ranges overlap. That alone decides nothing." in page) is not apart


# ----------------------------------------------------------------------------------------
# A figure that was changed stops the page
# ----------------------------------------------------------------------------------------


def the_group(tables: Tables, part: int, group: int) -> Row:
    return next(
        row
        for row in tables["discount_readout"]
        if (row["part_order"], row["group_order"]) == (part, group)
    )


def the_effect(tables: Tables, part: int) -> Row:
    return next(row for row in tables["discount_effect"] if row["part_order"] == part)


def the_fact(tables: Tables, name: str) -> Row:
    return next(row for row in tables["discount_balance"] if row["fact"] == name)


def other_customers_than_the_authors_publish(tables: Tables) -> None:
    the_group(tables, RANDOM_PART, 1)["customers"] += 1


def other_responses_than_the_authors_publish(tables: Tables) -> None:
    the_group(tables, TARGETED_PART, 2)["customers_who_responded"] -= 1


def more_customers_responded_than_the_group_has(tables: Tables) -> None:
    the_group(tables, RANDOM_PART, 2)["customers_who_responded"] = 2001


def a_share_that_is_not_its_count(tables: Tables) -> None:
    the_group(tables, RANDOM_PART, 1)["share_responded"] += 0.001


def a_range_of_a_share_that_starts_elsewhere(tables: Tables) -> None:
    the_group(tables, RANDOM_PART, 2)["share_lowest"] -= 0.0001


def a_range_of_a_share_that_ends_elsewhere(tables: Tables) -> None:
    the_group(tables, TARGETED_PART, 1)["share_highest"] += 0.0001


def a_group_that_is_shown_without_its_share(tables: Tables) -> None:
    the_group(tables, RANDOM_PART, 1)["share_responded"] = None


def a_hidden_group_that_shows_a_share(tables: Tables) -> None:
    row = the_group(tables, TARGETED_PART, 1)
    row["customers"] = row["customers_who_responded"] = None


def customers_without_those_who_responded(tables: Tables) -> None:
    the_group(tables, RANDOM_PART, 1)["customers_who_responded"] = None


def a_part_with_other_customers_than_its_groups(tables: Tables) -> None:
    the_effect(tables, RANDOM_PART)["customers"] += 1


def a_share_with_a_voucher_that_is_not_its_count(tables: Tables) -> None:
    the_effect(tables, TARGETED_PART)["share_of_customers_with_voucher"] = 0.5


def a_share_of_a_part_that_is_not_the_share_of_its_group(tables: Tables) -> None:
    the_effect(tables, RANDOM_PART)["share_without_voucher"] += 0.001


def a_difference_that_is_not_the_two_shares(tables: Tables) -> None:
    the_effect(tables, RANDOM_PART)["difference"] += 0.001


def a_range_of_the_difference_that_starts_elsewhere(tables: Tables) -> None:
    the_effect(tables, RANDOM_PART)["difference_lowest"] -= 0.0001


def a_range_of_the_difference_that_ends_elsewhere(tables: Tables) -> None:
    the_effect(tables, TARGETED_PART)["difference_highest"] += 0.0001


def a_difference_without_its_range(tables: Tables) -> None:
    the_effect(tables, RANDOM_PART)["difference_highest"] = None


def a_part_without_its_customers(tables: Tables) -> None:
    the_effect(tables, TARGETED_PART)["customers"] = None


def a_fact_is_missing(tables: Tables) -> None:
    del tables["discount_balance"][17]


def a_fact_stands_there_twice(tables: Tables) -> None:
    tables["discount_balance"].append(dict(the_fact(tables, "f5")))


def a_fact_with_one_figure_only(tables: Tables) -> None:
    the_fact(tables, "f20")["difference_in_standard_errors"] = None


def the_two_figures_of_a_fact_point_in_opposite_directions(tables: Tables) -> None:
    the_fact(tables, "f20")["difference_in_standard_errors"] = -0.13


def a_fact_with_one_value_that_differs(tables: Tables) -> None:
    the_fact(tables, "f20")["different_values"] = 1


def a_fact_that_takes_no_value(tables: Tables) -> None:
    the_fact(tables, "f20")["different_values"] = 0


def a_fact_without_the_number_of_its_values(tables: Tables) -> None:
    the_fact(tables, "f20")["different_values"] = None


def a_figure_of_a_fact_that_is_no_number(tables: Tables) -> None:
    the_fact(tables, "f20")["standardised_difference"] = math.inf


def a_part_under_another_name(tables: Tables) -> None:
    the_effect(tables, TARGETED_PART)["part"] = "Another part"


def the_two_groups_have_changed_names(tables: Tables) -> None:
    for row in tables["discount_readout"]:
        row["voucher_group"] = {
            "With a voucher": "Without a voucher",
            "Without a voucher": "With a voucher",
        }[row["voucher_group"]]


def a_group_is_missing(tables: Tables) -> None:
    del tables["discount_readout"][3]


CHANGES: list[Callable[[Tables], None]] = [
    other_customers_than_the_authors_publish,
    other_responses_than_the_authors_publish,
    more_customers_responded_than_the_group_has,
    a_share_that_is_not_its_count,
    a_range_of_a_share_that_starts_elsewhere,
    a_range_of_a_share_that_ends_elsewhere,
    a_group_that_is_shown_without_its_share,
    a_hidden_group_that_shows_a_share,
    customers_without_those_who_responded,
    a_part_with_other_customers_than_its_groups,
    a_share_with_a_voucher_that_is_not_its_count,
    a_share_of_a_part_that_is_not_the_share_of_its_group,
    a_difference_that_is_not_the_two_shares,
    a_range_of_the_difference_that_starts_elsewhere,
    a_range_of_the_difference_that_ends_elsewhere,
    a_difference_without_its_range,
    a_part_without_its_customers,
    a_fact_is_missing,
    a_fact_stands_there_twice,
    a_fact_with_one_figure_only,
    the_two_figures_of_a_fact_point_in_opposite_directions,
    a_fact_with_one_value_that_differs,
    a_fact_that_takes_no_value,
    a_fact_without_the_number_of_its_values,
    a_figure_of_a_fact_that_is_no_number,
    a_part_under_another_name,
    the_two_groups_have_changed_names,
    a_group_is_missing,
]


@pytest.mark.parametrize("change", CHANGES, ids=lambda change: change.__name__)
def test_a_figure_that_was_changed_stops_the_page(raised, change):
    world = World()
    voucher_page.render(raised, NO_RUN, world.published)
    change(raised)
    with pytest.raises(FindingsError):
        voucher_page.render(raised, NO_RUN, world.published)


def test_a_count_of_1_to_9_stops_the_page_even_if_the_tables_show_it():
    """With the rule on small groups switched off, the tables show 4 customers who
    responded. The page has a rule of its own and does not write them."""
    world = World(random_with=(2000, 4), smallest_group=1)
    assert the_group(world.tables, RANDOM_PART, 1)["customers_who_responded"] == 4
    with pytest.raises(FindingsError, match="no count of 1 to 9 customers is shown"):
        voucher_page.render(world.tables, NO_RUN, world.published)
    # The customers who did not respond are a count as well: 2,000 minus 1,995.
    world = World(random_with=(2000, 1995), smallest_group=1)
    with pytest.raises(FindingsError, match="and none can be worked out"):
        voucher_page.render(world.tables, NO_RUN, world.published)


def test_two_figures_that_differ_in_the_last_digits_are_the_same_figure(raised):
    """BigQuery and the page divide in their own ways, so the last digits can differ."""
    for row in raised["discount_readout"]:
        for column in ("share_responded", "share_lowest", "share_highest"):
            row[column] = row[column] * (1 + 1e-13)
    for row in raised["discount_effect"]:
        for column in ("difference", "difference_lowest", "difference_highest"):
            row[column] = row[column] * (1 - 1e-13)
    voucher_page.render(raised, NO_RUN, World().published)


def test_the_check_of_the_tables_changes_nothing(raised):
    before = copy.deepcopy(raised)
    voucher_page.check_the_tables(raised, World().published)
    voucher_page.render(raised, NO_RUN, World().published)
    assert raised == before


# ----------------------------------------------------------------------------------------
# The charts
# ----------------------------------------------------------------------------------------


@pytest.mark.parametrize("name", OUTCOMES)
def test_every_chart_can_be_drawn_for_every_outcome(name, tmp_path):
    world, _ = OUTCOMES[name]
    tables = world.tables
    drawn = voucher_charts.draw_all(tables, tmp_path)
    assert [path.stem for path in drawn] == [chart.__name__ for chart in voucher_charts.CHARTS]
    for path in drawn:
        width, height = width_and_height(path)
        assert width == voucher_charts.WIDTH_IN_DOTS == round(charts.WIDTH * charts.DPI)
        assert 300 < height < 1100
    # Drawn twice from the same tables, a picture is the same file.
    again = voucher_charts.draw_all(tables, tmp_path / "again")
    for picture, same_picture in zip(drawn, again, strict=True):
        assert picture.read_bytes() == same_picture.read_bytes()


def test_a_chart_with_a_line_of_words_under_it_is_higher(tmp_path):
    voucher_charts.draw_all(World().tables, tmp_path / "all shown")
    hidden, _ = OUTCOMES["a group of the test is too small to be shown"]
    voucher_charts.draw_all(hidden.tables, tmp_path / "hidden")
    for chart in voucher_charts.CHARTS:
        with_a_line = width_and_height(tmp_path / "hidden" / f"{chart.__name__}.png")[1]
        without = width_and_height(tmp_path / "all shown" / f"{chart.__name__}.png")[1]
        assert with_a_line > without, chart.__name__
    # A fact that is not drawn has its line of words as well, and so has the key of the
    # facts beyond chance.
    not_drawn = World(facts=(("f3", (None, None, 1)), ("f9", (None, None, 2))))
    beyond_chance = World(facts=(("f9", (0.03, 2.5, 30)),))
    plain = width_and_height(tmp_path / "all shown" / "balance_of_the_facts.png")[1]
    for world in (not_drawn, beyond_chance):
        picture = voucher_charts.balance_of_the_facts(world.tables, tmp_path / "more")
        assert width_and_height(picture)[1] > plain


def test_the_scale_of_the_facts_always_holds_the_two_lines():
    reach, step = voucher_charts.scale_of_the_facts(0.0)
    assert reach > BALANCE_LINE and step == 0.05
    assert voucher_charts.scale_of_the_facts(0.09) == (reach, step)
    # A fact beyond the line makes the scale grow to the next mark beyond it.
    assert voucher_charts.scale_of_the_facts(0.31) == (pytest.approx(0.4), 0.2)
    assert voucher_charts.scale_of_the_facts(1.3) == (pytest.approx(1.5), 0.5)


def test_what_a_chart_writes_at_a_mark():
    assert voucher_charts.as_percent(0.037) == "3.70%"
    assert voucher_charts.in_points(0.0037) == "+0.37"
    assert voucher_charts.in_points(-0.0037) == "\u22120.37"
    assert voucher_charts.in_points(-0.0472, sign=False) == "4.72"
    assert voucher_charts.without_unit(-0.1) == "\u22120.10"
    assert voucher_charts.without_unit(0.0) == "0"
    assert voucher_charts.step_for(0.04) == 0.01
    assert voucher_charts.step_for(0.3) == 0.05
    assert voucher_charts.digits_of(0.005) == 1 and voucher_charts.digits_of(0.01) == 0
    assert voucher_charts.words_for_no_figure(0) == voucher_charts.NO_CUSTOMERS
    assert voucher_charts.words_for_no_figure(None) == voucher_charts.NOT_SHOWN == NOT_SHOWN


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
    )
    folders = [module.FOLDER for module in others] + [voucher_charts.FOLDER]
    assert len(set(folders)) == len(others) + 1
    assert voucher_charts.FOLDER.parent == VOUCHER_TEST.folder
    names = {chart.__name__ for chart in voucher_charts.CHARTS}
    assert len(names) == len(voucher_charts.CHARTS) == 4
    for other in others:
        assert not names & {chart.__name__ for chart in other.CHARTS}


# ----------------------------------------------------------------------------------------
# How far single facts lie from zero
# ----------------------------------------------------------------------------------------
#
# Everything from here on was added after the result was known. The tests above are those
# that were pushed with the code of the page. Three of them were brought in line with a page
# that names its commit: a line may hold one long link, the page may name the commit with
# the rules, and the test of the sentences about the commit starts from a page that does
# not know its commit yet.
#
# The sentences on the balance that were written in advance say how many facts differ by
# more than chance. They do not say how far a single fact lies from zero. The real table
# held facts so far out that neither chance nor those sentences explain them, so the page
# got a caution, and it marks the caution as added afterwards. These tests hold it in place
# on made-up tables: it is written where it is true, and nowhere else.

ADDED = voucher_page.ADDED_AFTERWARDS
THE_THREE_CAUTIONS = (
    f"**A caution, {ADDED}.**",
    f"**{ADDED.capitalize()}: how far single facts lie from zero.**",
    "**Whether chance alone decided who got a voucher.**",
)


def chance_of_a_fact_beyond(distance: float) -> float:
    """The chance that a single fact lies further from zero than so many standard errors,
    by the bell curve. Worked out with the error function, which the page does not use."""
    return math.erfc(distance / math.sqrt(2))


@pytest.mark.parametrize("compared", [1, 2, 10, 82, 83, 500])
def test_how_far_chance_leaves_the_furthest_of_many_facts(compared):
    """The chances of all compared facts together add up to 1 in 100, whatever the facts
    have to do with each other."""
    yardstick = voucher_page.furthest_by_chance(compared)
    assert compared * chance_of_a_fact_beyond(yardstick) == pytest.approx(0.01, rel=1e-9)
    # More facts have more chances, so the furthest of them may lie further out.
    assert voucher_page.furthest_by_chance(compared + 1) > yardstick
    # One fact alone: 99 of 100 draws lie within 2.58 standard errors.
    assert voucher_page.furthest_by_chance(1) == pytest.approx(2.5758, abs=1e-4)
    assert voucher_page.furthest_by_chance(82) == pytest.approx(3.8422, abs=1e-4)


def test_a_fact_that_lies_far_from_zero_gets_a_caution_in_three_places():
    world = World(facts=(("f7", (0.03, 6.2, 40)),))
    page = page_of(world)
    # The check and its verdict are as they were: the line is about size, and 0.03 is
    # within it.
    assert the_check(world.tables).verdict == RAISED
    assert f"## In short - **{RAISED}.**" in page
    assert "**Step one holds: the two groups are alike.** No fact lies beyond the line." in page
    for words in THE_THREE_CAUTIONS:
        assert page.count(words) == 1, words
    assert (
        f"**A caution, {ADDED}.** One of the 83 compared facts differs between the two groups "
        "by more than chance explains if every row is a customer of its own, whatever the "
        "facts have to do with each other: `f7` lies 6.20 standard errors from zero. The "
        "difference is small in size, at most 0.030 of the spread of a fact, so the line of "
        "the check is not crossed. But it leaves three readings that the files cannot tell "
        "apart: such a fact was measured after the vouchers went out, or the two groups are "
        "not what chance alone gives, or one customer stands in many rows. In the second "
        "case a part of the difference in the response is not the work of the voucher, and "
        "in the third the ranges on this page are too narrow."
    ) in page
    yardstick = voucher_page.furthest_by_chance(83)
    assert (
        "chance alone leaves even the furthest of the 83 compared facts within "
        f"{yardstick:.2f} standard errors of zero in at least 99 of 100 draws. One fact lies "
        "further out: `f7` at +6.20 standard errors. So chance does not explain it if every "
        "row is a customer of its own, as this page counts, and facts that hang together do "
        "not either"
    ) in page
    # The three readings, each with what follows from it.
    assert (
        "Three readings are left, and the files cannot tell them apart. Such a fact was "
        "measured after the vouchers went out and moved because of the voucher: then the "
        "draw is not at fault. Or the two groups of the file are not what chance alone gives,"
    ) in page
    assert (
        "then the groups differed a little before any voucher, and a part of the difference "
        "in the response can come from that and not from the voucher. Or one customer stands "
        "in many rows of the file, in the same group each time: then a standard error on "
        "this page is smaller than it should be, the fact lies less far from zero than the "
        "table says, and the ranges of the response are too narrow as well."
    ) in page
    assert (
        "The difference is small in size: in this fact the two groups lie 0.030 of the spread "
        "apart, where the line of the check is 0.1. So the check stands as it was set, and the "
        "two groups count as alike."
    ) in page
    assert "Step 3.2 has to say in its rules how it deals with this, before its results." in page
    assert (
        "**Whether chance alone decided who got a voucher.** The authors say that it did. One "
        "fact differs between the two groups by more than chance explains if every row is a "
        "customer of its own, and the files cannot say why."
    ) in page
    assert "The part on the balance above has the three readings." in page
    # The sentence that was written in advance about rows and customers stands as it was.
    assert (
        "The authors do not say whether one customer can stand in several rows. If one does, "
        "the ranges on this page are narrower than they should be."
    ) in page
    assert f"This line was {ADDED}." in page
    # One fact beyond 1.96 is a count that chance alone gives. But the page does not go on
    # to say that nothing speaks against a fair draw.
    assert "The count here is 1. That is a count that chance alone gives." in page
    assert "nothing in the facts speaks against a fair draw" not in page


def test_the_caution_names_the_facts_the_furthest_first():
    world = World(
        facts=(
            ("f3", (-0.045, -9.67, 2)),
            ("f9", (0.052, 11.01, 2)),
            ("f20", (0.023, 4.91, 2)),
            ("f30", (-0.017, -3.58, 144)),
        )
    )
    page = page_of(world)
    assert f"## In short - **{RAISED}.**" in page
    assert (
        f"**A caution, {ADDED}.** Three of the 83 compared facts differ between the two groups "
        "by more than chance explains if every row is a customer of its own, whatever the "
        "facts have to do with each other: the furthest, `f9`, lies 11.01 standard errors "
        "from zero. The differences are small in size, at most 0.052 of the spread of a "
        "fact, so the line of the check is not crossed. But they leave three readings"
    ) in page
    assert (
        "Three facts lie further out: `f9` at +11.01 standard errors, `f3` at \u22129.67 and "
        "`f20` at +4.91. So chance does not explain them if every row is a customer of its "
        "own"
    ) in page
    assert "the facts lie less far from zero than the table says" in page
    assert (
        "The differences are small in size: in these facts the two groups lie 0.052, 0.045 "
        "and 0.023 of the spread apart"
    ) in page
    assert (
        "Three facts differ between the two groups by more than chance explains if every row "
        "is a customer of its own, and the files cannot say why."
    ) in page
    # The fourth fact lies beyond 1.96 standard errors and within the yardstick: it is
    # counted by the second number and not named by the caution.
    assert "`f30`" not in page
    assert "| Facts that differ by more than chance gives in 95 of 100 draws | 4 |" in (
        table_rows(world)
    )


def test_many_facts_far_from_zero_are_not_all_written_out():
    facts = tuple((f"f{number}", (0.02 + number / 1000, 5.0 + number, 30)) for number in range(15))
    page = page_of(World(facts=facts))
    assert f"## In short - **{RAISED}.**" in page
    assert "15 of the 83 compared facts differ between the two groups" in page
    assert "the furthest, `f14`, lies 19.00 standard errors from zero" in page
    assert "15 facts lie further out: `f14` at +19.00 standard errors, `f13` at +18.00, " in page
    assert "`f4` at +9.00 and `f3` at +8.00 and 3 more." in page
    assert "in these facts the two groups lie at most 0.034 of the spread apart" in page
    # The sentence that was written in advance for a high count stands in front of it,
    # word for word.
    assert (
        "The count here is 15, which is more than that. The number has no line because nobody "
        "outside the shop can say what chance gives here, and two things can lie behind such "
        "a count that the files cannot tell apart."
    ) in page


@pytest.mark.parametrize(
    ("facts", "why"),
    [
        ((), "every fact differs by a hair"),
        ((("f7", (0.02, 3.2, 40)),), "beyond 1.96 standard errors, and within the yardstick"),
        (
            tuple((f"f{number}", (0.02, 2.5, 30)) for number in range(12)),
            "many facts a little beyond chance, and none far out",
        ),
        ((("f7", (BALANCE_LINE + 0.01, 30.0, 40)),), "the two groups are not alike"),
        ((("f7", (0.03, 30.0, 40)), ("f3", (None, None, 2))), "a fact tells the groups apart"),
    ],
)
def test_no_caution_where_no_fact_lies_far_out_or_the_groups_are_not_alike(facts, why):
    page = page_of(World(facts=facts))
    for words in THE_THREE_CAUTIONS:
        assert words not in page, why
    assert ADDED not in page.lower(), why


def test_no_caution_where_the_balance_cannot_be_read():
    for name in (
        "a group of the test is too small to be shown",
        "nobody is in a group of the test",
        "nobody is in the test at all",
    ):
        world, _ = OUTCOMES[name]
        far = replace(world, facts=(("f7", (0.03, 30.0, 40)),))
        assert voucher_page.far_from_zero(far.tables) == []
        assert ADDED not in page_of(far).lower()


def test_a_fact_exactly_at_the_yardstick_is_not_beyond_it():
    yardstick = voucher_page.furthest_by_chance(83)
    at_it = World(facts=(("f7", (0.02, yardstick, 40)),))
    assert voucher_page.far_from_zero(at_it.tables) == []
    beyond = World(facts=(("f7", (-0.02, -yardstick - 0.001, 40)),))
    assert voucher_page.far_from_zero(beyond.tables) == [("f7", -yardstick - 0.001, -0.02)]
    # Two facts that are level stay in the order of the file.
    level = World(facts=(("f9", (0.02, 7.0, 40)), ("f2", (-0.02, -7.0, 40))))
    assert [name for name, _, _ in voucher_page.far_from_zero(level.tables)] == ["f2", "f9"]


def test_the_caution_changes_neither_the_check_nor_a_figure_of_the_page():
    """With and without a fact far from zero, the page gives the same verdict, the same
    shares, the same difference and the same range. The caution adds words and decides
    nothing."""
    plain, far = World(), World(facts=(("f7", (0.03, 6.2, 40)),))
    assert the_check(plain.tables).verdict == the_check(far.tables).verdict == RAISED
    lines = (
        "The difference is 5.00 percentage points.",
        "so the whole range lies above zero.",
        f"**Step two: the whole range lies above zero. {RAISED}.**",
        "Step 3.2 builds on this test.",
    )
    for page in (page_of(plain), page_of(far)):
        for line in lines:
            assert line in page
    # The only rows of the tables that differ are the two that count the fact.
    differing = [
        (one, other)
        for one, other in zip(table_rows(plain), table_rows(far), strict=True)
        if one != other
    ]
    assert [one.split(" | ")[0] for one, _ in differing] == [
        "| Largest standardised difference, without its sign",
        "| Facts that differ by more than chance gives in 95 of 100 draws",
    ]


# ----------------------------------------------------------------------------------------
# The page in the repository, and the saved tables it is written from
# ----------------------------------------------------------------------------------------
#
# These tests were added after the result was known as well. They hold three things
# together: the saved tables, the page that the code writes from them, and the pages typed
# by hand that repeat a figure of the step.

PAGE = ROOT / voucher_page.PAGE
SAVED = ROOT / VOUCHER_TEST.folder
CHARTS = ROOT / voucher_charts.FOLDER
# The heading on the decisions page under which everything is listed that was changed on
# the page of the step, or noticed about it, after its result was known.
WHAT_HAPPENED = voucher_page.WHAT_HAPPENED
# Where the part of this step ends on the decisions page: at the step that was built next.
THE_NEXT_STEP = "**Step 3.3, first half: "
# The run that printed the tables of this step for the first time. A later step prints all
# tables again, and the saved tables then name that later run. The decisions page tells
# what happened when the voucher test was read out, so it keeps naming this one.
FIRST_PRINT = "52360612711"
ROWS_OF_THE_TABLES = {"discount_readout": 4, "discount_effect": 2, "discount_balance": 83}
MINUS = voucher_page.MINUS
# The facts that lie further from zero than chance leaves even the furthest fact, as the
# pages write them, the furthest first: the difference in standard errors, and the
# standardised difference without its sign.
FAR_OUT = {
    "f44": ("+11.01", "0.052"),
    "f43": (f"{MINUS}9.67", "0.045"),
    "f57": ("+4.91", "0.023"),
}
# A percentage, or a count with a comma: the figures that a page typed by hand may repeat
# only if they stand on the page of the step.
FIGURE = re.compile(r"(?<![0-9.,])(?:[0-9]+(?:\.[0-9]+)?%|[0-9]{1,3}(?:,[0-9]{3})+)(?![0-9])")


@pytest.fixture(scope="module")
def saved() -> tuple[Tables, str]:
    """The saved tables of the voucher test, as the page reads them, and their run."""
    return saved_answers(VOUCHER_TEST, SAVED)


@pytest.fixture(scope="module")
def real_page() -> str:
    return PAGE.read_text(encoding="utf-8")


def counts_of(tables: Tables) -> dict[tuple[int, int], tuple[int, int]]:
    """Each group of each part of the files: its customers who responded, and all of its
    customers."""
    return {
        (row["part_order"], row["group_order"]): (row["customers_who_responded"], row["customers"])
        for row in tables["discount_readout"]
    }


def range_by_scipy(responded: int, customers: int) -> tuple[float, float]:
    """The Wilson range of a share, by a second program."""
    theirs = binomtest(responded, customers).proportion_ci(confidence_level=0.95, method="wilson")
    return theirs.low, theirs.high


def difference_by_scipy(
    with_voucher: tuple[int, int], without: tuple[int, int]
) -> tuple[float, float, float]:
    """The difference of two shares and Newcombe's range of it, written out once more here,
    from the Wilson ranges of a second program."""
    share_with, share_without = with_voucher[0] / with_voucher[1], without[0] / without[1]
    lowest_with, highest_with = range_by_scipy(*with_voucher)
    lowest_without, highest_without = range_by_scipy(*without)
    difference = share_with - share_without
    return (
        difference,
        difference - math.hypot(share_with - lowest_with, highest_without - share_without),
        difference + math.hypot(highest_with - share_with, share_without - lowest_without),
    )


def compared_facts(tables: Tables) -> list[Row]:
    """The facts that can differ between the two groups: those with more than one value."""
    return [row for row in tables["discount_balance"] if row["different_values"] != 1]


def test_the_saved_tables_are_complete_and_unchanged(saved):
    tables, run = saved
    assert run.isdigit()
    names = [table.name for table in VOUCHER_TEST.tables]
    assert names == list(ROWS_OF_THE_TABLES)
    assert set(tables) == set(names)
    files = sorted(path.name for path in SAVED.iterdir() if path.is_file())
    assert files == sorted([SOURCE_FILE, *(f"{name}.csv" for name in names)])
    for name, rows in ROWS_OF_THE_TABLES.items():
        assert len(tables[name]) == rows, name
    # The 83 facts under their names, in the order of the file.
    assert [row["fact"] for row in tables["discount_balance"]] == list(FACTS)
    assert [row["fact_order"] for row in tables["discount_balance"]] == list(range(1, 84))


def test_a_number_changed_by_hand_in_a_saved_table_is_noticed(tmp_path):
    folder = tmp_path / "copy"
    shutil.copytree(SAVED, folder, ignore=shutil.ignore_patterns("charts"))
    assert saved_answers(VOUCHER_TEST, folder)[1].isdigit()

    file = folder / "discount_readout.csv"
    text = file.read_text(encoding="utf-8")
    one_group = ",94682,3503,"
    assert text.count(one_group) == 1
    file.write_text(text.replace(one_group, ",94682,3504,"), encoding="utf-8")
    with pytest.raises(AnswersError, match=r"discount_readout\.csv was changed"):
        saved_answers(VOUCHER_TEST, folder)


def test_the_page_is_exactly_what_the_code_writes_from_the_saved_tables(saved, real_page):
    """If this fails, run: uv run python -m retail.reports.voucher_page"""
    tables, run = saved
    assert voucher_page.render(tables, run) == real_page


def test_the_saved_counts_are_the_counts_that_the_authors_publish(saved):
    tables, _ = saved
    counts = counts_of(tables)
    assert sorted(counts) == [(part, group) for part in PARTS for group in VOUCHER_GROUPS]
    for part, published in voucher_page.PUBLISHED.items():
        assert counts[(part, WITH_VOUCHER)] == (
            published.with_voucher_responded,
            published.with_voucher,
        )
        assert counts[(part, WITHOUT_VOUCHER)] == (
            published.without_voucher_responded,
            published.without_voucher,
        )
    # The page makes the same comparison before it is written, and more.
    voucher_page.check_the_tables(tables)


def test_every_range_of_the_saved_tables_is_the_range_of_a_second_program(saved):
    """BigQuery worked the ranges out with the formulas of the SQL files. SciPy works them
    out here from the counts alone."""
    tables, _ = saved
    counts = counts_of(tables)
    for row in tables["discount_readout"]:
        responded, customers = row["customers_who_responded"], row["customers"]
        assert row["share_responded"] == pytest.approx(responded / customers, abs=1e-15)
        assert (row["share_lowest"], row["share_highest"]) == pytest.approx(
            range_by_scipy(responded, customers), abs=1e-9
        )
        assert row["share_lowest"] < row["share_responded"] < row["share_highest"]
    assert [row["part_order"] for row in tables["discount_effect"]] == list(PARTS)
    for row in tables["discount_effect"]:
        with_voucher = counts[(row["part_order"], WITH_VOUCHER)]
        without = counts[(row["part_order"], WITHOUT_VOUCHER)]
        difference, lowest, highest = difference_by_scipy(with_voucher, without)
        # The customers of a part are its two groups together, so no new count follows.
        assert row["customers"] == with_voucher[1] + without[1]
        assert row["share_of_customers_with_voucher"] == pytest.approx(
            with_voucher[1] / row["customers"], abs=1e-15
        )
        assert row["share_with_voucher"] == pytest.approx(
            with_voucher[0] / with_voucher[1], abs=1e-15
        )
        assert row["share_without_voucher"] == pytest.approx(without[0] / without[1], abs=1e-15)
        assert row["difference"] == pytest.approx(difference, abs=1e-12)
        assert (row["difference_lowest"], row["difference_highest"]) == pytest.approx(
            (lowest, highest), abs=1e-9
        )


def test_the_verdict_on_the_page_is_the_verdict_of_the_saved_tables(saved, real_page):
    """Worked out here a second time, from the four counts of the random part and from the
    table of the facts, with another program. The check of the step is asked only then."""
    tables, _ = saved
    counts = counts_of(tables)
    with_voucher = counts[(RANDOM_PART, WITH_VOUCHER)]
    without = counts[(RANDOM_PART, WITHOUT_VOUCHER)]
    difference, lowest, highest = difference_by_scipy(with_voucher, without)
    # Step one: every fact that can differ has its figure, and none lies beyond the line.
    compared = compared_facts(tables)
    assert all(row["standardised_difference"] is not None for row in compared)
    alike = all(abs(row["standardised_difference"]) <= BALANCE_LINE for row in compared)
    # Step two: the whole range of the difference lies above zero.
    assert alike and 0 < lowest < difference < highest
    check = the_check(tables)
    assert check.verdict == RAISED
    assert check.balance.alike is alike
    assert check.effect.difference == pytest.approx(difference, abs=1e-12)
    assert (check.effect.lowest, check.effect.highest) == pytest.approx((lowest, highest), abs=1e-9)
    text = in_one_line(real_page)
    assert f"## In short - **{RAISED}.**" in text
    assert f"**Step two: the whole range lies above zero. {RAISED}.**" in text
    for other in VERDICTS:
        if other != RAISED:
            assert other not in text, other
    shares = [f"{100 * responded / customers:.2f}%" for responded, customers in counts.values()]
    assert shares == ["3.70%", "3.33%", "5.66%", "0.94%"]
    assert (
        f"{shares[0]} of the {whole(with_voucher[1])} customers with a voucher responded, and "
        f"{shares[1]} of the {whole(without[1])} customers without one. The difference is "
        f"{100 * difference:.2f} percentage points. With 95 percent confidence the true "
        f"difference lies in the range from {100 * lowest:.2f} to {100 * highest:.2f} "
        "percentage points, so the whole range lies above zero."
    ) in text
    # The two ranges of the shares do not overlap, and the page says so.
    lowest_with, _ = range_by_scipy(*with_voucher)
    _, highest_without = range_by_scipy(*without)
    assert lowest_with > highest_without
    assert "The two ranges do not overlap" in text


def test_the_balance_on_the_page_is_counted_again_from_the_saved_table(saved, real_page):
    tables, _ = saved
    rows = tables["discount_balance"]
    one_value = [row for row in rows if row["different_values"] == 1]
    compared = {row["fact"]: row for row in compared_facts(tables)}
    assert [row["fact"] for row in one_value] == ["f70"]
    assert len(compared) == 82
    # A fact with one value has no figure, and every other fact has both of its figures.
    for row in one_value:
        assert row["standardised_difference"] is None
        assert row["difference_in_standard_errors"] is None
    for row in compared.values():
        assert row["different_values"] >= 2
        assert row["standardised_difference"] is not None
        assert row["difference_in_standard_errors"] is not None
    sizes = {fact: abs(row["standardised_difference"]) for fact, row in compared.items()}
    largest = max(sizes, key=sizes.get)
    assert sizes[largest] < BALANCE_LINE
    # More than 1.96 standard errors: what chance gives in 5 of 100 draws.
    limit = float(norm.isf(0.025))
    assert limit == pytest.approx(1.959963984540054, abs=1e-12)
    beyond_chance = [
        fact for fact, row in compared.items() if abs(row["difference_in_standard_errors"]) > limit
    ]
    # What chance alone gives of 82 facts: about 4, and 9 or fewer in 99 of 100 draws if
    # the facts have nothing to do with each other. A second program counts the draws.
    assert round(0.05 * len(compared)) == 4
    assert binom.cdf(9, len(compared), 0.05) >= 0.99 > binom.cdf(8, len(compared), 0.05)
    assert most_by_chance(len(compared)) == most_by_chance(83) == 9
    assert len(beyond_chance) > 9
    the_balance = the_check(tables).balance
    assert (the_balance.facts, the_balance.with_one_value, the_balance.compared) == (83, 1, 82)
    assert the_balance.beyond_the_line == () == the_balance.telling_the_groups_apart
    assert the_balance.alike and the_balance.is_known
    assert the_balance.largest_fact == largest
    assert the_balance.beyond_chance == len(beyond_chance)
    lines = real_page.splitlines()
    for line in (
        "| Facts about a customer in the files | 83 |",
        "| Facts with one value only among all customers, which cannot differ | 1 |",
        "| Facts that were compared | 82 |",
        "| Facts beyond the line of 0.1 | 0 |",
        "| Facts with one value in each group, and not the same one | 0 |",
        f"| Largest standardised difference, without its sign | {sizes[largest]:.3f} "
        f"(`{largest}`) |",
        f"| Facts that differ by more than chance gives in 95 of 100 draws | "
        f"{len(beyond_chance)} |",
    ):
        assert line in lines, line
    # The figures that the pages typed by hand repeat.
    assert (largest, f"{sizes[largest]:.3f}", len(beyond_chance)) == ("f44", "0.052", 25)
    text = in_one_line(real_page)
    assert "**Step one holds: the two groups are alike.** No fact lies beyond the line." in text
    # The sentence that was written in advance for a count above 9 stands as it was written.
    assert (
        "The count here is 25, which is more than that. The number has no line because nobody "
        "outside the shop can say what chance gives here, and two things can lie behind such "
        "a count that the files cannot tell apart. The facts about a customer hang together, "
        "so several can move at once. And the authors do not say when a fact was measured: a "
        "fact that was measured after the vouchers went out can differ because of the "
        "voucher, and then a difference is no fault of the draw."
    ) in text


def test_the_facts_far_from_zero_are_found_again_in_the_saved_table(saved, real_page):
    """The caution of the real page, counted again with a second program."""
    tables, _ = saved
    compared = compared_facts(tables)
    # The yardstick: the chances of all compared facts together add up to 1 in 100.
    yardstick = float(norm.isf(0.01 / len(compared) / 2))
    assert yardstick == pytest.approx(voucher_page.furthest_by_chance(len(compared)), abs=1e-9)
    far = sorted(
        (
            (row["fact"], row["difference_in_standard_errors"], row["standardised_difference"])
            for row in compared
            if abs(row["difference_in_standard_errors"]) > yardstick
        ),
        key=lambda fact: -abs(fact[1]),
    )
    assert voucher_page.far_from_zero(tables) == far
    written = {
        name: (f"{errors:+.2f}".replace("-", MINUS), f"{abs(size):.3f}")
        for name, errors, size in far
    }
    assert written == FAR_OUT
    assert list(written) == list(FAR_OUT), "the furthest fact comes first"
    # All of them lie within the line of the check, which is about the size of a difference.
    assert all(abs(size) < BALANCE_LINE for _, _, size in far)
    # Chance does not reach that far, even for the nearest of them: taken over all compared
    # facts, fewer than 1 draw in 10,000 puts a fact there.
    nearest = min(abs(errors) for _, errors, _ in far)
    assert len(compared) * 2 * float(norm.sf(nearest)) < 0.0001
    text = in_one_line(real_page)
    for words in THE_THREE_CAUTIONS:
        assert text.count(words) == 1, words
    # Each of the three says of itself that it was added afterwards.
    assert text.count(ADDED) == 2 and text.count(ADDED.capitalize()) == 1
    assert (
        f"chance alone leaves even the furthest of the 82 compared facts within "
        f"{yardstick:.2f} standard errors of zero in at least 99 of 100 draws. Three facts "
        f"lie further out: `f44` at +11.01 standard errors, `f43` at {MINUS}9.67 and `f57` "
        "at +4.91."
    ) in text
    assert f"{yardstick:.2f}" == "3.84"
    assert (
        "in these facts the two groups lie 0.052, 0.045 and 0.023 of the spread apart, where "
        "the line of the check is 0.1. So the check stands as it was set, and the two groups "
        "count as alike."
    ) in text
    assert (
        "Three of the 82 compared facts differ between the two groups by more than chance "
        "explains if every row is a customer of its own, whatever the facts have to do with "
        "each other: the furthest, `f44`, lies 11.01 standard errors from zero."
    ) in text
    assert "Three readings are left, and the files cannot tell them apart." in text
    assert "The part on the balance above has the three readings." in text


def two_digits_that_count(number: float) -> str:
    """A rough figure with two digits that count, worked out in another way than the page
    does: 267.4 is 270."""
    return whole(int(float(f"{number:.2g}")))


def test_the_rough_figures_on_the_page_follow_from_the_saved_difference(saved, real_page):
    tables, _ = saved
    of_the_test, of_the_targeted_part = (
        the_effect(tables, part) for part in (RANDOM_PART, TARGETED_PART)
    )
    difference, lowest, highest = (
        of_the_test[name] for name in ("difference", "difference_lowest", "difference_highest")
    )
    text = in_one_line(real_page)
    # In customers.
    assert (
        f"{1000 * difference:+.1f} responses for every 1,000 customers with a voucher, with a "
        f"range from {1000 * lowest:+.1f} to {1000 * highest:+.1f}."
    ) in text
    assert (f"{1000 * difference:.1f}", f"{1000 * lowest:.1f}", f"{1000 * highest:.1f}") == (
        "3.7",
        "2.0",
        "5.4",
    )
    # One divided by the difference, and by the two ends of its range.
    vouchers = [two_digits_that_count(1 / value) for value in (difference, highest, lowest)]
    assert vouchers == ["270", "180", "490"]
    assert (
        f"**One extra response takes about {vouchers[0]} vouchers.** That is one divided by "
        f"the difference. At the two ends of the range it is about {vouchers[1]} and about "
        f"{vouchers[2]} vouchers."
    ) in text
    # The share without a voucher divided by the share with one.
    anyway = round(100 * of_the_test["share_without_voucher"] / of_the_test["share_with_voucher"])
    assert anyway == 90
    assert (
        f"**About {anyway} of 100 customers who responded with a voucher would have responded "
        "without one.**"
    ) in text
    assert "a voucher keeps nobody from responding who would have responded without one" in text
    # The targeted part, next to the test.
    times = round(of_the_targeted_part["difference"] / difference)
    assert times == 13
    assert (
        f"There the two groups lie {100 * of_the_targeted_part['difference']:.2f} percentage "
        f"points apart, and in the test {100 * difference:.2f}: the gap is about {times} "
        "times as large where the shop chose."
    ) in text
    assert 'The authors say themselves that this part has "treatment bias"' in text
    assert "this page does not call the difference of the targeted part an effect" in text


def test_no_saved_count_is_a_count_of_1_to_9_customers(saved):
    tables, _ = saved
    for table in VOUCHER_TEST.tables:
        rows = tables[table.name]
        names = list(rows[0])
        as_rows = [tuple(row[name] for name in names) for row in rows]
        check_table(table, names, as_rows, SMALLEST_GROUP)
    counts = counts_of(tables)
    shown = [count for group in counts.values() for count in group]
    assert None not in shown
    assert whole(min(shown)) == "2,893"
    # A reader can take the customers who responded from all customers of a group. That
    # gives the customers who did not respond, and none of those numbers is small either.
    did_not_respond = [customers - responded for responded, customers in counts.values()]
    assert min(did_not_respond) > 80_000
    # The table of the parts counts the customers of both groups together, which is larger.
    assert min(row["customers"] for row in tables["discount_effect"]) > max(
        customers for _, customers in list(counts.values())[:2]
    )
    # The table of the balance counts the values of a fact, and never customers.
    assert set(tables["discount_balance"][0]) == {
        "fact_order",
        "fact",
        "different_values",
        "standardised_difference",
        "difference_in_standard_errors",
    }


def test_every_chart_of_the_page_is_in_the_repository(saved, tmp_path, real_page):
    drawn = voucher_charts.draw_all(saved[0], tmp_path)
    names = sorted(path.name for path in drawn)
    assert len(names) == 4
    # The same pictures, no more and no fewer, are in the repository and on the page.
    assert names == sorted(path.name for path in CHARTS.iterdir())
    on_the_page = re.findall(r"\(([^)]+\.png)\)", real_page)
    assert names == sorted(Path(target).name for target in on_the_page)
    for path in drawn:
        assert width_and_height(CHARTS / path.name) == width_and_height(path)


def test_every_picture_and_every_link_of_the_page_leads_somewhere(real_page):
    targets = re.findall(r"\]\(([^)\s]+)\)", real_page)
    outside = [target for target in targets if target.startswith("https://")]
    files = [target for target in targets if target not in outside]
    assert outside and files
    for target in files:
        path, _, _ = target.partition("#")
        found = (PAGE.parent / path).resolve()
        assert found.exists(), f"The page links to {target}, which does not exist."
        assert ROOT.resolve() in found.parents
    for table in VOUCHER_TEST.tables:
        assert f"/{table.name}.csv)" in real_page and f"/{table.name}.sql)" in real_page
    # The paper behind the test, and the authors' page with their counts.
    assert f"({voucher_page.PAPER})" in real_page
    assert f"({voucher_page.AUTHORS_PAGE})" in real_page


def test_the_real_page_says_that_the_rules_came_first(saved, real_page):
    assert re.fullmatch(r"[0-9a-f]{40}", voucher_page.RULES_COMMIT)
    assert f"/commit/{voucher_page.RULES_COMMIT})" in real_page
    for run in (voucher_page.FIRST_TRIAL, voucher_page.FIRST_BUILD, saved[1]):
        assert run.isdigit()
        assert f"/actions/runs/{run})" in real_page
    # No commit lies between the rules and the build, so the page names none.
    assert voucher_page.COMMITS_BETWEEN == ()
    assert real_page.count("/commit/") == 1
    text = in_one_line(real_page)
    assert "No rule, line or range was changed because of a result." in text
    assert "Their log shows counts only" in text and "nobody looked at them" in text
    assert "Then the tables were built once in `reporting`" in text
    # The page sends its reader to the list of what happened after the result was known,
    # so that list has to exist.
    assert f'under "{WHAT_HAPPENED}"' in text
    decisions = in_one_line((ROOT / "docs" / "decisions.md").read_text(encoding="utf-8"))
    assert decisions.count(f"**{WHAT_HAPPENED}.**") == 1


def test_the_real_page_shows_every_figure_and_says_what_it_is_about(real_page):
    """In the real tables no count is left empty. So the page has no figure that is "not
    shown", and every sentence that needs a count is written."""
    assert NOT_SHOWN not in real_page
    headings = [line for line in real_page.splitlines() if line.startswith("## ")]
    assert headings == HEADINGS
    text = in_one_line(real_page)
    assert "The project sends nothing to anybody." in text
    assert "Neither Lazada nor H&M has a part in it" in text
    assert "it proves the method, and it says nothing about H&M's customers" in text
    assert "The owner of the project starts that step." in text
    # No line is longer than the others of the project, unless it is one link or one row
    # of a table that cannot be broken.
    for line in real_page.splitlines():
        if len(line) > 100:
            assert line.startswith(("|", "![")) or " " not in line.strip(), line


# The pages typed by hand
# ----------------------------------------------------------------------------------------


def text_of(name: str) -> str:
    return in_one_line((ROOT / name).read_text(encoding="utf-8"))


def piece_of(text: str, start: str, end: str) -> str:
    """The piece of a page from some words up to other words that follow them."""
    assert text.count(start) == 1, f"the words {start!r} do not stand on the page exactly once"
    begin = text.index(start)
    return text[begin : text.index(end, begin)]


def place_of(figure: str, text: str) -> int:
    """Where a figure stands in a text for the first time, or -1 if it does not.

    It is looked for as a whole figure: 3.70% is not found in 13.70%.
    """
    found = re.search(rf"(?<![0-9.,]){re.escape(figure)}", text)
    return -1 if found is None else found.start()


def what_the_pages_typed_by_hand_say() -> dict[str, str]:
    """The pieces of three pages that repeat results of this step, by the name of the page.

    On the front page the piece ends where the result of step 3.2 begins: since 29 Dec 2026
    the paragraph on the yes or no rule for vouchers follows the one on the read-out.
    """
    return {
        "README.md": piece_of(
            text_of("README.md"),
            f"**{RAISED}.**",
            "**The test cannot tell the rule from a random choice.**",
        ),
        "CLAUDE.md": piece_of(text_of("CLAUDE.md"), "- Done: step 3.1", "- The rules of step 3.1"),
        "docs/decisions.md": piece_of(
            text_of("docs/decisions.md"),
            f"**{WHAT_HAPPENED}.**",
            THE_NEXT_STEP,
        ),
    }


def test_a_figure_of_this_step_is_looked_for_as_a_whole_figure():
    assert place_of("3.70%", "of them 13.70%, of all 3.70%") == len("of them 13.70%, of all ")
    assert place_of("3.70%", "of them 13.70%") == -1
    assert FIGURE.findall("3.70% of 94,682 customers, 0.37 points, 11.01 standard errors") == [
        "3.70%",
        "94,682",
    ]


def test_the_pages_typed_by_hand_repeat_the_verdict_of_the_saved_tables(saved):
    """Nobody may type a result that the saved tables do not hold. So these pieces of the
    front page, of the status and of the decisions page are compared with the tables."""
    tables, _ = saved
    check = the_check(tables)
    assert check.verdict == RAISED
    counts = counts_of(tables)
    groups_of_the_test = (
        counts[(RANDOM_PART, WITH_VOUCHER)],
        counts[(RANDOM_PART, WITHOUT_VOUCHER)],
    )
    shares = [f"{100 * responded / customers:.2f}%" for responded, customers in groups_of_the_test]
    effect = check.effect
    difference, lowest, highest = (
        f"{100 * value:.2f}" for value in (effect.difference, effect.lowest, effect.highest)
    )
    for name, piece in what_the_pages_typed_by_hand_say().items():
        assert f"**{RAISED}" in piece, f"{name} does not give the verdict"
        for other in (LOWERED, NO_EFFECT, CANNOT_SAY):
            assert other not in piece, f"{name} gives the wrong verdict"
        # The two shares of the test, the one of the customers with a voucher first, each
        # with the customers of its group.
        places = [place_of(value, piece) for value in shares]
        assert -1 not in places, f"{name} does not give the two shares"
        assert places == sorted(places), f"{name} does not give the shares in their order"
        for _, customers in groups_of_the_test:
            assert place_of(whole(customers), piece) != -1, f"{name} does not give the groups"
        assert f"{difference} percentage points" in piece, f"{name} does not give the difference"
        assert re.search(rf"from {lowest} to {highest}|between {lowest} and {highest}", piece), (
            f"{name} does not give the range of the difference"
        )
        assert "whole range lies above zero" in piece, name
        # The balance came first, by the line that was set in advance.
        assert re.search(r"line (that was set in advance|of 0\.1)", piece), name
        # The caution, with the furthest fact and all three readings.
        assert "11.01 standard errors" in piece, f"{name} does not give the caution"
        assert re.search(r"[Tt]hree (of the 82 compared )?facts", piece), name
        for reading in (
            "after the vouchers went out",
            "not what chance alone gives",
            "one customer stands in many rows",
        ):
            assert reading in piece, f"{name} leaves out a reading of the caution: {reading}"
        assert "added after the result was known" in piece, name
    # Only the decisions page names another verdict, once: the one that a stricter line
    # would have given. The check was left as it was set.
    pieces = what_the_pages_typed_by_hand_say()
    assert pieces["docs/decisions.md"].count(NOT_ALIKE) == 1
    assert (
        "**The check and its verdict were left as they were set.**" in pieces["docs/decisions.md"]
    )
    for name in ("README.md", "CLAUDE.md"):
        assert NOT_ALIKE not in pieces[name]
        # The test is another company's, and both pages say what that means.
        assert "proves the method" in pieces[name], name
    # The front page has both shares in its table of findings, and the rough figure that
    # makes the case against a voucher for everybody.
    front_page = (ROOT / "README.md").read_text(encoding="utf-8").splitlines()
    rows = [line for line in front_page if line.startswith("| In a real test that another shop")]
    assert len(rows) == 1, "the table of findings has no row about the voucher test, or several"
    assert f"**{shares[0]}**" in rows[0] and place_of(shares[1], rows[0]) != -1
    anyway = round(100 * effect.share_without_voucher / effect.share_with_voucher)
    assert f"about {anyway} of 100 customers who responded with a voucher" in rows[0]
    assert "it proves the method and says nothing about H&M's customers" in rows[0]
    assert (
        front_page.index(rows[0])
        == max(
            number for number, line in enumerate(front_page) if line.startswith("| Judged on 12")
        )
        + 1
    ), "the row about the voucher test follows the row about the judgement"


def test_every_figure_that_a_page_typed_by_hand_repeats_stands_on_the_page(real_page):
    on_the_page = set(FIGURE.findall(in_one_line(real_page)))
    for name, piece in what_the_pages_typed_by_hand_say().items():
        typed = set(FIGURE.findall(piece))
        assert typed, f"{name} gives no figure of the step"
        assert typed <= on_the_page, (
            f"{name} gives {sorted(typed - on_the_page)}, which the page of the step does not"
        )


def test_the_decisions_page_lists_what_happened_after_the_result_was_known():
    """The page of the step sends its readers to that list, so each point has its line."""
    piece = what_the_pages_typed_by_hand_say()["docs/decisions.md"]
    # The runs behind the result, and the commit that came before it.
    for run in (voucher_page.FIRST_TRIAL, voucher_page.FIRST_BUILD, FIRST_PRINT):
        assert f"/actions/runs/{run})" in piece
    assert f"/commit/{voucher_page.RULES_COMMIT})" in piece
    assert "no commit lies between the rules and the run" in piece
    leads = (
        "The logs showed counts only, and none of them is a result.",
        "The second number came out far above what chance gives, and the page says so with "
        "the sentence that was written in advance.",
        "A caution was added to the page after the result was known: how far single facts "
        "lie from zero.",
        "The caution names three readings, and the files cannot tell them apart.",
        "The check and its verdict were left as they were set.",
        "Step 3.2 has to say in its rules how it deals with this, before its results.",
        "One sentence that the real page does not use was mended as well.",
        "The paragraph that names the commit with the rules and the two runs appeared after "
        "the result was known.",
        "Three tests that were pushed with the code of the page were brought in line with a "
        "page that names its commit.",
        "Nothing else on the page was changed after the result was known:",
        "No count is left empty, and no small count can be worked out from the others.",
        "One fact has one value only, so 82 facts are compared and not 83.",
        "The older pages were written again, and only the run they name changed.",
        "The two rough figures, noticed on the page.",
        "The targeted part, noticed on the page.",
        "What the step cost.",
        "Step 3.1 ends here, and the owner starts step 3.2.",
    )
    for words in leads:
        assert f"**{words}**" in piece, words
    # Every line of that list is dated by the day on which the tables were printed.
    lines = (ROOT / "docs" / "decisions.md").read_text(encoding="utf-8").splitlines()
    start = next(n for n, line in enumerate(lines) if line.startswith(f"**{WHAT_HAPPENED}.**"))
    end = next(n for n, line in enumerate(lines) if line.startswith(THE_NEXT_STEP))
    dated = [line for line in lines[start:end] if line.startswith("| ") and "Dec 2026" in line[:15]]
    assert len(dated) == len(leads) == 17
    assert all(line.startswith("| 28 Dec 2026 | **") for line in dated)
    # What was added to the page is the owner's to change, and the list says so.
    for words in leads[2:3] + leads[4:5]:
        line = next(line for line in dated if f"**{words}**" in line)
        assert line.endswith("| Claude, the owner can change it |"), words


def test_what_the_decisions_page_says_of_the_caution_is_true_of_the_saved_table(saved):
    tables, _ = saved
    piece = what_the_pages_typed_by_hand_say()["docs/decisions.md"]
    far = voucher_page.far_from_zero(tables)
    named = [f"`{name}` at {errors:+.2f}".replace("-", MINUS) for name, errors, _ in far]
    assert (
        f"Three facts lie further out: {named[0]} standard errors, {named[1]} and {named[2]}."
    ) in piece
    yardstick = voucher_page.furthest_by_chance(len(compared_facts(tables)))
    assert f"the furthest of 82 facts within {yardstick:.2f} standard errors of zero" in piece
    sizes = [f"{abs(size):.3f}" for _, _, size in far]
    assert (
        f"the three facts differ by {sizes[0]}, {sizes[1]} and {sizes[2]} of their spread" in piece
    )
    the_balance = the_check(tables).balance
    assert (
        f"{the_balance.beyond_chance} of the {the_balance.compared} compared facts differ by "
        "more than 1.96 standard errors."
    ) in piece
    assert "The fact `f70` has the same value for every customer of the random part." in piece
    # The made-up tables of the tests that were pushed with the code: the furthest fact
    # within the line lay 3.2 standard errors from zero, which is within the yardstick.
    assert 3.2 < voucher_page.furthest_by_chance(83)
    assert "no fact within the line that lies further than 3.2 standard errors from zero" in piece
    # The smallest count of customers, and that all 57 older tables came out the same.
    smallest = min(count for group in counts_of(tables).values() for count in group)
    assert f"The smallest count of customers in the two tables is {whole(smallest)}:" in piece
    assert "All 57 older tables came out the same in every digit." in piece


def test_what_the_status_says_in_words_is_true_of_the_saved_tables(saved):
    """The status is typed by hand and long. Each of its statements about the read-out is
    worked out here from the saved tables."""
    tables, _ = saved
    status = text_of("CLAUDE.md")
    found = piece_of(status, "- Found in step 3.1", "- The rules and the code of step 3.1")
    counts = counts_of(tables)
    random_part, targeted_part = (the_effect(tables, part) for part in (RANDOM_PART, TARGETED_PART))
    with_voucher = the_group(tables, RANDOM_PART, WITH_VOUCHER)
    without = the_group(tables, RANDOM_PART, WITHOUT_VOUCHER)

    def percent(share: float) -> str:
        return f"{100 * share:.2f}%"

    assert (
        f"the random part has {whole(random_part['customers'])} customers, and "
        f"{100 * random_part['share_of_customers_with_voucher']:.1f}% of them got a voucher"
    ) in found
    assert (
        f"runs from {percent(with_voucher['share_lowest'])} to "
        f"{percent(with_voucher['share_highest'])} with a voucher and from "
        f"{percent(without['share_lowest'])} to {percent(without['share_highest'])} without "
        "one, so the two ranges do not overlap"
    ) in found
    assert with_voucher["share_lowest"] > without["share_highest"]
    difference, lowest, highest = (
        random_part[name] for name in ("difference", "difference_lowest", "difference_highest")
    )
    assert (
        f"the difference is {1000 * difference:.1f} extra responses for every 1,000 customers "
        f"with a voucher, with a range from {1000 * lowest:.1f} to {1000 * highest:.1f}"
    ) in found
    vouchers = [two_digits_that_count(1 / value) for value in (difference, highest, lowest)]
    assert (
        f"one extra response takes about {vouchers[0]} vouchers, about {vouchers[1]} and "
        f"about {vouchers[2]} at the two ends of the range"
    ) in found
    anyway = round(100 * random_part["share_without_voucher"] / random_part["share_with_voucher"])
    assert f"about {anyway} of 100 customers who responded with a voucher" in found
    # The balance.
    the_balance = the_check(tables).balance
    assert "One of the 83 facts, `f70`, has one value only" in found
    assert f"so {the_balance.compared} are compared" in found
    assert the_balance.beyond_the_line == () == the_balance.telling_the_groups_apart
    assert "No fact lies beyond the line, and none tells the two groups apart." in found
    assert (
        f"{the_balance.beyond_chance} facts differ by more than 1.96 standard errors, where "
        f"chance alone gives about 4 of {the_balance.compared}, and "
        f"{most_by_chance(the_balance.compared)} or fewer in 99 of 100 draws"
    ) in found
    far = voucher_page.far_from_zero(tables)
    named = [f"`{name}` at {errors:+.2f}".replace("-", MINUS) for name, errors, _ in far]
    yardstick = voucher_page.furthest_by_chance(the_balance.compared)
    assert (
        f"{named[0]} standard errors, {named[1]} and {named[2]}, where chance alone leaves "
        f"even the furthest of {the_balance.compared} facts within {yardstick:.2f} in at "
        "least 99 of 100 draws"
    ) in found
    sizes = [f"{abs(size):.3f}" for _, _, size in far]
    assert f"the three differ by {sizes[0]}, {sizes[1]} and {sizes[2]} of their spread" in found
    # The targeted part.
    targeted_with = the_group(tables, TARGETED_PART, WITH_VOUCHER)
    targeted_without = the_group(tables, TARGETED_PART, WITHOUT_VOUCHER)
    assert (
        f"{percent(targeted_with['share_responded'])} of the "
        f"{whole(targeted_with['customers'])} customers with a voucher responded and "
        f"{percent(targeted_without['share_responded'])} of the "
        f"{whole(targeted_without['customers'])} without one. That is "
        f"{100 * targeted_part['difference']:.2f} percentage points apart, about "
        f"{round(targeted_part['difference'] / difference)} times the gap of the test."
    ) in found
    # No count is left empty, and the smallest one.
    smallest = min(count for group in counts.values() for count in group)
    assert f"No count of the two tables is left empty: the smallest is {whole(smallest)}" in found
    # The first lines of the status give the largest standardised difference as well.
    done = piece_of(status, "- Done: step 3.1", "- Found in step 3.1")
    assert f"the largest standardised difference is {the_balance.largest:.3f}" in done


def test_the_page_on_the_result_tables_describes_the_saved_tables(saved):
    tables, run = saved
    result_tables = text_of("docs/result_tables.md")
    piece = piece_of(
        result_tables, "## The tables of the voucher test", "## How the tables are checked"
    )
    for name, rows in ROWS_OF_THE_TABLES.items():
        assert re.search(rf"\| `{name}` \| [^|]+ \| {rows} \|", piece), name
    assert f"/actions/runs/{voucher_page.FIRST_BUILD})" in piece
    assert "(voucher_test.md)" in piece
    # No count is left empty, and the smallest count of customers.
    smallest = min(count for group in counts_of(tables).values() for count in group)
    assert "No count is left empty." in piece
    assert f"Every count of customers in the two tables is at least {whole(smallest)}." in piece
    # The run that printed the saved tables is named where the page compares the builds.
    assert f"/actions/runs/{run})" in result_tables
    # This part is the last one about tables of a step, after the part of step 4.3.
    assert result_tables.index("## The tables of the judgement") < result_tables.index(
        "## The tables of the voucher test"
    )


def test_the_status_names_the_page_and_keeps_the_figures_of_this_step_together():
    status = text_of("CLAUDE.md")
    done = piece_of(status, "- Done: step 3.1", "- Found in step 3.1")
    assert "`docs/voucher_test.md` is the page of the step, with four charts." in done
    assert "The owner starts step 3.2." in done
    # The parts of the step stay apart and in order: the tests read the status up to the
    # rules of the step.
    assert (
        status.index("- Done: step 3.1")
        < status.index("- Found in step 3.1")
        < status.index("- The rules and the code of step 3.1")
        < status.index("- The rules of step 3.1:")
        < status.index("- The SQL of step 3.1:")
    )
    assert "In progress: step 3.1" not in status
    # The step is done. Of the other steps of the stage, the first half of step 3.3 is
    # done as well since 28 Dec 2026, step 3.2 since 29 Dec 2026, and the second half of
    # step 3.3 since 30 Dec 2026.
    assert status.count("Done: step 3.2") == 1
    assert status.count("Done: step 3.3, first half") == 1
    assert status.count("Done: step 3.3, second half") == 1
    assert status.count("Done: step 3.3") == 2


def test_the_front_page_leads_to_the_page_of_the_step():
    front_page = text_of("README.md")
    assert front_page.count("(docs/voucher_test.md)") >= 3
    assert (
        "(reports/voucher_test/charts/the_two_parts.png)]"
        "(docs/voucher_test.md#the-targeted-part-next-to-the-test)"
    ) in front_page
    assert "## The targeted part, next to the test" in HEADINGS
    # The roadmap says what is done of the stage and what comes next, and the status block
    # at the top says that the first answer comes with a caution.
    lines = (ROOT / "README.md").read_text(encoding="utf-8").splitlines()
    stage = [line for line in lines if line.startswith("| 3. Who needs a discount")]
    assert len(stage) == 1
    assert "Done on 30 Dec 2026, apart from one row in the table of all tests" in stage[0]
    assert "with one caution" in stage[0]
    # What came next was changed by the owner on 28 Dec 2026: H&M's own customers got a
    # discount score first, which is done since that day, and the yes or no rule on the
    # voucher shop's customers moved behind the final list. Both are done since 29 Dec 2026,
    # and the design of a test on one page closed the stage on 30 Dec 2026.
    assert "Done as well: a discount score for each of H&M's own customers" in stage[0]
    assert "Done as well: a yes or no rule for vouchers" in stage[0]
    assert "Done as well: [the design of the test](docs/retailer_test.md)" in stage[0]
    assert "In progress" not in stage[0] and "Still to come" not in stage[0]
    assert "were read out, with one caution." in front_page
    # The project sends nothing, and the front page says so where it tells the result.
    piece = what_the_pages_typed_by_hand_say()["README.md"]
    assert "The project sends nothing to anybody." in piece


def test_the_data_card_says_what_the_read_out_added_without_a_figure_of_its_own():
    """The data card is typed by hand and no test compares its figures with the saved
    tables. So what it says of the read-out is said in words, and it sends its reader on."""
    card = text_of("docs/data_card.md")
    piece = piece_of(
        card, "**What the project's own read-out added.**", "The targeted part shows why"
    )
    assert FIGURE.findall(piece) == []
    assert "(voucher_test.md)" in piece
    for reading in (
        "measured after the vouchers went out",
        "not what chance alone gives",
        "one customer stands in many rows",
    ):
        assert reading in piece, reading
