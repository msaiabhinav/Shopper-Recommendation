"""The page on the ranked list is written by code, whatever the tables say.

The page of step 4.2 (docs/ranked_lists.md) says how often a customer bought a product that
stood on their list, for three lists: the best-seller list, the list "Buy again" and the
ranked list that this step builds. It says whether the ranked list finds more buyers than
the list to beat, by a check that was written down before any ranked list was made. Nobody
knew the answer before the tables had been built from the full data. So the code that
writes the page has a sentence for either outcome, and these tests try each of them. They
were written before any result was printed.

Two kinds of made-up tables are used here.

The first are the result tables of the made-up world (tests/conftest.py): a few hundred
made-up customers who buy by chance. That world has five products, so a list has five
places there, every list finds every buyer, and many rows of its tables count nobody. The
page has to cope with that.

The second is a small world that is written out below, as kinds of buyers and how many of
each kind buy in a week. Every count in it is nobody or at least ten customers, as it is
likely to be in the real data, so every sentence of the page can be written. Some tests
change the buyers of a week, to bring about an outcome, or change a number in a copy of the
tables, to see that the page then refuses to be written.

Every number that is written out in this file is made up or changed on purpose. None is a
result, and none is kept.
"""

from __future__ import annotations

import copy
import math
import re
import shutil
import struct
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, timedelta
from fractions import Fraction
from pathlib import Path

import duckdb
import pytest
import yaml
from local_bench import DBT_PROJECT

from retail.recommend import pipeline, plan
from retail.reports import (
    charts,
    findings,
    groups_charts,
    lists_charts,
    markdown_charts,
    model_charts,
    moves_charts,
    ranked_charts,
    ranked_page,
    replay_charts,
    target_charts,
)
from retail.reports.answers import (
    BUSINESS_QUESTIONS,
    RANKED_LISTS,
    SIMPLE_LISTS,
    SMALLEST_GROUP,
    TARGET_AND_FEATURES,
    AnswersError,
    as_csv,
    check_table,
    from_csv,
    in_order,
)
from retail.reports.collect_answers import SOURCE_FILE, saved_answers
from retail.reports.findings import FindingsError
from retail.reports.groups_charts import NOT_SHOWN
from retail.reports.groups_page import WHY_NOT_SHOWN as WHY_A_FIGURE_IS_NOT_SHOWN
from retail.reports.ranked_charts import (
    FIRST_LIVE_DAY,
    FIRST_WEEK,
    LAST_DAY,
    LAST_DAY_OF_THE_MODEL,
    NAME_OF_AN_INPUT,
    THE_WEEKS,
    WEEKS_OF_THE_MODEL,
)
from retail.reports.ranked_lists import (
    BOUGHT_BEFORE,
    BOUGHT_TOGETHER,
    FROM_THE_BEST_SELLERS,
    LIST_WEEKS,
    LISTS,
    RANKED_LIST,
    RULES,
    SOURCES,
    STAGES,
    WEEKS_TO_LEARN_FROM,
    does_not_find_more,
    finds_more,
    the_check,
)
from retail.reports.simple_lists import BEST_SELLERS, BUY_AGAIN, LIST_PLACES

ROOT = Path(__file__).parents[1]
PNG_START = b"\x89PNG\r\n\x1a\n"
# A run on GitHub has a number. The made-up tables come from no run.
NO_RUN = "1"
SETTINGS = yaml.safe_load((DBT_PROJECT / "dbt_project.yml").read_text(encoding="utf-8"))["vars"]
# The two verdicts of the check, when the list to beat is "Buy again".
FINDS_MORE = finds_more(BUY_AGAIN)
DOES_NOT_FIND_MORE = does_not_find_more(BUY_AGAIN)

HEADINGS = [
    "## In short",
    "## The rules were written first",
    "## How the ranked list is made",
    "## What the three lists found",
    '## The check: does the ranked list find more buyers than "Buy again"?',
    "## Where the products of the ranked list come from",
    "## What the model leans on",
    "## For whom the lists work",
    "## Which places of a list are right",
    "## The measure of the competition",
    "## What the model learned from",
    "## What this page cannot say",
    "## What the owner of the project can change",
    "## What comes next",
    "## How this page is made",
]

# ----------------------------------------------------------------------------------------
# The made-up world of the other tests
# ----------------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def made_up(built_world) -> dict:
    """The result tables of the made-up world, read as the saved tables are read."""
    tables = {}
    with duckdb.connect(str(built_world[0]), read_only=True) as connection:
        for table_set in (BUSINESS_QUESTIONS, TARGET_AND_FEATURES, SIMPLE_LISTS, RANKED_LISTS):
            for table in table_set.tables:
                answer = connection.execute(f"select * from reporting.{table.name}")
                names = [column[0] for column in answer.description]
                # In the order of its key, written as text and read back, as a saved table is.
                names, rows = from_csv(as_csv(names, in_order(table, names, answer.fetchall())))
                tables[table.name] = [dict(zip(names, row, strict=True)) for row in rows]
    return tables


def in_one_line(text: str) -> str:
    return " ".join(text.split())


def page_of(tables: dict) -> str:
    return in_one_line(ranked_page.render(tables, NO_RUN))


def table_rows(tables: dict) -> list[str]:
    """The rows of the tables of the page, each as it is written: on one line."""
    page = ranked_page.render(tables, NO_RUN)
    return [line for line in page.splitlines() if line.startswith("|")]


def part_of(page: str, heading: str, next_heading: str) -> str:
    """One part of a page that is written on one line: from a heading to the next one."""
    return page.split(heading)[1].split(next_heading)[0]


def width_and_height(picture: Path) -> tuple[int, int]:
    """The size of a PNG picture in dots. It is written right after the start of the file."""
    start = picture.read_bytes()[:24]
    assert start[:8] == PNG_START, f"{picture.name} is not a PNG picture"
    return struct.unpack(">II", start[16:24])


# ----------------------------------------------------------------------------------------
# A small world in which every count is nobody or at least ten customers
# ----------------------------------------------------------------------------------------

# How a ranked list of the small world is filled. A buyer with products of their own gets
# up to eight of them at the top, then two products from "Bought together", and best-sellers
# on the places that are left. A buyer without a product of their own gets the best-sellers
# of the week, in another order than the best-seller list has them.
OWN_ON_A_RANKED_LIST = 8
FROM_TOGETHER = 2


def sources_of(own: int) -> tuple[str, ...]:
    """The source of the product at each place of the ranked list of such a buyer."""
    if own == 0:
        return (FROM_THE_BEST_SELLERS,) * LIST_PLACES
    before = min(own, OWN_ON_A_RANKED_LIST)
    return (
        (BOUGHT_BEFORE,) * before
        + (BOUGHT_TOGETHER,) * FROM_TOGETHER
        + (FROM_THE_BEST_SELLERS,) * (LIST_PLACES - before - FROM_TOGETHER)
    )


def first_together(own: int) -> int:
    """The first place of such a buyer's ranked list that holds a product bought together."""
    return min(own, OWN_ON_A_RANKED_LIST) + 1


def first_best_seller(own: int) -> int:
    """The place of such a buyer's ranked list that holds the best-seller of place 1."""
    return min(own, OWN_ON_A_RANKED_LIST) + FROM_TOGETHER + 1


@dataclass(frozen=True)
class Kind:
    """A kind of made-up buyer: what they bought in the week, and where it stood on each list.

    None of their own products is a best-seller of the week. So their "Buy again" list
    holds their own products first and after them the best-sellers in their order, as far
    as the twelve places reach, and their ranked list is filled as "sources_of" says.
    """

    # How many places of their "Buy again" list hold a product of their own: 0 to 12.
    own: int
    # How many different products they bought in the week.
    bought: int
    # The places of each list whose product they bought: their hits.
    best: tuple[int, ...] = ()
    again: tuple[int, ...] = ()
    ranked: tuple[int, ...] = ()

    def places(self, name: str) -> tuple[int, ...]:
        """The places of a list whose product this kind of buyer bought."""
        return {BEST_SELLERS: self.best, BUY_AGAIN: self.again, RANKED_LIST: self.ranked}[name]

    def precision(self, name: str) -> Fraction:
        """The measure of the competition for one buyer of this kind and one list."""
        shares = sum(
            (Fraction(hit, place) for hit, place in enumerate(self.places(name), start=1)),
            Fraction(0),
        )
        return shares / min(self.bought, LIST_PLACES)

    @property
    def sources(self) -> tuple[str, ...]:
        return sources_of(self.own)

    @property
    def candidates(self) -> int:
        """How many candidates the three sources bring for such a buyer."""
        return LIST_PLACES if self.own == 0 else 22 + 2 * self.own

    @property
    def candidates_bought(self) -> int:
        """How many of their candidates they bought. Each kind buys at most one of them."""
        return 1 if self.best or self.again or self.ranked else 0


# What a kind of buyer bought in the week.
AGAIN = "an own product again"
PARTNER = "a product bought together"
BEST = "a best-seller"
DEEP = "the last own product again"
OTHER = "something else"

OWN_NUMBERS = range(1, LIST_PLACES + 1)

# The kinds of buyers of the small world, by their number of own products and what they
# bought. A buyer with more own products buys more products in a week.
KINDS: dict[tuple[int, str], Kind] = {
    # Nothing is known of this buyer. All three lists hold the best-sellers, and the ranked
    # list has the one they bought at its top.
    (0, BEST): Kind(own=0, bought=2, best=(3,), again=(3,), ranked=(1,)),
    (0, OTHER): Kind(own=0, bought=1),
    # They bought the own product at the top of "Buy again" and of the ranked list.
    **{
        (own, AGAIN): Kind(own=own, bought=1 + own // 4, again=(1,), ranked=(1,))
        for own in OWN_NUMBERS
    },
    # They bought a product that only the ranked list holds: one that others bought together
    # with a product of theirs.
    **{
        (own, PARTNER): Kind(own=own, bought=1 + own // 4, ranked=(first_together(own),))
        for own in OWN_NUMBERS
    },
    # They bought the best-seller of place 1. "Buy again" holds it after the own products,
    # if there is a place left, and the ranked list after the products bought together.
    **{
        (own, BEST): Kind(
            own=own,
            bought=2 + own // 4,
            best=(1,),
            again=(own + 1,) if own < LIST_PLACES else (),
            ranked=(first_best_seller(own),),
        )
        for own in OWN_NUMBERS
    },
    **{(own, OTHER): Kind(own=own, bought=1 + own // 4) for own in OWN_NUMBERS},
    # They bought their twelfth own product again. "Buy again" holds it at its last place,
    # and the ranked list does not hold it: it keeps eight own products.
    (LIST_PLACES, DEEP): Kind(own=LIST_PLACES, bought=2, again=(LIST_PLACES,)),
}

# The buyers of one week: how many buyers of each kind.
Week = dict[tuple[int, str], int]

# An ordinary week has 964 buyers. 174 of them have a hit on the best-seller list, 370 on
# "Buy again" and 492 on the ranked list.
ORDINARY: Week = {
    (0, BEST): 30,
    (0, OTHER): 60,
    **{(own, AGAIN): 10 + own for own in OWN_NUMBERS},
    **{(own, PARTNER): 10 for own in OWN_NUMBERS},
    **{(own, BEST): 12 for own in OWN_NUMBERS},
    **{(own, OTHER): 40 - own for own in OWN_NUMBERS},
    (LIST_PLACES, DEEP): 10,
}
# A week with more buyers of whom nothing is known and who bought something else.
QUIET: Week = {**ORDINARY, (0, OTHER): 200}
# A week in which more buyers bought a product that others bought together with theirs.
STRONG: Week = {**ORDINARY, (3, PARTNER): 110}
# A week in which "Buy again" finds more buyers than the ranked list: many buyers buy their
# twelfth own product again, which the ranked list does not hold.
BUY_AGAIN_AHEAD: Week = {**ORDINARY, (LIST_PLACES, DEEP): 300}
# A week in which "Buy again" and the ranked list both find 492 buyers.
LEVEL: Week = {**ORDINARY, (LIST_PLACES, DEEP): 132}

QUIET_WEEK, STRONG_WEEK = 4, 9
# The 12 weeks of the lists in the small world. The ranked list finds more buyers than
# "Buy again" in every one of them.
WORLD: list[Week] = [
    QUIET if number == QUIET_WEEK else STRONG if number == STRONG_WEEK else ORDINARY
    for number in range(LIST_WEEKS)
]
# The 28 weeks before them, which the model learned from: ordinary weeks.
EARLIER: list[Week] = [ORDINARY] * WEEKS_TO_LEARN_FROM
# The weeks of the small world in which nothing was sold through sales channel 1: the last
# two weeks that the model learned from, and the first three weeks of the lists.
NO_CHANNEL_1 = (*WEEKS_OF_THE_MODEL[-2:], *THE_WEEKS[:3])

# What the model of the small world gained from each of its 22 inputs, in the order of the
# job, and how often it split on each.
GAINS = (400, 300, 2000, 500, 900, 200, 100, 600, 500, 400, 300)
GAINS += (200, 700, 800, 100, 300, 600, 200, 1000, 500, 400, 100)
SPLITS = tuple(gain // 20 + 5 for gain in GAINS)


def world_with(changed: dict[int, Week]) -> list[Week]:
    """The small world with other buyers in some of its weeks, by the number of the week."""
    return [dict(changed.get(number, week)) for number, week in enumerate(WORLD)]


@dataclass(frozen=True)
class Found:
    """What one list found for a group of buyers, before the rule on small groups."""

    buyers: int
    with_a_hit: int
    bought: int
    on_the_list: int
    # The measure of the competition, added up over the buyers, as a fraction.
    precision: Fraction


def found_by(members: Week, name: str) -> Found:
    kinds = [(KINDS[kind], count) for kind, count in members.items()]
    return Found(
        buyers=sum(count for _, count in kinds),
        with_a_hit=sum(count for kind, count in kinds if kind.places(name)),
        bought=sum(count * kind.bought for kind, count in kinds),
        on_the_list=sum(count * len(kind.places(name)) for kind, count in kinds),
        precision=sum((count * kind.precision(name) for kind, count in kinds), Fraction(0)),
    )


def together(weeks: list[Week]) -> Week:
    """The buyers of several weeks as one group."""
    everybody: Week = {}
    for week in weeks:
        for kind, count in week.items():
            everybody[kind] = everybody.get(kind, 0) + count
    return everybody


def part(top: float, bottom: float) -> float | None:
    """One number as a share of another, or nothing if there is nothing to divide by."""
    return None if not bottom else top / bottom


def may_be_shown(count: int) -> bool:
    return count == 0 or count >= SMALLEST_GROUP


def read_outs(found: Found, buyers: str, hits: str, share_of_hits: str) -> dict:
    """The figures of one list for a group of buyers, as three of the tables hold them.

    The rule on small groups is applied as the SQL applies it: a count of 1 to 9 customers
    is left empty, together with the figures that rest on it.
    """
    buyers_shown = may_be_shown(found.buyers)
    hits_shown = buyers_shown and may_be_shown(found.with_a_hit)
    return {
        buyers: found.buyers if buyers_shown else None,
        hits: found.with_a_hit if hits_shown else None,
        share_of_hits: part(found.with_a_hit, found.buyers) if hits_shown else None,
        "bought_products": found.bought if buyers_shown else None,
        "bought_products_on_the_list": found.on_the_list if hits_shown else None,
        "share_of_bought_products_on_the_list": (
            part(found.on_the_list, found.bought) if hits_shown else None
        ),
        "map_at_12": (
            float(found.precision / found.buyers) if hits_shown and found.buyers else None
        ),
    }


def weekly_rows(weeks: list[date], world: list[Week], names: tuple[str, ...]) -> list[dict]:
    """The weekly table of some lists, in the order of its key: the week, then the list."""
    return [
        {
            "week_start": start,
            "last_day": start + timedelta(days=6),
            "list_order": LISTS.index(name) + 1,
            "list_name": name,
            **read_outs(
                found_by(members, name),
                "buying_customers",
                "customers_with_a_hit",
                "share_of_customers_with_a_hit",
            ),
        }
        for start, members in zip(weeks, world, strict=True)
        for name in names
    ]


def weeks_of_the_small_world(
    weeks: list[date], world: list[Week], without_channel_1: tuple[date, ...]
) -> list[dict]:
    """The weekly sales of the small world, with the columns that the page reads.

    The calendar is that of the data: a first week of six days, then 52 weeks of year 1 and
    52 weeks of year 2. The pieces are made up.
    """
    buyers = {week: sum(members.values()) for week, members in zip(weeks, world, strict=True)}
    first = date(2018, 9, 19)
    rows = []
    for number in range(105):
        start = first + timedelta(weeks=number)
        rows.append(
            {
                "week_start": start,
                "last_day": start + timedelta(days=6),
                "buying_customers": buyers.get(start, 500),
                "pieces_channel_1": 0 if start in without_channel_1 else 300,
            }
        )
    return rows


def scores_of_the_small_world(weeks: list[date], world: list[Week]) -> list[dict]:
    """The weekly table of step 2.1 for the small world, with the columns that the page reads.

    A buyer has a score for a week if they bought in the 52 weeks before it: those are the
    buyers with at least one own product. For a live week the table says nothing about who
    bought.
    """
    by_week = dict(zip(weeks, world, strict=True))
    rows = []
    for number in range(52):
        start = weeks[0] + timedelta(weeks=number)
        live = start not in by_week
        members = by_week.get(start, {})
        with_a_score = sum(count for kind, count in members.items() if KINDS[kind].own)
        without_one = sum(count for kind, count in members.items() if not KINDS[kind].own)
        rows.append(
            {
                "week_start": start,
                "last_day": start + timedelta(days=6),
                "is_live_week": live,
                "scored_customers_who_bought": None if live else with_a_score,
                "buying_customers_not_scored": None if live else without_one,
            }
        )
    return rows


def tables_of(
    world: list[Week],
    earlier: list[Week] = EARLIER,
    without_channel_1: tuple[date, ...] = NO_CHANNEL_1,
    to_beat: str = BUY_AGAIN,
    gains: tuple[int, ...] = GAINS,
    splits: tuple[int, ...] = SPLITS,
) -> dict:
    """The tables that dbt would build for a world like the one above."""
    assert len(world) == LIST_WEEKS and len(earlier) == WEEKS_TO_LEARN_FROM
    everybody = together(world)
    all_buyers = sum(everybody.values())
    hits = {name: [found_by(week, name).with_a_hit for week in world] for name in LISTS}

    overall, by_number, by_place, by_source = [], [], [], []
    for list_order, name in enumerate(LISTS, start=1):
        ahead = sum(
            1 for mine, theirs in zip(hits[name], hits[to_beat], strict=True) if mine > theirs
        )
        overall.append(
            {
                "list_order": list_order,
                "list_name": name,
                "weeks": LIST_WEEKS,
                **read_outs(
                    found_by(everybody, name),
                    "customer_weeks",
                    "customer_weeks_with_a_hit",
                    "share_of_customer_weeks_with_a_hit",
                ),
                "is_the_list_to_beat": name == to_beat,
                "weeks_ahead_of_the_list_to_beat": None if name == to_beat else ahead,
            }
        )
        for number in range(LIST_PLACES + 1):
            members = {
                kind: count for kind, count in everybody.items() if KINDS[kind].own == number
            }
            figures = read_outs(
                found_by(members, name),
                "customer_weeks",
                "customer_weeks_with_a_hit",
                "share_of_customer_weeks_with_a_hit",
            )
            buyers = figures.pop("customer_weeks")
            by_number.append(
                {
                    "list_order": list_order,
                    "list_name": name,
                    "own_products_on_the_list": number,
                    "customer_weeks": buyers,
                    "share_of_customer_weeks": (
                        None if buyers is None else part(buyers, all_buyers)
                    ),
                    **figures,
                }
            )
        for place in range(1, LIST_PLACES + 1):
            bought_it = sum(
                count for kind, count in everybody.items() if place in KINDS[kind].places(name)
            )
            hits_shown = may_be_shown(all_buyers) and may_be_shown(bought_it)
            by_place.append(
                {
                    "list_order": list_order,
                    "list_name": name,
                    "place": place,
                    "customer_weeks": all_buyers if may_be_shown(all_buyers) else None,
                    "customer_weeks_that_bought_it": bought_it if hits_shown else None,
                    "share_that_bought_it": part(bought_it, all_buyers) if hits_shown else None,
                }
            )
    for source_order, source in enumerate(SOURCES, start=1):
        for place in range(1, LIST_PLACES + 1):
            from_it = {
                kind: count
                for kind, count in everybody.items()
                if KINDS[kind].sources[place - 1] == source
            }
            with_the_source = sum(from_it.values())
            bought_it = sum(count for kind, count in from_it.items() if place in KINDS[kind].ranked)
            source_shown = may_be_shown(all_buyers) and may_be_shown(with_the_source)
            hits_shown = source_shown and may_be_shown(bought_it)
            by_source.append(
                {
                    "source_order": source_order,
                    "source_name": source,
                    "place": place,
                    "customer_weeks": all_buyers if may_be_shown(all_buyers) else None,
                    "customer_weeks_with_the_source": with_the_source if source_shown else None,
                    "share_of_customer_weeks": (
                        part(with_the_source, all_buyers) if source_shown else None
                    ),
                    "customer_weeks_that_bought_it": bought_it if hits_shown else None,
                    "share_that_bought_it": part(bought_it, with_the_source)
                    if hits_shown
                    else None,
                }
            )
    groups = {name: number for number, name in enumerate(pipeline.GROUPS, start=1)}
    inputs = [
        {
            "input_order": number,
            "input_name": name.replace("_", " "),
            "group_order": groups[pipeline.INPUTS[name]],
            "group_name": pipeline.INPUTS[name],
            "splits": split,
            "share_of_splits": part(split, sum(splits)),
            "gain": gain,
            "share_of_gain": part(gain, sum(gains)),
        }
        for number, (name, split, gain) in enumerate(
            zip(pipeline.INPUT_NAMES, splits, gains, strict=True), start=1
        )
    ]
    learned_from = together(earlier)
    candidates = sum(count * KINDS[kind].candidates for kind, count in learned_from.items())
    bought = sum(count * KINDS[kind].candidates_bought for kind, count in learned_from.items())
    model = {
        "model": "LightGBM",
        "trees": plan.TREES,
        "first_training_week": WEEKS_OF_THE_MODEL[0],
        "last_training_week": WEEKS_OF_THE_MODEL[-1],
        "training_weeks": WEEKS_TO_LEARN_FROM,
        "training_customer_weeks": sum(learned_from.values()),
        "training_candidates": candidates,
        "training_candidates_bought": bought,
        # Every candidate that was bought, and one in ten of the others.
        "candidates_learned_from": bought + (candidates - bought) // plan.ONE_IN,
        "first_list_week": THE_WEEKS[0],
        "last_list_week": THE_WEEKS[-1],
        "list_weeks": LIST_WEEKS,
        "customer_weeks_with_a_list": all_buyers,
        "candidates_of_the_lists": sum(
            count * KINDS[kind].candidates for kind, count in everybody.items()
        ),
        "lists_fingerprint": "lists-0123456789abcdef",
        "run_on": date(2026, 12, 28),
        "version_of_numpy": "numpy 2.5.5",
        "version_of_lightgbm": "lightgbm 4.7.0",
    }
    all_weeks = [*WEEKS_OF_THE_MODEL, *THE_WEEKS]
    all_of_the_world = [*earlier, *world]
    return {
        "ranked_lists": overall,
        "ranked_lists_weekly": weekly_rows(list(THE_WEEKS), world, LISTS),
        "ranked_lists_by_own_products": by_number,
        "ranked_lists_by_place": by_place,
        "ranked_lists_by_source": by_source,
        "ranked_lists_inputs": inputs,
        "ranked_lists_model": [model],
        # What the page reads of step 4.1: which list it named, and its weekly table.
        "simple_lists": [
            {"list_order": order, "list_name": name, "is_the_list_to_beat": name == to_beat}
            for order, name in enumerate((BEST_SELLERS, BUY_AGAIN), start=1)
        ],
        "simple_lists_weekly": weekly_rows(all_weeks, all_of_the_world, (BEST_SELLERS, BUY_AGAIN)),
        "kpi_weekly": weeks_of_the_small_world(all_weeks, all_of_the_world, without_channel_1),
        "target_weekly": scores_of_the_small_world(all_weeks, all_of_the_world),
    }


@pytest.fixture
def small() -> dict:
    """The tables of the small world. Each test gets a copy of its own."""
    return tables_of(copy.deepcopy(WORLD))


def the_list(tables: dict, name: str) -> dict:
    return ranked_charts.lists(tables)[name]


def the_week(tables: dict, number: int, name: str) -> dict:
    return ranked_charts.weeks(tables)[number][name]


def the_number(tables: dict, own_products: int, name: str) -> dict:
    return ranked_charts.by_own_products(tables)[own_products][name]


def the_place(tables: dict, place: int, name: str) -> dict:
    return ranked_charts.by_place(tables)[place - 1][name]


def the_source(tables: dict, place: int, name: str) -> dict:
    return ranked_charts.by_source(tables)[place - 1][name]


def the_input(tables: dict, name: str) -> dict:
    return findings.one(tables["ranked_lists_inputs"], "input_name", name)


def the_model(tables: dict) -> dict:
    return tables["ranked_lists_model"][0]


def test_the_kinds_of_buyers_could_be_real_buyers():
    for (own, what), kind in KINDS.items():
        assert kind.own == own and 0 <= own <= LIST_PLACES, what
        assert len(kind.sources) == LIST_PLACES and set(kind.sources) <= set(SOURCES)
        for name in LISTS:
            hits = kind.places(name)
            assert len(set(hits)) == len(hits) <= kind.bought
            assert all(1 <= place <= LIST_PLACES for place in hits)
            assert 0 <= kind.precision(name) <= 1
        # A product of their own stands at one of the places that hold own products.
        if what in (AGAIN, DEEP):
            assert all(1 <= place <= own for place in kind.again)
        assert kind.candidates_bought <= kind.bought and kind.candidates <= 60
        if own == 0:
            # Nothing is known of this buyer, so every list holds the best-sellers: the
            # same hits, though the ranked list may have them at other places.
            assert len(kind.best) == len(kind.again) == len(kind.ranked)
            assert kind.best == kind.again and set(kind.sources) == {FROM_THE_BEST_SELLERS}
    # A buyer with twelve own products has no best-seller on their "Buy again" list, and
    # the ranked list still has room for four of them.
    assert KINDS[LIST_PLACES, BEST].again == () and KINDS[LIST_PLACES, BEST].ranked == (11,)
    assert KINDS[LIST_PLACES - 1, BEST].again == (LIST_PLACES,)
    assert sources_of(3) == (
        (BOUGHT_BEFORE,) * 3 + (BOUGHT_TOGETHER,) * 2 + (FROM_THE_BEST_SELLERS,) * 7
    )
    assert sources_of(LIST_PLACES)[8:] == (BOUGHT_TOGETHER,) * 2 + (FROM_THE_BEST_SELLERS,) * 2
    # A product that was bought together stands where its source stands.
    for own in OWN_NUMBERS:
        assert sources_of(own)[first_together(own) - 1] == BOUGHT_TOGETHER
        assert sources_of(own)[first_best_seller(own) - 1] == FROM_THE_BEST_SELLERS
        assert sources_of(own)[0] == BOUGHT_BEFORE
    # A hit at the top counts in full, a hit at the last place for a twelfth.
    assert KINDS[1, AGAIN].precision(RANKED_LIST) == 1
    assert KINDS[LIST_PLACES, DEEP].precision(BUY_AGAIN) == Fraction(1, LIST_PLACES) / 2
    assert KINDS[0, BEST].precision(BEST_SELLERS) == Fraction(1, 3) / 2
    assert KINDS[0, BEST].precision(RANKED_LIST) == Fraction(1, 2)


def test_the_small_world_is_a_world_that_dbt_could_have_built(small):
    """The world written out above agrees with itself, and with the rule on small counts."""
    ranked_page.check_the_tables(small)
    assert [sum(week.values()) for week in (ORDINARY, QUIET, STRONG)] == [964, 1104, 1064]
    assert [found_by(ORDINARY, name).with_a_hit for name in LISTS] == [174, 370, 492]
    assert [found_by(BUY_AGAIN_AHEAD, name).with_a_hit for name in LISTS] == [174, 660, 492]
    assert [found_by(LEVEL, name).with_a_hit for name in LISTS] == [174, 492, 492]
    assert the_list(small, RANKED_LIST)["customer_weeks"] == 11_808
    assert the_list(small, RANKED_LIST)["customer_weeks_with_a_hit"] == 6_004
    assert the_list(small, BUY_AGAIN)["customer_weeks_with_a_hit"] == 4_440
    assert the_list(small, BEST_SELLERS)["customer_weeks_with_a_hit"] == 2_088
    assert the_list(small, RANKED_LIST)["bought_products"] == 12 * 2_228 + 140 + 100
    for table in RANKED_LISTS.tables:
        names = list(small[table.name][0])
        rows = [tuple(row[name] for name in names) for row in small[table.name]]
        check_table(table, names, rows, SMALLEST_GROUP)
        assert rows == in_order(table, names, rows)
    # Nothing is left empty but what cannot be said: the list to beat is not ahead of
    # itself, and a source that has no product at a place has no share that was bought.
    for name, rows in small.items():
        for row in rows:
            empty = {column for column, value in row.items() if value is None}
            if name == "ranked_lists" and row["is_the_list_to_beat"]:
                assert empty == {"weeks_ahead_of_the_list_to_beat"}
            elif name == "ranked_lists_by_source" and not row["customer_weeks_with_the_source"]:
                assert empty == {"share_that_bought_it"}
            elif name == "target_weekly" and row["is_live_week"]:
                assert empty == {"scored_customers_who_bought", "buying_customers_not_scored"}
            else:
                assert empty == set(), (name, row)
    # The check holds in the small world: the ranked list is ahead in every week.
    check = the_check(small)
    assert check.holds and check.verdict == FINDS_MORE
    assert check.weeks_ranked_ahead == LIST_WEEKS and check.list_to_beat == BUY_AGAIN


def test_the_tables_of_the_small_world_have_the_columns_that_dbt_builds(made_up, small):
    for table in RANKED_LISTS.tables:
        assert list(small[table.name][0]) == list(made_up[table.name][0]), table.name
        assert len(small[table.name]) == len(made_up[table.name]), table.name
    for name in ("simple_lists", "simple_lists_weekly", "kpi_weekly", "target_weekly"):
        assert set(small[name][0]) <= set(made_up[name][0]), name
        assert len(small[name]) == len(made_up[name]), name
    # The calendar of the small world is the calendar of the made-up world.
    for name in ("simple_lists_weekly", "kpi_weekly", "target_weekly"):
        for mine, theirs in zip(small[name], made_up[name], strict=True):
            assert (mine["week_start"], mine["last_day"]) == (
                theirs["week_start"],
                theirs["last_day"],
            )
    for mine, theirs in zip(small["target_weekly"], made_up["target_weekly"], strict=True):
        assert mine["is_live_week"] == theirs["is_live_week"]
    # The names of the inputs and of their groups are those that the job writes.
    for mine, theirs in zip(
        small["ranked_lists_inputs"], made_up["ranked_lists_inputs"], strict=True
    ):
        for column in ("input_order", "input_name", "group_order", "group_name"):
            assert mine[column] == theirs[column]


# ----------------------------------------------------------------------------------------
# The page as a whole
# ----------------------------------------------------------------------------------------


@pytest.mark.parametrize("which", ["the made-up world", "the small world"])
def test_the_page_can_be_written_from_made_up_tables(made_up, small, which):
    tables = made_up if which == "the made-up world" else small
    page = ranked_page.render(tables, NO_RUN)
    assert page.startswith(
        "# A ranked list of products: bought together, and a model that puts them in order"
    )
    check = the_check(tables)
    headings = list(HEADINGS)
    if check.list_to_beat == BEST_SELLERS:
        headings[4] = "## The check: does the ranked list find more buyers than the best-sellers?"
    assert [line for line in page.splitlines() if line.startswith("## ")] == headings
    assert page.endswith("\n") and not page.endswith("\n\n")
    assert "\n\n\n" not in page
    # Written twice, it is the same page.
    assert ranked_page.render(tables, NO_RUN) == page
    # No line of text is longer than the others of the repository. Tables and pictures are.
    for line in page.splitlines():
        if not line.startswith(("|", "![", "<!--", "     ")) and "](" not in line:
            assert len(line) <= findings.WIDTH
    # "None" is the name of one row of a table: the buyers with no product of their own.
    assert page.count("None") == 1 and "| None |" in page
    assert "nan" not in page and "  " not in in_one_line(page)
    # Whatever the check says about the world, the page says the same, twice.
    assert page_of(tables).count(f"**{check.verdict}") == 2


def test_the_made_up_world_is_not_like_the_real_data_and_the_page_copes(made_up):
    """Five products, lists of five places, and every list finds every buyer."""
    check = the_check(made_up)
    # The two simple lists are level there, so the rule of step 4.1 names the best-sellers.
    assert check.list_to_beat == BEST_SELLERS and not check.holds
    assert check.ranked_found == check.to_beat_found
    page = page_of(made_up)
    assert "**The ranked list does not find more buyers than the best-sellers**" in page
    assert "The ranked list and the best-seller list found equally many buyers." in page
    # A list of that world has five places, so the three shares of a place do not add up.
    assert ranked_page.lists_are_full(made_up) is False
    assert (
        "A list is shorter than 12 where a customer has fewer candidates, so the three "
        "shares of a place can add up to less than 100%."
    ) in page
    # No product of that world comes from "Bought together".
    assert (
        "No ranked list of these weeks held such a product. So every ranked list held "
        "products that a simple list could have shown, in an order of its own."
    ) in page
    # A row that counts nobody has blank cells. It hides nothing, so it is not "not shown".
    rows = ranked_charts.by_own_products(made_up)
    assert rows[LIST_PLACES][RANKED_LIST]["customer_weeks"] == 0
    assert "| 12 or more | 0.0% |  |  |  |" in table_rows(made_up)


def test_the_page_says_whose_project_it_is_and_what_the_data_holds(small):
    page = page_of(small)
    assert (
        "This is a personal project on the data that H&M published for a competition on "
        "Kaggle. H&M has no part in it."
    ) in page
    assert "The data holds purchases only, never what a customer looked at." in page
    assert "The data holds no returns." in page and "The data holds no stock." in page
    assert "The data has no order number." in page
    # Results only: no product is named, and nothing is counted in a currency.
    assert "No product is named on this page." in page
    assert not re.search(r"[$€£]|\bSEK\b|\bUSD\b|\bEUR\b", page)
    assert "browsing" not in page and "app activity" not in page
    # A hit is no proof that a list works, and the page says so at the top and further down.
    assert "nobody was shown a list." in page
    assert "**Whether a list makes anybody buy.** A hit is not an effect." in page
    # The weeks are not unseen, and the page says so at the top and further down.
    assert "- The 12 weeks are not unseen weeks." in page
    assert "**How the ranked list does on weeks that nothing has looked at.**" in page
    # The number of the model is an order, and the page says why.
    assert (
        "Stages 4 and 5 speak of a chance, because a chance is what the model is asked for. "
        "This page uses that number for one thing only: to put a customer's candidates in "
        "order. As a chance it would be too high."
    ) in page
    assert "**How likely a customer is to buy a product.**" in page
    # The run that printed the tables is named.
    assert f"actions/runs/{NO_RUN})" in page


def test_the_page_says_where_the_six_stages_come_from(small):
    """The layout of the stages has a source, and the page names it without its trademarks."""
    page = page_of(small)
    assert (
        "The six stages are a common way to lay out a system that picks a few things out "
        'of many. The layout was popularized by xAI\'s open-sourced "For You" algorithm '
        "([github.com/xai-org/x-algorithm](https://github.com/xai-org/x-algorithm), Apache "
        "2.0). Only the order of the stages is taken from there. This project copies no code."
    ) in page
    # The three choices that such a system makes are made in the open.
    for choice in ("**One score.**", "**Each product on its own.**", "**Worked out ahead.**"):
        assert f"- {choice}" in page
    # The page tells each stage in the words of ranked_lists.py, in the order of the stages.
    told = in_one_line(ranked_page.how_it_is_made())
    places = [
        told.index(f"**{number}. {stage}.** {RULES[stage]}")
        for number, stage in enumerate(STAGES, 1)
    ]
    assert places == sorted(places) and len(STAGES) == 6
    assert "So a customer has at most 60 candidates." in told
    assert "There are 22 such numbers." in told
    assert (
        ranked_page.MOST_CANDIDATES
        == 60
        == (plan.OWN_PRODUCTS_AT_MOST + plan.TOGETHER_PRODUCTS_AT_MOST + LIST_PLACES)
    )


def test_every_picture_has_words_for_readers_who_cannot_see_it(small):
    page = ranked_page.render(small, NO_RUN)
    pictures = re.findall(r"^!\[(.*)\]\((.*)\)$", page, flags=re.MULTILINE)
    assert [Path(path).stem for _, path in pictures] == [
        "three_lists_by_week",
        "sources_by_place",
        "bought_by_source",
        "what_the_model_leans_on",
        "three_lists_by_own_products",
        "three_lists_by_place",
    ]
    assert [Path(path).stem for _, path in pictures] == [
        chart.__name__ for chart in ranked_charts.CHARTS
    ]
    for words, path in pictures:
        assert words.startswith(("Line chart: ", "Bar chart: ", "Three small line charts "))
        assert len(words) > 60
        assert path == f"../{ranked_charts.FOLDER.as_posix()}/{Path(path).name}"


def test_the_rules_of_the_page_are_those_of_the_decisions_page():
    assert re.fullmatch(r"[0-9a-f]{40}", ranked_page.RULES_COMMIT)
    assert re.fullmatch(r"[0-9]+", ranked_page.FIRST_TRIAL)
    assert re.fullmatch(r"[0-9]+", ranked_page.FIRST_BUILD)
    assert ranked_page.FIRST_TRIAL != ranked_page.FIRST_BUILD
    decisions = in_one_line((ROOT / "docs" / "decisions.md").read_text(encoding="utf-8"))
    rules = decisions[
        decisions.index(
            "**Step 4.2: a ranked list, from products bought together and a model that puts "
            "them in order.**"
        ) :
    ]
    for rule in (
        "**How the words of the design are read.**",
        "**Three choices that such a system has to make in the open.**",
        "**Stage 1, the sources: three places bring products for a customer.**",
        "**Stage 2, what the model is told about a candidate: 22 whole numbers.**",
        "**Stage 3, the filter: a product that sold no piece in the 4 weeks before the week "
        "is dropped.**",
        "**Stage 4, the scorer: one model, with settings that are fixed in advance.**",
        "**What the model learns from: the buyers of the 28 weeks from 25 Sep 2019 to "
        "7 Apr 2020.**",
        "**Stage 5, the selector: the twelve candidates with the highest score are the list.**",
        "**The lists are made for the buyers of the 12 judging weeks, 8 Apr to 30 Jun 2020.**",
        "**Who gets a list in this step: every customer who bought in the week.**",
        "**The 12 weeks are not unseen weeks, and the page has to say so.**",
        "**The read-outs are those of step 4.1, for three lists on the same buyers,**",
        "**Where a product of a ranked list comes from is counted in SQL, by one rule.**",
        "**The check: is the ranked list worth its effort?**",
        "**What either answer would mean,**",
        "**No product is named in this step.**",
    ):
        assert rule in rules, rule
    # The numbers that the rules name are the settings that the page writes out.
    assert (LIST_PLACES, LIST_WEEKS, WEEKS_TO_LEARN_FROM, plan.WEEKS_TO_WIN) == (12, 12, 28, 10)
    assert (plan.OWN_WEEKS, plan.TOGETHER_WEEKS, plan.ON_SALE_WEEKS) == (52, 13, 4)
    assert (plan.TREES, plan.ONE_IN) == (300, 10)
    # The page uses the words of the rules for its verdict.
    assert FINDS_MORE == "The ranked list finds more buyers than Buy again"
    assert DOES_NOT_FIND_MORE == "The ranked list does not find more buyers than Buy again"
    assert "(decisions.md)" in ranked_page.rules_first()
    assert 'under "Step 4.2"' in in_one_line(ranked_page.rules_first())
    assert "(decisions.md)" in ranked_page.can_change()


def test_the_weeks_of_the_page_are_the_weeks_that_dbt_uses(made_up):
    last_day = date.fromisoformat(SETTINGS["last_day_of_data"])
    first_week = last_day + timedelta(days=1) - timedelta(weeks=52)
    assert list(WEEKS_OF_THE_MODEL) + list(THE_WEEKS) == [
        first_week + timedelta(weeks=number) for number in range(40)
    ]
    assert (len(WEEKS_OF_THE_MODEL), len(THE_WEEKS)) == (WEEKS_TO_LEARN_FROM, LIST_WEEKS)
    assert (WEEKS_OF_THE_MODEL[0], LAST_DAY_OF_THE_MODEL, FIRST_WEEK, LAST_DAY, FIRST_LIVE_DAY) == (
        date(2019, 9, 25),
        date(2020, 4, 7),
        date(2020, 4, 8),
        date(2020, 6, 30),
        date(2020, 7, 1),
    )
    assert all(week.weekday() == 2 for week in THE_WEEKS)
    # dbt counts the hits for the same weeks, and for no live week.
    assert sorted({row["week_start"] for row in made_up["ranked_lists_weekly"]}) == list(THE_WEEKS)
    live = [row["week_start"] for row in made_up["target_weekly"] if row["is_live_week"]]
    assert min(live) == FIRST_LIVE_DAY and not set(live) & set(THE_WEEKS)
    # The job learned from the weeks before them, and says so in its row.
    model = the_model(made_up)
    assert (model["first_training_week"], model["last_training_week"]) == (
        WEEKS_OF_THE_MODEL[0],
        WEEKS_OF_THE_MODEL[-1],
    )
    assert (model["first_list_week"], model["last_list_week"]) == (THE_WEEKS[0], THE_WEEKS[-1])


def test_the_page_names_the_weeks_and_says_why_no_live_week_is_among_them(small):
    page = page_of(small)
    assert (
        "Who gets a list: every customer who bought in one of the 12 weeks from 8 Apr 2020 "
        "to 30 Jun 2020, and nobody else."
    ) in page
    assert (
        "The model learned from the buyers of the 28 weeks before: from 25 Sep 2019 to "
        "7 Apr 2020. So it is tried on weeks that it has not learned from."
    ) in page
    assert (
        "No list is made or tried on a live week here. The live weeks start on 1 Jul 2020, "
        "and they are kept for step 4.3."
    ) in page
    assert "No list of products has been tried on them." in page
    assert "Step 4.3 judges the lists of this stage on the live weeks" in page
    # The job knows who bought in a week of the lists, and never what they bought.
    assert (
        "That is no look ahead: the job that makes the lists knows who bought in a week, "
        "and never what they bought in it."
    ) in page


def test_tables_from_two_runs_are_refused(monkeypatch):
    def from_two_runs(table_set, folder=None):
        return {}, "1" if table_set is RANKED_LISTS else "2"

    monkeypatch.setattr(ranked_page, "saved_answers", from_two_runs)
    with pytest.raises(AnswersError, match="do not come from the same run"):
        ranked_page.saved_tables()


def test_the_paragraph_about_the_code_of_the_page_waits_for_its_commit(monkeypatch):
    """A commit cannot name itself. The paragraph is written once the commit has a name."""
    said = "The code that writes this page was pushed before any result was printed"
    monkeypatch.setattr(ranked_page, "PAGE_CODE_COMMIT", "")
    assert said not in in_one_line(ranked_page.rules_first())
    monkeypatch.setattr(ranked_page, "PAGE_CODE_COMMIT", "0123456789abcdef" * 2 + "01234567")
    text = in_one_line(ranked_page.rules_first())
    assert said in text
    assert f'under "{ranked_page.WHAT_HAPPENED}"' in text
    assert "/commit/0123456789abcdef0123456789abcdef01234567)" in text


def test_commits_between_the_rules_and_the_build_are_named(monkeypatch):
    assert ranked_page.COMMITS_BETWEEN == ()
    text = in_one_line(ranked_page.rules_first())
    assert "between the rules and that run" not in text
    assert f"/commit/{ranked_page.RULES_COMMIT})" in text
    assert f"/actions/runs/{ranked_page.FIRST_TRIAL})" in text
    assert f"/actions/runs/{ranked_page.FIRST_BUILD})" in text
    assert "nobody looked at the tables of that trial" in text
    assert "No rule, limit, setting, read-out or check was changed because of a result." in text
    monkeypatch.setattr(
        ranked_page, "COMMITS_BETWEEN", (("a" * 40, "A made-up fix of a name in the SQL."),)
    )
    text = in_one_line(ranked_page.rules_first())
    assert "One commit lies between the rules and that run. None of them changed a rule:" in text
    assert "[aaaaaaa](" in text and "A made-up fix of a name in the SQL." in text


# ----------------------------------------------------------------------------------------
# The check: every outcome has its sentence
# ----------------------------------------------------------------------------------------

# The worlds of the outcomes. In the first, "Buy again" finds more buyers in 10 of the 12
# weeks. In the second, the two lists find equally many buyers in every week.
FEWER = world_with(
    {
        number: BUY_AGAIN_AHEAD
        for number in range(LIST_WEEKS)
        if number not in (QUIET_WEEK, STRONG_WEEK)
    }
)
ALL_LEVEL = world_with({number: LEVEL for number in range(LIST_WEEKS)})
A_FIRST_LOOK = (
    "So on these weeks the effort finds more buyers than a list that is made by one rule. "
    "That is a first look and not the judgement: the judgement is step 4.3, on the live weeks."
)
NOT_WORTH_IT = (
    "So on these weeks the effort does not find more buyers than a list that is made by "
    'one rule, and "Buy again" stays the list to beat. Step 4.3 still tries all lists on '
    "the live weeks."
)


def weeks_behind(count: int) -> dict:
    """The small world with so many weeks in which "Buy again" finds more buyers."""
    return tables_of(world_with({number: BUY_AGAIN_AHEAD for number in range(count)}))


def test_the_page_says_so_when_the_ranked_list_finds_more(small):
    page = page_of(small)
    assert (
        f"**{FINDS_MORE}**, by the check that was written down in advance. Over the 12 "
        "weeks together, 50.8% of the buyers bought at least one product of their ranked "
        'list, and 37.6% bought one of their "Buy again" list. The ranked list had more '
        "buyers with a hit in 12 of the 12 weeks. - The ranked list found 1,564 more buyers "
        'than "Buy again", which is 35.2% more.'
    ) in page
    assert (
        "Part one: over the 12 weeks together, the ranked list found 6,004 buyers and "
        '"Buy again" 4,440. That is more than "Buy again", so part one holds. Part two: the '
        "ranked list had more buyers with a hit in 12 of the 12 weeks, and the check asks "
        "for at least 10. So part two holds."
    ) in page
    assert f"**{FINDS_MORE}.** {A_FIRST_LOOK}" in page
    assert (
        'The list to beat is "Buy again", as step 4.1 named it. The ranked list found 1,564 '
        'more buyers than "Buy again", which is 35.2% more.'
    ) in page
    assert DOES_NOT_FIND_MORE not in page and NOT_WORTH_IT not in page
    assert "part one does not hold" not in page and "part two does not hold" not in page
    assert "cannot be read" not in page


def test_the_page_says_so_when_the_ranked_list_finds_fewer():
    tables = tables_of(FEWER)
    check = the_check(tables)
    assert not check.holds and check.weeks_ranked_ahead == 2
    assert (check.ranked_found, check.to_beat_found) == (6_004, 7_340)
    page = page_of(tables)
    assert (
        f"**{DOES_NOT_FIND_MORE}**, by the check that was written down in advance. Over the "
        "12 weeks together, 40.8% of the buyers bought at least one product of their ranked "
        'list, and 49.9% bought one of their "Buy again" list. The ranked list had more '
        "buyers with a hit in 2 of the 12 weeks. Over all weeks together the ranked list "
        'found fewer buyers than "Buy again". The check asks for more buyers on the side of '
        'the ranked list in at least 10 of the 12 weeks. - "Buy again" found 1,336 more '
        "buyers than the ranked list, which is 22.3% more."
    ) in page
    assert (
        'That is fewer than "Buy again", so part one does not hold. Part two: the ranked '
        "list had more buyers with a hit in 2 of the 12 weeks, and the check asks for at "
        "least 10. So part two does not hold."
    ) in page
    assert f"**{DOES_NOT_FIND_MORE}.** {NOT_WORTH_IT}" in page
    assert (
        'The ranked list had more buyers with a hit than "Buy again" in 2 of the 12 weeks. '
        '"Buy again" had more in 10 weeks. For'
    ) in page
    assert f"**{FINDS_MORE}" not in page and A_FIRST_LOOK not in page


def test_the_page_says_so_when_the_two_lists_are_level():
    tables = tables_of(ALL_LEVEL)
    check = the_check(tables)
    assert check.ranked_found == check.to_beat_found == 5_904
    assert not check.holds and check.weeks_ranked_ahead == 0
    page = page_of(tables)
    assert (
        "The ranked list had more buyers with a hit in 0 of the 12 weeks. Over all weeks "
        'together the ranked list and "Buy again" found equally many buyers, and the check '
        "asks for more on the side of the ranked list. The check asks for more buyers on "
        "the side of the ranked list in at least 10 of the 12 weeks. - The ranked list and "
        '"Buy again" found equally many buyers.'
    ) in page
    assert 'That is as many as "Buy again", so part one does not hold.' in page
    assert f"**{DOES_NOT_FIND_MORE}.** {NOT_WORTH_IT}" in page
    assert (
        'The ranked list had more buyers with a hit than "Buy again" in 0 of the 12 weeks. '
        "In 12 weeks the two had equally many."
    ) in page
    assert " more buyers than " not in part_of(
        page, "## What the three lists found", "## The check"
    )


@pytest.mark.parametrize(
    "behind, ahead, holds",
    [(0, 12, True), (2, 10, True), (3, 9, False), (5, 7, False)],
)
def test_the_ranked_list_has_to_be_ahead_in_enough_weeks(behind, ahead, holds):
    """More buyers over all weeks together are not enough: it takes 10 of the 12 weeks."""
    tables = weeks_behind(behind)
    check = the_check(tables)
    assert check.more_over_all_weeks and check.weeks_ranked_ahead == ahead
    assert check.holds is holds and (ahead >= plan.WEEKS_TO_WIN) is holds
    page = page_of(tables)
    verdict = FINDS_MORE if holds else DOES_NOT_FIND_MORE
    assert page.count(f"**{verdict}") == 2
    assert 'That is more than "Buy again", so part one holds.' in page
    assert (
        f"Part two: the ranked list had more buyers with a hit in {ahead} of the 12 weeks, "
        f"and the check asks for at least 10. So part two {'holds' if holds else 'does not hold'}."
    ) in page
    reason = (
        f"The ranked list had more buyers with a hit in {ahead} of the 12 weeks. The check "
        "asks for more buyers on the side of the ranked list in at least 10 of the 12 weeks."
    )
    assert (reason in page) is not holds
    assert (A_FIRST_LOOK in page) is holds and (NOT_WORTH_IT in page) is not holds
    if behind:
        assert f'"Buy again" had more in {behind} weeks.' in page


def test_a_week_in_which_the_lists_are_level_is_ahead_for_neither():
    tables = tables_of(world_with({0: LEVEL, 1: BUY_AGAIN_AHEAD}))
    assert the_list(tables, RANKED_LIST)["weeks_ahead_of_the_list_to_beat"] == 10
    assert the_list(tables, BUY_AGAIN)["weeks_ahead_of_the_list_to_beat"] is None
    assert (
        'The ranked list had more buyers with a hit than "Buy again" in 10 of the 12 weeks. '
        '"Buy again" had more in 1 week. In 1 week the two had equally many.'
    ) in page_of(tables)


def test_the_list_to_beat_is_the_one_that_step_4_1_named(small):
    """The page does not choose the list to beat. It reads it, and says which one it is."""
    assert 'named the better one as the list to beat: "Buy again".' in page_of(small)
    tables = tables_of(copy.deepcopy(WORLD), to_beat=BEST_SELLERS)
    check = the_check(tables)
    assert check.list_to_beat == BEST_SELLERS and check.holds
    assert (check.ranked_found, check.to_beat_found) == (6_004, 2_088)
    page = page_of(tables)
    assert "named the better one as the list to beat: the best-seller list." in page
    assert "## The check: does the ranked list find more buyers than the best-sellers?" in page
    assert (
        "**The ranked list finds more buyers than the best-sellers**, by the check that was "
        "written down in advance. Over the 12 weeks together, 50.8% of the buyers bought at "
        "least one product of their ranked list, and 17.7% bought one of the best-seller "
        "list. The ranked list had more buyers with a hit in 12 of the 12 weeks. - The "
        "ranked list found 3,916 more buyers than the best-seller list, which is 187.5% more."
    ) in page
    assert (
        "the ranked list found 6,004 buyers and the best-seller list 2,088. That is more "
        "than the best-seller list, so part one holds."
    ) in page
    # The other tables say which list step 4.1 named. A table that names another is refused.
    for row in tables["simple_lists"]:
        row["is_the_list_to_beat"] = row["list_name"] == BUY_AGAIN
    with pytest.raises(FindingsError, match="The list to beat is the one that step 4.1 named"):
        ranked_page.render(tables, NO_RUN)


# A world in which "Buy again" has a hit for five buyers of one week, and for nobody else.
# The tables leave that count empty.
HITS_NOT_SHOWN = [
    {
        (0, OTHER): 60,
        **{(own, PARTNER): 10 + own for own in OWN_NUMBERS},
        **{(own, OTHER): 40 - own for own in OWN_NUMBERS},
        **({(LIST_PLACES, DEEP): 5} if number == 0 else {}),
    }
    for number in range(LIST_WEEKS)
]


def test_the_check_cannot_be_read_when_a_count_is_not_shown():
    tables = tables_of(HITS_NOT_SHOWN)
    assert the_list(tables, BUY_AGAIN)["customer_weeks_with_a_hit"] is None
    assert the_list(tables, RANKED_LIST)["customer_weeks_with_a_hit"] == 2_376
    check = the_check(tables)
    assert not check.holds and not check.more_over_all_weeks and check.ahead_in_enough_weeks
    page = page_of(tables)
    assert (
        f"**{DOES_NOT_FIND_MORE}**, by the check that was written down in advance. The "
        "ranked list had more buyers with a hit in 12 of the 12 weeks. The buyers with a "
        "hit are not shown for both lists, so the first part of the check cannot be read. "
        "- Of all the products on the ranked lists,"
    ) in page
    assert (
        "Part one cannot be read: the buyers with a hit are not shown for both lists. Part "
        "two: the ranked list had more buyers with a hit in 12 of the 12 weeks"
    ) in page
    # Nothing is worked out from a count that is not shown.
    assert " more buyers than " not in part_of(
        page, "## What the three lists found", "## The check"
    )
    assert "Of all the products that the buyers bought" not in page
    assert "the measure is" not in page
    assert "| Buy again | 7,925 | not shown | not shown | 16,930 | not shown | not shown |" in (
        table_rows(tables)
    )
    assert in_one_line(WHY_A_FIGURE_IS_NOT_SHOWN) in page


@pytest.mark.parametrize(
    "more, said",
    [
        (0, 'The ranked list and "Buy again" found equally many buyers.'),
        (5, ""),
        (9, ""),
        (10, 'The ranked list found 10 more buyers than "Buy again", which is 0.2% more.'),
    ],
)
def test_a_difference_of_1_to_9_buyers_is_not_written(more, said):
    """The page works the lead of a list out from two counts. A small one is not written."""
    level = world_with({number: LEVEL for number in range(LIST_WEEKS)})
    level[0] = {**LEVEL, (1, PARTNER): LEVEL[1, PARTNER] + more}
    tables = tables_of(level)
    check = the_check(tables)
    assert check.ranked_found - check.to_beat_found == more
    ranked_page.check_the_tables(tables)
    assert ranked_page.how_much_more(tables) == said
    found = part_of(page_of(tables), "## What the three lists found", "## The check")
    assert f'The list to beat is "Buy again", as step 4.1 named it. {said}'.strip() in found
    assert (" more buyers than " in found) is (more >= SMALLEST_GROUP)


# ----------------------------------------------------------------------------------------
# The other sentences
# ----------------------------------------------------------------------------------------


def test_the_list_at_the_top_says_what_the_lists_found(small):
    top = part_of(page_of(small), "## In short", "## The rules were written first")
    for sentence in (
        'The ranked list found 1,564 more buyers than "Buy again", which is 35.2% more.',
        "Of all the products that the buyers bought, 22.3% stood on their ranked list, 16.5% "
        'on their "Buy again" list and 7.7% on the best-seller list.',
        "Of all the products on the ranked lists, 42.4% were products that the customer had "
        'bought in the 52 weeks before, 14.9% came from "Bought together" and 42.7% were '
        "best-sellers that the customer had not bought.",
        "Of the hits of the ranked list, 39.6% were on products that the customer had bought "
        'before, 25.6% on products from "Bought together" and 34.8% on best-sellers that '
        "the customer had not bought.",
        'The model leans most on the inputs of the group "How the product sells": 32.4% of '
        'what it gained came from them. The single input with the largest share is "Days '
        'since the customer last bought this product", with 18.0%.',
        "For 10.3% of the buyers all three lists hold the same products: the best-sellers "
        "of the week. They had not bought in the 52 weeks before, so no source knows "
        "anything of them. The ranked list can only put the best-sellers in another order "
        "for them.",
        "8.3% of the buyers had 12 or more products of their own. Of them 53.7% had a hit on "
        'the ranked list, 39.0% on "Buy again" and 14.6% on the best-seller list.',
        "The first place of the ranked list was bought more often than the last one: by "
        "23.2% of the buyers against 0.0%.",
        "A hit says that a list named a product that the customer bought. It does not say "
        "that showing the list would have made them buy it: nobody was shown a list.",
    ):
        assert f"- {sentence}" in top, sentence
    # The verdict, the nine sentences above and the one that says the weeks are not unseen.
    assert top.count(" - ") == 11


def test_the_figures_at_the_top_are_those_worked_out_by_hand(small):
    """The small world is simple enough to count on paper. The page has to agree."""
    # An ordinary week: 72 buyers for each number of own products from 1 to 11, 82 with
    # twelve, and 90 with none.
    with_own = [72] * 11 + [82]
    assert sum(with_own) + 90 == 964
    # The products on the ranked lists of an ordinary week, by their source.
    before = sum(count * min(own, 8) for own, count in zip(OWN_NUMBERS, with_own, strict=True))
    partners = 2 * sum(with_own)
    assert (before, partners) == (4_976, 1_748)
    # Over the 12 weeks: the strong week has 100 more buyers with three own products.
    before, partners = 12 * before + 300, 12 * partners + 200
    everything = 12 * 11_808
    assert f"{before / everything:.1%}" == "42.4%" and f"{partners / everything:.1%}" == "14.9%"
    products = ranked_page.products_by_source(small)
    assert products[BOUGHT_BEFORE] == pytest.approx(before / everything)
    assert products[BOUGHT_TOGETHER] == pytest.approx(partners / everything)
    # The hits of the ranked list: 198 a week on own products at the top, 120 on products
    # bought together and 100 more in the strong week, 174 on best-sellers.
    hits = ranked_page.hits_by_source(small)
    assert hits[BOUGHT_BEFORE] == pytest.approx(12 * 198 / 6_004)
    assert hits[BOUGHT_TOGETHER] == pytest.approx((12 * 120 + 100) / 6_004)
    assert hits[FROM_THE_BEST_SELLERS] == pytest.approx(12 * 174 / 6_004)
    assert ranked_page.of_the_sources(small) == {
        BOUGHT_BEFORE: (before, 2_376),
        BOUGHT_TOGETHER: (partners, 1_540),
        FROM_THE_BEST_SELLERS: (everything - before - partners, 2_088),
    }


def test_a_sentence_is_left_out_when_one_of_its_figures_is_not_shown(small):
    assert ranked_page.what_the_lists_cover(small)
    the_list(small, BEST_SELLERS)["share_of_bought_products_on_the_list"] = None
    assert ranked_page.what_the_lists_cover(small) == ""
    assert ranked_page.first_and_last_place(small)
    the_place(small, 1, RANKED_LIST)["share_that_bought_it"] = None
    assert ranked_page.first_and_last_place(small) == ""
    assert ranked_page.nothing_known(small)
    the_number(small, 0, RANKED_LIST)["share_of_customer_weeks"] = None
    assert ranked_page.nothing_known(small) == ""
    assert ranked_page.a_full_list(small)
    the_number(small, LIST_PLACES, BUY_AGAIN)["share_of_customer_weeks_with_a_hit"] = None
    assert ranked_page.a_full_list(small) == ""
    # The products and the hits of a source are added up over the places. One place that is
    # not shown, and no total is written.
    assert ranked_page.where_the_products_come_from(small)
    assert ranked_page.where_the_hits_come_from(small)
    assert ranked_page.how_often_a_source_is_right(small)
    the_source(small, 4, BOUGHT_TOGETHER)["customer_weeks_that_bought_it"] = None
    the_source(small, 4, BOUGHT_TOGETHER)["share_that_bought_it"] = None
    assert ranked_page.where_the_products_come_from(small)
    assert ranked_page.where_the_hits_come_from(small) == ""
    assert ranked_page.how_often_a_source_is_right(small) == ""
    assert ranked_page.the_new_source(small) == (
        '"Bought together" holds exactly the products that neither simple list could have '
        "shown: the customer had not bought them, and they were no best-sellers."
    )
    the_source(small, 4, BOUGHT_TOGETHER)["customer_weeks_with_the_source"] = None
    the_source(small, 4, BOUGHT_TOGETHER)["share_of_customer_weeks"] = None
    assert ranked_page.where_the_products_come_from(small) == ""
    assert ranked_page.lists_are_full(small) is None


def test_the_page_names_the_highest_and_the_lowest_week(small):
    page = page_of(small)
    assert (
        "For the ranked list the share of buyers with a hit was highest in the week from "
        "10 Jun 2020 (55.6%) and lowest in the week from 6 May 2020 (44.6%). For "
        '"Buy again" the share of buyers with a hit was highest in the week from 8 Apr 2020 '
        "(38.4%) and lowest in the week from 6 May 2020 (33.5%)."
    ) in page
    # Weeks that are all alike have no highest and no lowest one.
    alike = page_of(tables_of([dict(ORDINARY) for _ in range(LIST_WEEKS)]))
    assert "was highest in the week" not in alike


ONE_WEEK = "from 13 May 2020 to 19 May 2020"


@pytest.mark.parametrize(
    "without_channel_1, when, which, learned, pairs",
    [
        (
            NO_CHANNEL_1,
            "from 25 Mar 2020 to 28 Apr 2020",
            "The first three of the 12 weeks lie",
            ", and so do the last two of the 28 weeks that the model learned from",
            "every one",
        ),
        ((THE_WEEKS[5],), ONE_WEEK, "One of the 12 weeks lies", "", "six"),
        (
            (THE_WEEKS[-1],),
            "from 24 Jun 2020 to 30 Jun 2020",
            "The last of the 12 weeks lies",
            "",
            "",
        ),
        (
            (THE_WEEKS[0], THE_WEEKS[1], THE_WEEKS[6]),
            "from 8 Apr 2020 to 21 Apr 2020 and from 20 May 2020 to 26 May 2020",
            "Three of the 12 weeks lie",
            "",
            "11",
        ),
        (
            (WEEKS_OF_THE_MODEL[-1], *THE_WEEKS),
            "from 1 Apr 2020 to 30 Jun 2020",
            "All of the 12 weeks lie",
            ", and so does the last of the 28 weeks that the model learned from",
            "every one",
        ),
        # A time without sales through channel 1 that ends before the weeks of the lists, or
        # starts after them, is not named.
        ((WEEKS_OF_THE_MODEL[3], FIRST_LIVE_DAY), "", "", "", ""),
        ((), "", "", "", ""),
    ],
)
def test_the_page_names_the_weeks_without_sales_through_channel_1(
    without_channel_1, when, which, learned, pairs
):
    page = page_of(tables_of(copy.deepcopy(WORLD), without_channel_1=without_channel_1))
    band = (
        f"Nothing was sold through sales channel 1 {when}. {which} in that time: the grey "
        "band in the chart. The buyers of that time bought through the other channel only, "
        "and the lists are tried on them as on all other buyers."
    )
    unusual = (
        "**How the lists do in ordinary weeks.** Nothing was sold through sales channel 1 "
        f"{when}. {which} in that time{learned}. The buyers of that time bought through the "
        "other channel only."
    )
    counted = (
        'The pairs of "Bought together" are counted over the 13 weeks before a week, and '
        f"for {pairs} of the 12 weeks a part of those 13 weeks falls into that time."
    )
    assert (band in page) is bool(when)
    assert (unusual in page) is bool(when)
    assert (counted in page) is bool(pairs)
    assert ("[The findings page](findings.md) shows how unusual those weeks were." in page) is (
        bool(when)
    )
    if not when:
        assert "sales channel 1" not in page and "ordinary weeks" not in page
    # One bold line at the top, six stages, three choices, ten or nine things that the page
    # cannot say, and seven that the owner can change.
    assert page.count("- **") == 1 + 6 + 3 + (10 if when else 9) + 7


def test_the_time_without_channel_1_is_read_from_all_weeks_of_the_sales(small):
    """The chart shows the weeks of the lists. The sentence names the whole time."""
    assert ranked_page.time_without_channel_1(small) == [(date(2020, 3, 25), date(2020, 4, 28))]
    assert ranked_charts.weeks_without_channel_1(small) == [(THE_WEEKS[0], date(2020, 4, 28))]
    inside = ranked_page.weeks_inside(THE_WEEKS, ranked_page.time_without_channel_1(small))
    assert inside == list(THE_WEEKS[:3])
    some = ranked_page.some_of_the_weeks
    assert some(THE_WEEKS[:1], THE_WEEKS) == "the first"
    assert some(THE_WEEKS[-2:], THE_WEEKS) == "the last two"
    assert some(THE_WEEKS[2:4], THE_WEEKS) == "two"
    assert some(THE_WEEKS, THE_WEEKS) == "all"


def test_the_page_says_where_the_products_of_the_ranked_list_come_from(small):
    page = page_of(small)
    assert (
        "Every ranked list of these weeks holds 12 products, so the three shares of a place "
        "add up to 100%, apart from rounding. Of all the products on the ranked lists, 42.4% "
        "were products that the customer had bought in the 52 weeks before, 14.9% came from "
        '"Bought together" and 42.7% were best-sellers that the customer had not bought.'
    ) in page
    assert (
        "Of the hits of the ranked list, 39.6% were on products that the customer had bought "
        'before, 25.6% on products from "Bought together" and 34.8% on best-sellers that '
        "the customer had not bought. Of the products on the ranked lists that the customer "
        'had bought before, 4.0% were bought in the week. Of those from "Bought together" '
        "it was 7.3%, and of the best-sellers that the customer had not bought 3.5%."
    ) in page
    assert (
        '"Bought together" holds exactly the products that neither simple list could have '
        "shown: the customer had not bought them, and they were no best-sellers. They are "
        "14.9% of the products on the ranked lists and 25.6% of its hits."
    ) in page
    assert "A cell is blank where no list has a product of the source at the place." in page
    # The rule that gives a product one source, in the order of the SQL.
    assert (
        '"Bought before": the customer bought it in the 52 weeks before the week. If not, '
        '"Best-sellers": it is one of the 12 best-sellers of the week. If neither, "Bought '
        'together": other customers bought it in the 13 weeks before, on the same day as a '
        "product that this customer bought."
    ) in page


def test_the_page_says_what_the_model_leans_on(small):
    page = page_of(small)
    assert (
        'The model leans most on the inputs of the group "How the product sells": 32.4% of '
        'what it gained came from them. The single input with the largest share is "Days '
        'since the customer last bought this product", with 18.0%. A large share does not '
        "make an input a cause."
    ) in page
    assert "The model is told 22 things about a candidate" in page
    assert "They come in five groups. The model is made of 300 small trees." in page
    # The groups of the page are the groups of the job, with the inputs of each added up.
    assert [group["name"] for group in ranked_page.gain_of_the_groups(small)] == list(
        pipeline.GROUPS
    )
    assert [group["gain"] for group in ranked_page.gain_of_the_groups(small)] == [
        3_200,
        1_200,
        3_600,
        2_100,
        1_000,
    ]
    assert [group["inputs"] for group in ranked_page.gain_of_the_groups(small)] == [4, 3, 8, 4, 3]
    assert sum(GAINS) == 11_100


def test_two_inputs_that_are_level_at_the_top_are_not_called_the_largest():
    gains = list(GAINS)
    gains[0] = gains[2]
    tables = tables_of(copy.deepcopy(WORLD), gains=tuple(gains))
    said = ranked_page.what_the_model_leans_on(tables)
    assert "The single input with the largest share" not in said
    assert 'The model leans most on the inputs of the group "The customer and this product"' in said
    # Two groups that are level: neither is called the one that the model leans on most.
    gains = [0] * len(GAINS)
    gains[0], gains[4] = 500, 500
    splits = tuple(1 if gain else 0 for gain in gains)
    tables = tables_of(copy.deepcopy(WORLD), gains=tuple(gains), splits=splits)
    assert ranked_page.what_the_model_leans_on(tables) == ""
    assert "- The model leans" not in page_of(tables)


def test_a_model_that_made_no_split_leans_on_nothing(tmp_path):
    nothing = (0,) * len(GAINS)
    tables = tables_of(copy.deepcopy(WORLD), gains=nothing, splits=nothing)
    assert the_input(tables, "own pieces")["share_of_gain"] is None
    page = page_of(tables)
    said = (
        "The model made no split that helped it, so it leans on no input: it gives every "
        "candidate the same number, and the lower product number decides the order."
    )
    assert f"- {said}" in page and page.count(said) == 2
    # The table has blank cells: there is nothing to share. It hides nothing.
    assert "| Pieces sold in the last week | How the product sells |  |  |" in table_rows(tables)
    assert "| How the product sells | 8 |  |  |" in table_rows(tables)
    assert NOT_SHOWN not in page
    # The chart says so at every bar.
    assert ranked_charts.NO_SPLIT == "no split"
    ranked_charts.what_the_model_leans_on(tables, tmp_path)


def test_the_page_says_for_whom_the_lists_work(small):
    page = page_of(small)
    assert (
        "For 10.3% of the buyers all three lists hold the same products: the best-sellers "
        "of the week. They had not bought in the 52 weeks before, so no source knows "
        "anything of them. The ranked list can only put the best-sellers in another order "
        "for them. So in the first row of the table the three lists have the same share of "
        "buyers with a hit. Among the buyers with at least one product of their own, 53.3% "
        'had a hit on the ranked list, 38.5% on "Buy again" and 16.3% on the best-seller '
        "list."
    ) in page
    assert (
        "Read the table along a row: there the three lists are tried on the same buyers. "
        "Leaving out the first row, the ranked list has a higher share of buyers with a hit "
        'than "Buy again" in 12 of the 12 rows whose figures are shown, and a lower one in 0.'
    ) in page
    # In a world in which "Buy again" is ahead for the buyers with twelve own products.
    tables = tables_of(FEWER)
    assert (
        'than "Buy again" in 11 of the 12 rows whose figures are shown, and a lower one in 1.'
    ) in page_of(tables)
    # A row in which the two lists have the same count is neither.
    row = the_number(small, 5, RANKED_LIST)
    row["customer_weeks_with_a_hit"] = the_number(small, 5, BUY_AGAIN)["customer_weeks_with_a_hit"]
    rows = ranked_charts.by_own_products(small)[1:]
    assert ranked_page.ahead_behind_level(small, rows, "customer_weeks_with_a_hit") == (11, 0, 1)
    # A row that is not shown is not counted.
    row["customer_weeks_with_a_hit"] = None
    assert ranked_page.ahead_behind_level(small, rows, "customer_weeks_with_a_hit") == (11, 0, 0)


def test_the_page_says_which_places_of_a_list_are_right(small):
    page = page_of(small)
    assert (
        "The first place of the ranked list was bought more often than the last one: by "
        "23.2% of the buyers against 0.0%. The product of the ranked list was bought by more "
        'buyers than the product at the same place of "Buy again" at 8 of the 12 places '
        "whose figures are shown, and by fewer at 3. At 1 place the two were bought by "
        "equally many."
    ) in page


def test_the_first_place_is_called_better_only_if_it_is(small):
    # The first and the last place of the ranked list change their figures.
    first, last = the_place(small, 1, RANKED_LIST), the_place(small, LIST_PLACES, RANKED_LIST)
    for column in ("customer_weeks_that_bought_it", "share_that_bought_it"):
        first[column], last[column] = last[column], first[column]
    for name in SOURCES:
        top, end = the_source(small, 1, name), the_source(small, LIST_PLACES, name)
        for column in ("customer_weeks_that_bought_it", "share_that_bought_it"):
            top[column], end[column] = end[column], top[column]
    said = ranked_page.first_and_last_place(small)
    assert "more often" not in said
    assert said == (
        "The product at the first place of the ranked list was bought by 0.0% of the buyers "
        "and the one at the last place by 23.2%."
    )


@pytest.mark.parametrize(
    "ranked, again, said",
    [(0.2, 0.1, "higher than"), (0.1, 0.2, "lower than"), (0.15, 0.15, "the same as")],
)
def test_the_measure_of_the_competition_is_set_next_to_the_others(small, ranked, again, said):
    the_list(small, RANKED_LIST)["map_at_12"] = ranked
    the_list(small, BUY_AGAIN)["map_at_12"] = again
    page = page_of(small)
    assert (
        f"Over the 12 weeks together the measure is {ranked:.4f} for the ranked list, "
        f'{again:.4f} for "Buy again" and 0.0543 for the best-seller list. The value of the '
        f'ranked list is {said} that of "Buy again".'
    ) in page
    assert "These values cannot be set next to the leaderboard of the competition." in page
    assert "The check of this page does not use it." in page


def test_the_measure_of_the_small_world_is_the_one_worked_out_by_hand(small):
    # In an ordinary week, on the ranked list: 30 buyers of whom nothing is known with a hit
    # at place 1 of two bought products, and for each number of own products the buyers with
    # a hit at the top, at the first place from "Bought together" and at the first place of
    # a best-seller that they had not bought.
    ordinary = 30 * Fraction(1, 2) + sum(
        (10 + own) * Fraction(1, 1 + own // 4)
        + 10 * Fraction(1, first_together(own)) / (1 + own // 4)
        + 12 * Fraction(1, first_best_seller(own)) / (2 + own // 4)
        for own in OWN_NUMBERS
    )
    assert found_by(ORDINARY, RANKED_LIST).precision == ordinary
    assert the_week(small, 0, RANKED_LIST)["map_at_12"] == pytest.approx(float(ordinary / 964))
    assert the_list(small, RANKED_LIST)["map_at_12"] > the_list(small, BUY_AGAIN)["map_at_12"]
    assert 'The value of the ranked list is higher than that of "Buy again".' in page_of(small)


def test_the_page_says_what_the_model_learned_from(small):
    page = page_of(small)
    assert (
        "The model is LightGBM, with 300 trees. It learned from the buyers of the 28 weeks "
        "from 25 Sep 2019 to 7 Apr 2020: 26,992 buyers. For them the three sources brought "
        "889,840 candidates that passed the filter, 33.0 for a buyer on average. 14,056 of "
        "the candidates were bought in their week, which is 1.6% of them. The model learned "
        "from 101,634 candidates: every one that was bought, and one in 10 of the others, "
        "drawn in a fixed way."
    ) in page
    assert (
        "The buyers of those 28 weeks bought 62,384 products in all, as [the page of step "
        "4.1](simple_lists.md) counted them. 22.5% of them were among the candidates. No "
        "list can show a product that is not a candidate. So however long a list was, it "
        "could not have found more than that share of the bought products in those weeks. A "
        "list of 12 can find at most as much."
    ) in page
    assert (
        "For the 12 weeks of the lists the sources brought 385,840 candidates that passed "
        "the filter, for 11,808 buyers: 32.7 for a buyer on average. The job kept up to 12 "
        "of them for each buyer. It did not read what was bought in those weeks, so it "
        "could not count how many of these candidates were bought."
    ) in page
    # Worked out by hand: 28 ordinary weeks, with 502 buyers a week who bought a candidate.
    assert (28 * 964, 28 * 2_228, 28 * 502) == (26_992, 62_384, 14_056)
    assert 14_056 + (889_840 - 14_056) // 10 == 101_634
    # The job names its libraries and the code of its lists, and the page repeats them.
    assert (
        "The job ran with lightgbm 4.7.0 and numpy 2.5.5. Its seed is fixed and its inputs "
        "are whole numbers, so the same purchases give the same lists on every run. A short "
        "code is worked out from all lists together: `lists-0123456789abcdef`."
    ) in page


def test_the_tables_of_the_page_hold_the_figures_of_the_result_tables(small):
    rows = table_rows(small)
    for row in (
        "| Best-sellers | 11,808 | 2,088 | 17.7% | 26,976 | 2,088 | 7.7% |",
        "| Buy again | 11,808 | 4,440 | 37.6% | 26,976 | 4,440 | 16.5% |",
        "| Ranked list | 11,808 | 6,004 | 50.8% | 26,976 | 6,004 | 22.3% |",
        # Where the product at a place comes from, and how often it was bought.
        "| 1 | 89.7% | 0.0% | 10.3% |",
        "| 9 | 0.0% | 44.9% | 55.1% |",
        "| 12 | 0.0% | 0.0% | 100.0% |",
        "| 1 | 22.4% |  | 29.5% |",
        "| 9 |  | 11.3% | 2.2% |",
        "| 12 |  |  | 0.0% |",
        # The groups of inputs and two of the inputs.
        "| How the product sells | 8 | 33.1% | 32.4% |",
        "| Days since the customer last bought this product | The customer and this product "
        "| 15.8% | 18.0% |",
        "| Its place on the best-seller list | How the product sells | 6.8% | 7.2% |",
        # For whom the lists work, and which places are right.
        "| None | 10.3% | 29.5% | 29.5% | 29.5% |",
        "| 3 | 8.2% | 14.9% | 31.1% | 53.9% |",
        "| 12 or more | 8.3% | 14.6% | 39.0% | 53.7% |",
        "| 1 | 14.6% | 20.1% | 23.2% |",
        "| 12 | 0.0% | 2.2% | 0.0% |",
    ):
        assert row in rows, row
    # Seven tables with their header and their line of dashes: 3 lists, twice 12 places by
    # source, 5 groups, 22 inputs, 13 numbers of own products and 12 places.
    assert len(rows) == 7 * 2 + 3 + 2 * LIST_PLACES + 5 + 22 + (LIST_PLACES + 1) + LIST_PLACES
    assert NOT_SHOWN not in page_of(small)
    assert (
        "The 12 weeks had 11,808 buyers. All three lists are tried on the same buyers, so "
        "the first column is the same for all. Together the buyers bought 26,976 products."
    ) in page_of(small)


def test_the_page_has_plain_words_for_every_input_of_the_job():
    names = [name.replace("_", " ") for name in pipeline.INPUT_NAMES]
    assert list(NAME_OF_AN_INPUT) == names and len(names) == 22
    assert len(set(NAME_OF_AN_INPUT.values())) == len(names)
    for words in NAME_OF_AN_INPUT.values():
        # Plain words: no name of a column, and short enough for the side of a chart.
        assert "_" not in words and words[0].isupper() and len(words) <= 60
    assert len(pipeline.GROUPS) == 5 and set(pipeline.INPUTS.values()) == set(pipeline.GROUPS)


# A world in which five buyers of one week have seven own products, and nobody else has.
A_NUMBER_NOT_SHOWN = [
    {
        **{kind: count for kind, count in week.items() if kind[0] != 7},
        **({(7, OTHER): 5} if number == 0 else {}),
    }
    for number, week in enumerate(WORLD)
]


def test_a_count_of_1_to_9_customers_is_not_shown_and_the_page_is_still_written():
    tables = tables_of(A_NUMBER_NOT_SHOWN)
    for name in LISTS:
        row = the_number(tables, 7, name)
        hidden = {column for column, value in row.items() if value is None}
        assert hidden == set(row) - {"list_order", "list_name", "own_products_on_the_list"}
    ranked_page.check_the_tables(tables)
    page = page_of(tables)
    assert "| 7 | not shown | not shown | not shown | not shown |" in table_rows(tables)
    assert page.count(in_one_line(WHY_A_FIGURE_IS_NOT_SHOWN)) == 1
    # A sum with a part that is not shown is not written.
    assert ranked_page.with_own_products(tables, RANKED_LIST) is None
    assert "Among the buyers with at least one product of their own" not in page
    # The row that is not shown is not counted among the rows that are set side by side.
    assert (
        'than "Buy again" in 11 of the 11 rows whose figures are shown, and a lower one in 0.'
    ) in page
    # The five buyers are nowhere on the page: no count of the tables is added to or taken
    # from another one.
    assert ranked_page.added_up([10, None, 30]) is None and ranked_page.added_up([10, 30]) == 40
    assert ranked_page.divided(None, 10) is None and ranked_page.divided(10, 0) is None


def test_a_source_that_is_not_shown_at_a_place_is_not_worked_out(small, tmp_path):
    """The three sources of a place add up to the place. The page does not do that sum."""
    row = the_source(small, 4, BOUGHT_TOGETHER)
    row["customer_weeks_that_bought_it"] = row["share_that_bought_it"] = None
    ranked_page.check_the_tables(small)
    rows = table_rows(small)
    assert "| 4 | 0.0% | not shown | 6.9% |" in rows
    page = page_of(small)
    assert in_one_line(WHY_A_FIGURE_IS_NOT_SHOWN) in page
    assert "Of the hits of the ranked list" not in page
    assert "were bought in the week. Of those from" not in page
    assert "of the products on the ranked lists and" not in page
    # The chart of that table gets a line of words under it, and the other chart does not.
    plain = tables_of(copy.deepcopy(WORLD))
    for chart in (ranked_charts.sources_by_place, ranked_charts.bought_by_source):
        with_a_line = width_and_height(chart(small, tmp_path / "hidden"))[1]
        without = width_and_height(chart(plain, tmp_path / "plain"))[1]
        assert (with_a_line > without) is (chart is ranked_charts.bought_by_source)


# ----------------------------------------------------------------------------------------
# A sentence that is no longer true stops the page
# ----------------------------------------------------------------------------------------

# The week, the place and the number of own products that the changes below pick.
WEEK = 3
FROM_THAT_WEEK = "the week from 29 Apr 2020"
FIRST_INPUT = pipeline.INPUT_NAMES[0].replace("_", " ")


def share_again(row: dict, share: str, top: str, bottom: str) -> None:
    """Work a share of a changed row out again, so that only one thing about it is wrong."""
    row[share] = row[top] / row[bottom]


def without(rows: list[dict], column: str, value: object) -> list[dict]:
    return [row for row in rows if row[column] != value]


def of_step_4_1(tables: dict, week: date, name: str) -> dict:
    """The row that step 4.1 saved for a week and one of its two lists."""
    rows = [
        row
        for row in tables["simple_lists_weekly"]
        if row["week_start"] == week and row["list_name"] == name
    ]
    assert len(rows) == 1
    return rows[0]


def first_input(tables: dict) -> dict:
    return the_input(tables, FIRST_INPUT)


def a_list_is_missing(tables: dict) -> None:
    tables["ranked_lists"] = without(tables["ranked_lists"], "list_name", RANKED_LIST)


def two_lists_have_changed_names(tables: dict) -> None:
    best, again = the_list(tables, BEST_SELLERS), the_list(tables, BUY_AGAIN)
    best["list_name"], again["list_name"] = BUY_AGAIN, BEST_SELLERS


def no_list_is_the_list_to_beat(tables: dict) -> None:
    the_list(tables, BUY_AGAIN)["is_the_list_to_beat"] = False


def both_simple_lists_are_the_list_to_beat(tables: dict) -> None:
    the_list(tables, BEST_SELLERS)["is_the_list_to_beat"] = True


def the_ranked_list_is_the_list_to_beat(tables: dict) -> None:
    the_list(tables, BUY_AGAIN)["is_the_list_to_beat"] = False
    the_list(tables, RANKED_LIST)["is_the_list_to_beat"] = True


def another_list_to_beat_than_step_4_1_named(tables: dict) -> None:
    for row in tables["simple_lists"]:
        row["is_the_list_to_beat"] = row["list_name"] == BEST_SELLERS


def another_number_of_weeks(tables: dict) -> None:
    for name in LISTS:
        the_list(tables, name)["weeks"] = LIST_WEEKS - 1


def the_lists_have_other_buyers(tables: dict) -> None:
    the_list(tables, BEST_SELLERS)["customer_weeks"] += 10


def the_lists_have_other_bought_products(tables: dict) -> None:
    the_list(tables, BUY_AGAIN)["bought_products"] += 10


def more_buyers_with_a_hit_than_buyers(tables: dict) -> None:
    row = the_list(tables, RANKED_LIST)
    row["customer_weeks_with_a_hit"] = row["customer_weeks"] + 10


def a_share_of_the_buyers_that_is_not_its_count(tables: dict) -> None:
    the_list(tables, RANKED_LIST)["share_of_customer_weeks_with_a_hit"] += 0.01


def a_share_of_the_products_that_is_not_its_count(tables: dict) -> None:
    the_list(tables, BEST_SELLERS)["share_of_bought_products_on_the_list"] += 0.01


def more_products_on_the_list_than_were_bought(tables: dict) -> None:
    row = the_list(tables, RANKED_LIST)
    row["bought_products_on_the_list"] = row["bought_products"] + 10
    share_again(
        row,
        "share_of_bought_products_on_the_list",
        "bought_products_on_the_list",
        "bought_products",
    )


def fewer_products_on_the_list_than_buyers_with_a_hit(tables: dict) -> None:
    row = the_list(tables, BUY_AGAIN)
    row["bought_products_on_the_list"] = row["customer_weeks_with_a_hit"] - 10
    share_again(
        row,
        "share_of_bought_products_on_the_list",
        "bought_products_on_the_list",
        "bought_products",
    )


def more_than_twelve_products_on_the_list_of_a_buyer(tables: dict) -> None:
    row = the_list(tables, BEST_SELLERS)
    row["bought_products_on_the_list"] = LIST_PLACES * row["customer_weeks_with_a_hit"] + 10
    assert row["bought_products_on_the_list"] <= row["bought_products"]
    share_again(
        row,
        "share_of_bought_products_on_the_list",
        "bought_products_on_the_list",
        "bought_products",
    )


def fewer_bought_products_than_buyers(tables: dict) -> None:
    for name in LISTS:
        row = the_list(tables, name)
        row["bought_products"] = row["customer_weeks"] - 10
        share_again(
            row,
            "share_of_bought_products_on_the_list",
            "bought_products_on_the_list",
            "bought_products",
        )


def a_measure_above_its_highest_value(tables: dict) -> None:
    row = the_list(tables, RANKED_LIST)
    row["map_at_12"] = row["share_of_customer_weeks_with_a_hit"] + 0.01


def a_measure_below_its_lowest_value(tables: dict) -> None:
    row = the_list(tables, RANKED_LIST)
    row["map_at_12"] = row["share_of_customer_weeks_with_a_hit"] / 150


def the_list_to_beat_is_ahead_of_itself(tables: dict) -> None:
    the_list(tables, BUY_AGAIN)["weeks_ahead_of_the_list_to_beat"] = 3


def more_weeks_ahead_than_weeks(tables: dict) -> None:
    the_list(tables, RANKED_LIST)["weeks_ahead_of_the_list_to_beat"] = LIST_WEEKS + 1


def no_weeks_ahead_for_a_list_that_is_not_the_list_to_beat(tables: dict) -> None:
    the_list(tables, BEST_SELLERS)["weeks_ahead_of_the_list_to_beat"] = None


def a_week_has_only_two_lists(tables: dict) -> None:
    gone = the_week(tables, WEEK, BUY_AGAIN)
    tables["ranked_lists_weekly"] = [
        row for row in tables["ranked_lists_weekly"] if row is not gone
    ]


def a_week_is_missing(tables: dict) -> None:
    tables["ranked_lists_weekly"] = without(
        tables["ranked_lists_weekly"], "week_start", THE_WEEKS[WEEK]
    )


def a_live_week_among_the_weeks(tables: dict) -> None:
    for row in tables["ranked_lists_weekly"]:
        if row["week_start"] == THE_WEEKS[-1]:
            row["week_start"] = FIRST_LIVE_DAY
            row["last_day"] = FIRST_LIVE_DAY + timedelta(days=6)


def a_week_of_eight_days(tables: dict) -> None:
    the_week(tables, WEEK, BUY_AGAIN)["last_day"] += timedelta(days=1)


def a_week_with_other_buyers_for_one_list(tables: dict) -> None:
    the_week(tables, WEEK, BEST_SELLERS)["buying_customers"] += 10


def a_weekly_share_that_is_not_its_count(tables: dict) -> None:
    the_week(tables, WEEK, RANKED_LIST)["share_of_customers_with_a_hit"] += 0.01


def a_weekly_measure_out_of_its_bounds(tables: dict) -> None:
    the_week(tables, WEEK, BEST_SELLERS)["map_at_12"] = 1.5


def a_week_that_the_weekly_sales_do_not_know(tables: dict) -> None:
    tables["kpi_weekly"] = without(tables["kpi_weekly"], "week_start", THE_WEEKS[WEEK])


def other_buyers_than_the_weekly_sales(tables: dict) -> None:
    findings.one(tables["kpi_weekly"], "week_start", THE_WEEKS[WEEK])["buying_customers"] += 10


def a_week_that_step_4_1_did_not_try(tables: dict) -> None:
    tables["simple_lists_weekly"] = without(
        tables["simple_lists_weekly"], "week_start", THE_WEEKS[WEEK]
    )


def other_hits_of_a_simple_list_than_step_4_1_counted(tables: dict) -> None:
    of_step_4_1(tables, THE_WEEKS[WEEK], BUY_AGAIN)["customers_with_a_hit"] += 10


def another_measure_of_a_simple_list_than_step_4_1_worked_out(tables: dict) -> None:
    of_step_4_1(tables, THE_WEEKS[WEEK], BEST_SELLERS)["map_at_12"] += 0.001


def weeks_that_do_not_add_up(tables: dict) -> None:
    for name in LISTS:
        row = the_list(tables, name)
        row["customer_weeks"] += 10
        share_again(
            row, "share_of_customer_weeks_with_a_hit", "customer_weeks_with_a_hit", "customer_weeks"
        )


def weeks_ahead_that_the_weeks_do_not_count(tables: dict) -> None:
    the_list(tables, RANKED_LIST)["weeks_ahead_of_the_list_to_beat"] = LIST_WEEKS - 1


def a_number_of_own_products_is_missing(tables: dict) -> None:
    tables["ranked_lists_by_own_products"] = without(
        tables["ranked_lists_by_own_products"], "own_products_on_the_list", 5
    )


def a_number_with_other_buyers_for_one_list(tables: dict) -> None:
    the_number(tables, 5, BEST_SELLERS)["customer_weeks"] += 10


def a_share_of_all_buyers_that_is_not_its_count(tables: dict) -> None:
    for name in LISTS:
        the_number(tables, 5, name)["share_of_customer_weeks"] += 0.01


def other_hits_for_buyers_of_whom_nothing_is_known(tables: dict) -> None:
    row = the_number(tables, 0, RANKED_LIST)
    row["customer_weeks_with_a_hit"] -= 10
    row["bought_products_on_the_list"] -= 10
    share_again(
        row, "share_of_customer_weeks_with_a_hit", "customer_weeks_with_a_hit", "customer_weeks"
    )
    share_again(
        row,
        "share_of_bought_products_on_the_list",
        "bought_products_on_the_list",
        "bought_products",
    )


def numbers_that_do_not_add_up(tables: dict) -> None:
    for name in LISTS:
        row = the_number(tables, 5, name)
        row["customer_weeks"] += 10
        share_again(
            row, "share_of_customer_weeks_with_a_hit", "customer_weeks_with_a_hit", "customer_weeks"
        )
        row["share_of_customer_weeks"] = (
            row["customer_weeks"] / the_list(tables, name)["customer_weeks"]
        )


def other_buyers_with_a_score_than_stage_2(tables: dict) -> None:
    week = findings.one(tables["target_weekly"], "week_start", THE_WEEKS[WEEK])
    week["scored_customers_who_bought"] += 10


def other_buyers_without_a_score_than_stage_2(tables: dict) -> None:
    week = findings.one(tables["target_weekly"], "week_start", THE_WEEKS[WEEK])
    week["buying_customers_not_scored"] += 10


def a_week_that_the_table_of_the_target_does_not_know(tables: dict) -> None:
    tables["target_weekly"] = without(tables["target_weekly"], "week_start", THE_WEEKS[WEEK])


def a_place_is_missing(tables: dict) -> None:
    tables["ranked_lists_by_place"] = without(tables["ranked_lists_by_place"], "place", 4)


def a_place_with_other_buyers(tables: dict) -> None:
    row = the_place(tables, 4, BEST_SELLERS)
    row["customer_weeks"] += 10
    share_again(row, "share_that_bought_it", "customer_weeks_that_bought_it", "customer_weeks")


def a_share_of_a_place_that_is_not_its_count(tables: dict) -> None:
    the_place(tables, 4, RANKED_LIST)["share_that_bought_it"] += 0.01


def more_buyers_bought_a_place_than_there_are(tables: dict) -> None:
    row = the_place(tables, 4, RANKED_LIST)
    row["customer_weeks_that_bought_it"] = row["customer_weeks"] + 10
    share_again(row, "share_that_bought_it", "customer_weeks_that_bought_it", "customer_weeks")


def places_that_do_not_add_up(tables: dict) -> None:
    row = the_place(tables, 2, BUY_AGAIN)
    row["customer_weeks_that_bought_it"] += 10
    share_again(row, "share_that_bought_it", "customer_weeks_that_bought_it", "customer_weeks")


def shares_of_a_source_again(row: dict) -> None:
    share_again(row, "share_of_customer_weeks", "customer_weeks_with_the_source", "customer_weeks")
    share_again(
        row,
        "share_that_bought_it",
        "customer_weeks_that_bought_it",
        "customer_weeks_with_the_source",
    )


def a_source_is_missing_at_a_place(tables: dict) -> None:
    gone = the_source(tables, 4, BOUGHT_TOGETHER)
    tables["ranked_lists_by_source"] = [
        row for row in tables["ranked_lists_by_source"] if row is not gone
    ]


def the_sources_in_another_order(tables: dict) -> None:
    for row in tables["ranked_lists_by_source"]:
        row["source_order"] = {1: 1, 2: 3, 3: 2}[row["source_order"]]


def a_source_with_other_lists(tables: dict) -> None:
    row = the_source(tables, 4, BOUGHT_TOGETHER)
    row["customer_weeks"] += 10
    shares_of_a_source_again(row)


def a_share_of_a_source_that_is_not_its_count(tables: dict) -> None:
    the_source(tables, 2, BOUGHT_BEFORE)["share_of_customer_weeks"] += 0.01


def a_share_bought_from_a_source_that_is_not_its_count(tables: dict) -> None:
    the_source(tables, 9, BOUGHT_TOGETHER)["share_that_bought_it"] += 0.01


def more_bought_than_stood_at_a_place_of_a_source(tables: dict) -> None:
    row = the_source(tables, 9, BOUGHT_TOGETHER)
    row["customer_weeks_that_bought_it"] = row["customer_weeks_with_the_source"] + 10
    shares_of_a_source_again(row)


def more_products_than_lists_at_a_place(tables: dict) -> None:
    row = the_source(tables, 4, FROM_THE_BEST_SELLERS)
    row["customer_weeks_with_the_source"] += 10
    shares_of_a_source_again(row)


def a_gap_in_the_lists(tables: dict) -> None:
    row = the_source(tables, 5, FROM_THE_BEST_SELLERS)
    row["customer_weeks_with_the_source"] -= 20
    assert row["customer_weeks_with_the_source"] >= row["customer_weeks_that_bought_it"]
    shares_of_a_source_again(row)


def sources_that_do_not_add_up_to_the_place(tables: dict) -> None:
    row = the_source(tables, 1, BOUGHT_BEFORE)
    row["customer_weeks_that_bought_it"] += 10
    assert row["customer_weeks_that_bought_it"] <= row["customer_weeks_with_the_source"]
    shares_of_a_source_again(row)


def an_input_is_missing(tables: dict) -> None:
    last = max(row["input_order"] for row in tables["ranked_lists_inputs"])
    tables["ranked_lists_inputs"] = without(tables["ranked_lists_inputs"], "input_order", last)


def a_gap_in_the_numbers_of_the_inputs(tables: dict) -> None:
    max(tables["ranked_lists_inputs"], key=lambda row: row["input_order"])["input_order"] += 1


def an_input_that_the_page_has_no_words_for(tables: dict) -> None:
    first_input(tables)["input_name"] = "an input of tomorrow"


def a_group_with_two_names(tables: dict) -> None:
    first_input(tables)["group_name"] = "Another group"


def two_groups_with_one_name(tables: dict) -> None:
    name = first_input(tables)["group_name"]
    for row in tables["ranked_lists_inputs"]:
        if row["group_order"] == 2:
            row["group_name"] = name


def a_group_without_its_number(tables: dict) -> None:
    for row in tables["ranked_lists_inputs"]:
        if row["group_order"] == len(pipeline.GROUPS):
            row["group_order"] += 1


def an_input_away_from_its_group(tables: dict) -> None:
    rows = ranked_charts.inputs(tables)
    for column in ("group_order", "group_name"):
        rows[0][column], rows[-1][column] = rows[-1][column], rows[0][column]


def a_gain_without_a_split(tables: dict) -> None:
    first_input(tables)["splits"] = 0


def a_negative_gain(tables: dict) -> None:
    first_input(tables)["gain"] *= -1


def a_share_of_the_splits_that_is_not_its_figure(tables: dict) -> None:
    first_input(tables)["share_of_splits"] += 0.01


def a_share_of_the_gain_that_is_not_its_figure(tables: dict) -> None:
    first_input(tables)["share_of_gain"] += 0.01


def a_share_that_is_missing(tables: dict) -> None:
    first_input(tables)["share_of_gain"] = None


def two_rows_about_the_model(tables: dict) -> None:
    tables["ranked_lists_model"] = tables["ranked_lists_model"] * 2


def another_number_of_trees(tables: dict) -> None:
    the_model(tables)["trees"] -= 1


def the_model_learned_from_other_weeks(tables: dict) -> None:
    the_model(tables)["first_training_week"] += timedelta(weeks=1)


def lists_for_other_weeks(tables: dict) -> None:
    the_model(tables)["list_weeks"] = LIST_WEEKS - 1


def more_candidates_bought_than_learned_from(tables: dict) -> None:
    model = the_model(tables)
    model["training_candidates_bought"] = model["candidates_learned_from"] + 10


def more_candidates_than_the_sources_can_bring(tables: dict) -> None:
    model = the_model(tables)
    model["training_candidates"] = (
        ranked_page.MOST_CANDIDATES * model["training_customer_weeks"] + 1
    )


def more_candidates_of_the_lists_than_the_sources_can_bring(tables: dict) -> None:
    model = the_model(tables)
    model["candidates_of_the_lists"] = (
        ranked_page.MOST_CANDIDATES * model["customer_weeks_with_a_list"] + 1
    )


def a_buyer_without_a_list(tables: dict) -> None:
    the_model(tables)["customer_weeks_with_a_list"] -= 10


def more_products_on_the_lists_than_candidates(tables: dict) -> None:
    model = the_model(tables)
    model["candidates_of_the_lists"] = LIST_PLACES * model["customer_weeks_with_a_list"] - 10


def a_week_of_the_model_that_step_4_1_did_not_try(tables: dict) -> None:
    tables["simple_lists_weekly"] = without(
        tables["simple_lists_weekly"], "week_start", WEEKS_OF_THE_MODEL[3]
    )


def the_model_learned_from_other_buyers_than_step_4_1_counted(tables: dict) -> None:
    the_model(tables)["training_customer_weeks"] += 10


def more_candidates_bought_than_products_were_bought(tables: dict) -> None:
    model = the_model(tables)
    model["training_candidates_bought"] = ranked_page.bought_in_the_weeks_of_the_model(tables) + 10
    assert model["training_candidates_bought"] <= model["candidates_learned_from"]


# Each change with a part of the sentence that the tables no longer support.
CHANGES: list[tuple[Callable[[dict], None], str]] = [
    (a_list_is_missing, "one row for each list, in the order of the page"),
    (two_lists_have_changed_names, "one row for each list, in the order of the page"),
    (no_list_is_the_list_to_beat, "Exactly one of the two simple lists is the list to beat"),
    (
        both_simple_lists_are_the_list_to_beat,
        "Exactly one of the two simple lists is the list to beat",
    ),
    (
        the_ranked_list_is_the_list_to_beat,
        "Exactly one of the two simple lists is the list to beat",
    ),
    (
        another_list_to_beat_than_step_4_1_named,
        "The list to beat is the one that step 4.1 named",
    ),
    (another_number_of_weeks, "The lists are tried on 12 weeks"),
    (the_lists_have_other_buyers, "All three lists are tried on the same buyers: customer_weeks"),
    (
        the_lists_have_other_bought_products,
        "All three lists are tried on the same buyers: bought_products",
    ),
    (more_buyers_with_a_hit_than_buyers, "No more buyers have a hit than there are: Ranked list"),
    (a_share_of_the_buyers_that_is_not_its_count, "the buyers with a hit of Ranked list"),
    (
        a_share_of_the_products_that_is_not_its_count,
        "the bought products on the list of Best-sellers",
    ),
    (
        more_products_on_the_list_than_were_bought,
        "No more products are on the list than bought: Ranked list",
    ),
    (
        fewer_products_on_the_list_than_buyers_with_a_hit,
        "The bought products on the list fit the buyers with a hit: Buy again",
    ),
    (
        more_than_twelve_products_on_the_list_of_a_buyer,
        "The bought products on the list fit the buyers with a hit: Best-sellers",
    ),
    (fewer_bought_products_than_buyers, "Every buyer bought at least one product: Best-sellers"),
    (
        a_measure_above_its_highest_value,
        "The measure of the competition lies within its bounds: Ranked list",
    ),
    (
        a_measure_below_its_lowest_value,
        "The measure of the competition lies within its bounds: Ranked list",
    ),
    (the_list_to_beat_is_ahead_of_itself, "The list to beat is not ahead of itself"),
    (
        more_weeks_ahead_than_weeks,
        "A list is ahead of the list to beat in 0 to 12 weeks: Ranked list",
    ),
    (
        no_weeks_ahead_for_a_list_that_is_not_the_list_to_beat,
        "A list is ahead of the list to beat in 0 to 12 weeks: Best-sellers",
    ),
    (a_week_has_only_two_lists, "Every week has one row for each list"),
    (a_week_is_missing, "The weeks of the lists are the 12 judging weeks of stage 2"),
    (a_live_week_among_the_weeks, "The weeks of the lists are the 12 judging weeks of stage 2"),
    (a_week_of_eight_days, f"A week has seven days: {FROM_THAT_WEEK}"),
    (
        a_week_with_other_buyers_for_one_list,
        f"All three lists have the same buyers in {FROM_THAT_WEEK}",
    ),
    (
        a_weekly_share_that_is_not_its_count,
        f"the buyers with a hit of Ranked list in {FROM_THAT_WEEK}",
    ),
    (
        a_weekly_measure_out_of_its_bounds,
        f"The measure of the competition lies within its bounds: Best-sellers, {FROM_THAT_WEEK}",
    ),
    (a_week_that_the_weekly_sales_do_not_know, f"The weekly sales know {FROM_THAT_WEEK}"),
    (
        other_buyers_than_the_weekly_sales,
        f"The buyers are the buyers of the weekly sales in {FROM_THAT_WEEK}",
    ),
    (a_week_that_step_4_1_did_not_try, f"Step 4.1 tried its lists on {FROM_THAT_WEEK}"),
    (
        other_hits_of_a_simple_list_than_step_4_1_counted,
        f"The figures of a simple list are those of step 4.1: Buy again, {FROM_THAT_WEEK}",
    ),
    (
        another_measure_of_a_simple_list_than_step_4_1_worked_out,
        f"The measure of a simple list is that of step 4.1: Best-sellers, {FROM_THAT_WEEK}",
    ),
    (
        weeks_that_do_not_add_up,
        "The weeks add up to all weeks together: customer_weeks of Best-sellers",
    ),
    (
        weeks_ahead_that_the_weeks_do_not_count,
        "The weeks in which a list is ahead are counted from the weeks: Ranked list",
    ),
    (
        a_number_of_own_products_is_missing,
        "The buyers are sorted by 0 to 12 own products, with one row for each list",
    ),
    (
        a_number_with_other_buyers_for_one_list,
        "All three lists have the same buyers: 5 own products",
    ),
    (a_share_of_all_buyers_that_is_not_its_count, "the buyers of Best-sellers, 5 own products"),
    (
        other_hits_for_buyers_of_whom_nothing_is_known,
        "For buyers without an own product every list holds the best-sellers: "
        "customer_weeks_with_a_hit of Ranked list",
    ),
    (
        numbers_that_do_not_add_up,
        "The numbers of own products add up to all buyers: customer_weeks of Best-sellers",
    ),
    (
        other_buyers_with_a_score_than_stage_2,
        "The buyers with an own product are the buyers with a score of stage 2",
    ),
    (
        other_buyers_without_a_score_than_stage_2,
        "The buyers without an own product are the buyers without a score of stage 2",
    ),
    (
        a_week_that_the_table_of_the_target_does_not_know,
        "The table of the target knows every week of the lists",
    ),
    (a_place_is_missing, "The table of the places has the places 1 to 12"),
    (a_place_with_other_buyers, "Every buyer has a list of each kind: Best-sellers, place 4"),
    (
        a_share_of_a_place_that_is_not_its_count,
        "the buyers who bought the product of Ranked list at place 4",
    ),
    (
        more_buyers_bought_a_place_than_there_are,
        "No more buyers bought a product than there are: Ranked list, place 4",
    ),
    (places_that_do_not_add_up, "The places add up to the bought products on the list: Buy again"),
    (
        a_source_is_missing_at_a_place,
        "The table of the sources has the places 1 to 12, with one row for each source",
    ),
    (the_sources_in_another_order, "The sources have the order of the page"),
    (a_source_with_other_lists, "Every buyer has one ranked list: Bought together, place 4"),
    (
        a_share_of_a_source_that_is_not_its_count,
        "the lists with a product of Bought before at place 2",
    ),
    (
        a_share_bought_from_a_source_that_is_not_its_count,
        "the bought products of Bought together at place 9",
    ),
    (
        more_bought_than_stood_at_a_place_of_a_source,
        "No more were bought than stood there: Bought together, place 9",
    ),
    (more_products_than_lists_at_a_place, "No more products than lists stand at place 4"),
    (a_gap_in_the_lists, "Fewer lists hold a product further down: place 6"),
    (
        sources_that_do_not_add_up_to_the_place,
        "The three sources add up to the buyers who bought the product at place 1",
    ),
    (an_input_is_missing, "plain words for every input of the model, and for no other"),
    (a_gap_in_the_numbers_of_the_inputs, "The inputs are numbered from 1 on without a gap"),
    (
        an_input_that_the_page_has_no_words_for,
        "plain words for every input of the model, and for no other",
    ),
    (a_group_with_two_names, "A group of inputs has one name"),
    (two_groups_with_one_name, "numbered from 1 on, each with a name of its own"),
    (a_group_without_its_number, "numbered from 1 on, each with a name of its own"),
    (an_input_away_from_its_group, "The inputs of a group stand together"),
    (
        a_gain_without_a_split,
        f"An input has no negative figure and no gain without a split: {FIRST_INPUT}",
    ),
    (
        a_negative_gain,
        f"An input has no negative figure and no gain without a split: {FIRST_INPUT}",
    ),
    (a_share_of_the_splits_that_is_not_its_figure, f"the splits on {FIRST_INPUT}"),
    (a_share_of_the_gain_that_is_not_its_figure, f"the gain of {FIRST_INPUT}"),
    (
        a_share_that_is_missing,
        f"A share is given wherever there is something to share: {FIRST_INPUT}",
    ),
    (two_rows_about_the_model, "The table about the model has one row"),
    (another_number_of_trees, "The model has 300 trees"),
    (
        the_model_learned_from_other_weeks,
        "The model learned from the 28 weeks before the weeks of the lists",
    ),
    (lists_for_other_weeks, "The lists are made for the 12 judging weeks"),
    (
        more_candidates_bought_than_learned_from,
        "The model learned from some of the candidates, and from every one that was bought",
    ),
    (
        more_candidates_than_the_sources_can_bring,
        "The model learned from some of the candidates, and from every one that was bought",
    ),
    (
        more_candidates_of_the_lists_than_the_sources_can_bring,
        "A buyer has at most 60 candidates",
    ),
    (a_buyer_without_a_list, "Every buyer of the weeks of the lists has a list"),
    (
        more_products_on_the_lists_than_candidates,
        "Every product on a list is one of the candidates of the lists",
    ),
    (
        a_week_of_the_model_that_step_4_1_did_not_try,
        "Step 4.1 tried its lists on every week that the model learned from",
    ),
    (
        the_model_learned_from_other_buyers_than_step_4_1_counted,
        "The model learned from the buyers that step 4.1 counted",
    ),
    (
        more_candidates_bought_than_products_were_bought,
        "No more candidates were bought than products were bought",
    ),
]


@pytest.mark.parametrize(
    "change, sentence", CHANGES, ids=[change.__name__ for change, _ in CHANGES]
)
def test_a_sentence_that_is_no_longer_true_stops_the_page(small, change, sentence):
    ranked_page.render(small, NO_RUN)
    change(small)
    with pytest.raises(FindingsError) as stopped:
        ranked_page.render(small, NO_RUN)
    assert str(stopped.value).startswith("The tables no longer support this sentence: ")
    assert sentence in str(stopped.value)


def test_the_changes_are_81_and_each_has_a_name_of_its_own():
    assert len(CHANGES) == len({change.__name__ for change, _ in CHANGES}) == 81


def test_two_figures_that_differ_in_the_last_digits_are_the_same_figure(small):
    """BigQuery and the page divide in their own ways, so the last digits can differ."""
    page = ranked_page.render(small, NO_RUN)
    for name in RANKED_LISTS.tables:
        for row in small[name.name]:
            for column, value in row.items():
                if isinstance(value, float) and column.startswith("share"):
                    row[column] = value * (1 + 1e-13)
    assert ranked_page.render(small, NO_RUN) == page


def test_the_tables_of_the_made_up_world_pass_what_the_page_asks_of_them(made_up):
    ranked_page.check_the_tables(made_up)


# ----------------------------------------------------------------------------------------
# The charts
# ----------------------------------------------------------------------------------------


def test_every_chart_can_be_drawn(made_up, small, tmp_path):
    for name, tables in (("made_up", made_up), ("small", small)):
        drawn = ranked_charts.draw_all(tables, tmp_path / name)
        assert [path.stem for path in drawn] == [chart.__name__ for chart in ranked_charts.CHARTS]
        for path in drawn:
            assert path.read_bytes().startswith(PNG_START)
            width, height = width_and_height(path)
            assert width == round(charts.WIDTH * charts.DPI)
            # The chart of the inputs has a bar for each of the 22 inputs, so it is the
            # highest chart of the project.
            if path.stem == "what_the_model_leans_on":
                assert 1400 < height < 1800
            else:
                assert 400 < height < 1000
        # Drawn twice from the same tables, a picture is the same file.
        again = ranked_charts.draw_all(tables, tmp_path / name / "again")
        for picture, same_picture in zip(drawn, again, strict=True):
            assert picture.read_bytes() == same_picture.read_bytes()


def test_the_charts_can_be_drawn_when_figures_are_left_empty(small, tmp_path):
    ranked_charts.draw_all(small, tmp_path / "all shown")
    for world, higher in (
        (A_NUMBER_NOT_SHOWN, ("three_lists_by_own_products",)),
        (
            HITS_NOT_SHOWN,
            ("three_lists_by_week", "three_lists_by_own_products", "three_lists_by_place"),
        ),
    ):
        folder = tmp_path / higher[0] / str(len(higher))
        tables = tables_of(world)
        assert len(ranked_charts.draw_all(tables, folder)) == len(ranked_charts.CHARTS)
        # A picture with a line of words under it is higher than one without.
        for chart in ranked_charts.CHARTS:
            with_a_line = width_and_height(folder / f"{chart.__name__}.png")[1]
            without_one = width_and_height(tmp_path / "all shown" / f"{chart.__name__}.png")[1]
            assert (with_a_line > without_one) is (chart.__name__ in higher), chart.__name__


def test_a_gap_in_a_line_is_explained_only_if_it_hides_a_count(made_up, small):
    hidden = ranked_charts.a_count_is_not_shown
    # In the made-up world no buyer has six or more own products: nothing to count there,
    # and nothing hidden. Its buyers with fewer than three are too few to be shown.
    rows = ranked_charts.by_own_products(made_up)
    assert rows[LIST_PLACES][RANKED_LIST]["customer_weeks"] == 0
    assert rows[LIST_PLACES][RANKED_LIST]["share_of_customer_weeks_with_a_hit"] is None
    assert not hidden(rows[6:], "customer_weeks_with_a_hit")
    assert rows[0][RANKED_LIST]["customer_weeks"] is None
    assert hidden(rows[:3], "customer_weeks_with_a_hit")
    assert hidden(
        ranked_charts.by_own_products(tables_of(A_NUMBER_NOT_SHOWN)), "customer_weeks_with_a_hit"
    )
    assert hidden(ranked_charts.weeks(tables_of(HITS_NOT_SHOWN)), "customers_with_a_hit")
    assert hidden(
        ranked_charts.by_place(tables_of(HITS_NOT_SHOWN)), "customer_weeks_that_bought_it"
    )
    # A source that has no product at a place has no share of bought products there. That is
    # a gap with nothing behind it.
    assert the_source(small, 12, BOUGHT_BEFORE)["customer_weeks_with_the_source"] == 0
    assert the_source(small, 12, BOUGHT_BEFORE)["share_that_bought_it"] is None
    for column in ("customer_weeks_with_the_source", "customer_weeks_that_bought_it"):
        assert not ranked_charts.a_source_is_not_shown(small, column)
    the_source(small, 4, BOUGHT_TOGETHER)["customer_weeks_with_the_source"] = None
    assert ranked_charts.a_source_is_not_shown(small, "customer_weeks_with_the_source")
    assert ranked_charts.A_GAP_IS_NOT_SHOWN == (
        "A gap in a line: the figure rests on a count of 1 to 9 customers and is not shown."
    )


def test_a_colour_means_the_same_list_in_every_chart():
    # The two simple lists keep the colours of the page of step 4.1.
    assert {name: ranked_charts.COLOUR[name] for name in lists_charts.COLOUR} == lists_charts.COLOUR
    assert ranked_charts.COLOUR == {
        BEST_SELLERS: charts.ORANGE,
        BUY_AGAIN: charts.BLUE,
        RANKED_LIST: ranked_charts.GREEN,
    }
    assert len(set(ranked_charts.COLOUR.values())) == len(LISTS) == 3
    assert re.fullmatch(r"#[0-9a-f]{6}", ranked_charts.GREEN)
    assert list(ranked_charts.NAME_IN_A_KEY) == list(LISTS)
    assert ranked_charts.NAME_IN_A_KEY[RANKED_LIST] == "The ranked list"
    # The small charts name the first and the last place along the bottom.
    assert ranked_charts.PLACES_WITH_A_NAME[0] == 1
    assert ranked_charts.PLACES_WITH_A_NAME[-1] == LIST_PLACES
    assert lists_charts.name_of_a_number(ranked_charts.MOST_OWN_PRODUCTS) == "12 or more"


def test_the_chart_of_the_inputs_has_the_input_with_the_largest_gain_at_the_top(small):
    rows = ranked_charts.inputs_by_gain(small)
    assert [row["gain"] for row in rows] == sorted(GAINS, reverse=True)
    assert rows[0]["input_name"] == "days since own purchase"
    # Inputs with the same gain keep the order of the job.
    for row in small["ranked_lists_inputs"]:
        row["gain"] = 100
    assert [row["input_name"] for row in ranked_charts.inputs_by_gain(small)] == [
        name.replace("_", " ") for name in pipeline.INPUT_NAMES
    ]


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
    )
    folders = [module.FOLDER for module in others] + [ranked_charts.FOLDER]
    assert len(set(folders)) == len(others) + 1
    assert ranked_charts.FOLDER.parent == RANKED_LISTS.folder
    names = {chart.__name__ for chart in ranked_charts.CHARTS}
    assert len(names) == len(ranked_charts.CHARTS) == 6
    for other in others:
        assert not names & {chart.__name__ for chart in other.CHARTS}


# ----------------------------------------------------------------------------------------
# The page in the repository, and the saved tables it is written from
# ----------------------------------------------------------------------------------------
#
# Everything from here on was added after the result was known. No test above was changed
# for it: the tests above are those that were pushed with the code of the page.

PAGE = ROOT / ranked_page.PAGE
SAVED = ROOT / RANKED_LISTS.folder
CHARTS = ROOT / ranked_charts.FOLDER
# The heading on the decisions page under which everything is listed that was changed on
# the page of the step, or noticed about it, after its result was known.
WHAT_HAPPENED = ranked_page.WHAT_HAPPENED
# The run that printed the tables of this step for the first time. Every later step prints
# all tables again, and the saved tables then name that later run. The decisions page tells
# what happened when the ranked lists were made, so it keeps naming this one.
FIRST_PRINT = "52208773467"
# The checks that GitHub ran on the commit with the code of the page. The tables were
# printed while those checks were still running.
CHECKS_ON_THE_CODE_OF_THE_PAGE = "52208753968"
# How many rows each of the seven tables has.
ROWS_OF_THE_TABLES = {
    "ranked_lists": len(LISTS),
    "ranked_lists_weekly": len(LISTS) * LIST_WEEKS,
    "ranked_lists_by_own_products": len(LISTS) * (LIST_PLACES + 1),
    "ranked_lists_by_place": len(LISTS) * LIST_PLACES,
    "ranked_lists_by_source": len(SOURCES) * LIST_PLACES,
    "ranked_lists_inputs": len(pipeline.INPUT_NAMES),
    "ranked_lists_model": 1,
}
# The columns of the seven tables that count buyers. A customer who bought in a week is a
# buyer of that week, so each of them counts customers or customer-weeks.
COUNTS_OF_BUYERS = (
    "customer_weeks",
    "customer_weeks_with_a_hit",
    "buying_customers",
    "customers_with_a_hit",
    "customer_weeks_that_bought_it",
    "customer_weeks_with_the_source",
    "training_customer_weeks",
    "customer_weeks_with_a_list",
)
# What a list found for some buyers, as four counts.
FOUND = (
    "customer_weeks",
    "customer_weeks_with_a_hit",
    "bought_products",
    "bought_products_on_the_list",
)


@pytest.fixture(scope="module")
def saved() -> tuple[dict, str]:
    """The four sets of saved tables together, as the page reads them, and their run."""
    tables, runs = {}, set()
    for table_set in (BUSINESS_QUESTIONS, TARGET_AND_FEATURES, SIMPLE_LISTS, RANKED_LISTS):
        answers, run = saved_answers(table_set, ROOT / table_set.folder)
        tables.update(answers)
        runs.add(run)
    assert len(runs) == 1, "the saved tables come from different runs"
    return tables, runs.pop()


@pytest.fixture(scope="module")
def page() -> str:
    return PAGE.read_text(encoding="utf-8")


def test_the_saved_tables_are_complete_and_unchanged(saved):
    tables, run = saved
    assert run.isdigit()
    names = [table.name for table in RANKED_LISTS.tables]
    assert names == list(ROWS_OF_THE_TABLES)
    assert set(tables) >= set(names)
    files = sorted(path.name for path in SAVED.iterdir() if path.is_file())
    assert files == sorted([SOURCE_FILE, *(f"{name}.csv" for name in names)])
    assert {name: len(tables[name]) for name in names} == ROWS_OF_THE_TABLES
    assert list(ROWS_OF_THE_TABLES.values()) == [3, 36, 39, 36, 36, 22, 1]


def test_a_number_changed_by_hand_in_a_saved_table_is_noticed(tmp_path):
    folder = tmp_path / "copy"
    shutil.copytree(SAVED, folder, ignore=shutil.ignore_patterns("charts"))
    assert saved_answers(RANKED_LISTS, folder)[1].isdigit()

    file = folder / "ranked_lists.csv"
    text = file.read_text(encoding="utf-8")
    third_list = f"\n3,{RANKED_LIST},"
    assert text.count(third_list) == 1
    file.write_text(text.replace(third_list, third_list + "1"), encoding="utf-8")
    with pytest.raises(AnswersError, match=r"ranked_lists\.csv was changed"):
        saved_answers(RANKED_LISTS, folder)


def test_the_page_is_exactly_what_the_code_writes_from_the_saved_tables(saved, page):
    """If this fails, run: uv run python -m retail.reports.ranked_page"""
    tables, run = saved
    assert ranked_page.render(tables, run) == page


def found_in_the_weeks(tables: dict) -> tuple[dict[str, int], int, int]:
    """Counted here from the weekly table alone: the buyers with a hit of each list over all
    weeks together, the buyers of all weeks, and in how many weeks the ranked list had more
    buyers with a hit than "Buy again"."""
    found = dict.fromkeys(LISTS, 0)
    buyers = ahead = 0
    weeks = ranked_charts.weeks(tables)
    assert len(weeks) == LIST_WEEKS
    for week in weeks:
        hits = {name: week[name]["customers_with_a_hit"] for name in LISTS}
        assert None not in hits.values(), "a count of the check is not shown"
        # All three lists are tried on the same buyers of the week.
        assert len({week[name]["buying_customers"] for name in LISTS}) == 1
        buyers += week[RANKED_LIST]["buying_customers"]
        for name in LISTS:
            found[name] += hits[name]
        if hits[RANKED_LIST] > hits[BUY_AGAIN]:
            ahead += 1
    return found, buyers, ahead


def test_the_verdict_on_the_page_is_the_verdict_of_the_saved_tables(saved, page):
    """Worked out here a second time, straight from the counts of the single weeks. The
    check of the step reads the table of all weeks together, which this test does not."""
    tables, _ = saved
    found, buyers, ahead = found_in_the_weeks(tables)
    # The list to beat is the one that step 4.1 named, in its own saved table.
    named = [row["list_name"] for row in tables["simple_lists"] if row["is_the_list_to_beat"]]
    assert named == [BUY_AGAIN]
    more = found[RANKED_LIST] > found[BUY_AGAIN]
    # The check asks for at least 10 of the 12 weeks.
    assert (LIST_WEEKS, plan.WEEKS_TO_WIN) == (12, 10)
    in_enough_weeks = ahead >= 10
    holds = more and in_enough_weeks
    check = the_check(tables)
    assert check.list_to_beat == BUY_AGAIN
    assert check.more_over_all_weeks is more
    assert check.ahead_in_enough_weeks is in_enough_weeks
    assert check.holds is holds
    assert check.weeks_ranked_ahead == ahead
    assert (check.ranked_found, check.to_beat_found) == (found[RANKED_LIST], found[BUY_AGAIN])
    text = in_one_line(page)
    assert (f"**{FINDS_MORE}.**" in text) is holds
    assert (f"**{FINDS_MORE}**, by the check" in text) is holds
    assert (DOES_NOT_FIND_MORE in text) is not holds
    assert 'The list to beat is "Buy again", as step 4.1 named it.' in text
    for name in LISTS:
        assert findings.whole(found[name]) in text
        assert findings.share(found[name] / buyers) in text
    assert (
        f"the ranked list found {findings.whole(found[RANKED_LIST])} buyers and "
        f'"Buy again" {findings.whole(found[BUY_AGAIN])}' in text
    )
    assert f"in {ahead} of the {LIST_WEEKS} weeks" in text
    assert f"the check asks for at least {plan.WEEKS_TO_WIN}" in text


def test_the_saved_tables_agree_with_each_other(saved):
    """The checks in dbt make sure of this in BigQuery. Here it is seen on the saved copies."""
    tables, _ = saved
    ranked_page.check_the_tables(tables)
    lists = ranked_charts.lists(tables)
    found, buyers, ahead = found_in_the_weeks(tables)
    weeks = ranked_charts.weeks(tables)
    numbers = ranked_charts.by_own_products(tables)
    places = ranked_charts.by_place(tables)
    sources = ranked_charts.by_source(tables)
    assert len(numbers) == LIST_PLACES + 1
    assert len(places) == len(sources) == LIST_PLACES
    for name in LISTS:
        row = lists[name]
        # The single weeks add up to the row of all weeks together.
        assert row["weeks"] == LIST_WEEKS
        assert row["customer_weeks"] == buyers
        assert row["customer_weeks_with_a_hit"] == found[name]
        for column in ("bought_products", "bought_products_on_the_list"):
            assert row[column] == sum(week[name][column] for week in weeks)
        # So do the buyers sorted by their number of own products.
        for column in FOUND:
            assert row[column] == sum(number[name][column] for number in numbers), column
        # Every hit stands at one place of the list.
        assert row["bought_products_on_the_list"] == sum(
            place[name]["customer_weeks_that_bought_it"] for place in places
        )
        for place in places:
            assert place[name]["customer_weeks"] == buyers
        # A buyer with a hit adds between 1 part in 144 and 1 to the measure.
        with_a_hit = row["share_of_customer_weeks_with_a_hit"]
        assert with_a_hit / 144 <= row["map_at_12"] <= with_a_hit
    # The list to beat is "Buy again". It cannot be ahead of itself, so that cell is empty.
    assert [name for name in LISTS if lists[name]["is_the_list_to_beat"]] == [BUY_AGAIN]
    assert lists[BUY_AGAIN]["weeks_ahead_of_the_list_to_beat"] is None
    assert lists[RANKED_LIST]["weeks_ahead_of_the_list_to_beat"] == ahead
    # For a buyer without an own product all three lists hold the best-sellers of the week.
    # So they find the same buyers and the same products. The two simple lists hold them in
    # the same order as well, the ranked list may hold them in another one.
    nothing_known = numbers[0]
    for column in FOUND:
        assert len({nothing_known[name][column] for name in LISTS}) == 1, column
    assert nothing_known[BUY_AGAIN]["map_at_12"] == nothing_known[BEST_SELLERS]["map_at_12"]
    # At every place of the ranked list the three sources add up to all lists, and the
    # products of the three that were bought add up to the buyers who bought that place.
    for place, three in zip(places, sources, strict=True):
        assert sum(three[name]["customer_weeks_with_the_source"] for name in SOURCES) == buyers
        assert (
            sum(three[name]["customer_weeks_that_bought_it"] for name in SOURCES)
            == place[RANKED_LIST]["customer_weeks_that_bought_it"]
        )
        for name in SOURCES:
            assert three[name]["customer_weeks"] == buyers
    # The rows of the two simple lists are the rows that step 4.1 saved for these weeks.
    for week in weeks:
        first_day = week[RANKED_LIST]["week_start"]
        for name in (BEST_SELLERS, BUY_AGAIN):
            earlier = of_step_4_1(tables, first_day, name)
            for column in (
                "buying_customers",
                "customers_with_a_hit",
                "bought_products",
                "bought_products_on_the_list",
            ):
                assert week[name][column] == earlier[column], (first_day, name, column)
            assert math.isclose(week[name]["map_at_12"], earlier["map_at_12"], rel_tol=1e-9)
    # The buyers of a week are the buyers that step 1.2 counted, and the buyers without an
    # own product are the buyers without a score that step 2.1 counted.
    sales = {week["week_start"]: week for week in tables["kpi_weekly"]}
    scores = {week["week_start"]: week for week in tables["target_weekly"]}
    not_scored = 0
    for week in weeks:
        first_day = week[RANKED_LIST]["week_start"]
        assert week[RANKED_LIST]["buying_customers"] == sales[first_day]["buying_customers"]
        assert week[RANKED_LIST]["buying_customers"] == scores[first_day]["buying_customers"]
        assert scores[first_day]["is_live_week"] is False
        not_scored += scores[first_day]["buying_customers_not_scored"]
    assert nothing_known[RANKED_LIST]["customer_weeks"] == not_scored
    # The row about the model: it made a list for every buyer of the 12 weeks, and it learned
    # from the buyers of the 28 weeks before them, as step 4.1 counted those buyers.
    model = tables["ranked_lists_model"][0]
    first_days = [week[RANKED_LIST]["week_start"] for week in weeks]
    assert (model["first_list_week"], model["last_list_week"]) == (first_days[0], first_days[-1])
    assert model["list_weeks"] == LIST_WEEKS
    assert model["customer_weeks_with_a_list"] == buyers
    learned_from = [
        week[BUY_AGAIN]
        for week in lists_charts.weeks(tables)
        if model["first_training_week"] <= week[BUY_AGAIN]["week_start"]
        and week[BUY_AGAIN]["week_start"] <= model["last_training_week"]
    ]
    assert len(learned_from) == model["training_weeks"] == WEEKS_TO_LEARN_FROM
    assert model["last_training_week"] + timedelta(days=7) == model["first_list_week"]
    assert model["training_customer_weeks"] == sum(
        week["buying_customers"] for week in learned_from
    )
    assert (
        model["training_candidates_bought"]
        < model["candidates_learned_from"]
        < model["training_candidates"]
    )
    # No candidate that was bought is a product that the buyers did not buy.
    assert model["training_candidates_bought"] <= sum(
        week["bought_products"] for week in learned_from
    )


def test_no_saved_count_is_a_count_of_1_to_9_customers(saved):
    tables, _ = saved
    for table in RANKED_LISTS.tables:
        rows = tables[table.name]
        names = list(rows[0])
        as_rows = [tuple(row[name] for name in names) for row in rows]
        check_table(table, names, as_rows, SMALLEST_GROUP)


def counts_of_buyers(tables: dict) -> list[int | None]:
    """Every count of buyers in the seven tables."""
    counts = []
    for table in RANKED_LISTS.tables:
        for row in tables[table.name]:
            counts.extend(row[column] for column in COUNTS_OF_BUYERS if column in row)
    return counts


def smallest_count(tables: dict) -> str:
    """The smallest count of buyers in the seven tables, as a page writes it."""
    return findings.whole(min(counts_of_buyers(tables)))


def groups_that_follow_from_two_counts(tables: dict) -> dict[str, int]:
    """Every group of buyers whose size is not in a table but follows from two counts that
    are: the size is one count less the other. The name says which group it is."""
    groups = {}

    def less(name: str, larger: int | None, smaller: int | None) -> None:
        assert larger is not None and smaller is not None, name
        assert name not in groups
        groups[name] = larger - smaller

    for name, row in ranked_charts.lists(tables).items():
        less(f"{name}: no hit", row["customer_weeks"], row["customer_weeks_with_a_hit"])
    for week in ranked_charts.weeks(tables):
        for name, row in week.items():
            less(
                f"{name}, week from {row['week_start']}: no hit",
                row["buying_customers"],
                row["customers_with_a_hit"],
            )
    for number, three in enumerate(ranked_charts.by_own_products(tables)):
        for name, row in three.items():
            less(
                f"{name}, {number} own products: no hit",
                row["customer_weeks"],
                row["customer_weeks_with_a_hit"],
            )
    for place, three in enumerate(ranked_charts.by_place(tables), start=1):
        for name, row in three.items():
            less(
                f"{name}, place {place}: did not buy it",
                row["customer_weeks"],
                row["customer_weeks_that_bought_it"],
            )
    for place, three in enumerate(ranked_charts.by_source(tables), start=1):
        for name, row in three.items():
            with_the_source = row["customer_weeks_with_the_source"]
            less(
                f"{name}, place {place}: a product of another source stood there",
                row["customer_weeks"],
                with_the_source,
            )
            less(
                f"{name}, place {place}: its product stood there and was not bought",
                with_the_source,
                row["customer_weeks_that_bought_it"],
            )
    return groups


def test_no_count_of_1_to_9_buyers_follows_from_two_saved_counts(saved):
    """The rule on small groups hides a count of 1 to 9. It cannot stop a reader from taking
    one count from another, and step 2B.1 found two places where that gives a small number.
    So this step looks for such places in its own tables, as step 4.1 did."""
    tables, _ = saved
    counts = counts_of_buyers(tables)
    assert len(counts) == 2 * (3 + 36 + 39 + 36) + 3 * 36 + 2 == 338
    assert None not in counts, "a count of buyers is left empty"
    assert min(counts) >= SMALLEST_GROUP
    # One cell of the seven tables is empty, and it counts weeks: the list to beat has no
    # number of weeks in which it was ahead of itself. Nothing is hidden there.
    empty = [
        (table.name, row["list_name"], column)
        for table in RANKED_LISTS.tables
        for row in tables[table.name]
        for column, value in row.items()
        if value is None
    ]
    assert empty == [("ranked_lists", BUY_AGAIN, "weeks_ahead_of_the_list_to_beat")]
    groups = groups_that_follow_from_two_counts(tables)
    assert len(groups) == 3 * (1 + LIST_WEEKS + LIST_PLACES + 1 + LIST_PLACES) + 2 * 3 * 12 == 186
    for name, size in groups.items():
        assert size >= 0, f"{name}: more than there are"
        assert not 0 < size < SMALLEST_GROUP, f"{name}: a count of {size} can be worked out"
    # For a buyer without an own product the three lists hold the same products, so their
    # rows differ by nobody. That is all a reader can learn from setting them side by side.
    nothing_known = ranked_charts.by_own_products(tables)[0]
    for column in ("customer_weeks", "customer_weeks_with_a_hit"):
        assert len({nothing_known[name][column] for name in LISTS}) == 1
    # What the decisions page says about the smallest of these groups.
    smallest = min(groups, key=groups.get)
    assert smallest == f"{RANKED_LIST}, 11 own products: no hit"
    assert 18_000 < groups[smallest] < 19_000
    decisions = what_the_pages_typed_by_hand_say()["docs/decisions.md"]
    assert (
        "The smallest one that stands for a group of buyers is above eighteen thousand: the "
        "buyers with eleven products of their own who bought nothing of their ranked list."
        in decisions
    )
    assert f"Every count of buyers in the seven tables is at least {smallest_count(tables)}." in (
        decisions
    )


def test_every_chart_of_the_page_is_in_the_repository(saved, tmp_path, page):
    drawn = ranked_charts.draw_all(saved[0], tmp_path)
    names = sorted(path.name for path in drawn)
    assert len(names) == 6
    # The same pictures, no more and no fewer, are in the repository and on the page.
    assert names == sorted(path.name for path in CHARTS.iterdir())
    assert names == sorted(Path(target).name for target in re.findall(r"\(([^)]+\.png)\)", page))
    for path in drawn:
        assert width_and_height(CHARTS / path.name) == width_and_height(path)


def test_every_picture_and_every_link_of_the_page_leads_somewhere(page):
    targets = re.findall(r"\]\(([^)\s]+)\)", page)
    outside = [target for target in targets if target.startswith("https://")]
    files = [target for target in targets if target not in outside]
    assert outside and files
    for target in files:
        path, _, _ = target.partition("#")
        found = (PAGE.parent / path).resolve()
        assert found.exists(), f"The page links to {target}, which does not exist."
        assert ROOT.resolve() in found.parents
    for table in RANKED_LISTS.tables:
        assert f"/{table.name}.csv)" in page and f"/{table.name}.sql)" in page


def test_the_page_says_that_the_rules_came_first(page):
    assert f"/commit/{ranked_page.RULES_COMMIT})" in page
    assert f"/commit/{ranked_page.PAGE_CODE_COMMIT})" in page
    assert re.fullmatch(r"[0-9a-f]{40}", ranked_page.PAGE_CODE_COMMIT)
    assert ranked_page.RULES_COMMIT != ranked_page.PAGE_CODE_COMMIT
    for run in (ranked_page.FIRST_TRIAL, ranked_page.FIRST_BUILD):
        assert run.isdigit()
        assert f"/actions/runs/{run})" in page
    # No commit lies between the rules and the build, so the page names none.
    assert ranked_page.COMMITS_BETWEEN == ()
    text = in_one_line(page)
    assert "No rule, limit, setting, read-out or check was changed because of a result." in text
    assert "nobody looked at the tables of that trial" in text
    assert "The code that writes this page was pushed before any result was printed" in text
    assert "The job that prints the tables had not been started by then." in text
    # The page sends its reader to the list of what happened after the result was known,
    # so that list has to exist.
    assert f'under "{WHAT_HAPPENED}"' in text
    decisions = in_one_line((ROOT / "docs" / "decisions.md").read_text(encoding="utf-8"))
    assert decisions.count(f"**{WHAT_HAPPENED}.**") == 1


def test_the_real_page_shows_every_figure_and_names_no_product(saved, page):
    """In the real tables no count is left empty. So the page has no figure that is "not
    shown", no chart explains a gap, and every sentence that needs a count is written."""
    tables, _ = saved
    text = in_one_line(page)
    assert NOT_SHOWN not in text
    assert WHY_A_FIGURE_IS_NOT_SHOWN not in text
    assert [line for line in page.splitlines() if line.startswith("## ")] == HEADINGS
    # The tables of the page: the three lists, the sources by place twice, the five groups
    # of inputs, the inputs, the numbers of own products and the places, each with the two
    # lines of its head.
    rows = [line for line in page.splitlines() if line.startswith("|")]
    groups_of_inputs = {row["group_name"] for row in tables["ranked_lists_inputs"]}
    assert len(groups_of_inputs) == 5
    assert len(rows) == (
        (2 + len(LISTS))
        + 2 * (2 + LIST_PLACES)
        + (2 + len(groups_of_inputs))
        + (2 + len(pipeline.INPUT_NAMES))
        + (2 + LIST_PLACES + 1)
        + (2 + LIST_PLACES)
    )
    # No product is named, and no number of a product is written.
    for name in ROWS_OF_THE_TABLES:
        for row in tables[name]:
            assert set(row) & {"article_id", "prod_name", "article", "product_code"} == set()
    assert "No product is named on this page." in text
    assert not re.search(r"\b0[0-9]{9}\b", page), "a product number stands on the page"


# ----------------------------------------------------------------------------------------
# The pages that are typed by hand
# ----------------------------------------------------------------------------------------

# A percentage such as 11.2%, or a count with a comma in it such as 31,788,324.
FIGURE = re.compile(r"(?<![0-9.,])(?:[0-9]+(?:\.[0-9]+)?%|[0-9]{1,3}(?:,[0-9]{3})+)(?![0-9])")
THE_VERDICT = {True: FINDS_MORE, False: DOES_NOT_FIND_MORE}


def text_of(name: str) -> str:
    return in_one_line((ROOT / name).read_text(encoding="utf-8"))


def piece_of(text: str, start: str, end: str) -> str:
    """The piece of a page from some words up to other words that follow them."""
    assert text.count(start) == 1, f"the words {start!r} do not stand on the page exactly once"
    begin = text.index(start)
    return text[begin : text.index(end, begin)]


def place_of(figure: str, text: str) -> int:
    """Where a figure stands in a text for the first time, or -1 if it does not.

    It is looked for as a whole figure: 3.5% is not found in 13.5%.
    """
    found = re.search(rf"(?<![0-9.,]){re.escape(figure)}", text)
    return -1 if found is None else found.start()


def what_the_pages_typed_by_hand_say() -> dict[str, str]:
    """The pieces of three pages that repeat results of this step, by the name of the page."""
    return {
        # The paragraph after it tells step 4.3, and tests/test_judged_page.py reads that one.
        "README.md": piece_of(
            text_of("README.md"),
            "**The ranked list finds more buyers",
            "**The ranked list holds up on the live weeks",
        ),
        "CLAUDE.md": piece_of(text_of("CLAUDE.md"), "- Done: step 4.2", "- The rules of step 4.2"),
        "docs/decisions.md": piece_of(
            text_of("docs/decisions.md"), f"**{WHAT_HAPPENED}.**", "**Step 4.3: "
        ),
    }


def test_a_figure_of_this_step_is_looked_for_as_a_whole_figure():
    assert place_of("3.5%", "of them 13.5%, of all 3.5%") == len("of them 13.5%, of all ")
    assert place_of("3.5%", "of them 13.5%") == -1
    assert place_of("0.1%", "10.1% and 20.1%") == -1
    assert FIGURE.findall("13.5% of 946,645 buyers in 12 of the 12 weeks, at 0.0320") == [
        "13.5%",
        "946,645",
    ]


def test_the_pages_typed_by_hand_repeat_the_verdict_of_the_saved_tables(saved):
    """Nobody may type a result that the saved tables do not hold. So these pieces of the
    front page, of the status and of the decisions page are compared with the tables."""
    tables, _ = saved
    check = the_check(tables)
    lists = ranked_charts.lists(tables)
    shares = [
        findings.share(lists[name]["share_of_customer_weeks_with_a_hit"])
        for name in (RANKED_LIST, BUY_AGAIN)
    ]
    in_weeks = f"in {check.weeks_ranked_ahead} of the {check.weeks} weeks"
    for name, part in what_the_pages_typed_by_hand_say().items():
        assert THE_VERDICT[check.holds] in part, f"{name} does not give the verdict"
        assert THE_VERDICT[not check.holds] not in part, f"{name} gives the wrong verdict"
        # The two shares of the check, the one of the ranked list first.
        places = [place_of(value, part) for value in shares]
        assert -1 not in places, f"{name} does not give the shares of the check"
        assert places == sorted(places), f"{name} does not give the shares in their order"
        assert in_weeks in part, f"{name} does not say in how many weeks"
        # The list that the ranked list had to beat. Its name and the words "to beat" stand
        # close together, in either order.
        named = f'"{check.list_to_beat}"'
        assert re.search(rf"{named}.{{0,60}}to beat|to beat.{{0,60}}{named}", part), (
            f"{name} does not name the list to beat"
        )
        # What the 12 weeks can say and what they cannot.
        assert "a first look" in part, f"{name} does not say that this is a first look"
    # The front page has both shares in its table of findings, and says how many more
    # buyers that is in words. A third more: the ranked list found 33.4% more.
    front_page = (ROOT / "README.md").read_text(encoding="utf-8").splitlines()
    rows = [line for line in front_page if line.startswith("| A list built with more effort")]
    assert len(rows) == 1, "the table of findings has no row about the ranked list, or several"
    assert f"**{shares[0]}**" in rows[0] and place_of(shares[1], rows[0]) != -1
    assert "finds a third more buyers" in rows[0]
    assert abs(check.ranked_found / check.to_beat_found - 1 - 1 / 3) < 0.005


def test_the_decisions_page_lists_what_happened_after_the_result_was_known():
    """The page of the step sends its readers to that list, so each point has its line."""
    part = what_the_pages_typed_by_hand_say()["docs/decisions.md"]
    # The runs behind the result, and the two commits that came before it.
    for run in (
        ranked_page.FIRST_TRIAL,
        ranked_page.FIRST_BUILD,
        FIRST_PRINT,
        CHECKS_ON_THE_CODE_OF_THE_PAGE,
    ):
        assert f"/actions/runs/{run})" in part
    for commit in (ranked_page.RULES_COMMIT, ranked_page.PAGE_CODE_COMMIT):
        assert f"/commit/{commit})" in part
    for words in (
        "The log of the build showed counts and times, and none of them is a result.",
        "The date in the table about the run is the date of the machine.",
        "The paragraph that names the commit with the code of the page appeared after the "
        "result was known.",
        "Nothing else on the page was changed after the result was known:",
        "No count is left empty, and no small count can be worked out from the others.",
        "The older pages were written again, and only the run they name changed.",
        "The figures of the two simple lists on the new page are those of these 12 weeks, "
        "not those of the 40 weeks of step 4.1.",
        "What the sources can reach, noticed on the page.",
        "What the next step has to settle before it starts.",
        "What the step cost, set against the estimate.",
    ):
        assert f"**{words}**" in part, words


def test_the_decisions_page_says_whose_date_the_table_about_the_run_holds(saved):
    """The job writes down the day of its run by the clock of the machine. The build ran
    on the evening of 27 Dec 2026 in the owner's time, when that clock showed 28 Dec."""
    model = saved[0]["ranked_lists_model"][0]
    assert model["run_on"] == date(2026, 12, 28)
    part = what_the_pages_typed_by_hand_say()["docs/decisions.md"]
    assert "says in its column `run_on` that the lists were made on 28 Dec 2026" in part
    assert "In the owner's time it was the evening of 27 Dec 2026" in part
    assert "the lists were made once from the full data, on 27 Dec 2026" in part
    assert "the job ran once" in part


def test_the_number_of_lists_in_the_log_is_the_buyers_that_step_4_1_showed(saved):
    """The log of a build shows the number of rows of the table of the lists. The decisions
    page says that this number gives nothing away: it is the buyers of the 12 weeks added
    up, and the weekly table of step 4.1 shows the buyers of each of those weeks."""
    tables, _ = saved
    first_days = {week[RANKED_LIST]["week_start"] for week in ranked_charts.weeks(tables)}
    buyers = sum(
        week[BUY_AGAIN]["buying_customers"]
        for week in lists_charts.weeks(tables)
        if week[BUY_AGAIN]["week_start"] in first_days
    )
    assert buyers == tables["ranked_lists_model"][0]["customer_weeks_with_a_list"]
    part = what_the_pages_typed_by_hand_say()["docs/decisions.md"]
    assert f"`recommendations` has {findings.whole(buyers)}, one for each buyer" in part
    assert "which the weekly table of step 4.1 already shows" in part
    assert f"made {findings.whole(buyers)} lists" in part


def test_every_figure_that_a_page_typed_by_hand_repeats_stands_on_the_page(saved, page):
    """The page of the step is written by code from the saved tables. A figure that only a
    page typed by hand has is a typing mistake, or a result that nobody can trace.

    One figure is in the saved tables and not on the page: the smallest count of buyers,
    which the decisions page names. It is worked out here from the tables."""
    on_the_page = set(FIGURE.findall(page))
    smallest = smallest_count(saved[0])
    assert smallest not in on_the_page
    for name, part in what_the_pages_typed_by_hand_say().items():
        figures = set(FIGURE.findall(part))
        assert len(figures) >= 3, f"{name} names hardly any figure"
        allowed = on_the_page | ({smallest} if name == "docs/decisions.md" else set())
        assert sorted(figures - allowed) == [], f"{name} has figures that the page lacks"


def test_what_the_status_says_in_words_is_true_of_the_saved_tables(saved, page):
    """The status of the project sums some tables up in words. A figure can be compared
    with the page. A word such as "every" has to be counted."""
    tables, _ = saved
    status = what_the_pages_typed_by_hand_say()["CLAUDE.md"]
    assert (
        'The ranked list was ahead of "Buy again" in every row by own products from one on '
        "and at every place of the list." in status
    )
    for number in ranked_charts.by_own_products(tables)[1:]:
        ranked, again = (
            number[name]["customer_weeks_with_a_hit"] for name in (RANKED_LIST, BUY_AGAIN)
        )
        assert ranked > again
    for place in ranked_charts.by_place(tables):
        ranked, again = (
            place[name]["customer_weeks_that_bought_it"] for name in (RANKED_LIST, BUY_AGAIN)
        )
        assert ranked > again
    # The time without sales through channel 1, as the page says it.
    text = in_one_line(page)
    assert (
        "The first three of the 12 weeks lie in that time, and so do the last two of the 28 "
        "weeks that the model learned from." in text
    )
    assert (
        "the first three of them and the last two weeks that the model learned from lie in "
        "the time without sales through channel 1" in status
    )
    assert "No count of the seven tables is left empty, apart from one cell" in status
    # The measure of the competition has no percent sign and no comma, so the comparison
    # of the figures does not see it.
    lists = ranked_charts.lists(tables)
    for name in LISTS:
        assert f"{lists[name]['map_at_12']:.4f}" in status
        assert f"{lists[name]['map_at_12']:.4f}" in text


def test_the_page_on_the_result_tables_describes_the_saved_tables(saved):
    tables, _ = saved
    result_tables = text_of("docs/result_tables.md")
    # The part after it describes the tables of step 4.3, and tests/test_judged_page.py
    # reads that one.
    part = piece_of(
        result_tables,
        "## The tables of the ranked list",
        "## The tables of the judgement",
    )
    for name, rows in ROWS_OF_THE_TABLES.items():
        assert re.search(rf"\| `{name}` \| [^|]+ \| {rows} \|", part), name
    # The three tables behind them, which the job writes: a list for each buyer of each
    # week, a row for each input of the model, and a row about the run.
    lists = findings.whole(tables["ranked_lists_model"][0]["customer_weeks_with_a_list"])
    assert re.search(rf"\| `recommendations` \| [^|]+ \| {lists} \|", part)
    inputs = len(tables["ranked_lists_inputs"])
    assert re.search(rf"\| `recommendation_inputs` \| [^|]+ \| {inputs} \|", part)
    assert re.search(r"\| `recommendation_run` \| [^|]+ \| 1 \|", part)
    assert f"/actions/runs/{ranked_page.FIRST_BUILD})" in part
    # The counts of buyers in the seven tables: none is left empty, and the smallest one.
    assert None not in counts_of_buyers(tables)
    assert "No count is left empty." in part
    assert f"Every count of buyers in the seven tables is at least {smallest_count(tables)}." in (
        part
    )
    # The run that printed the saved tables is named where the page compares the builds.
    assert f"/actions/runs/{saved[1]})" in result_tables


def test_the_status_names_the_page_and_keeps_the_figures_of_this_step_together():
    status = text_of("CLAUDE.md")
    done = piece_of(status, "- Done: step 4.2", "- Found in step 4.2")
    assert "`docs/ranked_lists.md` is the page of the step" in done
    # The tests of the earlier steps read the status up to the rules of their step, so the
    # parts of the steps must stay apart and in order.
    assert status.index("The rules of step 4.1") < status.index("Done: step 4.2")
    assert status.index("Found in step 4.2") < status.index("The rules of step 4.2")
    assert "Under way: step 4.2" not in status


def test_the_front_page_leads_to_the_page_of_the_step(saved):
    front_page = (ROOT / "README.md").read_text(encoding="utf-8")
    assert front_page.count("(docs/ranked_lists.md)") == 2
    assert "(reports/ranked_lists/charts/three_lists_by_week.png)" in front_page
    # What the words for the picture say has to be true of every week: the best-seller list
    # at the bottom, "Buy again" above it, and the ranked list at the top.
    assert (
        'The line of the ranked list lies above the line of the list "Buy again" in every '
        "week, and the line of the best-seller list lies below both." in front_page
    )
    for week in ranked_charts.weeks(saved[0]):
        shares = [week[name]["share_of_customers_with_a_hit"] for name in LISTS]
        assert LISTS == (BEST_SELLERS, BUY_AGAIN, RANKED_LIST)
        assert shares == sorted(shares) and len(set(shares)) == len(LISTS)
