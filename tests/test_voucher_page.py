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
from local_bench import voucher_groups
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
from retail.reports.answers import SMALLEST_GROUP, VOUCHER_TEST
from retail.reports.findings import FindingsError, whole
from retail.reports.groups_charts import NOT_SHOWN
from retail.reports.voucher_readout import (
    BALANCE_LINE,
    CANNOT_SAY,
    LOWERED,
    NO_EFFECT,
    NOT_ALIKE,
    RAISED,
    RANDOM_PART,
    TARGETED_PART,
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
    assert all(len(line) <= 100 or line.startswith(("|", "![")) for line in page.splitlines())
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
    # No commit is named before the page knows its own.
    assert re.findall(r"[0-9a-f]{40,}", page) == []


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
    rules = decisions[start : decisions.index("### Looked at and not chosen", start)]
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
