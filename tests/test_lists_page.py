"""The page on the two simple lists is written by code, whatever the tables say.

The page of step 4.1 (docs/simple_lists.md) says how often a customer bought a product that
stood on their list, for the best-seller list and for the list "Buy again", and whether
"Buy again" finds more buyers than the best-sellers, by a check that was written down before
any list was tried. Nobody knew the answer before the tables had been built from the full
data. So the code that writes the page has a sentence for either outcome, and these tests
try each of them. They were written before any result was printed.

The last two parts of this file were added with the result. They compare the page in the
repository with the saved tables, work the verdict out a second time, look for small counts
that follow from two counts of the tables, and compare the pages that are typed by hand with
the saved tables.

Two kinds of made-up tables are used here.

The first are the result tables of the made-up world (tests/conftest.py): a few hundred
made-up customers who buy by chance. That world is small, and no buyer in it has more than
a handful of own products, so many rows of its tables count nobody. The page has to cope
with that.

The second is a small world that is written out below, as kinds of buyers and how many of
each kind buy in a week. Every count in it is nobody or at least ten customers, as it is
likely to be in the real data, so every sentence of the page can be written. Some tests
change the buyers of a week, to bring about an outcome, or change a number in a copy of the
tables, to see that the page then refuses to be written.

Every number that is written out in the parts on made-up tables is made up or changed on
purpose. None is a result, and none is kept. The last two parts write no result out: they
read each figure from the saved tables.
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

from retail.reports import (
    charts,
    findings,
    groups_charts,
    lists_charts,
    lists_page,
    markdown_charts,
    model_charts,
    moves_charts,
    replay_charts,
    target_charts,
)
from retail.reports.answers import (
    BUSINESS_QUESTIONS,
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
from retail.reports.lists_charts import FIRST_LIVE_DAY, FIRST_WEEK, LAST_DAY, THE_WEEKS
from retail.reports.simple_lists import (
    BEST_SELLER_WEEKS,
    BEST_SELLERS,
    BUY_AGAIN,
    BUY_AGAIN_DOES_NOT_FIND_MORE,
    BUY_AGAIN_FINDS_MORE,
    BUY_AGAIN_WEEKS,
    LIST_PLACES,
    LIST_WEEKS,
    LISTS,
    RULES,
    WEEKS_TO_BE_AHEAD,
    the_check,
)

ROOT = Path(__file__).parents[1]
PNG_START = b"\x89PNG\r\n\x1a\n"
# A run on GitHub has a number. The made-up tables come from no run.
NO_RUN = "1"
SETTINGS = yaml.safe_load((DBT_PROJECT / "dbt_project.yml").read_text(encoding="utf-8"))["vars"]

HEADINGS = [
    "## In short",
    "## The rules were written first",
    "## The two lists",
    "## What the two lists found",
    '## The check: does "Buy again" find more buyers than the best-sellers?',
    "## For whom the lists work",
    "## Which places of a list are right",
    "## The measure of the competition",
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
        for table_set in (BUSINESS_QUESTIONS, TARGET_AND_FEATURES, SIMPLE_LISTS):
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
    return in_one_line(lists_page.render(tables, NO_RUN))


def table_rows(tables: dict) -> list[str]:
    """The rows of the tables of the page, each as it is written: on one line."""
    page = lists_page.render(tables, NO_RUN)
    return [line for line in page.splitlines() if line.startswith("|")]


def width_and_height(picture: Path) -> tuple[int, int]:
    """The size of a PNG picture in dots. It is written right after the start of the file."""
    start = picture.read_bytes()[:24]
    assert start[:8] == PNG_START, f"{picture.name} is not a PNG picture"
    return struct.unpack(">II", start[16:24])


# ----------------------------------------------------------------------------------------
# A small world in which every count is nobody or at least ten customers
# ----------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Kind:
    """A kind of made-up buyer: what their lists hold, and what they bought in the week.

    None of their own products is a best-seller of the week. So their "Buy again" list holds
    their own products first, and after them the best-sellers in their order, as far as the
    twelve places reach: the best-seller of place 1 stands at the place after the last own
    product, and a buyer with twelve own products has no best-seller on the list at all.
    """

    # How many places of their "Buy again" list hold a product of their own: 0 to 12.
    own: int
    # How many different products they bought in the week.
    bought: int
    # The places of "Buy again" whose own product they bought again.
    own_bought: tuple[int, ...] = ()
    # The places of the best-seller list whose product they bought.
    best_bought: tuple[int, ...] = ()

    def places(self, name: str) -> tuple[int, ...]:
        """The places of a list whose product this kind of buyer bought: their hits."""
        if name == BEST_SELLERS:
            return self.best_bought
        moved = [self.own + place for place in self.best_bought]
        return tuple(
            sorted([*self.own_bought, *(place for place in moved if place <= LIST_PLACES)])
        )

    def precision(self, name: str) -> Fraction:
        """The measure of the competition for one buyer of this kind and one list."""
        shares = sum(
            (Fraction(hit, place) for hit, place in enumerate(self.places(name), start=1)),
            Fraction(0),
        )
        return shares / min(self.bought, LIST_PLACES)


# What a kind of buyer bought in the week.
AGAIN = "an own product again"
BEST = "a best-seller"
LAST = "the last best-seller"
LAST_OWN = "the last own product again"
OTHER = "something else"

OWN_NUMBERS = range(1, LIST_PLACES + 1)

# The kinds of buyers of the small world, by their number of own products and what they
# bought. A buyer with more own products buys more products in a week.
KINDS: dict[tuple[int, str], Kind] = {
    (0, BEST): Kind(own=0, bought=2, best_bought=(3,)),
    (0, LAST): Kind(own=0, bought=1, best_bought=(LIST_PLACES,)),
    (0, OTHER): Kind(own=0, bought=1),
    **{(own, AGAIN): Kind(own=own, bought=1 + own // 4, own_bought=(1,)) for own in OWN_NUMBERS},
    **{(own, BEST): Kind(own=own, bought=2 + own // 4, best_bought=(1,)) for own in OWN_NUMBERS},
    **{(own, OTHER): Kind(own=own, bought=1 + own // 4) for own in OWN_NUMBERS},
    (LIST_PLACES, LAST_OWN): Kind(own=LIST_PLACES, bought=2, own_bought=(LIST_PLACES,)),
}

# The buyers of one week: how many buyers of each kind.
Week = dict[tuple[int, str], int]

# An ordinary week has 844 buyers. 174 of them have a hit on the best-seller list and 370
# on "Buy again".
ORDINARY: Week = {
    (0, BEST): 20,
    (0, LAST): 10,
    (0, OTHER): 60,
    **{(own, AGAIN): 10 + own for own in OWN_NUMBERS},
    **{(own, BEST): 12 for own in OWN_NUMBERS},
    **{(own, OTHER): 40 - own for own in OWN_NUMBERS},
    (LIST_PLACES, LAST_OWN): 10,
}
# A week with more buyers of whom nothing is known and who bought something else.
QUIET: Week = {**ORDINARY, (0, OTHER): 200}
# A week in which more buyers bought an own product again.
STRONG: Week = {**ORDINARY, (3, AGAIN): 113}
# A week in which the best-seller list finds more buyers than "Buy again": many buyers with
# twelve own products buy the best-seller of place 1, which is not on their "Buy again" list.
BEST_SELLERS_AHEAD: Week = {**ORDINARY, (LIST_PLACES, BEST): 300}
# A week in which both lists find 370 buyers.
LEVEL: Week = {**ORDINARY, (LIST_PLACES, BEST): 208}

QUIET_WEEK, STRONG_WEEK = 4, 9
# The 40 weeks of the small world. "Buy again" finds more buyers in every one of them.
WORLD: list[Week] = [
    QUIET if number == QUIET_WEEK else STRONG if number == STRONG_WEEK else ORDINARY
    for number in range(LIST_WEEKS)
]
# The weeks of the small world in which nothing was sold through sales channel 1.
NO_CHANNEL_1 = (THE_WEEKS[10], THE_WEEKS[11])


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
    """The figures of one list for a group of buyers, as three of the four tables hold them.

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


def weeks_of_the_small_world(world: list[Week], without_channel_1: tuple[date, ...]) -> list[dict]:
    """The weekly sales of the small world, with the columns that the page reads.

    The calendar is that of the data: a first week of six days, then 52 weeks of year 1 and
    52 weeks of year 2. The pieces are made up.
    """
    buyers = {week: sum(members.values()) for week, members in zip(THE_WEEKS, world, strict=True)}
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


def scores_of_the_small_world(world: list[Week]) -> list[dict]:
    """The weekly table of step 2.1 for the small world, with the columns that the page reads.

    A buyer has a score for a week if they bought in the 52 weeks before it: those are the
    buyers with at least one own product. For a live week the table says nothing about who
    bought.
    """
    rows = []
    for number in range(52):
        start = FIRST_WEEK + timedelta(weeks=number)
        live = number >= LIST_WEEKS
        members = {} if live else world[number]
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


def tables_of(world: list[Week], without_channel_1: tuple[date, ...] = NO_CHANNEL_1) -> dict:
    """The tables that dbt would build for a world like the one above."""
    assert len(world) == LIST_WEEKS
    everybody = together(world)
    all_buyers = sum(everybody.values())
    hits = {name: [found_by(week, name).with_a_hit for week in world] for name in LISTS}
    other = {BEST_SELLERS: BUY_AGAIN, BUY_AGAIN: BEST_SELLERS}
    weeks_ahead = {
        name: sum(
            1 for mine, theirs in zip(hits[name], hits[other[name]], strict=True) if mine > theirs
        )
        for name in LISTS
    }
    # The list to beat: more buyers with a hit, and the best-seller list if the two are level.
    to_beat = BUY_AGAIN if sum(hits[BUY_AGAIN]) > sum(hits[BEST_SELLERS]) else BEST_SELLERS

    overall, weekly, by_number, by_place = [], [], [], []
    for list_order, name in enumerate(LISTS, start=1):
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
                "weeks_ahead": weeks_ahead[name],
                "is_the_list_to_beat": name == to_beat,
            }
        )
        for start, members in zip(THE_WEEKS, world, strict=True):
            weekly.append(
                {
                    "week_start": start,
                    "last_day": start + timedelta(days=6),
                    "list_order": list_order,
                    "list_name": name,
                    **read_outs(
                        found_by(members, name),
                        "buying_customers",
                        "customers_with_a_hit",
                        "share_of_customers_with_a_hit",
                    ),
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
            # The place holds an own product on every list with at least that many of them.
            with_own = sum(count for kind, count in everybody.items() if KINDS[kind].own >= place)
            bought_own = sum(
                count for kind, count in everybody.items() if place in KINDS[kind].own_bought
            )
            asks_for_own_products = name == BUY_AGAIN
            hits_shown = may_be_shown(all_buyers) and may_be_shown(bought_it)
            own_shown = asks_for_own_products and may_be_shown(with_own)
            own_hits_shown = own_shown and may_be_shown(bought_own)
            by_place.append(
                {
                    "list_order": list_order,
                    "list_name": name,
                    "place": place,
                    "customer_weeks": all_buyers if may_be_shown(all_buyers) else None,
                    "customer_weeks_that_bought_it": bought_it if hits_shown else None,
                    "share_that_bought_it": part(bought_it, all_buyers) if hits_shown else None,
                    "customer_weeks_with_an_own_product": with_own if own_shown else None,
                    "customer_weeks_that_bought_an_own_product": (
                        bought_own if own_hits_shown else None
                    ),
                    "share_of_own_products_bought": (
                        part(bought_own, with_own) if own_hits_shown else None
                    ),
                }
            )
    return {
        "simple_lists": overall,
        # In the order of the key of the table: the week first, then the list.
        "simple_lists_weekly": sorted(
            weekly, key=lambda row: (row["week_start"], row["list_order"])
        ),
        "simple_lists_by_own_products": by_number,
        "simple_lists_by_place": by_place,
        "kpi_weekly": weeks_of_the_small_world(world, without_channel_1),
        "target_weekly": scores_of_the_small_world(world),
    }


@pytest.fixture
def small() -> dict:
    """The tables of the small world. Each test gets a copy of its own."""
    return tables_of(copy.deepcopy(WORLD))


def the_list(tables: dict, name: str) -> dict:
    return lists_charts.lists(tables)[name]


def the_week(tables: dict, number: int, name: str) -> dict:
    return lists_charts.weeks(tables)[number][name]


def the_number(tables: dict, own_products: int, name: str) -> dict:
    return lists_charts.by_own_products(tables)[own_products][name]


def the_place(tables: dict, place: int, name: str) -> dict:
    return lists_charts.by_place(tables)[place - 1][name]


# The three columns of the table of the places that only "Buy again" fills.
ABOUT_OWN_PRODUCTS = (
    "customer_weeks_with_an_own_product",
    "customer_weeks_that_bought_an_own_product",
    "share_of_own_products_bought",
)


def test_the_kinds_of_buyers_could_be_real_buyers():
    for (own, what), kind in KINDS.items():
        assert kind.own == own and 0 <= own <= LIST_PLACES, what
        # An own product stands at one of the places that hold own products.
        assert all(1 <= place <= own for place in kind.own_bought)
        assert all(1 <= place <= LIST_PLACES for place in kind.best_bought)
        # Nobody has more hits than products bought.
        assert kind.bought >= len(kind.own_bought) + len(kind.best_bought) >= 0
        for name in LISTS:
            assert len(set(kind.places(name))) == len(kind.places(name))
            assert 0 <= kind.precision(name) <= 1
        if own == 0:
            # Nothing is known of this buyer, so both lists are the best-seller list.
            assert kind.places(BUY_AGAIN) == kind.places(BEST_SELLERS)
    # A buyer with twelve own products has no best-seller on their "Buy again" list.
    assert KINDS[LIST_PLACES, BEST].places(BUY_AGAIN) == ()
    assert KINDS[LIST_PLACES - 1, BEST].places(BUY_AGAIN) == (LIST_PLACES,)
    # A hit at the top counts in full, a hit at the last place for a twelfth.
    assert KINDS[1, AGAIN].precision(BUY_AGAIN) == 1
    assert KINDS[0, LAST].precision(BEST_SELLERS) == Fraction(1, LIST_PLACES)
    assert KINDS[0, BEST].precision(BEST_SELLERS) == Fraction(1, 3) / 2


def test_the_small_world_is_a_world_that_dbt_could_have_built(small):
    """The world written out above agrees with itself, and with the rule on small counts."""
    lists_page.check_the_tables(small)
    assert [sum(week.values()) for week in (ORDINARY, QUIET, STRONG)] == [844, 984, 944]
    assert the_list(small, BUY_AGAIN)["customer_weeks"] == 34_000
    assert the_list(small, BUY_AGAIN)["customer_weeks_with_a_hit"] == 14_900
    assert the_list(small, BEST_SELLERS)["customer_weeks_with_a_hit"] == 6_960
    assert the_list(small, BUY_AGAIN)["bought_products"] == 78_160
    for table in SIMPLE_LISTS.tables:
        names = list(small[table.name][0])
        rows = [tuple(row[name] for name in names) for row in small[table.name]]
        check_table(table, names, rows, SMALLEST_GROUP)
        assert rows == in_order(table, names, rows)
        for row in small[table.name]:
            # Only the best-seller list leaves a figure empty: it does not ask for own products.
            empty = {name for name, value in row.items() if value is None}
            asks = table.name == "simple_lists_by_place" and row["list_name"] == BEST_SELLERS
            assert empty == (set(ABOUT_OWN_PRODUCTS) if asks else set())
    # The check holds in the small world: "Buy again" is ahead in every week.
    check = the_check(small)
    assert check.holds and check.verdict == BUY_AGAIN_FINDS_MORE
    assert check.weeks_buy_again_ahead == LIST_WEEKS and check.list_to_beat == BUY_AGAIN


def test_the_tables_of_the_small_world_have_the_columns_that_dbt_builds(made_up, small):
    for table in SIMPLE_LISTS.tables:
        assert list(small[table.name][0]) == list(made_up[table.name][0])
        assert len(small[table.name]) == len(made_up[table.name])
    for name in ("kpi_weekly", "target_weekly"):
        assert set(small[name][0]) <= set(made_up[name][0])
    # The calendar of the small world is the calendar of the made-up world.
    for name in ("kpi_weekly", "target_weekly"):
        for mine, theirs in zip(small[name], made_up[name], strict=True):
            assert (mine["week_start"], mine["last_day"]) == (
                theirs["week_start"],
                theirs["last_day"],
            )
    for mine, theirs in zip(small["target_weekly"], made_up["target_weekly"], strict=True):
        assert mine["is_live_week"] == theirs["is_live_week"]
        # For a live week the table of step 2.1 says nothing about who bought.
        for column in ("scored_customers_who_bought", "buying_customers_not_scored"):
            assert (mine[column] is None) == mine["is_live_week"]
            assert (theirs[column] is None) == theirs["is_live_week"]


# ----------------------------------------------------------------------------------------
# The page as a whole
# ----------------------------------------------------------------------------------------


@pytest.mark.parametrize("which", ["the made-up world", "the small world"])
def test_the_page_can_be_written_from_made_up_tables(made_up, small, which):
    tables = made_up if which == "the made-up world" else small
    page = lists_page.render(tables, NO_RUN)
    assert page.startswith('# Two simple lists of products: best-sellers and "Buy again"')
    assert [line for line in page.splitlines() if line.startswith("## ")] == HEADINGS
    assert page.endswith("\n") and not page.endswith("\n\n")
    # Written twice, it is the same page.
    assert lists_page.render(tables, NO_RUN) == page
    # No line of text is longer than the others of the repository. Tables and pictures are.
    for line in page.splitlines():
        if not line.startswith(("|", "![", "<!--", "     ")) and "](" not in line:
            assert len(line) <= findings.WIDTH
    # "None" is the name of one row of a table: the buyers with no product of their own.
    assert page.count("None") == 1 and "| None |" in page
    assert "nan" not in page and "  " not in in_one_line(page)
    # Whatever the check says about the world, the page says the same, twice.
    check = the_check(tables)
    assert page_of(tables).count(f"**{check.verdict}") == 2


def test_the_made_up_world_has_rows_that_count_nobody(made_up):
    """In that world no buyer has many own products. The page is written all the same."""
    rows = lists_charts.by_own_products(made_up)
    assert len(rows) == LIST_PLACES + 1
    assert rows[LIST_PLACES][BUY_AGAIN]["customer_weeks"] == 0
    assert rows[LIST_PLACES][BUY_AGAIN]["share_of_customer_weeks_with_a_hit"] is None
    # A row that counts nobody has blank cells. It hides nothing, so it is not "not shown".
    assert "| 12 or more | 0.0% |  |  |  |  |" in table_rows(made_up)
    assert NOT_SHOWN not in page_of(made_up)
    assert in_one_line(WHY_A_FIGURE_IS_NOT_SHOWN) not in page_of(made_up)


def test_the_page_says_whose_project_it_is_and_what_the_data_holds(small):
    page = page_of(small)
    assert (
        "This is a personal project on the data that H&M published for a competition on "
        "Kaggle. H&M has no part in it."
    ) in page
    assert "It holds purchases only, never what a customer looked at." in page
    assert "The data holds no returns." in page and "The data holds no stock" in page
    # Results only: no product is named, and nothing is counted in a currency.
    assert "No product is named on this page." in page
    assert not re.search(r"[$€£]|\bSEK\b|\bUSD\b|\bEUR\b", page)
    assert "browsing" not in page and "app activity" not in page
    # A hit is no proof that a list works, and the page says so at the top and further down.
    assert "nobody was shown a list." in page
    assert "**Whether a list makes anybody buy.** A hit is not an effect." in page
    # The run that printed the tables is named.
    assert f"actions/runs/{NO_RUN})" in page


def test_every_picture_has_words_for_readers_who_cannot_see_it(small):
    page = lists_page.render(small, NO_RUN)
    pictures = re.findall(r"^!\[(.*)\]\((.*)\)$", page, flags=re.MULTILINE)
    assert [Path(path).stem for _, path in pictures] == [
        "hits_by_week",
        "buyers_by_own_products",
        "hits_by_own_products",
        "hits_by_place",
        "own_products_bought_again",
    ]
    assert sorted(Path(path).stem for _, path in pictures) == sorted(
        chart.__name__ for chart in lists_charts.CHARTS
    )
    for words, path in pictures:
        assert words.startswith(("Line chart: ", "Bar chart: ")) and len(words) > 60
        assert path == f"../{lists_charts.FOLDER.as_posix()}/{Path(path).name}"


def test_the_rules_of_the_page_are_those_of_the_decisions_page():
    assert re.fullmatch(r"[0-9a-f]{40}", lists_page.RULES_COMMIT)
    assert re.fullmatch(r"[0-9]+", lists_page.FIRST_TRIAL)
    assert re.fullmatch(r"[0-9]+", lists_page.FIRST_BUILD)
    assert lists_page.FIRST_TRIAL != lists_page.FIRST_BUILD
    decisions = in_one_line((ROOT / "docs" / "decisions.md").read_text(encoding="utf-8"))
    rules = decisions[
        decisions.index(
            '**Step 4.1: two simple lists of products, the best-sellers and "Buy again".**'
        ) :
    ]
    for rule in (
        "**A list is twelve products for one customer and one week.**",
        "**The best-seller list: the twelve products that sold the most pieces in the week "
        "before.**",
        '**The list "Buy again": the customer\'s own products of the 52 weeks before the '
        "week, the most recently bought first.**",
        "**The lists are tried on the customers who bought in the week.**",
        "**The weeks are the 40 weeks from 25 Sep 2019 to 30 Jun 2020,**",
        "**Three read-outs for each list,**",
        "**Two more tables say for whom and where a list works.**",
        "**The list to beat is named by a rule: the list with more buyers with a hit over "
        "the 40 weeks together.**",
        "**The check: does knowing what a customer bought before help to pick products for them?**",
        "**No product is named in this step.**",
    ):
        assert rule in rules, rule
    # The numbers that the rules name are the settings that the page writes out.
    assert (LIST_PLACES, BEST_SELLER_WEEKS, BUY_AGAIN_WEEKS) == (12, 1, 52)
    assert (LIST_WEEKS, WEEKS_TO_BE_AHEAD) == (40, 34)
    # The page uses the words of the rules for its verdict.
    assert BUY_AGAIN_FINDS_MORE == "Buy again finds more buyers than the best-sellers"
    assert BUY_AGAIN_DOES_NOT_FIND_MORE == (
        "Buy again does not find more buyers than the best-sellers"
    )
    assert "(decisions.md)" in lists_page.rules_first()
    assert 'under "Step 4.1"' in in_one_line(lists_page.rules_first())
    assert "(decisions.md)" in lists_page.can_change()
    # The page tells the rule of each list in the words of simple_lists.py.
    told = in_one_line(lists_page.the_two_lists())
    assert f"**Best-sellers.** {RULES[BEST_SELLERS]}" in told
    assert f"**Buy again.** {RULES[BUY_AGAIN]}" in told


def test_the_weeks_of_the_page_are_the_weeks_that_dbt_uses(made_up):
    last_day = date.fromisoformat(SETTINGS["last_day_of_data"])
    first_week = last_day + timedelta(days=1) - timedelta(weeks=52)
    assert list(THE_WEEKS) == [first_week + timedelta(weeks=number) for number in range(LIST_WEEKS)]
    assert (FIRST_WEEK, LAST_DAY, FIRST_LIVE_DAY) == (
        date(2019, 9, 25),
        date(2020, 6, 30),
        date(2020, 7, 1),
    )
    assert all(week.weekday() == 2 for week in THE_WEEKS)
    # dbt makes its lists for the same weeks, and for no live week.
    assert sorted({row["week_start"] for row in made_up["simple_lists_weekly"]}) == list(THE_WEEKS)
    live = [row["week_start"] for row in made_up["target_weekly"] if row["is_live_week"]]
    assert min(live) == FIRST_LIVE_DAY and not set(live) & set(THE_WEEKS)


def test_the_page_names_the_weeks_and_says_why_no_live_week_is_among_them(small):
    page = page_of(small)
    assert "The lists are tried on 40 weeks: from 25 Sep 2019 to 30 Jun 2020." in page
    assert "These are the weeks before the live weeks, which start on 1 Jul 2020." in page
    assert "No list is tried on a live week here." in page
    assert "No list of products has been tried on them." in page
    assert "Step 4.3 then judges those lists on the live weeks" in page
    assert "The two lists learn nothing." in page


def test_tables_from_two_runs_are_refused(monkeypatch):
    def from_two_runs(table_set, folder=None):
        return {}, "1" if table_set is SIMPLE_LISTS else "2"

    monkeypatch.setattr(lists_page, "saved_answers", from_two_runs)
    with pytest.raises(AnswersError, match="do not come from the same run"):
        lists_page.saved_tables()


def test_the_paragraph_about_the_code_of_the_page_waits_for_its_commit(monkeypatch):
    """A commit cannot name itself. The paragraph is written once the commit has a name."""
    said = "The code that writes this page was pushed before any result was printed"
    monkeypatch.setattr(lists_page, "PAGE_CODE_COMMIT", "")
    assert said not in in_one_line(lists_page.rules_first())
    monkeypatch.setattr(lists_page, "PAGE_CODE_COMMIT", "0123456789abcdef" * 2 + "01234567")
    text = in_one_line(lists_page.rules_first())
    assert said in text
    assert f'under "{lists_page.WHAT_HAPPENED}"' in text
    assert "/commit/0123456789abcdef0123456789abcdef01234567)" in text


def test_commits_between_the_rules_and_the_build_are_named(monkeypatch):
    assert lists_page.COMMITS_BETWEEN == ()
    text = in_one_line(lists_page.rules_first())
    assert "between the rules and that run" not in text
    assert f"/commit/{lists_page.RULES_COMMIT})" in text
    assert f"/actions/runs/{lists_page.FIRST_TRIAL})" in text
    assert f"/actions/runs/{lists_page.FIRST_BUILD})" in text
    assert "nobody looked at the tables of that trial" in text
    monkeypatch.setattr(
        lists_page, "COMMITS_BETWEEN", (("a" * 40, "A made-up fix of a name in the SQL."),)
    )
    text = in_one_line(lists_page.rules_first())
    assert "One commit lies between the rules and that run. None of them changed a rule:" in text
    assert "[aaaaaaa](" in text and "A made-up fix of a name in the SQL." in text


# ----------------------------------------------------------------------------------------
# The check: every outcome has its sentence
# ----------------------------------------------------------------------------------------

# The worlds of the outcomes. In the first, the best-seller list finds more buyers in 38 of
# the 40 weeks. In the second, both lists find equally many buyers in every week.
FEWER = world_with(
    {
        number: BEST_SELLERS_AHEAD
        for number in range(LIST_WEEKS)
        if number not in (QUIET_WEEK, STRONG_WEEK)
    }
)
ALL_LEVEL = world_with({number: LEVEL for number in range(LIST_WEEKS)})
WHAT_A_LATER_LIST_HAS_TO_DO = (
    "A list that a later step builds has to find more buyers than this one, or the effort "
    "was not worth it."
)


def weeks_behind(count: int) -> dict:
    """The small world with so many weeks in which the best-seller list finds more buyers."""
    return tables_of(world_with({20 + number: BEST_SELLERS_AHEAD for number in range(count)}))


def test_the_page_says_so_when_buy_again_finds_more(small):
    page = page_of(small)
    assert (
        f"**{BUY_AGAIN_FINDS_MORE}**, by the check that was written down in advance. Over "
        "the 40 weeks together, 43.8% of the buyers bought at least one product of their "
        '"Buy again" list, and 20.5% bought one of the best-seller list. "Buy again" had '
        "more buyers with a hit in 40 of the 40 weeks. - The list to beat is"
    ) in page
    assert (
        'Part one: over the 40 weeks together, "Buy again" found 14,900 buyers and the '
        "best-seller list 6,960. That is more than the best-seller list, so part one holds. "
        'Part two: "Buy again" had more buyers with a hit in 40 of the 40 weeks, and the '
        "check asks for at least 34. So part two holds."
    ) in page
    assert (
        f'**{BUY_AGAIN_FINDS_MORE}.** The list to beat is "Buy again": it found more '
        f"buyers. {WHAT_A_LATER_LIST_HAS_TO_DO}"
    ) in page
    assert (
        '"Buy again" found 7,940 more buyers than the best-seller list, which is 114.1% more.'
    ) in page
    assert 'against the list to beat of this page: "Buy again".' in page
    assert BUY_AGAIN_DOES_NOT_FIND_MORE not in page
    assert "part one does not hold" not in page and "part two does not hold" not in page
    assert "cannot be read" not in page


def test_the_page_says_so_when_buy_again_finds_fewer():
    tables = tables_of(FEWER)
    check = the_check(tables)
    assert not check.holds and check.weeks_buy_again_ahead == 2
    assert (check.buy_again_found, check.best_sellers_found) == (14_900, 17_904)
    page = page_of(tables)
    assert (
        f"**{BUY_AGAIN_DOES_NOT_FIND_MORE}**, by the check that was written down in advance. "
        "Over the 40 weeks together, 33.2% of the buyers bought at least one product of "
        'their "Buy again" list, and 39.8% bought one of the best-seller list. "Buy again" '
        "had more buyers with a hit in 2 of the 40 weeks. Over all weeks together "
        '"Buy again" found fewer buyers than the best-seller list. The check asks for more '
        'buyers on the side of "Buy again" in at least 34 of the 40 weeks.'
    ) in page
    assert (
        "That is fewer than the best-seller list, so part one does not hold. Part two: "
        '"Buy again" had more buyers with a hit in 2 of the 40 weeks, and the check asks '
        "for at least 34. So part two does not hold."
    ) in page
    assert (
        f"**{BUY_AGAIN_DOES_NOT_FIND_MORE}.** The list to beat is the best-seller list: it "
        f"found more buyers. {WHAT_A_LATER_LIST_HAS_TO_DO}"
    ) in page
    assert (
        'The best-seller list found 3,004 more buyers than "Buy again", which is 20.2% more.'
    ) in page
    assert (
        '"Buy again" had more buyers with a hit than the best-seller list in 2 of the 40 '
        "weeks. The best-seller list had more in 38 weeks. For"
    ) in page
    assert "against the list to beat of this page: the best-seller list." in page
    assert f"**{BUY_AGAIN_FINDS_MORE}" not in page


def test_the_page_says_so_when_the_two_lists_are_level():
    tables = tables_of(ALL_LEVEL)
    check = the_check(tables)
    assert check.buy_again_found == check.best_sellers_found == 14_800
    assert not check.holds and check.weeks_buy_again_ahead == 0
    assert check.list_to_beat == BEST_SELLERS
    page = page_of(tables)
    assert (
        '"Buy again" had more buyers with a hit in 0 of the 40 weeks. Over all weeks '
        "together the two lists found equally many buyers, and the check asks for more on "
        'the side of "Buy again". The check asks for more buyers on the side of "Buy again" '
        "in at least 34 of the 40 weeks."
    ) in page
    assert "That is as many as the best-seller list, so part one does not hold." in page
    level = (
        "The two lists found equally many buyers, so the list to beat is the best-seller "
        f"list, the simpler of the two. {WHAT_A_LATER_LIST_HAS_TO_DO}"
    )
    assert f"**{BUY_AGAIN_DOES_NOT_FIND_MORE}.** {level}" in page and page.count(level) == 2
    assert (
        "the buyers who bought at least one of the 12 products of their list. The two lists "
        "found equally many buyers."
    ) in page
    assert (
        '"Buy again" had more buyers with a hit than the best-seller list in 0 of the 40 '
        "weeks. In 40 weeks the two had equally many."
    ) in page
    assert (
        "it found more buyers" not in page
        and "more buyers than"
        not in page.split("## What the two lists found")[1].split("## The check")[0]
    )


@pytest.mark.parametrize(
    "behind, ahead, holds",
    [(0, 40, True), (6, 34, True), (7, 33, False), (20, 20, False)],
)
def test_buy_again_has_to_be_ahead_in_enough_weeks(behind, ahead, holds):
    """More buyers over all weeks together are not enough: it takes 34 of the 40 weeks."""
    tables = weeks_behind(behind)
    check = the_check(tables)
    assert check.more_over_all_weeks and check.weeks_buy_again_ahead == ahead
    assert check.holds is holds and (ahead >= WEEKS_TO_BE_AHEAD) is holds
    page = page_of(tables)
    verdict = BUY_AGAIN_FINDS_MORE if holds else BUY_AGAIN_DOES_NOT_FIND_MORE
    assert page.count(f"**{verdict}") == 2
    assert "That is more than the best-seller list, so part one holds." in page
    assert (
        f'Part two: "Buy again" had more buyers with a hit in {ahead} of the 40 weeks, and '
        f"the check asks for at least 34. So part two {'holds' if holds else 'does not hold'}."
    ) in page
    reason = (
        f'"Buy again" had more buyers with a hit in {ahead} of the 40 weeks. The check asks '
        'for more buyers on the side of "Buy again" in at least 34 of the 40 weeks.'
    )
    assert (reason in page) is not holds
    # Either way "Buy again" found more buyers, so it is the list to beat.
    assert 'The list to beat is "Buy again": it found more buyers.' in page
    if behind:
        assert f"The best-seller list had more in {behind} weeks." in page


def test_a_week_in_which_the_lists_are_level_is_ahead_for_neither():
    tables = tables_of(world_with({0: LEVEL, 1: BEST_SELLERS_AHEAD}))
    assert the_list(tables, BUY_AGAIN)["weeks_ahead"] == 38
    assert the_list(tables, BEST_SELLERS)["weeks_ahead"] == 1
    assert (
        '"Buy again" had more buyers with a hit than the best-seller list in 38 of the 40 '
        "weeks. The best-seller list had more in 1 week. In 1 week the two had equally many."
    ) in page_of(tables)


# A world in which the best-seller list has a hit for five buyers of one week, and for
# nobody else. The tables leave that count empty.
HITS_NOT_SHOWN = [
    {
        (0, OTHER): 60,
        **{(own, AGAIN): 10 + own for own in OWN_NUMBERS},
        **{(own, OTHER): 40 - own for own in OWN_NUMBERS},
        **({(0, BEST): 5} if number == 0 else {}),
    }
    for number in range(LIST_WEEKS)
]


def test_the_check_cannot_be_read_when_a_count_is_not_shown():
    tables = tables_of(HITS_NOT_SHOWN)
    assert the_list(tables, BEST_SELLERS)["customer_weeks_with_a_hit"] is None
    assert the_list(tables, BUY_AGAIN)["customer_weeks_with_a_hit"] == 7_925
    check = the_check(tables)
    assert not check.holds and not check.more_over_all_weeks and check.ahead_in_enough_weeks
    page = page_of(tables)
    assert (
        f"**{BUY_AGAIN_DOES_NOT_FIND_MORE}**, by the check that was written down in advance. "
        '"Buy again" had more buyers with a hit in 40 of the 40 weeks. The buyers with a hit '
        "are not shown for both lists, so the first part of the check cannot be read. - The "
        f'list to beat is "Buy again". {WHAT_A_LATER_LIST_HAS_TO_DO}'
    ) in page
    assert (
        "Part one cannot be read: the buyers with a hit are not shown for both lists. Part "
        'two: "Buy again" had more buyers with a hit in 40 of the 40 weeks'
    ) in page
    # Nothing is worked out from a count that is not shown.
    assert (
        "more buyers than"
        not in page.split("## What the two lists found")[1].split("## The check")[0]
    )
    assert "Of all the products that the buyers bought" not in page
    assert "the measure is" not in page
    assert "| Best-sellers | 26,405 | not shown | not shown | 56,410 | not shown | not shown |" in (
        table_rows(tables)
    )
    assert in_one_line(WHY_A_FIGURE_IS_NOT_SHOWN) in page


@pytest.mark.parametrize(
    "more, said",
    [
        (0, "The two lists found equally many buyers."),
        (5, ""),
        (9, ""),
        (10, '"Buy again" found 10 more buyers than the best-seller list, which is 0.1% more.'),
    ],
)
def test_a_difference_of_1_to_9_buyers_is_not_written(more, said):
    """The page works the lead of a list out from two counts. A small one is not written."""
    level = world_with({number: LEVEL for number in range(LIST_WEEKS)})
    level[0] = {**LEVEL, (1, AGAIN): LEVEL[1, AGAIN] + more}
    tables = tables_of(level)
    check = the_check(tables)
    assert check.buy_again_found - check.best_sellers_found == more
    lists_page.check_the_tables(tables)
    assert lists_page.how_much_more(tables) == said
    found = page_of(tables).split("## What the two lists found")[1].split("## The check")[0]
    read_out = "the buyers who bought at least one of the 12 products of their list."
    assert f"{read_out} {said}".strip() in found
    assert (" more buyers than " in found) is (more >= SMALLEST_GROUP)
    # A count of the page that could stand in a table: nobody, or at least ten.
    assert [lists_page.may_be_written(count) for count in (0, 1, 9, 10, -5, -10)] == [
        True,
        False,
        False,
        True,
        False,
        True,
    ]
    # A lead that is not zero does not read as zero.
    assert [lists_page.not_zero(lead) for lead in (1.1408, 0.004, 0.0004, 0.00004)] == [
        "114.1%",
        "0.4%",
        "0.04%",
        "0.004%",
    ]


# ----------------------------------------------------------------------------------------
# The other sentences
# ----------------------------------------------------------------------------------------


def test_the_list_at_the_top_says_what_the_lists_found(small):
    page = page_of(small)
    top = page.split("## In short")[1].split("## The rules were written first")[0]
    for sentence in (
        'Most buyers bought nothing that their list named: 56.2% of them had no hit on "Buy '
        'again", the list to beat.',
        'Of all the products that the buyers bought, 19.1% stood on their "Buy again" list '
        "and 8.9% on the best-seller list.",
        "For 11.0% of the buyers the two lists are one and the same list. They had not "
        "bought in the 52 weeks before, so nothing is known of them.",
        '8.5% of the buyers had 12 or more products of their own, so their "Buy again" list '
        'held no best-seller. Of them 44.4% had a hit on "Buy again" and 16.7% on the '
        "best-seller list.",
        "The first place of a list was bought more often than the last one: by 23.6% of the "
        'buyers against 3.8% for "Buy again", and by 16.9% against 1.2% for the best-seller '
        "list.",
        'At the first place of "Buy again" stands the product that the customer bought most '
        "recently. 26.5% of those products were bought again in the week.",
        "A hit says that a list named a product that the customer bought. It does not say "
        "that showing the list would have made them buy it: nobody was shown a list.",
    ):
        assert f"- {sentence}" in top, sentence
    assert top.count(" - ") == 9


def test_the_buyers_without_a_hit_are_most_buyers_only_if_they_are():
    tables = tables_of(FEWER)
    # The best-seller list is the list to beat here, and 39.8% of the buyers had a hit on it.
    assert "- 60.2% of the buyers had no hit" not in page_of(tables)
    assert (
        "- Most buyers bought nothing that their list named: 60.2% of them had no hit on "
        "the best-seller list, the list to beat."
    ) in page_of(tables)
    # When more than half of the buyers have a hit, the page does not speak of most buyers.
    many_hits = world_with({number: {**ORDINARY, (1, AGAIN): 900} for number in range(LIST_WEEKS)})
    page = page_of(tables_of(many_hits))
    assert "Most buyers" not in page
    assert '% of the buyers had no hit on "Buy again", the list to beat.' in page


def test_a_sentence_is_left_out_when_one_of_its_figures_is_not_shown():
    tables = tables_of(HITS_NOT_SHOWN)
    top = page_of(tables).split("## In short")[1].split("## The rules were written first")[0]
    # The best-seller list had five hits, and the tables do not show that.
    assert "Of all the products that the buyers bought" not in top
    # What is shown is still said.
    assert "For 9.1% of the buyers the two lists are one and the same list." in top
    assert (
        "Most buyers bought nothing that their list named: 70.0% of them had no hit on "
        '"Buy again", the list to beat.'
    ) in top
    # Nobody bought the first best-seller here, so the first place is not called the better.
    assert (
        'The product at the first place of "Buy again" was bought by 30.0% of the buyers and '
        "the one at the last place by 0.0%. For the best-seller list it is 0.0% and 0.0%."
    ) in top
    # Each of the other sentences needs its figures too.
    assert lists_page.first_and_last_place(tables)
    the_place(tables, 1, BEST_SELLERS)["share_that_bought_it"] = None
    assert lists_page.first_and_last_place(tables) == ""
    assert lists_page.bought_again_at_the_top(tables)
    the_place(tables, 1, BUY_AGAIN)["share_of_own_products_bought"] = None
    assert lists_page.bought_again_at_the_top(tables) == ""
    assert lists_page.nothing_known(tables)
    the_number(tables, 0, BUY_AGAIN)["share_of_customer_weeks"] = None
    assert lists_page.nothing_known(tables) == ""
    assert lists_page.a_full_list(tables)
    the_number(tables, LIST_PLACES, BEST_SELLERS)["share_of_customer_weeks_with_a_hit"] = None
    assert lists_page.a_full_list(tables) == ""
    assert lists_page.without_a_hit(tables)
    the_list(tables, BUY_AGAIN)["share_of_customer_weeks_with_a_hit"] = None
    assert lists_page.without_a_hit(tables) == ""


def test_the_page_names_the_highest_and_the_lowest_week(small):
    page = page_of(small)
    assert (
        'For "Buy again" the share of buyers with a hit was highest in the week from 27 Nov '
        "2019 (49.8%) and lowest in the week from 23 Oct 2019 (37.6%). For the best-seller "
        "list the share of buyers with a hit was highest in the week from 25 Sep 2019 "
        "(20.6%) and lowest in the week from 23 Oct 2019 (17.7%)."
    ) in page
    # Weeks that are all alike have no highest and no lowest one.
    alike = page_of(tables_of([dict(ORDINARY) for _ in range(LIST_WEEKS)]))
    assert "was highest in the week" not in alike


@pytest.mark.parametrize(
    "without_channel_1, said",
    [
        (NO_CHANNEL_1, "from 4 Dec 2019 to 17 Dec 2019"),
        (
            (*NO_CHANNEL_1, THE_WEEKS[20]),
            "from 4 Dec 2019 to 17 Dec 2019 and from 12 Feb 2020 to 18 Feb 2020",
        ),
        # A week without sales through channel 1 that is no week of the lists is not named.
        ((FIRST_LIVE_DAY, FIRST_WEEK - timedelta(weeks=1)), ""),
        ((), ""),
    ],
)
def test_the_page_names_the_weeks_without_sales_through_channel_1(without_channel_1, said):
    page = page_of(tables_of(copy.deepcopy(WORLD), without_channel_1))
    band = f"Nothing was sold through sales channel 1 {said}: the grey band in the chart."
    unusual = (
        "**How the lists do in an ordinary year.** Nothing was sold through sales channel 1 "
        f"{said}, inside the 40 weeks. [The findings page](findings.md) shows how unusual "
        "those weeks were."
    )
    assert (band in page) is bool(said)
    assert (unusual in page) is bool(said)
    if not said:
        assert "sales channel 1" not in page and "ordinary year" not in page
    # The other things that the page cannot say do not depend on those weeks.
    # One bold line at the top, two lists, eight or seven things that the page cannot say,
    # and six that the owner can change.
    assert page.count("- **") == 1 + 2 + (8 if said else 7) + 6


def test_the_page_says_for_whom_the_lists_work(small):
    page = page_of(small)
    assert (
        "For 11.0% of the buyers the two lists are one and the same list. They had not "
        "bought in the 52 weeks before, so nothing is known of them. They are the buyers "
        "without a score of stage 2: [the page on the target and the features]"
        "(target_and_features.md) counted the same customers in another way. In the first "
        "row of the table both lists are the best-seller list, so their figures are the "
        "same. Among the buyers with at least one product of their own, 45.3% had a hit on "
        '"Buy again" and 19.0% on the best-seller list. The share of buyers with a hit on '
        '"Buy again" is highest for the buyers with 11 own products (53.2%) and lowest for '
        "the buyers with no product of their own (32.1%)."
    ) in page
    assert (
        "Down a column the buyers differ in more than what a list knows of them. A buyer "
        "with 12 or more products of their own bought 3.9 different products in the week on "
        "average, and a buyer with one product of their own 1.2. A buyer who buys more "
        "products in a week gives any list more chances of a hit."
    ) in page


def test_more_chances_of_a_hit_are_claimed_only_if_the_table_shows_them(small):
    said = "gives any list more chances of a hit"
    assert said in lists_page.products_in_a_week(small)
    # The buyers with twelve own products now buy fewer products in a week than those with one.
    for name in LISTS:
        few, many = the_number(small, 1, name), the_number(small, LIST_PLACES, name)
        few["bought_products"], many["bought_products"] = 9_000, 2_880
    assert lists_page.products_in_a_week(small) == (
        "A buyer with 12 or more products of their own bought 1.0 different products in the "
        "week on average, and a buyer with one product of their own 3.6."
    )
    # Two averages that differ are not written as the same number.
    for name in LISTS:
        the_number(small, 1, name)["bought_products"] = 2_481
        the_number(small, 1, name)["customer_weeks"] = 2_480
        the_number(small, LIST_PLACES, name)["bought_products"] = 2_882
    assert "bought 1.001 different products" in lists_page.products_in_a_week(small)
    assert "of their own 1.000." in lists_page.products_in_a_week(small)
    assert said in lists_page.products_in_a_week(small)
    # Without a figure there is no sentence.
    the_number(small, 1, BUY_AGAIN)["bought_products"] = None
    assert lists_page.products_in_a_week(small) == ""


def test_the_page_says_which_places_of_a_list_are_right(small):
    page = page_of(small)
    assert (
        "The first place of a list was bought more often than the last one: by 23.6% of the "
        'buyers against 3.8% for "Buy again", and by 16.9% against 1.2% for the best-seller '
        'list. On 89.0% of the lists "Buy again" the first place held a product of the '
        "customer's own, and on 8.5% the last place did. On the other lists a best-seller "
        "stood there."
    ) in page
    assert (
        "how many of those products the customer bought again in the week. At the first "
        'place of "Buy again" stands the product that the customer bought most recently. '
        "26.5% of those products were bought again in the week."
    ) in page


def test_the_first_place_is_called_better_only_if_it_is(small):
    # The first and the last place of the best-seller list change their figures.
    first, last = the_place(small, 1, BEST_SELLERS), the_place(small, LIST_PLACES, BEST_SELLERS)
    for column in ("customer_weeks_that_bought_it", "share_that_bought_it"):
        first[column], last[column] = last[column], first[column]
    assert first["share_that_bought_it"] < last["share_that_bought_it"]
    lists_page.check_the_tables(small)
    said = lists_page.first_and_last_place(small)
    assert "more often" not in said
    assert said == (
        'The product at the first place of "Buy again" was bought by 23.6% of the buyers and '
        "the one at the last place by 3.8%. For the best-seller list it is 1.2% and 16.9%."
    )
    assert f"- {said}" in page_of(small)


@pytest.mark.parametrize(
    "again, best, said",
    [(0.2, 0.1, "higher than"), (0.1, 0.2, "lower than"), (0.15, 0.15, "the same as")],
)
def test_the_measure_of_the_competition_is_set_next_to_the_other(small, again, best, said):
    the_list(small, BUY_AGAIN)["map_at_12"] = again
    the_list(small, BEST_SELLERS)["map_at_12"] = best
    page = page_of(small)
    assert (
        f'Over the 40 weeks together the measure is {again:.4f} for "Buy again" and '
        f'{best:.4f} for the best-seller list. The value of "Buy again" is {said} that of '
        "the best-seller list."
    ) in page
    assert "These values cannot be set next to the leaderboard of the competition." in page
    assert "The check of this page does not use it." in page


def test_the_measure_of_the_small_world_is_the_one_worked_out_by_hand(small):
    # In an ordinary week, on the best-seller list: 20 buyers with a hit at place 3 of two
    # bought products, 10 with a hit at place 12, and 12 buyers of each number of own
    # products with a hit at place 1.
    ordinary = (
        20 * Fraction(1, 3) / 2
        + 10 * Fraction(1, 12)
        + sum(12 * Fraction(1, 2 + own // 4) for own in OWN_NUMBERS)
    )
    assert found_by(ORDINARY, BEST_SELLERS).precision == ordinary
    assert the_week(small, 0, BEST_SELLERS)["map_at_12"] == pytest.approx(float(ordinary / 844))
    assert the_list(small, BEST_SELLERS)["map_at_12"] == pytest.approx(
        float(LIST_WEEKS * ordinary / 34_000)
    )
    assert the_list(small, BUY_AGAIN)["map_at_12"] > the_list(small, BEST_SELLERS)["map_at_12"]
    assert 'The value of "Buy again" is higher than that of the best-seller list.' in page_of(small)


def test_the_tables_of_the_page_hold_the_figures_of_the_result_tables(small):
    rows = table_rows(small)
    for row in (
        "| Best-sellers | 34,000 | 6,960 | 20.5% | 78,160 | 6,960 | 8.9% |",
        "| Buy again | 34,000 | 14,900 | 43.8% | 78,160 | 14,900 | 19.1% |",
        "| None | 11.0% | 32.1% | 26.4% | 32.1% | 26.4% |",
        "| 3 | 7.6% | 18.6% | 15.7% | 42.6% | 35.9% |",
        "| 12 or more | 8.5% | 16.7% | 4.3% | 44.4% | 11.4% |",
        "| 1 | 16.9% | 23.6% | 89.0% | 26.5% |",
        "| 3 | 2.4% | 3.8% | 74.4% | 0.0% |",
        "| 12 | 1.2% | 3.8% | 8.5% | 13.9% |",
    ):
        assert row in rows, row
    # Three tables with their header and their line of dashes: 2, 13 and 12 rows.
    assert len(rows) == 3 * 2 + 2 + (LIST_PLACES + 1) + LIST_PLACES
    assert NOT_SHOWN not in page_of(small)
    assert (
        "The 40 weeks had 34,000 buyers. Both lists are tried on the same buyers, so the "
        "first column is the same for both. Together the buyers bought 78,160 products."
    ) in page_of(small)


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
    lists_page.check_the_tables(tables)
    page = page_of(tables)
    assert "| 7 | not shown | not shown | not shown | not shown | not shown |" in table_rows(tables)
    assert page.count(in_one_line(WHY_A_FIGURE_IS_NOT_SHOWN)) == 1
    # A sum with a part that is not shown is not written.
    assert lists_page.with_own_products(tables, BUY_AGAIN) is None
    assert "Among the buyers with at least one product of their own" not in page
    # The highest and the lowest number are named among the numbers that are shown.
    assert "is highest for the buyers with 11 own products (53.2%)" in page
    # The five buyers are nowhere on the page: no count of the tables is added to or taken
    # from another one.
    assert lists_page.added_up([10, None, 30]) is None and lists_page.added_up([10, 30]) == 40
    assert lists_page.divided(None, 10) is None and lists_page.divided(10, 0) is None


# ----------------------------------------------------------------------------------------
# A sentence that is no longer true stops the page
# ----------------------------------------------------------------------------------------


def share_again(row: dict, share: str, top: str, bottom: str) -> None:
    """Work a share of a changed row out again, so that only one thing about it is wrong."""
    row[share] = row[top] / row[bottom]


def a_list_is_missing(tables: dict) -> None:
    tables["simple_lists"] = tables["simple_lists"][:1]


def the_two_lists_have_changed_names(tables: dict) -> None:
    best, again = the_list(tables, BEST_SELLERS), the_list(tables, BUY_AGAIN)
    best["list_name"], again["list_name"] = BUY_AGAIN, BEST_SELLERS


def the_lists_have_other_buyers(tables: dict) -> None:
    the_list(tables, BEST_SELLERS)["customer_weeks"] += 10


def another_number_of_weeks(tables: dict) -> None:
    for name in LISTS:
        the_list(tables, name)["weeks"] = LIST_WEEKS - 1


def more_buyers_with_a_hit_than_buyers(tables: dict) -> None:
    row = the_list(tables, BUY_AGAIN)
    row["customer_weeks_with_a_hit"] = row["customer_weeks"] + 10


def a_share_of_the_buyers_that_is_not_its_count(tables: dict) -> None:
    the_list(tables, BUY_AGAIN)["share_of_customer_weeks_with_a_hit"] += 0.01


def a_share_of_the_products_that_is_not_its_count(tables: dict) -> None:
    the_list(tables, BEST_SELLERS)["share_of_bought_products_on_the_list"] += 0.01


def more_products_on_the_list_than_were_bought(tables: dict) -> None:
    row = the_list(tables, BUY_AGAIN)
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
    row = the_list(tables, BUY_AGAIN)
    row["map_at_12"] = row["share_of_customer_weeks_with_a_hit"] + 0.01


def a_measure_below_its_lowest_value(tables: dict) -> None:
    row = the_list(tables, BUY_AGAIN)
    row["map_at_12"] = row["share_of_customer_weeks_with_a_hit"] / LIST_PLACES**2 - 0.001


def more_weeks_ahead_than_weeks(tables: dict) -> None:
    the_list(tables, BUY_AGAIN)["weeks_ahead"] = LIST_WEEKS + 1


def both_lists_ahead_in_the_same_week(tables: dict) -> None:
    the_list(tables, BEST_SELLERS)["weeks_ahead"] = 1


def another_list_to_beat_than_the_rule_names(tables: dict) -> None:
    for name in LISTS:
        the_list(tables, name)["is_the_list_to_beat"] = name == BEST_SELLERS


def a_week_is_missing(tables: dict) -> None:
    tables["simple_lists_weekly"] = [
        row for row in tables["simple_lists_weekly"] if row["week_start"] != THE_WEEKS[7]
    ]


def a_week_has_only_one_list(tables: dict) -> None:
    tables["simple_lists_weekly"].remove(the_week(tables, 7, BEST_SELLERS))


def a_live_week_among_the_weeks(tables: dict) -> None:
    for name in LISTS:
        row = the_week(tables, LIST_WEEKS - 1, name)
        row["week_start"] = FIRST_LIVE_DAY
        row["last_day"] = FIRST_LIVE_DAY + timedelta(days=6)


def a_week_of_eight_days(tables: dict) -> None:
    for name in LISTS:
        the_week(tables, 3, name)["last_day"] += timedelta(days=1)


def a_week_with_other_buyers_for_one_list(tables: dict) -> None:
    row = the_week(tables, 3, BEST_SELLERS)
    row["buying_customers"] += 10
    share_again(row, "share_of_customers_with_a_hit", "customers_with_a_hit", "buying_customers")


def sales_of(tables: dict, number: int) -> dict:
    return findings.one(tables["kpi_weekly"], "week_start", THE_WEEKS[number])


def scores_of(tables: dict, number: int) -> dict:
    return findings.one(tables["target_weekly"], "week_start", THE_WEEKS[number])


def other_buyers_than_the_weekly_sales(tables: dict) -> None:
    sales_of(tables, 3)["buying_customers"] += 10


def a_week_that_the_weekly_sales_do_not_know(tables: dict) -> None:
    tables["kpi_weekly"].remove(sales_of(tables, 3))


def weeks_that_do_not_add_up(tables: dict) -> None:
    sales_of(tables, 3)["buying_customers"] += 10
    for name in LISTS:
        row = the_week(tables, 3, name)
        row["buying_customers"] += 10
        share_again(
            row, "share_of_customers_with_a_hit", "customers_with_a_hit", "buying_customers"
        )


def weeks_ahead_that_the_weeks_do_not_count(tables: dict) -> None:
    the_list(tables, BUY_AGAIN)["weeks_ahead"] = LIST_WEEKS - 1


def a_weekly_share_that_is_not_its_count(tables: dict) -> None:
    the_week(tables, 3, BUY_AGAIN)["share_of_customers_with_a_hit"] += 0.01


def a_weekly_measure_out_of_its_bounds(tables: dict) -> None:
    the_week(tables, 3, BEST_SELLERS)["map_at_12"] = 0.9


def a_number_of_own_products_is_missing(tables: dict) -> None:
    tables["simple_lists_by_own_products"] = [
        row
        for row in tables["simple_lists_by_own_products"]
        if row["own_products_on_the_list"] != 5
    ]


def a_number_with_other_buyers_for_one_list(tables: dict) -> None:
    the_number(tables, 5, BEST_SELLERS)["customer_weeks"] += 10


def numbers_that_do_not_add_up(tables: dict) -> None:
    for name in LISTS:
        row = the_number(tables, 5, name)
        row["customer_weeks"] += 10
        row["share_of_customer_weeks"] = (
            row["customer_weeks"] / the_list(tables, name)["customer_weeks"]
        )
        share_again(
            row, "share_of_customer_weeks_with_a_hit", "customer_weeks_with_a_hit", "customer_weeks"
        )


def a_share_of_all_buyers_that_is_not_its_count(tables: dict) -> None:
    for name in LISTS:
        the_number(tables, 5, name)["share_of_customer_weeks"] += 0.01


def two_lists_for_buyers_without_an_own_product(tables: dict) -> None:
    row = the_number(tables, 0, BUY_AGAIN)
    row["customer_weeks_with_a_hit"] += 10
    row["bought_products_on_the_list"] += 10
    share_again(
        row, "share_of_customer_weeks_with_a_hit", "customer_weeks_with_a_hit", "customer_weeks"
    )
    share_again(
        row,
        "share_of_bought_products_on_the_list",
        "bought_products_on_the_list",
        "bought_products",
    )


def other_buyers_with_a_score_than_stage_2(tables: dict) -> None:
    scores_of(tables, 3)["scored_customers_who_bought"] += 10


def other_buyers_without_a_score_than_stage_2(tables: dict) -> None:
    scores_of(tables, 3)["buying_customers_not_scored"] += 10


def a_week_that_the_table_of_the_target_does_not_know(tables: dict) -> None:
    tables["target_weekly"].remove(scores_of(tables, 3))


def a_place_is_missing(tables: dict) -> None:
    tables["simple_lists_by_place"] = [
        row for row in tables["simple_lists_by_place"] if row["place"] != LIST_PLACES
    ]


def a_place_with_other_buyers(tables: dict) -> None:
    row = the_place(tables, 4, BEST_SELLERS)
    row["customer_weeks"] += 10
    share_again(row, "share_that_bought_it", "customer_weeks_that_bought_it", "customer_weeks")


def a_share_of_a_place_that_is_not_its_count(tables: dict) -> None:
    the_place(tables, 4, BUY_AGAIN)["share_that_bought_it"] += 0.01


def own_products_on_the_best_seller_list(tables: dict) -> None:
    the_place(tables, 4, BEST_SELLERS)["customer_weeks_with_an_own_product"] = 50


def more_own_products_bought_than_stood_at_a_place(tables: dict) -> None:
    row = the_place(tables, LIST_PLACES, BUY_AGAIN)
    row["customer_weeks_that_bought_an_own_product"] = (
        row["customer_weeks_with_an_own_product"] + 10
    )
    share_again(
        row,
        "share_of_own_products_bought",
        "customer_weeks_that_bought_an_own_product",
        "customer_weeks_with_an_own_product",
    )


def more_own_products_bought_than_products_bought_at_a_place(tables: dict) -> None:
    row = the_place(tables, 1, BUY_AGAIN)
    row["customer_weeks_that_bought_an_own_product"] = row["customer_weeks_that_bought_it"] + 10
    share_again(
        row,
        "share_of_own_products_bought",
        "customer_weeks_that_bought_an_own_product",
        "customer_weeks_with_an_own_product",
    )


def an_own_product_where_no_list_has_that_many(tables: dict) -> None:
    row = the_place(tables, 5, BUY_AGAIN)
    row["customer_weeks_with_an_own_product"] += 10
    share_again(
        row,
        "share_of_own_products_bought",
        "customer_weeks_that_bought_an_own_product",
        "customer_weeks_with_an_own_product",
    )


def places_that_do_not_add_up(tables: dict) -> None:
    row = the_place(tables, 2, BUY_AGAIN)
    row["customer_weeks_that_bought_it"] += 10
    share_again(row, "share_that_bought_it", "customer_weeks_that_bought_it", "customer_weeks")


# Each change with a part of the sentence that the tables no longer support.
CHANGES: list[tuple[Callable[[dict], None], str]] = [
    (a_list_is_missing, "one row for each list, in the order of the page"),
    (the_two_lists_have_changed_names, "one row for each list, in the order of the page"),
    (the_lists_have_other_buyers, "Both lists are tried on the same buyers: customer_weeks"),
    (another_number_of_weeks, "The lists are tried on 40 weeks"),
    (more_buyers_with_a_hit_than_buyers, "No more buyers have a hit than there are: Buy again"),
    (a_share_of_the_buyers_that_is_not_its_count, "the buyers with a hit of Buy again"),
    (
        a_share_of_the_products_that_is_not_its_count,
        "the bought products on the list of Best-sellers",
    ),
    (
        more_products_on_the_list_than_were_bought,
        "No more products are on the list than bought: Buy again",
    ),
    (
        fewer_products_on_the_list_than_buyers_with_a_hit,
        "The bought products on the list fit the buyers with a hit: Buy again",
    ),
    (fewer_bought_products_than_buyers, "Every buyer bought at least one product: Best-sellers"),
    (a_measure_above_its_highest_value, "The measure of the competition lies within its bounds"),
    (a_measure_below_its_lowest_value, "The measure of the competition lies within its bounds"),
    (more_weeks_ahead_than_weeks, "A list is ahead in 0 to 40 weeks: Buy again"),
    (both_lists_ahead_in_the_same_week, "In no week are both lists ahead"),
    (another_list_to_beat_than_the_rule_names, "The list to beat is the one that the rule names"),
    (a_week_is_missing, "The weeks of the lists are the 40 weeks before the live weeks"),
    (a_week_has_only_one_list, "Every week has one row for each list"),
    (a_live_week_among_the_weeks, "The weeks of the lists are the 40 weeks before the live weeks"),
    (a_week_of_eight_days, "A week has seven days: the week from 16 Oct 2019"),
    (
        a_week_with_other_buyers_for_one_list,
        "Both lists have the same buyers in the week from 16 Oct 2019",
    ),
    (
        other_buyers_than_the_weekly_sales,
        "The buyers are the buyers of the weekly sales in the week from 16 Oct 2019",
    ),
    (
        a_week_that_the_weekly_sales_do_not_know,
        "The weekly sales know the week from 16 Oct 2019",
    ),
    (weeks_that_do_not_add_up, "The weeks add up to all weeks together: customer_weeks"),
    (
        weeks_ahead_that_the_weeks_do_not_count,
        "The weeks in which a list is ahead are counted from the weeks: Buy again",
    ),
    (
        a_weekly_share_that_is_not_its_count,
        "the buyers with a hit of Buy again in the week from 16 Oct 2019",
    ),
    (
        a_weekly_measure_out_of_its_bounds,
        "The measure of the competition lies within its bounds: Best-sellers, the week from",
    ),
    (a_number_of_own_products_is_missing, "The buyers are sorted by 0 to 12 own products"),
    (a_number_with_other_buyers_for_one_list, "Both lists have the same buyers: 5 own products"),
    (
        numbers_that_do_not_add_up,
        "The numbers of own products add up to all buyers: customer_weeks",
    ),
    (a_share_of_all_buyers_that_is_not_its_count, "the buyers of Best-sellers, 5 own products"),
    (
        two_lists_for_buyers_without_an_own_product,
        "For buyers without an own product the two lists are the same list",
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
        "the buyers who bought the product of Buy again at place 4",
    ),
    (
        own_products_on_the_best_seller_list,
        "The best-seller list does not ask for own products: place 4",
    ),
    (
        more_own_products_bought_than_stood_at_a_place,
        "No more own products were bought than stood at place 12",
    ),
    (
        more_own_products_bought_than_products_bought_at_a_place,
        "The own products bought at place 1 are among the products bought there",
    ),
    (
        an_own_product_where_no_list_has_that_many,
        "An own product stands at place 5 on the lists with that many own products",
    ),
    (places_that_do_not_add_up, "The places add up to the bought products on the list: Buy again"),
]


@pytest.mark.parametrize(
    "change, sentence", CHANGES, ids=[change.__name__ for change, _ in CHANGES]
)
def test_a_sentence_that_is_no_longer_true_stops_the_page(small, change, sentence):
    lists_page.render(small, NO_RUN)
    change(small)
    with pytest.raises(FindingsError) as stopped:
        lists_page.render(small, NO_RUN)
    assert str(stopped.value).startswith("The tables no longer support this sentence: ")
    assert sentence in str(stopped.value)


def test_the_changes_are_42_and_each_has_a_name_of_its_own():
    assert len(CHANGES) == len({change.__name__ for change, _ in CHANGES}) == 42


def test_two_figures_that_differ_in_the_last_digits_are_the_same_figure(small):
    """BigQuery and the page divide in their own ways, so the last digits can differ."""
    page = lists_page.render(small, NO_RUN)
    for name in SIMPLE_LISTS.tables:
        for row in small[name.name]:
            for column, value in row.items():
                if isinstance(value, float) and column.startswith("share"):
                    row[column] = value * (1 + 1e-13)
    assert lists_page.render(small, NO_RUN) == page


def test_the_tables_of_the_made_up_world_pass_what_the_page_asks_of_them(made_up):
    lists_page.check_the_tables(made_up)


# ----------------------------------------------------------------------------------------
# The charts
# ----------------------------------------------------------------------------------------


def test_every_chart_can_be_drawn(made_up, small, tmp_path):
    for name, tables in (("made_up", made_up), ("small", small)):
        drawn = lists_charts.draw_all(tables, tmp_path / name)
        assert [path.stem for path in drawn] == [chart.__name__ for chart in lists_charts.CHARTS]
        for path in drawn:
            width, height = width_and_height(path)
            assert width == round(charts.WIDTH * charts.DPI)
            assert 400 < height < 1600
        # Drawn twice from the same tables, a picture is the same file.
        again = lists_charts.draw_all(tables, tmp_path / name / "again")
        for picture, same_picture in zip(drawn, again, strict=True):
            assert picture.read_bytes() == same_picture.read_bytes()


def test_the_charts_can_be_drawn_when_figures_are_left_empty(small, tmp_path):
    lists_charts.draw_all(small, tmp_path / "all shown")
    for world, higher in (
        (A_NUMBER_NOT_SHOWN, ("buyers_by_own_products", "hits_by_own_products")),
        (HITS_NOT_SHOWN, ("hits_by_week", "hits_by_own_products", "hits_by_place")),
    ):
        folder = tmp_path / higher[0]
        tables = tables_of(world)
        assert len(lists_charts.draw_all(tables, folder)) == len(lists_charts.CHARTS)
        # A picture with a line of words under it is higher than one without.
        for chart in lists_charts.CHARTS:
            with_a_line = width_and_height(folder / f"{chart.__name__}.png")[1]
            without = width_and_height(tmp_path / "all shown" / f"{chart.__name__}.png")[1]
            assert (with_a_line > without) is (chart.__name__ in higher), chart.__name__


def test_a_gap_in_a_line_is_explained_only_if_it_hides_a_count(made_up):
    hidden = lists_charts.a_count_is_not_shown
    # In the made-up world no buyer has twelve own products: nothing to count, nothing hidden.
    rows = lists_charts.by_own_products(made_up)
    assert rows[LIST_PLACES][BUY_AGAIN]["share_of_customer_weeks_with_a_hit"] is None
    assert not hidden(rows, "customer_weeks_with_a_hit")
    assert hidden(
        lists_charts.by_own_products(tables_of(A_NUMBER_NOT_SHOWN)), "customer_weeks_with_a_hit"
    )
    assert hidden(lists_charts.weeks(tables_of(HITS_NOT_SHOWN)), "customers_with_a_hit")
    assert lists_charts.A_GAP_IS_NOT_SHOWN == (
        "A gap in a line: the figure rests on a count of 1 to 9 customers and is not shown."
    )
    assert lists_charts.A_BAR_IS_NOT_SHOWN == (
        '"not shown": the figure rests on a count of 1 to 9 customers.'
    )


def test_a_scale_of_shares_starts_at_zero_and_holds_every_share():
    scale = lists_charts.scale_from_zero
    assert scale([0.04, 0.26]) == [0, 5, 10, 15, 20, 25, 30]
    assert scale([0.438, None, 0.205]) == [0, 10, 20, 30, 40, 50]
    assert scale([1.0]) == [0, 20, 40, 60, 80, 100]
    assert scale([None, 0.003]) == pytest.approx([0, 0.1, 0.2, 0.3])
    # A chart without any share still has a scale.
    assert scale([]) == scale([None]) == [0, 0.1]
    for shares in ([0.0731], [0.5], [0.61], [0.0009]):
        ticks = scale(shares)
        assert ticks[0] == 0 and ticks[-1] >= 100 * shares[0] > ticks[-2]
        assert len(ticks) <= lists_charts.MOST_STEPS + 1
    assert [lists_charts.name_of_a_tick(tick) for tick in (0, 5, 0.5, 0.1 * 3)] == [
        "0%",
        "5%",
        "0.5%",
        "0.3%",
    ]
    percent = lists_charts.in_percent([0.5, None])
    assert percent[0] == 50.0 and math.isnan(percent[1])


def test_what_the_charts_call_a_number_of_own_products_and_a_bar():
    name = lists_charts.name_of_a_number
    assert [name(number) for number in (0, 1, 11, 12)] == ["None", "1", "11", "12 or more"]
    says = lists_charts.what_a_bar_of_own_products_says
    row = {"customer_weeks_with_an_own_product": 50, "share_of_own_products_bought": 0.123}
    assert says(row) == charts.percent(0.123, 1) == "12.3%"
    assert says({**row, "share_of_own_products_bought": None}) == NOT_SHOWN
    assert says({**row, "customer_weeks_with_an_own_product": None}) == "12.3%"
    nobody = {"customer_weeks_with_an_own_product": 0, "share_of_own_products_bought": None}
    assert says(nobody) == lists_charts.NO_OWN_PRODUCT == "no own product stood here"
    # A colour means the same list in every chart of the page.
    assert lists_charts.COLOUR == {BEST_SELLERS: charts.ORANGE, BUY_AGAIN: charts.BLUE}
    assert set(lists_charts.NAME_IN_A_KEY) == set(LISTS)


def test_the_charts_of_the_pages_do_not_share_a_folder_or_a_name():
    others = (
        charts,
        markdown_charts,
        target_charts,
        model_charts,
        replay_charts,
        groups_charts,
        moves_charts,
    )
    folders = [module.FOLDER for module in others] + [lists_charts.FOLDER]
    assert len(set(folders)) == len(others) + 1
    assert lists_charts.FOLDER.parent == SIMPLE_LISTS.folder
    names = {chart.__name__ for chart in lists_charts.CHARTS}
    assert len(names) == len(lists_charts.CHARTS) == 5
    for other in others:
        assert not names & {chart.__name__ for chart in other.CHARTS}


# ----------------------------------------------------------------------------------------
# The page in the repository, and the saved tables it is written from
# ----------------------------------------------------------------------------------------
#
# Everything from here on was added after the result was known. Nothing above was changed
# for it: the tests above are those that were pushed with the code of the page.

PAGE = ROOT / lists_page.PAGE
SAVED = ROOT / SIMPLE_LISTS.folder
CHARTS = ROOT / lists_charts.FOLDER
# The heading on the decisions page under which everything is listed that was changed on
# the page of the step, or noticed about it, after its result was known.
WHAT_HAPPENED = lists_page.WHAT_HAPPENED
# The run that printed the tables of this step for the first time. Every later step prints
# all tables again, and the saved tables then name that later run. The decisions page tells
# what happened when the lists were tried, so it keeps naming this one.
FIRST_PRINT = "52177193909"
# The columns of the four tables that count buyers. A customer who bought in a week is a
# buyer of that week, so each of them counts customers or customer-weeks.
COUNTS_OF_BUYERS = (
    "customer_weeks",
    "customer_weeks_with_a_hit",
    "buying_customers",
    "customers_with_a_hit",
    "customer_weeks_that_bought_it",
    "customer_weeks_with_an_own_product",
    "customer_weeks_that_bought_an_own_product",
)


@pytest.fixture(scope="module")
def saved() -> tuple[dict, str]:
    """The three sets of saved tables together, as the page reads them, and their run."""
    tables, runs = {}, set()
    for table_set in (BUSINESS_QUESTIONS, TARGET_AND_FEATURES, SIMPLE_LISTS):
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
    names = [table.name for table in SIMPLE_LISTS.tables]
    assert names == [
        "simple_lists",
        "simple_lists_weekly",
        "simple_lists_by_own_products",
        "simple_lists_by_place",
    ]
    assert set(tables) >= set(names)
    files = sorted(path.name for path in SAVED.iterdir() if path.is_file())
    assert files == sorted([SOURCE_FILE, *(f"{name}.csv" for name in names)])
    assert len(tables["simple_lists"]) == len(LISTS) == 2
    assert len(tables["simple_lists_weekly"]) == len(LISTS) * LIST_WEEKS == 80
    assert len(tables["simple_lists_by_own_products"]) == len(LISTS) * (LIST_PLACES + 1) == 26
    assert len(tables["simple_lists_by_place"]) == len(LISTS) * LIST_PLACES == 24


def test_a_number_changed_by_hand_in_a_saved_table_is_noticed(tmp_path):
    folder = tmp_path / "copy"
    shutil.copytree(SAVED, folder, ignore=shutil.ignore_patterns("charts"))
    assert saved_answers(SIMPLE_LISTS, folder)[1].isdigit()

    file = folder / "simple_lists.csv"
    text = file.read_text(encoding="utf-8")
    second_list = f"\n2,{BUY_AGAIN},"
    assert text.count(second_list) == 1
    file.write_text(text.replace(second_list, second_list + "1"), encoding="utf-8")
    with pytest.raises(AnswersError, match=r"simple_lists\.csv was changed"):
        saved_answers(SIMPLE_LISTS, folder)


def test_the_page_is_exactly_what_the_code_writes_from_the_saved_tables(saved, page):
    """If this fails, run: uv run python -m retail.reports.lists_page"""
    tables, run = saved
    assert lists_page.render(tables, run) == page


def found_in_the_weeks(tables: dict) -> tuple[dict[str, int], int, dict[str, int]]:
    """Counted here from the weekly table alone: the buyers with a hit of each list over all
    weeks together, the buyers of all weeks, and in how many weeks each list had more buyers
    with a hit than the other one."""
    found = dict.fromkeys(LISTS, 0)
    ahead = dict.fromkeys(LISTS, 0)
    buyers = 0
    weeks = lists_charts.weeks(tables)
    assert len(weeks) == LIST_WEEKS
    for week in weeks:
        hits = {name: week[name]["customers_with_a_hit"] for name in LISTS}
        assert None not in hits.values(), "a count of the check is not shown"
        assert week[BEST_SELLERS]["buying_customers"] == week[BUY_AGAIN]["buying_customers"]
        buyers += week[BUY_AGAIN]["buying_customers"]
        for name in LISTS:
            found[name] += hits[name]
        if hits[BUY_AGAIN] > hits[BEST_SELLERS]:
            ahead[BUY_AGAIN] += 1
        elif hits[BEST_SELLERS] > hits[BUY_AGAIN]:
            ahead[BEST_SELLERS] += 1
    return found, buyers, ahead


def test_the_verdict_on_the_page_is_the_verdict_of_the_saved_tables(saved, page):
    """Worked out here a second time, straight from the counts of the single weeks. The
    check of the step reads the table of all weeks together, which this test does not."""
    tables, _ = saved
    found, buyers, ahead = found_in_the_weeks(tables)
    more = found[BUY_AGAIN] > found[BEST_SELLERS]
    # The check asks for at least 34 of the 40 weeks.
    assert (LIST_WEEKS, WEEKS_TO_BE_AHEAD) == (40, 34)
    in_enough_weeks = ahead[BUY_AGAIN] >= 34
    holds = more and in_enough_weeks
    check = the_check(tables)
    assert check.more_over_all_weeks is more
    assert check.ahead_in_enough_weeks is in_enough_weeks
    assert check.holds is holds
    assert check.weeks_buy_again_ahead == ahead[BUY_AGAIN]
    assert (check.buy_again_found, check.best_sellers_found) == (
        found[BUY_AGAIN],
        found[BEST_SELLERS],
    )
    # The list to beat is the one with more buyers with a hit, and the best-seller list if
    # the two are level.
    to_beat = BUY_AGAIN if more else BEST_SELLERS
    assert check.list_to_beat == to_beat
    text = in_one_line(page)
    assert (f"**{BUY_AGAIN_FINDS_MORE}.**" in text) is holds
    assert (f"**{BUY_AGAIN_FINDS_MORE}**, by the check" in text) is holds
    assert (BUY_AGAIN_DOES_NOT_FIND_MORE in text) is not holds
    assert f'The list to beat is "{to_beat}"' in text
    for name in LISTS:
        assert findings.whole(found[name]) in text
        assert findings.share(found[name] / buyers) in text
    assert f'"Buy again" found {findings.whole(found[BUY_AGAIN])} buyers' in text
    assert f"in {ahead[BUY_AGAIN]} of the {LIST_WEEKS} weeks" in text
    assert f"asks for at least {WEEKS_TO_BE_AHEAD}" in text


def test_the_saved_tables_agree_with_each_other(saved):
    """The checks in dbt make sure of this in BigQuery. Here it is seen on the saved copies."""
    tables, _ = saved
    lists_page.check_the_tables(tables)
    lists = lists_charts.lists(tables)
    found, buyers, ahead = found_in_the_weeks(tables)
    weeks = lists_charts.weeks(tables)
    numbers = lists_charts.by_own_products(tables)
    places = lists_charts.by_place(tables)
    assert len(numbers) == LIST_PLACES + 1 and len(places) == LIST_PLACES
    for name in LISTS:
        row = lists[name]
        # The single weeks add up to the row of all weeks together.
        assert row["weeks"] == LIST_WEEKS
        assert row["customer_weeks"] == buyers
        assert row["customer_weeks_with_a_hit"] == found[name]
        assert row["weeks_ahead"] == ahead[name]
        for column in ("bought_products", "bought_products_on_the_list"):
            assert row[column] == sum(week[name][column] for week in weeks)
        # So do the buyers sorted by their number of own products.
        for column in (
            "customer_weeks",
            "customer_weeks_with_a_hit",
            "bought_products",
            "bought_products_on_the_list",
        ):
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
    # A week is ahead for at most one of the two lists.
    assert sum(ahead.values()) <= LIST_WEEKS
    assert [name for name in LISTS if lists[name]["is_the_list_to_beat"]] == [
        BUY_AGAIN if found[BUY_AGAIN] > found[BEST_SELLERS] else BEST_SELLERS
    ]
    # For a buyer without an own product the two lists are one list, so they find the same.
    nothing_known = numbers[0]
    for column in nothing_known[BUY_AGAIN]:
        if column not in ("list_order", "list_name"):
            assert nothing_known[BUY_AGAIN][column] == nothing_known[BEST_SELLERS][column]
    # A place of "Buy again" holds an own product on every list with at least that many.
    for place, row in enumerate(places, start=1):
        at_least = sum(number[BUY_AGAIN]["customer_weeks"] for number in numbers[place:])
        assert row[BUY_AGAIN]["customer_weeks_with_an_own_product"] == at_least
        for column in ABOUT_OWN_PRODUCTS:
            assert row[BEST_SELLERS][column] is None
    # The buyers of a week are the buyers that step 1.2 counted, and the buyers without an
    # own product are the buyers without a score that step 2.1 counted.
    sales = {week["week_start"]: week for week in tables["kpi_weekly"]}
    scores = {week["week_start"]: week for week in tables["target_weekly"]}
    not_scored = 0
    for week in weeks:
        first_day = week[BUY_AGAIN]["week_start"]
        assert week[BUY_AGAIN]["buying_customers"] == sales[first_day]["buying_customers"]
        assert week[BUY_AGAIN]["buying_customers"] == scores[first_day]["buying_customers"]
        assert scores[first_day]["is_live_week"] is False
        not_scored += scores[first_day]["buying_customers_not_scored"]
    assert nothing_known[BUY_AGAIN]["customer_weeks"] == not_scored


def test_no_saved_count_is_a_count_of_1_to_9_customers(saved):
    tables, _ = saved
    for table in SIMPLE_LISTS.tables:
        rows = tables[table.name]
        names = list(rows[0])
        as_rows = [tuple(row[name] for name in names) for row in rows]
        check_table(table, names, as_rows, SMALLEST_GROUP)


def counts_of_buyers(tables: dict) -> list[int | None]:
    """Every count of buyers in the four tables. The three columns about own products are
    left out for the best-seller list: that list has no own products, so they hold nothing."""
    counts = []
    for table in SIMPLE_LISTS.tables:
        for row in tables[table.name]:
            for column in COUNTS_OF_BUYERS:
                if column not in row:
                    continue
                if column in ABOUT_OWN_PRODUCTS and row["list_name"] == BEST_SELLERS:
                    assert row[column] is None
                    continue
                counts.append(row[column])
    return counts


def groups_that_follow_from_two_counts(tables: dict) -> dict[str, int]:
    """Every group of buyers whose size is not in a table but follows from two counts that
    are: the size is one count less the other. The name says which group it is."""
    groups = {}

    def less(name: str, larger: int | None, smaller: int | None) -> None:
        assert larger is not None and smaller is not None, name
        assert name not in groups
        groups[name] = larger - smaller

    for name, row in lists_charts.lists(tables).items():
        less(f"{name}: no hit", row["customer_weeks"], row["customer_weeks_with_a_hit"])
    for week in lists_charts.weeks(tables):
        for name, row in week.items():
            less(
                f"{name}, week from {row['week_start']}: no hit",
                row["buying_customers"],
                row["customers_with_a_hit"],
            )
    for number, both in enumerate(lists_charts.by_own_products(tables)):
        for name, row in both.items():
            less(
                f"{name}, {number} own products: no hit",
                row["customer_weeks"],
                row["customer_weeks_with_a_hit"],
            )
    for place, both in enumerate(lists_charts.by_place(tables), start=1):
        for name, row in both.items():
            less(
                f"{name}, place {place}: did not buy it",
                row["customer_weeks"],
                row["customer_weeks_that_bought_it"],
            )
        row = both[BUY_AGAIN]
        own = row["customer_weeks_with_an_own_product"]
        own_bought = row["customer_weeks_that_bought_an_own_product"]
        less(f"place {place}: a best-seller stood there", row["customer_weeks"], own)
        less(f"place {place}: an own product stood there and was not bought", own, own_bought)
        less(
            f"place {place}: a best-seller stood there and was bought",
            row["customer_weeks_that_bought_it"],
            own_bought,
        )
    return groups


def test_no_count_of_1_to_9_buyers_follows_from_two_saved_counts(saved):
    """The rule on small groups hides a count of 1 to 9. It cannot stop a reader from taking
    one count from another, and step 2B.1 found two places where that gives a small number.
    So this step looks for such places in its own tables."""
    tables, _ = saved
    counts = counts_of_buyers(tables)
    assert None not in counts, "a count of buyers is left empty"
    assert min(counts) >= SMALLEST_GROUP
    groups = groups_that_follow_from_two_counts(tables)
    assert len(groups) == 2 + 2 * LIST_WEEKS + 2 * (LIST_PLACES + 1) + 5 * LIST_PLACES == 168
    for name, size in groups.items():
        assert size >= 0, f"{name}: more than there are"
        assert not 0 < size < SMALLEST_GROUP, f"{name}: a count of {size} can be worked out"
    # For a buyer without an own product the two lists are the same list, so the two rows
    # differ by nobody. That is all a reader can learn from setting them side by side.
    nothing_known = lists_charts.by_own_products(tables)[0]
    for column in ("customer_weeks", "customer_weeks_with_a_hit"):
        assert nothing_known[BUY_AGAIN][column] == nothing_known[BEST_SELLERS][column]
    # Two more differences give a count that a table shows anyway. The lists with an own
    # product at one place, less those at the next place, are the buyers with exactly that
    # many own products.
    places = lists_charts.by_place(tables)
    numbers = lists_charts.by_own_products(tables)
    for place in range(1, LIST_PLACES):
        exactly = (
            places[place - 1][BUY_AGAIN]["customer_weeks_with_an_own_product"]
            - places[place][BUY_AGAIN]["customer_weeks_with_an_own_product"]
        )
        assert exactly == numbers[place][BUY_AGAIN]["customer_weeks"]
    # What the decisions page says about the smallest of these groups.
    smallest = min(groups, key=groups.get)
    assert smallest == "place 1: a best-seller stood there and was bought"
    assert groups[smallest] > 2000
    decisions = what_the_pages_typed_by_hand_say()["docs/decisions.md"]
    assert (
        "The smallest one that stands for a group of buyers is above two thousand: the "
        "buyers who bought the best-seller that stood at the first place of their "
        '"Buy again" list.' in decisions
    )
    assert f"Every count of buyers in the four tables is at least {smallest_count(tables)}." in (
        decisions
    )


def smallest_count(tables: dict) -> str:
    """The smallest count of buyers in the four tables, as a page writes it."""
    return findings.whole(min(counts_of_buyers(tables)))


def test_every_chart_of_the_page_is_in_the_repository(saved, tmp_path, page):
    drawn = lists_charts.draw_all(saved[0], tmp_path)
    names = sorted(path.name for path in drawn)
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
    for table in SIMPLE_LISTS.tables:
        assert f"/{table.name}.csv)" in page and f"/{table.name}.sql)" in page


def test_the_page_says_that_the_rules_came_first(page):
    assert f"/commit/{lists_page.RULES_COMMIT})" in page
    assert f"/commit/{lists_page.PAGE_CODE_COMMIT})" in page
    assert re.fullmatch(r"[0-9a-f]{40}", lists_page.PAGE_CODE_COMMIT)
    assert lists_page.RULES_COMMIT != lists_page.PAGE_CODE_COMMIT
    for run in (lists_page.FIRST_TRIAL, lists_page.FIRST_BUILD):
        assert run.isdigit()
        assert f"/actions/runs/{run})" in page
    # No commit lies between the rules and the build, so the page names none.
    assert lists_page.COMMITS_BETWEEN == ()
    text = in_one_line(page)
    assert "No rule, limit, read-out or check was changed because of a result." in text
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
    # The tables of the page have a row for each list, each number of own products and
    # each place, and the lines of the head.
    rows = [line for line in page.splitlines() if line.startswith("|")]
    assert len(rows) == (2 + len(LISTS)) + (2 + LIST_PLACES + 1) + (2 + LIST_PLACES)
    # No product is named, and no number of a product is written.
    for row in tables["simple_lists"]:
        assert set(row) & {"article_id", "prod_name", "article"} == set()
    assert "No product is named on this page." in text
    assert not re.search(r"\b0[0-9]{9}\b", page), "a product number stands on the page"


# ----------------------------------------------------------------------------------------
# The pages that are typed by hand
# ----------------------------------------------------------------------------------------

# A percentage such as 11.2%, or a count with a comma in it such as 31,788,324.
FIGURE = re.compile(r"(?<![0-9.,])(?:[0-9]+(?:\.[0-9]+)?%|[0-9]{1,3}(?:,[0-9]{3})+)(?![0-9])")
THE_VERDICT = {True: BUY_AGAIN_FINDS_MORE, False: BUY_AGAIN_DOES_NOT_FIND_MORE}


def text_of(name: str) -> str:
    return in_one_line((ROOT / name).read_text(encoding="utf-8"))


def part_of(text: str, start: str, end: str) -> str:
    """The piece of a page from some words up to other words that follow them."""
    assert text.count(start) == 1, f"the words {start!r} do not stand on the page exactly once"
    begin = text.index(start)
    return text[begin : text.index(end, begin)]


def place_of(figure: str, text: str) -> int:
    """Where a figure stands in a text for the first time, or -1 if it does not.

    It is looked for as a whole figure: 9.0% is not found in 19.0%.
    """
    found = re.search(rf"(?<![0-9.,]){re.escape(figure)}", text)
    return -1 if found is None else found.start()


def what_the_pages_typed_by_hand_say() -> dict[str, str]:
    """The pieces of three pages that repeat results of this step, by the name of the page."""
    return {
        "README.md": part_of(
            text_of("README.md"),
            "**Buy again finds more buyers",
            "**The ranked list finds more buyers",
        ),
        "CLAUDE.md": part_of(text_of("CLAUDE.md"), "- Done: step 4.1", "- The rules of step 4.1"),
        "docs/decisions.md": part_of(
            text_of("docs/decisions.md"), f"**{WHAT_HAPPENED}.**", "**Step 4.2: "
        ),
    }


def test_a_figure_is_looked_for_as_a_whole_figure():
    assert place_of("9.0%", "of them 19.0%, of all 9.0%") == len("of them 19.0%, of all ")
    assert place_of("9.0%", "of them 19.0%") == -1
    assert place_of("4.8%", "14.8% and 24.8%") == -1
    assert FIGURE.findall("9.0% of 2,966,969 buyers in 40 of the 40 weeks, at 0.0242") == [
        "9.0%",
        "2,966,969",
    ]


def test_the_pages_typed_by_hand_repeat_the_verdict_of_the_saved_tables(saved):
    """Nobody may type a result that the saved tables do not hold. So these pieces of the
    front page, of the status and of the decisions page are compared with the tables."""
    tables, _ = saved
    check = the_check(tables)
    lists = lists_charts.lists(tables)
    shares = [
        findings.share(lists[name]["share_of_customer_weeks_with_a_hit"])
        for name in (BUY_AGAIN, BEST_SELLERS)
    ]
    in_weeks = f"in {check.weeks_buy_again_ahead} of the {check.weeks} weeks"
    for name, part in what_the_pages_typed_by_hand_say().items():
        assert THE_VERDICT[check.holds] in part, f"{name} does not give the verdict"
        assert THE_VERDICT[not check.holds] not in part, f"{name} gives the wrong verdict"
        # The two shares of the check, the one of "Buy again" first.
        places = [place_of(value, part) for value in shares]
        assert -1 not in places, f"{name} does not give the shares of the check"
        assert places == sorted(places), f"{name} does not give the shares in their order"
        assert in_weeks in part, f"{name} does not say in how many weeks"
        # The list that the rule names is the one that a later list has to beat. Its name
        # and the words "to beat" stand close together, in either order.
        named = f'"{check.list_to_beat}"'
        assert re.search(rf"{named}.{{0,60}}to beat|to beat.{{0,60}}{named}", part), (
            f"{name} does not name the list to beat"
        )
    # The front page has both shares in its table of findings.
    front_page = (ROOT / "README.md").read_text(encoding="utf-8").splitlines()
    rows = [line for line in front_page if line.startswith("| A list of the products")]
    assert len(rows) == 1, "the table of findings has no row about the lists, or several"
    assert f"**{shares[0]}**" in rows[0] and place_of(shares[1], rows[0]) != -1


def test_the_decisions_page_lists_what_happened_after_the_result_was_known():
    """The page of the step sends its readers to that list, so each point has its line."""
    part = what_the_pages_typed_by_hand_say()["docs/decisions.md"]
    # The runs behind the result, and the two commits that came before it.
    for run in (lists_page.FIRST_TRIAL, lists_page.FIRST_BUILD, FIRST_PRINT):
        assert f"/actions/runs/{run})" in part
    for commit in (lists_page.RULES_COMMIT, lists_page.PAGE_CODE_COMMIT):
        assert f"/commit/{commit})" in part
    for words in (
        "One number about the lists stood in a public log before the code of the page was pushed.",
        "The paragraph that names the commit with the code of the page appeared after the "
        "result was known.",
        "Nothing else on the page was changed after the result was known:",
        "No count is left empty, and no small count can be worked out from the others.",
        "The older pages were written again, and only the run they name changed.",
        'What "the list to beat" means for the next two steps.',
    ):
        assert f"**{words}**" in part, words


def test_the_number_that_stood_in_the_log_is_the_hits_of_both_lists(saved):
    """The table of the hits has one row for every hit, and the log of a build shows how
    many rows a table has. The decisions page says which two figures that number adds up."""
    tables, _ = saved
    lists = lists_charts.lists(tables)
    part = what_the_pages_typed_by_hand_say()["docs/decisions.md"]
    hits = [findings.whole(lists[name]["bought_products_on_the_list"]) for name in LISTS]
    assert (
        f'the {hits[0]} of the best-seller list and the {hits[1]} of "Buy again" together' in part
    )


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


def test_the_page_on_the_result_tables_describes_the_saved_tables(saved):
    tables, _ = saved
    result_tables = text_of("docs/result_tables.md")
    part = part_of(
        result_tables,
        "## The tables of the two simple lists",
        "## The tables of the ranked list",
    )
    for table in SIMPLE_LISTS.tables:
        assert re.search(rf"\| `{table.name}` \| [^|]+ \| {len(tables[table.name])} \|", part)
    # The two tables behind them: a best-seller list of twelve for each week, and one row
    # for every hit of either list.
    lists = lists_charts.lists(tables)
    assert re.search(rf"\| `fct_best_sellers` \| [^|]+ \| {LIST_PLACES * LIST_WEEKS} \|", part)
    hits = findings.whole(sum(lists[name]["bought_products_on_the_list"] for name in LISTS))
    assert re.search(rf"\| `fct_list_hits` \| [^|]+ \| {hits} \|", part)
    assert f"/actions/runs/{lists_page.FIRST_BUILD})" in part
    # The counts of buyers in the four tables: none is left empty, and the smallest one.
    assert None not in counts_of_buyers(tables)
    assert "No count is left empty." in part
    assert f"Every count of buyers in the four tables is at least {smallest_count(tables)}." in part
    # The run that printed the saved tables is named where the page compares the builds.
    assert f"/actions/runs/{saved[1]})" in result_tables


def test_the_status_names_the_page_and_keeps_the_figures_of_this_step_together():
    status = text_of("CLAUDE.md")
    done = part_of(status, "- Done: step 4.1", "- Found in step 4.1")
    assert "`docs/simple_lists.md` is the page of the step" in done
    # The tests of the earlier steps read the status up to the rules of their step, so the
    # parts of the steps must stay apart and in order.
    assert status.index("The rules of step 2B.2") < status.index("Done: step 4.1")
    assert status.index("Found in step 4.1") < status.index("The rules of step 4.1")
    assert "Under way: step 4.1" not in status


def test_the_front_page_leads_to_the_page_of_the_step():
    front_page = (ROOT / "README.md").read_text(encoding="utf-8")
    assert front_page.count("(docs/simple_lists.md)") == 2
    assert "(reports/simple_lists/charts/hits_by_week.png)" in front_page
