"""The two simple lists of products of step 4.1, tested on made-up rows.

Step 4.1 makes two lists of up to twelve products for a customer and a week, without a
model: the best-sellers of the week before, and "Buy again", the customer's own products of
the 52 weeks before, filled up with best-sellers. dbt stores the best-seller lists
(fct_best_sellers) and the products that stood on a list and were bought (fct_list_hits),
and four small result tables hold the totals.

Every customer, product and purchase in this file is made up. They feed no result, no chart
and no example of the project. They are here to answer six questions before anything is sent
to BigQuery:

1. Does each rule put the products on a list in the order its words say? Made-up customers
   buy on days and in numbers that sit on each side of every limit: eleven, twelve and
   thirteen products of their own, a product bought 364 days before the week and one bought
   365 days before, three products that sold equally many pieces around the last place of
   the best-seller list. Each of them has the list written next to them here.
2. Do the two stored tables and the four result tables hold what their SQL files promise?
   Every list, every hit and every figure is worked out a second time in plain Python, day
   by day and straight from the raw rows, and the two calculations are compared. This is
   done twice: with the rule on small groups switched off, and with it switched on as for
   the real tables.
3. Is the measure of the competition counted exactly? Python works it out in fractions, and
   the whole numbers of the SQL have to give the same value.
4. Does a list ever use a purchase from the first day of its week on? What is bought from a
   day on is changed, and no list of a week up to that day may change. And would these tests
   notice if one did? The SQL is made to look ahead on purpose, in two ways, and the tests
   and the checks in dbt have to fail on it.
5. Do the settings of dbt and of Python agree?
6. Does the check of the step say "Buy again finds more buyers" only when both of its
   parts hold?

The made-up world is the one of tests/test_result_tables.py, where customers buy by chance,
with more products and a few more customers who buy what sits at the limits.
tests/test_clean_tables.py breaks each rule of the five new checks on purpose.
"""

from __future__ import annotations

import math
import shutil
from collections import Counter
from dataclasses import dataclass
from datetime import date, timedelta
from fractions import Fraction
from pathlib import Path

import duckdb
import pytest
import yaml
from local_bench import (
    DBT_PROJECT,
    LAST_DAY,
    NEEDS_THE_SCORES,
    fill_raw_tables,
    made_up_id,
    made_up_product,
    run_dbt,
)
from test_result_tables import (
    PRICES,
    PRODUCTS,
    Purchase,
    assert_same,
    built_table,
    by,
    made_up_world,
)

from retail.reports import simple_lists
from retail.reports.answers import SIMPLE_LISTS, SMALLEST_GROUP, check_table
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
    PRECISION_SCALE,
    RULES,
    WEEKS_TO_BE_AHEAD,
    the_check,
    the_list_to_beat,
)

# The weeks of the lists: the 52 weeks of year 2 without the 12 live weeks at their end.
FIRST_WEEK = LAST_DAY + timedelta(days=1) - timedelta(weeks=52)
THE_WEEKS = [FIRST_WEEK + timedelta(weeks=number) for number in range(LIST_WEEKS)]
# The first day of the first live week. No list is tried on a week from this day on.
FIRST_LIVE_DAY = FIRST_WEEK + timedelta(weeks=LIST_WEEKS)

# The numbers of the two lists in the tables: the column list_order.
BEST_SELLER_LIST, BUY_AGAIN_LIST = 1, 2

# ----------------------------------------------------------------------------------------
# The made-up world
# ----------------------------------------------------------------------------------------

# The week on which the made-up customers at the limits are tried: a Wednesday in the middle
# of the 40 weeks. Its first day is the cut-off date of its lists.
THE_WEEK = date(2020, 1, 8)

# Sixteen products that one made-up customer, "the crowd", buys in set numbers of pieces,
# so that the best-seller list of the week is known beforehand. And fourteen products that
# only the customers at the limits buy: their own products. As in the clean tables, a
# product is a whole number here. In the raw rows it is written with ten digits.
E = {number: 600_000_000 + number for number in range(1, 17)}
H = {number: 700_000_000 + number for number in range(1, 15)}

# How many pieces of each product the crowd buys in the seven days before the week. Two
# products are level inside the list (5 and 6), and three are level around its last place
# (11, 12 and 13): the lower product number comes first, so 13 is the one that falls off.
PIECES_IN_THE_WEEK_BEFORE = {
    1: 200,
    2: 190,
    3: 180,
    4: 170,
    5: 160,
    6: 160,
    7: 150,
    8: 140,
    9: 130,
    10: 120,
    11: 110,
    12: 110,
    13: 110,
    14: 100,
}
# Product 15 sells more than any other, but on the first day of the week itself: too late
# for the list of that week. Product 16 sells nearly as much eight days before the week: a
# day too early for it.
PIECES_ON_THE_FIRST_DAY_OF_THE_WEEK = 500
PIECES_EIGHT_DAYS_BEFORE = 400

# So the best-seller list of the week holds the products 1 to 12, in this order.
BEST = [E[number] for number in range(1, LIST_PLACES + 1)]


@dataclass(frozen=True)
class Case:
    """A made-up customer who buys in the week, and the list the rules give them."""

    what: str
    # What the customer bought before the week: how many days before its first day, which
    # product, and how many pieces.
    before: list[tuple[int, int, int]]
    # What the customer buys in the week: on which of its seven days, counted from 0, and
    # which product. One piece each. The same product can be bought more than once.
    in_the_week: list[tuple[int, int]]
    # The list "Buy again" that the rules give the customer for the week, place 1 first.
    buy_again: list[int]
    # How many places of that list hold products the customer bought before. They come
    # first, and best-sellers fill the rest.
    own_places: int
    # The measure of the competition for this customer, as a fraction: for the best-seller
    # list and for "Buy again".
    precision: tuple[Fraction, Fraction]


CASES = [
    # Nothing is known of the customer, so both lists are the best-sellers.
    Case(
        what="bought nothing before the week",
        before=[],
        in_the_week=[(0, E[1]), (1, H[1])],
        buy_again=BEST,
        own_places=0,
        precision=(Fraction(1, 1) / 2, Fraction(1, 1) / 2),
    ),
    # A purchase on the first day of the week is not known on that morning.
    Case(
        what="first bought on the first day of the week",
        before=[],
        in_the_week=[(0, H[1]), (2, H[1])],
        buy_again=BEST,
        own_places=0,
        precision=(Fraction(0), Fraction(0)),
    ),
    Case(
        what="bought one product before the week",
        before=[(10, H[2], 1)],
        in_the_week=[(3, H[2])],
        buy_again=[H[2], *BEST[:11]],
        own_places=1,
        precision=(Fraction(0), Fraction(1, 1) / 1),
    ),
    # Eleven, twelve and thirteen own products: the three sides of the twelve places.
    Case(
        what="bought eleven products before the week",
        before=[(10 + number, H[number], 1) for number in range(1, 12)],
        in_the_week=[(0, E[1]), (6, H[11])],
        # One place is left, and the first best-seller fills it.
        buy_again=[*(H[number] for number in range(1, 12)), E[1]],
        own_places=11,
        precision=(Fraction(1, 1) / 2, (Fraction(1, 11) + Fraction(2, 12)) / 2),
    ),
    Case(
        what="bought twelve products before the week",
        before=[(10 + number, H[number], 1) for number in range(1, 13)],
        in_the_week=[(0, E[1]), (6, H[12])],
        # The list is full of the customer's own products. The best-seller they buy is not
        # on it.
        buy_again=[H[number] for number in range(1, 13)],
        own_places=12,
        precision=(Fraction(1, 1) / 2, Fraction(1, 12) / 2),
    ),
    # What "Buy again" costs: a customer whose list is full of their own products is not
    # shown the best-seller that they then buy.
    Case(
        what="bought twelve products before the week, and only a best-seller in it",
        before=[(10 + number, H[number], 1) for number in range(1, 13)],
        in_the_week=[(2, E[2])],
        buy_again=[H[number] for number in range(1, 13)],
        own_places=12,
        precision=(Fraction(1, 2) / 1, Fraction(0)),
    ),
    Case(
        what="bought thirteen products before the week",
        before=[(10 + number, H[number], 1) for number in range(1, 14)],
        # The thirteenth, bought longest ago, is not on the list.
        in_the_week=[(1, H[1]), (1, H[13])],
        buy_again=[H[number] for number in range(1, 13)],
        own_places=12,
        precision=(Fraction(0), Fraction(1, 1) / 2),
    ),
    # A best-seller that the customer bought before stands on the list once, as their own
    # product. The best-sellers behind it move up, and the last one falls off.
    Case(
        what="one of the products bought before is a best-seller",
        before=[(20, E[3], 1), (30, H[5], 1)],
        in_the_week=[(2, E[3]), (2, E[11]), (4, E[12])],
        buy_again=[E[3], H[5], E[1], E[2], *(E[number] for number in range(4, 12))],
        own_places=2,
        precision=(
            (Fraction(1, 3) + Fraction(2, 11) + Fraction(3, 12)) / 3,
            (Fraction(1, 1) + Fraction(2, 12)) / 3,
        ),
    ),
    # The order among own products: the last day counts first. On the same last day, more
    # pieces come first, counted over the whole 52 weeks. Then the lower product number.
    Case(
        what="several products last bought on the same day",
        before=[
            (5, H[10], 1),
            (15, H[7], 1),
            (15, H[6], 3),
            (15, H[8], 3),
            (15, H[9], 1),
            (100, H[9], 4),
        ],
        in_the_week=[(5, H[8]), (5, H[9])],
        buy_again=[H[10], H[9], H[6], H[8], H[7], *BEST[:7]],
        own_places=5,
        precision=(Fraction(0), (Fraction(1, 2) + Fraction(2, 4)) / 2),
    ),
    Case(
        what="bought more pieces of one product, but longer ago",
        before=[(40, H[2], 9), (20, H[1], 1)],
        in_the_week=[(0, H[2])],
        buy_again=[H[1], H[2], *BEST[:10]],
        own_places=2,
        precision=(Fraction(0), Fraction(1, 2) / 1),
    ),
    # The 52 weeks: 364 days before the week is inside them, 365 days is not.
    Case(
        what="bought one product 364 days and one 365 days before the week",
        before=[(364, H[11], 1), (365, H[12], 1)],
        in_the_week=[(0, H[11]), (0, H[12])],
        buy_again=[H[11], *BEST[:11]],
        own_places=1,
        precision=(Fraction(0), Fraction(1, 1) / 2),
    ),
    Case(
        what="bought only before the 52 weeks",
        before=[(400, H[13], 2)],
        in_the_week=[(6, H[13])],
        buy_again=BEST,
        own_places=0,
        precision=(Fraction(0), Fraction(0)),
    ),
    # The measure of the competition. Two hits at the places 1 and 3: the first counts
    # 1/1, the second 2/3, and the sum is divided by the two products bought.
    Case(
        what="bought the products at the first and the third place",
        before=[(5, H[1], 1), (6, H[2], 1), (7, H[3], 1)],
        in_the_week=[(4, H[1]), (4, H[3])],
        buy_again=[H[1], H[2], H[3], *BEST[:9]],
        own_places=3,
        precision=(Fraction(0), (Fraction(1, 1) + Fraction(2, 3)) / 2),
    ),
    # Fourteen different products in the week: the measure divides by twelve, not fourteen.
    Case(
        what="bought fourteen different products in the week",
        before=[(5, H[1], 1)],
        in_the_week=[
            (0, H[1]),
            (0, E[1]),
            (1, E[2]),
            (1, E[3]),
            *((2 + number % 5, H[number]) for number in range(2, 12)),
        ],
        buy_again=[H[1], *BEST[:11]],
        own_places=1,
        precision=(
            (Fraction(1, 1) + Fraction(2, 2) + Fraction(3, 3)) / 12,
            (Fraction(1, 1) + Fraction(2, 2) + Fraction(3, 3) + Fraction(4, 4)) / 12,
        ),
    ),
    # A product is a hit once, however often it is bought in the week.
    Case(
        what="bought the same product on three days of the week",
        before=[(3, H[4], 2)],
        in_the_week=[(0, H[4]), (3, H[4]), (3, H[4]), (6, H[4])],
        buy_again=[H[4], *BEST[:11]],
        own_places=1,
        precision=(Fraction(0), Fraction(1, 1) / 1),
    ),
    # The last place of the best-seller list: product 12 is on it, product 13 sold equally
    # many pieces and is not.
    Case(
        what="bought the two products that are level at the end of the best-seller list",
        before=[],
        in_the_week=[(1, E[12]), (1, E[13])],
        buy_again=BEST,
        own_places=0,
        precision=(Fraction(1, 12) / 2, Fraction(1, 12) / 2),
    ),
    # Sold a lot, but on the first day of the week or eight days before it: on no list.
    Case(
        what="bought the products that sold most just outside the week before",
        before=[],
        in_the_week=[(0, E[15]), (0, E[16])],
        buy_again=BEST,
        own_places=0,
        precision=(Fraction(0), Fraction(0)),
    ),
]


def raw_id(article: int) -> str:
    """A product as the raw rows write it: ten digits, with a 0 in front."""
    return f"{article:010d}"


def made_up_rows() -> tuple[list[tuple], list[tuple], list[tuple], dict[str, int]]:
    """The raw rows, and the numbers of the added customers by what they stand for."""
    customers, products, purchases, _ = made_up_world()
    for name, articles in (("crowd", E), ("own", H)):
        for number, article in articles.items():
            products.append(
                made_up_product(
                    raw_id(article),
                    f"Made-up {name} product {number}",
                    "It does not exist.",
                    "Made-up group X",
                    "Made-up index A",
                )
            )

    added: dict[str, int] = {}

    def new_customer(what: str) -> str:
        number = len(customers) + 1
        assert what not in added, "two customers have the same words"
        added[what] = number
        customers.append(
            (made_up_id(number), None, None, "ACTIVE", "NONE", str(20 + number % 50), made_up_id(1))
        )
        return made_up_id(number)

    def piece(day: date, customer_id: str, article: int, turn: int = 0) -> tuple:
        return (day.isoformat(), customer_id, raw_id(article), PRICES[turn % len(PRICES)], "2")

    crowd = new_customer("the crowd")
    for number, pieces in PIECES_IN_THE_WEEK_BEFORE.items():
        for turn in range(pieces):
            # Spread over the seven days before the week, the day before it first.
            day = THE_WEEK - timedelta(days=1 + turn % 7)
            purchases.append(piece(day, crowd, E[number], turn))
    purchases += [piece(THE_WEEK, crowd, E[15])] * PIECES_ON_THE_FIRST_DAY_OF_THE_WEEK
    purchases += [piece(THE_WEEK - timedelta(days=8), crowd, E[16])] * PIECES_EIGHT_DAYS_BEFORE

    for case in CASES:
        customer = new_customer(case.what)
        for days_before, article, pieces in case.before:
            assert days_before >= 1, case.what
            for turn in range(pieces):
                purchases.append(
                    piece(THE_WEEK - timedelta(days=days_before), customer, article, turn)
                )
        for turn, (day_of_the_week, article) in enumerate(case.in_the_week):
            assert 0 <= day_of_the_week <= 6, case.what
            purchases.append(
                piece(THE_WEEK + timedelta(days=day_of_the_week), customer, article, turn)
            )
    return customers, products, purchases, added


def finished_query(work: Path, model: str) -> str:
    """The query of a table, or of a step that is not stored, as dbt sent it to the bench.

    dbt pastes the steps that are not stored into the query of each table that uses them,
    and writes every finished query into a file. So the lists, which no table keeps, can be
    read from the test bench all the same.
    """
    folder = "intermediate" if model.startswith("int_") else "marts"
    file = work / "target" / "compiled" / "retail" / "models" / folder / f"{model}.sql"
    return file.read_text(encoding="utf-8")


def rows_of(database: Path, query: str) -> list[tuple]:
    with duckdb.connect(str(database), read_only=True) as connection:
        return connection.execute(query).fetchall()


Lists = dict[tuple[date, int], list[tuple[int, bool]]]


def buy_again_lists(database: Path, query: str) -> Lists:
    """The lists "Buy again" of the test bench, by week and customer, place 1 first.

    Each place holds the product and whether it is one of the customer's own.
    """
    places: dict[tuple[date, int], dict[int, tuple[int, bool]]] = {}
    rows = rows_of(database, query)
    for customer, week, place, article, own in rows:
        places.setdefault((week, customer), {})[place] = (article, own)
    assert sum(len(found) for found in places.values()) == len(rows), "a place is there twice"
    lists = {}
    for key, found in sorted(places.items()):
        assert sorted(found) == list(range(1, len(found) + 1)), "the places have a gap"
        lists[key] = [found[place] for place in sorted(found)]
    return lists


@pytest.fixture(scope="module")
def world(tmp_path_factory):
    """The test bench after "dbt build" on the made-up world, and the second calculation.

    The rule on small groups is switched off here, so that every figure can be compared.
    What needs the scores of the model is left out: the shared world further down has them.
    """
    customers, products, purchases, added = made_up_rows()
    work = tmp_path_factory.mktemp("lists")
    database = work / "bench.duckdb"
    fill_raw_tables(database, customers, products, purchases)
    statuses = run_dbt("build", database, work, exclude=NEEDS_THE_SCORES)
    rows = [Purchase(row) for row in purchases]
    best_sellers, buyer_weeks = second_calculation(rows)
    return {
        "database": database,
        "work": work,
        "statuses": statuses,
        "purchases": rows,
        "added": added,
        "best_sellers": best_sellers,
        "buyer_weeks": buyer_weeks,
    }


@pytest.fixture
def bench(world):
    with duckdb.connect(str(world["database"]), read_only=True) as connection:
        yield connection


# ----------------------------------------------------------------------------------------
# The second calculation. It reads the raw rows, never a table that dbt built, and it counts
# in days where the SQL of the tables counts in weeks.
# ----------------------------------------------------------------------------------------


def average_precision(places: list[int], bought_products: int) -> Fraction:
    """The measure of the competition for one customer and one list, as a fraction.

    Go down the list. At every place where the product was bought, take the share of hits
    among the places up to there. Add those shares up, and divide by the number of
    different products the customer bought, or by twelve if they bought more.
    """
    shares = sum(
        (Fraction(hit, place) for hit, place in enumerate(sorted(places), start=1)), Fraction(0)
    )
    return shares / min(bought_products, LIST_PLACES)


@dataclass(frozen=True)
class BuyerWeek:
    """A customer who bought in a week of the lists, with both lists and what they found."""

    week: date
    customer: int
    # The different products the customer bought in the seven days of the week.
    bought: frozenset[int]
    # The different products the customer bought in the 364 days before the week, in the
    # order of "Buy again". All of them, also where there are more than twelve.
    own_products: tuple[int, ...]
    # The two lists by their number. Each place holds the product and whether it is on the
    # list because the customer bought it before.
    lists: dict[int, tuple[tuple[int, bool], ...]]

    def hits(self, list_order: int) -> list[tuple[int, int, bool]]:
        """The places of a list whose product was bought: place, product, own or not."""
        return [
            (place, article, own)
            for place, (article, own) in enumerate(self.lists[list_order], start=1)
            if article in self.bought
        ]

    def precision(self, list_order: int) -> Fraction:
        return average_precision([place for place, _, _ in self.hits(list_order)], len(self.bought))

    @property
    def own_products_on_the_list(self) -> int:
        return min(len(self.own_products), LIST_PLACES)


def own_products_before(own: list[Purchase], week: date) -> list[int]:
    """A customer's products of the 364 days before a week, in the order of "Buy again"."""
    last_day: dict[int, date] = {}
    pieces: Counter = Counter()
    for purchase in own:
        if 1 <= (week - purchase.day).days <= 7 * BUY_AGAIN_WEEKS:
            last_day[purchase.article] = max(
                last_day.get(purchase.article, purchase.day), purchase.day
            )
            pieces[purchase.article] += 1
    # The most recent first, then more pieces, then the lower product number.
    return sorted(
        last_day, key=lambda article: (-last_day[article].toordinal(), -pieces[article], article)
    )


def the_buy_again_list(own_products: list[int], best_sellers: list[int]) -> list[tuple[int, bool]]:
    chosen = [(article, True) for article in own_products[:LIST_PLACES]]
    for article in best_sellers:
        if len(chosen) == LIST_PLACES:
            break
        if article not in own_products:
            chosen.append((article, False))
    return chosen


def second_calculation(
    purchases: list[Purchase],
    weeks: list[date] | None = None,
) -> tuple[dict[date, list[tuple[int, int]]], list[BuyerWeek]]:
    """The best-seller list of every week, and every buyer of every week with both lists.

    A best-seller list is a list of products with their pieces of the seven days before.
    The weeks are the 40 weeks of step 4.1, unless other weeks are asked for: step 4.3 makes
    the same two lists for the live weeks (tests/test_judged_lists.py).
    """
    weeks = THE_WEEKS if weeks is None else weeks
    by_day = by(purchases, lambda p: p.day)
    by_customer = by(purchases, lambda p: p.customer)
    best_sellers = {}
    for week in weeks:
        pieces: Counter = Counter()
        for days_before in range(1, 7 * BEST_SELLER_WEEKS + 1):
            for purchase in by_day.get(week - timedelta(days=days_before), []):
                pieces[purchase.article] += 1
        # The most pieces first, then the lower product number.
        in_order = sorted(pieces.items(), key=lambda item: (-item[1], item[0]))
        best_sellers[week] = in_order[:LIST_PLACES]

    buyer_weeks = []
    for week in weeks:
        the_best = [article for article, _ in best_sellers[week]]
        for customer, own in by_customer.items():
            bought = frozenset(p.article for p in own if 0 <= (p.day - week).days <= 6)
            if not bought:
                continue
            own_products = own_products_before(own, week)
            buyer_weeks.append(
                BuyerWeek(
                    week=week,
                    customer=customer,
                    bought=bought,
                    own_products=tuple(own_products),
                    lists={
                        BEST_SELLER_LIST: tuple((article, False) for article in the_best),
                        BUY_AGAIN_LIST: tuple(the_buy_again_list(own_products, the_best)),
                    },
                )
            )
    return best_sellers, buyer_weeks


def expected_best_sellers(best_sellers: dict[date, list[tuple[int, int]]]) -> list[tuple]:
    """The rows of fct_best_sellers: week, place, product, pieces in the week before."""
    return [
        (week, place, article, pieces)
        for week, in_order in sorted(best_sellers.items())
        for place, (article, pieces) in enumerate(in_order, start=1)
    ]


def expected_hits(buyer_weeks: list[BuyerWeek]) -> list[tuple]:
    """The rows of fct_list_hits: week, customer, product, list, place, own or not."""
    return sorted(
        (member.week, member.customer, article, list_order, place, own)
        for member in buyer_weeks
        for list_order in (BEST_SELLER_LIST, BUY_AGAIN_LIST)
        for place, article, own in member.hits(list_order)
    )


def expected_results(buyer_weeks: list[BuyerWeek]) -> list[tuple]:
    """What each list did for each buyer: the rows of the step int_list_results."""
    rows = []
    for member in buyer_weeks:
        for list_order in (BEST_SELLER_LIST, BUY_AGAIN_LIST):
            hits = member.hits(list_order)
            parts = member.precision(list_order) * PRECISION_SCALE**2
            assert parts.denominator == 1, "27,720 times 27,720 makes every value a whole number"
            rows.append(
                (
                    member.customer,
                    member.week,
                    list_order,
                    len(member.bought),
                    len(hits),
                    sum(1 for _, _, own in hits if own),
                    int(parts),
                )
            )
    return sorted(rows)


@dataclass(frozen=True)
class Figures:
    """What one list found for a group of buyers, before the rule on small groups."""

    buyers: int
    with_a_hit: int
    bought: int
    found: int
    # The measure of the competition, added up over the buyers, as a fraction.
    precision: Fraction


def figures(members: list[BuyerWeek], list_order: int) -> Figures:
    return Figures(
        buyers=len(members),
        with_a_hit=sum(1 for member in members if member.hits(list_order)),
        bought=sum(len(member.bought) for member in members),
        found=sum(len(member.hits(list_order)) for member in members),
        precision=sum((member.precision(list_order) for member in members), Fraction(0)),
    )


def may_be_shown(count: int, smallest_group: int) -> bool:
    """A count of customers is shown if it is nobody, or at least the smallest group."""
    return count == 0 or count >= smallest_group


def divided(top: float, bottom: float) -> float | None:
    return top / bottom if bottom else None


def mean_precision(found: Figures) -> float | None:
    """The measure of the competition: the mean over the buyers, as a decimal number."""
    return float(found.precision / found.buyers) if found.buyers else None


def expected_weekly(buyer_weeks: list[BuyerWeek], smallest_group: int) -> list[dict]:
    in_weeks = by(buyer_weeks, lambda member: member.week)
    expected = []
    for week in THE_WEEKS:
        for list_order, name in enumerate(LISTS, start=1):
            found = figures(in_weeks.get(week, []), list_order)
            buyers_shown = may_be_shown(found.buyers, smallest_group)
            hits_shown = buyers_shown and may_be_shown(found.with_a_hit, smallest_group)
            expected.append(
                {
                    "week_start": week,
                    "last_day": week + timedelta(days=6),
                    "list_order": list_order,
                    "list_name": name,
                    "buying_customers": found.buyers if buyers_shown else None,
                    "customers_with_a_hit": found.with_a_hit if hits_shown else None,
                    "share_of_customers_with_a_hit": (
                        divided(found.with_a_hit, found.buyers) if hits_shown else None
                    ),
                    "bought_products": found.bought if buyers_shown else None,
                    "bought_products_on_the_list": found.found if hits_shown else None,
                    "share_of_bought_products_on_the_list": (
                        divided(found.found, found.bought) if hits_shown else None
                    ),
                    "map_at_12": mean_precision(found) if hits_shown else None,
                }
            )
    return expected


def expected_overall(buyer_weeks: list[BuyerWeek], smallest_group: int) -> list[dict]:
    in_weeks = by(buyer_weeks, lambda member: member.week)
    both = {
        list_order: figures(buyer_weeks, list_order)
        for list_order in (BEST_SELLER_LIST, BUY_AGAIN_LIST)
    }
    # In how many weeks a list found more buyers than the other one.
    weeks_ahead: Counter = Counter()
    for members in in_weeks.values():
        best = figures(members, BEST_SELLER_LIST).with_a_hit
        again = figures(members, BUY_AGAIN_LIST).with_a_hit
        if best > again:
            weeks_ahead[BEST_SELLER_LIST] += 1
        if again > best:
            weeks_ahead[BUY_AGAIN_LIST] += 1
    # The list to beat: more customer-weeks with a hit, and the best-sellers if level.
    to_beat = (
        BUY_AGAIN_LIST
        if both[BUY_AGAIN_LIST].with_a_hit > both[BEST_SELLER_LIST].with_a_hit
        else BEST_SELLER_LIST
    )
    expected = []
    for list_order, name in enumerate(LISTS, start=1):
        found = both[list_order]
        buyers_shown = may_be_shown(found.buyers, smallest_group)
        hits_shown = buyers_shown and may_be_shown(found.with_a_hit, smallest_group)
        expected.append(
            {
                "list_order": list_order,
                "list_name": name,
                "weeks": len(THE_WEEKS),
                "customer_weeks": found.buyers if buyers_shown else None,
                "customer_weeks_with_a_hit": found.with_a_hit if hits_shown else None,
                "share_of_customer_weeks_with_a_hit": (
                    divided(found.with_a_hit, found.buyers) if hits_shown else None
                ),
                "bought_products": found.bought if buyers_shown else None,
                "bought_products_on_the_list": found.found if hits_shown else None,
                "share_of_bought_products_on_the_list": (
                    divided(found.found, found.bought) if hits_shown else None
                ),
                "map_at_12": mean_precision(found) if hits_shown else None,
                "weeks_ahead": weeks_ahead[list_order],
                "is_the_list_to_beat": list_order == to_beat,
            }
        )
    return expected


def expected_by_own_products(buyer_weeks: list[BuyerWeek], smallest_group: int) -> list[dict]:
    by_number = by(buyer_weeks, lambda member: member.own_products_on_the_list)
    expected = []
    for list_order, name in enumerate(LISTS, start=1):
        for number in range(LIST_PLACES + 1):
            found = figures(by_number.get(number, []), list_order)
            buyers_shown = may_be_shown(found.buyers, smallest_group)
            hits_shown = buyers_shown and may_be_shown(found.with_a_hit, smallest_group)
            expected.append(
                {
                    "list_order": list_order,
                    "list_name": name,
                    "own_products_on_the_list": number,
                    "customer_weeks": found.buyers if buyers_shown else None,
                    "share_of_customer_weeks": (
                        divided(found.buyers, len(buyer_weeks)) if buyers_shown else None
                    ),
                    "customer_weeks_with_a_hit": found.with_a_hit if hits_shown else None,
                    "share_of_customer_weeks_with_a_hit": (
                        divided(found.with_a_hit, found.buyers) if hits_shown else None
                    ),
                    "bought_products": found.bought if buyers_shown else None,
                    "bought_products_on_the_list": found.found if hits_shown else None,
                    "share_of_bought_products_on_the_list": (
                        divided(found.found, found.bought) if hits_shown else None
                    ),
                    "map_at_12": mean_precision(found) if hits_shown else None,
                }
            )
    return expected


def expected_by_place(buyer_weeks: list[BuyerWeek], smallest_group: int) -> list[dict]:
    everybody = len(buyer_weeks)
    expected = []
    for list_order, name in enumerate(LISTS, start=1):
        hits = [hit for member in buyer_weeks for hit in member.hits(list_order)]
        for place in range(1, LIST_PLACES + 1):
            bought_it = sum(1 for at, _, _ in hits if at == place)
            bought_an_own_product = sum(1 for at, _, own in hits if at == place and own)
            # The place holds an own product on every list with at least that many of them.
            with_an_own_product = sum(
                1 for member in buyer_weeks if member.own_products_on_the_list >= place
            )
            asks_for_own_products = list_order == BUY_AGAIN_LIST
            hits_shown = may_be_shown(everybody, smallest_group) and may_be_shown(
                bought_it, smallest_group
            )
            own_shown = asks_for_own_products and may_be_shown(with_an_own_product, smallest_group)
            own_hits_shown = own_shown and may_be_shown(bought_an_own_product, smallest_group)
            expected.append(
                {
                    "list_order": list_order,
                    "list_name": name,
                    "place": place,
                    "customer_weeks": (
                        everybody if may_be_shown(everybody, smallest_group) else None
                    ),
                    "customer_weeks_that_bought_it": bought_it if hits_shown else None,
                    "share_that_bought_it": divided(bought_it, everybody) if hits_shown else None,
                    "customer_weeks_with_an_own_product": (
                        with_an_own_product if own_shown else None
                    ),
                    "customer_weeks_that_bought_an_own_product": (
                        bought_an_own_product if own_hits_shown else None
                    ),
                    "share_of_own_products_bought": (
                        divided(bought_an_own_product, with_an_own_product)
                        if own_hits_shown
                        else None
                    ),
                }
            )
    return expected


EXPECTED = {
    "simple_lists": expected_overall,
    "simple_lists_weekly": expected_weekly,
    "simple_lists_by_own_products": expected_by_own_products,
    "simple_lists_by_place": expected_by_place,
}


# ----------------------------------------------------------------------------------------
# The settings, the weeks and the names
# ----------------------------------------------------------------------------------------


def test_the_settings_are_those_of_dbt():
    project = yaml.safe_load((DBT_PROJECT / "dbt_project.yml").read_text(encoding="utf-8"))
    settings = project["vars"]
    assert settings["list_places"] == LIST_PLACES == 12
    assert settings["best_seller_weeks"] == BEST_SELLER_WEEKS == 1
    assert settings["buy_again_weeks"] == BUY_AGAIN_WEEKS == 52
    # The smallest number that 1 to 12 all divide. With it the measure of the competition
    # can be counted in whole numbers.
    assert settings["precision_scale"] == PRECISION_SCALE == math.lcm(*range(1, LIST_PLACES + 1))
    assert PRECISION_SCALE == 27_720
    # The lists are tried on the weeks of year 2 that are not live weeks.
    assert 52 - settings["live_weeks"] == LIST_WEEKS == 40
    # "Ahead in 10 weeks of 12" of steps 2.2 and 2.3, as a share of the 40 weeks: 33.3
    # weeks, so it takes 34.
    assert math.ceil(Fraction(10, 12) * LIST_WEEKS) == WEEKS_TO_BE_AHEAD == 34
    assert set(RULES) == set(LISTS) == {BEST_SELLERS, BUY_AGAIN}


def test_the_weeks_of_the_lists_are_the_40_weeks_before_the_live_weeks(bench):
    assert (THE_WEEKS[0], THE_WEEKS[-1]) == (date(2019, 9, 25), date(2020, 6, 24))
    assert THE_WEEKS[-1] + timedelta(days=6) == date(2020, 6, 30)
    assert FIRST_LIVE_DAY == date(2020, 7, 1)
    # Every week starts on a Wednesday. Monday is 0.
    assert {week.weekday() for week in THE_WEEKS} == {2}
    assert THE_WEEK in THE_WEEKS
    in_the_table = bench.execute(
        "select distinct week_start from reporting.simple_lists_weekly order by 1"
    ).fetchall()
    assert [week for (week,) in in_the_table] == THE_WEEKS
    # They are the weeks of stage 2 that are not live weeks: the weeks for which
    # target_weekly says who bought.
    assert bench.execute(
        "select week_start from reporting.target_weekly "
        "where scored_customers_who_bought is not null order by 1"
    ).fetchall() == [(week,) for week in THE_WEEKS]
    for table in ("fct_best_sellers", "fct_list_hits"):
        found = bench.execute(f"select min(week_start), max(week_start) from marts.{table}")
        assert found.fetchone() == (THE_WEEKS[0], THE_WEEKS[-1])


def test_the_names_of_the_lists_are_the_ones_of_the_sql(bench):
    assert LISTS == (BEST_SELLERS, BUY_AGAIN)
    for table in SIMPLE_LISTS.tables:
        assert bench.execute(
            f"select distinct list_order, list_name from reporting.{table.name} order by 1"
        ).fetchall() == list(enumerate(LISTS, start=1))
    assert bench.execute(
        "select distinct list_order from marts.fct_list_hits order by 1"
    ).fetchall() == [(BEST_SELLER_LIST,), (BUY_AGAIN_LIST,)]


# ----------------------------------------------------------------------------------------
# The rules, on the customers at the limits
# ----------------------------------------------------------------------------------------


def test_everything_builds_and_every_check_passes(world):
    statuses = world["statuses"]
    assert {name for name, status in statuses.items() if status not in ("success", "pass")} == set()
    for table in ("fct_best_sellers", "fct_list_hits", *(t.name for t in SIMPLE_LISTS.tables)):
        assert statuses[table] == "success"
    for check in (
        "best_sellers_follow_their_rule",
        "list_hits_follow_the_lists",
        "simple_lists_weekly_adds_up",
        "simple_lists_tables_fit_together",
        "simple_lists_by_place_fit_the_hits",
    ):
        assert statuses[check] == "pass"


def test_the_best_seller_list_of_the_week_is_the_one_written_here(bench):
    found = bench.execute(
        "select place, article_id, pieces_in_the_week_before from marts.fct_best_sellers "
        "where week_start = ? order by place",
        [THE_WEEK],
    ).fetchall()
    assert found == [
        (place, E[place], PIECES_IN_THE_WEEK_BEFORE[place]) for place in range(1, LIST_PLACES + 1)
    ]
    assert [article for _, article, _ in found] == BEST
    # Two products inside the list are level, and so are three around its last place. The
    # lower product number comes first, and the third of the three is not on the list.
    assert PIECES_IN_THE_WEEK_BEFORE[5] == PIECES_IN_THE_WEEK_BEFORE[6]
    assert (
        PIECES_IN_THE_WEEK_BEFORE[11]
        == PIECES_IN_THE_WEEK_BEFORE[12]
        == PIECES_IN_THE_WEEK_BEFORE[13]
    )
    assert E[13] not in BEST
    # The products that sold most of all are not on it: one sold on the first day of the
    # week, the other eight days before it.
    assert (
        PIECES_ON_THE_FIRST_DAY_OF_THE_WEEK
        > PIECES_EIGHT_DAYS_BEFORE
        > max(PIECES_IN_THE_WEEK_BEFORE.values())
    )
    assert E[15] not in BEST and E[16] not in BEST
    # One week later the first of them leads the list, and one week earlier the second did.
    leads_the_list = {THE_WEEK + timedelta(weeks=1): E[15], THE_WEEK - timedelta(weeks=1): E[16]}
    for week, article in leads_the_list.items():
        assert bench.execute(
            "select article_id from marts.fct_best_sellers where week_start = ? and place = 1",
            [week],
        ).fetchone() == (article,)


def test_every_made_up_customer_at_a_limit_gets_the_list_written_next_to_them(world):
    lists = buy_again_lists(world["database"], finished_query(world["work"], "int_buy_again_lists"))
    for case in CASES:
        assert len(case.buy_again) == len(set(case.buy_again)) == LIST_PLACES, case.what
        expected = [
            (article, place <= case.own_places)
            for place, article in enumerate(case.buy_again, start=1)
        ]
        assert lists[THE_WEEK, world["added"][case.what]] == expected, case.what
    # The cases reach every number of own products that matters: none, one, some, one less
    # than the list has places, exactly as many, and more.
    assert {case.own_places for case in CASES} >= {0, 1, 2, 3, 5, 11, 12}
    assert any(len(case.before) > LIST_PLACES for case in CASES)


def test_every_made_up_customer_at_a_limit_has_the_hits_that_follow_from_their_list(world, bench):
    for case in CASES:
        customer = world["added"][case.what]
        bought = {article for _, article in case.in_the_week}
        expected = [
            (BEST_SELLER_LIST, place, article, False)
            for place, article in enumerate(BEST, start=1)
            if article in bought
        ] + [
            (BUY_AGAIN_LIST, place, article, place <= case.own_places)
            for place, article in enumerate(case.buy_again, start=1)
            if article in bought
        ]
        found = bench.execute(
            "select list_order, place, article_id, from_own_purchases from marts.fct_list_hits "
            "where customer_key = ? and week_start = ? order by list_order, place",
            [customer, THE_WEEK],
        ).fetchall()
        assert found == expected, case.what


def test_every_made_up_customer_at_a_limit_has_the_measure_written_next_to_them(world):
    results = {
        (week, customer, list_order): (bought, parts)
        for customer, week, list_order, bought, _, _, parts in rows_of(
            world["database"], finished_query(world["work"], "int_list_results")
        )
    }
    for case in CASES:
        customer = world["added"][case.what]
        bought = len({article for _, article in case.in_the_week})
        the_two_lists = (BEST_SELLER_LIST, BUY_AGAIN_LIST)
        for list_order, precision in zip(the_two_lists, case.precision, strict=True):
            assert 0 <= precision <= 1, case.what
            found_bought, parts = results[THE_WEEK, customer, list_order]
            assert found_bought == bought, case.what
            # The SQL stores the fraction as so many parts of 27,720 times 27,720.
            assert Fraction(parts, PRECISION_SCALE**2) == precision, case.what
    # The cases have a customer who bought more than twelve different products, a list
    # with a hit at its last place, and a list with two hits that are not next to each other.
    assert any(len({article for _, article in case.in_the_week}) > LIST_PLACES for case in CASES)
    assert Fraction(1, 12) / 2 in {precision for case in CASES for precision in case.precision}
    assert (Fraction(1, 1) + Fraction(2, 3)) / 2 == Fraction(5, 6)


def test_the_made_up_world_is_rich_enough(world):
    """Every case the SQL has to handle occurs in the made-up rows, on both sides of a limit."""
    best_sellers, buyer_weeks = world["best_sellers"], world["buyer_weeks"]
    # Every week of the lists has buyers.
    assert {member.week for member in buyer_weeks} == set(THE_WEEKS)
    # A best-seller list is full in some weeks and shorter in others: in this small world
    # fewer than twelve products are sold in most weeks.
    lengths = {len(in_order) for in_order in best_sellers.values()}
    assert LIST_PLACES in lengths and min(lengths) < LIST_PLACES
    # The products of the world of chance sold far fewer pieces in the week before than the
    # last product on the list, so the list written at the top of this file is the list.
    others = Counter(
        p.article
        for p in world["purchases"]
        if 1 <= (THE_WEEK - p.day).days <= 7 and p.article not in E.values()
    )
    assert max(others.values()) < PIECES_IN_THE_WEEK_BEFORE[14] < PIECES_IN_THE_WEEK_BEFORE[12]

    # Buyers with no own product on their list, with one, with one less than the list has
    # places, and with a full list. And a number that no buyer has: its row counts nobody.
    numbers = {member.own_products_on_the_list for member in buyer_weeks}
    assert {0, 1, 2, 3, 5, LIST_PLACES - 1, LIST_PLACES} <= numbers
    assert numbers < set(range(LIST_PLACES + 1))
    assert any(len(member.own_products) > LIST_PLACES for member in buyer_weeks)
    assert any(len(member.own_products) == LIST_PLACES for member in buyer_weeks)
    # A list "Buy again" that is shorter than twelve, one that is filled with best-sellers,
    # and one where a best-seller is left out because it is an own product already.
    again = [member.lists[BUY_AGAIN_LIST] for member in buyer_weeks]
    assert any(len(chosen) < LIST_PLACES for chosen in again)
    assert any(len(chosen) == LIST_PLACES and not chosen[-1][1] for chosen in again)
    assert any(
        set(member.own_products) & {article for article, _ in member.lists[BEST_SELLER_LIST]}
        and not member.lists[BUY_AGAIN_LIST][-1][1]
        for member in buyer_weeks
    )
    # Hits of both kinds on "Buy again", and at the first and the last place of each list.
    for list_order in (BEST_SELLER_LIST, BUY_AGAIN_LIST):
        places = {place for member in buyer_weeks for place, _, _ in member.hits(list_order)}
        assert {1, LIST_PLACES} <= places
    kinds = {own for member in buyer_weeks for _, _, own in member.hits(BUY_AGAIN_LIST)}
    assert kinds == {True, False}
    # Buyers without a hit, with one hit and with several, and a buyer of more than twelve
    # different products.
    hits = {len(member.hits(BUY_AGAIN_LIST)) for member in buyer_weeks}
    assert {0, 1, 2} <= hits
    assert any(len(member.bought) > LIST_PLACES for member in buyer_weeks)
    # The two lists do not find the same buyers: each has a buyer that only it finds.
    only = {
        (bool(member.hits(BEST_SELLER_LIST)), bool(member.hits(BUY_AGAIN_LIST)))
        for member in buyer_weeks
    }
    assert only == {(False, False), (True, False), (False, True), (True, True)}


# ----------------------------------------------------------------------------------------
# The second calculation, compared
# ----------------------------------------------------------------------------------------


def test_the_best_seller_lists_equal_the_second_calculation(world, bench):
    found = bench.execute(
        "select week_start, place, article_id, pieces_in_the_week_before "
        "from marts.fct_best_sellers order by week_start, place"
    ).fetchall()
    assert found == expected_best_sellers(world["best_sellers"])


def test_the_buy_again_lists_equal_the_second_calculation(world):
    """Every list of every buyer of every week, though no table keeps the lists."""
    found = buy_again_lists(world["database"], finished_query(world["work"], "int_buy_again_lists"))
    expected = {
        (member.week, member.customer): list(member.lists[BUY_AGAIN_LIST])
        for member in world["buyer_weeks"]
        # A buyer whose list is empty has no row: in a week before which nothing was sold.
        if member.lists[BUY_AGAIN_LIST]
    }
    assert found == expected
    assert len(found) > 500


def test_the_hits_equal_the_second_calculation(world, bench):
    found = bench.execute(
        "select week_start, customer_key, article_id, list_order, place, from_own_purchases "
        "from marts.fct_list_hits order by all"
    ).fetchall()
    assert found == expected_hits(world["buyer_weeks"])


def test_what_each_list_did_for_each_buyer_equals_the_second_calculation(world):
    found = rows_of(world["database"], finished_query(world["work"], "int_list_results"))
    assert sorted(found) == expected_results(world["buyer_weeks"])


@pytest.mark.parametrize("table", SIMPLE_LISTS.tables, ids=lambda table: table.name)
def test_a_result_table_equals_the_second_calculation(world, bench, table):
    expected = EXPECTED[table.name](world["buyer_weeks"], 1)
    assert_same(built_table(bench, table.name, ", ".join(table.keys)), expected)


def test_the_result_tables_have_the_rows_their_files_promise(world):
    buyer_weeks = world["buyer_weeks"]
    assert len(expected_overall(buyer_weeks, 1)) == len(LISTS) == 2
    assert len(expected_weekly(buyer_weeks, 1)) == LIST_WEEKS * len(LISTS) == 80
    assert len(expected_by_own_products(buyer_weeks, 1)) == len(LISTS) * (LIST_PLACES + 1) == 26
    assert len(expected_by_place(buyer_weeks, 1)) == len(LISTS) * LIST_PLACES == 24
    # The weeks add up to the whole, and so do the numbers of own products.
    overall = {row["list_order"]: row for row in expected_overall(buyer_weeks, 1)}
    for list_order in (BEST_SELLER_LIST, BUY_AGAIN_LIST):
        for rows in (expected_weekly(buyer_weeks, 1), expected_by_own_products(buyer_weeks, 1)):
            of_the_list = [row for row in rows if row["list_order"] == list_order]
            buyers = "buying_customers" if "buying_customers" in rows[0] else "customer_weeks"
            assert sum(row[buyers] for row in of_the_list) == overall[list_order]["customer_weeks"]
            assert (
                sum(row["bought_products_on_the_list"] for row in of_the_list)
                == overall[list_order]["bought_products_on_the_list"]
            )
        # Every hit stands at exactly one place.
        assert (
            sum(
                row["customer_weeks_that_bought_it"]
                for row in expected_by_place(buyer_weeks, 1)
                if row["list_order"] == list_order
            )
            == overall[list_order]["bought_products_on_the_list"]
        )
    # A buyer without an own product gets the best-sellers from both lists, so the two
    # rows for such buyers hold the same figures.
    without = [
        {name: value for name, value in row.items() if name not in ("list_order", "list_name")}
        for row in expected_by_own_products(buyer_weeks, 1)
        if row["own_products_on_the_list"] == 0
    ]
    assert without[0] == without[1] and without[0]["customer_weeks_with_a_hit"] > 0
    # In this world "Buy again" finds more buyers, so it is the list to beat. In the shared
    # world further down the two lists are level, and there it is the best-seller list.
    assert overall[BUY_AGAIN_LIST]["is_the_list_to_beat"]
    assert not overall[BEST_SELLER_LIST]["is_the_list_to_beat"]


# The smallest group of the real tables, and one that no count of this made-up world reaches.
NO_COUNT_IS_THAT_LARGE = 1_000


@pytest.mark.parametrize("smallest_group", [SMALLEST_GROUP, NO_COUNT_IS_THAT_LARGE])
def test_the_four_tables_equal_the_second_calculation_with_small_groups_left_empty(
    world, tmp_path, smallest_group
):
    """Build the four result tables once more, with the rule on small groups switched on.

    With ten, the smallest group of the real tables, three of the four tables have counts
    on both sides of the rule in this world. The fourth adds up all weeks, and its counts
    are in the hundreds. So the tables are also built with a smallest group of a thousand,
    which no count of this world reaches: then every count but a zero is left empty.
    """
    database = world["database"]
    # The query names the database by the name of its file, so the copy keeps that name.
    copy = tmp_path / "rule" / database.name
    copy.parent.mkdir()
    shutil.copy(database, copy)
    names = [table.name for table in SIMPLE_LISTS.tables]
    # Two checks of step 4.2 compare these tables with the tables of the ranked list. This
    # world has no ranked list, so they are left out here: tests/test_ranked_lists.py builds
    # the tables of both steps with the rule switched on.
    statuses = run_dbt(
        "build", copy, tmp_path, smallest_group, select=" ".join(names), exclude=NEEDS_THE_SCORES
    )
    assert {name for name, status in statuses.items() if status not in ("success", "pass")} == set()
    # The four tables were built again, and their checks ran with the same smallest group.
    for name in names:
        assert statuses[name] == "success"
    for check in (
        "simple_lists_weekly_adds_up",
        "simple_lists_tables_fit_together",
        "simple_lists_by_place_fit_the_hits",
    ):
        assert statuses[check] == "pass"

    buyer_weeks = world["buyer_weeks"]
    with duckdb.connect(str(copy), read_only=True) as connection:
        for table in SIMPLE_LISTS.tables:
            expected = EXPECTED[table.name](buyer_weeks, smallest_group)
            assert_same(built_table(connection, table.name, ", ".join(table.keys)), expected)
            # The rules for a public log find no count of 1 to 9 customers in the table.
            answer = connection.execute(f"select * from reporting.{table.name}")
            columns = [column[0] for column in answer.description]
            check_table(table, columns, answer.fetchall(), smallest_group)

    for table in SIMPLE_LISTS.tables:
        rows = EXPECTED[table.name](buyer_weeks, smallest_group)
        without_the_rule = EXPECTED[table.name](buyer_weeks, 1)
        counts = [
            (row[column], plain[column])
            for row, plain in zip(rows, without_the_rule, strict=True)
            for column in row
            if "customer" in column and isinstance(plain[column], int)
        ]
        # A count between 1 and the smallest group is always left empty. A count of nobody
        # is shown, unless it rests on a count that is left empty itself.
        for shown, counted in counts:
            assert shown in (None, counted)
            if 0 < counted < smallest_group:
                assert shown is None, table.name
        if smallest_group == SMALLEST_GROUP and table.name in (
            "simple_lists_by_own_products",
            "simple_lists_by_place",
        ):
            assert any(shown == 0 for shown, _ in counts), table.name
        left_empty = any(shown is None for shown, _ in counts)
        is_shown = any(shown is not None and shown >= smallest_group for shown, _ in counts)
        if smallest_group == NO_COUNT_IS_THAT_LARGE:
            assert left_empty and not is_shown, table.name
        elif table.name == "simple_lists":
            assert is_shown and not left_empty
        else:
            # Both sides of the rule: a count that is left empty, and a count that is shown.
            assert left_empty and is_shown, table.name

    # What rests on a count that is left empty is left empty too. What does not is kept:
    # the number of weeks, the weeks in which a list was ahead, and the list to beat.
    if smallest_group == NO_COUNT_IS_THAT_LARGE:
        for row in expected_overall(buyer_weeks, smallest_group):
            assert {name for name, value in row.items() if value is not None} == {
                "list_order",
                "list_name",
                "weeks",
                "weeks_ahead",
                "is_the_list_to_beat",
            }


# ----------------------------------------------------------------------------------------
# The same on the world that all test files share. It was built with the rule on small
# groups switched on, as for the real tables.
# ----------------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def shared(built_world):
    database, statuses, purchases, _ = built_world
    _, buyer_weeks = second_calculation([Purchase(row) for row in purchases])
    return {"database": database, "statuses": statuses, "buyer_weeks": buyer_weeks}


@pytest.fixture
def shared_bench(shared):
    with duckdb.connect(str(shared["database"]), read_only=True) as connection:
        yield connection


def test_the_five_checks_pass_on_the_shared_world(shared):
    for check in (
        "best_sellers_follow_their_rule",
        "list_hits_follow_the_lists",
        "simple_lists_weekly_adds_up",
        "simple_lists_tables_fit_together",
        "simple_lists_by_place_fit_the_hits",
    ):
        assert shared["statuses"][check] == "pass"
    for table in ("fct_best_sellers", "fct_list_hits", *(t.name for t in SIMPLE_LISTS.tables)):
        assert shared["statuses"][table] == "success"


def test_the_four_tables_equal_the_second_calculation_on_the_shared_world(shared, shared_bench):
    for table in SIMPLE_LISTS.tables:
        expected = EXPECTED[table.name](shared["buyer_weeks"], SMALLEST_GROUP)
        assert_same(built_table(shared_bench, table.name, ", ".join(table.keys)), expected)
    # In this world only five products are on sale in the weeks of the lists, so nearly
    # every buyer has a hit, and no count of the four tables lies between 1 and 9. The rule
    # on small groups leaves nothing empty here: the test above builds the tables of the
    # other world with the rule switched on, where it does.
    for table in SIMPLE_LISTS.tables:
        assert EXPECTED[table.name](shared["buyer_weeks"], SMALLEST_GROUP) == EXPECTED[table.name](
            shared["buyer_weeks"], 1
        )
    # The two lists are level here, so the rule names the simpler one as the list to beat.
    overall = expected_overall(shared["buyer_weeks"], SMALLEST_GROUP)
    assert overall[0]["customer_weeks_with_a_hit"] == overall[1]["customer_weeks_with_a_hit"]
    assert overall[0]["is_the_list_to_beat"] and not overall[1]["is_the_list_to_beat"]


def test_the_four_tables_may_be_printed_as_they_are(shared_bench):
    """The rules for a public log find no count of 1 to 9 customers in the four tables."""
    for table in SIMPLE_LISTS.tables:
        answer = shared_bench.execute(f"select * from reporting.{table.name}")
        names = [column[0] for column in answer.description]
        check_table(table, names, answer.fetchall(), SMALLEST_GROUP)


# ----------------------------------------------------------------------------------------
# The first day of a week is a cut-off date
# ----------------------------------------------------------------------------------------

# A product of the made-up world that nobody ever buys.
NEVER_SOLD = int(next(article for article, _, _, first in PRODUCTS if first is None))

BEST_SELLERS_UP_TO = (
    "select week_start, place, article_id, pieces_in_the_week_before "
    "from marts.fct_best_sellers where week_start <= ? order by 1, 2"
)
HITS_BEFORE = (
    "select week_start, customer_key, article_id, list_order, place, from_own_purchases "
    "from marts.fct_list_hits where week_start < ? order by all"
)
WEEKLY_BEFORE = "select * from reporting.simple_lists_weekly where week_start < ? order by 1, 3"
THE_STORED_TABLES = "fct_best_sellers fct_list_hits"
THE_SIX_TABLES = THE_STORED_TABLES + " " + " ".join(table.name for table in SIMPLE_LISTS.tables)


def rows_with(database: Path, query: str, day: date) -> list[tuple]:
    with duckdb.connect(str(database), read_only=True) as connection:
        return connection.execute(query, [day]).fetchall()


def with_other_purchases_from(database: Path, copy: Path, day: date) -> Path:
    """A copy of the test bench in which, from a day on, every customer buys something else.

    Who buys on which day stays as it is, so every week has the buyers it had. But every
    piece bought from that day on is now a piece of one product that nobody ever bought.
    """
    copy.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(database, copy)
    with duckdb.connect(str(copy)) as connection:
        connection.execute(
            "update marts.fct_purchases set article_id = ? where purchase_date >= ?",
            [NEVER_SOLD, day],
        )
    return copy


def lists_up_to(lists: Lists, day: date) -> Lists:
    return {key: chosen for key, chosen in lists.items() if key[0] <= day}


def test_no_list_changes_when_what_is_bought_from_the_first_day_of_its_week_on_changes(
    world, tmp_path
):
    """Change every purchase from the first day of a week on, and make the lists again.

    Every list of that week and of the weeks before it has to stay as it was: the
    best-seller lists and the lists "Buy again" of all buyers. If a list had used a purchase
    from the first day of its week or later, it would now be another one.
    """
    database, work = world["database"], world["work"]
    # The query names the database by the name of its file, so the copy keeps that name.
    changed = with_other_purchases_from(database, tmp_path / "changed" / database.name, THE_WEEK)
    statuses = run_dbt("run", changed, tmp_path, select=THE_SIX_TABLES)
    for table in THE_SIX_TABLES.split():
        assert statuses[table] == "success"

    assert rows_with(changed, BEST_SELLERS_UP_TO, THE_WEEK) == rows_with(
        database, BEST_SELLERS_UP_TO, THE_WEEK
    )
    query = finished_query(work, "int_buy_again_lists")
    before, after = buy_again_lists(database, query), buy_again_lists(changed, query)
    assert lists_up_to(after, THE_WEEK) == lists_up_to(before, THE_WEEK)
    assert len(lists_up_to(before, THE_WEEK)) > 100
    # What a list found in the weeks before that week stays the same too.
    assert rows_with(changed, HITS_BEFORE, THE_WEEK) == rows_with(database, HITS_BEFORE, THE_WEEK)
    assert rows_with(changed, WEEKLY_BEFORE, THE_WEEK) == rows_with(
        database, WEEKLY_BEFORE, THE_WEEK
    )

    # The other way round, so that the change is seen where it should be. The lists of the
    # week after are made from what was bought in the changed week: the one product that
    # everybody bought leads the best-seller list, and the lists "Buy again" differ.
    next_week = THE_WEEK + timedelta(weeks=1)
    first_place = "select article_id from marts.fct_best_sellers where week_start = ? and place = 1"
    assert rows_with(changed, first_place, next_week) == [(NEVER_SOLD,)]
    assert rows_with(database, first_place, next_week) == [(E[15],)]
    assert any(after[key] != chosen for key, chosen in before.items() if key[0] == next_week)
    # And in the changed week itself nobody bought what stood on a list.
    hits_in_the_week = "select count(*) from marts.fct_list_hits where week_start = ?"
    assert rows_with(database, hits_in_the_week, THE_WEEK)[0][0] > 10
    assert rows_with(changed, hits_in_the_week, THE_WEEK) == [(0,)]


def test_nothing_of_the_step_changes_when_the_purchases_of_the_live_weeks_are_removed(
    world, tmp_path
):
    """Step 4.1 tries the lists on the weeks before the live weeks, and reads nothing later.

    Remove every purchase from the first day of the first live week on, and build the two
    stored tables and the four result tables again. Each has to hold the rows it held.
    """
    database = world["database"]
    cut = tmp_path / "cut" / database.name
    cut.parent.mkdir()
    shutil.copy(database, cut)
    with duckdb.connect(str(cut)) as connection:
        connection.execute(
            "delete from marts.fct_purchases where purchase_date >= ?", [FIRST_LIVE_DAY]
        )
        connection.execute(
            "delete from marts.fct_customer_week where week_start >= ?", [FIRST_LIVE_DAY]
        )
    statuses = run_dbt("run", cut, tmp_path, select=THE_SIX_TABLES)
    for table in THE_SIX_TABLES.split():
        assert statuses[table] == "success"
    for table in THE_STORED_TABLES.split():
        everything = f"select * from marts.{table} order by all"
        assert rows_of(cut, everything) == rows_of(database, everything)
        assert len(rows_of(database, everything)) > 100
    for table in SIMPLE_LISTS.tables:
        everything = f"select * from reporting.{table.name} order by {', '.join(table.keys)}"
        assert rows_of(cut, everything) == rows_of(database, everything)
    # The purchases of the live weeks were there, and they are gone in the copy.
    live = "select count(*) from marts.fct_purchases where purchase_date >= ?"
    assert rows_with(database, live, FIRST_LIVE_DAY)[0][0] > 100
    assert rows_with(cut, live, FIRST_LIVE_DAY) == [(0,)]


# Two ways in which the SQL of the lists could look ahead. Each is one changed line: a
# "before the week" that becomes "before the week, or in it".
LOOKS_AHEAD = {
    # The best-sellers of a week count the pieces sold in that week itself.
    "the best-sellers count the week of the list": (
        "fct_best_sellers",
        "        on sold_in_a_week.week_start < list_weeks.week_start\n",
        "        on sold_in_a_week.week_start <= list_weeks.week_start\n",
        "best_sellers_follow_their_rule",
    ),
    # What a customer buys in the week counts as bought before it.
    "the own products of a customer include what they buy in the week": (
        "fct_list_hits",
        "        and earlier.week_start < buyers.week_start\n",
        "        and earlier.week_start <= buyers.week_start\n",
        "list_hits_follow_the_lists",
    ),
}


@pytest.mark.parametrize("how", LOOKS_AHEAD)
def test_a_list_that_looks_ahead_is_noticed(world, tmp_path, how):
    """Change the SQL of the lists so that it looks ahead, and every guard has to fail."""
    database, work = world["database"], world["work"]
    table, right, wrong, check = LOOKS_AHEAD[how]
    # The query of the table as dbt sent it to the test bench, and the same for the lists
    # "Buy again", which no table keeps.
    query = finished_query(work, table)
    lists_query = finished_query(work, "int_buy_again_lists")
    assert query.count(right) == 1

    def build_the_faulty_table(where: Path) -> None:
        with duckdb.connect(str(where)) as connection:
            connection.execute(
                f"create or replace table marts.{table} as " + query.replace(right, wrong)
            )

    def lists_of_the_week(where: Path) -> tuple[list[tuple], Lists]:
        """Both kinds of list for the week, as the faulty SQL makes them."""
        best = rows_with(where, BEST_SELLERS_UP_TO.replace("<=", "="), THE_WEEK)
        again = buy_again_lists(where, lists_query.replace(right, wrong))
        return best, {key: chosen for key, chosen in again.items() if key[0] == THE_WEEK}

    # The query names the database by the name of its file, so each copy keeps that name.
    faulty = tmp_path / "faulty" / database.name
    faulty.parent.mkdir()
    shutil.copy(database, faulty)
    build_the_faulty_table(faulty)
    everything = f"select * from marts.{table} order by all"
    assert rows_of(faulty, everything) != rows_of(database, everything)

    # The second calculation in Python does not agree with the faulty table.
    if table == "fct_best_sellers":
        expected = expected_best_sellers(world["best_sellers"])
    else:
        expected = expected_hits(world["buyer_weeks"])
    assert sorted(rows_of(database, everything)) == sorted(expected)
    assert sorted(rows_of(faulty, everything)) != sorted(expected)

    # The test on made-up rows: when what is bought from the first day of the week on
    # changes, a list of that week changes with it.
    changed = with_other_purchases_from(faulty, tmp_path / "changed" / database.name, THE_WEEK)
    build_the_faulty_table(changed)
    assert lists_of_the_week(changed) != lists_of_the_week(faulty)

    # The check in dbt, which also runs on the real data at every build.
    assert run_dbt("test", faulty, tmp_path, select=check)[check] == "fail"


# ----------------------------------------------------------------------------------------
# The check of the step: does "Buy again" find more buyers than the best-sellers?
# ----------------------------------------------------------------------------------------


def made_up_tables(
    best_sellers_found: int | None,
    buy_again_found: int | None,
    weeks_buy_again_ahead: int,
    to_beat: tuple[str, ...] | None = None,
) -> dict[str, list[dict]]:
    """A table simple_lists that holds only what the check reads. The counts are made up."""
    if to_beat is None:
        to_beat = (the_list_to_beat(best_sellers_found, buy_again_found) or BEST_SELLERS,)
    found = {BEST_SELLERS: best_sellers_found, BUY_AGAIN: buy_again_found}
    ahead = {BEST_SELLERS: LIST_WEEKS - weeks_buy_again_ahead, BUY_AGAIN: weeks_buy_again_ahead}
    return {
        "simple_lists": [
            {
                "list_order": list_order,
                "list_name": name,
                "weeks": LIST_WEEKS,
                "customer_weeks_with_a_hit": found[name],
                "weeks_ahead": ahead[name],
                "is_the_list_to_beat": name in to_beat,
            }
            for list_order, name in enumerate(LISTS, start=1)
        ]
    }


def test_the_check_holds_when_both_parts_hold():
    found = the_check(made_up_tables(1_000, 1_500, WEEKS_TO_BE_AHEAD))
    assert found.holds and found.more_over_all_weeks and found.ahead_in_enough_weeks
    assert found.verdict == BUY_AGAIN_FINDS_MORE
    assert (found.best_sellers_found, found.buy_again_found) == (1_000, 1_500)
    assert (found.weeks, found.weeks_buy_again_ahead) == (LIST_WEEKS, WEEKS_TO_BE_AHEAD)
    assert found.list_to_beat == BUY_AGAIN
    # One buyer more is more, and all 40 weeks are enough weeks.
    assert the_check(made_up_tables(1_000, 1_001, LIST_WEEKS)).holds


@pytest.mark.parametrize(
    ("best_sellers_found", "buy_again_found", "weeks_ahead", "over_all_weeks", "enough_weeks"),
    [
        # More buyers over all weeks together, but ahead in one week too few.
        (1_000, 1_500, WEEKS_TO_BE_AHEAD - 1, True, False),
        # Ahead in enough weeks, but level over all weeks together: "more" means more.
        (1_000, 1_000, WEEKS_TO_BE_AHEAD, False, True),
        # Ahead in enough weeks, and fewer buyers over all weeks together.
        (1_000, 999, WEEKS_TO_BE_AHEAD, False, True),
        # Neither.
        (1_000, 400, 0, False, False),
        # A count that the table does not show cannot be more than another.
        (None, 1_500, LIST_WEEKS, False, True),
        (1_000, None, LIST_WEEKS, False, True),
    ],
)
def test_the_check_does_not_hold_when_a_part_does_not_hold(
    best_sellers_found, buy_again_found, weeks_ahead, over_all_weeks, enough_weeks
):
    found = the_check(made_up_tables(best_sellers_found, buy_again_found, weeks_ahead))
    assert not found.holds
    assert found.more_over_all_weeks == over_all_weeks
    assert found.ahead_in_enough_weeks == enough_weeks
    assert found.verdict == BUY_AGAIN_DOES_NOT_FIND_MORE


def test_the_rule_names_the_list_to_beat():
    assert the_list_to_beat(1_000, 1_001) == BUY_AGAIN
    assert the_list_to_beat(1_000, 999) == BEST_SELLERS
    # Level: the simpler list.
    assert the_list_to_beat(1_000, 1_000) == BEST_SELLERS
    assert the_list_to_beat(0, 0) == BEST_SELLERS
    # A count that is not shown: the rule cannot be worked out a second time.
    assert the_list_to_beat(None, 1_000) is None
    assert the_list_to_beat(1_000, None) is None
    # The list to beat is the one the table names, also when the check does not hold.
    assert the_check(made_up_tables(1_000, 400, 0)).list_to_beat == BEST_SELLERS
    assert the_check(made_up_tables(1_000, 1_500, 0)).list_to_beat == BUY_AGAIN


@pytest.mark.parametrize("to_beat", [(), (BEST_SELLERS, BUY_AGAIN)])
def test_the_check_refuses_a_table_that_does_not_name_one_list_to_beat(to_beat):
    with pytest.raises(ValueError, match="Exactly one of the two lists"):
        the_check(made_up_tables(1_000, 1_500, LIST_WEEKS, to_beat=to_beat))


def test_the_check_reads_the_table_of_the_made_up_world(world, bench):
    """On the made-up world the check gives the answer that its counts give, whatever it is."""
    tables = {"simple_lists": built_table(bench, "simple_lists", "list_order")}
    found = the_check(tables)
    weekly = built_table(bench, "simple_lists_weekly", "week_start, list_order")
    hits = {(row["week_start"], row["list_name"]): row["customers_with_a_hit"] for row in weekly}
    ahead = sum(1 for week in THE_WEEKS if hits[week, BUY_AGAIN] > hits[week, BEST_SELLERS])
    assert found.weeks == LIST_WEEKS
    assert found.weeks_buy_again_ahead == ahead
    assert found.best_sellers_found == sum(hits[week, BEST_SELLERS] for week in THE_WEEKS)
    assert found.buy_again_found == sum(hits[week, BUY_AGAIN] for week in THE_WEEKS)
    assert found.more_over_all_weeks == (found.buy_again_found > found.best_sellers_found)
    assert found.ahead_in_enough_weeks == (ahead >= WEEKS_TO_BE_AHEAD)
    assert found.holds == (found.more_over_all_weeks and found.ahead_in_enough_weeks)
    assert found.list_to_beat == the_list_to_beat(found.best_sellers_found, found.buy_again_found)
    rows = simple_lists.list_rows(tables)
    assert list(rows) == list(LISTS)
    assert rows[BUY_AGAIN]["list_order"] == BUY_AGAIN_LIST
