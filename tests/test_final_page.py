"""The page of the final list is written by code, whatever the tables say.

The page of step 5.1 (docs/final_list.md) says what the final list holds: one row for each
customer for the week from 23 Sep 2020, the first week after the data ends. The list has no
test and no verdict, because nothing about its week can ever be checked. So the page sets
the totals of the list next to the same totals of the weeks that were tested, repeats the
verdicts of three earlier steps, and draws no conclusion from a difference. Nobody knew the
totals before the list had been built from the full data, so the code that writes the page
has a sentence for every outcome, and these tests try each of them. They were written
before any total of the list was printed.

Two kinds of made-up tables are used here.

The first are the result tables of the made-up world that all tests share
(tests/conftest.py): a few hundred made-up customers who buy by chance. Many of its counts
are 1 to 9 customers, so its tables leave much empty, and the page has to cope with that.

The second is a small world of this file. Its list is made of kinds of customers who are
alike and who stand next to each other in the line of the purchase model. A kind has its
customer group, its part 2 of the discount score, the pieces it bought, and what its list
of products is made of. The place in the line gives part 1, and everything else follows by
the rules of the list. Five of the six tables of totals are counted from those customers by
the second calculation of tests/test_final_list.py, which was checked against what dbt
builds. The tables of the earlier steps that the page reads come from the small worlds of
the tests of those steps (tests/test_score_page.py and tests/test_judged_page.py), and the
replay of step 2.3 and the customer groups of step 2B.2 are made up here.

Every number that is written out in this file is made up or changed on purpose. None is a
result, and none is kept.

That is true of everything up to the last part of the file. The last part was added after
the tables had been printed. It tests the real page: the saved tables, the page as the code
writes it from them, the totals counted a second time from the other saved tables, the
cells that the rule on small groups leaves empty, and the pages typed by hand that repeat a
figure of the step. The figures written out there are totals of the list, and each is
compared with the saved tables. One number that can be worked out from the saved tables is
never written, there or anywhere else.
"""

from __future__ import annotations

import copy
import functools
import re
import shutil
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import date, timedelta
from fractions import Fraction
from pathlib import Path
from types import SimpleNamespace

import duckdb
import pytest
import test_judged_page as judged_world
import test_score_page as score_world
from test_discount_score import WEEKS
from test_final_list import EXPECTED, FINAL, LEARN_FROM
from test_result_tables import built_table

from retail.reports import (
    charts,
    discount_score,
    final_charts,
    final_page,
    groups_charts,
    judged_charts,
    judged_lists,
    lists_charts,
    markdown_charts,
    model_charts,
    moves_charts,
    ranked_charts,
    replay_charts,
    replay_page,
    score_charts,
    target_charts,
    voucher_charts,
)
from retail.reports.answers import (
    BUSINESS_QUESTIONS,
    CUSTOMER_MOVES,
    DISCOUNT_SCORE,
    FINAL_LIST,
    JUDGED_LISTS,
    REPLAY,
    SMALLEST_GROUP,
    AnswersError,
    check_table,
)
from retail.reports.collect_answers import SOURCE_FILE, saved_answers
from retail.reports.customer_groups import GONE, NO_PURCHASE_YET
from retail.reports.discount_score import (
    DOES_NOT_PASS,
    LIVE_WEEKS,
    NOTE_RULES,
    NOTE_SENTENCES,
    PASSES,
)
from retail.reports.final_list import (
    ANSWER_NO,
    ANSWER_YES,
    CHANCE_HIGH,
    CHANCE_LOW,
    GROUPS,
    KNOWLEDGE,
    KNOWN_HIGH_FROM_PIECES,
    KNOWN_MEDIUM_FROM_PIECES,
    LEARNS_FROM_WEEKS,
    LIST_PLACES,
    NOTES,
    ON_THE_LIST_WEEKS,
    PART_IS_HIGH_FROM,
    SOURCES,
    THE_WEEK,
    YES_FROM_SCORE,
)
from retail.reports.findings import FindingsError, whole

ROOT = Path(__file__).parents[1]
PNG_START = b"\x89PNG\r\n\x1a\n"
# A run on GitHub has a number. The made-up tables come from no run.
NO_RUN = "1"

HEADINGS = [
    "## In short",
    "## The rules were written first",
    "## What a row of the list holds",
    "## What speaks for the list: three tests on earlier weeks",
    "## Who is on the list",
    "## The order of the purchase model",
    "## The discount answer",
    "## The four notes",
    "## How much is known about a customer",
    "## The 12 products",
    "## The two models behind the list",
    "## What this page cannot say",
    "## What the owner of the project can change",
    "## What comes next",
    "## How this page is made",
]

Tables = dict[str, list[dict]]

FREQUENT, REGULAR, OCCASIONAL, NEW, BACK, SLIPPING_AWAY = GROUPS[:6]
BOUGHT_BEFORE, BOUGHT_TOGETHER, BEST_SELLERS = SOURCES

TOTALS, BY_GROUP, BY_NOTE, BY_KNOWLEDGE, BY_SOURCE, MODELS = (
    "final_list_totals",
    "final_list_by_group",
    "final_list_by_note",
    "final_list_by_knowledge",
    "final_list_by_source",
    "final_list_models",
)


def in_one_line(text: str) -> str:
    return " ".join(text.split())


def part_of(page: str, start: str, end: str) -> str:
    """The text of a page from one heading up to another, in one line."""
    text = in_one_line(page)
    return text[text.index(start) : text.index(end, text.index(start))]


# ----------------------------------------------------------------------------------------
# The small made-up world: the list
# ----------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Kind:
    """Made-up customers of the list who are alike.

    They stand next to each other in the line of the purchase model. `group` is the number
    of their customer group, from 1. `pieces` is what each of them bought in the 52 weeks
    before the week. Of the products on their list, the first `own` are products that the
    customer bought before, the next `together` come from "Bought together", and the rest
    are best-sellers. A list has `places` products.
    """

    customers: int
    group: int
    part_2: int
    pieces: int
    own: int
    together: int
    places: int = LIST_PLACES


# A world is the line of the purchase model: its kinds of customers, the likeliest first.
World = tuple[Kind, ...]

A, B, C, D, E, F, G, H = range(8)

# An ordinary list of 2,000 customers. The places in the line give part 1: it is below 50
# up to place 1,000, so 1,000 customers have a "high" chance of buying, and 200 stand in
# the top tenth. A yes needs part 1 times part 2 to reach 5,000.
ORDINARY: World = (
    # Places 1 to 120. Frequent, much is known, every product was bought before. The third note.
    Kind(120, group=1, part_2=20, pieces=30, own=12, together=0),
    # Places 121 to 700. Regular, much is known. The third note.
    Kind(580, group=2, part_2=40, pieces=15, own=8, together=3),
    # Places 701 to 1,000. Occasional, a part 2 of 55 with a part 1 below 50: the second note.
    Kind(300, group=3, part_2=55, pieces=6, own=4, together=5),
    # Places 1,001 to 1,150. New, little is known. Part 1 is 50 to 57: the fourth note.
    Kind(150, group=4, part_2=45, pieces=2, own=1, together=7),
    # Places 1,151 to 1,410. Occasional. The fourth note.
    Kind(260, group=3, part_2=30, pieces=5, own=3, together=6),
    # Places 1,411 to 1,500. Back, little is known. Part 1 is 70 to 74: all 90 have a yes.
    Kind(90, group=5, part_2=90, pieces=3, own=2, together=6),
    # Places 1,501 to 1,700. Slipping away. Part 1 is 75 to 84, and 84 times 60 is just
    # enough: the last 20 of them have a yes, and the other 180 the second note.
    Kind(200, group=6, part_2=60, pieces=5, own=2, together=5),
    # Places 1,701 to 2,000. Slipping away, little is known. All 300 have a yes.
    Kind(300, group=6, part_2=85, pieces=2, own=1, together=4),
)


def changed(world: World, changes: dict[int, dict]) -> World:
    """A world in which some kinds are other ones, by their place in the world."""
    return tuple(replace(kind, **changes.get(place, {})) for place, kind in enumerate(world))


def the_list_of(world: World) -> SimpleNamespace:
    """The list of a made-up world, as the second calculation of the list holds it.

    The tables of totals are counted from three things: every customer as a person reads
    their row, the products of every customer, and the sources of those products.
    """
    customers = sum(kind.customers for kind in world)
    top_tenth = final_page.top_tenth_of(customers)
    as_read, lists, stored = {}, {}, {}
    place = 0
    for number, kind in enumerate(world, start=1):
        sources = ("1" * kind.own + "2" * kind.together + "3" * LIST_PLACES)[: kind.places]
        products = [1000 * number + at for at in range(1, kind.places + 1)]
        if kind.pieces >= KNOWN_HIGH_FROM_PIECES:
            knowledge = 1
        elif kind.pieces >= KNOWN_MEDIUM_FROM_PIECES:
            knowledge = 2
        else:
            knowledge = 3
        for _ in range(kind.customers):
            place += 1
            # Part 1: the customers who stand above this one, of all other customers.
            part_1 = 100 * (place - 1) // (customers - 1)
            is_yes = part_1 * kind.part_2 >= 100 * YES_FROM_SCORE
            if is_yes:
                note = 1
            elif kind.part_2 >= PART_IS_HIGH_FROM:
                note = 2
            elif part_1 < PART_IS_HIGH_FROM:
                note = 3
            else:
                note = 4
            as_read[place] = {
                "group_order": kind.group,
                "in_top_tenth": place <= top_tenth,
                "chance_of_buying": CHANCE_HIGH if part_1 < PART_IS_HIGH_FROM else CHANCE_LOW,
                "is_yes": is_yes,
                "note_order": note,
                "knowledge_order": knowledge,
            }
            lists[place] = products
            stored[place] = {"sources": sources}
    return SimpleNamespace(as_read=as_read, lists=lists, stored=stored)


def models_of(customers: int, tables: Tables) -> list[dict]:
    """The one row about the two models of a made-up list.

    Each model has the name of the model of its kind that was judged, and learned from the
    40 weeks before the week of the list.
    """
    return [
        {
            "week_start": FINAL,
            "purchase_model": tables["replay_model"][0]["model"],
            "purchase_model_first_training_week": LEARN_FROM[0],
            "purchase_model_last_training_week": LEARN_FROM[-1],
            "purchase_model_training_weeks": len(LEARN_FROM),
            "purchase_model_customer_weeks": 39 * customers,
            "purchase_model_customer_weeks_that_bought": 3 * customers,
            "scored_customers": customers,
            "purchase_model_run_on": date(2026, 12, 29),
            "product_model": tables["judged_lists_model"][0]["model"],
            "product_model_first_training_week": LEARN_FROM[0],
            "product_model_last_training_week": LEARN_FROM[-1],
            "product_model_training_weeks": len(LEARN_FROM),
            "product_model_customer_weeks": 3 * customers,
            "product_model_candidates": 130 * customers,
            "product_model_candidates_bought": customers,
            "product_model_candidates_learned_from": 14 * customers,
            "customers_with_a_list": customers,
            "candidates_of_the_lists": 44 * customers,
            "product_model_run_on": date(2026, 12, 29),
        }
    ]


# ----------------------------------------------------------------------------------------
# The small made-up world: the weeks that were tested
# ----------------------------------------------------------------------------------------


def both_lines_hold(week: int) -> list[score_world.Kind]:
    """The live weeks of the test of step 3.3 in the small world.

    1,000 scored customers in every week. In the first six weeks 350 of them have a yes, and
    in the last six weeks 100: there the larger kind with a yes has a part 2 of 55, which
    is too little for a yes with its part 1 of 80, and it gets the second note. Both pass
    lines hold in every week.
    """
    kinds = score_world.ordinary(week)
    if week >= LIVE_WEEKS // 2:
        kinds[score_world.YES] = replace(kinds[score_world.YES], part_2=55)
    return kinds


THREE_WEEKS = {0, 1, 2}
# The outcome of the real test of step 3.3, which was known when this file was written: the
# first pass line holds, and the second holds in too few weeks.
SECOND_LINE_FAILS = score_world.second_line_fails(both_lines_hold, THREE_WEEKS)
FIRST_LINE_FAILS = score_world.first_line_fails(both_lines_hold, THREE_WEEKS)
BOTH_LINES_FAIL = score_world.first_line_fails(SECOND_LINE_FAILS, THREE_WEEKS)

# A made-up name for the purchase model that was judged in the replay.
THE_PURCHASE_MODEL = "Made-up network"
# In how many of the 12 live weeks the model of the replay found more buyers than the rule.
ALWAYS_AHEAD = LIVE_WEEKS


def replay_of(weeks_ahead: int = ALWAYS_AHEAD, not_scored: int = 100) -> tuple[list, list]:
    """The replay of step 2.3 in the small world: its weeks, and the row about its model.

    Every live week has 1,000 buyers with a score. In a week in which the model is ahead,
    it finds 360 of them in its top tenth, and otherwise 330. The rule "Bought most often"
    finds 340 in every week and the other rule 300.
    """
    weekly = [
        {
            "week_start": week,
            "last_day": week + timedelta(days=6),
            "buying_customers": 1_000 + not_scored,
            "scored_customers_who_bought": 1_000,
            "buying_customers_not_scored": not_scored,
            "top_tenth_customers_who_bought_model": 360 if number < weeks_ahead else 330,
            "top_tenth_customers_who_bought_most_often": 340,
            "top_tenth_customers_who_bought_most_recent": 300,
        }
        for number, week in enumerate(WEEKS)
    ]
    model = [
        {
            "model": THE_PURCHASE_MODEL,
            "first_training_week": judged_world.WEEKS_OF_THE_MODEL[0],
            "last_training_week": judged_world.WEEKS_OF_THE_MODEL[-1],
            "training_weeks": len(judged_world.WEEKS_OF_THE_MODEL),
            "training_customer_weeks": 76_000,
            "training_customer_weeks_that_bought": 5_700,
            "scored_weeks": LIVE_WEEKS,
            "scored_customer_weeks": 24_000,
        }
    ]
    return weekly, model


# Customers of the customer file who are not on the list of the small world.
GONE_CUSTOMERS, CUSTOMERS_WITHOUT_A_PURCHASE = 700, 40


def moves_of(world: World, smallest_group: int = SMALLEST_GROUP) -> list[dict]:
    """What the page reads of the table of the moves of step 2B.2: the later groups.

    The later day of that step is the first day of the week of the list. The table repeats
    the size of a later group in each of its rows, one for every earlier group, and leaves
    a size of 1 to 9 customers empty.
    """
    sizes = {name: 0 for name in GROUPS}
    for kind in world:
        sizes[GROUPS[kind.group - 1]] += kind.customers
    sizes[GONE] = GONE_CUSTOMERS
    sizes[NO_PURCHASE_YET] = CUSTOMERS_WITHOUT_A_PURCHASE
    return [
        {
            "earlier_group_order": earlier,
            "later_group_order": later,
            "later_group": name,
            "customers_of_the_later_group": (
                None if 0 < sizes[name] < smallest_group else sizes[name]
            ),
        }
        for earlier in (1, 2)
        for later, name in enumerate(GROUPS, start=1)
    ]


@functools.cache
def tables_of_the_earlier_steps(
    tested: Callable = SECOND_LINE_FAILS,
    live: str = "LIVE",
    without_channel_1: tuple[date, ...] = judged_world.NO_CHANNEL_1,
    smallest_group: int = SMALLEST_GROUP,
) -> Tables:
    """The tables of steps 1.2, 3.3 and 4.3 that the page reads, for a small world.

    `live` names the live weeks of the small world of tests/test_judged_page.py.
    """
    tables = judged_world.judged_tables_of(
        copy.deepcopy(getattr(judged_world, live)), without_channel_1=without_channel_1
    )
    tables.update(score_world.tables_of(tested, smallest_group))
    return tables


def tables_of(
    world: World = ORDINARY,
    tested: Callable = SECOND_LINE_FAILS,
    live: str = "LIVE",
    weeks_ahead: int = ALWAYS_AHEAD,
    without_channel_1: tuple[date, ...] = judged_world.NO_CHANNEL_1,
    smallest_group: int = SMALLEST_GROUP,
) -> Tables:
    """Every table that the page reads, for a made-up list and made-up tested weeks."""
    tables = copy.deepcopy(
        tables_of_the_earlier_steps(tested, live, without_channel_1, smallest_group)
    )
    tables["replay_weekly"], tables["replay_model"] = replay_of(weeks_ahead)
    tables["customer_moves"] = moves_of(world, smallest_group)
    final = the_list_of(world)
    for name in (TOTALS, BY_GROUP, BY_NOTE, BY_KNOWLEDGE, BY_SOURCE):
        tables[name] = EXPECTED[name](final, smallest_group)
    tables[MODELS] = models_of(len(final.as_read), tables)
    return tables


def page_of(world: World = ORDINARY, **others) -> str:
    """The page of a made-up world, in one line, after the checks of the page."""
    return in_one_line(final_page.render(tables_of(world, **others), NO_RUN))


@pytest.fixture(scope="module")
def plain() -> Tables:
    return tables_of()


@pytest.fixture(scope="module")
def plain_page(plain) -> str:
    return final_page.render(plain, NO_RUN)


# ----------------------------------------------------------------------------------------
# The made-up world is what its comments say
# ----------------------------------------------------------------------------------------


def test_the_ordinary_list_is_what_its_comments_say(plain):
    row = plain[TOTALS][0]
    assert (row["customers"], row["customers_in_top_tenth"]) == (2_000, 200)
    assert (row["customers_with_a_high_chance"], row["share_with_a_high_chance"]) == (1_000, 0.5)
    assert (row["customers_with_a_yes"], row["customers_to_look_up"]) == (410, 610)
    assert (row["products_on_the_lists"], row["different_products"]) == (24_000, 96)
    groups = plain[BY_GROUP]
    assert [group["customers"] for group in groups] == [120, 580, 560, 150, 90, 500, 0, 0]
    assert [group["customers_with_a_yes"] for group in groups] == [0, 0, 0, 0, 90, 320, 0, 0]
    assert [note["customers"] for note in plain[BY_NOTE]] == [410, 480, 700, 410]
    assert [
        (level["customers"], level["customers_with_a_yes"]) for level in plain[BY_KNOWLEDGE]
    ] == [(700, 0), (760, 20), (540, 390)]
    # The products of all lists together, by where they come from.
    assert {
        name: sum(
            row["customers_with_the_source"]
            for row in plain[BY_SOURCE]
            if row["source_name"] == name
        )
        for name in SOURCES
    } == {BOUGHT_BEFORE: 9_090, BOUGHT_TOGETHER: 8_590, BEST_SELLERS: 6_320}
    # No count of this list is a count of 1 to 9 customers, so the rule on small groups
    # leaves nothing empty.
    final = the_list_of(ORDINARY)
    for name in (TOTALS, BY_GROUP, BY_NOTE, BY_KNOWLEDGE, BY_SOURCE):
        assert EXPECTED[name](final, 1) == plain[name], name


def test_the_tested_weeks_of_the_small_world_are_what_their_comments_say(plain):
    weeks = plain["discount_score_weekly"]
    assert [week["week_start"] for week in weeks] == list(WEEKS)
    assert WEEKS[-1] + timedelta(days=7) == FINAL == THE_WEEK
    assert [week["scored_customers"] for week in weeks] == [1_000] * LIVE_WEEKS
    assert [week["yes_customers"] for week in weeks] == [350] * 6 + [100] * 6
    # The plain world has the outcome of the real test of step 3.3.
    check = discount_score.the_check(plain)
    first, second = check.lines
    assert first.holds and first.weeks_that_hold == LIVE_WEEKS
    assert not second.holds and second.weeks_that_hold == LIVE_WEEKS - len(THREE_WEEKS)
    assert check.verdict == DOES_NOT_PASS
    for tested, expected in (
        (both_lines_hold, (True, True)),
        (FIRST_LINE_FAILS, (False, True)),
        (BOTH_LINES_FAIL, (False, False)),
    ):
        lines = discount_score.the_check(tables_of(tested=tested)).lines
        assert tuple(line.holds for line in lines) == expected
    # The order held up in the replay, and the ranked list on the live weeks.
    assert replay_page.holds_up(plain)
    assert judged_lists.the_check(plain).holds
    # The made-up tables of the earlier steps are not changed by a test that uses them.
    assert tables_of() == plain


# ----------------------------------------------------------------------------------------
# The parts of the page
# ----------------------------------------------------------------------------------------


def test_the_page_has_its_parts_and_a_picture_for_every_chart(plain_page):
    assert [line for line in plain_page.splitlines() if line.startswith("## ")] == HEADINGS
    assert plain_page.count("![") == len(final_charts.CHARTS) == 5
    assert plain_page.startswith(
        "# The final list: one row for each customer, for the week after the data ends"
    )
    assert "Do not change this page by hand." in plain_page


def test_every_picture_has_words_for_readers_who_cannot_see_it(plain_page):
    words = re.findall(r"!\[([^\]]*)\]\(([^)]+)\)", plain_page)
    assert sorted(Path(target).stem for _, target in words) == sorted(
        chart.__name__ for chart in final_charts.CHARTS
    )
    for said, target in words:
        assert len(said) > 40
        assert target.startswith(f"../{final_charts.FOLDER.as_posix()}/")


def test_the_page_says_whose_project_it_is_and_what_the_list_is_not(plain_page):
    text = in_one_line(plain_page)
    # A personal project on public data, and H&M has no part in it.
    assert (
        "It is a personal project on the data that H&M published for a competition on "
        "Kaggle, and H&M has no part in it."
    ) in text
    # Nothing is ever sent to anybody, and the page cannot be read as a plan to send.
    assert "The project sends nothing to anybody" in text
    assert "And nothing is sent to anybody." in text
    assert "a note on it is a suggestion to that person" in text
    assert "e-mail" not in text.lower() and "we send" not in text.lower()
    # The list has no test and no verdict, and the page says so at its top and in short.
    assert text.count("**The list has no test and no verdict.**") == 2
    assert "this page does not say how good the list is" in text
    # The answer is yes or no. No percentage off and no amount is named.
    assert f'"{ANSWER_YES}" from a score of {YES_FROM_SCORE} on, and "{ANSWER_NO}" below' in text
    assert "The answer is never a percentage and never an amount." in text
    assert "how large a discount is stays the decision of a person" in text
    assert not re.search(r"[0-9]+ ?% (off|discount)", text)
    # The score is no percentage, and the chance of buying is a word.
    assert "a number from 0 to 100, and no percentage of anything" in text
    assert "The chance of buying is a word and never a percentage" in text
    assert f'"{CHANCE_HIGH}" or "{CHANCE_LOW}", and never a percentage' in text
    # Totals only: the list and its rows are not public, and no product is named.
    assert "The list is about single customers, so it is not public." in text
    assert "This page shows totals only." in text
    assert "No product is named on this page." in text
    assert "customer_key" not in text and "article_id" not in text
    # The data holds purchases only.
    assert "browsing" not in text.lower() and "app activity" not in text.lower()
    # The list is made from H&M's data alone: the test of the other shop has no part in it.
    assert "voucher" not in text.lower()
    # No commit is named but the two that the page knows.
    assert set(re.findall(r"[0-9a-f]{40,}", plain_page)) <= {
        final_page.RULES_COMMIT,
        final_page.PAGE_CODE_COMMIT,
    }


ONE_LINE_MISSED = (
    "**The discount score passed one of its two pass lines and missed the other.** A yes "
    "says reliably that a customer seldom buys on their own. It does not say reliably that "
    "the customer buys at reduced prices when they buy."
)
A_HINT = (
    "So a yes is a hint for a person of the marketing team to look at a customer, and no "
    "finding that a discount is needed. Nothing in H&M's data can show that a discount works."
)
# Every part of the page that shows the answer, the score or a note, by its heading and
# the heading after it.
WHERE_THE_ANSWER_IS_SHOWN = (
    ("## In short", "## The rules were written first"),
    ("## What speaks for the list", "## Who is on the list"),
    ("## The discount answer", "## The four notes"),
    ("## The four notes", "## How much is known about a customer"),
    ("## What this page cannot say", "## What the owner of the project can change"),
)


def test_what_the_test_found_is_said_wherever_the_answer_is_shown(plain_page):
    for start, end in WHERE_THE_ANSWER_IS_SHOWN:
        assert ONE_LINE_MISSED in part_of(plain_page, start, end), start
    for start, end in WHERE_THE_ANSWER_IS_SHOWN[:3]:
        assert A_HINT in part_of(plain_page, start, end), start
    cannot = part_of(plain_page, *WHERE_THE_ANSWER_IS_SHOWN[-1])
    assert "so nothing in it can show what a discount changes" in cannot
    assert 'And "reduced" is a guess' in cannot
    # The part on how much is known says what its table cannot show.
    known = part_of(plain_page, "## How much is known about a customer", "## The 12 products")
    assert "It cannot show why the second pass line was missed" in known


def test_the_limits_are_said_where_the_list_is_shown(plain_page):
    cannot = part_of(plain_page, "## What this page cannot say", "## What the owner")
    for limit in (
        "**How good the list is.**",
        "**How good its two models are.**",
        "**A chance of buying.**",
        "**What a list of products does.**",
        "**Whether a discount works.**",
        "**Whether the notes help.**",
        "**Anything for today.**",
        "**Anything about customers who are not on it.**",
        "**Anything about a single customer.**",
    ):
        assert limit in cannot, limit
    assert "Nothing about its week can be checked: the data ends on 22 Sep 2020." in cannot
    assert "Neither model of the list was itself judged." in cannot
    assert "The order is an order and no chance." in cannot
    assert "The ranked list was judged on buyers only" in cannot
    assert "because nobody was shown one" in cannot
    assert "after a year that was no ordinary one" in cannot
    assert "The list shows a method and is no advice for today." in cannot
    assert "neither is somebody who buys for the first time in the week" in cannot
    short = part_of(plain_page, "## In short", "## The rules were written first")
    assert "**What the list is not.**" in short
    assert "no forecast that was checked, no chance of anything and no advice for today" in short


# ----------------------------------------------------------------------------------------
# The rules of the page
# ----------------------------------------------------------------------------------------


def rules_of_the_step() -> str:
    """The part of the decisions page with the rules of step 5.1, in one line."""
    decisions = in_one_line((ROOT / "docs" / "decisions.md").read_text(encoding="utf-8"))
    start = decisions.index("**Step 5.1: the final list, one row for each customer for the week")
    return decisions[start : decisions.index("### Looked at and not chosen", start)]


def test_the_rules_of_the_page_are_those_of_the_decisions_page(plain_page):
    rules = rules_of_the_step()
    page = in_one_line(plain_page)
    # Written down before a list was made, and without a test.
    assert "They were written down before a list was made from the real data." in rules
    assert "was written down before a list was made for any customer of the real data" in page
    assert "**The step has no test and no verdict.**" in rules
    # The week, and who is on the list.
    assert "**The week of the list is the week from 23 Sep 2020.**" in rules
    assert (
        "for the week from 23 Sep 2020 to 29 Sep 2020, the first week after the data ends" in page
    )
    who = f"every customer who bought at least one piece in the {ON_THE_LIST_WEEKS} weeks before"
    assert f"**Who is on the list: {who} the week.**" in rules
    assert f"On the list is {who} 23 Sep 2020." in page
    # Both models learn once more, and neither is itself judged.
    assert f"from the {LEARNS_FROM_WEEKS} weeks before the week of the list" in rules
    assert "from the weeks from 18 Dec 2019 to 22 Sep 2020" in rules
    assert f"from the {LEARNS_FROM_WEEKS} weeks before its week, 18 Dec 2019 to 22 Sep 2020" in page
    assert "is not tuned, compared or changed" in rules
    assert "neither was tuned, compared or changed" in page
    assert "**The price of it: neither model of the list was itself judged.**" in rules
    assert "**Neither model of the list was itself judged.**" in page
    # The order, the top tenth and the word for the chance of buying.
    assert "The top tenth is the first ten of 100 equal parts of the line" in rules
    assert "It is the first 10 of 100 equal parts of the line" in page
    assert "**The chance of buying is a word, never a percentage.**" in rules
    assert (
        f'It is "{CHANCE_HIGH}" for a customer in the upper half of the line, which is a part '
        f'1 below {PART_IS_HIGH_FROM}, and "{CHANCE_LOW}" for the others.'
    ) in rules
    assert (
        f'"{CHANCE_HIGH}" for a part 1 below {PART_IS_HIGH_FROM}, which is the upper half of '
        "the line"
    ) in page
    coarse = (
        "A word for a half is coarse on purpose: the order is what was judged, and nothing "
        "finer than an order is claimed."
    )
    assert coarse in rules and coarse in page
    # The discount score, its answer and the three levels of how much is known.
    assert "follow the unchanged rules of step 3.3" in rules
    assert "The unchanged rules of [step 3.3](discount_score.md)" in page
    assert (
        f'The answer is yes, "{ANSWER_YES}", from a score of {YES_FROM_SCORE} on, and '
        f'otherwise "{ANSWER_NO}".'
    ) in rules
    assert (
        f'"How much we know" is high from {KNOWN_HIGH_FROM_PIECES} pieces in the '
        f"{ON_THE_LIST_WEEKS} weeks, medium from {KNOWN_MEDIUM_FROM_PIECES} to "
        f"{KNOWN_HIGH_FROM_PIECES - 1}, and low from 1 to {KNOWN_MEDIUM_FROM_PIECES - 1}."
    ) in rules
    assert (
        f'"{KNOWLEDGE[0]}" from {KNOWN_HIGH_FROM_PIECES} pieces in the {ON_THE_LIST_WEEKS} '
        f'weeks, "{KNOWLEDGE[1]}" from {KNOWN_MEDIUM_FROM_PIECES} to '
        f'{KNOWN_HIGH_FROM_PIECES - 1}, and "{KNOWLEDGE[2]}" from 1 to '
        f"{KNOWN_MEDIUM_FROM_PIECES - 1}"
    ) in page
    assert (
        "**The test found that the score passed one of its two pass lines and missed the other**"
    ) in rules
    # The four notes, each with the rule that gives it.
    for number, (sentence, rule) in enumerate(zip(NOTE_SENTENCES, NOTE_RULES, strict=True), 1):
        assert f"| {number} | {sentence} | {rule} |" in plain_page, sentence
    assert len(NOTES) == len(NOTE_SENTENCES) == 4
    # The products: one thing is new, and the one rule of the sources.
    assert (
        "**One thing is new: a list is made for every customer of the list, and not only for "
        "the customers who buy in the week.**"
    ) in rules
    assert "**One thing is new.**" in page and "so here everybody has one" in page
    assert "**So the ranked list was judged on buyers only**" in rules
    for said_in_the_rules, said_on_the_page in (
        (
            f'"{BOUGHT_BEFORE}": the customer bought the product in the {ON_THE_LIST_WEEKS} '
            "weeks before the week.",
            f'"{BOUGHT_BEFORE}": the customer bought the product in the {ON_THE_LIST_WEEKS} '
            "weeks before the week.",
        ),
        (
            f'"{BEST_SELLERS}": they did not, and it is one of the twelve best-sellers of the '
            "week before.",
            f'"{BEST_SELLERS}": they did not, and it is one of the {LIST_PLACES} best-sellers '
            "of the week before.",
        ),
        (f'"{BOUGHT_TOGETHER}": neither of the two.', f'"{BOUGHT_TOGETHER}": neither of the two,'),
    ):
        assert said_in_the_rules in rules, said_in_the_rules
        assert said_on_the_page in page, said_on_the_page
    # The customer group is the one of the first day of the week.
    assert "**The customer group on the list is the group of 23 Sep 2020.**" in rules
    # The look-up views, which are never public.
    assert (
        "**Two look-up views hold the customers that a person would look at first: the top "
        "tenth, and the customers with a yes.**"
    ) in rules
    assert (
        "Two views hold the customers that a person would look at first: those in the top "
        "tenth, and those with a yes."
    ) in page
    assert "**The views are never public.**" in rules
    assert "The two views are about single customers, so they are not public." in page
    # The new look at how much is known.
    assert (
        '**The table by "how much we know" is a new look, and it is written down here before '
        "it is taken.**"
    ) in rules
    assert "It has no line and tests nothing." in rules
    assert (
        "This table is a new look, and it was written down on the decisions page before it "
        "was taken. It has no pass line and tests nothing."
    ) in page
    cannot_show = "It cannot show why the second pass line was missed: it is about another week"
    assert cannot_show in rules and cannot_show in page
    # Next to the weeks that were tested, and no conclusion from a difference.
    assert "draws no conclusion from a difference" in rules
    assert "the page says so plainly and names no cause" in rules
    assert "No cause is named for a difference, and none is looked for" in page
    # What the owner can change.
    assert (
        "The week of the list. Who is on it. What the two models learn from, and whether they "
        "learn once more at all. Which customers the look-up views hold. The two limits of "
        '"how much we know" and the words of the list. What the tables of totals show. And '
        "the discount score itself: keep it and say what its test found, change it and test "
        "it again on other weeks, or leave out the yes or no."
    ) in rules
    can_change = part_of(plain_page, "## What the owner of the project can change", "## What comes")
    for choice in (
        "- The week of the list.",
        f"- Who is on it: today everybody who bought in the {ON_THE_LIST_WEEKS} weeks before.",
        "- What the two models learn from, and whether they learn once more at all.",
        "- Which customers the two look-up views hold.",
        f'- The two limits of "how much we know", {KNOWN_HIGH_FROM_PIECES} and '
        f"{KNOWN_MEDIUM_FROM_PIECES} pieces, and the words of the list.",
        "- What the tables of totals show.",
        "- The discount score itself: keep it and say what its test found, change it and test "
        "it again on other weeks, or leave out the yes or no.",
    ):
        assert choice in can_change, choice
    # The checks and the tables that the page counts are the ones that exist.
    checks = [
        path.name
        for path in (ROOT / "dbt" / "tests").glob("*.sql")
        if path.name.startswith(("final_", "the_final_"))
    ]
    assert len(checks) == 13
    assert "Thirteen checks in dbt count the list a second time" in rules
    assert "Thirteen checks run at every build." in page
    assert len(FINAL_LIST.tables) == 6
    assert "**Six tables of totals are public.**" in rules
    assert "dbt then builds six small result tables" in page
    for table in FINAL_LIST.tables:
        assert (ROOT / "dbt" / "models" / "reporting" / f"{table.name}.sql").is_file()
        assert f"`{table.name}`" in rules, table.name


def test_the_numbers_that_were_known_before_the_build_follow_from_the_rules():
    """The rules name the size of the list and of its top tenth. Neither is a result."""
    rules = rules_of_the_step()
    assert "99,260 of the 992,532 customers" in rules
    assert final_page.top_tenth_of(992_532) == 99_260
    # The six groups of the rules add up to the list, and the other two to the rest.
    assert 58_354 + 289_444 + 282_880 + 72_726 + 40_630 + 248_498 == 992_532
    assert 369_749 + 9_699 == 379_448
    for size in ("58,354", "289,444", "282,880", "72,726", "40,630", "248,498", "379,448"):
        assert size in rules, size


def test_the_page_says_that_the_rules_came_first(plain_page):
    part = part_of(plain_page, "## The rules were written first", "## What a row of the list")
    assert "No rule, limit, word or note was changed because of a total." in part
    assert "nobody looked at the tables of that trial" in part
    assert "(decisions.md#during-stage-5)" in part
    assert f"/commit/{final_page.RULES_COMMIT})" in part
    assert f"/actions/runs/{final_page.FIRST_TRIAL})" in part
    assert f"/actions/runs/{final_page.FIRST_BUILD})" in part
    assert "**Much of the list was known before it was built, and the rules said so.**" in part
    assert "So these numbers are no results." in part
    # The commit with the code of the page is named once it is known, and only then.
    assert ("The code that writes this page was pushed before" in part) == bool(
        final_page.PAGE_CODE_COMMIT
    )


def test_the_sentences_about_the_commits_are_written_when_there_is_something_to_say(
    monkeypatch, plain
):
    def page() -> str:
        return in_one_line(final_page.render(plain, NO_RUN))

    # As the code of the page was pushed: it could not name its own commit.
    monkeypatch.setattr(final_page, "PAGE_CODE_COMMIT", "")
    monkeypatch.setattr(final_page, "COMMITS_BETWEEN", ())
    assert "The code that writes this page was pushed before" not in page()
    assert "between the rules and that run" not in page()
    monkeypatch.setattr(final_page, "PAGE_CODE_COMMIT", "c" * 40)
    text = page()
    assert (
        "The code that writes this page was pushed before any total of the list was printed, "
        f"in [this commit]({final_page.REPOSITORY}/commit/{'c' * 40})."
    ) in text
    assert "This paragraph was added afterwards, because a commit cannot name itself." in text
    assert final_page.WHAT_HAPPENED == "What happened when the final list was built"
    assert f'on [the decisions page](decisions.md), under "{final_page.WHAT_HAPPENED}".' in text
    # A commit between the rules and the build is named with what it changed.
    monkeypatch.setattr(final_page, "COMMITS_BETWEEN", (("b" * 40, "A word was mended."),))
    text = page()
    assert "One commit lies between the rules and that run. None of them changed a rule:" in text
    assert f"[{'b' * 7}]({final_page.REPOSITORY}/commit/{'b' * 40}): A word was mended." in text
    monkeypatch.setattr(
        final_page, "COMMITS_BETWEEN", (("b" * 40, "A word."), ("d" * 40, "Another word."))
    )
    assert "Two commits lie between the rules and that run." in page()


def test_the_page_names_the_commit_of_the_rules_and_the_two_runs():
    """They were known when the code of the page was pushed: the build had been started."""
    assert re.fullmatch(r"[0-9a-f]{40}", final_page.RULES_COMMIT)
    assert re.fullmatch(r"[0-9]+", final_page.FIRST_TRIAL)
    assert re.fullmatch(r"[0-9]+", final_page.FIRST_BUILD)
    assert final_page.FIRST_TRIAL != final_page.FIRST_BUILD
    assert final_page.PAGE_CODE_COMMIT != final_page.RULES_COMMIT
    # No commit lies between the rules and the build.
    assert final_page.COMMITS_BETWEEN == ()


def test_tables_from_two_runs_are_refused(monkeypatch):
    runs = iter(range(100))
    monkeypatch.setattr(
        final_page, "saved_answers", lambda table_set: ({table_set.name: []}, str(next(runs)))
    )
    with pytest.raises(AnswersError):
        final_page.saved_tables()
    monkeypatch.setattr(final_page, "saved_answers", lambda table_set: ({table_set.name: []}, "7"))
    tables, run = final_page.saved_tables()
    assert run == "7"
    assert sorted(tables) == sorted(
        table_set.name for table_set in final_page.TABLE_SETS_OF_THE_PAGE
    )
    assert set(final_page.TABLE_SETS_OF_THE_PAGE) == {
        FINAL_LIST,
        BUSINESS_QUESTIONS,
        REPLAY,
        JUDGED_LISTS,
        DISCOUNT_SCORE,
        CUSTOMER_MOVES,
    }


# ----------------------------------------------------------------------------------------
# The three tests on earlier weeks: every outcome has its sentence
# ----------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("weeks_ahead", "verdict", "said"),
    [
        (
            LIVE_WEEKS,
            replay_page.HOLDS_UP,
            f"**{replay_page.HOLDS_UP}.** Both conditions that were set in advance hold.",
        ),
        (
            replay_page.WEEKS_TO_WIN,
            replay_page.HOLDS_UP,
            f"**{replay_page.HOLDS_UP}.** Both conditions that were set in advance hold.",
        ),
        (
            replay_page.WEEKS_TO_WIN - 1,
            replay_page.DID_NOT_HOLD_UP,
            f"**{replay_page.DID_NOT_HOLD_UP}**, by the conditions that were set in advance. It "
            "found more buyers over all weeks together, but not in enough single weeks.",
        ),
        (
            0,
            replay_page.DID_NOT_HOLD_UP,
            f"**{replay_page.DID_NOT_HOLD_UP}.** Neither of the two conditions that were set in "
            "advance holds.",
        ),
    ],
)
def test_the_verdict_on_the_order_is_the_one_of_the_replay(weeks_ahead, verdict, said):
    page = page_of(weeks_ahead=weeks_ahead)
    assert f'On the order of the customers, [step 2.3](replay.md) said: "{verdict}".' in page
    assert (
        "| The order of the customers | [Step 2.3](replay.md) | Every customer with a score, in "
        f"each of the {LIVE_WEEKS} live weeks | **{verdict}** |"
    ) in page
    assert said in page
    assert (
        f"The model found more than the rule in {weeks_ahead} of the {LIVE_WEEKS} weeks, and at "
        f"least {replay_page.WEEKS_TO_WIN} were asked for."
    ) in page
    # Whatever the replay said, its scores were judged as an order and never as chances.
    assert (
        "[step 2.3](replay.md) judged the scores as an order of the customers, and found them "
        "less sure as chances."
    ) in page
    assert "found the scores good" not in page


# In a week in which the model of the small world is ahead it finds 360 buyers, otherwise
# 330, and the better rule finds 340. With 4 weeks ahead both find 4,080 buyers.
LEVEL_WITH_THE_RULE = 4


@pytest.mark.parametrize(
    ("weeks_ahead", "lead"),
    [
        (LIVE_WEEKS, "the model is ahead, and a rule without a model gets most of the way."),
        (LEVEL_WITH_THE_RULE, "the model and a rule without a model found equally many buyers."),
        (0, "a rule without a model found more buyers than the model."),
    ],
)
def test_the_lead_of_the_model_is_said_as_the_replay_shows_it(weeks_ahead, lead):
    page = page_of(weeks_ahead=weeks_ahead)
    chance = page[page.index("- **A chance of buying.**") : page.index("- **What a list of")]
    assert "The order is an order and no chance." in chance
    assert f'top tenth of the simple rule "Bought most often" 30.9%: {lead}' in chance
    assert chance.count("a rule without a model") == 1


def test_a_rule_that_finds_less_than_half_does_not_get_most_of_the_way():
    tables = tables_of()
    for week in tables["replay_weekly"]:
        week["top_tenth_customers_who_bought_most_often"] = 150
        week["top_tenth_customers_who_bought_most_recent"] = 170
    page = in_one_line(final_page.render(tables, NO_RUN))
    # The better of the two rules is now the other one, and the model finds more than
    # twice as many buyers.
    assert (
        'top tenth of the simple rule "Bought most recently" 15.5%: the model is ahead of a '
        "rule without a model."
    ) in page
    assert "gets most of the way" not in page


@pytest.mark.parametrize(
    ("live", "verdict", "said"),
    [
        (
            "LIVE",
            judged_lists.HOLDS_UP,
            "The ranked list had more buyers with a hit in 12 of the 12 live weeks.",
        ),
        (
            "FEWER",
            judged_lists.DOES_NOT_HOLD_UP,
            'Over all live weeks together the ranked list found fewer buyers than "Buy again".',
        ),
        (
            "ALL_LEVEL",
            judged_lists.DOES_NOT_HOLD_UP,
            'Over all live weeks together the ranked list and "Buy again" found equally many '
            "buyers, and the check asks for more on the side of the ranked list.",
        ),
        (
            "HITS_NOT_SHOWN",
            judged_lists.DOES_NOT_HOLD_UP,
            "The buyers with a hit are not shown for both lists, so the first part of the check "
            "cannot be read.",
        ),
    ],
)
def test_the_verdict_on_the_products_is_the_one_of_the_judgement(live, verdict, said):
    page = page_of(live=live)
    assert (
        f'On the {LIST_PLACES} products, [step 4.3](judged_lists.md) said: "{verdict}", judged '
        "on buyers only."
    ) in page
    assert (
        f"| The {LIST_PLACES} products | [Step 4.3](judged_lists.md) | The customers who bought "
        f"in one of the {LIVE_WEEKS} live weeks, and nobody else | **{verdict}** |"
    ) in page
    assert f"**{verdict}**, by the check that was written down in advance." in page
    assert said in page
    # The verdict is one on the lists of buyers, whatever it says.
    assert (f'The verdict of step 4.3, "{verdict}", is a verdict on the lists of buyers.') in page
    assert "**The products were judged on buyers only.**" in page


PASSED_ITS_TEST = (
    f"The discount score passed its test on the {LIVE_WEEKS} live weeks: both pass lines hold. "
    "A yes says that a customer seldom buys on their own and, when they buy, pays a reduced "
    "price for more of their pieces than a customer with a no."
)
EVEN_SO_A_HINT = (
    "Even so, a yes is a hint for a person of the marketing team to look at a customer, and no "
    "finding that a discount is needed. Nothing in H&M's data can show that a discount works."
)
THE_OTHER_LINE_MISSED = (
    "**The discount score passed one of its two pass lines and missed the other.** A yes says "
    "reliably that a customer who buys pays a reduced price for more of their pieces than a "
    "customer with a no. It does not say reliably that the customer seldom buys on their own."
)
BOTH_LINES_MISSED = (
    "**The discount score missed both of its pass lines.** By its test, a yes says nothing "
    "reliable: neither that a customer seldom buys on their own, nor that the customer buys at "
    "reduced prices when they buy."
)
THE_OPEN_QUESTION = (
    "Step 3.3 ended with a question to the owner of the project: how to go on with a score that "
    "did not pass its test. Until the owner chooses another way, the score, the answer and the "
    "notes stay as they were tested, and every place that shows them says what the test found. "
    "[The decisions page](decisions.md) records this under "
    '"What happened when the discount score was built".'
)
LEFT_UNLOOKED_AT = (
    "Step 3.3 had left one thing unlooked at when its second pass line was missed: on how many "
    "pieces the part 2 of the customers with a yes rests."
)
FOR_NO_OTHER_WEEK = (
    "It shows on how many pieces the part 2 of a customer rests, for the week of the list and "
    "for no other."
)
EVERY_READING_OF_A_YES = (
    ONE_LINE_MISSED,
    THE_OTHER_LINE_MISSED,
    BOTH_LINES_MISSED,
    PASSED_ITS_TEST,
)


@pytest.mark.parametrize(
    ("tested", "verdict", "what_a_yes_says", "a_hint", "second_line_holds"),
    [
        (both_lines_hold, PASSES, PASSED_ITS_TEST, EVEN_SO_A_HINT, True),
        (SECOND_LINE_FAILS, DOES_NOT_PASS, ONE_LINE_MISSED, A_HINT, False),
        (FIRST_LINE_FAILS, DOES_NOT_PASS, THE_OTHER_LINE_MISSED, A_HINT, True),
        (BOTH_LINES_FAIL, DOES_NOT_PASS, BOTH_LINES_MISSED, A_HINT, False),
    ],
    ids=["both lines hold", "the second line fails", "the first line fails", "both lines fail"],
)
def test_what_a_yes_says_follows_the_pass_lines_that_hold(
    tested, verdict, what_a_yes_says, a_hint, second_line_holds
):
    whole_page = final_page.render(tables_of(tested=tested), NO_RUN)
    page = in_one_line(whole_page)
    assert f'On the discount score, [step 3.3](discount_score.md) said: "{verdict}".' in page
    assert f"**{verdict}** |" in page
    assert f"**{verdict}.**" in page
    # One reading of a yes, and the same one in every part that shows the answer.
    for reading in EVERY_READING_OF_A_YES:
        assert (reading in page) == (reading == what_a_yes_says), reading
    for start, end in WHERE_THE_ANSWER_IS_SHOWN:
        assert what_a_yes_says in part_of(whole_page, start, end), start
    # A yes is a hint for a person, whatever the test said.
    for start, end in WHERE_THE_ANSWER_IS_SHOWN[:3]:
        assert a_hint in part_of(whole_page, start, end), start
    assert ("Even so, a yes" in page) == (verdict == PASSES)
    # The open question to the owner is told only where there is one.
    assert (THE_OPEN_QUESTION in page) == (verdict == DOES_NOT_PASS)
    # What the table by level is said to show depends on the second pass line alone.
    assert (FOR_NO_OTHER_WEEK in page) == second_line_holds
    assert (LEFT_UNLOOKED_AT in page) != second_line_holds
    assert ("It cannot show why the second pass line was missed" in page) != second_line_holds
    # Nothing in the data can show that a discount works, whatever the test said.
    assert "so nothing in it can show what a discount changes" in page


def test_the_figures_behind_each_verdict_are_those_of_its_page(plain, plain_page):
    """The three paragraphs under the table are written by the pages of the three steps."""
    text = in_one_line(plain_page)
    assert in_one_line(replay_page.verdict_in_words(plain)) in text
    assert in_one_line(final_page.judged_page.verdict_in_words(plain)) in text
    assert in_one_line(final_page.score_page.verdict_in_words(plain)) in text
    # In the small world: 12 weeks with 1,100 buyers, of whom the model found 360 a week.
    assert (
        "Over the 12 live weeks together the model found 32.7% of all buyers in its top tenth "
        'of the customers, and the rule "Bought most often" found 30.9%: 240 more of 13,200 '
        "buyers."
    ) in text
    assert (
        '"Reduced share later": in 9 of the 12 weeks the customers with a yes who bought paid a '
        "reduced price for a larger share of their pieces than the customers with a no who "
        "bought, and at least 10 were asked for."
    ) in text


def test_neither_model_of_the_list_is_said_to_be_judged(plain_page):
    said = (
        "**Neither model of the list was itself judged.** Both models learned once more before "
        "the list was made, from the 40 weeks before its week, 18 Dec 2019 to 22 Sep 2020, with "
        "the settings of steps 2.2 and 4.2. The models that were judged had learned from the 40 "
        "weeks before the live weeks, so they knew nothing of the summer of 2020."
    )
    for start, end in (
        ("## What speaks for the list", "## Who is on the list"),
        ("## The two models behind the list", "## What this page cannot say"),
    ):
        assert said in part_of(plain_page, start, end), start
    assert (
        "The two models of the list learned once more from newer weeks, so neither of them was "
        "itself judged."
    ) in part_of(plain_page, "## In short", "## The rules were written first")
    assert (
        "The price of it: each model of the list is made by a recipe that was judged on other "
        "weeks, and nobody can judge what the recipe gave this time."
    ) in in_one_line(plain_page)


# ----------------------------------------------------------------------------------------
# Next to the weeks that were tested
# ----------------------------------------------------------------------------------------

# In the small world 35.0% of the scored customers have a yes in each of the first six live
# weeks and 10.0% in each of the last six. The ordinary list, with 20.5%, lies between.
#
# Fewer customers with a yes than in any tested week: only the 90 who are Back.
FEW_YES = changed(ORDINARY, {G: {"part_2": 40}, H: {"part_2": 40}})
# More than in any tested week: everybody in the lower half of the line.
MANY_YES = changed(
    ORDINARY, {D: {"part_2": 100}, E: {"part_2": 100}, G: {"part_2": 100}, H: {"part_2": 100}}
)
# Nobody has a yes.
NO_YES = changed(ORDINARY, {F: {"part_2": 40}, G: {"part_2": 40}, H: {"part_2": 40}})
# A list on which every note has a share that a single tested week showed as well: 20.0%,
# 35.0%, 30.0% and 15.0%.
ALL_WITHIN: World = (
    Kind(120, group=1, part_2=20, pieces=30, own=12, together=0),
    Kind(480, group=2, part_2=40, pieces=15, own=8, together=3),
    Kind(400, group=3, part_2=55, pieces=6, own=4, together=5),
    Kind(300, group=4, part_2=45, pieces=2, own=1, together=7),
    Kind(300, group=6, part_2=60, pieces=5, own=2, together=5),
    Kind(400, group=6, part_2=90, pieces=2, own=1, together=4),
)

OF_THE_TESTED_WEEKS = (
    "In the 12 live weeks of the test it was 22.5% of the scored customers over all weeks "
    "together, and from 10.0% to 35.0% in a single week."
)
NO_CAUSE = (
    "No cause is named for a difference, and none is looked for: the week of the list is "
    "another week, the model behind its order learned from other weeks, and the customer "
    "groups are those of another day."
)


@pytest.mark.parametrize(
    ("world", "on_the_list", "where"),
    [
        (
            ORDINARY,
            "20.5%",
            "So the share of the list lies within what the single weeks of the test showed.",
        ),
        (
            FEW_YES,
            "4.5%",
            "So the share of the list lies below that of every single week of the test.",
        ),
        (
            MANY_YES,
            "50.0%",
            "So the share of the list lies above that of every single week of the test.",
        ),
        (
            NO_YES,
            "0.0%",
            "So the share of the list lies below that of every single week of the test.",
        ),
    ],
    ids=["within", "below", "above", "nobody has a yes"],
)
def test_the_share_with_a_yes_is_set_next_to_the_tested_weeks(world, on_the_list, where):
    page = final_page.render(tables_of(world), NO_RUN)
    said = (
        f"**Next to the weeks that were tested.** On the list, {on_the_list} of the customers "
        f"have a yes. {OF_THE_TESTED_WEEKS} {where} {NO_CAUSE}"
    )
    # Once in short, and once in the part on the discount answer.
    assert said in part_of(page, "## In short", "## The rules were written first")
    assert said in part_of(page, "## The discount answer", "## The four notes")
    assert in_one_line(page).count("**Next to the weeks that were tested.**") == 2


def test_the_list_lies_within_where_it_equals_the_lowest_or_the_highest_week():
    assert final_page.lies(0.10, [0.10, 0.35]) == final_page.WITHIN
    assert final_page.lies(0.35, [0.10, 0.35]) == final_page.WITHIN
    assert final_page.lies(0.2, [0.10, 0.35]) == final_page.WITHIN
    assert final_page.lies(0.099, [0.10, 0.35]) == final_page.BELOW
    assert final_page.lies(0.351, [0.10, 0.35]) == final_page.ABOVE
    assert final_page.lies(0.3, [0.3]) == final_page.WITHIN


THE_NOTES_LIE = {
    "ordinary": (
        ORDINARY,
        'The share of the notes "Show their 12 products" and "Show something new" on the list '
        "lies above that of every single live week of the test. For the notes "
        '"Give the discount with their 12 products" and "Show their 12 products as a combo" it '
        "lies within what the single live weeks showed.",
    ),
    "few yes": (
        FEW_YES,
        'The share of the notes "Show their 12 products" and "Show something new" on the list '
        "lies above that of every single live week of the test. The share of the notes "
        '"Give the discount with their 12 products" and "Show their 12 products as a combo" on '
        "the list lies below that of every single live week of the test.",
    ),
    "many yes": (
        MANY_YES,
        'The share of the notes "Give the discount with their 12 products" and '
        '"Show their 12 products" on the list lies above that of every single live week of the '
        'test. The share of the notes "Show their 12 products as a combo" and '
        '"Show something new" on the list lies below that of every single live week of the test.',
    ),
    "all within": (
        ALL_WITHIN,
        "For each of the four notes, the share of the list lies within what the single live "
        "weeks of the test showed.",
    ),
}


@pytest.mark.parametrize(("world", "said"), THE_NOTES_LIE.values(), ids=THE_NOTES_LIE.keys())
def test_the_notes_are_set_next_to_the_tested_weeks(world, said):
    page = final_page.render(tables_of(world), NO_RUN)
    notes = part_of(page, "## The four notes", "## How much is known about a customer")
    assert f"{said} {NO_CAUSE}" in notes
    # One sentence for every note, and no note in two of them.
    for name in NOTES:
        assert notes.count(f'"{name}"') == (0 if world is ALL_WITHIN else 1), name


def test_the_table_of_the_notes_sets_the_list_next_to_the_live_weeks(plain_page):
    for row in (
        "| 1 | Give the discount together with their 12 products. | 410 | 20.5% | 22.5% | 10.0% "
        "| 35.0% |",
        "| 2 | Show their 12 products as a combo. Idea to test: a combo price. | 480 | 24.0% | "
        "32.5% | 20.0% | 45.0% |",
        "| 3 | Show their 12 products. | 700 | 35.0% | 30.0% | 30.0% | 30.0% |",
        "| 4 | Show something new. Price may not be the reason. | 410 | 20.5% | 15.0% | 15.0% | "
        "15.0% |",
    ):
        assert row in plain_page, row
    notes = part_of(plain_page, "## The four notes", "## How much is known about a customer")
    assert (
        "The first note is the note of a yes, so it counts the customers with a yes once more."
    ) in notes
    assert "where a customer with a score in three weeks counts three times" in notes
    assert (
        "They are not results: this project shows nobody anything and sends nothing to anybody, "
        "so no note has been tried on a customer."
    ) in notes


# In one tested week five customers have a yes. The tables leave that count and its share
# empty, so the lowest and the highest share of a week cannot be named.
A_WEEK_WITH_FIVE_YES = score_world.changed(
    SECOND_LINE_FAILS, {score_world.SURE_YES: {"customers": 5, "buyers": 0}}, weeks={7}
)


def test_a_tested_week_that_is_not_shown_is_not_set_next_to_the_list():
    tables = tables_of(tested=A_WEEK_WITH_FIVE_YES)
    hidden = tables["discount_score_weekly"][7]
    assert hidden["yes_customers"] is None
    assert hidden["share_of_scored_customers_with_a_yes"] is None
    whole_page = final_page.render(tables, NO_RUN)
    page = in_one_line(whole_page)
    # The share with a yes of the list is not set next to weeks of which one is left out.
    assert "**Next to the weeks that were tested.**" not in page
    assert "in a single week" not in page
    # And neither is the note of a yes, which counts the same customers.
    notes = part_of(whole_page, "## The four notes", "## How much is known about a customer")
    assert (
        'For the note "Give the discount with their 12 products" the two cannot be set side by '
        "side, because a figure is not shown."
    ) in notes
    assert "| 1 | Give the discount together with their 12 products. | 410 | 20.5% |" in notes
    assert notes.count("not shown |") >= 2
    assert 'A figure that is "not shown" rests on a count of 1 to 9 customers.' in notes


# ----------------------------------------------------------------------------------------
# Who is on the list, and the order of the purchase model
# ----------------------------------------------------------------------------------------

# Lists on which a customer group has nobody.
NOBODY_IS_BACK = changed(ORDINARY, {F: {"group": 6}})
NOBODY_IS_NEW_OR_BACK = changed(ORDINARY, {D: {"group": 3}, F: {"group": 6}})
# Six customers are Back. With them the kinds behind them move up in the line: none of the
# 200 customers of the next kind has a yes any more, and all 384 of the last kind have one.
SIX_ARE_BACK = changed(ORDINARY, {F: {"customers": 6}, H: {"customers": 384}})
# A list of 15 customers, which only a test with the rule on small groups switched off can
# show. Ten of them stand in the top tenth, and the places 8 to 15 have a yes: three
# customers are in the top tenth and have a yes.
FIFTEEN: World = (
    Kind(7, group=1, part_2=20, pieces=30, own=12, together=0),
    Kind(8, group=6, part_2=100, pieces=2, own=1, together=4),
)


def test_who_is_on_the_list_is_said_with_the_groups_of_step_2b2(plain_page):
    who = part_of(plain_page, "## Who is on the list", "## The order of the purchase model")
    assert (
        '"Gone" and "No purchase yet" have nobody on the list. That follows from the rules and '
        "is no finding: a customer of these groups has not bought in the 52 weeks before the "
        "week."
    ) in who
    assert (
        "The other 740 customers of the customer file are not on the list. On 23 Sep 2020, 700 "
        'of them are in the group "Gone": their last purchase lies more than 52 weeks back. The '
        'other 40 are in the group "No purchase yet": the data holds no purchase of theirs.'
    ) in who
    for row in (
        "| Frequent | 120 | 6.0% |",
        "| Regular | 580 | 29.0% |",
        "| Occasional | 560 | 28.0% |",
        "| New | 150 | 7.5% |",
        "| Back | 90 | 4.5% |",
        "| Slipping away | 500 | 25.0% |",
        "| Gone | 0 | 0.0% |",
        "| No purchase yet | 0 | 0.0% |",
        "| **All groups** | 2,000 | 100.0% |",
    ):
        assert row in who, row
    assert "These sizes are no results of this step" in who
    assert "nobody on the list either" not in who
    short = part_of(plain_page, "## In short", "## The rules were written first")
    assert (
        "**2,000 customers are on the list**: everybody who bought at least one piece in the 52 "
        'weeks before 23 Sep 2020. The largest customer group among them is "Regular", with '
        "29.0%. Their number and the size of each group were known before the list was built, "
        "from the tables of earlier steps."
    ) in short


def test_a_group_that_nobody_of_the_list_is_in_is_named():
    assert (
        'The group "Back" has nobody on the list either: no customer is in that group on 23 '
        "Sep 2020."
    ) in page_of(NOBODY_IS_BACK)
    assert (
        'The groups "New" and "Back" have nobody on the list either: no customer is in those '
        "groups on 23 Sep 2020."
    ) in page_of(NOBODY_IS_NEW_OR_BACK)


def test_a_group_of_six_customers_is_not_shown_and_nothing_is_added_up():
    whole_page = final_page.render(tables_of(SIX_ARE_BACK), NO_RUN)
    who = part_of(whole_page, "## Who is on the list", "## The order of the purchase model")
    assert "| Back | not shown | not shown |" in who
    # A sum next to a part that is not shown would hand the reader that part.
    assert "All groups" not in who
    assert 'A figure that is "not shown" rests on a count of 1 to 9 customers.' in who
    answer = part_of(whole_page, "## The discount answer", "## The four notes")
    assert "| Back | not shown | not shown | not shown | 0 | 0 | |" in answer
    assert "| Slipping away | 584 | 384 | 65.8% | 350 | 350 | 100.0% |" in answer
    # With the rule on small groups switched off the six are written, so this test can fail.
    shown = final_page.render(tables_of(SIX_ARE_BACK, smallest_group=1), NO_RUN)
    who = part_of(shown, "## Who is on the list", "## The order of the purchase model")
    assert "| Back | 6 | 0.3% |" in who
    assert "| **All groups** | 2,000 | 100.0% |" in who
    assert "not shown" not in shown


def test_the_customers_who_are_not_on_the_list_are_counted_only_if_both_groups_are_shown():
    tables = tables_of()
    for row in tables["customer_moves"]:
        if row["later_group"] == NO_PURCHASE_YET:
            row["customers_of_the_later_group"] = None
    page = in_one_line(final_page.render(tables, NO_RUN))
    assert "customers of the customer file are not on the list" not in page
    assert '"Gone" and "No purchase yet" have nobody on the list.' in page


def test_the_order_is_said_with_numbers_that_follow_from_the_rule(plain_page):
    order = part_of(plain_page, "## The order of the purchase model", "## The discount answer")
    assert (
        "The list shows the place of a customer in that line and never the score itself: [step "
        "2.3](replay.md) judged the scores as an order of the customers, and found them less "
        "sure as chances."
    ) in order
    assert (
        "**The top tenth: 200 customers.** It is the first 10 of 100 equal parts of the line, "
        "as in steps 2.2 and 2.3. The number follows from the rule, so it says nothing about "
        "the customers."
    ) in order
    assert (
        '**The word "high": 1,000 customers, 50.0% of the list.** A customer has "high" if '
        'their part 1 is below 50, and "low" otherwise. That is the upper half of the line, so '
        "this number follows from the rule as well: it is exactly half of the list. A word for "
        "a half is coarse on purpose: the order is what was judged, and nothing finer than an "
        "order is claimed."
    ) in order
    assert (
        "**The customers to look up: 610.** Two views hold the customers that a person would "
        "look at first: those in the top tenth, and those with a yes. Nobody is in both: a yes "
        "needs a part 1 of 50 or more, which is the lower half of the line. The two views are "
        "about single customers, so they are not public."
    ) in order
    short = part_of(plain_page, "## In short", "## The rules were written first")
    assert (
        "**The order.** The purchase model puts the customers of the list in a line, the "
        "likeliest buyer first, and the list shows the place of each customer. 200 customers "
        "stand in the top tenth of the line, which is a tenth by the rule. The chance of buying "
        'is a word and never a percentage: "high" for the upper half of the line, and "low" for '
        "the rest."
    ) in short


def test_the_upper_half_of_the_line_is_said_exactly():
    exactly = "it is exactly half of the list"
    rounded_down = (
        "it is half of the list, rounded down, because the list has an odd number of customers"
    )
    more = (
        "it is more than half of the list, because customers with the same score of the model "
        "share a part 1, and some of them stand at the middle of the line"
    )
    assert final_page.upper_half_in_words(1_000, 2_000) == exactly
    assert final_page.upper_half_in_words(7, 15) == rounded_down
    assert final_page.upper_half_in_words(1_001, 2_000) == more
    assert final_page.upper_half_in_words(8, 15) == more
    # On a list of 15 customers, seven have a part 1 below 50.
    page = page_of(FIFTEEN, smallest_group=1)
    assert '**The word "high": 7 customers, 46.7% of the list.**' in page
    assert f"this number follows from the rule as well: {rounded_down}. A word for" in page
    # Customers who share a score of the model at the middle of the line all have "high".
    tables = tables_of()
    tables[TOTALS][0]["customers_with_a_high_chance"] = 1_010
    tables[TOTALS][0]["share_with_a_high_chance"] = 0.505
    page = in_one_line(final_page.render(tables, NO_RUN))
    assert '**The word "high": 1,010 customers, 50.5% of the list.**' in page
    assert f"this number follows from the rule as well: {more}. A word for" in page


def test_customers_in_both_look_up_views_are_said_to_be_in_both():
    page = page_of(FIFTEEN, smallest_group=1)
    assert "**The top tenth: 10 customers.**" in page
    assert (
        "**The customers to look up: 15.** Two views hold the customers that a person would "
        "look at first: those in the top tenth, and those with a yes. Some customers are in "
        "both. The two views are about single customers, so they are not public."
    ) in page
    assert "Nobody is in both" not in page


@pytest.mark.parametrize(
    ("customers", "top_tenth"),
    [
        (2_000, 200),
        (992_532, 99_260),
        (1_009, 109),
        (1_010, 110),
        (1_011, 110),
        (105, 15),
        (100, 10),
        (99, 10),
        (15, 10),
        (5, 5),
    ],
)
def test_the_top_tenth_is_the_first_ten_of_100_equal_parts(customers, top_tenth):
    assert final_page.top_tenth_of(customers) == top_tenth
    # Dealt out one by one: customer number n of the line stands in part n * 100 / customers.
    parts = [place * 100 // customers for place in range(customers)]
    assert sum(1 for part in parts if part < 10) >= top_tenth - 10


# ----------------------------------------------------------------------------------------
# The discount answer
# ----------------------------------------------------------------------------------------

# The upper half of the line is Frequent, and the lower half is Slipping away with a yes.
HALF_AND_HALF: World = (
    Kind(1_000, group=1, part_2=20, pieces=30, own=12, together=0),
    Kind(1_000, group=6, part_2=100, pieces=2, own=1, together=4),
)


def with_five_who_are_new(world: World, pieces: int = 30) -> World:
    """A world in which the last five of the customers who are New have a yes.

    They have a part 1 of 57 and a part 2 of 100, and much is known about them. Five is a
    count that no table shows.
    """
    return (
        *world[:D],
        replace(world[D], customers=world[D].customers - 5),
        replace(world[D], customers=5, part_2=100, pieces=pieces),
        *world[D + 1 :],
    )


# 415 customers have a yes, and five of them are New.
FIVE_WHO_ARE_NEW_HAVE_A_YES = with_five_who_are_new(ORDINARY)
# Five customers have a yes, and nobody else has one.
FIVE_HAVE_A_YES = with_five_who_are_new(NO_YES)


def test_the_answers_are_counted_and_set_next_to_the_tested_week(plain_page):
    answer = part_of(plain_page, "## The discount answer", "## The four notes")
    assert '**410 customers have the answer "give a discount"**, 20.5% of the list.' in answer
    assert (
        "The score on the list is the score that was tested in [step 3.3](discount_score.md): "
        "both parts, the line of 50 and the notes follow its unchanged rules, with the prices as "
        "they were known on the morning of 23 Sep 2020. The answer is never a percentage and "
        "never an amount."
    ) in answer
    assert (
        "**By customer group.** Step 3.3 counted the answers by customer group for one week, "
        "the week from 1 Jul 2020, with the groups of that day. The table and the chart set the "
        "list next to that week. The two are not the same groups of the same people: a customer "
        "can stand in another group twelve weeks later."
    ) in answer
    assert (
        'Of the customers of the list with a yes, 78.0% are in the group "Slipping away". In '
        "the week from 1 Jul 2020 of the test, 100.0% of the customers with a yes were in the "
        'group "Slipping away". On the list, the share with a yes is highest in the group '
        '"Back": 100.0% of its customers, among the groups whose share is shown. No customer of '
        'the groups "Frequent", "Regular", "Occasional" and "New" has a yes on the list.'
    ) in answer
    for row in (
        "| Frequent | 120 | 0 | 0.0% | 300 | 0 | 0.0% |",
        "| Regular | 580 | 0 | 0.0% | 200 | 0 | 0.0% |",
        "| Occasional | 560 | 0 | 0.0% | 150 | 0 | 0.0% |",
        "| New | 150 | 0 | 0.0% | 0 | 0 | |",
        "| Back | 90 | 90 | 100.0% | 0 | 0 | |",
        "| Slipping away | 500 | 320 | 64.0% | 350 | 350 | 100.0% |",
        "| Gone | 0 | 0 | | 0 | 0 | |",
        "| No purchase yet | 0 | 0 | | 0 | 0 | |",
    ):
        assert row in answer, row
    # The table has no row for all groups together, whatever is shown.
    assert "All groups" not in answer
    short = part_of(plain_page, "## In short", "## The rules were written first")
    assert '- **410 customers have the answer "give a discount"**, 20.5% of the list.' in short


def test_a_list_without_a_yes_says_so_and_names_no_group():
    whole_page = final_page.render(tables_of(NO_YES), NO_RUN)
    page = in_one_line(whole_page)
    nobody = '**No customer of the list has the answer "give a discount".**'
    assert nobody in part_of(whole_page, "## In short", "## The rules were written first")
    assert nobody in part_of(whole_page, "## The discount answer", "## The four notes")
    assert "customers have the answer" not in page
    assert "Of the customers of the list with a yes" not in page
    assert "On the list, the share with a yes is highest" not in page
    assert (
        'No customer of the groups "Frequent", "Regular", "Occasional", "New", "Back" and '
        '"Slipping away" has a yes on the list.'
    ) in page
    # What a yes is worth is said all the same: the answer is a column of the list.
    assert f"{nobody} {ONE_LINE_MISSED} {A_HINT}" in page
    # Nothing is said about how much is known of customers with a yes, because there are none.
    assert "**How much is known.**" not in page
    assert "Of the customers with a yes" not in page
    assert "A customer with a yes has the level" not in page
    known = part_of(whole_page, "## How much is known about a customer", "## The 12 products")
    assert "| **low**: 1 to 3 pieces | 540 | 27.0% | 0 | 0.0% | |" in known
    assert (
        "**The customers to look up: 200.** Two views hold the customers that a person would "
        "look at first: those in the top tenth, and those with a yes. Nobody is in both"
    ) in page


def test_one_group_without_a_yes_is_named_as_one_group():
    page = page_of(HALF_AND_HALF)
    assert 'No customer of the group "Frequent" has a yes on the list.' in page
    assert (
        'Of the customers of the list with a yes, 100.0% are in the group "Slipping away".'
    ) in page
    assert (
        'On the list, the share with a yes is highest in the group "Slipping away": 100.0% of '
        "its customers, among the groups whose share is shown."
    ) in page
    assert '**1,000 customers have the answer "give a discount"**, 50.0% of the list.' in page


def test_a_count_of_five_in_one_group_is_not_shown_and_not_worked_out():
    whole_page = final_page.render(tables_of(FIVE_WHO_ARE_NEW_HAVE_A_YES), NO_RUN)
    page = in_one_line(whole_page)
    answer = part_of(whole_page, "## The discount answer", "## The four notes")
    assert '**415 customers have the answer "give a discount"**, 20.8% of the list.' in answer
    assert "| New | 150 | not shown | not shown | 0 | 0 | |" in answer
    assert "All groups" not in answer
    # A group whose count is not shown is not said to have nobody with a yes.
    assert (
        'No customer of the groups "Frequent", "Regular" and "Occasional" has a yes on the list.'
    ) in answer
    # Much is known about the five, and their level leaves the count empty as well. The
    # shares of the customers with a yes are then not put into words.
    known = part_of(whole_page, "## How much is known about a customer", "## The 12 products")
    assert (
        "| **high**: 10 pieces or more | 705 | 35.2% | not shown | not shown | not shown |" in known
    )
    assert "| **low**: 1 to 3 pieces | 535 | 26.8% | 390 | 72.9% | 94.0% |" in known
    assert "Of the customers with a yes" not in known
    assert "more than half of the customers with a yes" not in known
    # The five are written nowhere, in no cell and in no sentence.
    assert " 5 customers" not in page
    assert small_counts_in_the_tables(whole_page) == []
    # With the rule on small groups switched off they are written, so this test can fail.
    shown = page_of(FIVE_WHO_ARE_NEW_HAVE_A_YES, smallest_group=1)
    assert "| New | 150 | 5 | 3.3% | 0 | 0 | |" in shown
    assert "| **high**: 10 pieces or more | 705 | 35.2% | 5 | 0.7% | 1.2% |" in shown


def test_a_list_with_five_customers_with_a_yes_does_not_give_the_five_away():
    tables = tables_of(FIVE_HAVE_A_YES)
    totals = tables[TOTALS][0]
    assert totals["customers_with_a_yes"] is None and totals["share_with_a_yes"] is None
    # The table of the totals still holds the number of the look-up views. Next to the top
    # tenth it would hand the reader the count that is left out, so the page does not write it.
    assert (totals["customers_in_top_tenth"], totals["customers_to_look_up"]) == (200, 205)
    whole_page = final_page.render(tables, NO_RUN)
    page = in_one_line(whole_page)
    not_shown = (
        '**How many customers have the answer "give a discount" is not shown**: it is a count '
        "of 1 to 9 customers."
    )
    assert not_shown in part_of(whole_page, "## In short", "## The rules were written first")
    assert not_shown in part_of(whole_page, "## The discount answer", "## The four notes")
    assert f"{not_shown} {ONE_LINE_MISSED} {A_HINT}" in page
    assert (
        "**The customers to look up.** Two views hold the customers that a person would look at "
        "first: those in the top tenth, and those with a yes. The two views are about single "
        "customers, so they are not public."
    ) in page
    assert "The customers to look up:" not in page
    assert "205" not in page
    assert "in both" not in page
    # Nothing is set next to the tested weeks, and nothing is said of the customers with a yes.
    assert "**Next to the weeks that were tested.**" not in page
    assert "**How much is known.**" not in page
    assert "Of the customers of the list with a yes" not in page
    assert "On the list, the share with a yes is highest" not in page
    assert "A customer with a yes has the level" not in page
    notes = part_of(whole_page, "## The four notes", "## How much is known about a customer")
    assert (
        "| 1 | Give the discount together with their 12 products. | not shown | not shown | "
        "22.5% | 10.0% | 35.0% |"
    ) in notes
    assert (
        'For the note "Give the discount with their 12 products" the two cannot be set side by '
        "side, because a figure is not shown."
    ) in notes
    known = part_of(whole_page, "## How much is known about a customer", "## The 12 products")
    assert "| **medium**: 4 to 9 pieces | 760 | 38.0% | 0 | 0.0% | not shown |" in known
    assert " 5 customers" not in page
    assert small_counts_in_the_tables(whole_page) == []


SMALL_COUNTS = {
    "five who are New have a yes": FIVE_WHO_ARE_NEW_HAVE_A_YES,
    "five customers have a yes": FIVE_HAVE_A_YES,
    "six are Back": SIX_ARE_BACK,
}


def small_counts_in_the_tables(page: str) -> list[list[str]]:
    """The rows of the tables of a page that hold a count of 1 to 9 in a cell.

    The first cell of a row is left out: it is a name, the number of a note or a place of
    a list.
    """
    return [
        cells
        for _, cells in score_world.cells_of_the_tables(page)
        if any(re.fullmatch(r"[1-9]", cell) for cell in cells[1:])
    ]


@pytest.mark.parametrize("world", SMALL_COUNTS.values(), ids=SMALL_COUNTS.keys())
def test_no_count_of_1_to_9_customers_is_written_on_the_page(world):
    page = final_page.render(tables_of(world), NO_RUN)
    assert "not shown" in page
    assert small_counts_in_the_tables(page) == []
    assert 'A figure that is "not shown" rests on a count of 1 to 9 customers.' in page
    # With the rule on small groups switched off such a count is written, so the test above
    # can fail.
    assert small_counts_in_the_tables(final_page.render(tables_of(world, smallest_group=1), NO_RUN))


def test_the_plain_page_leaves_nothing_out(plain_page):
    assert "not shown" not in plain_page
    assert small_counts_in_the_tables(plain_page) == []


# ----------------------------------------------------------------------------------------
# How much is known about a customer
# ----------------------------------------------------------------------------------------

# Much is known about every customer with a yes.
YES_IS_KNOWN_WELL = changed(ORDINARY, {F: {"pieces": 30}, G: {"pieces": 30}, H: {"pieces": 30}})
# Little is known about everybody.
LITTLE_IS_KNOWN = changed(ORDINARY, {place: {"pieces": 2} for place in range(len(ORDINARY))})
# Of the 1,000 customers with a yes, 300 have the level "high", 460 "medium" and 240 "low".
NO_LEVEL_HOLDS_HALF = changed(
    MANY_YES,
    {D: {"pieces": 2}, E: {"pieces": 5}, F: {"pieces": 3}, G: {"pieces": 5}, H: {"pieces": 30}},
)


def test_how_much_is_known_is_said_for_the_list_and_for_the_customers_with_a_yes(plain_page):
    known = part_of(plain_page, "## How much is known about a customer", "## The 12 products")
    assert (
        'Of all customers of the list, 35.0% have the level "high", 38.0% the level "medium" '
        'and 27.0% the level "low". Of the customers with a yes, 0.0% have the level "high", '
        '4.9% the level "medium" and 95.1% the level "low". So more than half of the customers '
        'with a yes have the level "low". A customer with a yes has the level "low" more often '
        "than a customer of the list in general: 95.1% against 27.0%."
    ) in known
    for row in (
        "| **high**: 10 pieces or more | 700 | 35.0% | 0 | 0.0% | 0.0% |",
        "| **medium**: 4 to 9 pieces | 760 | 38.0% | 20 | 2.6% | 4.9% |",
        "| **low**: 1 to 3 pieces | 540 | 27.0% | 390 | 72.2% | 95.1% |",
    ):
        assert row in known, row
    assert f"{LEFT_UNLOOKED_AT} The table shows that for the week of the list." in known
    short = part_of(plain_page, "## In short", "## The rules were written first")
    assert (
        "**How much is known.** The second part of the discount score is a share of the pieces "
        "that a customer bought, and a share of few pieces says little. A customer with a yes "
        'has the level "low" more often than a customer of the list in general: 95.1% against '
        "27.0%."
    ) in short


@pytest.mark.parametrize(
    ("world", "most_common", "the_low_level"),
    [
        (
            YES_IS_KNOWN_WELL,
            'So more than half of the customers with a yes have the level "high".',
            'A customer with a yes has the level "low" less often than a customer of the list '
            "in general: 0.0% against 7.5%.",
        ),
        (
            LITTLE_IS_KNOWN,
            'So more than half of the customers with a yes have the level "low".',
            'A customer with a yes has the level "low" as often as a customer of the list in '
            "general: 100.0%.",
        ),
        (
            NO_LEVEL_HOLDS_HALF,
            'So the level "medium" is the most common one among the customers with a yes, and '
            "it holds no more than half of them.",
            'A customer with a yes has the level "low" more often than a customer of the list '
            "in general: 24.0% against 12.0%.",
        ),
    ],
    ids=["known well", "little is known", "no level holds half"],
)
def test_the_levels_of_the_customers_with_a_yes_are_said_as_they_are(
    world, most_common, the_low_level
):
    whole_page = final_page.render(tables_of(world), NO_RUN)
    known = part_of(whole_page, "## How much is known about a customer", "## The 12 products")
    assert f"{most_common} {the_low_level}" in known
    short = part_of(whole_page, "## In short", "## The rules were written first")
    assert f"a share of few pieces says little. {the_low_level}" in short


def test_two_levels_that_are_level_at_the_top_are_not_called_the_most_common():
    # Half of the customers with a yes have the level "high" and half the level "low".
    world = changed(HALF_AND_HALF, {B: {"customers": 500}}) + (
        Kind(500, group=6, part_2=100, pieces=30, own=1, together=4),
    )
    page = page_of(world)
    assert (
        'Of the customers with a yes, 50.0% have the level "high", 0.0% the level "medium" and '
        '50.0% the level "low". A customer with a yes has the level "low" more often'
    ) in page
    assert "the most common one" not in page
    assert "more than half of the customers with a yes" not in page


# ----------------------------------------------------------------------------------------
# The 12 products
# ----------------------------------------------------------------------------------------

# The lists of the last kind of customers hold nine products.
NOT_EVERY_LIST_IS_FULL = changed(ORDINARY, {H: {"places": 9}})


def test_the_products_are_said_with_their_sources(plain_page):
    products = part_of(plain_page, "## The 12 products", "## The two models behind the list")
    full = (
        "Every list is full: the lists hold 24,000 products, 12 for each customer, and 96 "
        "different products stand on at least one list."
    )
    assert full in products
    assert (f"- **Every customer of the list has up to 12 products.** {full}") in part_of(
        plain_page, "## In short", "## The rules were written first"
    )
    assert (
        "Of all products on the lists, 37.9% are products that the customer had bought in the "
        '52 weeks before, 35.8% come from "Bought together" and 26.3% are best-sellers that the '
        "customer had not bought. On the lists of the live weeks it was 43.1%, 15.2% and 41.7%. "
        "The first place of a list holds a product bought before on 100.0% of the lists, and "
        "the last place on 6.0%. On the lists of the live weeks it was 91.2% and 0.0%."
    ) in products
    assert (
        "The two kinds of lists are not alike, so no conclusion is drawn from a difference "
        "between them: the lists of the live weeks belong to the buyers of a week, and the "
        "lists of the final list to everybody who bought in the 52 weeks before."
    ) in products
    for row in (
        "| 1 | 100.0% | 0.0% | 0.0% | 91.2% | 0.0% | 8.8% |",
        "| 6 | 35.0% | 50.0% | 15.0% | 53.7% | 14.7% | 31.6% |",
        "| 12 | 6.0% | 0.0% | 94.0% | 0.0% | 0.0% | 100.0% |",
    ):
        assert row in products, row
    assert (
        "No product is named on this page. The names stand on the list itself, which is not public."
    ) in products


def test_lists_that_are_not_full_are_said_to_be_so():
    whole_page = final_page.render(tables_of(NOT_EVERY_LIST_IS_FULL), NO_RUN)
    said = (
        "Not every list is full: the lists hold 23,100 products in 24,000 places, and 93 "
        "different products stand on at least one list."
    )
    assert said in part_of(whole_page, "## In short", "## The rules were written first")
    products = part_of(whole_page, "## The 12 products", "## The two models behind the list")
    assert said in products
    assert "Every list is full" not in in_one_line(whole_page)
    # The last three places are empty on 300 of the 2,000 lists.
    assert "| 9 | 6.0% | 57.0% | 37.0% |" in products
    assert "| 10 | 6.0% | 29.0% | 50.0% |" in products
    assert "| 12 | 6.0% | 0.0% | 79.0% |" in products


# ----------------------------------------------------------------------------------------
# The two models, and what the page cannot say
# ----------------------------------------------------------------------------------------


def test_each_model_of_the_list_stands_next_to_the_model_that_was_judged(plain_page):
    models = part_of(plain_page, "## The two models behind the list", "## What this page cannot")
    for row in (
        "| | The model of the list | The model that was judged |",
        f"| **The purchase model** | {THE_PURCHASE_MODEL} | {THE_PURCHASE_MODEL} |",
        "| The weeks it learned from | 18 Dec 2019 to 22 Sep 2020 | 25 Sep 2019 to 30 Jun 2020 |",
        "| Scored customers of those weeks, counted once for each week | 78,000 | 76,000 |",
        "| Of them bought in their week | 6,000 (7.7%) | 5,700 (7.5%) |",
        "| Scores it gave | 2,000, one for each customer of the list | 24,000, over 12 weeks |",
        "| **The product model** | LightGBM | LightGBM |",
        "| Buyers of those weeks, counted once for each week | 6,000 | 38,800 |",
        "| Their candidates | 260,000 | 1,275,680 |",
        "| Of them bought in the week | 2,000 (0.8%) | 20,180 (1.6%) |",
        "| Candidates it learned from | 28,000 | 145,730 |",
        "| Lists it made | 2,000, one for each customer of the list | 11,791, one for each "
        "buyer of each of 12 weeks |",
        "| Candidates those lists were picked from | 88,000 | 389,332 |",
    ):
        assert row in models, row
    assert models.count("| The weeks it learned from | 18 Dec 2019 to 22 Sep 2020 |") == 2
    assert (
        "the job reads its name and compares nothing" in models
        and "neither was tuned, compared or changed" in models
    )
    assert (
        "The two columns count other weeks, so their figures differ, and nothing is read from a "
        "difference."
    ) in models


IN_THAT_TIME = "weeks that the two models learned from"


@pytest.mark.parametrize(
    ("without_channel_1", "said"),
    [
        (
            judged_world.NO_CHANNEL_1,
            "Nothing was sold through sales channel 1 from 25 Mar 2020 to 28 Apr 2020, and five "
            "of the 40 weeks that the two models learned from lie in that time.",
        ),
        (
            (date(2020, 3, 25),),
            "Nothing was sold through sales channel 1 from 25 Mar 2020 to 31 Mar 2020, and one "
            "of the 40 weeks that the two models learned from lies in that time.",
        ),
        # A week before the 40 weeks, and no such week at all: nothing is said.
        ((date(2019, 10, 2),), ""),
        ((), ""),
    ],
    ids=["five weeks", "one week", "a week before the 40 weeks", "no such week"],
)
def test_the_weeks_without_sales_through_channel_1_are_counted(without_channel_1, said):
    whole_page = final_page.render(tables_of(without_channel_1=without_channel_1), NO_RUN)
    cannot = part_of(whole_page, "## What this page cannot say", "## What the owner")
    if said:
        assert (
            "**Anything for today.** The data ends in September 2020, after a year that was no "
            f"ordinary one. {said} The list shows a method and is no advice for today."
        ) in cannot
    else:
        assert IN_THAT_TIME not in cannot and "sales channel 1" not in cannot
        assert (
            "**Anything for today.** The data ends in September 2020, after a year that was no "
            "ordinary one. The list shows a method and is no advice for today."
        ) in cannot


def test_the_buyers_without_a_score_are_counted_only_if_they_are_shown():
    said = (
        "In the live weeks 9.1% of the buyers had no score, so they would not have stood on a "
        "list of their week."
    )
    tables = tables_of()
    assert said in in_one_line(final_page.render(tables, NO_RUN))
    tables["replay_weekly"][3]["buying_customers_not_scored"] = None
    page = in_one_line(final_page.render(tables, NO_RUN))
    assert "had no score" not in page
    assert "neither is somebody who buys for the first time in the week. - **Anything" in page


# ----------------------------------------------------------------------------------------
# A figure changed by hand stops the page
# ----------------------------------------------------------------------------------------

A_DAY, A_WEEK = timedelta(days=1), timedelta(days=7)
plus, turned_round, other_words = (
    score_world.plus,
    score_world.turned_round,
    score_world.other_words,
)


def instead(value: object) -> Callable[[object], object]:
    return lambda _: value


# The rows of the table by source: twelve places for each of the three sources.
def at(source: str, place: int) -> int:
    return LIST_PLACES * SOURCES.index(source) + place - 1


# A table, the place of a row in it, a column, and what is done to the figure.
CHANGES = [
    # The list in a few numbers.
    (TOTALS, 0, "week_start", plus(A_WEEK)),
    (TOTALS, 0, "customers", plus(1)),
    (TOTALS, 0, "customers", instead(None)),
    (TOTALS, 0, "customers_in_top_tenth", plus(1)),
    (TOTALS, 0, "customers_with_a_high_chance", plus(1)),
    # Fewer than the upper half of the line.
    (TOTALS, 0, "customers_with_a_high_chance", plus(-100)),
    (TOTALS, 0, "share_with_a_high_chance", plus(0.01)),
    (TOTALS, 0, "customers_with_a_yes", plus(1)),
    (TOTALS, 0, "share_with_a_yes", plus(0.01)),
    # More customers to look up than the two views can hold, and fewer than either of them.
    (TOTALS, 0, "customers_to_look_up", plus(1)),
    (TOTALS, 0, "customers_to_look_up", plus(-420)),
    (TOTALS, 0, "products_on_the_lists", plus(1)),
    (TOTALS, 0, "products_on_the_lists", plus(-1)),
    (TOTALS, 0, "products_on_the_lists", instead(None)),
    (TOTALS, 0, "different_products", instead(0)),
    (TOTALS, 0, "different_products", plus(24_000)),
    # The customer groups.
    (BY_GROUP, 0, "customer_group", other_words),
    (BY_GROUP, 0, "group_order", plus(1)),
    (BY_GROUP, 0, "customers", plus(1)),
    (BY_GROUP, 0, "share_of_customers", plus(0.01)),
    (BY_GROUP, 4, "customers_with_a_yes", plus(1)),
    (BY_GROUP, 5, "customers_with_a_yes", plus(-1)),
    (BY_GROUP, 5, "share_with_a_yes", plus(-0.01)),
    # Nobody who is Gone on the first day of the week is on the list.
    (BY_GROUP, 6, "customers", plus(10)),
    # The notes.
    (BY_NOTE, 0, "note", other_words),
    (BY_NOTE, 0, "note_order", plus(4)),
    (BY_NOTE, 0, "customers", plus(1)),
    (BY_NOTE, 1, "customers", plus(1)),
    (BY_NOTE, 1, "share_of_customers", plus(0.01)),
    # How much is known.
    (BY_KNOWLEDGE, 0, "how_much_we_know", other_words),
    (BY_KNOWLEDGE, 0, "knowledge_order", plus(1)),
    (BY_KNOWLEDGE, 0, "customers", plus(1)),
    (BY_KNOWLEDGE, 0, "share_of_customers", plus(0.01)),
    (BY_KNOWLEDGE, 0, "customers_with_a_yes", plus(701)),
    (BY_KNOWLEDGE, 2, "customers_with_a_yes", plus(-1)),
    (BY_KNOWLEDGE, 2, "share_with_a_yes", plus(-0.01)),
    # The sources of the products.
    (BY_SOURCE, 0, "source_name", other_words),
    (BY_SOURCE, 0, "source_order", plus(1)),
    (BY_SOURCE, 0, "place", plus(LIST_PLACES)),
    (BY_SOURCE, 0, "customers", plus(1)),
    (BY_SOURCE, 0, "customers_with_the_source", plus(-1)),
    (BY_SOURCE, 0, "share_of_customers", plus(-0.01)),
    # The two models of the list.
    (MODELS, 0, "week_start", plus(A_WEEK)),
    (MODELS, 0, "purchase_model", other_words),
    (MODELS, 0, "purchase_model_first_training_week", plus(A_WEEK)),
    (MODELS, 0, "purchase_model_last_training_week", plus(-A_WEEK)),
    (MODELS, 0, "purchase_model_training_weeks", plus(-1)),
    (MODELS, 0, "purchase_model_customer_weeks_that_bought", plus(80_000)),
    (MODELS, 0, "scored_customers", plus(1)),
    (MODELS, 0, "product_model", other_words),
    (MODELS, 0, "product_model_first_training_week", plus(A_WEEK)),
    (MODELS, 0, "product_model_last_training_week", plus(-A_WEEK)),
    (MODELS, 0, "product_model_training_weeks", plus(-1)),
    (MODELS, 0, "product_model_candidates_bought", plus(30_000)),
    (MODELS, 0, "product_model_candidates_learned_from", plus(300_000)),
    (MODELS, 0, "customers_with_a_list", plus(-1)),
    # Fewer candidates than products on the lists.
    (MODELS, 0, "candidates_of_the_lists", instead(23_999)),
    # The models that were judged, which the models of the list are set next to.
    ("replay_model", 0, "model", other_words),
    ("replay_model", 0, "training_weeks", plus(1)),
    ("replay_model", 0, "first_training_week", plus(A_WEEK)),
    ("replay_model", 0, "last_training_week", plus(A_WEEK)),
    ("judged_lists_model", 0, "model", other_words),
    ("judged_lists_model", 0, "training_weeks", plus(-1)),
    ("judged_lists_model", 0, "first_training_week", plus(-A_WEEK)),
    ("judged_lists_model", 0, "last_training_week", plus(-A_WEEK)),
    # The tables of the earlier steps that the list is set next to.
    ("customer_moves", 0, "customers_of_the_later_group", plus(1)),
    ("replay_weekly", 0, "week_start", plus(A_DAY)),
    ("discount_score_weekly", 0, "week_start", plus(A_DAY)),
    ("discount_score_by_group", 0, "customer_group", other_words),
    ("discount_score_by_note", 0, "note_order", plus(1)),
    ("discount_score", 0, "who", other_words),
    ("discount_score", 1, "who", other_words),
    ("judged_lists_by_source", 0, "source_name", other_words),
    ("judged_lists", 0, "list_name", other_words),
    # The week from 18 Dec 2019, the first of the 40 weeks that the two models learned from.
    ("kpi_weekly", 65, "week_start", plus(-1_000 * A_WEEK)),
]


@pytest.mark.parametrize(
    ("table", "row", "column", "change"),
    CHANGES,
    ids=[
        f"{table}-{row}-{column}-{number}" for number, (table, row, column, _) in enumerate(CHANGES)
    ],
)
def test_a_figure_changed_by_hand_stops_the_page(plain, table, row, column, change):
    tables = copy.deepcopy(plain)
    before = tables[table][row][column]
    tables[table][row][column] = change(before)
    assert tables[table][row][column] != before
    with pytest.raises(FindingsError):
        final_page.check_the_tables(tables)
    with pytest.raises(FindingsError):
        final_page.render(tables, NO_RUN)


def test_the_unchanged_tables_pass_and_so_does_a_copy(plain):
    final_page.check_the_tables(plain)
    final_page.check_the_tables(copy.deepcopy(plain))
    assert plain["kpi_weekly"][65]["week_start"] == LEARN_FROM[0] == date(2019, 12, 18)
    assert len(CHANGES) >= 75


def changed_in_step(plain: Tables, changes: list[tuple[str, int, dict]]) -> Tables:
    """The plain tables with several figures of a row changed together."""
    tables = copy.deepcopy(plain)
    for table, row, columns in changes:
        tables[table][row].update(columns)
    return tables


# Changes that keep every sum and every share right, so only one sentence can catch each.
CHANGES_THAT_ADD_UP = {
    "Each customer group of the list has the customers that step 2B.2 counted for the same day.": [
        (BY_GROUP, 0, {"customers": 110, "share_of_customers": 0.055}),
        (BY_GROUP, 1, {"customers": 590, "share_of_customers": 0.295}),
    ],
    "The first note is the note of the customers with a yes.": [
        (BY_NOTE, 0, {"customers": 400, "share_of_customers": 0.2}),
        (BY_NOTE, 1, {"customers": 490, "share_of_customers": 0.245}),
    ],
    "The three levels add up to the customers of the list, and to its customers with a yes.": [
        (BY_KNOWLEDGE, 1, {"customers_with_a_yes": 30, "share_with_a_yes": 30 / 760}),
    ],
    "A place of a list holds one product, from one source.": [
        (
            BY_SOURCE,
            at(BEST_SELLERS, 2),
            {"customers_with_the_source": 500, "share_of_customers": 0.25},
        ),
    ],
    "A list is filled from its first place on, so no place holds more products than the place "
    "before it.": [
        (
            BY_SOURCE,
            at(BOUGHT_TOGETHER, 5),
            {"customers_with_the_source": 1_000, "share_of_customers": 0.5},
        ),
    ],
    "The places add up to the products on the lists.": [
        (
            BY_SOURCE,
            at(BEST_SELLERS, LIST_PLACES),
            {"customers_with_the_source": 1_580, "share_of_customers": 0.79},
        ),
    ],
    "The look-up views hold the top tenth and the customers with a yes, and nobody else.": [
        (TOTALS, 0, {"customers_to_look_up": 2_001}),
    ],
    "Both models learned from the 40 weeks before the week of the list.": [
        (
            MODELS,
            0,
            {
                "purchase_model_first_training_week": LEARN_FROM[0] - A_WEEK,
                "purchase_model_last_training_week": LEARN_FROM[-1] - A_WEEK,
            },
        ),
    ],
    "The two models that were judged learned from the 40 weeks before the live weeks.": [
        (
            "replay_model",
            0,
            {
                "first_training_week": judged_world.WEEKS_OF_THE_MODEL[0] - A_WEEK,
                "last_training_week": judged_world.WEEKS_OF_THE_MODEL[-1] - A_WEEK,
            },
        ),
    ],
}


@pytest.mark.parametrize(
    ("said", "changes"), CHANGES_THAT_ADD_UP.items(), ids=range(len(CHANGES_THAT_ADD_UP))
)
def test_a_change_that_adds_up_is_caught_by_the_sentence_it_breaks(plain, said, changes):
    with pytest.raises(FindingsError) as stopped:
        final_page.check_the_tables(changed_in_step(plain, changes))
    assert said in str(stopped.value)


def test_a_missing_row_stops_the_page(plain):
    for table, row in (
        (TOTALS, 0),
        (BY_GROUP, 7),
        (BY_NOTE, 0),
        (BY_KNOWLEDGE, 2),
        (BY_SOURCE, 35),
        (MODELS, 0),
        ("replay_model", 0),
        ("judged_lists_model", 0),
        ("replay_weekly", 0),
        ("discount_score_weekly", 11),
        ("discount_score_by_group", 0),
        ("discount_score_by_note", 0),
        ("kpi_weekly", 65),
    ):
        tables = copy.deepcopy(plain)
        del tables[table][row]
        with pytest.raises(FindingsError):
            final_page.check_the_tables(tables)
    # A later group that the table of the moves does not hold.
    tables = copy.deepcopy(plain)
    tables["customer_moves"] = [
        row for row in tables["customer_moves"] if row["later_group"] != FREQUENT
    ]
    with pytest.raises(FindingsError):
        final_page.check_the_tables(tables)


def test_a_second_week_or_an_empty_list_stops_the_page(plain):
    tables = copy.deepcopy(plain)
    tables[TOTALS].append(dict(tables[TOTALS][0]))
    with pytest.raises(FindingsError):
        final_page.check_the_tables(tables)
    with pytest.raises(FindingsError):
        final_page.check_the_tables(tables_of(()))


# ----------------------------------------------------------------------------------------
# The page from what dbt builds on the made-up world of all tests
# ----------------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def built(built_world) -> Tables:
    """The tables that the page reads, as dbt built them on the shared made-up world."""
    database = built_world[0]
    with duckdb.connect(str(database), read_only=True) as connection:
        return {
            table.name: built_table(connection, table.name, ", ".join(table.keys))
            for table_set in final_page.TABLE_SETS_OF_THE_PAGE
            for table in table_set.tables
        }


def test_the_page_is_written_from_what_dbt_builds(built):
    final_page.check_the_tables(built)
    page = final_page.render(built, NO_RUN)
    assert [line for line in page.splitlines() if line.startswith("## ")] == HEADINGS
    assert page.count("![") == len(final_charts.CHARTS)
    assert "**The list has no test and no verdict.**" in page
    # The world is small, so its tables leave counts empty, and the page says so.
    assert "not shown" in page
    assert small_counts_in_the_tables(page) == []
    # The verdicts of the three earlier steps are those of the tables.
    text = in_one_line(page)
    for verdict in (
        final_page.verdict_of_the_replay(built),
        judged_lists.the_check(built).verdict,
        discount_score.the_check(built).verdict,
    ):
        assert f'said: "{verdict}"' in text
        assert f"**{verdict}** |" in text
    # One reading of a yes, whichever it is.
    assert sum(reading in text for reading in EVERY_READING_OF_A_YES) == 1


def test_the_tables_that_dbt_builds_carry_what_the_page_reads(built, plain):
    for table_set in final_page.TABLE_SETS_OF_THE_PAGE:
        for table in table_set.tables:
            assert built[table.name], table.name
    # The made-up tables of the list have the columns of the tables that dbt builds.
    for name in (TOTALS, BY_GROUP, BY_NOTE, BY_KNOWLEDGE, BY_SOURCE, MODELS):
        assert set(plain[name][0]) == set(built[name][0]), name
    assert [len(built[name]) for name in (TOTALS, BY_GROUP, BY_NOTE, BY_KNOWLEDGE)] == [1, 8, 4, 3]
    assert len(built[BY_SOURCE]) == len(SOURCES) * LIST_PLACES
    assert len(built[MODELS]) == 1
    # The tables of the replay and of the moves that are made up in this file hold only
    # columns that the real tables have.
    for name in ("replay_weekly", "replay_model", "customer_moves"):
        assert set(plain[name][0]) <= set(built[name][0]), name
    # On the made-up world the two models of the list are the ones that were judged.
    row = built[MODELS][0]
    assert row["purchase_model"] == built["replay_model"][0]["model"]
    assert row["product_model"] == built["judged_lists_model"][0]["model"]
    assert row["week_start"] == THE_WEEK


# ----------------------------------------------------------------------------------------
# The charts
# ----------------------------------------------------------------------------------------

WORLDS_TO_DRAW = {
    "ordinary": (ORDINARY, {}),
    "nobody has a yes": (NO_YES, {}),
    "many have a yes": (MANY_YES, {}),
    "five have a yes": (FIVE_HAVE_A_YES, {}),
    "five who are New have a yes": (FIVE_WHO_ARE_NEW_HAVE_A_YES, {}),
    "six are Back": (SIX_ARE_BACK, {}),
    "not every list is full": (NOT_EVERY_LIST_IS_FULL, {}),
    "little is known": (LITTLE_IS_KNOWN, {}),
    "fifteen customers": (FIFTEEN, {"smallest_group": 1}),
    "a tested week is not shown": (ORDINARY, {"tested": A_WEEK_WITH_FIVE_YES}),
    "hits are not shown": (ORDINARY, {"live": "HITS_NOT_SHOWN"}),
}


@pytest.mark.parametrize(("world", "others"), WORLDS_TO_DRAW.values(), ids=WORLDS_TO_DRAW.keys())
def test_every_chart_is_drawn_whatever_the_tables_say(world, others, tmp_path):
    files = final_charts.draw_all(tables_of(world, **others), tmp_path)
    assert sorted(file.stem for file in files) == sorted(
        chart.__name__ for chart in final_charts.CHARTS
    )
    for file in files:
        content = file.read_bytes()
        assert content.startswith(PNG_START)
        # The width of a PNG picture stands in bytes 16 to 19.
        assert int.from_bytes(content[16:20], "big") == final_charts.WIDTH_IN_DOTS


def test_the_charts_are_drawn_from_what_dbt_builds(built, tmp_path):
    files = final_charts.draw_all(built, tmp_path)
    assert len(files) == len(final_charts.CHARTS)
    assert all(file.read_bytes().startswith(PNG_START) for file in files)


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
    )
    folders = [module.FOLDER for module in others] + [final_charts.FOLDER]
    assert len(set(folders)) == len(others) + 1
    assert final_charts.FOLDER.parent == FINAL_LIST.folder
    names = {chart.__name__ for chart in final_charts.CHARTS}
    assert len(names) == len(final_charts.CHARTS) == 5
    for other in others:
        assert not names & {chart.__name__ for chart in other.CHARTS}


def test_the_same_tables_give_the_same_pictures(plain, tmp_path):
    first = final_charts.draw_all(plain, tmp_path / "first")
    second = final_charts.draw_all(plain, tmp_path / "second")
    for one, other in zip(first, second, strict=True):
        assert one.read_bytes() == other.read_bytes(), one.name


# ----------------------------------------------------------------------------------------
# Small things
# ----------------------------------------------------------------------------------------


def test_names_and_weeks_are_written_in_words():
    assert final_page.quoted(["a"]) == '"a"'
    assert final_page.quoted(["a", "b"]) == '"a" and "b"'
    assert final_page.quoted(["a", "b", "c"]) == '"a", "b" and "c"'
    assert final_page.from_to(LEARN_FROM[0], LEARN_FROM[-1]) == "18 Dec 2019 to 22 Sep 2020"
    assert final_page.LAST_DAY_OF_THE_DATA == date(2020, 9, 22)
    assert final_page.LAST_DAY_OF_THE_WEEK == date(2020, 9, 29)
    assert list(final_page.LEARNED_FROM) == LEARN_FROM
    assert len(LEARN_FROM) == LEARNS_FROM_WEEKS == 40


def test_shares_that_differ_are_never_written_as_the_same_number():
    assert final_page.told_apart(0.12, 0.13) == ["12.0%", "13.0%"]
    # With one digit both would read "12.3%", so a second digit is written.
    assert final_page.told_apart(0.1231, 0.1234) == ["12.31%", "12.34%"]
    assert final_page.told_apart(0.5, 0.5) == ["50.0%", "50.0%"]


def test_a_count_stands_with_its_share_where_the_share_can_be_taken():
    assert final_page.with_its_share(6_000, 78_000) == "6,000 (7.7%)"
    assert final_page.with_its_share(0, 78_000) == "0 (0.0%)"
    assert final_page.with_its_share(0, 0) == "0"


def test_the_command_writes_the_page_and_draws_the_charts(monkeypatch, tmp_path, plain, capsys):
    (tmp_path / "docs").mkdir()
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(final_page, "saved_tables", lambda: (plain, NO_RUN))
    assert final_page.main() == 0
    assert (tmp_path / final_page.PAGE).read_text(encoding="utf-8") == final_page.render(
        plain, NO_RUN
    )
    drawn = sorted(path.name for path in (tmp_path / final_charts.FOLDER).iterdir())
    assert drawn == sorted(f"{chart.__name__}.png" for chart in final_charts.CHARTS)
    assert "Drew 5 charts" in capsys.readouterr().out
    # Tables that do not fit together stop the command before anything is written.
    (tmp_path / final_page.PAGE).unlink()
    wrong = copy.deepcopy(plain)
    wrong[TOTALS][0]["customers_with_a_yes"] += 1
    monkeypatch.setattr(final_page, "saved_tables", lambda: (wrong, NO_RUN))
    assert final_page.main() == 1
    assert not (tmp_path / final_page.PAGE).exists()
    assert capsys.readouterr().out.startswith("Stopped: ")


# ----------------------------------------------------------------------------------------
# The page in the repository, and the saved tables it is written from
# ----------------------------------------------------------------------------------------
#
# Everything from here on was added after the tables had been printed, so these tests know
# the totals of the list. They hold three things together: the saved tables, the page that
# the code writes from them, and the pages typed by hand that repeat a figure of the step.

PAGE = ROOT / final_page.PAGE
SAVED = ROOT / FINAL_LIST.folder
CHARTS = ROOT / final_charts.FOLDER
# The heading on the decisions page under which everything is listed that was noticed
# about the list, or changed on its page, after its totals were known.
WHAT_HAPPENED = final_page.WHAT_HAPPENED
# Where the part of this step ends on the decisions page: with the first words of the part
# on the next step.
AFTER_THE_STEP = "**Step 5.2: one table with every test of the project and its outcome.**"
# And where it ends in the status of CLAUDE.md: with the line on that next step.
AFTER_IN_THE_STATUS = "step 5.2 (one table with every test of the project and its outcome"
# The run that printed the tables of this step for the first time. A later step prints all
# tables again, and the saved tables then name that later run. The decisions page tells
# what happened when the final list was built, so it keeps naming this one.
FIRST_PRINT = "52549811499"
# The checks that GitHub ran on the commit with the code of the page. The tables were
# printed while these checks were still running, and the decisions page says how they ended.
CHECKS_ON_THE_CODE_OF_THE_PAGE = "52549803516"
ROWS_OF_THE_TABLES = {
    TOTALS: 1,
    BY_GROUP: 8,
    BY_NOTE: 4,
    BY_KNOWLEDGE: 3,
    BY_SOURCE: 36,
    MODELS: 1,
}
# The columns of the six saved tables that count customers.
PEOPLE_COLUMNS = {
    TOTALS: (
        "customers",
        "customers_in_top_tenth",
        "customers_with_a_high_chance",
        "customers_with_a_yes",
        "customers_to_look_up",
    ),
    BY_GROUP: ("customers", "customers_with_a_yes"),
    BY_NOTE: ("customers",),
    BY_KNOWLEDGE: ("customers", "customers_with_a_yes"),
    BY_SOURCE: ("customers", "customers_with_the_source"),
    MODELS: ("scored_customers", "customers_with_a_list"),
}
# The one group whose customers with a yes the rule on small groups does not show.
GROUP_WITH_HIDDEN_YES = REGULAR
# A percentage, or a count with a comma: the figures that a page typed by hand may repeat
# only if they stand on the page of the step.
FIGURE = score_world.FIGURE
place_of, piece_of, text_of = score_world.place_of, score_world.piece_of, score_world.text_of
percent, width_and_height = score_world.percent, score_world.width_and_height
# Two figures of the pages typed by hand are no totals of the list, and each stands where
# it belongs: how many GiB BigQuery reads for free in a month, and how many customers the
# job of the products takes at a time, which is a setting of that job.
FROM_ELSEWHERE = {
    "docs/decisions.md": {"1,024": "docs/result_tables.md"},
    "docs/result_tables.md": {"100,000": "docs/decisions.md"},
}
# The head of the paragraph on the final list on the front page, and the head of the
# paragraph that follows it since 30 Dec 2026: the one on the design of a test, which uses
# the customers of the list as stand-ins and has figures of its own.
ON_THE_FRONT_PAGE = "**The final list puts the three answers into one table.**"
AFTER_IT_ON_THE_FRONT_PAGE = (
    "**Only a test can say what a discount changes, and its design is one page.**"
)
NO_VERDICT = "The list has no test and no verdict"
PASSED_ONE_AND_MISSED_ONE = "passed one of its two pass lines and missed the other"


@pytest.fixture(scope="module")
def saved() -> tuple[Tables, str]:
    """The six sets of saved tables together, as the page reads them, and their run."""
    tables, runs = {}, set()
    for table_set in final_page.TABLE_SETS_OF_THE_PAGE:
        answers, run = saved_answers(table_set, ROOT / table_set.folder)
        tables.update(answers)
        runs.add(run)
    assert len(runs) == 1, "the saved tables come from different runs"
    return tables, runs.pop()


@pytest.fixture(scope="module")
def real_page() -> str:
    return PAGE.read_text(encoding="utf-8")


def the_row(tables: Tables, name: str) -> dict:
    """The one row of a saved table that has one row."""
    rows = tables[name]
    assert len(rows) == 1, name
    return rows[0]


def of_the_weeks(tables: Tables) -> SimpleNamespace:
    """The shares with a yes and the shares of the notes in the 12 live weeks of step 3.3,
    worked out here from the saved counts of that step."""
    weeks = tables["discount_score_weekly"]
    assert len(weeks) == LIVE_WEEKS
    scored = {week["week_start"]: week["scored_customers"] for week in weeks}
    yes = [Fraction(week["yes_customers"], week["scored_customers"]) for week in weeks]
    yes_of_all = Fraction(sum(week["yes_customers"] for week in weeks), sum(scored.values()))
    notes: dict[int, list[Fraction]] = {number: [] for number in range(1, len(NOTES) + 1)}
    counts = dict.fromkeys(notes, 0)
    for row in tables["discount_score_by_note"]:
        notes[row["note_order"]].append(Fraction(row["customers"], scored[row["week_start"]]))
        counts[row["note_order"]] += row["customers"]
    assert all(len(shares) == LIVE_WEEKS for shares in notes.values())
    assert sum(counts.values()) == sum(scored.values())
    return SimpleNamespace(
        yes=yes,
        yes_of_all=yes_of_all,
        notes=notes,
        notes_of_all={
            number: Fraction(count, sum(scored.values())) for number, count in counts.items()
        },
    )


def as_percent(value: Fraction) -> str:
    """A share as the pages write it."""
    return f"{100 * float(value):.1f}%"


def test_the_saved_tables_are_complete_and_unchanged(saved):
    tables, run = saved
    assert run.isdigit()
    names = [table.name for table in FINAL_LIST.tables]
    assert names == list(ROWS_OF_THE_TABLES)
    assert set(tables) >= set(names)
    files = sorted(path.name for path in SAVED.iterdir() if path.is_file())
    assert files == sorted([SOURCE_FILE, *(f"{name}.csv" for name in names)])
    for name, rows in ROWS_OF_THE_TABLES.items():
        assert len(tables[name]) == rows, name
    # The rows carry the names of the project, in their order.
    assert tuple(row["customer_group"] for row in tables[BY_GROUP]) == GROUPS
    assert tuple(row["note"] for row in tables[BY_NOTE]) == NOTES
    assert tuple(row["how_much_we_know"] for row in tables[BY_KNOWLEDGE]) == KNOWLEDGE
    assert [(row["source_name"], row["place"]) for row in tables[BY_SOURCE]] == [
        (source, place) for source in SOURCES for place in range(1, LIST_PLACES + 1)
    ]
    assert tables[TOTALS][0]["week_start"] == tables[MODELS][0]["week_start"] == THE_WEEK
    # The tables pass the checks of the page, and their columns are those of the made-up
    # tables that every other test of this file uses.
    final_page.check_the_tables(tables)
    made_up = tables_of()
    for name in ROWS_OF_THE_TABLES:
        assert list(tables[name][0]) == list(made_up[name][0]), name


def test_a_number_changed_by_hand_in_a_saved_table_is_noticed(saved, tmp_path):
    folder = tmp_path / "copy"
    shutil.copytree(SAVED, folder, ignore=shutil.ignore_patterns("charts"))
    assert saved_answers(FINAL_LIST, folder)[1].isdigit()
    # One customer more with a yes.
    yes = saved[0][TOTALS][0]["customers_with_a_yes"]
    file = folder / f"{TOTALS}.csv"
    text = file.read_text(encoding="utf-8")
    assert text.count(f",{yes},") == 1
    file.write_text(text.replace(f",{yes},", f",{yes + 1},"), encoding="utf-8")
    with pytest.raises(AnswersError, match=rf"{TOTALS}\.csv was changed"):
        saved_answers(FINAL_LIST, folder)


def test_the_page_is_exactly_what_the_code_writes_from_the_saved_tables(saved, real_page):
    """If this fails, run: uv run python -m retail.reports.final_page"""
    tables, run = saved
    assert final_page.render(tables, run) == real_page
    # The code reads the same tables by itself, from where they are saved.
    its_tables, its_run = final_page.saved_tables()
    assert its_run == run
    assert {name: its_tables[name] for name in ROWS_OF_THE_TABLES} == {
        name: tables[name] for name in ROWS_OF_THE_TABLES
    }


def test_who_is_on_the_list_was_known_before_the_list_was_built(saved, real_page):
    """The number of customers of the list and the size of each group follow from the
    rules, and saved tables of steps 1.2 and 2B.2 showed them before the build. So they
    are no results of this step, and the pages say so."""
    tables, _ = saved
    totals = the_row(tables, TOTALS)
    customers = totals["customers"]
    # Step 1.2, question 6: the customers who bought in year 2 of the data, which is the
    # 52 weeks before the week of the list.
    across = {row["customer_group"]: row["customers"] for row in tables["customers_across_years"]}
    in_year_2 = [count for name, count in across.items() if not name.startswith("Lost")]
    assert (len(across), len(in_year_2)) == (3, 2)
    assert sum(in_year_2) == customers
    # Step 2B.2: the groups of its later day, which is the first day of the week of the list.
    later = {
        row["later_group"]: row["customers_of_the_later_group"] for row in tables["customer_moves"]
    }
    assert set(later) == set(GROUPS)
    on_the_list = {row["customer_group"]: row["customers"] for row in tables[BY_GROUP]}
    for group in GROUPS:
        if group in (GONE, NO_PURCHASE_YET):
            assert on_the_list[group] == 0 < later[group], group
        else:
            assert on_the_list[group] == later[group] > 0, group
    assert sum(on_the_list.values()) == customers
    # The rules named these numbers before the build, and the build gave them.
    rules = rules_of_the_step()
    for count in (customers, later[GONE] + later[NO_PURCHASE_YET]):
        assert whole(count) in rules
    for group in GROUPS[:6]:
        assert whole(on_the_list[group]) in rules, group
    top = totals["customers_in_top_tenth"]
    assert top == final_page.top_tenth_of(customers)
    assert f"{whole(top)} of the {whole(customers)} customers" in rules
    # The page says who is not on the list, with the two groups of step 2B.2.
    assert (
        f"The other {whole(later[GONE] + later[NO_PURCHASE_YET])} customers of the customer "
        f"file are not on the list. On 23 Sep 2020, {whole(later[GONE])} of them are in the "
        f'group "Gone": their last purchase lies more than 52 weeks back. The other '
        f'{whole(later[NO_PURCHASE_YET])} are in the group "No purchase yet"'
    ) in in_one_line(real_page)


def test_the_totals_of_the_saved_tables_fit_together(saved, real_page):
    """Every total of the list, counted here a second time from the other saved tables."""
    tables, _ = saved
    totals = the_row(tables, TOTALS)
    customers, yes = totals["customers"], totals["customers_with_a_yes"]
    top, high = totals["customers_in_top_tenth"], totals["customers_with_a_high_chance"]
    # The upper half of the line has the word "high": one customer more than half, because
    # customers with the same score of the model share a part 1.
    assert customers < 2 * high <= customers + 2
    # Nobody is both in the top tenth and a customer with a yes.
    assert totals["customers_to_look_up"] == top + yes
    # Every customer has exactly one note, and the first note is the note of a yes.
    notes = [row["customers"] for row in tables[BY_NOTE]]
    assert sum(notes) == customers and notes[0] == yes
    # Every customer has exactly one level of "how much we know".
    levels = tables[BY_KNOWLEDGE]
    assert sum(row["customers"] for row in levels) == customers
    assert sum(row["customers_with_a_yes"] for row in levels) == yes
    # Every list is full: each place of a list has a product for every customer, from
    # exactly one of the three sources.
    for place in range(1, LIST_PLACES + 1):
        rows = [row for row in tables[BY_SOURCE] if row["place"] == place]
        assert [row["source_name"] for row in rows] == list(SOURCES)
        assert all(row["customers"] == customers for row in rows), place
        assert sum(row["customers_with_the_source"] for row in rows) == customers, place
    assert totals["products_on_the_lists"] == LIST_PLACES * customers
    assert 0 < totals["different_products"] < totals["products_on_the_lists"]
    # Both models gave every customer of the list what they were to give.
    models = the_row(tables, MODELS)
    assert models["scored_customers"] == models["customers_with_a_list"] == customers
    assert models["purchase_model_training_weeks"] == LEARNS_FROM_WEEKS
    assert models["product_model_training_weeks"] == LEARNS_FROM_WEEKS
    # The page gives the totals in these words.
    text = in_one_line(real_page)
    for words in (
        f"**{whole(customers)} customers are on the list**",
        f'**{whole(yes)} customers have the answer "give a discount"**, '
        f"{percent(yes, customers)} of the list.",
        f"**The top tenth: {whole(top)} customers.**",
        f'**The word "high": {whole(high)} customers, {percent(high, customers)} of the list.**',
        f"**The customers to look up: {whole(totals['customers_to_look_up'])}.** ",
        f"Every list is full: the lists hold {whole(totals['products_on_the_lists'])} products, "
        f"{LIST_PLACES} for each customer, and {whole(totals['different_products'])} different "
        "products stand on at least one list.",
    ):
        assert words in text, words


def test_the_list_stands_next_to_the_tested_weeks_as_the_saved_tables_show(saved, real_page):
    """The page sets the list next to the 12 live weeks of step 3.3 and says where the list
    lies. Worked out here a second time, in fractions."""
    tables, _ = saved
    totals = the_row(tables, TOTALS)
    weeks = of_the_weeks(tables)
    on_the_list = Fraction(totals["customers_with_a_yes"], totals["customers"])
    assert min(weeks.yes) < on_the_list < max(weeks.yes)
    text = in_one_line(real_page)
    assert (
        f"On the list, {as_percent(on_the_list)} of the customers have a yes. In the 12 live "
        f"weeks of the test it was {as_percent(weeks.yes_of_all)} of the scored customers over "
        f"all weeks together, and from {as_percent(min(weeks.yes))} to "
        f"{as_percent(max(weeks.yes))} in a single week. So the share of the list lies within "
        "what the single weeks of the test showed."
    ) in text
    # The four notes: the second lies below every single week, the third above every
    # single week, and the other two within what the weeks showed.
    where = {}
    for row in tables[BY_NOTE]:
        share = Fraction(row["customers"], totals["customers"])
        of_a_week = weeks.notes[row["note_order"]]
        where[row["note_order"]] = (
            "below" if share < min(of_a_week) else "above" if share > max(of_a_week) else "within"
        )
    assert where == {1: "within", 2: "below", 3: "above", 4: "within"}
    sentences = dict(zip(range(1, len(NOTES) + 1), NOTES, strict=True))
    assert (
        f'The share of the note "{sentences[3]}" on the list lies above that of every single '
        f'live week of the test. The share of the note "{sentences[2]}" on the list lies below '
        f'that of every single live week of the test. For the notes "{sentences[1]}" and '
        f'"{sentences[4]}" it lies within what the single live weeks showed.'
    ) in text
    assert "No cause is named for a difference, and none is looked for" in text


def test_no_saved_count_is_a_count_of_1_to_9_customers(saved):
    tables, _ = saved
    for table in FINAL_LIST.tables:
        rows = tables[table.name]
        names = list(rows[0])
        as_rows = [tuple(row[name] for name in names) for row in rows]
        check_table(table, names, as_rows, SMALLEST_GROUP)
    # Every count of customers that is shown is nobody or far from small.
    shown = [
        row[column]
        for name, columns in PEOPLE_COLUMNS.items()
        for row in tables[name]
        for column in columns
        if row[column] is not None
    ]
    # All of them: the totals, the groups, the notes, the levels, the sources at each place
    # and the two models, less the one count that is hidden.
    assert len(shown) == 5 + 16 + 4 + 6 + 72 + 2 - 1
    assert all(count == 0 or count >= SMALLEST_GROUP for count in shown)
    # The page on the result tables gives the smallest of them.
    smallest = min(count for count in shown if count)
    assert smallest == 137
    assert (
        f"Every other count of customers in the six tables is nobody or at least {smallest}."
    ) in what_the_pages_typed_by_hand_say()["docs/result_tables.md"]
    assert (
        f"Every other count of customers in the six tables is nobody or at least {smallest}."
    ) in what_the_pages_typed_by_hand_say()["CLAUDE.md"]


def empty_cells(tables: Tables) -> set[tuple[str, object, str]]:
    """Every cell of the six saved tables that holds nothing: table, row and column."""
    keys = {
        TOTALS: lambda row: row["week_start"],
        BY_GROUP: lambda row: row["customer_group"],
        BY_NOTE: lambda row: row["note_order"],
        BY_KNOWLEDGE: lambda row: row["how_much_we_know"],
        BY_SOURCE: lambda row: (row["source_name"], row["place"]),
        MODELS: lambda row: row["week_start"],
    }
    return {
        (name, keys[name](row), column)
        for name in ROWS_OF_THE_TABLES
        for row in tables[name]
        for column, value in row.items()
        if value is None
    }


def test_the_empty_cells_are_the_ones_that_the_pages_name(saved):
    """One count is left empty by the rule on small groups, with the share that rests on
    it. The other empty cells have nothing to count."""
    tables, _ = saved
    # Nothing to take a share of: two groups have nobody on the list.
    without_a_customer = {
        (BY_GROUP, row["customer_group"], "share_with_a_yes")
        for row in tables[BY_GROUP]
        if row["customers"] == 0
    }
    assert {group for _, group, _ in without_a_customer} == {GONE, NO_PURCHASE_YET}
    # Left empty by the rule on small groups.
    hidden = {
        (BY_GROUP, GROUP_WITH_HIDDEN_YES, column)
        for column in ("customers_with_a_yes", "share_with_a_yes")
    }
    assert empty_cells(tables) == without_a_customer | hidden
    # The pages typed by hand name exactly this count, in words.
    pieces = what_the_pages_typed_by_hand_say()
    assert "the Regular customers with a yes" in pieces["docs/decisions.md"]
    assert (
        "The rule on small groups hides one count of the six tables, with the share that "
        "rests on it: the Regular customers with a yes, in `final_list_by_group`."
    ) in pieces["docs/result_tables.md"]
    assert "how many Regular customers of the list have a yes" in pieces["CLAUDE.md"]


def cells_of_the_tables(page: str) -> list[list[str]]:
    """The rows of every table of a page, each as its cells."""
    return [
        [cell.strip() for cell in line.strip().strip("|").split("|")]
        for line in page.splitlines()
        if line.startswith("|") and not line.startswith("| ---")
    ]


def test_one_number_can_be_worked_out_and_no_page_writes_it(saved, real_page):
    """The rule on small groups looks at each count by itself. One number that the tables
    leave empty follows from the rows around it. The decisions page and the status say so
    in words, and the stricter rule that would close the gap waits for the owner. This
    test holds the gap in view. It does not write the number, and neither does any page."""
    tables, _ = saved
    # The Regular customers with a yes: the customers with a yes of the whole list, which
    # the table of the totals shows, less the seven other groups.
    groups = tables[BY_GROUP]
    others = [
        row["customers_with_a_yes"]
        for row in groups
        if row["customer_group"] != GROUP_WITH_HIDDEN_YES
    ]
    assert len(others) == len(GROUPS) - 1 and None not in others
    regular_with_a_yes = the_row(tables, TOTALS)["customers_with_a_yes"] - sum(others)
    assert 0 < regular_with_a_yes < SMALLEST_GROUP
    # No table of the page shows a count of 1 to 9. The page says "not shown" in the two
    # cells of the list that rest on the hidden count, and in the two of the tested week
    # that step 3.3 left empty for the same group.
    assert small_counts_in_the_tables(real_page) == []
    not_shown = [cells for cells in cells_of_the_tables(real_page) if "not shown" in cells]
    assert len(not_shown) == 1
    assert not_shown[0][0] == GROUP_WITH_HIDDEN_YES
    assert not_shown[0].count("not shown") == 4
    regular = next(row for row in groups if row["customer_group"] == GROUP_WITH_HIDDEN_YES)
    assert not_shown[0][1] == whole(regular["customers"])
    assert real_page.count("not shown") == 4 + 1
    assert 'A figure that is "not shown" rests on a count of 1 to 9 customers.' in real_page
    # The pages typed by hand say that the gap is there, and leave the number out.
    pieces = what_the_pages_typed_by_hand_say()
    assert (
        "**One number can be worked out from the public tables, though no table shows it.**"
    ) in pieces["docs/decisions.md"]
    assert "The number is written on no page" in pieces["docs/decisions.md"]
    assert (
        "**One number can be worked out from the public tables, though no table shows it:**"
    ) in pieces["CLAUDE.md"]
    assert "Never write that number on a page." in pieces["CLAUDE.md"]
    assert "it is written on no page" in pieces["docs/result_tables.md"]


def test_every_chart_of_the_page_is_in_the_repository(saved, tmp_path, real_page):
    drawn = final_charts.draw_all(saved[0], tmp_path)
    names = sorted(path.name for path in drawn)
    assert len(names) == 5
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
    for table in FINAL_LIST.tables:
        assert f"/{table.name}.csv)" in real_page and f"/{table.name}.sql)" in real_page
    # Every link to the outside is a commit or a run of this project.
    assert all(target.startswith(f"{final_page.REPOSITORY}/") for target in outside)


def test_the_real_page_says_that_the_rules_came_first(saved, real_page):
    for commit in (final_page.RULES_COMMIT, final_page.PAGE_CODE_COMMIT):
        assert re.fullmatch(r"[0-9a-f]{40}", commit)
        assert real_page.count(f"/commit/{commit})") == 1
    for run in (final_page.FIRST_TRIAL, final_page.FIRST_BUILD, saved[1]):
        assert run.isdigit()
        assert f"/actions/runs/{run})" in real_page
    # No commit lies between the rules and the build, so the page names two commits: the
    # one with the rules and the one with the code of the page.
    assert final_page.COMMITS_BETWEEN == ()
    assert real_page.count("/commit/") == 2
    text = in_one_line(real_page)
    assert "Their log shows counts only, and nobody looked at the tables of that trial." in text
    assert "Then the list was built once from the full data" in text
    assert "No rule, limit, word or note was changed because of a total." in text
    assert (
        "The code that writes this page was pushed before any total of the list was printed"
    ) in text
    assert "This paragraph was added afterwards, because a commit cannot name itself." in text
    # The page sends its reader to the list of what happened after the totals were known,
    # so that list has to exist.
    assert f'under "{WHAT_HAPPENED}"' in text
    decisions = in_one_line((ROOT / "docs" / "decisions.md").read_text(encoding="utf-8"))
    assert decisions.count(f"**{WHAT_HAPPENED}.**") == 1


def test_the_real_page_has_its_parts_and_says_what_the_list_is_not(real_page):
    headings = [line for line in real_page.splitlines() if line.startswith("## ")]
    assert headings == HEADINGS
    text = in_one_line(real_page)
    assert f"**{NO_VERDICT}.**" in text
    assert "H&M has no part in it. The project sends nothing to anybody" in text
    assert ONE_LINE_MISSED in text
    assert "Nothing in H&M's data can show that a discount works." in text
    assert '"The model holds up in the replay"' in text
    assert '"The ranked list holds up on the live weeks"' in text
    assert f'"{DOES_NOT_PASS}"' in text
    assert "**Neither model of the list was itself judged.**" in text
    # No customer and no product is named, and no number of either is written.
    assert "Customer A" not in text
    assert not re.search(r"\b[0-9a-f]{64}\b", text)
    # No line is longer than the others of the project, unless it is a picture, one link or
    # one row of a table that cannot be broken.
    for line in real_page.splitlines():
        if len(line) > 100:
            assert line.startswith(("|", "![")) or " " not in line.strip(), line


# The pages typed by hand
# ----------------------------------------------------------------------------------------


def what_the_pages_typed_by_hand_say() -> dict[str, str]:
    """The pieces of four pages that repeat totals of this step, by the name of the page."""
    return {
        "README.md": piece_of(text_of("README.md"), ON_THE_FRONT_PAGE, AFTER_IT_ON_THE_FRONT_PAGE),
        "CLAUDE.md": piece_of(text_of("CLAUDE.md"), "- Done: step 5.1", "- The rules of step 5.1"),
        "docs/decisions.md": piece_of(
            text_of("docs/decisions.md"), f"**{WHAT_HAPPENED}.**", AFTER_THE_STEP
        ),
        "docs/result_tables.md": piece_of(
            text_of("docs/result_tables.md"),
            "## The tables of the final list",
            "## The table of the tests",
        ),
    }


def test_every_figure_that_a_page_typed_by_hand_repeats_stands_on_the_page(real_page):
    on_the_page = set(FIGURE.findall(in_one_line(real_page)))
    for name, piece in what_the_pages_typed_by_hand_say().items():
        typed = set(FIGURE.findall(piece))
        assert typed, f"{name} gives no figure of the step"
        # A figure that is no total of the list stands on the page where it belongs.
        from_elsewhere = FROM_ELSEWHERE.get(name, {})
        assert set(from_elsewhere) <= typed, name
        for figure, page in from_elsewhere.items():
            assert place_of(figure, text_of(page)) != -1, f"{figure} is not on {page}"
        typed -= set(from_elsewhere)
        assert typed <= on_the_page, (
            f"{name} gives {sorted(typed - on_the_page)}, which the page of the step does not"
        )
    # The row of the front page's table of findings as well.
    front_page = (ROOT / "README.md").read_text(encoding="utf-8").splitlines()
    rows = [line for line in front_page if line.startswith("| The final list holds")]
    assert len(rows) == 1
    assert set(FIGURE.findall(rows[0])) <= on_the_page


def test_the_pages_typed_by_hand_say_what_the_list_holds_and_that_it_has_no_verdict(saved):
    """Nobody may type a total that the saved tables do not hold. So these pieces of the
    front page, of the status, of the decisions page and of the page on the result tables
    are compared with the tables."""
    tables, _ = saved
    totals = the_row(tables, TOTALS)
    customers, yes = totals["customers"], totals["customers_with_a_yes"]
    share_with_a_yes = percent(yes, customers)
    for name, piece in what_the_pages_typed_by_hand_say().items():
        # The list has no verdict, and no page gives it one.
        assert re.search(r"has no (test and no )?verdict", piece), f"{name} gives a verdict"
        assert PASSES not in piece, name
        # How many customers are on the list, and how many of them have a yes.
        places = [place_of(figure, piece) for figure in (whole(customers), whole(yes))]
        assert -1 not in places, f"{name} does not give the customers of the list"
        assert place_of(share_with_a_yes, piece) != -1, name
        # What the test of the discount score found is said wherever the answer is shown.
        assert PASSED_ONE_AND_MISSED_ONE in piece, name
    pieces = what_the_pages_typed_by_hand_say()
    for name in ("README.md", "CLAUDE.md", "docs/decisions.md"):
        assert "no finding that a discount is needed" in pieces[name], name
        assert re.search(r"a hint for a person", pieces[name]), name
    # The front page says what the list is not.
    front = pieces["README.md"]
    assert f"**{NO_VERDICT}.**" in front
    assert "Nothing in H&M's data can show that a discount works." in front
    assert "neither model of the list was itself judged" in front
    assert "so it is not public, and this project shows its totals only" in front
    assert "Nothing is sent to anybody: the list is a table for a person to read." in front
    assert "it is no advice for today" in front
    assert "no conclusion is drawn from the difference" in front
    # The front page has the list in its table of findings, after the discount score.
    front_page = (ROOT / "README.md").read_text(encoding="utf-8").splitlines()
    rows = [line for line in front_page if line.startswith("| The final list holds")]
    assert len(rows) == 1, "the table of findings has no row about the final list, or several"
    assert f"**{whole(customers)}**" in rows[0]
    assert f"{whole(yes)} of them, {share_with_a_yes}, have a yes." in rows[0]
    assert "So the list has no verdict of its own" in rows[0]
    assert "passed one of its two tests and missed the other" in rows[0]
    assert "no finding that a discount is needed" in rows[0]
    assert (
        front_page.index(rows[0])
        == max(
            number
            for number, line in enumerate(front_page)
            if line.startswith("| Over 12 later weeks, a discount")
        )
        + 1
    ), "the row about the final list follows the row about the discount score"


def test_what_the_front_page_says_of_the_list_is_true_of_the_saved_tables(saved):
    tables, _ = saved
    front = what_the_pages_typed_by_hand_say()["README.md"]
    totals = the_row(tables, TOTALS)
    customers, yes = totals["customers"], totals["customers_with_a_yes"]
    weeks = of_the_weeks(tables)
    groups = {row["customer_group"]: row for row in tables[BY_GROUP]}
    assert (
        f"it has one row for each customer who bought at least one piece in the 52 weeks "
        f"before: {whole(customers)} customers."
    ) in front
    assert (
        f"{whole(totals['customers_in_top_tenth'])} customers stand in the top tenth of the order."
    ) in front
    assert (
        f'{whole(yes)} customers, {percent(yes, customers)} of the list, have the answer "give '
        f'a discount", and {percent(groups[SLIPPING_AWAY]["customers_with_a_yes"], yes)} of '
        "them are in the group Slipping away."
    ) in front
    assert (
        f"In the 12 weeks of the test, {as_percent(weeks.yes_of_all)} of the scored customers "
        f"had a yes, and between {as_percent(min(weeks.yes))} and {as_percent(max(weeks.yes))} "
        "in a single week."
    ) in front
    # How much is known: the level "low", among the customers with a yes and on the list.
    low = next(row for row in tables[BY_KNOWLEDGE] if row["how_much_we_know"] == "low")
    assert KNOWN_MEDIUM_FROM_PIECES == 4
    assert (
        'The level is "low" where the score rests on one to three pieces: '
        f"{percent(low['customers_with_a_yes'], yes)} of the customers with a yes have that "
        f"level, against {percent(low['customers'], customers)} of all customers of the list."
    ) in front
    # The best-sellers among the products, on the list and on the lists that were judged.
    on_the_lists = sum(
        row["customers_with_the_source"]
        for row in tables[BY_SOURCE]
        if row["source_name"] == BEST_SELLERS
    )
    judged = [row for row in tables["judged_lists_by_source"] if row["source_name"] == BEST_SELLERS]
    of_the_judged = Fraction(
        sum(row["customer_weeks_with_the_source"] for row in judged),
        sum(row["customer_weeks"] for row in judged),
    )
    assert (
        f"{percent(on_the_lists, totals['products_on_the_lists'])} of all products on the "
        "lists are best-sellers that the customer had not bought. On the lists of the weeks "
        f"that were judged it was {as_percent(of_the_judged)}"
    ) in front


def test_the_decisions_page_lists_what_happened_after_the_totals_were_known():
    """The page of the step sends its readers to that list, so each point has its line."""
    piece = what_the_pages_typed_by_hand_say()["docs/decisions.md"]
    # The runs behind the list, and the two commits that came before its totals.
    for run in (
        final_page.FIRST_TRIAL,
        final_page.FIRST_BUILD,
        FIRST_PRINT,
        CHECKS_ON_THE_CODE_OF_THE_PAGE,
    ):
        assert f"/actions/runs/{run})" in piece
    assert "Those checks passed twenty minutes after the push" in piece
    for commit in (final_page.RULES_COMMIT, final_page.PAGE_CODE_COMMIT):
        assert f"/commit/{commit})" in piece
    assert "no commit lies between the rules and the run" in piece
    assert "No rule, limit, word or note of the list was changed after the first totals" in piece
    assert "**The list has no verdict.**" in piece
    leads = (
        "The logs showed counts only, and none of them is a result.",
        "What was known before the build came out as it was written down.",
        'The word "high" goes to 496,267 customers, one more than half of the list.',
        "The customers with a yes, noticed on the page.",
        "One number can be worked out from the public tables, though no table shows it.",
        "The four notes, noticed on the page.",
        "How much is known about the customers with a yes: the new look.",
        "What the lists of products are made of, noticed on the page.",
        "The two models, noticed on the page.",
        "Nothing on the page was changed after the totals were known, apart from one "
        "paragraph: the one that names the commit with the code of the page.",
        "The older pages were written again, and only the run they name changed.",
        "What the step cost.",
        "The question about the discount score stays open, and the list is built so that "
        "every answer fits.",
        "Step 5.1 ends here, and the tables that the dashboard still lacks come next.",
    )
    for words in leads:
        assert f"**{words}**" in piece, words
    # Every line of that list is dated by the day on which the tables were printed.
    lines = (ROOT / "docs" / "decisions.md").read_text(encoding="utf-8").splitlines()
    start = next(n for n, line in enumerate(lines) if line.startswith(f"**{WHAT_HAPPENED}.**"))
    end = next(n for n, line in enumerate(lines) if n > start and line.startswith(AFTER_THE_STEP))
    dated = [line for line in lines[start:end] if line.startswith("| ") and "Dec 2026" in line[:15]]
    assert len(dated) == len(leads) == 14
    assert all(line.startswith("| 29 Dec 2026 | **") for line in dated)
    # What Claude decided, and not the rules, is the owner's to change, and the list says so.
    for words in (leads[4], leads[12], leads[13]):
        line = next(line for line in dated if f"**{words}**" in line)
        assert line.endswith("| Claude, the owner can change it |"), words
    # The question about the score is open, and the list fits every answer to it.
    open_question = next(line for line in dated if f"**{leads[12]}**" in line)
    assert "The question is put once more in the report of this step." in open_question
    assert "that view and the tables of totals change, and no list is made again" in open_question
    # The older pages: 72 tables were printed, and the six of this step were new.
    assert "All 66 older tables came out the same in every digit." in piece


def test_what_the_decisions_page_says_of_the_list_is_true_of_the_saved_tables(saved):
    tables, _ = saved
    piece = what_the_pages_typed_by_hand_say()["docs/decisions.md"]
    totals = the_row(tables, TOTALS)
    customers, yes = totals["customers"], totals["customers_with_a_yes"]
    high = totals["customers_with_a_high_chance"]
    # One more than half of the list has the word "high".
    assert 2 * high == customers + 2
    assert f'The word "high" goes to {whole(high)} customers, one more than half of the list.' in (
        piece
    )
    # The rows of the stored tables and of the six result tables, which the logs showed.
    assert (
        f"`final_scores`, `final_recommendations` and `fct_final_list` have {whole(customers)} "
        f"rows each, `fct_final_best_sellers` has {LIST_PLACES}, and the six result tables "
        "have 1, 8, 4, 3, 36 and 1 rows"
    ) in piece
    assert list(ROWS_OF_THE_TABLES.values()) == [1, 8, 4, 3, 36, 1]
    # How much is known: the share of each level whose customers have a yes.
    within = [
        percent(row["customers_with_a_yes"], row["customers"]) for row in tables[BY_KNOWLEDGE]
    ]
    assert (
        f'Within a level, {within[0]} of the customers at "high" have a yes, {within[1]} of '
        f'those at "medium" and {within[2]} of those at "low".'
    ) in piece
    of_the_yes = [row["customers_with_a_yes"] for row in tables[BY_KNOWLEDGE]]
    # "For most customers with a yes, part 2 rests on fewer than 10 pieces."
    assert KNOWN_HIGH_FROM_PIECES == 10
    assert 2 * (of_the_yes[1] + of_the_yes[2]) > yes
    assert "So for most customers with a yes, part 2 rests on fewer than 10 pieces." in piece
    # The single weeks of the two notes that the list lies outside of.
    weeks = of_the_weeks(tables)
    assert (
        f"lies above that of every single live week, which ran from "
        f"{as_percent(min(weeks.notes[3]))} to {as_percent(max(weeks.notes[3]))}."
    ) in piece
    assert (
        f"lies below that of every single live week, which ran from "
        f"{as_percent(min(weeks.notes[2]))} to {as_percent(max(weeks.notes[2]))}."
    ) in piece
    # The two models: what each learned from.
    models = the_row(tables, MODELS)
    assert (
        f"It learned from {whole(models['purchase_model_customer_weeks'])} scored customers of "
        f"{LEARNS_FROM_WEEKS} weeks, counted once for each week, of whom "
        f"{whole(models['purchase_model_customer_weeks_that_bought'])} bought in their week, "
        "which is "
        + percent(
            models["purchase_model_customer_weeks_that_bought"],
            models["purchase_model_customer_weeks"],
        )
        + "."
    ) in piece
    assert (
        f"The product model learned from {whole(models['product_model_customer_weeks'])} "
        f"buyers of the same weeks and from "
        f"{whole(models['product_model_candidates_learned_from'])} of their "
        f"{whole(models['product_model_candidates'])} candidates, of which "
        f"{whole(models['product_model_candidates_bought'])} were bought, which is "
        + percent(models["product_model_candidates_bought"], models["product_model_candidates"])
        + f". The lists were picked from {whole(models['candidates_of_the_lists'])} candidates."
    ) in piece
    # Both runs are dated in world time: the build was started late on 28 Dec 2026.
    assert models["purchase_model_run_on"] == models["product_model_run_on"] == date(2026, 12, 29)
    assert "dates both runs 29 Dec 2026, because the machine of the build keeps world time" in piece


def test_what_the_status_says_in_words_is_true_of_the_saved_tables(saved):
    """The status is typed by hand and long. Each of its statements about the list is
    worked out here from the saved tables."""
    tables, _ = saved
    status = text_of("CLAUDE.md")
    done = piece_of(status, "- Done: step 5.1", "- Found in step 5.1")
    found = piece_of(status, "- Found in step 5.1", "- The rules and the code of step 5.1")
    totals = the_row(tables, TOTALS)
    customers, yes = totals["customers"], totals["customers_with_a_yes"]
    top, high = totals["customers_in_top_tenth"], totals["customers_with_a_high_chance"]
    assert (
        f"The list holds {whole(customers)} customers: everybody who bought at least one "
        "piece in the 52 weeks before."
    ) in done
    assert (
        f"{whole(top)} customers stand in the top tenth of the order, and {whole(yes)}, which "
        f'is {percent(yes, customers)} of the list, have the answer "give a discount".'
    ) in done
    # Who is on the list.
    groups = {row["customer_group"]: row for row in tables[BY_GROUP]}
    of_the_list = [percent(groups[group]["customers"], customers) for group in GROUPS[:6]]
    assert (
        f"{of_the_list[0]} of the customers of the list are Frequent, {of_the_list[1]} Regular, "
        f"{of_the_list[2]} Occasional, {of_the_list[3]} New, {of_the_list[4]} Back and "
        f"{of_the_list[5]} Slipping away, by the groups of 23 Sep 2020."
    ) in found
    later = {
        row["later_group"]: row["customers_of_the_later_group"] for row in tables["customer_moves"]
    }
    assert (
        f"The other {whole(later[GONE] + later[NO_PURCHASE_YET])} customers of the customer "
        f"file are not on the list: {whole(later[GONE])} are Gone, and "
        f"{whole(later[NO_PURCHASE_YET])} have no purchase in the data."
    ) in found
    # The order.
    assert 2 * high > customers
    assert (
        f'The word "high" goes to {whole(high)} customers, {percent(high, customers)} of the '
        "list. That is more than half"
    ) in found
    assert totals["customers_to_look_up"] == top + yes
    assert (
        f"The two look-up views hold {whole(totals['customers_to_look_up'])} customers "
        "together, and nobody is in both"
    ) in found
    # The yes, next to the weeks that were tested.
    weeks = of_the_weeks(tables)
    assert min(weeks.yes) < Fraction(yes, customers) < max(weeks.yes)
    assert (
        f"On the list {percent(yes, customers)} of the customers have a yes. In the 12 live "
        f"weeks of the test it was {as_percent(weeks.yes_of_all)} over all weeks together, and "
        f"from {as_percent(min(weeks.yes))} to {as_percent(max(weeks.yes))} in a single week, "
        "so the list lies within what the single weeks showed."
    ) in found
    slipping = groups[SLIPPING_AWAY]
    tested = {row["customer_group"]: row for row in tables["discount_score_by_group"]}
    tested_yes = tables["discount_score_weekly"][0]["yes_customers"]
    assert (
        f"Of the customers with a yes, {percent(slipping['customers_with_a_yes'], yes)} are "
        f"Slipping away, and {percent(slipping['customers_with_a_yes'], slipping['customers'])} "
        "of the Slipping away customers have a yes. In the week from 1 Jul 2020 of the test "
        f"it was {percent(tested[SLIPPING_AWAY]['yes_customers'], tested_yes)} and "
        + percent(tested[SLIPPING_AWAY]["yes_customers"], tested[SLIPPING_AWAY]["scored_customers"])
        + "."
    ) in found
    with_a_yes = [
        percent(groups[group]["customers_with_a_yes"], groups[group]["customers"])
        for group in (OCCASIONAL, NEW, BACK)
    ]
    assert (
        f"Among the Occasional customers {with_a_yes[0]} have a yes, among the New ones "
        f"{with_a_yes[1]} and among the Back ones {with_a_yes[2]}. No Frequent customer has a yes."
    ) in found
    assert groups[FREQUENT]["customers_with_a_yes"] == 0
    # The notes, next to the weeks that were tested.
    notes = [percent(row["customers"], customers) for row in tables[BY_NOTE]]
    of_all = [as_percent(weeks.notes_of_all[number]) for number in range(1, len(NOTES) + 1)]
    assert (
        f"{notes[0]} of the customers have the first note, {notes[1]} the second, {notes[2]} "
        f"the third and {notes[3]} the fourth. Over the 12 live weeks it was {of_all[0]}, "
        f"{of_all[1]}, {of_all[2]} and {of_all[3]}. The share of the third note lies above that "
        "of every single live week and the share of the second below that of every single "
        "live week. The first and the fourth lie within what the single weeks showed."
    ) in found
    shares = {row["note_order"]: Fraction(row["customers"], customers) for row in tables[BY_NOTE]}
    assert shares[3] > max(weeks.notes[3]) and shares[2] < min(weeks.notes[2])
    for number in (1, 4):
        assert min(weeks.notes[number]) <= shares[number] <= max(weeks.notes[number]), number
    # How much is known.
    levels = tables[BY_KNOWLEDGE]
    assert [row["how_much_we_know"] for row in levels] == ["high", "medium", "low"]
    of_everybody = [percent(row["customers"], customers) for row in levels]
    of_the_yes = [percent(row["customers_with_a_yes"], yes) for row in levels]
    assert (
        f'{of_everybody[0]} of the customers of the list have the level "high", '
        f'{of_everybody[1]} "medium" and {of_everybody[2]} "low". Of the customers with a yes '
        f"it is {of_the_yes[0]}, {of_the_yes[1]} and {of_the_yes[2]}."
    ) in found
    # The products and their sources, on the list and on the lists that were judged.
    products = totals["products_on_the_lists"]
    by_source = {
        source: [row for row in tables[BY_SOURCE] if row["source_name"] == source]
        for source in SOURCES
    }
    of_the_products = [
        percent(sum(row["customers_with_the_source"] for row in by_source[source]), products)
        for source in SOURCES
    ]
    judged = {
        source: [row for row in tables["judged_lists_by_source"] if row["source_name"] == source]
        for source in SOURCES
    }
    judged_products = sum(row["customer_weeks"] for row in judged[BOUGHT_BEFORE])
    of_the_judged = [
        percent(
            sum(row["customer_weeks_with_the_source"] for row in judged[source]), judged_products
        )
        for source in SOURCES
    ]
    assert (
        f"the lists hold {whole(products)} products, and {whole(totals['different_products'])} "
        "different products stand on at least one list. "
        f"{of_the_products[0]} of the products are products that the customer had bought in "
        f'the 52 weeks before, {of_the_products[1]} come from "Bought together" and '
        f"{of_the_products[2]} are best-sellers that the customer had not bought. On the lists "
        f"of the live weeks it was {of_the_judged[0]}, {of_the_judged[1]} and {of_the_judged[2]}."
    ) in found
    first, last = by_source[BOUGHT_BEFORE][0], by_source[BOUGHT_BEFORE][-1]
    judged_first, judged_last = judged[BOUGHT_BEFORE][0], judged[BOUGHT_BEFORE][-1]
    assert (first["place"], last["place"]) == (1, LIST_PLACES)
    assert (judged_first["place"], judged_last["place"]) == (1, LIST_PLACES)
    assert (
        "The first place holds a product bought before on "
        f"{percent(first['customers_with_the_source'], first['customers'])} of the lists and "
        f"the last place on {percent(last['customers_with_the_source'], last['customers'])}, "
        "where the lists of the live weeks had "
        + percent(judged_first["customer_weeks_with_the_source"], judged_first["customer_weeks"])
        + " and "
        + percent(judged_last["customer_weeks_with_the_source"], judged_last["customer_weeks"])
        + "."
    ) in found
    # The two models.
    models = the_row(tables, MODELS)
    assert (
        f'The purchase model of the list is "{models["purchase_model"]}", as the comparison '
        f"named it. It learned from {whole(models['purchase_model_customer_weeks'])} scored "
        f"customers of the {LEARNS_FROM_WEEKS} weeks from "
        + final_page.from_to(
            models["purchase_model_first_training_week"],
            models["purchase_model_last_training_week"],
        )
        + ", counted once for each week, of whom "
        + percent(
            models["purchase_model_customer_weeks_that_bought"],
            models["purchase_model_customer_weeks"],
        )
        + " bought in their week."
    ) in found
    assert (
        f"The product model learned from {whole(models['product_model_customer_weeks'])} "
        f"buyers of those weeks and from "
        f"{whole(models['product_model_candidates_learned_from'])} of their "
        f"{whole(models['product_model_candidates'])} candidates, of which "
        + percent(models["product_model_candidates_bought"], models["product_model_candidates"])
        + f" were bought. Its lists were picked from {whole(models['candidates_of_the_lists'])} "
        "candidates."
    ) in found
    assert tables["replay_model"][0]["model"] == models["purchase_model"]


def test_the_status_names_the_page_and_keeps_the_parts_of_this_step_in_order():
    status = text_of("CLAUDE.md")
    done = piece_of(status, "- Done: step 5.1", "- Found in step 5.1")
    assert "`docs/final_list.md` is the page of the step, with five charts." in done
    assert f"**{NO_VERDICT}**" in done
    assert "neither model of the list was itself judged" in done
    assert "Step 5.2 came next: one table with every test of the project and its outcome" in done
    assert (
        status.index("- Done: step 3.3, first half")
        < status.index("- Done: step 5.1")
        < status.index("- Found in step 5.1")
        < status.index("- The rules and the code of step 5.1")
        < status.index("- The question about the discount score is still open")
        < status.index("- The rules of step 5.1:")
        < status.index("- What the final list is not")
        < status.index("- The jobs and the SQL of step 5.1:")
    )
    assert "In progress: step 5.1" not in status
    # The part on the step after this one follows, and tests/test_project_tests.py reads it.
    assert status.index("- The jobs and the SQL of step 5.1:") < status.index(AFTER_IN_THE_STATUS)
    # How the step ran: the rules first, then one build, then the code of the page, and
    # only then the totals.
    ran = piece_of(status, "- The rules and the code of step 5.1", "- The question about")
    assert "before a list was made for any customer of the real data" in ran
    assert "No commit lies between the rules and the one build from the full data" in ran
    assert "after that build and before any total was printed" in ran
    assert "The first reading of the real page showed nothing to mend" in ran
    assert f'under "{WHAT_HAPPENED}"' in ran
    assert "all 66 older tables came out the same in every digit" in ran
    # The open question about the discount score: asked twice, and the list fits each answer.
    asked = piece_of(status, "- The question about the discount score", "- The rules of step 5.1:")
    assert "and again in the report of step 5.1" in asked
    assert "If the owner chooses another way, do that first" in asked
    assert "no list is made again" in asked
    # What has to be said wherever the list is shown.
    is_not = piece_of(status, "- What the final list is not", "- The jobs and the SQL of step 5.1")
    assert "nothing about its week can be checked" in is_not
    assert "Neither model of the list was itself judged" in is_not
    assert "passed one of its two pass lines and missed the other" in is_not
    assert "nothing is sent to anybody" in is_not
    # The lines of the builds, as the logs showed them.
    sql = piece_of(status, "- The jobs and the SQL of step 5.1:", AFTER_IN_THE_STATUS)
    assert (
        "the first part of a build ends with 360 lines that passed and the last with 476"
    ) in sql
    assert ("Its first run of dbt ends with 16 lines that passed and its second with 101.") in sql
    # The pages that code writes, and their saved tables. There were thirteen when this
    # step was done, and there are fourteen since step 3.2 added the page of the yes or no
    # rule for vouchers.
    assert "`reports/discount_score`, `reports/final_list` and `reports/voucher_rule`" in status
    assert "`score_page`, `final_page` and `voucher_rule_page` in place of `findings`" in status
    assert "`docs/discount_score.md`, `docs/final_list.md` or `docs/voucher_rule.md`" in status
    assert "All fourteen name the run that printed their tables" in status


def test_the_page_on_the_result_tables_describes_the_saved_tables(saved):
    tables, run = saved
    result_tables = text_of("docs/result_tables.md")
    piece = what_the_pages_typed_by_hand_say()["docs/result_tables.md"]
    for name, rows in ROWS_OF_THE_TABLES.items():
        assert re.search(rf"\| `{name}` \| [^|]+ \| {rows} \|", piece), name
    assert f"/actions/runs/{final_page.FIRST_BUILD})" in piece
    assert "(final_list.md)" in piece
    assert "**The step has no test and no verdict.**" in piece
    assert "**That score passed one of its two pass lines and missed the other**" in piece
    totals = the_row(tables, TOTALS)
    customers, yes = totals["customers"], totals["customers_with_a_yes"]
    assert (
        f"It has {whole(customers)} customers. {whole(totals['customers_in_top_tenth'])} of "
        f"them stand in the top tenth of the model's order, and {whole(yes)} have the answer "
        f'"give a discount", which is {percent(yes, customers)}. The lists hold '
        f"{whole(totals['products_on_the_lists'])} products, twelve for each customer."
    ) in piece
    # The run that printed the saved tables is named where the page compares the builds.
    assert f"/actions/runs/{run})" in result_tables
    assert f"/actions/runs/{FIRST_PRINT})" in result_tables
    assert "then all 72 tables were printed" in result_tables
    assert "The six tables of the final list were saved for the first time" in result_tables
    # This part comes after the part of step 3.3, and the table of the tests of step 5.2
    # comes after it.
    assert (
        result_tables.index("## The tables of the discount score")
        < result_tables.index("## The tables of the final list")
        < result_tables.index("## The table of the tests")
    )
    # The page that is written by code is one of fourteen since step 3.2, and the page says
    # how to write it.
    assert "Draw the charts and write the fourteen pages" in result_tables
    assert "uv run python -m retail.reports.final_page" in result_tables
    assert "`final_page.py` for [final_list.md](final_list.md)" in result_tables
    assert "`reports/discount_score`, `reports/final_list` and `reports/voucher_rule`" in (
        result_tables
    )
    # What the step cost, as the logs of its runs showed it. The tables and the storage
    # have grown since: step 3.2 added six result tables and two stored tables.
    costs = piece_of(result_tables, "## What this costs", "## What these tables cannot tell")
    assert "The 78 result tables are too small to show in BigQuery's figures." in costs
    assert "takes 8.63 GiB, which is 86% of the 10 GiB" in costs
    assert "It was 8.57 GiB before step 3.2" in costs
    assert "With the 737 checks of step 5.1 one would read about 111.4 GiB" in costs
    assert "In step 5.1 they read 17.22 GiB" in costs
    assert f"/actions/runs/{final_page.FIRST_TRIAL})" in costs
    assert f"/actions/runs/{final_page.FIRST_BUILD})" in costs


def test_the_front_page_leads_to_the_page_of_the_step(real_page):
    front_page = text_of("README.md")
    assert front_page.count("(docs/final_list.md)") >= 3
    # One chart of the page, with the words of the page for readers who cannot see it,
    # leads to the part of the page on the discount answer.
    words = re.search(
        r"!\[([^\]]+)\]\(\.\./reports/final_list/charts/yes_on_the_list_by_group\.png\)", real_page
    )
    assert words is not None
    assert (
        f"[![{words.group(1)}](reports/final_list/charts/yes_on_the_list_by_group.png)]"
        "(docs/final_list.md#the-discount-answer)"
    ) in (ROOT / "README.md").read_text(encoding="utf-8")
    assert "## The discount answer" in HEADINGS
    # The roadmap says what is done of the stage and what comes next, and the status block
    # at the top says that the list is built and cannot be checked.
    lines = (ROOT / "README.md").read_text(encoding="utf-8").splitlines()
    stage = [line for line in lines if line.startswith("| 5. Final list and dashboard")]
    assert len(stage) == 1
    assert "In progress. Done: the final list for the first week after the data ends" in stage[0]
    assert "It has no test of its own" in stage[0]
    assert "[its page](docs/final_list.md)" in stage[0]
    assert "Done as well: one table with every test of the project and its outcome" in stage[0]
    assert "Next: the dashboard in Power BI" in stage[0]
    at_the_top = in_one_line(" ".join(line[1:] for line in lines if line.startswith(">")))
    assert "The final list is built as well" in at_the_top
    assert (
        "Nothing about that week can be checked, and the page of the list says so."
    ) in at_the_top
    assert "The dashboard is still to come." in at_the_top
    # The list of the pages, and the documentation table.
    assert "[the final list](docs/final_list.md)" in front_page
    assert "[The final list](docs/final_list.md)" in front_page


def test_the_other_pages_say_that_the_list_is_built(saved):
    tables, _ = saved
    customers = the_row(tables, TOTALS)["customers"]
    clean_tables = text_of("docs/clean_tables.md")
    assert (
        f"`fct_final_list` has {whole(customers)} rows, one for each customer who bought in "
        "the 52 weeks before the week"
    ) in clean_tables
    assert "[final_list.md](final_list.md) is the page of the step" in clean_tables
    assert "had not been built from the full data yet" not in clean_tables
    # The lines of the builds, as the logs of the runs showed them.
    raw_data = text_of("docs/raw_data.md")
    for words in ('"PASS=360"', '"PASS=476"', '"PASS=16"', '"PASS=101"'):
        assert words in raw_data, words
    assert "That makes 737 checks." in raw_data
    # No page says any more that the list is still to be built.
    for name in ("README.md", "CLAUDE.md", "docs/result_tables.md", "docs/decisions.md"):
        text = text_of(name)
        assert "The list is not built from the full data yet" not in text, name
        assert "The list itself is built next" not in text, name


def test_the_list_of_ideas_gives_no_figure_of_the_step():
    """The list of ideas is typed by hand and no test compares figures on it with the saved
    tables. So what it says of the final list is said in words."""
    ideas = text_of("docs/improvements.md")
    piece = ideas[ideas.index("Noted in step 5.1, the final list:") :]
    assert FIGURE.findall(piece) == []
    # A new look needs its rule first, and the gap in the tables is named without its number.
    assert "The look needs a rule of its own, written down before the numbers are seen." in piece
    assert "would close one more gap, in the tables of this step" in piece
    assert "(decisions.md)" in piece
