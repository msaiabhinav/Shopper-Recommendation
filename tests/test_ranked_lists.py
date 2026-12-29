"""The ranked list of step 4.2, tested on made-up rows.

Step 4.2 makes a third list of up to twelve products for a customer and a week. A job in
Python gathers products from three sources, adds what is known about each, drops what is no
longer sold, lets a model give each one a chance of being bought, and keeps the twelve with
the highest chance (src/retail/recommend). It writes the lists into the dataset "ml". dbt
then counts in SQL what the lists found, next to the two simple lists of step 4.1, in seven
small result tables.

Every customer, product and purchase in this file is made up. They feed no result, no chart
and no example of the project. They are here to answer eight questions before anything is
sent to BigQuery:

1. Do the three sources and the filter pick the products that their words say? Made-up
   customers buy on days and in numbers that sit on each side of every limit: 24 and 25
   products of their own, a pair of products seen on one shopping day and on two, 91 and
   92 days before the week, on the day before the week and on its first day, twelve and
   thirteen partners of a product, 24 and 25 products from "Bought together", a product
   last sold 28 and 29 days before, a purchase 364 and 365 days before. Each of them has
   the products of their sources written next to them here.
2. Is every candidate, every one of the 22 inputs and every answer what a second, slow
   calculation gives? It works in plain Python, row by row and day by day, straight from
   the raw rows.
3. Are the lists the twelve candidates with the highest chance? The second calculation
   lets the same kind of model learn from its own rows and picks the lists itself.
4. Does the job write what it should, run again only when something has changed, and keep
   its log free of anything that says how good the list is?
5. Does a list ever use a purchase from the first day of its week on? What is bought from
   a day on is changed, and no list of a week up to that day may change. And would these
   tests notice if one did? The job is made to look ahead on purpose, and the second
   calculation, the changed purchases and the checks in dbt have to catch it.
6. Do the seven result tables hold what their SQL files promise? Every figure is worked
   out a second time in plain Python. This is done twice: with the rule on small groups
   switched off, and with it switched on as for the real tables.
7. Do the settings of dbt and of Python agree?
8. Does the check of the step say "the ranked list finds more buyers" only when both of
   its parts hold?

The made-up world is the one of tests/test_simple_lists.py, with more products and a few
more customers who buy what sits at the limits. tests/test_clean_tables.py breaks each rule
of the ten new checks on purpose.
"""

from __future__ import annotations

import hashlib
import importlib.metadata
import re
import shutil
from collections import Counter, defaultdict
from dataclasses import dataclass, field, replace
from datetime import date, timedelta
from pathlib import Path

import duckdb
import lightgbm
import numpy as np
import pytest
import yaml
from local_bench import (
    DBT_PROJECT,
    build_with_scores,
    fill_raw_tables,
    made_up_id,
    made_up_product,
    run_dbt,
)
from test_result_tables import PRICES, Purchase, assert_same, built_table, by, made_up_world
from test_simple_lists import (
    BEST_SELLER_LIST,
    BUY_AGAIN_LIST,
    NEVER_SOLD,
    PIECES_IN_THE_WEEK_BEFORE,
    BuyerWeek,
    divided,
    figures,
    finished_query,
    made_up_rows,
    may_be_shown,
    mean_precision,
    own_products_before,
    raw_id,
    rows_of,
    with_other_purchases_from,
)
from test_simple_lists import expected_overall as simple_overall
from test_simple_lists import expected_weekly as simple_weekly
from test_simple_lists import second_calculation as simple_second_calculation

from retail.ingest.raw_files import ARTICLES
from retail.propensity.compare_models import JobError
from retail.propensity.plan import the_plan
from retail.propensity.warehouse import TestBench
from retail.recommend import pipeline, plan, rank_products
from retail.recommend.pipeline import (
    GROUPS,
    INPUT_NAMES,
    INPUTS,
    NO_PRODUCT,
    Candidates,
    Products,
    Purchases,
    chances,
    drawn_number,
    gather_candidates,
    still_on_sale,
    the_lists,
    the_products,
    the_purchases,
    to_learn_from,
    train,
    was_bought,
)
from retail.recommend.plan import (
    BEST_SELLER_WEEKS,
    FIRST_DAY_OF_DATA,
    LIST_PLACES,
    ON_SALE_WEEKS,
    ONE_IN,
    OWN_PRODUCTS_AT_MOST,
    OWN_WEEKS,
    PARTNERS_OF_A_PRODUCT,
    THREADS,
    TOGETHER_AT_LEAST,
    TOGETHER_PRODUCTS_AT_MOST,
    TOGETHER_WEEKS,
    TREES,
    WEEKS_TO_WIN,
    Weeks,
    day_number,
    the_weeks,
)
from retail.recommend.rank_products import (
    COLUMNS,
    LIBRARIES,
    LISTS,
    MODEL_INPUTS,
    PLACES,
    RUN,
    TABLES,
    THE_MODEL,
    THE_PROGRAM,
    days_since_the_first_day,
    first_day_not_read,
    read_buyers,
    read_products,
    read_purchases,
    run,
)
from retail.reports import ranked_lists, simple_lists
from retail.reports.answers import (
    RANKED_LISTS,
    SIMPLE_LISTS,
    SMALLEST_GROUP,
    AnswersError,
    check_table,
)
from retail.reports.ranked_lists import (
    BOUGHT_BEFORE,
    BOUGHT_TOGETHER,
    FROM_THE_BEST_SELLERS,
    RANKED_LIST,
    RankedCheck,
    does_not_find_more,
    finds_more,
    the_check,
)
from retail.reports.simple_lists import BEST_SELLERS, BUY_AGAIN, PRECISION_SCALE

# The weeks of the step. The model learns from the buyers of the first 28 weeks of year 2,
# and the lists are made for the buyers of the 12 weeks after them, the judging weeks.
WEEKS = the_weeks()
WEEKS_TO_LEARN_FROM = list(WEEKS.to_learn_from)
LIST_WEEKS = list(WEEKS.of_the_lists)
# The first day of the first live week. No list is made for a week from this day on.
FIRST_LIVE_DAY = LIST_WEEKS[-1] + timedelta(weeks=1)

# The number of the ranked list in the tables, after the two simple lists: the column
# list_order. And the numbers of the three sources: the column source_order.
RANKED = 3
THE_THREE_LISTS = (BEST_SELLER_LIST, BUY_AGAIN_LIST, RANKED)
OWN_SOURCE, TOGETHER_SOURCE, BEST_SELLER_SOURCE = 1, 2, 3

# ----------------------------------------------------------------------------------------
# The made-up world
# ----------------------------------------------------------------------------------------

# The week on which the made-up customers at the limits are tried: a Wednesday in the middle
# of the 12 weeks of the lists. Its first day is the cut-off date of its lists.
THE_WEEK = date(2020, 5, 6)
# A second week, four weeks later. In the seven days before it only the few products of the
# world of chance are sold. So its best-seller list is short, every buyer has fewer than
# twelve candidates, and a list holds all of them, whatever the model thinks of them.
THE_SHORT_WEEK = date(2020, 6, 3)


def product(family: int, number: int) -> int:
    """A made-up product. As in the clean tables, a product is a whole number here.

    In the raw rows it is written with ten digits, and the first seven of them are the
    design. So the products of one family are one design in several colours.
    """
    return 800_000_000 + 1_000 * family + number


# Fourteen products that one made-up customer, "the second crowd", buys in set numbers of
# pieces in the seven days before the week, so that the best-seller list of the week is
# known beforehand. The numbers of pieces are those of tests/test_simple_lists.py: two
# products are level inside the list, and three are level around its last place.
B = {number: product(1, number) for number in range(1, 15)}
# So the best-seller list of the week holds the products 1 to 12, in this order.
BEST = [B[number] for number in range(1, LIST_PLACES + 1)]

# 25 products that customers buy one a day, so that the order of their own products is known.
G = {number: product(2, number) for number in range(1, 26)}

# Two products that customers at the limits bought before, and seven products that other
# made-up customers, "the pair makers", bought on the same day as the first of them.
X, X2 = product(3, 1), product(3, 2)
Y = {number: product(4, number) for number in range(1, 8)}

# Three products with 12, 12 and 2 partners: products bought together with them.
Z = {number: product(5, number) for number in range(1, 4)}
P = {number: product(6, number) for number in range(1, 27)}

# A product that was last sold 28 days before the week, and one 29 days before it.
SOLD_28_DAYS_BEFORE, SOLD_29_DAYS_BEFORE = product(7, 1), product(7, 2)
# A product that a customer bought 364 days before the week, and one 365 days before it.
BOUGHT_364_DAYS_BEFORE, BOUGHT_365_DAYS_BEFORE = product(8, 1), product(8, 2)

# Five products of different kinds. The first two are one design. The first three are one
# type of product, the type of every other made-up product. The first four are in one
# department, and the fifth is alone in its type and its department.
D1A, D1B = product(9, 1), product(9, 2)
D2, D3, D4 = product(10, 1), product(11, 1), product(12, 1)
THE_USUAL_TYPE, THE_USUAL_DEPARTMENT = "253", "1676"
KINDS = {
    D1A: (THE_USUAL_TYPE, "1700"),
    D1B: (THE_USUAL_TYPE, "1700"),
    D2: (THE_USUAL_TYPE, "1700"),
    D3: ("254", "1700"),
    D4: ("255", "1701"),
}

# For the short week: a product, a product that was bought together with it, and a product
# that is sold for the first time in the short week itself.
XS, YS, LATE = product(13, 1), product(14, 1), product(15, 1)

NEW_PRODUCTS = [
    *B.values(),
    *G.values(),
    X,
    X2,
    *Y.values(),
    *Z.values(),
    *P.values(),
    SOLD_28_DAYS_BEFORE,
    SOLD_29_DAYS_BEFORE,
    BOUGHT_364_DAYS_BEFORE,
    BOUGHT_365_DAYS_BEFORE,
    D1A,
    D1B,
    D2,
    D3,
    D4,
    XS,
    YS,
    LATE,
]

# What the three pair makers buy: which of them, how many days before the week, and the
# products of that shopping day with their pieces. A shopping day is everything one customer
# bought on one day. Two different products on it are a pair, once.
BASKETS: list[tuple[int, int, dict[int, int]]] = [
    # X with Y1: two pair makers on the same day. Two shopping days, so the pair counts.
    (1, 20, {X: 1, Y[1]: 1}),
    (2, 20, {X: 1, Y[1]: 1}),
    # X with Y2: one shopping day. Once can be chance, so the pair does not count.
    (1, 21, {X: 1, Y[2]: 1}),
    # X with Y3: 91 and 90 days before the week. Both lie inside the 13 weeks.
    (1, 91, {X: 1, Y[3]: 1}),
    (1, 90, {X: 1, Y[3]: 1}),
    # X with Y4: 92 and 91 days before the week. Only one of them lies inside.
    (2, 92, {X: 1, Y[4]: 1}),
    (2, 91, {X: 1, Y[4]: 1}),
    # X with Y5: on the day before the week and on its first day, which is not known yet
    # on that morning.
    (1, 1, {X: 1, Y[5]: 1}),
    (1, 0, {X: 1, Y[5]: 1}),
    # X with Y6: several pieces of each, but on one shopping day.
    (2, 12, {X: 2, Y[6]: 3}),
    # X with Y7: the same customer on two days. Two shopping days.
    (3, 15, {X: 1, Y[7]: 1}),
    (3, 14, {X: 1, Y[7]: 1}),
    # X2 with Y1: three shopping days.
    (1, 19, {X2: 1, Y[1]: 1}),
    (2, 19, {X2: 1, Y[1]: 1}),
    (3, 19, {X2: 1, Y[1]: 1}),
    # Y3 and Y4 once more, alone and within the last four weeks, so that the filter lets
    # them through. Whether they are shown then depends on the pairs alone.
    (3, 22, {Y[3]: 1}),
    (3, 23, {Y[4]: 1}),
    # Z1 with twelve products, on three shopping days.
    *((maker, 18, {Z[1]: 1, **{P[number]: 1 for number in range(1, 13)}}) for maker in (1, 2, 3)),
    # Z2 with twelve more, on two shopping days.
    *((maker, 17, {Z[2]: 1, **{P[number]: 1 for number in range(13, 25)}}) for maker in (1, 2)),
    # Z3 with two more, on two shopping days.
    *((maker, 16, {Z[3]: 1, P[25]: 1, P[26]: 1}) for maker in (1, 2)),
    # The two products of the customer who bought a year ago, sold again lately, so that
    # the filter lets them through.
    (3, 9, {BOUGHT_364_DAYS_BEFORE: 1}),
    (3, 8, {BOUGHT_365_DAYS_BEFORE: 1}),
]
# The same for the short week: XS with YS on two shopping days, more than a week before it.
SHORT_BASKETS: list[tuple[int, int, dict[int, int]]] = [
    (1, 12, {XS: 1, YS: 1}),
    (2, 11, {XS: 1, YS: 1}),
]


@dataclass(frozen=True)
class Case:
    """A made-up customer who buys in a week, and what the rules make of them."""

    what: str
    # What the customer bought before the week: how many days before its first day, which
    # product, and how many pieces.
    before: list[tuple[int, int, int]]
    # What the customer buys in the week: on which of its seven days, counted from 0, and
    # which product. One piece each.
    in_the_week: list[tuple[int, int]]
    # Source "Bought before": the first 24 of the customer's own products that the filter
    # lets through, in the order of "Buy again".
    own: list[int] = field(default_factory=list)
    # Source "Bought together": the products that this source brings, the strongest first.
    together: list[int] = field(default_factory=list)
    # Products that one might expect among the candidates, and that are not there.
    not_candidates: list[int] = field(default_factory=list)
    # Some of the inputs of some candidates, written down by hand.
    inputs: dict[int, dict[str, int | None]] = field(default_factory=dict)
    week: date = THE_WEEK


NOTHING_IS_KNOWN = {
    "own_pieces": 0,
    "own_days": 0,
    "days_since_own_purchase": None,
    "own_place": None,
    "together_times": 0,
    "together_links": 0,
    "together_place": None,
    "customer_products": 0,
    "customer_pieces": 0,
    "customer_days": 0,
    "customer_days_since_last_purchase": None,
    "own_pieces_same_design": 0,
    "own_pieces_same_type": 0,
    "own_pieces_same_department": 0,
}

CASES = [
    # Nothing is known of the customer, so the candidates are the best-sellers.
    Case(
        what="bought nothing before the week",
        before=[],
        in_the_week=[(0, B[1]), (1, Y[1])],
        inputs={
            B[1]: {**NOTHING_IS_KNOWN, "best_seller_place": 1},
            # Only the crowd bought this product, 190 pieces on the seven days before the
            # week. So one customer bought it, and that one on more than one day.
            B[2]: {
                "pieces_last_week": 190,
                "pieces_last_4_weeks": 190,
                "pieces_last_13_weeks": 190,
                "buyers_last_4_weeks": 1,
                "buyers_last_13_weeks": 1,
                "bought_again_per_1000": 1000,
                "best_seller_place": 2,
                "days_on_sale": 7,
            },
            B[12]: {"best_seller_place": 12},
        },
    ),
    # 24 and 25 own products: the two sides of the limit of source "Bought before".
    Case(
        what="bought 24 products before the week",
        before=[(number, G[number], 1) for number in range(1, 25)],
        in_the_week=[(2, G[24])],
        own=[G[number] for number in range(1, 25)],
        inputs={
            G[24]: {
                "own_pieces": 1,
                "own_days": 1,
                "days_since_own_purchase": 24,
                "own_place": 24,
                "customer_products": 24,
                "customer_pieces": 24,
                "customer_days": 24,
                "customer_days_since_last_purchase": 1,
                # The other 23 products are the same design in other colours.
                "own_pieces_same_design": 23,
            }
        },
    ),
    Case(
        what="bought 25 products before the week",
        before=[(number, G[number], 1) for number in range(1, 26)],
        in_the_week=[(2, G[25]), (3, G[1])],
        own=[G[number] for number in range(1, 25)],
        # The one bought longest ago is the 25th. It is still sold, and it is not shown.
        not_candidates=[G[25]],
        inputs={
            # What the customer bought counts in full, also the product that is not shown.
            G[1]: {"own_place": 1, "customer_products": 25, "own_pieces_same_design": 24}
        },
    ),
    # A product at the 25th place can still be a candidate if another source brings it.
    # The inputs say what the customer bought of it, though it is no "Bought before" product.
    Case(
        what="bought 25 products before the week, and the one bought longest ago is a best-seller",
        before=[*((number, G[number], 1) for number in range(1, 25)), (26, B[3], 1)],
        in_the_week=[(4, B[3])],
        own=[G[number] for number in range(1, 25)],
        inputs={
            B[3]: {
                "own_pieces": 1,
                "days_since_own_purchase": 26,
                "own_place": 25,
                "best_seller_place": 3,
                # The crowd's 180 pieces and this customer's one.
                "pieces_last_4_weeks": 181,
                "buyers_last_4_weeks": 2,
                # One of the two buyers bought it on more than one day.
                "bought_again_per_1000": 500,
                "days_on_sale": 26,
            }
        },
    ),
    # Source "Bought together", pair by pair.
    Case(
        what="bought a product that other customers bought together with seven more",
        before=[(10, X, 1)],
        in_the_week=[(1, Y[1]), (1, Y[2])],
        own=[X],
        # Three pairs count, and they are level: the lower product number comes first.
        together=[Y[1], Y[3], Y[7]],
        # One shopping day, 92 days before the week, the first day of the week, and one
        # shopping day with several pieces: these four pairs do not count.
        not_candidates=[Y[2], Y[4], Y[5], Y[6]],
        inputs={
            X: {"own_place": 1, "together_times": 0, "together_links": 0, "together_place": None},
            Y[1]: {
                "own_pieces": 0,
                "own_place": None,
                "together_times": 2,
                "together_links": 1,
                "together_place": 1,
                "best_seller_place": None,
            },
            Y[7]: {"together_times": 2, "together_place": 3},
        },
    ),
    # A partner of two own products counts with the shopping days of both.
    Case(
        what="bought two products that were both bought together with a third",
        before=[(10, X, 1), (11, X2, 1)],
        in_the_week=[(0, Y[1])],
        own=[X, X2],
        together=[Y[1], Y[3], Y[7]],
        inputs={
            Y[1]: {"together_times": 5, "together_links": 2, "together_place": 1},
            Y[3]: {"together_times": 2, "together_links": 1, "together_place": 2},
        },
    ),
    # A partner that the customer bought before is an own product, not a "Bought together"
    # one. The inputs still say how often the two were bought together.
    Case(
        what="bought a product and its partner before the week",
        before=[(10, X, 1), (11, Y[1], 1)],
        in_the_week=[(0, X2)],
        own=[X, Y[1]],
        together=[X2, Y[3], Y[7]],
        inputs={
            X: {"together_times": 2, "together_links": 1, "together_place": None},
            Y[1]: {
                "own_place": 2,
                "together_times": 2,
                "together_links": 1,
                "together_place": None,
            },
            X2: {"together_times": 3, "together_links": 1, "together_place": 1},
        },
    ),
    # 24 and 26 products from "Bought together": the two sides of that limit.
    Case(
        what="bought two products with twelve partners each",
        before=[(10, Z[1], 1), (11, Z[2], 1)],
        in_the_week=[(5, P[24])],
        own=[Z[1], Z[2]],
        together=[P[number] for number in range(1, 25)],
        inputs={
            P[1]: {"together_times": 3, "together_place": 1},
            P[12]: {"together_times": 3, "together_place": 12},
            P[13]: {"together_times": 2, "together_place": 13},
            P[24]: {"together_times": 2, "together_place": 24},
        },
    ),
    Case(
        what="bought three products with 26 partners between them",
        before=[(10, Z[1], 1), (11, Z[2], 1), (12, Z[3], 1)],
        in_the_week=[(5, P[25])],
        own=[Z[1], Z[2], Z[3]],
        together=[P[number] for number in range(1, 25)],
        # Fourteen partners are level at two shopping days. The twelve with the lower
        # product numbers fill the places 13 to 24, and these two fall off.
        not_candidates=[P[25], P[26]],
        inputs={P[24]: {"together_times": 2, "together_place": 24}},
    ),
    # Twelve and thirteen partners of a product. The crowd bought its fourteen products
    # together on seven days, so each of them has thirteen partners that are level. The
    # twelve with the lower product numbers are kept.
    Case(
        what="bought the first of the best-sellers before the week",
        before=[(3, B[1], 1)],
        in_the_week=[(6, B[13])],
        own=[B[1]],
        together=[B[number] for number in range(2, 14)],
        not_candidates=[B[14]],
        inputs={
            B[1]: {"own_place": 1, "pieces_last_week": 201, "best_seller_place": 1},
            B[2]: {"together_place": 1, "best_seller_place": 2},
            # The thirteenth product of the crowd is no best-seller: it is level with two
            # others at the last place and has the highest number. "Bought together"
            # brings it all the same.
            B[13]: {
                "together_times": 7,
                "together_links": 1,
                "together_place": 12,
                "best_seller_place": None,
            },
        },
    ),
    # The filter: sold in the last four weeks or not.
    Case(
        what="bought one product 28 days and one 29 days before the week, and nobody since",
        before=[(28, SOLD_28_DAYS_BEFORE, 1), (29, SOLD_29_DAYS_BEFORE, 1)],
        in_the_week=[(0, SOLD_29_DAYS_BEFORE)],
        own=[SOLD_28_DAYS_BEFORE],
        not_candidates=[SOLD_29_DAYS_BEFORE],
        inputs={
            SOLD_28_DAYS_BEFORE: {
                "days_since_own_purchase": 28,
                "own_place": 1,
                "pieces_last_week": 0,
                "pieces_last_4_weeks": 1,
                # The product that the filter dropped is still one of the two that the
                # customer bought.
                "customer_products": 2,
                "customer_pieces": 2,
            }
        },
    ),
    # The 52 weeks: 364 days before the week is inside them, 365 days is not.
    Case(
        what="bought one product 364 days and one 365 days before the week",
        before=[(364, BOUGHT_364_DAYS_BEFORE, 1), (365, BOUGHT_365_DAYS_BEFORE, 1)],
        in_the_week=[(0, BOUGHT_364_DAYS_BEFORE), (0, BOUGHT_365_DAYS_BEFORE)],
        own=[BOUGHT_364_DAYS_BEFORE],
        not_candidates=[BOUGHT_365_DAYS_BEFORE],
        inputs={
            BOUGHT_364_DAYS_BEFORE: {
                "own_pieces": 1,
                "days_since_own_purchase": 364,
                "own_place": 1,
                "pieces_last_4_weeks": 1,
                "days_on_sale": 364,
                "customer_products": 1,
                "customer_days_since_last_purchase": 364,
            }
        },
    ),
    # What kind of product: the same design, the same type, the same department.
    Case(
        what="bought five products of different kinds",
        before=[(5, D1A, 3), (6, D1B, 2), (7, D2, 4), (8, D3, 5), (9, D4, 6)],
        in_the_week=[(3, D4)],
        own=[D1A, D1B, D2, D3, D4],
        inputs={
            D1A: {
                "own_pieces": 3,
                "own_days": 1,
                "customer_products": 5,
                "customer_pieces": 20,
                "customer_days": 5,
                # The pieces of other products: 2 of the same design, 2 + 4 of the same
                # type, 2 + 4 + 5 of the same department.
                "own_pieces_same_design": 2,
                "own_pieces_same_type": 6,
                "own_pieces_same_department": 11,
            },
            D3: {
                "own_pieces_same_design": 0,
                "own_pieces_same_type": 0,
                "own_pieces_same_department": 9,
            },
            D4: {
                "own_pieces_same_design": 0,
                "own_pieces_same_type": 0,
                "own_pieces_same_department": 0,
            },
            # A best-seller that the customer never bought. It is of the usual type, as
            # three of the five products are, and of another department.
            B[1]: {
                "own_pieces": 0,
                "own_pieces_same_design": 0,
                "own_pieces_same_type": 9,
                "own_pieces_same_department": 0,
            },
        },
    ),
    # Pieces and days are two things.
    Case(
        what="bought the same product on three days, two pieces on one of them",
        before=[(40, X2, 2), (30, X2, 1), (5, X2, 1)],
        in_the_week=[(2, X2)],
        own=[X2],
        together=[Y[1]],
        inputs={
            X2: {
                "own_pieces": 4,
                "own_days": 3,
                "days_since_own_purchase": 5,
                "customer_products": 1,
                "customer_pieces": 4,
                "customer_days": 3,
            },
            Y[1]: {"together_times": 3, "together_links": 1, "together_place": 1},
        },
    ),
    # The short week. The partner was sold more than a week before it, so it is no
    # best-seller, and the list is short enough to hold it for sure. The customer buys it,
    # and a product that is sold for the first time in that week.
    Case(
        what="bought a product whose partner is no best-seller",
        before=[(10, XS, 1)],
        in_the_week=[(0, YS), (1, LATE)],
        own=[XS],
        together=[YS],
        not_candidates=[LATE],
        inputs={YS: {"together_times": 2, "together_links": 1, "together_place": 1}},
        week=THE_SHORT_WEEK,
    ),
    # Without an own product no source brings that partner.
    Case(
        what="bought nothing before the short week",
        before=[],
        in_the_week=[(2, YS)],
        not_candidates=[XS, YS, LATE],
        week=THE_SHORT_WEEK,
    ),
]


# What the words of a made-up customer end with when they were added a second time, for a
# later week (ranked_rows).
LATER = ", once more for a later week"


def product_row(article: int) -> tuple:
    """One row of the products file for a product of this file."""
    row = list(
        made_up_product(
            raw_id(article),
            f"Made-up product {article}",
            "It does not exist.",
            "Made-up group X",
            "Made-up index A",
        )
    )
    kind, department = KINDS.get(article, (THE_USUAL_TYPE, THE_USUAL_DEPARTMENT))
    assert row[ARTICLES.columns.index("product_type_no")] == THE_USUAL_TYPE
    assert row[ARTICLES.columns.index("department_no")] == THE_USUAL_DEPARTMENT
    row[ARTICLES.columns.index("product_type_no")] = kind
    row[ARTICLES.columns.index("department_no")] = department
    return tuple(row)


def ranked_rows(
    once_more_weeks_later: int = 0,
) -> tuple[list[tuple], list[tuple], list[tuple], dict[str, int]]:
    """The raw rows, and the numbers of the added customers by what they stand for.

    They are the rows of tests/test_simple_lists.py, with the products and the customers of
    this file added.

    once_more_weeks_later adds the same crowd, pair makers and customers at the limits a
    second time, so many weeks later. Step 4.3 makes lists for the live weeks, which follow
    the weeks of this step, and its tests want customers at the limits there as well
    (tests/test_judged_lists.py). The words of a customer of the second round end with
    LATER. What is written next to a customer holds for the first round only: in the second
    round the purchases of the first are part of the past.
    """
    customers, products, purchases, _ = made_up_rows()
    products += [product_row(article) for article in NEW_PRODUCTS]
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

    crowd = new_customer("the second crowd")
    makers = {number: new_customer(f"pair maker {number}") for number in (1, 2, 3)}
    rounds = [(timedelta(0), "")]
    if once_more_weeks_later:
        rounds.append((timedelta(weeks=once_more_weeks_later), LATER))
    for later, words in rounds:
        for number, pieces in PIECES_IN_THE_WEEK_BEFORE.items():
            for turn in range(pieces):
                # Spread over the seven days before the week, the day before it first.
                day = THE_WEEK + later - timedelta(days=1 + turn % 7)
                purchases.append(piece(day, crowd, B[number], turn))

        for week, baskets in ((THE_WEEK, BASKETS), (THE_SHORT_WEEK, SHORT_BASKETS)):
            for maker, days_before, articles in baskets:
                for article, pieces in articles.items():
                    for turn in range(pieces):
                        day = week + later - timedelta(days=days_before)
                        purchases.append(piece(day, makers[maker], article, turn))

        for case in CASES:
            customer = new_customer(case.what + words)
            for days_before, article, pieces in case.before:
                assert days_before >= 1, case.what
                for turn in range(pieces):
                    day = case.week + later - timedelta(days=days_before)
                    purchases.append(piece(day, customer, article, turn))
            for turn, (day_of_the_week, article) in enumerate(case.in_the_week):
                assert 0 <= day_of_the_week <= 6, case.what
                day = case.week + later + timedelta(days=day_of_the_week)
                purchases.append(piece(day, customer, article, turn))
    return customers, products, purchases, added


# ----------------------------------------------------------------------------------------
# The second calculation of the job. It reads the raw rows, never an array of the job and
# never a table that dbt built. It works row by row and day by day, where the job sorts
# whole columns of numbers.
# ----------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Candidate:
    """A product that could stand on a customer's list for a week."""

    # What the model is told about it, by the name of the input. None is an empty input.
    inputs: dict[str, int | None]
    # Which of the three sources brought it.
    from_own: bool
    from_together: bool
    from_best_sellers: bool


Found = dict[tuple[int, int], Candidate]


class RawRows:
    """The raw rows as the second calculation reads them: by the day and by the customer."""

    def __init__(self, purchases: list[Purchase], products: list[tuple]):
        self.by_day = by(purchases, lambda p: p.day)
        self.by_customer = by(purchases, lambda p: p.customer)
        self.first_sale: dict[int, date] = {}
        for purchase in purchases:
            first = self.first_sale.get(purchase.article, purchase.day)
            self.first_sale[purchase.article] = min(first, purchase.day)
        column = ARTICLES.columns.index
        # The design, the type and the department of each product.
        self.kinds = {
            int(row[column("article_id")]): (
                int(row[column("product_code")]),
                int(row[column("product_type_no")]),
                int(row[column("department_no")]),
            )
            for row in products
        }

    def sold_in_the_days_before(self, week: date, days: int) -> list[Purchase]:
        """Every piece sold on the given number of days before the first day of a week."""
        return [
            purchase
            for number in range(1, days + 1)
            for purchase in self.by_day.get(week - timedelta(days=number), [])
        ]

    def bought_in(self, week: date) -> dict[int, frozenset[int]]:
        """Who bought in the seven days of a week, and which different products."""
        bought: dict[int, set[int]] = defaultdict(set)
        for number in range(7):
            for purchase in self.by_day.get(week + timedelta(days=number), []):
                bought[purchase.customer].add(purchase.article)
        return {customer: frozenset(articles) for customer, articles in sorted(bought.items())}


def best_sellers_before(raw: RawRows, week: date) -> list[int]:
    """The best-seller list of a week: the most pieces first, then the lower number."""
    pieces = Counter(p.article for p in raw.sold_in_the_days_before(week, 7 * BEST_SELLER_WEEKS))
    return sorted(pieces, key=lambda article: (-pieces[article], article))[:LIST_PLACES]


def partners_before(raw: RawRows, week: date) -> dict[int, list[tuple[int, int]]]:
    """For each product its strongest partners before a week, with their shopping days."""
    shopping_days: dict[tuple[int, date], set[int]] = defaultdict(set)
    for purchase in raw.sold_in_the_days_before(week, 7 * TOGETHER_WEEKS):
        shopping_days[purchase.customer, purchase.day].add(purchase.article)
    seen: Counter = Counter()
    for articles in shopping_days.values():
        for article in articles:
            for partner in articles:
                if article != partner:
                    seen[article, partner] += 1
    partners: dict[int, list[tuple[int, int]]] = defaultdict(list)
    for (article, partner), times in seen.items():
        if times >= TOGETHER_AT_LEAST:
            partners[article].append((partner, times))
    for found in partners.values():
        # The strongest first, then the lower product number. Twelve are kept.
        found.sort(key=lambda item: (-item[1], item[0]))
        del found[PARTNERS_OF_A_PRODUCT:]
    return dict(partners)


def candidates_of(raw: RawRows, week: date, buyers: list[int]) -> Found:
    """Stages 1 to 3 for the buyers of one week: the candidates that pass the filter."""
    last_4_weeks = raw.sold_in_the_days_before(week, 7 * ON_SALE_WEEKS)
    last_13_weeks = raw.sold_in_the_days_before(week, 7 * TOGETHER_WEEKS)
    pieces_last_week = Counter(
        p.article for p in raw.sold_in_the_days_before(week, 7 * BEST_SELLER_WEEKS)
    )
    pieces_last_4_weeks = Counter(p.article for p in last_4_weeks)
    pieces_last_13_weeks = Counter(p.article for p in last_13_weeks)
    buyers_last_4_weeks = Counter(
        article for _, article in {(p.customer, p.article) for p in last_4_weeks}
    )
    days_of_a_buyer: dict[tuple[int, int], set[date]] = defaultdict(set)
    for purchase in last_13_weeks:
        days_of_a_buyer[purchase.customer, purchase.article].add(purchase.day)
    buyers_last_13_weeks = Counter(article for _, article in days_of_a_buyer)
    bought_again = Counter(
        article for (_, article), days in days_of_a_buyer.items() if len(days) > 1
    )
    best = best_sellers_before(raw, week)
    partners = partners_before(raw, week)

    found: Found = {}
    for customer in buyers:
        rows = raw.by_customer.get(customer, [])
        own = [p for p in rows if 1 <= (week - p.day).days <= 7 * OWN_WEEKS]
        days: dict[int, list[date]] = defaultdict(list)
        for purchase in own:
            days[purchase.article].append(purchase.day)
        # Source "Bought before": the first 24 own products, in the order of "Buy again".
        in_order = own_products_before(rows, week)
        assert set(in_order) == set(days)
        own_place = {article: place for place, article in enumerate(in_order, start=1)}
        first = in_order[:OWN_PRODUCTS_AT_MOST]
        # Source "Bought together": the partners of those, with their shopping days added up.
        together_times: Counter = Counter()
        together_links: Counter = Counter()
        for article in first:
            for partner, times in partners.get(article, []):
                together_times[partner] += times
                together_links[partner] += 1
        new = sorted(
            (article for article in together_times if article not in first),
            key=lambda article: (-together_times[article], article),
        )[:TOGETHER_PRODUCTS_AT_MOST]
        together_place = {article: place for place, article in enumerate(new, start=1)}

        def pieces_of_the_same(kind: int, article: int, days=days) -> int:
            """The pieces the customer bought of other products of the same kind."""
            return sum(
                len(days[other])
                for other in days
                if other != article and raw.kinds[other][kind] == raw.kinds[article][kind]
            )

        for article in sorted({*first, *new, *best}):
            # Stage 3, the filter: a product that sold nothing in four weeks is dropped.
            if pieces_last_4_weeks[article] == 0:
                continue
            bought_it = days.get(article, [])
            inputs = {
                "own_pieces": len(bought_it),
                "own_days": len(set(bought_it)),
                "days_since_own_purchase": (week - max(bought_it)).days if bought_it else None,
                "own_place": own_place.get(article),
                "together_times": together_times[article],
                "together_links": together_links[article],
                "together_place": together_place.get(article),
                "pieces_last_week": pieces_last_week[article],
                "pieces_last_4_weeks": pieces_last_4_weeks[article],
                "pieces_last_13_weeks": pieces_last_13_weeks[article],
                "buyers_last_4_weeks": buyers_last_4_weeks[article],
                "buyers_last_13_weeks": buyers_last_13_weeks[article],
                "bought_again_per_1000": (
                    1000 * bought_again[article] // buyers_last_13_weeks[article]
                    if buyers_last_13_weeks[article]
                    else None
                ),
                "best_seller_place": best.index(article) + 1 if article in best else None,
                "days_on_sale": (week - raw.first_sale[article]).days,
                "customer_products": len(days),
                "customer_pieces": len(own),
                "customer_days": len({p.day for p in own}),
                "customer_days_since_last_purchase": (
                    (week - max(p.day for p in own)).days if own else None
                ),
                "own_pieces_same_design": pieces_of_the_same(0, article),
                "own_pieces_same_type": pieces_of_the_same(1, article),
                "own_pieces_same_department": pieces_of_the_same(2, article),
            }
            assert tuple(inputs) == INPUT_NAMES
            found[customer, article] = Candidate(
                inputs,
                from_own=article in first,
                from_together=article in new,
                from_best_sellers=article in best,
            )
    return found


MASK_OF_64_BITS = 2**64 - 1


def drawn_in_plain_python(week: int, customer: int, article: int) -> int:
    """The number that looks drawn by chance, worked out with Python's own whole numbers."""
    mixed = (
        week * 0x9E3779B97F4A7C15 + customer * 0xBF58476D1CE4E5B9 + article * 0x94D049BB133111EB
    ) & MASK_OF_64_BITS
    mixed ^= mixed >> 30
    mixed = (mixed * 0xBF58476D1CE4E5B9) & MASK_OF_64_BITS
    mixed ^= mixed >> 27
    mixed = (mixed * 0x94D049BB133111EB) & MASK_OF_64_BITS
    mixed ^= mixed >> 31
    return mixed


def as_numbers(rows: list[Candidate]) -> np.ndarray:
    """The inputs of some candidates as the model takes them: one row each."""
    numbers = [
        [np.nan if row.inputs[name] is None else row.inputs[name] for name in INPUT_NAMES]
        for row in rows
    ]
    return np.array(numbers, dtype=np.float32).reshape(len(rows), len(INPUT_NAMES))


@dataclass
class Second:
    """Everything the second calculation works out, from the raw rows alone."""

    # The candidates of the buyers of every week of the step, after the filter.
    candidates: dict[date, Found]
    # Who bought in each of those weeks, and which different products. If the second
    # calculation was told who gets a list, a week of the lists holds those customers.
    bought: dict[date, dict[int, frozenset[int]]]
    # The candidates the model learned from, in the order of the weeks: week, customer and
    # product, and whether the customer bought the product in the week.
    learned_from: list[tuple[date, int, int, bool]]
    model: lightgbm.Booster
    # The list of each buyer of each week of the lists: up to twelve products, place 1 first.
    lists: dict[tuple[date, int], list[int]]
    # The best-seller list of every week of the step.
    best_sellers: dict[date, list[int]]
    # The weeks that the model learned from, and the weeks of the lists. They are those of
    # step 4.2 unless the second calculation was asked for other weeks: step 4.3 makes the
    # lists of the live weeks with the same program (tests/test_judged_lists.py).
    weeks_to_learn_from: list[date] = field(default_factory=lambda: list(WEEKS_TO_LEARN_FROM))
    list_weeks: list[date] = field(default_factory=lambda: list(LIST_WEEKS))

    def facts(self) -> dict:
        """What the job says about its run in ml.recommendation_run."""
        to_learn_from, list_weeks = self.weeks_to_learn_from, self.list_weeks
        learn_from = [self.candidates[week] for week in to_learn_from]
        return {
            "model": THE_MODEL,
            "trees": TREES,
            "first_training_week": to_learn_from[0],
            "last_training_week": to_learn_from[-1],
            "training_customer_weeks": sum(len(self.bought[week]) for week in to_learn_from),
            "training_candidates": sum(len(found) for found in learn_from),
            "training_candidates_bought": sum(
                1
                for week in to_learn_from
                for customer, article in self.candidates[week]
                if article in self.bought[week][customer]
            ),
            "candidates_learned_from": len(self.learned_from),
            "first_list_week": list_weeks[0],
            "last_list_week": list_weeks[-1],
            "lists": sum(len(self.bought[week]) for week in list_weeks),
            "candidates_of_the_lists": sum(len(self.candidates[week]) for week in list_weeks),
            "lists_fingerprint": self.fingerprint(),
        }

    def fingerprint(self) -> str:
        """The short code of all lists, worked out as the job does it."""
        keys = sorted(self.lists)
        customers = np.array([customer for _, customer in keys], dtype=np.int64)
        places = np.array(
            [self.lists[key] + [NO_PRODUCT] * (LIST_PLACES - len(self.lists[key])) for key in keys],
            dtype=np.int64,
        ).reshape(len(keys), LIST_PLACES)
        return "lists-" + hashlib.sha256(customers.tobytes() + places.tobytes()).hexdigest()[:16]


def second_calculation(
    purchases: list[Purchase],
    products: list[tuple],
    of_the_step: Weeks = WEEKS,
    with_a_list: list[int] | None = None,
) -> Second:
    """The whole job once more: candidates, a model, and the lists.

    of_the_step names the weeks that the model learns from and the weeks of the lists.
    Without it they are those of step 4.2.

    with_a_list names the customers that a list is made for in every week of the lists.
    Without it they are the buyers of the week, as in steps 4.2 and 4.3. Step 5.1 makes its
    lists for a week after the data, in which nobody can have bought, and for everybody who
    bought in the 52 weeks before it (tests/test_final_list.py).
    """
    raw = RawRows(purchases, products)
    to_learn_from, list_weeks = list(of_the_step.to_learn_from), list(of_the_step.of_the_lists)
    # A week can be both: one that a model learned from and one that a list is made for.
    weeks = sorted({*to_learn_from, *list_weeks})
    bought = {week: raw.bought_in(week) for week in weeks}
    if with_a_list is not None:
        assert not set(to_learn_from) & set(list_weeks), "a week of both kinds needs its buyers"
        for week in list_weeks:
            bought[week] = {
                customer: bought[week].get(customer, frozenset())
                for customer in sorted(with_a_list)
            }
    candidates = {week: candidates_of(raw, week, list(bought[week])) for week in weeks}

    # Stage 4. The model learns from every candidate of the weeks to learn from that was
    # bought, and from one in ten of the others.
    learned_from, rows = [], []
    for week in to_learn_from:
        for (customer, article), candidate in sorted(candidates[week].items()):
            was_it_bought = article in bought[week][customer]
            drawn = drawn_in_plain_python(day_number(week), customer, article)
            if was_it_bought or drawn % ONE_IN == 0:
                learned_from.append((week, customer, article, was_it_bought))
                rows.append(candidate)
    model = train(as_numbers(rows), np.array([row[3] for row in learned_from], dtype=bool))

    # Stage 5. The twelve candidates with the highest chance, in billionths. Among
    # candidates that are level, the lower product number comes first.
    lists: dict[tuple[date, int], list[int]] = {}
    for week in list_weeks:
        lists.update({(week, customer): [] for customer in bought[week]})
        keys = sorted(candidates[week])
        if not keys:
            continue
        chance = model.predict(
            as_numbers([candidates[week][key] for key in keys]), num_threads=THREADS
        )
        billionths = [int(value) for value in np.rint(chance * 1_000_000_000)]
        of_customer: dict[int, list[tuple[int, int]]] = defaultdict(list)
        for (customer, article), value in zip(keys, billionths, strict=True):
            of_customer[customer].append((-value, article))
        for customer, scored in of_customer.items():
            lists[week, customer] = [article for _, article in sorted(scored)[:LIST_PLACES]]
    return Second(
        candidates=candidates,
        bought=bought,
        learned_from=learned_from,
        model=model,
        lists=lists,
        best_sellers={week: best_sellers_before(raw, week) for week in weeks},
        weeks_to_learn_from=to_learn_from,
        list_weeks=list_weeks,
    )


def as_arrays(purchases: list[Purchase], products: list[tuple]) -> tuple[Products, Purchases]:
    """The raw rows as the job holds them: the products table and the purchases as arrays."""
    column = ARTICLES.columns.index
    numbers = [
        np.array([int(row[column(name)]) for row in products], dtype=np.int64)
        for name in ("article_id", "product_code", "product_type_no", "department_no")
    ]
    the_table = the_products(*numbers)
    return the_table, the_purchases(
        np.array([purchase.customer for purchase in purchases], dtype=np.int64),
        np.array([purchase.article for purchase in purchases], dtype=np.int64),
        np.array([day_number(purchase.day) for purchase in purchases], dtype=np.int64),
        the_table,
    )


def found_by_the_job(candidates: Candidates, products: Products) -> Found:
    """The candidates of the job in the form of the second calculation."""
    found: Found = {}
    for row in range(len(candidates)):
        customer = int(candidates.buyers[candidates.customer[row]])
        article = int(products.article_ids[candidates.product[row]])
        inputs = {
            name: None if np.isnan(value) else int(value)
            for name, value in zip(INPUT_NAMES, candidates.inputs[row], strict=True)
        }
        found[customer, article] = Candidate(
            inputs,
            from_own=bool(candidates.from_own[row]),
            from_together=bool(candidates.from_together[row]),
            from_best_sellers=bool(candidates.from_best_sellers[row]),
        )
    assert len(found) == len(candidates), "a candidate is there twice"
    return found


def gathered(arrays: tuple[Products, Purchases], week: date, buyers: list[int]) -> Candidates:
    """Stages 1 to 3 of the job for the buyers of one week."""
    products, purchases = arrays
    cut_off = day_number(week)
    return still_on_sale(
        gather_candidates(purchases, products, cut_off, np.array(buyers, dtype=np.int64))
    )


# ----------------------------------------------------------------------------------------
# The made-up world, built once
# ----------------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def raw_rows():
    customers, products, purchases, added = ranked_rows()
    return {
        "customers": customers,
        "products": products,
        "raw_purchases": purchases,
        "purchases": [Purchase(row) for row in purchases],
        "added": added,
    }


@pytest.fixture(scope="module")
def arrays(raw_rows) -> tuple[Products, Purchases]:
    return as_arrays(raw_rows["purchases"], raw_rows["products"])


@pytest.fixture(scope="module")
def second(raw_rows) -> Second:
    return second_calculation(raw_rows["purchases"], raw_rows["products"])


# ----------------------------------------------------------------------------------------
# The settings, the weeks and the names
# ----------------------------------------------------------------------------------------


def test_the_settings_are_those_of_dbt():
    project = yaml.safe_load((DBT_PROJECT / "dbt_project.yml").read_text(encoding="utf-8"))
    settings = project["vars"]
    assert settings["list_places"] == LIST_PLACES == simple_lists.LIST_PLACES == 12
    assert date.fromisoformat(settings["first_day_of_data"]) == FIRST_DAY_OF_DATA
    # The two sources that step 4.1 already has, as lists of their own.
    assert settings["buy_again_weeks"] == OWN_WEEKS == simple_lists.BUY_AGAIN_WEEKS == 52
    assert settings["best_seller_weeks"] == BEST_SELLER_WEEKS == simple_lists.BEST_SELLER_WEEKS
    # The limits of the three sources and of the filter.
    assert settings["ranked_own_products"] == OWN_PRODUCTS_AT_MOST == 24
    assert settings["ranked_together_weeks"] == TOGETHER_WEEKS == 13
    assert settings["ranked_together_at_least"] == TOGETHER_AT_LEAST == 2
    assert settings["ranked_partners"] == PARTNERS_OF_A_PRODUCT == 12
    assert settings["ranked_together_products"] == TOGETHER_PRODUCTS_AT_MOST == 24
    assert settings["ranked_on_sale_weeks"] == ON_SALE_WEEKS == 4
    # A buyer has at most 24 + 24 + 12 candidates. A check in dbt uses that number.
    assert OWN_PRODUCTS_AT_MOST + TOGETHER_PRODUCTS_AT_MOST + LIST_PLACES == 60
    # The weeks of stage 2, used in the same way, and the check of steps 2.2 and 2.3:
    # ahead in at least 10 of the 12 weeks.
    assert settings["judging_weeks"] == len(LIST_WEEKS) == ranked_lists.LIST_WEEKS == 12
    assert len(WEEKS_TO_LEARN_FROM) == ranked_lists.WEEKS_TO_LEARN_FROM == 28
    assert 52 - settings["live_weeks"] == len(WEEKS_TO_LEARN_FROM) + len(LIST_WEEKS) == 40
    assert WEEKS_TO_WIN == 10
    # The settings module of the pages repeats the numbers of the plan in its words.
    assert set(ranked_lists.RULES) == set(ranked_lists.STAGES)
    assert len(ranked_lists.STAGES) == 6
    assert len(INPUT_NAMES) == 22 and set(INPUTS.values()) == set(GROUPS) and len(GROUPS) == 5


def test_the_weeks_of_the_step_are_those_of_stage_2():
    stage_2 = the_plan()
    assert tuple(WEEKS_TO_LEARN_FROM) == stage_2.training_weeks + stage_2.selection_weeks
    assert tuple(LIST_WEEKS) == stage_2.judging_weeks
    assert (WEEKS_TO_LEARN_FROM[0], WEEKS_TO_LEARN_FROM[-1]) == (
        date(2019, 9, 25),
        date(2020, 4, 1),
    )
    assert (LIST_WEEKS[0], LIST_WEEKS[-1]) == (date(2020, 4, 8), date(2020, 6, 24))
    assert LIST_WEEKS[-1] + timedelta(days=6) == date(2020, 6, 30)
    # The weeks follow each other without a gap, and every one starts on a Wednesday.
    weeks = [*WEEKS_TO_LEARN_FROM, *LIST_WEEKS]
    assert weeks == [weeks[0] + timedelta(weeks=number) for number in range(40)]
    assert {week.weekday() for week in weeks} == {2}
    # No list is made for a live week, and the model learns from no week of the lists.
    assert FIRST_LIVE_DAY == stage_2.first_live_week == date(2020, 7, 1)
    assert max(WEEKS_TO_LEARN_FROM) < min(LIST_WEEKS) and max(LIST_WEEKS) < FIRST_LIVE_DAY
    assert THE_WEEK in LIST_WEEKS and THE_SHORT_WEEK in LIST_WEEKS
    # The job reads no purchase from the first day of the last week of the lists on.
    assert first_day_not_read(WEEKS) == LIST_WEEKS[-1]
    assert day_number(FIRST_DAY_OF_DATA) == 0 and day_number(date(2018, 9, 21)) == 1


def test_days_are_counted_from_the_first_day_of_the_data():
    """A day travels from the warehouse as the year times 1000 plus the day of the year."""
    days = [
        date(2018, 9, 20),
        date(2018, 12, 31),
        date(2019, 1, 1),
        date(2019, 12, 31),
        # 2020 has a 29 Feb, so its last day is its 366th.
        date(2020, 2, 29),
        date(2020, 3, 1),
        date(2020, 6, 23),
        date(2020, 12, 31),
    ]
    packed = np.array([day.year * 1000 + day.timetuple().tm_yday for day in days])
    assert list(days_since_the_first_day(packed)) == [day_number(day) for day in days]
    assert list(days_since_the_first_day(packed))[:3] == [0, 102, 103]


# ----------------------------------------------------------------------------------------
# Stages 1 to 3: the sources, the inputs and the filter
# ----------------------------------------------------------------------------------------


def test_the_best_seller_list_of_the_week_is_the_one_written_here(raw_rows, second):
    assert second.best_sellers[THE_WEEK] == BEST
    # Every other product sold far fewer pieces in the seven days before the week than the
    # last product on the list, so the list written at the top of this file is the list.
    others = Counter(
        p.article
        for p in raw_rows["purchases"]
        if 1 <= (THE_WEEK - p.day).days <= 7 and p.article not in B.values()
    )
    assert max(others.values()) < PIECES_IN_THE_WEEK_BEFORE[14] < PIECES_IN_THE_WEEK_BEFORE[12]
    assert B[13] not in BEST and B[14] not in BEST
    # In the seven days before the short week only the products of the world of chance
    # are sold: fewer than twelve, and none of the products of this file.
    short = second.best_sellers[THE_SHORT_WEEK]
    assert 0 < len(short) < LIST_PLACES
    assert not set(short) & set(NEW_PRODUCTS)


def test_every_made_up_customer_at_a_limit_has_the_candidates_written_next_to_them(
    raw_rows, arrays, second
):
    for case in CASES:
        customer = raw_rows["added"][case.what]
        best = second.best_sellers[case.week]
        found = {
            article: candidate
            for (of_customer, article), candidate in found_by_the_job(
                gathered(arrays, case.week, [customer]), arrays[0]
            ).items()
            if of_customer == customer
        }
        # The candidates are what the three sources bring, and nothing else.
        assert set(found) == {*case.own, *case.together, *best}, case.what
        assert not set(case.own) & set(case.together), case.what
        for article, candidate in found.items():
            assert candidate.from_own == (article in case.own), case.what
            assert candidate.from_together == (article in case.together), case.what
            assert candidate.from_best_sellers == (article in best), case.what
        # Both lists are written in their order: the place is an input of the model.
        for place, article in enumerate(case.own, start=1):
            assert found[article].inputs["own_place"] == place, case.what
        for place, article in enumerate(case.together, start=1):
            assert found[article].inputs["together_place"] == place, case.what
        for article in case.not_candidates:
            assert article not in found, case.what
        for article, inputs in case.inputs.items():
            for name, value in inputs.items():
                assert found[article].inputs[name] == value, (case.what, article, name)

    # The cases reach both sides of every limit.
    assert {len(case.own) for case in CASES} >= {0, 1, 2, OWN_PRODUCTS_AT_MOST}
    assert any(len(case.before) > OWN_PRODUCTS_AT_MOST for case in CASES)
    assert {len(case.together) for case in CASES} >= {0, 1, 3, PARTNERS_OF_A_PRODUCT}
    assert {len(case.together) for case in CASES} >= {TOGETHER_PRODUCTS_AT_MOST}
    hand_written = {name for case in CASES for inputs in case.inputs.values() for name in inputs}
    assert hand_written == set(INPUT_NAMES), "every input is written down by hand somewhere"


def test_the_candidates_and_their_inputs_equal_the_second_calculation(arrays, second):
    """Every candidate of every buyer of all 40 weeks, with its 22 inputs and its sources."""
    how_many = 0
    for week in [*WEEKS_TO_LEARN_FROM, *LIST_WEEKS]:
        buyers = list(second.bought[week])
        found = found_by_the_job(gathered(arrays, week, buyers), arrays[0])
        expected = second.candidates[week]
        assert found.keys() == expected.keys(), week
        for key, candidate in expected.items():
            assert found[key] == candidate, (week, key)
        how_many += len(found)
    assert how_many > 5_000

    # The made-up world is rich enough: every source alone and with another, every input
    # filled and empty where it can be empty, and a product that the filter dropped.
    everything = [candidate for found in second.candidates.values() for candidate in found.values()]
    sources = {(c.from_own, c.from_together, c.from_best_sellers) for c in everything}
    assert sources == {
        (True, False, False),
        (False, True, False),
        (False, False, True),
        (True, False, True),
        (False, True, True),
    }
    can_be_empty = {
        "days_since_own_purchase",
        "own_place",
        "together_place",
        "best_seller_place",
        "customer_days_since_last_purchase",
    }
    for name in INPUT_NAMES:
        values = {candidate.inputs[name] for candidate in everything}
        assert len(values - {None}) > 1, name
        assert (None in values) == (name in can_be_empty), name
    assert max(c.inputs["own_place"] or 0 for c in everything) > OWN_PRODUCTS_AT_MOST
    assert max(c.inputs["together_place"] or 0 for c in everything) == TOGETHER_PRODUCTS_AT_MOST
    assert max(c.inputs["together_links"] for c in everything) > 1


def test_the_filter_drops_what_sold_nothing_in_four_weeks(raw_rows, arrays):
    """Before the filter the product is a candidate, and after it the product is gone."""
    customer = raw_rows["added"][
        "bought one product 28 days and one 29 days before the week, and nobody since"
    ]
    products, purchases = arrays
    cut_off = day_number(THE_WEEK)
    before = gather_candidates(purchases, products, cut_off, np.array([customer]))
    after = still_on_sale(before)
    articles_before = {int(products.article_ids[place]) for place in before.product}
    articles_after = {int(products.article_ids[place]) for place in after.product}
    assert articles_before - articles_after == {SOLD_29_DAYS_BEFORE}
    assert SOLD_28_DAYS_BEFORE in articles_after
    assert len(after) == len(before) - 1 == 1 + LIST_PLACES


def test_a_candidate_is_gathered_from_purchases_before_the_week_only(arrays, second):
    """Take away every purchase from the first day of a week on: the candidates stay."""
    products, purchases = arrays
    for week in (WEEKS_TO_LEARN_FROM[5], THE_WEEK, THE_SHORT_WEEK):
        cut_off = day_number(week)
        earlier = purchases.between(0, cut_off)
        cut = the_purchases(
            purchases.customer[earlier],
            products.article_ids[purchases.product[earlier]],
            purchases.day[earlier],
            products,
        )
        assert len(cut.day) < len(purchases.day) and cut.day.max() == cut_off - 1
        buyers = np.array(list(second.bought[week]), dtype=np.int64)
        whole = still_on_sale(gather_candidates(purchases, products, cut_off, buyers))
        only_earlier = still_on_sale(gather_candidates(cut, products, cut_off, buyers))
        assert found_by_the_job(only_earlier, products) == found_by_the_job(whole, products)
        assert len(whole) > 50


def test_a_purchase_of_an_unknown_product_stops_the_job(arrays):
    products, _ = arrays
    with pytest.raises(ValueError, match="a product that the products table does not have"):
        the_purchases(np.array([1]), np.array([999_999_999]), np.array([5]), products)
    with pytest.raises(ValueError, match="a product that the products table does not have"):
        the_purchases(np.array([1]), np.array([B[1] + 500]), np.array([5]), products)


# ----------------------------------------------------------------------------------------
# Stage 4: what the model learns from
# ----------------------------------------------------------------------------------------


def test_the_answers_equal_the_second_calculation(arrays, second):
    """Which candidates were bought in the week: the only thing read of the week itself."""
    products, purchases = arrays
    bought_in_all = 0
    for week in WEEKS_TO_LEARN_FROM:
        candidates = gathered(arrays, week, list(second.bought[week]))
        found = was_bought(purchases, products, day_number(week), candidates)
        expected = [
            int(products.article_ids[candidates.product[row]])
            in second.bought[week][int(candidates.buyers[candidates.customer[row]])]
            for row in range(len(candidates))
        ]
        assert found.tolist() == expected, week
        bought_in_all += int(found.sum())
    assert bought_in_all == second.facts()["training_candidates_bought"] > 500


def test_the_model_learns_from_every_bought_candidate_and_one_in_ten_of_the_others(arrays, second):
    products, purchases = arrays
    learned_from = []
    for week in WEEKS_TO_LEARN_FROM:
        cut_off = day_number(week)
        candidates = gathered(arrays, week, list(second.bought[week]))
        bought = was_bought(purchases, products, cut_off, candidates)
        chosen = to_learn_from(cut_off, candidates, products, bought)
        assert chosen[bought].all()
        learned_from += [
            (
                week,
                int(candidates.buyers[candidates.customer[row]]),
                int(products.article_ids[candidates.product[row]]),
                bool(bought[row]),
            )
            for row in np.flatnonzero(chosen)
        ]
    assert learned_from == second.learned_from
    # Far from all of the others are taken: about one in ten.
    facts = second.facts()
    others = facts["training_candidates"] - facts["training_candidates_bought"]
    taken = facts["candidates_learned_from"] - facts["training_candidates_bought"]
    assert others > 1_000 and 0.05 < taken / others < 0.15


def test_the_draw_is_the_same_in_plain_python_and_looks_like_chance():
    weeks = [0, 1, 370, 566, 100_000]
    customers = [1, 2, 3, 999, 1_371_980]
    articles = [108775015, 108775044, 600000001, 959461001]
    for week in weeks:
        found = drawn_number(week, np.repeat(customers, len(articles)), np.tile(articles, 5))
        expected = [
            drawn_in_plain_python(week, customer, article)
            for customer in customers
            for article in articles
        ]
        assert [int(number) for number in found] == expected
    # Over many candidates, about one in ten is taken, whatever the week.
    many = np.arange(1, 20_001)
    for week in (370, 566):
        taken = drawn_number(week, many, many * 7 + 100_000_000) % np.uint64(ONE_IN) == 0
        assert 0.09 < taken.mean() < 0.11
    # The same candidate in another week is another draw.
    first = drawn_number(370, many, many) % np.uint64(ONE_IN) == 0
    second_week = drawn_number(377, many, many) % np.uint64(ONE_IN) == 0
    assert 0.05 < (first & second_week).mean() / first.mean() < 0.15


def test_the_model_is_the_same_on_every_run(second):
    """The same rows in, the same model out: nothing in the training is left to chance."""
    rows = as_numbers(
        [
            second.candidates[week][customer, article]
            for week, customer, article, _ in second.learned_from
        ]
    )
    answers = np.array([bought for _, _, _, bought in second.learned_from], dtype=bool)
    assert rows.shape == (len(second.learned_from), len(INPUT_NAMES))
    again = train(rows, answers)
    assert again.num_trees() == second.model.num_trees() == TREES
    assert again.model_to_string() == second.model.model_to_string()
    # On these made-up rows the model tells some candidates apart.
    chance = second.model.predict(rows, num_threads=THREADS)
    assert len(set(np.rint(chance * 1_000_000_000).astype(np.int64).tolist())) > 50


# ----------------------------------------------------------------------------------------
# Stage 5: the twelve with the highest chance
# ----------------------------------------------------------------------------------------


def made_up_candidates(of_buyers: dict[int, list[int]], products: Products) -> Candidates:
    """Candidates without inputs, for the selector alone: buyer by buyer, their products."""
    buyers = np.array(sorted(of_buyers), dtype=np.int64)
    customer = [
        place for place, buyer in enumerate(sorted(of_buyers)) for _ in sorted(of_buyers[buyer])
    ]
    article = [article for buyer in sorted(of_buyers) for article in sorted(of_buyers[buyer])]
    nothing = np.zeros(len(article), dtype=bool)
    return Candidates(
        buyers=buyers,
        customer=np.array(customer, dtype=np.int64),
        product=np.searchsorted(products.article_ids, np.array(article, dtype=np.int64)),
        inputs=np.zeros((len(article), len(INPUT_NAMES)), dtype=np.float32),
        from_own=nothing,
        from_together=nothing,
        from_best_sellers=nothing,
    )


def test_the_selector_keeps_the_twelve_with_the_highest_chance():
    articles = np.arange(101, 121)
    nothing = np.zeros(len(articles), dtype=np.int64)
    products = the_products(articles[::-1], nothing, nothing, nothing)
    candidates = made_up_candidates(
        {
            # Fourteen candidates. Two are level at the twelfth place.
            7: list(range(101, 115)),
            # Three candidates: the list is shorter than twelve.
            8: [120, 103, 110],
            # No candidate at all.
            9: [],
        },
        products,
    )
    score = np.array(
        [
            # Buyer 7, products 101 to 114. 105 has the highest chance, 113 and 114 are
            # level at the last place of the list, and 101 has the lowest of all.
            *[10, 500, 490, 480, 900, 470, 460, 450, 440, 430, 420, 410, 300, 300],
            # Buyer 8, products 103, 110 and 120: all level.
            *[250, 250, 250],
        ]
    )
    lists = the_lists(candidates, score, products)
    assert lists.shape == (3, LIST_PLACES)
    assert lists[0].tolist() == [105, 102, 103, 104, 106, 107, 108, 109, 110, 111, 112, 113]
    # Level candidates stand in the order of their product numbers.
    assert lists[1].tolist() == [103, 110, 120] + [NO_PRODUCT] * 9
    assert lists[2].tolist() == [NO_PRODUCT] * LIST_PLACES
    # The order of the rows does not matter, only the scores.
    assert the_lists(candidates, score * 0 + 1, products)[0].tolist() == list(range(101, 113))


def test_a_chance_is_a_whole_number_of_billionths(arrays, second):
    candidates = gathered(arrays, THE_WEEK, list(second.bought[THE_WEEK]))
    found = chances(second.model, candidates)
    assert found.dtype == np.int64 and len(found) == len(candidates) > 100
    assert 0 <= found.min() and found.max() <= 1_000_000_000
    exact = second.model.predict(np.ascontiguousarray(candidates.inputs), num_threads=THREADS)
    assert np.abs(found / 1_000_000_000 - exact).max() <= 0.5e-9
    # No candidate, no chance.
    assert len(chances(second.model, candidates.only(np.zeros(len(candidates), dtype=bool)))) == 0


# ----------------------------------------------------------------------------------------
# The whole build on the test bench: the job, then the SQL
# ----------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Tried:
    """What the second calculation knows once the lists are made and can be tried."""

    # The buyers of the 12 weeks of the lists, each with all three lists.
    members: list[BuyerWeek]
    # The buyers of the 40 weeks of step 4.1, each with the two simple lists.
    of_40_weeks: list[BuyerWeek]
    # The simple list that step 4.1 named over its 40 weeks, by its number.
    to_beat: int
    second: Second
    # The day on which the job says it ran.
    run_on: date


def tried_from(purchases: list[Purchase], second: Second, run_on: date) -> Tried:
    """The buyers of the weeks of the lists with all three lists, and the list to beat.

    The two simple lists come from the second calculation of tests/test_simple_lists.py. A
    place of the ranked list holds the product and the number of its source, as the SQL
    reads it from the purchases before the week: 1 if the customer bought the product in
    the 52 weeks before, else 3 if it is a best-seller of the week, else 2.
    """
    _, of_40_weeks = simple_second_calculation(purchases)
    # The buyers of the weeks of the lists with their two simple lists. For step 4.2 those
    # weeks are 12 of the 40. For step 4.3 they are the live weeks, which come after them.
    _, of_the_list_weeks = simple_second_calculation(purchases, second.list_weeks)
    members = []
    for member in of_the_list_weeks:
        best = {article for article, _ in member.lists[BEST_SELLER_LIST]}
        ranked = tuple(
            (
                article,
                OWN_SOURCE
                if article in member.own_products
                else BEST_SELLER_SOURCE
                if article in best
                else TOGETHER_SOURCE,
            )
            for article in second.lists[member.week, member.customer]
        )
        members.append(replace(member, lists={**member.lists, RANKED: ranked}))
    assert {(member.week, member.customer) for member in members} == set(second.lists)
    # Step 4.1 names the list to beat over its 40 weeks.
    (to_beat,) = [
        row["list_order"] for row in simple_overall(of_40_weeks, 1) if row["is_the_list_to_beat"]
    ]
    return Tried(members, of_40_weeks, to_beat, second, run_on)


@pytest.fixture(scope="module")
def world(tmp_path_factory, raw_rows, second):
    """The test bench after the whole build on the made-up world, in its eight parts.

    The rule on small groups is switched off here, so that every figure can be compared.
    """
    work = tmp_path_factory.mktemp("ranked")
    database = work / "bench.duckdb"
    fill_raw_tables(
        database, raw_rows["customers"], raw_rows["products"], raw_rows["raw_purchases"]
    )
    statuses = build_with_scores(database, work)
    ((run_on,),) = rows_of(database, f"select run_on from ml.{RUN}")
    return {
        "database": database,
        "work": work,
        "statuses": statuses,
        "second": second,
        "run_on": run_on,
        "tried": tried_from(raw_rows["purchases"], second, run_on),
    }


@pytest.fixture
def bench(world):
    with duckdb.connect(str(world["database"]), read_only=True) as connection:
        yield connection


def copy_of(database: Path, folder: Path) -> Path:
    """A copy of the test bench that a test may change.

    A query of dbt names the database by the name of its file, so the copy keeps that name.
    """
    folder.mkdir(parents=True)
    shutil.copy(database, folder / database.name)
    return folder / database.name


def run_the_job(database: Path, **settings) -> list[str]:
    """Run the what-to-show job on a test bench. Returns the lines it said."""
    lines: list[str] = []
    warehouse = TestBench(database)
    try:
        assert run(warehouse, say=lines.append, **settings) == 0
    finally:
        warehouse.close()
    return lines


Lists = dict[tuple[date, int], list[int]]


def lists_in(database: Path) -> Lists:
    """The lists that the job wrote, by week and customer, place 1 first."""
    rows = rows_of(
        database,
        f"select week_start, customer_key, {', '.join(PLACES)} from ml.{LISTS} order by 1, 2",
    )
    lists = {}
    for week, customer, *places in rows:
        chosen = [article for article in places if article is not None]
        # The places are filled from the first on, without a gap.
        assert places == chosen + [None] * (LIST_PLACES - len(chosen))
        lists[week, customer] = chosen
    assert len(lists) == len(rows), "a customer has two lists for a week"
    return lists


def the_run_in(database: Path) -> dict:
    """The one row that the job wrote about its run, by the names of its columns."""
    names = list(COLUMNS[RUN])
    ((*values,),) = rows_of(database, f"select {', '.join(names)} from ml.{RUN}")
    return dict(zip(names, values, strict=True))


NOTHING_HAS_CHANGED = (
    "Nothing has changed since the last run: the same program, the same libraries, "
    "the same products, purchases and buyers. The stored tables are kept."
)
THE_TEN_CHECKS = (
    "ranked_lists_are_made_for_the_buyers",
    "ranked_lists_hold_different_products",
    "ranked_lists_show_only_products_on_sale",
    "ranked_lists_come_from_their_sources",
    "ranked_lists_weekly_adds_up",
    "ranked_lists_tables_fit_together",
    "ranked_lists_by_place_fit_the_hits",
    "ranked_lists_by_source_fit_the_lists",
    "the_ranked_list_model_learned_only_from_earlier_weeks",
    "ranked_list_inputs_are_complete",
)


def test_everything_builds_and_every_check_passes(world):
    statuses = world["statuses"]
    assert {name for name, status in statuses.items() if status not in ("success", "pass")} == set()
    assert len(RANKED_LISTS.tables) == 7
    for table in RANKED_LISTS.tables:
        assert statuses[table.name] == "success"
    for check in THE_TEN_CHECKS:
        assert statuses[check] == "pass"
    assert {path.stem for path in (DBT_PROJECT / "tests").glob("*rank*.sql")} == set(THE_TEN_CHECKS)


def test_the_tables_of_the_job_are_the_ones_dbt_expects(bench):
    """dbt/models/ml/sources.yml describes the tables in words. COLUMNS declares them."""
    file = DBT_PROJECT / "models" / "ml" / "sources.yml"
    described = {
        table["name"]: [column["name"] for column in table["columns"]]
        for table in yaml.safe_load(file.read_text(encoding="utf-8"))["sources"][0]["tables"]
    }
    assert (
        set(TABLES)
        == set(COLUMNS)
        == {"recommendations", "recommendation_inputs", "recommendation_run"}
    )
    for name, columns in COLUMNS.items():
        assert described[name] == list(columns)
    assert list(COLUMNS[LISTS]) == ["week_start", "customer_key", *PLACES]
    assert PLACES[0] == "product_01" and PLACES[-1] == "product_12" and len(PLACES) == LIST_PLACES
    kinds = {"BIGINT": "int64", "VARCHAR": "string", "DATE": "date32[day]"}
    for name, columns in COLUMNS.items():
        built = bench.execute(
            "select column_name, data_type from information_schema.columns "
            f"where table_schema = 'ml' and table_name = '{name}' order by ordinal_position"
        ).fetchall()
        assert [(column, kinds[kind]) for column, kind in built] == [
            (column, str(kind)) for column, kind in columns.items()
        ]
    # The program of the job is the three files of its folder that do something.
    folder = Path(rank_products.__file__).parent
    assert {path.name for path in folder.glob("*.py")} - {"__init__.py"} == set(THE_PROGRAM)
    assert Path(pipeline.__file__).parent == Path(plan.__file__).parent == folder


def test_the_job_reads_the_purchases_before_the_last_week_of_the_lists_and_no_other(
    world, raw_rows, tmp_path
):
    """What reaches the job: every product, every earlier purchase, and who bought when."""
    warehouse = TestBench(copy_of(world["database"], tmp_path / "copy"))
    lines: list[str] = []
    try:
        products = read_products(warehouse)
        purchases = read_purchases(warehouse, products, first_day_not_read(WEEKS), lines.append)
        buyers = read_buyers(warehouse, tuple(LIST_WEEKS), lines.append)
    finally:
        warehouse.close()
    assert products.article_ids.tolist() == sorted(int(row[0]) for row in raw_rows["products"])
    expected = sorted(
        (p.customer, p.article, day_number(p.day))
        for p in raw_rows["purchases"]
        if p.day < LIST_WEEKS[-1]
    )
    found = sorted(
        zip(
            purchases.customer.tolist(),
            products.article_ids[purchases.product].tolist(),
            purchases.day.tolist(),
            strict=True,
        )
    )
    assert found == expected and len(found) > 10_000
    # Nothing from the first day of the last week of the lists on, though there is plenty.
    assert int(purchases.day.max()) == day_number(LIST_WEEKS[-1]) - 1
    assert sum(1 for p in raw_rows["purchases"] if p.day >= LIST_WEEKS[-1]) > 1_000
    # The rows are in the order of the days.
    assert (np.diff(purchases.day) >= 0).all()
    # Who bought in each week of the lists, and nothing about what they bought.
    assert {week: found.tolist() for week, found in buyers.items()} == {
        week: list(world["second"].bought[week]) for week in LIST_WEEKS
    }
    assert len(lines) == 2


def test_the_lists_of_the_job_equal_the_second_calculation(world):
    """Every list of every buyer of the 12 weeks, product by product and place by place."""
    found, expected = lists_in(world["database"]), world["second"].lists
    assert found.keys() == expected.keys()
    for key, chosen in expected.items():
        assert found[key] == chosen, key
    assert len(found) > 250
    # A list holds different products, and it is shorter than twelve only where the buyer
    # has fewer candidates. Then it holds every one of them.
    second = world["second"]
    for (week, customer), chosen in found.items():
        candidates = {article for of, article in second.candidates[week] if of == customer}
        assert len(set(chosen)) == len(chosen) == min(LIST_PLACES, len(candidates))
        assert set(chosen) <= candidates
    assert {len(chosen) for chosen in found.values()} >= {5, 7, LIST_PLACES}
    # Every week of the lists has buyers, and nobody else has a list.
    assert {week for week, _ in found} == set(LIST_WEEKS)


def test_the_job_says_what_the_model_learned_from(world):
    written, expected = the_run_in(world["database"]), world["second"].facts()
    for name, value in expected.items():
        assert written[name] == value, name
    assert written["run_on"] == world["run_on"] and isinstance(written["run_on"], date)
    for library in LIBRARIES:
        version = importlib.metadata.version(library)
        assert written[f"version_of_{library}"] == f"{library} {version}"
    assert set(written) == {
        *expected,
        "run_on",
        "recipe_fingerprint",
        "inputs_fingerprint",
        *(f"version_of_{library}" for library in LIBRARIES),
    }
    assert written["recipe_fingerprint"] == rank_products.code_of_the_job()


def test_what_the_model_uses_is_written_down(world):
    model = world["second"].model
    found = rows_of(
        world["database"],
        "select input_order, input_name, group_order, group_name, splits, gain "
        f"from ml.{MODEL_INPUTS} order by input_order",
    )
    splits = model.feature_importance(importance_type="split")
    gain = model.feature_importance(importance_type="gain")
    assert found == [
        (
            order,
            # In words, as a page shows it.
            name.replace("_", " "),
            GROUPS.index(INPUTS[name]) + 1,
            INPUTS[name],
            int(splits[order - 1]),
            int(round(float(gain[order - 1]))),
        )
        for order, name in enumerate(INPUT_NAMES, start=1)
    ]
    assert model.feature_name() == list(INPUT_NAMES)
    # On these made-up rows the model uses several inputs, and some not at all.
    assert sum(1 for row in found if row[4] > 0) > 3


def test_the_best_sellers_of_the_job_are_those_of_step_4_1(bench, world):
    """Python and SQL make the same best-seller list for every week of the lists."""
    found: dict[date, list[int]] = defaultdict(list)
    for week, _, article in bench.execute(
        "select week_start, place, article_id from marts.fct_best_sellers order by 1, 2"
    ).fetchall():
        found[week].append(article)
    for week in [*WEEKS_TO_LEARN_FROM, *LIST_WEEKS]:
        assert found[week] == world["second"].best_sellers[week], week


def test_a_short_list_holds_every_candidate_whatever_the_model_thinks(world, raw_rows):
    """In the short week a partner that is no best-seller stands on the list for sure."""
    second = world["second"]
    best = second.best_sellers[THE_SHORT_WEEK]
    customer = raw_rows["added"]["bought a product whose partner is no best-seller"]
    places = rows_of(world["database"], finished_query(world["work"], "int_ranked_list_places"))
    of_customer = {
        article: (source, bought)
        for week, of, _, article, source, bought in places
        if (week, of) == (THE_SHORT_WEEK, customer)
    }
    assert set(of_customer) == {XS, YS, *best} and len(of_customer) < LIST_PLACES
    # The own product, the partner that the customer then bought, and the best-sellers.
    assert of_customer[XS] == (OWN_SOURCE, False)
    assert of_customer[YS] == (TOGETHER_SOURCE, True)
    assert {of_customer[article] for article in best} == {(BEST_SELLER_SOURCE, False)}
    # The product that was sold for the first time in the week is on no list of the week.
    assert not [row for row in places if row[0] == THE_SHORT_WEEK and row[3] == LATE]
    # The customer without an own product bought the partner too, and no source brought it.
    other = raw_rows["added"]["bought nothing before the short week"]
    assert sorted(second.lists[THE_SHORT_WEEK, other]) == sorted(best)


# ----------------------------------------------------------------------------------------
# The job runs again only when something has changed, and its log names no result
# ----------------------------------------------------------------------------------------

# The lines of the log, with every number replaced by N.
ALLOWED_LINES = [
    r"The ranked list: the model learns from the buyers of N weeks, N-N-N to N-N-N, and then "
    r"makes a list for every buyer of the N weeks from N-N-N\.",
    r"Read N products and N purchases from before N-N-N in N seconds",
    r"Read who bought in N weeks of the lists: N buyers, in N seconds",
    r"Gathered the candidates of N weeks to learn from in N seconds: N buyers, N candidates",
    r"The model learned in N seconds",
    r"Made N lists for N weeks in N seconds\. The lists are fixed now\.",
    r"Wrote N tables to the dataset ml in N seconds\. The whole job took N minutes\.",
]
A_NUMBER = r"[0-9]+(?:,[0-9]{3})*"


def test_a_second_run_does_nothing_and_a_forced_run_writes_the_same(world, tmp_path):
    database = world["database"]
    copy = copy_of(database, tmp_path / "copy")
    everything = [f"select * from ml.{table} order by all" for table in TABLES]
    before = [rows_of(copy, query) for query in everything]
    # Nothing has changed since the build: the job says so and writes nothing.
    assert run_the_job(copy) == [NOTHING_HAS_CHANGED]
    assert [rows_of(copy, query) for query in everything] == before
    # Told to run again, it makes the same lists: the same code stands for all of them.
    lines = run_the_job(copy, run_again=True, today=date(2027, 1, 2))
    assert len(lines) == len(ALLOWED_LINES)
    assert lists_in(copy) == lists_in(database)
    again, first = the_run_in(copy), the_run_in(database)
    assert again["run_on"] == date(2027, 1, 2)
    assert {**again, "run_on": first["run_on"]} == first
    assert rows_of(copy, everything[1]) == before[1]

    # A run that was cut short left no row about itself: the next one starts over.
    with duckdb.connect(str(copy)) as connection:
        connection.execute(f"delete from ml.{RUN}")
    assert len(run_the_job(copy)) == len(ALLOWED_LINES)
    # And so does a run after a table of the job is gone.
    with duckdb.connect(str(copy)) as connection:
        connection.execute(f"drop table ml.{MODEL_INPUTS}")
    assert len(run_the_job(copy)) == len(ALLOWED_LINES)
    assert lists_in(copy) == lists_in(database)


def test_the_log_of_the_job_says_nothing_about_how_good_the_list_is(world, tmp_path):
    copy = copy_of(world["database"], tmp_path / "copy")
    lines = run_the_job(copy, run_again=True)
    shapes = [re.sub(A_NUMBER, "N", line) for line in lines]
    # Each line is there once, in this order: the lists are fixed before anything is written.
    assert len(shapes) == len(ALLOWED_LINES)
    for shape, allowed in zip(shapes, ALLOWED_LINES, strict=True):
        assert re.fullmatch(allowed, shape), shape
    # The job knows two numbers that say something about the lists: how many candidates of
    # the weeks to learn from were bought, and how many it learned from, which is the first
    # number plus a tenth of the rest. Neither is in the log.
    facts = world["second"].facts()
    numbers = {
        int(number.replace(",", "")) for line in lines for number in re.findall(A_NUMBER, line)
    }
    assert facts["training_candidates"] in numbers and facts["lists"] in numbers
    assert facts["training_candidates_bought"] not in numbers
    assert facts["candidates_learned_from"] not in numbers
    # And it could not say how many products of a list were bought: it never read that.
    for word in ("hit", "found", "share", "better", "worse", "ahead", "%"):
        assert not [line for line in lines if word in line.lower()], word


def test_the_job_from_the_command_line(world, tmp_path, monkeypatch, capsys):
    copy = copy_of(world["database"], tmp_path / "copy")
    monkeypatch.setenv("RETAIL_TEST_BENCH", str(copy))
    assert rank_products.main(["--target", "test_bench"]) == 0
    assert capsys.readouterr().out == NOTHING_HAS_CHANGED + "\n"
    assert rank_products.main(["--target", "test_bench", "--run-again"]) == 0
    assert "The lists are fixed now." in capsys.readouterr().out

    # Without a products table worth the name the job stops and says why.
    with duckdb.connect(str(copy)) as connection:
        connection.execute("delete from marts.dim_articles")
    assert rank_products.main(["--target", "test_bench"]) == 1
    said = capsys.readouterr().out.splitlines()
    assert said[-1] == "Stopped: The products table is empty."
    # It says what it is about to do, and then that it stopped. Nothing else.
    assert len(said) == 2 and said[0].startswith("The ranked list: the model learns from")


def test_the_job_stops_when_it_is_handed_a_purchase_it_must_not_read(world, tmp_path, monkeypatch):
    """A guard behind the query: a day from the last week of the lists on stops the job."""
    copy = copy_of(world["database"], tmp_path / "copy")
    # The query is made to ask for one week more than it may.
    asked = rank_products.purchases_before

    def one_week_more(marts: str, day_not_read: date) -> str:
        return asked(marts, day_not_read + timedelta(weeks=1))

    monkeypatch.setattr(rank_products, "purchases_before", one_week_more)
    warehouse = TestBench(copy)
    try:
        with pytest.raises(JobError, match="from a day that the job must not read"):
            run(warehouse, say=lambda line: None, run_again=True)
    finally:
        warehouse.close()


# ----------------------------------------------------------------------------------------
# The first day of a week is a cut-off date
# ----------------------------------------------------------------------------------------


def up_to(lists: Lists, day: date) -> Lists:
    return {key: chosen for key, chosen in lists.items() if key[0] <= day}


def test_no_list_changes_when_what_is_bought_from_the_first_day_of_its_week_on_changes(
    world, tmp_path
):
    """Change every purchase from the first day of a week on, and make the lists again.

    Every list of that week and of the weeks before it has to stay as it was. If a list had
    used a purchase from the first day of its week or later, it would now be another one.
    """
    database = world["database"]
    changed = with_other_purchases_from(database, tmp_path / "changed" / database.name, THE_WEEK)
    # The job sees that the purchases it reads are not the same, and runs.
    assert len(run_the_job(changed)) == len(ALLOWED_LINES)
    before, after = lists_in(database), lists_in(changed)
    assert after.keys() == before.keys()
    assert up_to(after, THE_WEEK) == up_to(before, THE_WEEK)
    assert len(up_to(before, THE_WEEK)) > 100
    # The model learned from the weeks before the weeks of the lists: nothing there changed.
    learned = ("training_candidates", "training_candidates_bought", "candidates_learned_from")
    assert [the_run_in(changed)[name] for name in learned] == [
        the_run_in(database)[name] for name in learned
    ]

    # The other way round, so that the change is seen where it should be. In the week after,
    # the one product that everybody bought in the changed week is the only best-seller,
    # and it stands on every list.
    next_week = THE_WEEK + timedelta(weeks=1)
    of_next_week = {key: chosen for key, chosen in after.items() if key[0] == next_week}
    assert len(of_next_week) > 10
    assert all(NEVER_SOLD in chosen for chosen in of_next_week.values())
    assert not any(NEVER_SOLD in chosen for chosen in before.values())


def test_the_job_reads_nothing_from_the_last_week_of_the_lists_on(world, tmp_path):
    """Change what is bought in the last week of the lists, and remove the live weeks.

    The job does not even run: what it reads is the same as before. Made to run, it writes
    the same lists.
    """
    database = world["database"]
    last = LIST_WEEKS[-1]
    changed = with_other_purchases_from(database, tmp_path / "changed" / database.name, last)
    with duckdb.connect(str(changed)) as connection:
        connection.execute(
            "delete from marts.fct_purchases where purchase_date >= ?", [FIRST_LIVE_DAY]
        )
        connection.execute(
            "delete from marts.fct_customer_week where week_start >= ?", [FIRST_LIVE_DAY]
        )
    live = "select count(*) from marts.fct_purchases where purchase_date >= ?"
    with duckdb.connect(str(database), read_only=True) as connection:
        assert connection.execute(live, [FIRST_LIVE_DAY]).fetchone()[0] > 1_000
    with duckdb.connect(str(changed), read_only=True) as connection:
        assert connection.execute(live, [FIRST_LIVE_DAY]).fetchone() == (0,)
        assert connection.execute(
            "select count(distinct article_id) from marts.fct_purchases where purchase_date >= ?",
            [last],
        ).fetchone() == (1,)

    assert run_the_job(changed) == [NOTHING_HAS_CHANGED]
    assert len(run_the_job(changed, run_again=True)) == len(ALLOWED_LINES)
    assert lists_in(changed) == lists_in(database)
    again, first = the_run_in(changed), the_run_in(database)
    assert {**again, "run_on": first["run_on"]} == first


def test_a_job_that_looks_ahead_is_noticed(world, raw_rows, tmp_path, monkeypatch):
    """Make the job look a week ahead on purpose, and every guard has to notice.

    The faulty job gathers the candidates of a week from what is known seven days later: the
    purchases of the week itself count as purchases before it.
    """
    database, second = world["database"], world["second"]

    def a_week_later(purchases, products, cut_off, buyers):
        return gather_candidates(purchases, products, cut_off + 7, buyers)

    monkeypatch.setattr(rank_products, "gather_candidates", a_week_later)
    faulty = copy_of(database, tmp_path / "faulty")
    run_the_job(faulty, run_again=True)
    found = lists_in(faulty)

    # The second calculation in Python does not agree with the faulty lists.
    assert lists_in(database) == second.lists
    assert found != second.lists
    # A customer bought a product in the short week that was never sold before it. The
    # faulty list of that week holds it.
    customer = raw_rows["added"]["bought a product whose partner is no best-seller"]
    assert LATE in found[THE_SHORT_WEEK, customer]
    assert LATE not in second.lists[THE_SHORT_WEEK, customer]

    # The test on made-up rows: when what is bought from the first day of a week on
    # changes, a list of that week changes with it.
    changed = with_other_purchases_from(
        faulty, tmp_path / "changed" / database.name, THE_SHORT_WEEK
    )
    run_the_job(changed, run_again=True)
    assert up_to(lists_in(changed), THE_SHORT_WEEK) != up_to(found, THE_SHORT_WEEK)

    # The checks in dbt, which also run on the real data at every build. The product that
    # was first sold in the week comes from no source, and it was not on sale before.
    checks = "ranked_lists_come_from_their_sources ranked_lists_show_only_products_on_sale"
    statuses = run_dbt("test", faulty, tmp_path, select=checks)
    assert {check: statuses[check] for check in checks.split()} == dict.fromkeys(
        checks.split(), "fail"
    )
    # On the lists of the honest job both pass.
    assert world["statuses"]["ranked_lists_come_from_their_sources"] == "pass"
    assert world["statuses"]["ranked_lists_show_only_products_on_sale"] == "pass"


# ----------------------------------------------------------------------------------------
# The seven result tables, worked out a second time
# ----------------------------------------------------------------------------------------


def expected_overall(tried: Tried, smallest_group: int) -> list[dict]:
    in_weeks = by(tried.members, lambda member: member.week)
    expected = []
    for list_order, name in enumerate(ranked_lists.LISTS, start=1):
        found = figures(tried.members, list_order)
        buyers_shown = may_be_shown(found.buyers, smallest_group)
        hits_shown = buyers_shown and may_be_shown(found.with_a_hit, smallest_group)
        # In how many weeks more buyers had a hit on this list than on the list to beat.
        ahead = sum(
            1
            for members in in_weeks.values()
            if figures(members, list_order).with_a_hit > figures(members, tried.to_beat).with_a_hit
        )
        expected.append(
            {
                "list_order": list_order,
                "list_name": name,
                "weeks": len(tried.second.list_weeks),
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
                "is_the_list_to_beat": list_order == tried.to_beat,
                "weeks_ahead_of_the_list_to_beat": (None if list_order == tried.to_beat else ahead),
            }
        )
    return expected


def expected_weekly(tried: Tried, smallest_group: int) -> list[dict]:
    in_weeks = by(tried.members, lambda member: member.week)
    expected = []
    for week in tried.second.list_weeks:
        for list_order, name in enumerate(ranked_lists.LISTS, start=1):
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


def expected_by_own_products(tried: Tried, smallest_group: int) -> list[dict]:
    by_number = by(tried.members, lambda member: member.own_products_on_the_list)
    expected = []
    for list_order, name in enumerate(ranked_lists.LISTS, start=1):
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
                        divided(found.buyers, len(tried.members)) if buyers_shown else None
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


def expected_by_place(tried: Tried, smallest_group: int) -> list[dict]:
    everybody = len(tried.members)
    buyers_shown = may_be_shown(everybody, smallest_group)
    expected = []
    for list_order, name in enumerate(ranked_lists.LISTS, start=1):
        bought = Counter(
            place for member in tried.members for place, _, _ in member.hits(list_order)
        )
        for place in range(1, LIST_PLACES + 1):
            hits_shown = buyers_shown and may_be_shown(bought[place], smallest_group)
            expected.append(
                {
                    "list_order": list_order,
                    "list_name": name,
                    "place": place,
                    "customer_weeks": everybody if buyers_shown else None,
                    "customer_weeks_that_bought_it": bought[place] if hits_shown else None,
                    "share_that_bought_it": (
                        divided(bought[place], everybody) if hits_shown else None
                    ),
                }
            )
    return expected


def expected_by_source(tried: Tried, smallest_group: int) -> list[dict]:
    """What the ranked list is made of: the source of the product at each place."""
    everybody = len(tried.members)
    lists_shown = may_be_shown(everybody, smallest_group)
    with_the_source: Counter = Counter()
    bought: Counter = Counter()
    for member in tried.members:
        for place, (article, source) in enumerate(member.lists[RANKED], start=1):
            with_the_source[source, place] += 1
            if article in member.bought:
                bought[source, place] += 1
    expected = []
    for source_order, name in enumerate(ranked_lists.SOURCES, start=1):
        for place in range(1, LIST_PLACES + 1):
            lists = with_the_source[source_order, place]
            bought_it = bought[source_order, place]
            source_shown = lists_shown and may_be_shown(lists, smallest_group)
            hits_shown = source_shown and may_be_shown(bought_it, smallest_group)
            expected.append(
                {
                    "source_order": source_order,
                    "source_name": name,
                    "place": place,
                    "customer_weeks": everybody if lists_shown else None,
                    "customer_weeks_with_the_source": lists if source_shown else None,
                    "share_of_customer_weeks": (
                        divided(lists, everybody) if source_shown else None
                    ),
                    "customer_weeks_that_bought_it": bought_it if hits_shown else None,
                    # Where the source has no product at the place, there is no share.
                    "share_that_bought_it": divided(bought_it, lists) if hits_shown else None,
                }
            )
    return expected


def expected_inputs(tried: Tried, smallest_group: int) -> list[dict]:
    """What the model of the second calculation uses. No count of customers is in it."""
    model = tried.second.model
    splits = [int(number) for number in model.feature_importance(importance_type="split")]
    gain = [
        int(round(float(number))) for number in model.feature_importance(importance_type="gain")
    ]
    return [
        {
            "input_order": order,
            "input_name": name.replace("_", " "),
            "group_order": GROUPS.index(INPUTS[name]) + 1,
            "group_name": INPUTS[name],
            "splits": splits[order - 1],
            "share_of_splits": divided(splits[order - 1], sum(splits)),
            "gain": gain[order - 1],
            "share_of_gain": divided(gain[order - 1], sum(gain)),
        }
        for order, name in enumerate(INPUT_NAMES, start=1)
    ]


def expected_model(tried: Tried, smallest_group: int) -> list[dict]:
    """The one row about the model. The table applies no rule on small groups."""
    facts = tried.second.facts()
    return [
        {
            "model": facts["model"],
            "trees": facts["trees"],
            "first_training_week": facts["first_training_week"],
            "last_training_week": facts["last_training_week"],
            "training_weeks": len(tried.second.weeks_to_learn_from),
            "training_customer_weeks": facts["training_customer_weeks"],
            "training_candidates": facts["training_candidates"],
            "training_candidates_bought": facts["training_candidates_bought"],
            "candidates_learned_from": facts["candidates_learned_from"],
            "first_list_week": facts["first_list_week"],
            "last_list_week": facts["last_list_week"],
            "list_weeks": len(tried.second.list_weeks),
            "customer_weeks_with_a_list": facts["lists"],
            "candidates_of_the_lists": facts["candidates_of_the_lists"],
            "lists_fingerprint": facts["lists_fingerprint"],
            "run_on": tried.run_on,
            **{
                f"version_of_{library}": f"{library} {importlib.metadata.version(library)}"
                for library in LIBRARIES
            },
        }
    ]


EXPECTED = {
    "ranked_lists": expected_overall,
    "ranked_lists_weekly": expected_weekly,
    "ranked_lists_by_own_products": expected_by_own_products,
    "ranked_lists_by_place": expected_by_place,
    "ranked_lists_by_source": expected_by_source,
    "ranked_lists_inputs": expected_inputs,
    "ranked_lists_model": expected_model,
}


def test_the_names_and_the_weeks_are_the_ones_of_the_sql(world, bench):
    assert set(EXPECTED) == {table.name for table in RANKED_LISTS.tables}
    # The two simple lists keep their names and numbers, and the ranked list is the third.
    assert ranked_lists.LISTS == (*simple_lists.LISTS, RANKED_LIST)
    assert (BEST_SELLER_LIST, BUY_AGAIN_LIST, RANKED) == (1, 2, 3) == THE_THREE_LISTS
    assert ranked_lists.LISTS == (BEST_SELLERS, BUY_AGAIN, "Ranked list")
    assert bench.execute(
        "select list_order, list_name from reporting.ranked_lists order by 1"
    ).fetchall() == list(enumerate(ranked_lists.LISTS, start=1))
    assert ranked_lists.SOURCES == (BOUGHT_BEFORE, BOUGHT_TOGETHER, FROM_THE_BEST_SELLERS)
    assert (OWN_SOURCE, TOGETHER_SOURCE, BEST_SELLER_SOURCE) == (1, 2, 3)
    assert bench.execute(
        "select distinct source_order, source_name from reporting.ranked_lists_by_source order by 1"
    ).fetchall() == list(enumerate(ranked_lists.SOURCES, start=1))
    # The names of the inputs and of their groups, as a page shows them.
    assert bench.execute(
        "select distinct group_order, group_name from reporting.ranked_lists_inputs order by 1"
    ).fetchall() == list(enumerate(GROUPS, start=1))
    # The weeks of the lists in SQL are those of the plan in Python.
    weeks = rows_of(world["database"], finished_query(world["work"], "int_ranked_list_weeks"))
    assert sorted(week for (week,) in weeks) == LIST_WEEKS


def test_the_lists_as_the_sql_reads_them_equal_the_second_calculation(world):
    """The job writes a list as one row with twelve columns. The SQL turns it into places."""
    found = rows_of(world["database"], finished_query(world["work"], "int_ranked_lists"))
    expected = [
        (week, customer, place, article)
        for (week, customer), chosen in world["second"].lists.items()
        for place, article in enumerate(chosen, start=1)
    ]
    assert sorted(found) == sorted(expected) and len(found) > 2_500


def test_the_hits_and_the_sources_equal_the_second_calculation(world):
    """Which products of a ranked list were bought, and where each product comes from."""
    members = world["tried"].members
    places = rows_of(world["database"], finished_query(world["work"], "int_ranked_list_places"))
    expected = sorted(
        (member.week, member.customer, place, article, source, article in member.bought)
        for member in members
        for place, (article, source) in enumerate(member.lists[RANKED], start=1)
    )
    assert sorted(places) == expected
    hits = rows_of(world["database"], finished_query(world["work"], "int_ranked_list_hits"))
    assert sorted(hits) == sorted(
        (member.week, member.customer, place, article)
        for member in members
        for place, article, _ in member.hits(RANKED)
    )
    # Every source is on a list, and of every source a product was bought and one was not.
    assert {(source, bought) for _, _, _, _, source, bought in expected} == {
        (source, bought)
        for source in (OWN_SOURCE, TOGETHER_SOURCE, BEST_SELLER_SOURCE)
        for bought in (True, False)
    }
    # The job's own word on a source agrees with what the SQL reads from the purchases,
    # wherever the two can be compared: a product that only "Bought together" brought.
    second = world["second"]
    for week, customer, _, article, source, _ in expected:
        candidate = second.candidates[week][customer, article]
        if source == TOGETHER_SOURCE:
            assert candidate.from_together and not candidate.from_best_sellers
        if source == BEST_SELLER_SOURCE:
            assert candidate.from_best_sellers and not candidate.from_own


def test_what_each_list_did_for_each_buyer_equals_the_second_calculation(world):
    found = rows_of(world["database"], finished_query(world["work"], "int_ranked_list_results"))
    expected = []
    for member in world["tried"].members:
        for list_order in THE_THREE_LISTS:
            hits = member.hits(list_order)
            parts = member.precision(list_order) * PRECISION_SCALE**2
            assert parts.denominator == 1, "27,720 times 27,720 makes every value a whole number"
            expected.append(
                (
                    member.customer,
                    member.week,
                    list_order,
                    len(member.bought),
                    len(hits),
                    int(parts),
                )
            )
    assert sorted(found) == sorted(expected)
    # The measure of the competition tells the lists apart in this world.
    assert len({row[5] for row in expected}) > 20


@pytest.mark.parametrize("table", RANKED_LISTS.tables, ids=lambda table: table.name)
def test_a_result_table_equals_the_second_calculation(world, bench, table):
    expected = EXPECTED[table.name](world["tried"], 1)
    assert_same(built_table(bench, table.name, ", ".join(table.keys)), expected)


def test_the_result_tables_have_the_rows_their_files_promise(world):
    tried = world["tried"]
    lists, sources = len(ranked_lists.LISTS), len(ranked_lists.SOURCES)
    overall = {row["list_order"]: row for row in expected_overall(tried, 1)}
    weekly = expected_weekly(tried, 1)
    by_own = expected_by_own_products(tried, 1)
    by_place = expected_by_place(tried, 1)
    by_source = expected_by_source(tried, 1)
    assert len(overall) == lists == 3
    assert len(weekly) == len(LIST_WEEKS) * lists == 36
    assert len(by_own) == lists * (LIST_PLACES + 1) == 39
    assert len(by_place) == lists * LIST_PLACES == 36
    assert len(by_source) == sources * LIST_PLACES == 36
    assert len(expected_inputs(tried, 1)) == len(INPUT_NAMES) == 22
    assert len(expected_model(tried, 1)) == 1

    # The weeks add up to the whole, and so do the numbers of own products.
    for list_order in THE_THREE_LISTS:
        for rows in (weekly, by_own):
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
                for row in by_place
                if row["list_order"] == list_order
            )
            == overall[list_order]["bought_products_on_the_list"]
        )
    # All three lists are tried on the same buyers.
    assert len({overall[list_order]["customer_weeks"] for list_order in THE_THREE_LISTS}) == 1
    assert len({overall[list_order]["bought_products"] for list_order in THE_THREE_LISTS}) == 1
    assert overall[RANKED]["customer_weeks"] == len(tried.second.lists) > 250

    # The rows of the two simple lists are those of step 4.1 for the 12 weeks.
    simple = [row for row in simple_weekly(tried.of_40_weeks, 1) if row["week_start"] in LIST_WEEKS]
    assert [row for row in weekly if row["list_order"] != RANKED] == simple
    assert len(simple) == 2 * len(LIST_WEEKS)

    # Step 4.1 names the list to beat, over its 40 weeks. In this world it is "Buy again".
    assert tried.to_beat == BUY_AGAIN_LIST
    assert [row["is_the_list_to_beat"] for row in overall.values()] == [False, True, False]
    assert overall[BUY_AGAIN_LIST]["weeks_ahead_of_the_list_to_beat"] is None
    for list_order in (BEST_SELLER_LIST, RANKED):
        assert 0 <= overall[list_order]["weeks_ahead_of_the_list_to_beat"] <= len(LIST_WEEKS)

    # A buyer without an own product has only the best-sellers as candidates. So the
    # ranked list holds the products of the best-seller list, in the order of the model:
    # the same hits, and only the measure that looks at the order can differ.
    without = {row["list_order"]: row for row in by_own if row["own_products_on_the_list"] == 0}
    assert without[RANKED]["customer_weeks"] > 0
    for name in ("customer_weeks", "customer_weeks_with_a_hit", "bought_products_on_the_list"):
        assert len({without[list_order][name] for list_order in THE_THREE_LISTS}) == 1

    # Each place of a ranked list holds a product of exactly one source.
    longer_than = Counter()
    for chosen in tried.second.lists.values():
        for place in range(1, len(chosen) + 1):
            longer_than[place] += 1
    for place in range(1, LIST_PLACES + 1):
        of_the_place = [row for row in by_source if row["place"] == place]
        assert (
            sum(row["customer_weeks_with_the_source"] for row in of_the_place) == longer_than[place]
        )
        assert {row["customer_weeks"] for row in of_the_place} == {len(tried.second.lists)}
    # And the hits by source are the hits by place.
    for place in range(1, LIST_PLACES + 1):
        assert sum(
            row["customer_weeks_that_bought_it"] for row in by_source if row["place"] == place
        ) == next(
            row["customer_weeks_that_bought_it"]
            for row in by_place
            if row["list_order"] == RANKED and row["place"] == place
        )
    # In this world every source reaches the lists, and a product of each was bought.
    for source_order in (OWN_SOURCE, TOGETHER_SOURCE, BEST_SELLER_SOURCE):
        of_the_source = [row for row in by_source if row["source_order"] == source_order]
        assert sum(row["customer_weeks_with_the_source"] for row in of_the_source) > 0
        assert sum(row["customer_weeks_that_bought_it"] for row in of_the_source) > 0
    # Some lists are short, so the last places hold fewer products than the first.
    assert longer_than[LIST_PLACES] < longer_than[1] == len(tried.second.lists)


# The smallest group of the real tables, and one that no count of this made-up world reaches.
NO_COUNT_IS_THAT_LARGE = 1_000
# The tables of both steps of stage 4 that leave small groups empty. Two checks compare the
# tables of this step with those of step 4.1, so all of them are built with the same rule.
THE_SIMPLE_TABLES = [table.name for table in SIMPLE_LISTS.tables]
THE_SEVEN_TABLES = [table.name for table in RANKED_LISTS.tables]
# The two tables about the model hold no count of buyers that the rule could leave empty.
WITHOUT_THE_RULE = ("ranked_lists_inputs", "ranked_lists_model")
# One check of step 4.3 reads a table of step 4.1 as well, to see which list is the list to
# beat. It belongs to the tables of step 4.3, which are not built again here:
# tests/test_judged_lists.py builds them with the rule on small groups and runs this check.
A_CHECK_OF_STEP_4_3 = "judged_lists_tables_fit_together"


@pytest.mark.parametrize("smallest_group", [SMALLEST_GROUP, NO_COUNT_IS_THAT_LARGE])
def test_the_seven_tables_equal_the_second_calculation_with_small_groups_left_empty(
    world, tmp_path, smallest_group
):
    """Build the result tables once more, with the rule on small groups switched on.

    With ten, the smallest group of the real tables, four of the tables have counts on both
    sides of the rule in this world. The table over all weeks has counts in the hundreds.
    So the tables are also built with a smallest group of a thousand, which no count of
    this world reaches: then every count but a zero is left empty.
    """
    copy = copy_of(world["database"], tmp_path / "rule")
    names = [*THE_SIMPLE_TABLES, *THE_SEVEN_TABLES]
    statuses = run_dbt(
        "build",
        copy,
        tmp_path,
        smallest_group,
        select=" ".join(names),
        exclude=A_CHECK_OF_STEP_4_3,
    )
    assert {name for name, status in statuses.items() if status not in ("success", "pass")} == set()
    # All tables were built again, and their checks ran with the same smallest group.
    for name in names:
        assert statuses[name] == "success"
    for check in (
        "simple_lists_weekly_adds_up",
        "simple_lists_tables_fit_together",
        "simple_lists_by_place_fit_the_hits",
        "ranked_lists_weekly_adds_up",
        "ranked_lists_tables_fit_together",
        "ranked_lists_by_place_fit_the_hits",
        "ranked_lists_by_source_fit_the_lists",
    ):
        assert statuses[check] == "pass"

    tried = world["tried"]
    with duckdb.connect(str(copy), read_only=True) as connection:
        for table in RANKED_LISTS.tables:
            expected = EXPECTED[table.name](tried, smallest_group)
            assert_same(built_table(connection, table.name, ", ".join(table.keys)), expected)
            answer = connection.execute(f"select * from reporting.{table.name}")
            columns = [column[0] for column in answer.description]
            rows = answer.fetchall()
            if table.name == "ranked_lists_model" and smallest_group == NO_COUNT_IS_THAT_LARGE:
                # This table applies no rule: on the real data its counts are in the
                # hundreds of thousands. The rules for a public log stand behind it all the
                # same, and they would not let a count below the smallest group through.
                with pytest.raises(AnswersError, match="counts fewer than 1000 customers"):
                    check_table(table, columns, rows, smallest_group)
            else:
                # The rules for a public log find no count of 1 to 9 customers in the table.
                check_table(table, columns, rows, smallest_group)

    for table in RANKED_LISTS.tables:
        rows = EXPECTED[table.name](tried, smallest_group)
        without_the_rule = EXPECTED[table.name](tried, 1)
        if table.name in WITHOUT_THE_RULE:
            assert rows == without_the_rule
            continue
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
        left_empty = any(shown is None for shown, _ in counts)
        is_shown = any(shown is not None and shown >= smallest_group for shown, _ in counts)
        if smallest_group == NO_COUNT_IS_THAT_LARGE:
            assert left_empty and not is_shown, table.name
        elif table.name == "ranked_lists":
            assert is_shown and not left_empty
        else:
            # Both sides of the rule: a count that is left empty, and a count that is shown.
            assert left_empty and is_shown, table.name
            if table.name != "ranked_lists_weekly":
                assert any(shown == 0 for shown, _ in counts), table.name

    # What rests on a count that is left empty is left empty too. What does not is kept:
    # the number of weeks, the list to beat, and the weeks in which a list was ahead of it.
    if smallest_group == NO_COUNT_IS_THAT_LARGE:
        for row in expected_overall(tried, smallest_group):
            kept = {"list_order", "list_name", "weeks", "is_the_list_to_beat"}
            if not row["is_the_list_to_beat"]:
                kept.add("weeks_ahead_of_the_list_to_beat")
            assert {name for name, value in row.items() if value is not None} == kept
        # A source whose count is left empty says nothing about what was bought of it.
        for row in expected_by_source(tried, smallest_group):
            assert {name for name, value in row.items() if value is not None} == {
                "source_order",
                "source_name",
                "place",
            }
    else:
        # With ten, a source can be shown at a place while its hits are left empty.
        by_source = expected_by_source(tried, smallest_group)
        assert any(
            row["customer_weeks_with_the_source"] is not None
            and row["customer_weeks_that_bought_it"] is None
            for row in by_source
        )
        assert any(row["customer_weeks_with_the_source"] is None for row in by_source)


# ----------------------------------------------------------------------------------------
# The same on the world that all test files share. It was built with the rule on small
# groups switched on, as for the real tables.
# ----------------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def shared(built_world):
    database, statuses, purchases, _ = built_world
    _, products, _, _ = made_up_world()
    rows = [Purchase(row) for row in purchases]
    second = second_calculation(rows, products)
    ((run_on,),) = rows_of(database, f"select run_on from ml.{RUN}")
    return {
        "database": database,
        "statuses": statuses,
        "second": second,
        "tried": tried_from(rows, second, run_on),
    }


@pytest.fixture
def shared_bench(shared):
    with duckdb.connect(str(shared["database"]), read_only=True) as connection:
        yield connection


def test_the_ten_checks_pass_on_the_shared_world(shared):
    for check in THE_TEN_CHECKS:
        assert shared["statuses"][check] == "pass"
    for table in THE_SEVEN_TABLES:
        assert shared["statuses"][table] == "success"


def test_the_job_equals_the_second_calculation_on_the_shared_world(shared):
    second = shared["second"]
    assert lists_in(shared["database"]) == second.lists
    written = the_run_in(shared["database"])
    for name, value in second.facts().items():
        assert written[name] == value, name
    # In this world only five products are on sale in the weeks of the lists, and all of
    # them are best-sellers. So every list holds those five, in the order of the model.
    assert {len(chosen) for chosen in second.lists.values()} == {5}
    assert len({frozenset(chosen) for chosen in second.lists.values()}) == 1
    assert len(second.lists) > 200
    # The model does not give every buyer the same order.
    assert len({tuple(chosen) for chosen in second.lists.values()}) > 1


def test_the_seven_tables_equal_the_second_calculation_on_the_shared_world(shared, shared_bench):
    tried = shared["tried"]
    for table in RANKED_LISTS.tables:
        expected = EXPECTED[table.name](tried, SMALLEST_GROUP)
        assert_same(built_table(shared_bench, table.name, ", ".join(table.keys)), expected)
    # The two simple lists are level over the 40 weeks of step 4.1 here, so step 4.1 names
    # the simpler one as the list to beat. All three lists hold the same five products for
    # a buyer, so they have the same hits, and the ranked list is ahead in no week.
    overall = expected_overall(tried, SMALLEST_GROUP)
    assert [row["is_the_list_to_beat"] for row in overall] == [True, False, False]
    assert len({row["customer_weeks_with_a_hit"] for row in overall}) == 1
    assert [row["weeks_ahead_of_the_list_to_beat"] for row in overall] == [None, 0, 0]
    found = the_check({"ranked_lists": built_table(shared_bench, "ranked_lists", "list_order")})
    assert found.list_to_beat == BEST_SELLERS and not found.holds
    assert found.verdict == "The ranked list does not find more buyers than the best-sellers"


def test_the_seven_tables_may_be_printed_as_they_are(shared_bench):
    """The rules for a public log find no count of 1 to 9 customers in the seven tables."""
    for table in RANKED_LISTS.tables:
        answer = shared_bench.execute(f"select * from reporting.{table.name}")
        names = [column[0] for column in answer.description]
        check_table(table, names, answer.fetchall(), SMALLEST_GROUP)


# ----------------------------------------------------------------------------------------
# The check of the step: does the ranked list find more buyers than the list to beat?
# ----------------------------------------------------------------------------------------


def made_up_tables(
    to_beat_found: int | None,
    ranked_found: int | None,
    weeks_ranked_ahead: int | None,
    to_beat: tuple[str, ...] = (BUY_AGAIN,),
    lists: tuple[str, ...] = ranked_lists.LISTS,
) -> dict[str, list[dict]]:
    """A table ranked_lists that holds only what the check reads. The counts are made up."""
    rows = []
    for list_order, name in enumerate(lists, start=1):
        if name == RANKED_LIST:
            found, ahead = ranked_found, weeks_ranked_ahead
        elif name in to_beat:
            found, ahead = to_beat_found, None
        else:
            found, ahead = 400, 0
        rows.append(
            {
                "list_order": list_order,
                "list_name": name,
                "weeks": len(LIST_WEEKS),
                "customer_weeks_with_a_hit": found,
                "is_the_list_to_beat": name in to_beat,
                "weeks_ahead_of_the_list_to_beat": ahead,
            }
        )
    return {"ranked_lists": rows}


def test_the_check_holds_when_both_parts_hold():
    found = the_check(made_up_tables(1_000, 1_500, WEEKS_TO_WIN))
    assert found.holds and found.more_over_all_weeks and found.ahead_in_enough_weeks
    assert found == RankedCheck(
        weeks=len(LIST_WEEKS),
        list_to_beat=BUY_AGAIN,
        to_beat_found=1_000,
        ranked_found=1_500,
        weeks_ranked_ahead=WEEKS_TO_WIN,
    )
    assert found.verdict == finds_more(BUY_AGAIN)
    assert found.verdict == "The ranked list finds more buyers than Buy again"
    # One buyer more is more, and all 12 weeks are enough weeks.
    assert the_check(made_up_tables(1_000, 1_001, len(LIST_WEEKS))).holds
    # The list to beat is the one that step 4.1 named, whichever it is.
    found = the_check(made_up_tables(1_000, 1_500, WEEKS_TO_WIN, to_beat=(BEST_SELLERS,)))
    assert found.holds and found.list_to_beat == BEST_SELLERS
    assert found.verdict == "The ranked list finds more buyers than the best-sellers"


@pytest.mark.parametrize(
    ("to_beat_found", "ranked_found", "weeks_ahead", "over_all_weeks", "enough_weeks"),
    [
        # More buyers over all weeks together, but ahead in one week too few.
        (1_000, 1_500, WEEKS_TO_WIN - 1, True, False),
        # Ahead in enough weeks, but level over all weeks together: "more" means more.
        (1_000, 1_000, WEEKS_TO_WIN, False, True),
        # Ahead in enough weeks, and fewer buyers over all weeks together.
        (1_000, 999, WEEKS_TO_WIN, False, True),
        # Neither.
        (1_000, 400, 0, False, False),
        # A count that the table does not show cannot be more than another.
        (None, 1_500, len(LIST_WEEKS), False, True),
        (1_000, None, len(LIST_WEEKS), False, True),
    ],
)
def test_the_check_does_not_hold_when_a_part_does_not_hold(
    to_beat_found, ranked_found, weeks_ahead, over_all_weeks, enough_weeks
):
    found = the_check(made_up_tables(to_beat_found, ranked_found, weeks_ahead))
    assert not found.holds
    assert found.more_over_all_weeks == over_all_weeks
    assert found.ahead_in_enough_weeks == enough_weeks
    assert found.verdict == does_not_find_more(BUY_AGAIN)
    assert found.verdict == "The ranked list does not find more buyers than Buy again"
    # The same with the other simple list as the list to beat.
    other = the_check(
        made_up_tables(to_beat_found, ranked_found, weeks_ahead, to_beat=(BEST_SELLERS,))
    )
    assert not other.holds
    assert other.verdict == "The ranked list does not find more buyers than the best-sellers"


def test_the_check_wants_ten_of_the_twelve_weeks():
    assert WEEKS_TO_WIN == 10 and len(LIST_WEEKS) == 12
    for weeks_ahead in range(len(LIST_WEEKS) + 1):
        found = the_check(made_up_tables(1_000, 1_500, weeks_ahead))
        assert found.holds == (weeks_ahead >= 10)


@pytest.mark.parametrize(
    ("change", "problem"),
    [
        # No list to beat, two of them, or the ranked list itself.
        ({"to_beat": ()}, "Exactly one of the two simple lists"),
        ({"to_beat": (BEST_SELLERS, BUY_AGAIN)}, "Exactly one of the two simple lists"),
        ({"to_beat": (RANKED_LIST,)}, "Exactly one of the two simple lists"),
        # A list is missing, or the table has a list that the step does not know.
        ({"lists": (BEST_SELLERS, BUY_AGAIN)}, "exactly the three lists"),
        ({"lists": (*ranked_lists.LISTS, "Another list")}, "exactly the three lists"),
        # The table does not say in how many weeks the ranked list was ahead.
        ({"weeks_ranked_ahead": None}, "in how many weeks the ranked list was ahead"),
    ],
)
def test_the_check_refuses_a_table_it_cannot_read(change, problem):
    settings = {"to_beat_found": 1_000, "ranked_found": 1_500, "weeks_ranked_ahead": 12}
    with pytest.raises(ValueError, match=problem):
        the_check(made_up_tables(**{**settings, **change}))


def test_the_check_reads_the_table_of_the_made_up_world(world, bench):
    """On the made-up world the check gives the answer that its counts give, whatever it is."""
    found = the_check({"ranked_lists": built_table(bench, "ranked_lists", "list_order")})
    weekly = built_table(bench, "ranked_lists_weekly", "week_start, list_order")
    hits = {(row["week_start"], row["list_name"]): row["customers_with_a_hit"] for row in weekly}
    ahead = sum(1 for week in LIST_WEEKS if hits[week, RANKED_LIST] > hits[week, BUY_AGAIN])
    assert found.weeks == len(LIST_WEEKS)
    assert found.list_to_beat == BUY_AGAIN
    assert found.weeks_ranked_ahead == ahead
    assert found.to_beat_found == sum(hits[week, BUY_AGAIN] for week in LIST_WEEKS)
    assert found.ranked_found == sum(hits[week, RANKED_LIST] for week in LIST_WEEKS)
    assert found.more_over_all_weeks == (found.ranked_found > found.to_beat_found)
    assert found.ahead_in_enough_weeks == (ahead >= WEEKS_TO_WIN)
    assert found.holds == (found.more_over_all_weeks and found.ahead_in_enough_weeks)
    # The second calculation in Python gives the same answer.
    overall = {row["list_name"]: row for row in expected_overall(world["tried"], 1)}
    assert found.to_beat_found == overall[BUY_AGAIN]["customer_weeks_with_a_hit"]
    assert found.ranked_found == overall[RANKED_LIST]["customer_weeks_with_a_hit"]
    assert found.weeks_ranked_ahead == overall[RANKED_LIST]["weeks_ahead_of_the_list_to_beat"]
