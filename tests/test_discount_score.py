"""The discount score of step 3.3, tested on made-up rows.

Step 3.3 gives every scored customer of a live week a discount score, from two things that
are known on the first morning of the week: how unlikely the customer is to buy on their
own (part 1, from the order of the purchase model), and how much of what they bought was
bought at a reduced price (part 2). The answer is yes, "give a discount", from a score of 50
on. dbt builds a table with the two parts of every scored customer (fct_discount_scores), a
table with what the buyers of each live week paid (fct_discount_outcomes), and six small
result tables that test the answers against what happened.

Every customer, product, purchase and score of a model in this file is made up. They feed no
result, no chart and no example of the project. They are here to answer five questions
before anything is sent to BigQuery:

1. Does every rule give a customer what its words say? Made-up customers stand on each side
   of every limit: a piece at 94.5 and at 95.5 percent of the regular price, a piece on the
   first and on the last day that the 52 weeks reach back to, two customers with the same
   score of the model, parts that multiply to 4,950, to 5,000 and to 5,005, a part 2 of 49
   and of 50. Each of them has their parts, their score, their answer and their note written
   next to them here.
2. Do the two tables and the six result tables hold what their SQL files promise? Every
   figure is worked out a second time in plain Python, day by day and with whole numbers,
   straight from the raw rows, and the two calculations are compared. This is done with the
   rule on small groups switched off, and with it switched on as for the real tables.
3. Does a score ever use a purchase or a price from the first day of its week or later?
   Everything from that day on is removed, and no score of that week or of an earlier one
   may change. And would these tests notice if one did? The SQL is made to look ahead on
   purpose, in three ways, and every guard has to fail.
4. Is the regular price of a week the one that its rule describes? A product's regular
   price rises in the first live week here, and a product is first sold in it.
5. Does the test of the step say "the score passes" only when both pass lines hold in
   enough weeks?

The purchase model is not run on the made-up world of this file. Its scores are written by
hand, so that a customer can be put exactly where a limit is. The world that all test files
share has scores that the real job gave made-up customers, and the tables of this step are
compared on it as well. tests/test_clean_tables.py breaks each rule of the seven new checks
on purpose.
"""

from __future__ import annotations

import random
import shutil
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

import duckdb
import pytest
import yaml
from local_bench import (
    DBT_PROJECT,
    FIRST_DAY,
    LAST_DAY,
    NEEDS_THE_SCORES,
    all_days,
    fill_raw_tables,
    made_up_id,
    made_up_product,
    run_dbt,
)
from test_customer_groups import divided, expected_groups, may_be_shown
from test_markdown_check import price
from test_result_tables import (
    Purchase,
    assert_same,
    built_table,
    by,
    is_reduced,
    price_reached_by_the_top_tenth,
)

from retail.reports import discount_score
from retail.reports.answers import DISCOUNT_SCORE, SMALLEST_GROUP, check_table
from retail.reports.customer_groups import GROUPS
from retail.reports.discount_score import (
    ALL_SCORED,
    ANSWER_NO,
    ANSWER_YES,
    BAND_WIDTH,
    BOUGHT_ANYWAY,
    DOES_NOT_PASS,
    KNOWN_HIGH_FROM_PIECES,
    KNOWN_MEDIUM_FROM_PIECES,
    LINES,
    LIVE_WEEKS,
    LOOKS_BACK_WEEKS,
    NO_BY_THE_SCORE,
    NOTE_RULES,
    NOTE_SENTENCES,
    NOTES,
    PART_IS_HIGH_FROM,
    PASSES,
    PULL_PIECES,
    REDUCED_AT_MOST_PERCENT,
    REDUCED_SHARE_LATER,
    REGULAR_PRICE_TOP_PERCENT,
    RULES,
    STEADY_WEEKS_LATER,
    WEEKS_NEEDED,
    WHO,
    YES_BY_PART_2_ALONE,
    YES_BY_THE_SCORE,
    YES_FROM_SCORE,
    ScoreError,
    bought_anyway_holds_in,
    reduced_share_later_holds_in,
    the_check,
)

SETTINGS = yaml.safe_load((DBT_PROJECT / "dbt_project.yml").read_text(encoding="utf-8"))["vars"]
# The live weeks are the last weeks of the data, and their number is a setting of dbt. The
# first of them starts on the day of the groups of step 2B.1.
FIRST_LIVE_WEEK = LAST_DAY + timedelta(days=1) - timedelta(weeks=SETTINGS["live_weeks"])
WEEKS = [FIRST_LIVE_WEEK + timedelta(weeks=n) for n in range(SETTINGS["live_weeks"])]
# Both parts look back this many days from the first day of a week: 52 weeks.
LOOKS_BACK = 7 * LOOKS_BACK_WEEKS
# "Steady" looks a yes customer up again this many days later.
LATER = timedelta(weeks=STEADY_WEEKS_LATER)

# ----------------------------------------------------------------------------------------
# The made-up world
# ----------------------------------------------------------------------------------------

# Three products that are sold, and one that nobody ever buys.
#
# PRODUCT_A costs 200 parts as long as the data runs, and some pieces go for less. So its
# regular price is 200 parts in every week.
# PRODUCT_B costs 100 parts until the first live week. In that week five pieces are sold at
# 200 parts, and from the second live week on its regular price is 200 parts. So a piece
# that was bought at 100 parts is not reduced as the first live week sees it, and reduced
# as the second one does.
# PRODUCT_C is first sold in the first live week. It has no regular price in that week.
PRODUCT_A, PRODUCT_B, PRODUCT_C, NEVER_SOLD = "0100000001", "0100000002", "0200000001", "0300000001"
# Prices in 1024ths, which a computer holds exactly (tests/test_markdown_check.py).
FULL, CUT = 200, 100
# 189 parts are 94.5 percent of 200 and 191 parts are 95.5 percent. A percentage is rounded
# to a whole number and a half goes up: 95, which is reduced, and 96, which is not.
JUST_REDUCED, JUST_NOT_REDUCED = 189, 191
# What product C costs, and a price of 80 percent of that.
PRICE_OF_C, CUT_OF_C = 150, 120


@dataclass(frozen=True)
class Case:
    """A made-up customer who stands at a limit, and what the rules give them.

    Everything after the history is about the first live week.
    """

    what: str
    # What the customer bought before the first live week: how many days before its first
    # day, the product, the price in 1024ths, and how many pieces.
    history: tuple[tuple[int, str, int, int], ...]
    # How many scored customers the made-up model puts above this one.
    above: int
    part_1: int
    # The pieces of the 52 weeks before the week, and how many of them were reduced.
    pieces: int
    reduced: int
    part_2: int
    score: int
    # The number of the note. Note 1 goes with a yes, and no other note does.
    note: int

    @property
    def is_yes(self) -> bool:
        return self.note == 1


# The customer with the number 1 buys one piece of product A at 200 parts on every single
# day, so every day and every week of the data exists. On 85 days well inside the 52 weeks
# they buy a second piece. With those, exactly half of all pieces that the scored customers
# of the first live week bought were reduced: 658 of 1,316. So part 2 of a customer of that
# week is 100 times (their reduced pieces + 5), divided by (their pieces + 10), rounded
# down, and each line below can be worked out by hand.
EVERY_DAY = Case(
    "buys every day, at the regular price",
    (),
    above=0,
    part_1=0,
    pieces=364 + 85,
    reduced=0,
    part_2=1,
    score=0,
    note=3,
)
SECOND_PIECE_ON_DAYS_BEFORE = range(136, 221)
PIECES_OF_ALL, REDUCED_PIECES_OF_ALL = 1316, 658

# The first live week has 21 scored customers. So part 1 is 5 times the number of customers
# that the made-up model puts above a customer.
CASES = [
    EVERY_DAY,
    Case(
        # A purchase in 15 different weeks: a Frequent customer.
        "is likely to buy, at regular prices",
        tuple((10 + 7 * n, PRODUCT_A, FULL, 1) for n in range(15)),
        above=1,
        part_1=5,
        pieces=15,
        reduced=0,
        part_2=20,
        score=1,
        note=3,
    ),
    Case(
        # A purchase in five different weeks, spread over more than 13 weeks: a Regular
        # customer.
        "is likely to buy, at reduced prices",
        tuple((12 + 21 * n, PRODUCT_A, CUT, 3) for n in range(5)),
        above=2,
        part_1=10,
        pieces=15,
        reduced=15,
        part_2=80,
        score=8,
        note=2,
    ),
    Case(
        # One reduced piece out of one is a share of 100 percent, and it says little. The
        # pull towards the average makes a part 2 of 54 of it.
        "has one piece, and it was reduced",
        ((30, PRODUCT_A, CUT, 1),),
        above=3,
        part_1=15,
        pieces=1,
        reduced=1,
        part_2=54,
        score=8,
        note=2,
    ),
    Case(
        # The piece from 400 days before is older than the 52 weeks and does not count.
        "has one piece at the regular price, and one from long ago",
        ((30, PRODUCT_A, FULL, 1), (400, PRODUCT_A, CUT, 1)),
        above=4,
        part_1=20,
        pieces=1,
        reduced=0,
        part_2=45,
        score=9,
        note=3,
    ),
    Case(
        # The made-up model gives this customer and the next one the same score. Both have
        # five customers above them, and so the same part 1.
        "has a part 2 of 49",
        ((100, PRODUCT_A, CUT, 44), (100, PRODUCT_A, FULL, 46)),
        above=5,
        part_1=25,
        pieces=90,
        reduced=44,
        part_2=49,
        score=12,
        note=3,
    ),
    Case(
        "has a part 2 of 50",
        ((100, PRODUCT_A, CUT, 5), (100, PRODUCT_A, FULL, 5)),
        above=5,
        part_1=25,
        pieces=10,
        reduced=5,
        part_2=50,
        score=12,
        note=2,
    ),
    Case(
        "paid 94.5 percent of the regular price",
        tuple((20 + 21 * n, PRODUCT_A, JUST_REDUCED, 5) for n in range(6)),
        above=7,
        part_1=35,
        pieces=30,
        reduced=30,
        part_2=87,
        score=30,
        note=2,
    ),
    Case(
        "paid 95.5 percent of the regular price",
        ((100, PRODUCT_A, JUST_NOT_REDUCED, 10),),
        above=8,
        part_1=40,
        pieces=10,
        reduced=0,
        part_2=25,
        score=10,
        note=3,
    ),
    Case(
        "has a part 1 of 45 and a part 2 of 49",
        ((100, PRODUCT_A, CUT, 44), (100, PRODUCT_A, FULL, 20), (107, PRODUCT_A, FULL, 26)),
        above=9,
        part_1=45,
        pieces=90,
        reduced=44,
        part_2=49,
        score=22,
        note=3,
    ),
    Case(
        # Part 1 is exactly where "high" begins: unlikely to buy, and little at reduced
        # prices.
        "has a part 1 of 50 and a part 2 of 49",
        ((200, PRODUCT_A, CUT, 44), (200, PRODUCT_A, FULL, 46)),
        above=10,
        part_1=50,
        pieces=90,
        reduced=44,
        part_2=49,
        score=24,
        note=4,
    ),
    Case(
        # Again two customers with the same score of the model, and so the same part 1.
        # One reduced piece more or less decides between a no and a yes.
        "has parts that multiply to 4,950",
        ((150, PRODUCT_A, CUT, 85), (150, PRODUCT_A, FULL, 5)),
        above=11,
        part_1=55,
        pieces=90,
        reduced=85,
        part_2=90,
        score=49,
        note=2,
    ),
    Case(
        "has parts that multiply to 5,005",
        ((150, PRODUCT_A, CUT, 86), (150, PRODUCT_A, FULL, 4)),
        above=11,
        part_1=55,
        pieces=90,
        reduced=86,
        part_2=91,
        score=50,
        note=1,
    ),
    Case(
        # Twenty pieces of product B at 100 parts, when that was its regular price. As the
        # first live week sees them, none of them was reduced.
        "bought a product before its regular price rose",
        ((190, PRODUCT_B, CUT, 20),),
        above=13,
        part_1=65,
        pieces=20,
        reduced=0,
        part_2=16,
        score=10,
        note=4,
    ),
    Case(
        # 364 days before the week is the first day that counts, and 365 days is the last
        # that does not. The day before the week counts.
        "bought at both edges of the 52 weeks",
        ((364, PRODUCT_A, CUT, 3), (365, PRODUCT_A, CUT, 5), (1, PRODUCT_A, FULL, 2)),
        above=14,
        part_1=70,
        pieces=5,
        reduced=3,
        part_2=53,
        score=37,
        note=2,
    ),
    Case(
        "has a yes and buys in the week",
        ((60, PRODUCT_A, CUT, 20), (67, PRODUCT_A, CUT, 20)),
        above=15,
        part_1=75,
        pieces=40,
        reduced=40,
        part_2=90,
        score=67,
        note=1,
    ),
    Case(
        # The only purchase lies 343 days before the first live week: four weeks later it
        # is older than 52 weeks, and the customer has no score any more.
        "has a yes and no score four weeks later",
        ((343, PRODUCT_A, CUT, 30),),
        above=16,
        part_1=80,
        pieces=30,
        reduced=30,
        part_2=87,
        score=69,
        note=1,
    ),
    Case(
        "has a yes and a no four weeks later",
        ((250, PRODUCT_A, CUT, 30),),
        above=17,
        part_1=85,
        pieces=30,
        reduced=30,
        part_2=87,
        score=73,
        note=1,
    ),
    Case(
        "has parts that multiply to 4,950 as well",
        ((220, PRODUCT_A, CUT, 6), (220, PRODUCT_A, FULL, 4)),
        above=18,
        part_1=90,
        pieces=10,
        reduced=6,
        part_2=55,
        score=49,
        note=2,
    ),
    Case(
        "has a very high score",
        ((300, PRODUCT_A, CUT, 190),),
        above=19,
        part_1=95,
        pieces=190,
        reduced=190,
        part_2=97,
        score=92,
        note=1,
    ),
    Case(
        # Exactly on the line of the answer: a score of 50 is a yes.
        "has parts that multiply to 5,000",
        ((240, PRODUCT_A, CUT, 5), (240, PRODUCT_A, FULL, 5)),
        above=20,
        part_1=100,
        pieces=10,
        reduced=5,
        part_2=50,
        score=50,
        note=1,
    ),
]
# The number of a customer is their place in the customer file, counted from 1.
NUMBER = {case.what: place for place, case in enumerate(CASES, start=1)}

# Five more customers, who have no score in the first live week.
FIRST_BUYS_IN_THE_FIRST_LIVE_WEEK = len(CASES) + 1
BOUGHT_LONG_AGO_ONLY = len(CASES) + 2
BOUGHT_ON_THE_DAY_BEFORE_THE_52_WEEKS = len(CASES) + 3
NEVER_BUYS = len(CASES) + 4
FIRST_BUYS_IN_THE_THIRD_LIVE_WEEK = len(CASES) + 5
CUSTOMERS = len(CASES) + 5

# What is bought in the first live week: on which day of the week, the product, the price in
# 1024ths and how many pieces. The customer who buys every day buys five pieces of product B
# at 200 parts on its first day, on top of their daily piece.
IN_THE_FIRST_LIVE_WEEK = {
    NUMBER[EVERY_DAY.what]: ((0, PRODUCT_B, FULL, 5),),
    NUMBER["is likely to buy, at regular prices"]: ((1, PRODUCT_A, FULL, 2),),
    NUMBER["is likely to buy, at reduced prices"]: ((2, PRODUCT_A, CUT, 3),),
    NUMBER["has a part 2 of 50"]: ((3, PRODUCT_A, JUST_NOT_REDUCED, 1),),
    # Product B at 100 parts: its regular price on the first morning of the week.
    NUMBER["has a part 1 of 45 and a part 2 of 49"]: ((4, PRODUCT_B, CUT, 1),),
    NUMBER["has a yes and buys in the week"]: (
        (5, PRODUCT_A, CUT, 2),
        (5, PRODUCT_A, FULL, 1),
        (5, PRODUCT_C, PRICE_OF_C, 1),
    ),
    NUMBER["has parts that multiply to 5,000"]: ((6, PRODUCT_A, JUST_REDUCED, 1),),
    FIRST_BUYS_IN_THE_FIRST_LIVE_WEEK: ((2, PRODUCT_C, PRICE_OF_C, 2),),
}
# What these buyers paid in the first live week, as the first morning of the week sees it:
# their pieces, the pieces of a product with a regular price, and the reduced ones of those.
# Product C has no regular price yet. Five pieces of product B at twice its regular price
# and one at its regular price are not reduced.
OUTCOMES_OF_THE_FIRST_LIVE_WEEK = {
    NUMBER[EVERY_DAY.what]: (12, 12, 0),
    NUMBER["is likely to buy, at regular prices"]: (2, 2, 0),
    NUMBER["is likely to buy, at reduced prices"]: (3, 3, 3),
    NUMBER["has a part 2 of 50"]: (1, 1, 0),
    NUMBER["has a part 1 of 45 and a part 2 of 49"]: (1, 1, 0),
    NUMBER["has a yes and buys in the week"]: (4, 3, 2),
    NUMBER["has parts that multiply to 5,000"]: (1, 1, 1),
    FIRST_BUYS_IN_THE_FIRST_LIVE_WEEK: (2, 0, 0),
}
# In the later live weeks these customers buy by chance. The customer who is to lose their
# score four weeks later buys nothing more.
BUY_BY_CHANCE = [
    number
    for number in range(2, FIRST_BUYS_IN_THE_FIRST_LIVE_WEEK + 1)
    if number != NUMBER["has a yes and no score four weeks later"]
]
OFFERS = [
    (PRODUCT_A, FULL),
    (PRODUCT_A, CUT),
    (PRODUCT_A, JUST_REDUCED),
    (PRODUCT_A, JUST_NOT_REDUCED),
    (PRODUCT_B, CUT),
    (PRODUCT_B, FULL),
    (PRODUCT_C, PRICE_OF_C),
    (PRODUCT_C, CUT_OF_C),
]


def made_up_rows() -> tuple[list[tuple], list[tuple], list[tuple]]:
    """The raw rows of customers, products and purchases."""
    customers = [
        (
            made_up_id(number),
            None,
            None,
            "ACTIVE",
            ["NONE", "Regularly", "Monthly", None][number % 4],
            None if number % 5 == 0 else str(18 + 3 * (number % 20)),
            made_up_id(number % 7 + 1),
        )
        for number in range(1, CUSTOMERS + 1)
    ]
    products = [
        made_up_product(PRODUCT_A, "Made-up shirt", "It does not exist."),
        made_up_product(PRODUCT_B, "Made-up shirt", "The same shirt in another colour."),
        made_up_product(PRODUCT_C, "Made-up trousers", None),
        made_up_product(NEVER_SOLD, "Made-up scarf", "Nobody buys it in these rows."),
    ]

    purchases: list[tuple] = []

    def buys(number: int, day: date, article: str, parts: int, how_many: int = 1) -> None:
        assert FIRST_DAY <= day <= LAST_DAY
        for _ in range(how_many):
            purchases.append((day.isoformat(), made_up_id(number), article, price(parts), "2"))

    for day in all_days():
        buys(1, day, PRODUCT_A, FULL)
    for days_before in SECOND_PIECE_ON_DAYS_BEFORE:
        buys(1, FIRST_LIVE_WEEK - timedelta(days=days_before), PRODUCT_A, FULL)
    for case in CASES:
        for days_before, article, parts, how_many in case.history:
            day = FIRST_LIVE_WEEK - timedelta(days=days_before)
            buys(NUMBER[case.what], day, article, parts, how_many)
    buys(BOUGHT_LONG_AGO_ONLY, FIRST_LIVE_WEEK - timedelta(days=400), PRODUCT_A, FULL)
    buys(
        BOUGHT_ON_THE_DAY_BEFORE_THE_52_WEEKS,
        FIRST_LIVE_WEEK - timedelta(days=LOOKS_BACK + 1),
        PRODUCT_A,
        CUT,
        2,
    )
    for number, bought in IN_THE_FIRST_LIVE_WEEK.items():
        for day_of_the_week, article, parts, how_many in bought:
            day = FIRST_LIVE_WEEK + timedelta(days=day_of_the_week)
            buys(number, day, article, parts, how_many)
    buys(FIRST_BUYS_IN_THE_THIRD_LIVE_WEEK, WEEKS[2] + timedelta(days=1), PRODUCT_A, CUT)

    dice = random.Random(20261228)
    for week in WEEKS[1:]:
        for number in BUY_BY_CHANCE:
            if dice.random() < 0.35:
                day = week + timedelta(days=dice.randrange(7))
                for _ in range(dice.choice([1, 1, 2, 3])):
                    article, parts = dice.choice(OFFERS)
                    buys(number, day, article, parts)
    return customers, products, purchases


def made_up_model_scores(purchases: list[Purchase]) -> dict[tuple[int, date], int]:
    """A score of a made-up purchase model for every scored customer of every live week.

    A customer has a score for a week if they bought in the 52 weeks before it, as in
    stage 2. In the first live week the scores put the customers where the cases say. In
    the later weeks the customers stand in an order drawn with dice, and twice two
    neighbours get the same score. Two customers are put by hand in the fifth live week:
    one at the top of the line and one at its end.
    """
    dice = random.Random(20261229)
    scores: dict[tuple[int, date], int] = {}
    for week in WEEKS:
        scored = sorted({p.customer for p in purchases if 1 <= (week - p.day).days <= LOOKS_BACK})
        if week == FIRST_LIVE_WEEK:
            above = {NUMBER[case.what]: case.above for case in CASES}
            assert set(above) == set(scored)
            for customer in scored:
                scores[customer, week] = 950_000 - 40_000 * above[customer]
            continue
        line = scored[:]
        dice.shuffle(line)
        if week == FIRST_LIVE_WEEK + LATER:
            top = NUMBER["has a yes and a no four weeks later"]
            end = NUMBER["has a very high score"]
            line = [top] + [customer for customer in line if customer not in (top, end)] + [end]
        for place, customer in enumerate(line):
            level = place - 1 if place in (3, 7) else place
            scores[customer, week] = 900_000 - 30_000 * level
    return scores


# The tables of the score, as dbt names them when it builds a part of the project.
THE_SCORE_AND_WHAT_READS_IT = "fct_discount_scores+"
# This check compares the scores with a result table of the replay of step 2.3, which needs
# the real job. The world that all test files share has it.
NEEDS_THE_REPLAY = "discount_scores_fit_the_replay"


def write_model_scores(database: Path, scores: dict[tuple[int, date], int]) -> None:
    """Put made-up scores of a purchase model where the replay of step 2.3 writes its own."""
    with duckdb.connect(str(database)) as bench:
        bench.execute("create schema if not exists ml")
        bench.execute(
            "create table ml.replay_scores "
            "(customer_key bigint, week_start date, score_in_millionths bigint)"
        )
        bench.executemany(
            "insert into ml.replay_scores values (?, ?, ?)",
            [(customer, week, score) for (customer, week), score in sorted(scores.items())],
        )


@pytest.fixture(scope="module")
def world(tmp_path_factory):
    """The test bench after "dbt build" on the made-up world, and the raw rows themselves.

    The rule on small groups is switched off here, so that every figure can be compared.
    dbt runs twice. First it builds everything that needs no model. Then the made-up scores
    of a model are written into the place of the scores of the replay, and dbt builds the
    table of the discount scores and everything that reads it.
    """
    customers, products, raw_purchases = made_up_rows()
    work = tmp_path_factory.mktemp("discount_score")
    database = work / "bench.duckdb"
    fill_raw_tables(database, customers, products, raw_purchases)
    purchases = [Purchase(row) for row in raw_purchases]
    model_scores = made_up_model_scores(purchases)
    statuses = run_dbt("build", database, work, exclude=NEEDS_THE_SCORES)
    write_model_scores(database, model_scores)
    statuses |= run_dbt(
        "build", database, work, select=THE_SCORE_AND_WHAT_READS_IT, exclude=NEEDS_THE_REPLAY
    )
    scores = expected_scores(purchases, model_scores)
    outcomes = expected_outcomes(purchases)
    return {
        "database": database,
        "work": work,
        "statuses": statuses,
        "purchases": purchases,
        "model_scores": model_scores,
        "scores": scores,
        "outcomes": outcomes,
        "customer_weeks": expected_customer_weeks(scores, outcomes),
        "groups": expected_groups(purchases, list(range(1, CUSTOMERS + 1))),
    }


@pytest.fixture
def bench(world):
    with duckdb.connect(str(world["database"]), read_only=True) as connection:
        yield connection


# ----------------------------------------------------------------------------------------
# The second calculation. It reads the raw rows and the scores of the model, never a table
# that dbt built. It counts in days where the SQL counts in weeks, and it finds a regular
# price by lining up the single pieces where the SQL adds up price levels.
# ----------------------------------------------------------------------------------------


def regular_prices_before(purchases: list[Purchase], day: date) -> dict[int, float]:
    """The regular price of every product that was sold before a day, from those pieces."""
    sold = by([p for p in purchases if p.day < day], lambda p: p.article)
    return {
        article: price_reached_by_the_top_tenth([p.price for p in pieces])
        for article, pieces in sold.items()
    }


def expected_scores(
    purchases: list[Purchase], model_scores: dict[tuple[int, date], int]
) -> dict[tuple[date, int], dict]:
    """The row of fct_discount_scores for every scored customer of every live week."""
    bought = by(purchases, lambda p: p.customer)
    expected = {}
    for week in WEEKS:
        regular = regular_prices_before(purchases, week)
        scored = sorted(customer for customer, of_week in model_scores if of_week == week)
        counted = {}
        for customer in scored:
            before = [p for p in bought.get(customer, []) if 1 <= (week - p.day).days <= LOOKS_BACK]
            reduced = sum(1 for p in before if is_reduced(p.price, regular[p.article]))
            counted[customer] = (len(before), reduced)
        pieces_of_all = sum(pieces for pieces, _ in counted.values())
        reduced_of_all = sum(reduced for _, reduced in counted.values())
        for customer in scored:
            pieces, reduced = counted[customer]
            above = sum(
                1 for other in scored if model_scores[other, week] > model_scores[customer, week]
            )
            # "//" divides whole numbers and rounds down, without a decimal number on the way.
            part_1 = 100 * above // (len(scored) - 1) if len(scored) > 1 else 0
            part_2 = (
                100
                * (reduced * pieces_of_all + PULL_PIECES * reduced_of_all)
                // ((pieces + PULL_PIECES) * pieces_of_all)
                if pieces_of_all
                else 0
            )
            expected[week, customer] = {
                "week_start": week,
                "customer_key": customer,
                "pieces_last_52": pieces,
                "reduced_pieces_last_52": reduced,
                "part_1": part_1,
                "part_2": part_2,
            }
    return expected


def expected_outcomes(purchases: list[Purchase]) -> dict[tuple[date, int], dict]:
    """The row of fct_discount_outcomes for every buyer of every live week."""
    expected = {}
    for week in WEEKS:
        regular = regular_prices_before(purchases, week)
        in_the_week = [p for p in purchases if 0 <= (p.day - week).days <= 6]
        for customer, pieces in by(in_the_week, lambda p: p.customer).items():
            with_regular_price = [p for p in pieces if p.article in regular]
            expected[week, customer] = {
                "week_start": week,
                "customer_key": customer,
                "pieces": len(pieces),
                "pieces_with_regular_price": len(with_regular_price),
                "reduced_pieces": sum(
                    1 for p in with_regular_price if is_reduced(p.price, regular[p.article])
                ),
            }
    return expected


def expected_customer_weeks(
    scores: dict[tuple[date, int], dict], outcomes: dict[tuple[date, int], dict]
) -> list[dict]:
    """Every scored customer of every live week with their score, answer, note and outcome.

    These are the rows of int_discount_customer_weeks, the step that dbt does not store.
    """
    expected = []
    for week in WEEKS:
        answered = []
        for (of_week, customer), row in sorted(scores.items()):
            if of_week != week:
                continue
            product = row["part_1"] * row["part_2"]
            is_yes = product >= 100 * YES_FROM_SCORE
            if is_yes:
                note = 1
            elif row["part_2"] >= PART_IS_HIGH_FROM:
                note = 2
            elif row["part_1"] < PART_IS_HIGH_FROM:
                note = 3
            else:
                note = 4
            outcome = outcomes.get((week, customer))
            answered.append(
                {
                    "week_start": week,
                    "customer_key": customer,
                    "pieces_last_52": row["pieces_last_52"],
                    "part_1": row["part_1"],
                    "part_2": row["part_2"],
                    "discount_score": product // 100,
                    "is_yes": is_yes,
                    "note_order": note,
                    "bought": outcome is not None,
                    "priced_pieces": outcome["pieces_with_regular_price"] if outcome else 0,
                    "reduced_pieces": outcome["reduced_pieces"] if outcome else 0,
                }
            )
        # The simple rule: as many customers as the score gives a yes, by part 2 alone.
        how_many = sum(1 for row in answered if row["is_yes"])
        line = sorted(
            answered,
            key=lambda row: (-row["part_2"], -row["pieces_last_52"], row["customer_key"]),
        )
        picked = {row["customer_key"] for row in line[:how_many]}
        for row in answered:
            row["is_yes_by_part_2_alone"] = row["customer_key"] in picked
        expected += answered
    return expected


def buyers(rows: list[dict]) -> int:
    return sum(1 for row in rows if row["bought"])


def pieces_of(rows: list[dict]) -> int:
    return sum(row["priced_pieces"] for row in rows)


def reduced_of(rows: list[dict]) -> int:
    return sum(row["reduced_pieces"] for row in rows)


def expected_weekly(customer_weeks: list[dict], smallest_group: int) -> list[dict]:
    """The table discount_score_weekly, counted with plain lists."""

    def shown(count: int) -> bool:
        return may_be_shown(count, smallest_group)

    expected = []
    for week in WEEKS:
        scored = [row for row in customer_weeks if row["week_start"] == week]
        yes = [row for row in scored if row["is_yes"]]
        no = [row for row in scored if not row["is_yes"]]
        alone = [row for row in scored if row["is_yes_by_part_2_alone"]]
        later = {
            row["customer_key"]: row["is_yes"]
            for row in customer_weeks
            if row["week_start"] == week + LATER
        }
        still_yes = sum(1 for row in yes if later.get(row["customer_key"]) is True)
        a_no_later = sum(1 for row in yes if later.get(row["customer_key"]) is False)
        no_score_later = sum(1 for row in yes if row["customer_key"] not in later)

        says_scored_buyers = shown(len(scored)) and shown(buyers(scored))
        says_yes = shown(len(scored)) and shown(len(yes))
        says_yes_buyers = says_yes and shown(buyers(yes))
        says_no_buyers = says_scored_buyers and says_yes_buyers and shown(buyers(no))
        says_alone = says_yes and shown(buyers(alone))
        says_later = says_yes and week + LATER in WEEKS

        bought_anyway = None
        if says_yes_buyers and says_scored_buyers:
            bought_anyway = bool(yes) and buyers(yes) * len(scored) < buyers(scored) * len(yes)
        reduced_share_later = None
        if says_yes_buyers and says_no_buyers:
            reduced_share_later = (
                pieces_of(yes) > 0
                and pieces_of(no) > 0
                and reduced_of(yes) * pieces_of(no) > reduced_of(no) * pieces_of(yes)
            )
        expected.append(
            {
                "week_start": week,
                "last_day": week + timedelta(days=6),
                "scored_customers": len(scored) if shown(len(scored)) else None,
                "scored_customers_who_bought": buyers(scored) if says_scored_buyers else None,
                "share_of_scored_customers_who_bought": (
                    divided(buyers(scored), len(scored)) if says_scored_buyers else None
                ),
                "yes_customers": len(yes) if says_yes else None,
                "share_of_scored_customers_with_a_yes": (
                    divided(len(yes), len(scored)) if says_yes else None
                ),
                "yes_customers_who_bought": buyers(yes) if says_yes_buyers else None,
                "share_of_yes_customers_who_bought": (
                    divided(buyers(yes), len(yes)) if says_yes_buyers else None
                ),
                "bought_anyway_holds": bought_anyway,
                "yes_pieces": pieces_of(yes) if says_yes_buyers else None,
                "yes_reduced_pieces": reduced_of(yes) if says_yes_buyers else None,
                "yes_reduced_share": (
                    divided(reduced_of(yes), pieces_of(yes)) if says_yes_buyers else None
                ),
                "no_pieces": pieces_of(no) if says_no_buyers else None,
                "no_reduced_pieces": reduced_of(no) if says_no_buyers else None,
                "no_reduced_share": (
                    divided(reduced_of(no), pieces_of(no)) if says_no_buyers else None
                ),
                "reduced_share_later_holds": reduced_share_later,
                "part_2_alone_customers_who_bought": buyers(alone) if says_alone else None,
                "share_of_part_2_alone_customers_who_bought": (
                    divided(buyers(alone), len(yes)) if says_alone else None
                ),
                "part_2_alone_pieces": pieces_of(alone) if says_alone else None,
                "part_2_alone_reduced_pieces": reduced_of(alone) if says_alone else None,
                "part_2_alone_reduced_share": (
                    divided(reduced_of(alone), pieces_of(alone)) if says_alone else None
                ),
                "yes_customers_still_yes_later": (
                    still_yes if says_later and shown(still_yes) else None
                ),
                "share_of_yes_customers_still_yes_later": (
                    divided(still_yes, len(yes)) if says_later and shown(still_yes) else None
                ),
                "yes_customers_with_a_no_later": (
                    a_no_later if says_later and shown(a_no_later) else None
                ),
                "yes_customers_without_a_score_later": (
                    no_score_later if says_later and shown(no_score_later) else None
                ),
            }
        )
    return expected


def expected_totals(customer_weeks: list[dict], smallest_group: int) -> list[dict]:
    """The table discount_score: four groups of customer-weeks over all live weeks."""
    who = {
        ALL_SCORED: customer_weeks,
        YES_BY_THE_SCORE: [row for row in customer_weeks if row["is_yes"]],
        NO_BY_THE_SCORE: [row for row in customer_weeks if not row["is_yes"]],
        YES_BY_PART_2_ALONE: [row for row in customer_weeks if row["is_yes_by_part_2_alone"]],
    }
    assert tuple(who) == WHO
    expected = []
    for order, (name, rows) in enumerate(who.items(), start=1):
        group_shown = may_be_shown(len(rows), smallest_group)
        buyers_shown = group_shown and may_be_shown(buyers(rows), smallest_group)
        expected.append(
            {
                "who_order": order,
                "who": name,
                "customer_weeks": len(rows) if group_shown else None,
                "share_of_scored_customer_weeks": (
                    divided(len(rows), len(customer_weeks)) if group_shown else None
                ),
                "customer_weeks_that_bought": buyers(rows) if buyers_shown else None,
                "share_that_bought": divided(buyers(rows), len(rows)) if buyers_shown else None,
                "pieces": pieces_of(rows) if buyers_shown else None,
                "reduced_pieces": reduced_of(rows) if buyers_shown else None,
                "reduced_share": (
                    divided(reduced_of(rows), pieces_of(rows)) if buyers_shown else None
                ),
            }
        )
    return expected


def expected_lines(weekly: list[dict]) -> list[dict]:
    """The table discount_score_lines: in how many weeks each pass line holds."""
    expected = []
    columns = ("bought_anyway_holds", "reduced_share_later_holds")
    for order, (name, column) in enumerate(zip(LINES, columns, strict=True), start=1):
        answers = [week[column] for week in weekly]
        hold = sum(1 for answer in answers if answer is True)
        expected.append(
            {
                "line_order": order,
                "line": name,
                "weeks": len(weekly),
                "weeks_needed": WEEKS_NEEDED,
                "weeks_that_hold": hold,
                "weeks_not_judged": sum(1 for answer in answers if answer is None),
                "holds": hold >= WEEKS_NEEDED,
            }
        )
    return expected


# The bands of the score: the number of a band, its lowest and its highest score.
BANDS = [
    (order, BAND_WIDTH * (order - 1), 100 if order == 100 // BAND_WIDTH else BAND_WIDTH * order - 1)
    for order in range(1, 100 // BAND_WIDTH + 1)
]


def expected_by_band(customer_weeks: list[dict], smallest_group: int) -> list[dict]:
    """The table discount_score_by_band."""
    expected = []
    for order, lowest, highest in BANDS:
        rows = [row for row in customer_weeks if lowest <= row["discount_score"] <= highest]
        band_shown = may_be_shown(len(rows), smallest_group)
        buyers_shown = band_shown and may_be_shown(buyers(rows), smallest_group)
        expected.append(
            {
                "band_order": order,
                "band": f"{lowest} to {highest}",
                "lowest_score": lowest,
                "highest_score": highest,
                "answer_is_yes": lowest >= YES_FROM_SCORE,
                "customer_weeks": len(rows) if band_shown else None,
                "share_of_customer_weeks": (
                    divided(len(rows), len(customer_weeks)) if band_shown else None
                ),
                "customer_weeks_that_bought": buyers(rows) if buyers_shown else None,
                "share_that_bought": divided(buyers(rows), len(rows)) if buyers_shown else None,
            }
        )
    return expected


def expected_by_group(
    customer_weeks: list[dict], groups: dict[int, dict], smallest_group: int
) -> list[dict]:
    """The table discount_score_by_group: the first live week, by the group of step 2B.1."""
    week = [row for row in customer_weeks if row["week_start"] == FIRST_LIVE_WEEK]
    yes_of_the_week = sum(1 for row in week if row["is_yes"])
    expected = []
    for order, name in enumerate(GROUPS, start=1):
        rows = [row for row in week if groups[row["customer_key"]]["group_order"] == order]
        yes = sum(1 for row in rows if row["is_yes"])
        group_shown = may_be_shown(len(rows), smallest_group)
        yes_shown = group_shown and may_be_shown(yes, smallest_group)
        expected.append(
            {
                "group_order": order,
                "customer_group": name,
                "scored_customers": len(rows) if group_shown else None,
                "yes_customers": yes if yes_shown else None,
                "share_of_scored_customers_with_a_yes": (
                    divided(yes, len(rows)) if yes_shown else None
                ),
                "share_of_yes_customers": divided(yes, yes_of_the_week) if yes_shown else None,
            }
        )
    return expected


def expected_by_note(customer_weeks: list[dict], smallest_group: int) -> list[dict]:
    """The table discount_score_by_note: every live week with each of the four notes."""
    expected = []
    for week in WEEKS:
        scored = [row for row in customer_weeks if row["week_start"] == week]
        for order, name in enumerate(NOTES, start=1):
            customers = sum(1 for row in scored if row["note_order"] == order)
            note_shown = may_be_shown(customers, smallest_group)
            expected.append(
                {
                    "week_start": week,
                    "note_order": order,
                    "note": name,
                    "customers": customers if note_shown else None,
                    "share_of_scored_customers": (
                        divided(customers, len(scored)) if note_shown else None
                    ),
                }
            )
    return expected


def expected_tables(
    customer_weeks: list[dict], groups: dict[int, dict], smallest_group: int
) -> dict[str, list[dict]]:
    """All six result tables of the step."""
    weekly = expected_weekly(customer_weeks, smallest_group)
    return {
        "discount_score_lines": expected_lines(weekly),
        "discount_score": expected_totals(customer_weeks, smallest_group),
        "discount_score_weekly": weekly,
        "discount_score_by_band": expected_by_band(customer_weeks, smallest_group),
        "discount_score_by_group": expected_by_group(customer_weeks, groups, smallest_group),
        "discount_score_by_note": expected_by_note(customer_weeks, smallest_group),
    }


def built_tables(connection) -> dict[str, list[dict]]:
    """The six result tables as dbt built them, each in the order of its key."""
    return {
        table.name: built_table(connection, table.name, ", ".join(table.keys))
        for table in DISCOUNT_SCORE.tables
    }


def stored(connection, table: str) -> list[dict]:
    """A table of marts about single customers, in the order of week and customer."""
    answer = connection.execute(f"select * from marts.{table} order by week_start, customer_key")
    names = [column[0] for column in answer.description]
    return [dict(zip(names, row, strict=True)) for row in answer.fetchall()]


def finished_query(work: Path, name: str) -> str:
    """The query of a table, a step or a check as dbt sent it to the test bench.

    dbt pastes the steps that are not stored into the query of everything that uses them,
    and writes every finished query into a file.
    """
    compiled = work / "target" / "compiled" / "retail"
    if (DBT_PROJECT / "tests" / f"{name}.sql").exists():
        return (compiled / "tests" / f"{name}.sql").read_text(encoding="utf-8")
    folder = "intermediate" if name.startswith("int_") else "marts"
    return (compiled / "models" / folder / f"{name}.sql").read_text(encoding="utf-8")


def customer_weeks_of(database: Path, work: Path) -> list[dict]:
    """The rows of int_discount_customer_weeks, which no table keeps."""
    query = finished_query(work, "int_discount_customer_weeks")
    with duckdb.connect(str(database), read_only=True) as connection:
        answer = connection.execute(f"select * from ({query}) order by week_start, customer_key")
        names = [column[0] for column in answer.description]
        return [dict(zip(names, row, strict=True)) for row in answer.fetchall()]


# ----------------------------------------------------------------------------------------
# The settings and the names
# ----------------------------------------------------------------------------------------


def test_the_settings_are_those_of_dbt():
    assert SETTINGS["live_weeks"] == LIVE_WEEKS == 12
    assert SETTINGS["discount_pull_pieces"] == PULL_PIECES == 10
    assert SETTINGS["discount_yes_from_score"] == YES_FROM_SCORE == 50
    assert SETTINGS["discount_part_is_high_from"] == PART_IS_HIGH_FROM == 50
    assert SETTINGS["discount_lines_hold_in_weeks"] == WEEKS_NEEDED == 10
    assert SETTINGS["discount_steady_weeks_later"] == STEADY_WEEKS_LATER == 4
    assert SETTINGS["discount_band_width"] == BAND_WIDTH == 10
    # The label "reduced" and the regular price are those of the markdown check of step 1.3.
    assert SETTINGS["reduced_at_most_percent"] == REDUCED_AT_MOST_PERCENT == 95
    assert SETTINGS["regular_price_top_percent"] == REGULAR_PRICE_TOP_PERCENT == 10
    assert LOOKS_BACK_WEEKS == 52
    # "How much we know" is part of the design for the final list. No table of this step
    # uses the two limits, and they are written down with the others.
    assert (KNOWN_HIGH_FROM_PIECES, KNOWN_MEDIUM_FROM_PIECES) == (10, 4)


def test_the_bands_end_where_the_answer_changes():
    """A band holds only scores with a yes or only scores with a no."""
    assert 100 % BAND_WIDTH == 0 and YES_FROM_SCORE % BAND_WIDTH == 0
    assert [lowest for _, lowest, _ in BANDS] == list(range(0, 100, BAND_WIDTH))
    # The bands cover every score from 0 to 100 once. The last one also holds 100.
    scores = [score for _, lowest, highest in BANDS for score in range(lowest, highest + 1)]
    assert scores == list(range(101))


def test_the_names_are_the_ones_of_the_sql(bench):
    tables = built_tables(bench)
    assert tuple(row["line"] for row in tables["discount_score_lines"]) == LINES
    assert LINES == (BOUGHT_ANYWAY, REDUCED_SHARE_LATER)
    assert tuple(row["who"] for row in tables["discount_score"]) == WHO
    first_week = [row for row in tables["discount_score_by_note"] if row["week_start"] == WEEKS[0]]
    assert tuple(row["note"] for row in first_week) == NOTES
    assert [row["band"] for row in tables["discount_score_by_band"]] == [
        f"{lowest} to {highest}" for _, lowest, highest in BANDS
    ]
    assert tuple(row["customer_group"] for row in tables["discount_score_by_group"]) == GROUPS


def test_every_note_has_a_short_name_a_sentence_and_a_rule():
    assert len(NOTES) == len(NOTE_SENTENCES) == len(NOTE_RULES) == 4
    # The short name is what a result table may hold: a plain label of at most 60 characters.
    assert all(len(name) <= 60 and not name.endswith(".") for name in NOTES)
    assert all(sentence.endswith(".") for sentence in NOTE_SENTENCES)
    # The sentence of a note says the same as its short name, in more words.
    assert NOTE_SENTENCES[0] == "Give the discount together with their 12 products."
    assert NOTE_SENTENCES[1].startswith(NOTES[1] + ".")
    assert NOTE_SENTENCES[2] == NOTES[2] + "."
    assert NOTE_SENTENCES[3].startswith(NOTES[3] + ".")
    # The answer is yes or no in words, never a percentage or an amount.
    assert (ANSWER_YES, ANSWER_NO) == ("give a discount", "no discount needed")
    for text in (*NOTES, *NOTE_SENTENCES, ANSWER_YES, ANSWER_NO):
        assert "%" not in text and "percent" not in text


def test_the_rules_in_plain_words_name_the_settings():
    assert list(RULES) == [
        "Who gets a score",
        "Part 1, unlikely to buy on their own",
        "The regular price, and what reduced means",
        "Part 2, buys at reduced prices",
        "The score and the answer",
        "The notes",
        "The weeks of the test",
        "What happened in a week",
        "The first pass line, bought anyway",
        "The second pass line, reduced share later",
        "Against a simple rule",
        "Steady",
    ]
    assert (
        f"reduced pieces + {PULL_PIECES} times the average share"
        in (RULES["Part 2, buys at reduced prices"])
    )
    assert f"from a score of {YES_FROM_SCORE} on" in RULES["The score and the answer"]
    for line in ("The first pass line, bought anyway", "The second pass line, reduced share later"):
        assert f"at least {WEEKS_NEEDED} of the {LIVE_WEEKS} weeks" in RULES[line]
    assert f"{STEADY_WEEKS_LATER} weeks later" in RULES["Steady"]
    assert (
        f"{REDUCED_AT_MOST_PERCENT} percent of that regular price or less"
        in (RULES["The regular price, and what reduced means"])
    )


# ----------------------------------------------------------------------------------------
# The made-up world, and the customers at the limits
# ----------------------------------------------------------------------------------------


def test_everything_builds_and_every_check_passes(world):
    statuses = world["statuses"]
    assert {name for name, status in statuses.items() if status not in ("success", "pass")} == set()
    for table in ("fct_discount_scores", "fct_discount_outcomes"):
        assert statuses[table] == "success"
    for table in DISCOUNT_SCORE.tables:
        assert statuses[table.name] == "success"
    for check in (
        "discount_scores_follow_their_rule",
        "discount_scores_count_only_earlier_purchases",
        "discount_outcomes_follow_the_purchases",
        "discount_score_weekly_adds_up",
        "discount_score_breakdowns_add_up",
        "discount_score_tables_fit_together",
    ):
        assert statuses[check] == "pass"
    # The seventh check needs the replay, which this world does not have.
    assert NEEDS_THE_REPLAY not in statuses


def test_the_regular_prices_of_the_made_up_world_are_what_the_cases_assume(world):
    purchases = world["purchases"]
    as_parts = {
        week: {
            article: round(1024 * regular)
            for article, regular in regular_prices_before(purchases, week).items()
        }
        for week in WEEKS[:2]
    }
    a, b, c = int(PRODUCT_A), int(PRODUCT_B), int(PRODUCT_C)
    # On the first morning of the first live week product B still costs 100 parts, and
    # product C was never sold. A week later both have changed.
    assert as_parts[WEEKS[0]] == {a: FULL, b: CUT}
    assert as_parts[WEEKS[1]] == {a: FULL, b: FULL, c: PRICE_OF_C}
    # The two prices next to the limit of "reduced" fall on its two sides.
    assert is_reduced(JUST_REDUCED / 1024, FULL / 1024)
    assert not is_reduced(JUST_NOT_REDUCED / 1024, FULL / 1024)
    assert (100 * JUST_REDUCED / FULL, 100 * JUST_NOT_REDUCED / FULL) == (94.5, 95.5)


def test_half_of_all_pieces_of_the_first_live_week_were_reduced(world):
    """So that part 2 of a case can be worked out by hand."""
    first = [row for (week, _), row in world["scores"].items() if week == WEEKS[0]]
    assert len(first) == len(CASES) == 21
    assert sum(row["pieces_last_52"] for row in first) == PIECES_OF_ALL
    assert sum(row["reduced_pieces_last_52"] for row in first) == REDUCED_PIECES_OF_ALL
    assert 2 * REDUCED_PIECES_OF_ALL == PIECES_OF_ALL
    for case in CASES:
        # 100 times (reduced + 10 times a half), divided by (pieces + 10), rounded down.
        assert case.part_2 == 100 * (case.reduced + 5) // (case.pieces + 10), case.what
        assert case.part_1 == 5 * case.above, case.what
        assert case.score == case.part_1 * case.part_2 // 100, case.what
        assert case.is_yes == (case.score >= YES_FROM_SCORE), case.what


def test_every_made_up_customer_at_a_limit_gets_what_is_written_next_to_them(world):
    found = {
        row["customer_key"]: row
        for row in customer_weeks_of(world["database"], world["work"])
        if row["week_start"] == WEEKS[0]
    }
    assert set(found) == set(NUMBER.values())
    with duckdb.connect(str(world["database"]), read_only=True) as connection:
        reduced = dict(
            connection.execute(
                "select customer_key, reduced_pieces_last_52 from marts.fct_discount_scores "
                "where week_start = ?",
                [WEEKS[0]],
            ).fetchall()
        )
    for case in CASES:
        row = found[NUMBER[case.what]]
        assert (
            row["part_1"],
            row["pieces_last_52"],
            reduced[NUMBER[case.what]],
            row["part_2"],
            row["discount_score"],
            row["is_yes"],
            row["note_order"],
        ) == (
            case.part_1,
            case.pieces,
            case.reduced,
            case.part_2,
            case.score,
            case.is_yes,
            case.note,
        ), case.what


def test_the_cases_stand_on_each_side_of_every_limit():
    by_what = {case.what: case for case in CASES}
    # The line of the answer: 4,950 is a no, 5,000 and 5,005 are a yes.
    products = {case.part_1 * case.part_2: case.is_yes for case in CASES}
    assert products[4950] is False and products[5000] is True and products[5005] is True
    # Two pairs of customers have the same score of the made-up model, and the same part 1.
    assert sorted(case.above for case in CASES) == [
        *range(5),
        5,
        5,
        *range(7, 11),
        11,
        11,
        *range(13, 21),
    ]
    # Part 2 of 49 and of 50 with a no: the note changes from "their 12 products" to "as a
    # combo". Part 1 of 45 and of 50 with a low part 2: it changes to "something new".
    assert (by_what["has a part 2 of 49"].note, by_what["has a part 2 of 50"].note) == (3, 2)
    assert by_what["has a part 1 of 45 and a part 2 of 49"].note == 3
    assert by_what["has a part 1 of 50 and a part 2 of 49"].note == 4
    # All four notes occur, and so does a score in the lowest and in the highest band.
    assert {case.note for case in CASES} == {1, 2, 3, 4}
    assert min(case.score for case in CASES) == 0 and max(case.score for case in CASES) >= 90


def test_the_first_live_week_as_worked_out_by_hand(world, bench):
    """The first live week of every result table, from the cases alone."""
    outcomes = {
        row["customer_key"]: (
            row["pieces"],
            row["pieces_with_regular_price"],
            row["reduced_pieces"],
        )
        for row in stored(bench, "fct_discount_outcomes")
        if row["week_start"] == WEEKS[0]
    }
    assert outcomes == OUTCOMES_OF_THE_FIRST_LIVE_WEEK

    week = built_tables(bench)["discount_score_weekly"][0]
    assert week["week_start"] == WEEKS[0] and week["last_day"] == WEEKS[0] + timedelta(days=6)
    # 21 customers have a score, and seven of them buy in the week. Six have a yes, and two
    # of those buy. Two of six is the same share as seven of 21, and the first pass line
    # asks for a smaller one: it does not hold in this week.
    assert (week["scored_customers"], week["scored_customers_who_bought"]) == (21, 7)
    assert (week["yes_customers"], week["yes_customers_who_bought"]) == (6, 2)
    assert week["bought_anyway_holds"] is False
    # The yes customers bought four pieces that can be compared, three of them reduced. The
    # no customers bought 19, three of them reduced: the second pass line holds.
    assert (week["yes_pieces"], week["yes_reduced_pieces"]) == (4, 3)
    assert (week["no_pieces"], week["no_reduced_pieces"]) == (19, 3)
    assert week["reduced_share_later_holds"] is True
    # The simple rule takes the six customers with the highest part 2. Three customers have
    # a part 2 of 87 and 30 pieces each, and two places are left: the two with the lower
    # numbers get them. One of the six buys in the week.
    alone = {
        row["customer_key"]
        for row in world["customer_weeks"]
        if row["week_start"] == WEEKS[0] and row["is_yes_by_part_2_alone"]
    }
    assert alone == {
        NUMBER["has a very high score"],
        NUMBER["has parts that multiply to 5,005"],
        NUMBER["has parts that multiply to 4,950"],
        NUMBER["has a yes and buys in the week"],
        NUMBER["paid 94.5 percent of the regular price"],
        NUMBER["has a yes and no score four weeks later"],
    }
    assert week["part_2_alone_customers_who_bought"] == 1
    assert (week["part_2_alone_pieces"], week["part_2_alone_reduced_pieces"]) == (3, 2)
    # Four weeks later one of the six yes customers has no score any more, and at least
    # one still has a yes and one has a no.
    assert week["yes_customers_without_a_score_later"] == 1
    assert week["yes_customers_still_yes_later"] >= 1
    assert week["yes_customers_with_a_no_later"] >= 1
    assert (
        week["yes_customers_still_yes_later"]
        + week["yes_customers_with_a_no_later"]
        + week["yes_customers_without_a_score_later"]
    ) == 6

    notes = [
        row["customers"]
        for row in built_tables(bench)["discount_score_by_note"]
        if row["week_start"] == WEEKS[0]
    ]
    assert notes == [6, 7, 6, 2]
    by_group = {
        row["customer_group"]: (row["scored_customers"], row["yes_customers"])
        for row in built_tables(bench)["discount_score_by_group"]
    }
    assert by_group == {
        "Frequent": (2, 0),
        "Regular": (2, 0),
        "Occasional": (7, 1),
        "New": (2, 1),
        "Back": (1, 0),
        "Slipping away": (7, 4),
        "Gone": (0, 0),
        "No purchase yet": (0, 0),
    }


def test_the_later_weeks_of_the_made_up_world_are_rich_enough(world):
    customer_weeks = world["customer_weeks"]
    weekly = expected_weekly(customer_weeks, 1)
    # Each pass line holds in some weeks and not in others.
    for column in ("bought_anyway_holds", "reduced_share_later_holds"):
        assert {week[column] for week in weekly} == {True, False}, column
    # In a later week a customer has a score who first bought in a live week.
    assert (WEEKS[1], FIRST_BUYS_IN_THE_FIRST_LIVE_WEEK) in world["scores"]
    assert (WEEKS[0], FIRST_BUYS_IN_THE_FIRST_LIVE_WEEK) not in world["scores"]
    assert (WEEKS[3], FIRST_BUYS_IN_THE_THIRD_LIVE_WEEK) in world["scores"]
    for number in (BOUGHT_LONG_AGO_ONLY, BOUGHT_ON_THE_DAY_BEFORE_THE_52_WEEKS, NEVER_BUYS):
        assert not any(customer == number for _, customer in world["scores"])
    # The same pieces of product B count as reduced from the second live week on.
    rose = NUMBER["bought a product before its regular price rose"]
    assert world["scores"][WEEKS[0], rose]["reduced_pieces_last_52"] == 0
    assert world["scores"][WEEKS[1], rose]["reduced_pieces_last_52"] == 20
    # The pieces from 364 days before the first live week are too old a week later.
    edges = NUMBER["bought at both edges of the 52 weeks"]
    assert world["scores"][WEEKS[0], edges]["pieces_last_52"] == 5
    assert world["scores"][WEEKS[1], edges]["pieces_last_52"] == 2
    # A week has a number of scored customers that does not divide 100: part 1 is rounded.
    assert any(
        (100 * above) % (len(scored) - 1)
        for week in WEEKS
        for scored in [[c for w, c in world["scores"] if w == week]]
        for above in range(len(scored))
    )
    # In some week the simple rule and the score pick different customers.
    assert any(row["is_yes"] != row["is_yes_by_part_2_alone"] for row in customer_weeks)


# ----------------------------------------------------------------------------------------
# The SQL against the second calculation
# ----------------------------------------------------------------------------------------


def test_the_scores_equal_the_second_calculation(world, bench):
    assert stored(bench, "fct_discount_scores") == [
        row for _, row in sorted(world["scores"].items())
    ]


def test_the_outcomes_equal_the_second_calculation(world, bench):
    assert stored(bench, "fct_discount_outcomes") == [
        row for _, row in sorted(world["outcomes"].items())
    ]


def test_the_answers_and_the_notes_equal_the_second_calculation(world):
    assert customer_weeks_of(world["database"], world["work"]) == world["customer_weeks"]


@pytest.mark.parametrize("table", [table.name for table in DISCOUNT_SCORE.tables])
def test_a_result_table_equals_the_second_calculation(world, bench, table):
    expected = expected_tables(world["customer_weeks"], world["groups"], 1)
    assert_same(built_tables(bench)[table], expected[table])


def test_the_six_tables_with_small_groups_left_empty(world, tmp_path):
    """The same world once more, with the rule on small groups as for the real tables."""
    copy = tmp_path / world["database"].name
    shutil.copy(world["database"], copy)
    tables = " ".join(table.name for table in DISCOUNT_SCORE.tables)
    statuses = run_dbt("build", copy, tmp_path, smallest_group=SMALLEST_GROUP, select=tables)
    assert {name for name, status in statuses.items() if status not in ("success", "pass")} == set()
    expected = expected_tables(world["customer_weeks"], world["groups"], SMALLEST_GROUP)
    with duckdb.connect(str(copy), read_only=True) as connection:
        found = built_tables(connection)
        for table in DISCOUNT_SCORE.tables:
            assert_same(found[table.name], expected[table.name])
            answer = connection.execute(f"select * from reporting.{table.name}")
            names = [column[0] for column in answer.description]
            check_table(table, names, answer.fetchall(), SMALLEST_GROUP)
    # This world is small: most counts of buyers are counts of 1 to 9 and are left empty.
    # Then a week cannot be judged, and such a week does not count as a week that holds.
    lines = found["discount_score_lines"]
    assert all(line["weeks_not_judged"] > 0 and not line["holds"] for line in lines)
    weekly = found["discount_score_weekly"]
    assert all(week["scored_customers"] >= SMALLEST_GROUP for week in weekly)


# ----------------------------------------------------------------------------------------
# The same on the world that all test files share. It has scores that the real job of the
# replay gave its made-up customers, and it was built with the rule on small groups
# switched on, as for the real tables.
# ----------------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def shared(built_world):
    database, statuses, raw_purchases, ages = built_world
    purchases = [Purchase(row) for row in raw_purchases]
    with duckdb.connect(str(database), read_only=True) as connection:
        model_scores = {
            (customer, week): score
            for customer, week, score in connection.execute(
                "select customer_key, week_start, score_in_millionths from ml.replay_scores"
            ).fetchall()
        }
    scores = expected_scores(purchases, model_scores)
    outcomes = expected_outcomes(purchases)
    return {
        "database": database,
        "work": database.parent,
        "statuses": statuses,
        "purchases": purchases,
        "model_scores": model_scores,
        "scores": scores,
        "outcomes": outcomes,
        "customer_weeks": expected_customer_weeks(scores, outcomes),
        "groups": expected_groups(purchases, list(ages)),
    }


@pytest.fixture
def shared_bench(shared):
    with duckdb.connect(str(shared["database"]), read_only=True) as connection:
        yield connection


def test_the_seven_checks_pass_on_the_shared_world(shared):
    for check in (
        "discount_scores_follow_their_rule",
        "discount_scores_count_only_earlier_purchases",
        "discount_outcomes_follow_the_purchases",
        "discount_scores_fit_the_replay",
        "discount_score_weekly_adds_up",
        "discount_score_breakdowns_add_up",
        "discount_score_tables_fit_together",
    ):
        assert shared["statuses"][check] == "pass"
    for table in ("fct_discount_scores", "fct_discount_outcomes"):
        assert shared["statuses"][table] == "success"
    for table in DISCOUNT_SCORE.tables:
        assert shared["statuses"][table.name] == "success"


def test_the_two_tables_of_the_shared_world_equal_the_second_calculation(shared, shared_bench):
    assert stored(shared_bench, "fct_discount_scores") == [
        row for _, row in sorted(shared["scores"].items())
    ]
    assert stored(shared_bench, "fct_discount_outcomes") == [
        row for _, row in sorted(shared["outcomes"].items())
    ]
    assert customer_weeks_of(shared["database"], shared["work"]) == shared["customer_weeks"]
    # The scored customers are those of the replay, row for row.
    assert set(shared["scores"]) == {(week, customer) for customer, week in shared["model_scores"]}


def test_the_six_tables_of_the_shared_world_equal_the_second_calculation(shared, shared_bench):
    expected = expected_tables(shared["customer_weeks"], shared["groups"], SMALLEST_GROUP)
    found = built_tables(shared_bench)
    for table in DISCOUNT_SCORE.tables:
        assert_same(found[table.name], expected[table.name])
    # This world sits on both sides of the rule on small groups: counts that are shown, and
    # counts that are left empty.
    counts = [
        week[name]
        for week in expected["discount_score_weekly"]
        for name in ("scored_customers", "yes_customers", "yes_customers_who_bought")
    ]
    assert any(count is None for count in counts)
    assert any(count is not None and count >= SMALLEST_GROUP for count in counts)


def test_the_six_tables_may_be_printed_as_they_are(shared_bench):
    """The rules for a public log find no count of 1 to 9 customers in the six tables."""
    for table in DISCOUNT_SCORE.tables:
        answer = shared_bench.execute(f"select * from reporting.{table.name}")
        names = [column[0] for column in answer.description]
        check_table(table, names, answer.fetchall(), SMALLEST_GROUP)


def test_the_six_tables_of_the_shared_world_with_every_count_shown(shared, tmp_path):
    """The shared world once more, with the rule on small groups switched off."""
    copy = tmp_path / shared["database"].name
    shutil.copy(shared["database"], copy)
    tables = " ".join(table.name for table in DISCOUNT_SCORE.tables)
    statuses = run_dbt("build", copy, tmp_path, select=tables)
    assert {name for name, status in statuses.items() if status not in ("success", "pass")} == set()
    expected = expected_tables(shared["customer_weeks"], shared["groups"], 1)
    with duckdb.connect(str(copy), read_only=True) as connection:
        found = built_tables(connection)
    for table in DISCOUNT_SCORE.tables:
        assert_same(found[table.name], expected[table.name])
    # Nobody without a purchase in the last 52 weeks has a score.
    assert [row["scored_customers"] for row in found["discount_score_by_group"][6:]] == [0, 0]
    # The check of the step reads the weekly table, and the table of the lines says the same.
    check = the_check(found)
    assert [(line.weeks_that_hold, line.weeks_not_judged, line.holds) for line in check.lines] == [
        (row["weeks_that_hold"], row["weeks_not_judged"], row["holds"])
        for row in found["discount_score_lines"]
    ]


# ----------------------------------------------------------------------------------------
# The first day of a week is a cut-off date
# ----------------------------------------------------------------------------------------


def rows_of(database: Path, query: str, *values: object) -> list[tuple]:
    with duckdb.connect(str(database), read_only=True) as connection:
        return connection.execute(query, list(values)).fetchall()


SCORES_UP_TO = "select * from marts.fct_discount_scores where week_start <= ? order by all"
SCORES_AFTER = "select * from marts.fct_discount_scores where week_start > ? order by all"


def without_the_purchases_from(database: Path, copy: Path, day: date) -> Path:
    """A copy of the test bench in which nothing was bought from a day on."""
    copy.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(database, copy)
    with duckdb.connect(str(copy)) as connection:
        connection.execute("delete from marts.fct_purchases where purchase_date >= ?", [day])
    return copy


@pytest.mark.parametrize("week", [WEEKS[0], WEEKS[5], WEEKS[-1]])
def test_no_score_changes_when_the_purchases_from_its_week_on_are_removed(world, tmp_path, week):
    """Remove every purchase from the first day of a week on, and build the scores again.

    Every score of that week and of the weeks before has to stay as it was. If a score had
    used a purchase or a price of its own week or of a later one, it would now be another.
    """
    database = world["database"]
    cut = without_the_purchases_from(database, tmp_path / database.name, week)
    statuses = run_dbt("run", cut, tmp_path, select="fct_discount_scores")
    assert statuses["fct_discount_scores"] == "success"
    assert rows_of(cut, SCORES_UP_TO, week) == rows_of(database, SCORES_UP_TO, week)
    # The purchases that were removed did count for the weeks after it.
    if week != WEEKS[-1]:
        assert rows_of(cut, SCORES_AFTER, week) != rows_of(database, SCORES_AFTER, week)


# Three ways in which the SQL of the step could use what the first morning of a week cannot
# know. Each is one changed line: a "before the week" that becomes "before the week, or in
# it". The table, the line as it is, the line as it would be wrong, the check in dbt that
# has to notice, and whether the table is one of scores, which nothing of the week may move.
THE_WEEK_IS_NOT_BEFORE_ITSELF = (
    "        on sold.sold_in_week < live_weeks.week_start\n",
    "        on sold.sold_in_week <= live_weeks.week_start\n",
)
LOOKS_AHEAD = {
    "the regular price of a week counts the pieces sold in that week": (
        "fct_discount_scores",
        *THE_WEEK_IS_NOT_BEFORE_ITSELF,
        "discount_scores_count_only_earlier_purchases",
    ),
    "the pieces of a customer include what they buy in the week": (
        "fct_discount_scores",
        "        and purchases.week_start < scores.week_start\n",
        "        and purchases.week_start <= scores.week_start\n",
        "discount_scores_count_only_earlier_purchases",
    ),
    "what a buyer paid is set against a regular price that knows the week": (
        "fct_discount_outcomes",
        *THE_WEEK_IS_NOT_BEFORE_ITSELF,
        "discount_outcomes_follow_the_purchases",
    ),
}


@pytest.mark.parametrize("how", LOOKS_AHEAD)
def test_sql_that_looks_ahead_is_noticed(world, tmp_path, how):
    """Change the SQL so that it looks ahead, and every guard has to fail."""
    database, work = world["database"], world["work"]
    table, right, wrong, check = LOOKS_AHEAD[how]
    query = finished_query(work, table)
    assert query.count(right) == 1

    def build_the_faulty_table(where: Path) -> None:
        with duckdb.connect(str(where)) as connection:
            connection.execute(
                f"create or replace table marts.{table} as " + query.replace(right, wrong)
            )

    # The query names the database by the name of its file, so each copy keeps that name.
    faulty = tmp_path / "faulty" / database.name
    faulty.parent.mkdir()
    shutil.copy(database, faulty)
    build_the_faulty_table(faulty)
    everything = f"select * from marts.{table} order by week_start, customer_key"
    assert rows_of(faulty, everything) != rows_of(database, everything)

    # The second calculation in Python does not agree with the faulty table.
    expected = world["scores"] if table == "fct_discount_scores" else world["outcomes"]
    as_rows = [tuple(row.values()) for _, row in sorted(expected.items())]
    assert rows_of(database, everything) == as_rows
    assert rows_of(faulty, everything) != as_rows

    # The test on made-up rows: with the purchases from the first live week on removed, a
    # score of that week comes out differently, which a score that looks at nothing of its
    # week never does.
    if table == "fct_discount_scores":
        cut = without_the_purchases_from(faulty, tmp_path / "cut" / database.name, WEEKS[0])
        build_the_faulty_table(cut)
        assert rows_of(cut, SCORES_UP_TO, WEEKS[0]) != rows_of(faulty, SCORES_UP_TO, WEEKS[0])

    # The check in dbt, which also runs on the real data at every build.
    assert run_dbt("test", faulty, tmp_path, select=check)[check] == "fail"


def test_the_check_notices_a_regular_price_that_knows_its_week(world):
    """The second part of the check, which goes through what a regular price is.

    The regular prices are not stored, so no table of them can be spoiled. The query of the
    check itself is changed: the step that finds the regular prices looks at the week too.
    """
    name = "discount_scores_count_only_earlier_purchases"
    query = finished_query(world["work"], name)
    right, wrong = THE_WEEK_IS_NOT_BEFORE_ITSELF
    assert query.count(right) == 1
    assert rows_of(world["database"], query) == []
    reported = {
        (week, article, what)
        for week, _, article, what in rows_of(world["database"], query.replace(right, wrong))
        if article is not None
    }
    # Product B was sold at 100 parts before the first live week. A regular price of 200
    # parts is no price of an earlier piece.
    assert (
        WEEKS[0],
        int(PRODUCT_B),
        "the regular price of a week does not follow its rule",
    ) in reported
    # Product C was first sold in the first live week. It has no regular price for it.
    assert (
        WEEKS[0],
        int(PRODUCT_C),
        "a product has a regular price for a week before which it was not sold",
    ) in reported


# ----------------------------------------------------------------------------------------
# The test of the step: do both pass lines hold in enough weeks?
# ----------------------------------------------------------------------------------------


def made_up_week(
    bought_anyway: bool | None = True, reduced_share_later: bool | None = True
) -> dict:
    """One week of the weekly table that holds only what the check reads.

    The counts are made up so that each line holds, does not hold, or cannot be judged.
    """
    week = {
        "scored_customers": 1000,
        "scored_customers_who_bought": 100,
        "yes_customers": 200,
        # A tenth of all scored customers bought. Fewer of the yes customers have to.
        "yes_customers_who_bought": 10 if bought_anyway else 20,
        "yes_pieces": 40,
        "yes_reduced_pieces": 30,
        "no_pieces": 400,
        # Three quarters of the pieces of the yes customers were reduced.
        "no_reduced_pieces": 200 if reduced_share_later else 300,
    }
    if bought_anyway is None:
        week["yes_customers_who_bought"] = None
    if reduced_share_later is None:
        week["no_pieces"] = week["no_reduced_pieces"] = None
    return week


def made_up_tables(weeks: list[dict]) -> dict[str, list[dict]]:
    return {"discount_score_weekly": weeks}


def test_the_score_passes_when_both_lines_hold_in_every_week():
    check = the_check(made_up_tables([made_up_week() for _ in range(LIVE_WEEKS)]))
    assert check.passes and check.verdict == PASSES
    assert [line.name for line in check.lines] == list(LINES)
    assert [(line.weeks, line.weeks_that_hold, line.weeks_not_judged) for line in check.lines] == [
        (12, 12, 0),
        (12, 12, 0),
    ]


@pytest.mark.parametrize(
    ("weeks_bought_anyway", "weeks_reduced_share_later", "passes"),
    [
        (10, 10, True),
        (10, 12, True),
        (12, 10, True),
        # One week short of the ten that a line needs.
        (9, 12, False),
        (12, 9, False),
        (9, 9, False),
        (0, 12, False),
        (12, 0, False),
    ],
)
def test_each_line_needs_ten_of_the_twelve_weeks(
    weeks_bought_anyway, weeks_reduced_share_later, passes
):
    weeks = [
        made_up_week(number < weeks_bought_anyway, number < weeks_reduced_share_later)
        for number in range(LIVE_WEEKS)
    ]
    check = the_check(made_up_tables(weeks))
    assert check.bought_anyway.weeks_that_hold == weeks_bought_anyway
    assert check.reduced_share_later.weeks_that_hold == weeks_reduced_share_later
    assert check.bought_anyway.holds == (weeks_bought_anyway >= WEEKS_NEEDED)
    assert check.reduced_share_later.holds == (weeks_reduced_share_later >= WEEKS_NEEDED)
    assert check.passes == passes
    assert check.verdict == (PASSES if passes else DOES_NOT_PASS)


def test_a_week_that_cannot_be_judged_does_not_count_as_a_week_that_holds():
    # Three weeks in which a count that the first line needs is not shown.
    weeks = [made_up_week(None if number < 3 else True) for number in range(LIVE_WEEKS)]
    check = the_check(made_up_tables(weeks))
    assert (check.bought_anyway.weeks_that_hold, check.bought_anyway.weeks_not_judged) == (9, 3)
    assert not check.bought_anyway.holds and check.reduced_share_later.holds
    assert not check.passes
    # The same for the second line.
    weeks = [made_up_week(True, None if number < 3 else True) for number in range(LIVE_WEEKS)]
    check = the_check(made_up_tables(weeks))
    assert check.reduced_share_later.weeks_not_judged == 3
    assert check.bought_anyway.holds and not check.reduced_share_later.holds


def test_the_first_line_at_its_limit():
    week = made_up_week()
    # 19 of 200 yes customers is a smaller share than 100 of 1,000. 20 of 200 is the same
    # share, and the line asks for a smaller one.
    assert bought_anyway_holds_in(week | {"yes_customers_who_bought": 19}) is True
    assert bought_anyway_holds_in(week | {"yes_customers_who_bought": 20}) is False
    assert bought_anyway_holds_in(week | {"yes_customers_who_bought": 21}) is False
    # A week without a yes customer has nothing that could hold.
    nobody = week | {"yes_customers": 0, "yes_customers_who_bought": 0}
    assert bought_anyway_holds_in(nobody) is False
    for name in (
        "scored_customers",
        "scored_customers_who_bought",
        "yes_customers",
        "yes_customers_who_bought",
    ):
        assert bought_anyway_holds_in(week | {name: None}) is None


def test_the_second_line_at_its_limit():
    week = made_up_week()
    # 30 of 40 pieces of the yes customers were reduced: three quarters. 299 of 400 is a
    # smaller share, and 300 of 400 is the same share, where the line asks for a larger one.
    assert reduced_share_later_holds_in(week | {"no_reduced_pieces": 299}) is True
    assert reduced_share_later_holds_in(week | {"no_reduced_pieces": 300}) is False
    assert reduced_share_later_holds_in(week | {"no_reduced_pieces": 301}) is False
    # A group that bought no piece that can be compared has no share.
    assert reduced_share_later_holds_in(week | {"yes_pieces": 0, "yes_reduced_pieces": 0}) is False
    assert reduced_share_later_holds_in(week | {"no_pieces": 0, "no_reduced_pieces": 0}) is False
    for name in ("yes_pieces", "yes_reduced_pieces", "no_pieces", "no_reduced_pieces"):
        assert reduced_share_later_holds_in(week | {name: None}) is None


def test_the_check_needs_all_twelve_weeks():
    with pytest.raises(ScoreError, match="exactly 12 weeks"):
        the_check(made_up_tables([made_up_week() for _ in range(LIVE_WEEKS - 1)]))


def test_the_check_reads_the_tables_of_the_made_up_world(world, bench):
    """The check in Python and the tables of dbt say the same, line for line and week for week."""
    tables = built_tables(bench)
    check = the_check(tables)
    lines = tables["discount_score_lines"]
    assert [
        (line.name, line.weeks, line.weeks_that_hold, line.weeks_not_judged, line.holds)
        for line in check.lines
    ] == [
        (row["line"], row["weeks"], row["weeks_that_hold"], row["weeks_not_judged"], row["holds"])
        for row in lines
    ]
    assert all(row["weeks_needed"] == WEEKS_NEEDED for row in lines)
    for week in tables["discount_score_weekly"]:
        assert bought_anyway_holds_in(week) == week["bought_anyway_holds"]
        assert reduced_share_later_holds_in(week) == week["reduced_share_later_holds"]
    assert check.verdict == (PASSES if all(row["holds"] for row in lines) else DOES_NOT_PASS)
    assert discount_score.the_check is the_check
