"""The markdown check of step 1.3, tested on a made-up world that is built for its limits.

The check sorts prices with a few limits: a piece is reduced at 95 percent of the regular price
or less, the regular price is the one that a tenth of the pieces reached, a product day is busy
from 10 pieces on. A mistake at such a limit, like "less than" where "at most" was meant, moves
only a few pieces and is easy to miss. So this file builds a small world in which a piece sits
on each side of every limit, and often right on it.

Every customer, product and purchase here is made up. They feed no result, no chart and no
example of the project.

The tables that dbt builds from this world are compared with the second calculation in plain
Python (tests/test_result_tables.py). A few figures are also worked out by hand in this file,
so that not everything rests on that second calculation.

The file also tests the four pass lines of the check, on small made-up tables.
"""

from __future__ import annotations

from collections import Counter
from datetime import date, timedelta
from pathlib import Path

import duckdb
import pytest
import yaml
from local_bench import (
    DBT_PROJECT,
    NEEDS_THE_SCORES,
    all_days,
    fill_raw_tables,
    made_up_id,
    made_up_product,
    run_dbt,
)
from test_result_tables import (
    MARKDOWN_TABLES,
    Purchase,
    assert_same,
    built_table,
    by,
    calendar,
    expected_markdown_check,
    most_common_price,
    percent_of,
    price_reached_by_the_top_tenth,
)

from retail.reports.markdown_check import (
    ABOVE_AT_LEAST_PERCENT,
    EARLY_SHARE_AT_MOST_OF_LATE,
    EARLY_WEEKS,
    LATE_FROM_WEEK,
    ON_REDUCED_DAYS_AT_LEAST,
    REDUCED_AT_MOST_PERCENT,
    REDUCED_SHARE_AT_LEAST,
    REDUCED_SHARE_AT_MOST,
    REGULAR_PRICE_TOP_PERCENT,
    SAME_ANSWER_AT_LEAST,
    pass_lines,
    verdict,
)

# ----------------------------------------------------------------------------------------
# The made-up world
# ----------------------------------------------------------------------------------------

DAILY = "0900000001"  # one piece on every day, always at the same price
EDGE = "0600000001"  # prices right at the limits of "reduced" and "above"
STARTS_LOW = "0600000002"  # cheap in its first weeks, dearer later
ODD_HIGH = "0600000003"  # two early pieces at twice the price of all the others
DAYS = "0600000004"  # product days of every size, with mixed prices
NEWEST = "0600000005"  # first sold in the last week of the data
TENTH = "0600000006"  # exactly a tenth of its pieces reached the top price
UNDER_A_TENTH = "0600000007"  # a little less than a tenth did
# A "ladder" is sold once, on one day, with every piece at another price. The number says how
# many prices that is: one on each side of every limit between the groups of price levels.
LADDERS = {steps: f"07000000{steps:02d}" for steps in (3, 4, 5, 6, 10, 11, 20, 21)}

FIRST_DAY_OF_YEAR_2 = date(2019, 9, 25)
LAST_WEEK_OF_YEAR_1 = date(2019, 9, 18)
LAST_WEEK_OF_THE_DATA = date(2020, 9, 16)


def price(parts: int) -> str:
    """A price of so many 1024ths, written as the files write prices.

    A computer holds such a number exactly. So a price of 191 parts is exactly 95.5 percent
    of a price of 200 parts, and the test can stand right on a limit.
    """
    return f"{parts / 1024:.10f}"


def made_up_world() -> tuple[list[tuple], list[tuple], list[tuple]]:
    """The raw rows of customers, products and purchases."""
    customers = [
        (made_up_id(1), "1.0", None, "ACTIVE", "NONE", "30", made_up_id(7)),
        (made_up_id(2), None, "1.0", "ACTIVE", "Regularly", "45", made_up_id(8)),
    ]
    articles = [DAILY, EDGE, STARTS_LOW, ODD_HIGH, DAYS, NEWEST, TENTH, UNDER_A_TENTH]
    articles += list(LADDERS.values())
    products = [
        made_up_product(article, f"Made-up product {article}", "It does not exist.")
        for article in articles
    ]

    # Customer 1 buys one piece of the same product on every day, so every week exists.
    purchases = [(day.isoformat(), made_up_id(1), DAILY, price(64), "2") for day in all_days()]

    def buy(day: date, article: str, parts: int, pieces: int = 1, channel: str = "1") -> None:
        row = (day.isoformat(), made_up_id(2), article, price(parts), channel)
        purchases.extend([row] * pieces)

    def week(number: int, first: date) -> date:
        return first + timedelta(weeks=number)

    # EDGE is first sold in the first week of year 2. Its regular price is 200 parts: 12 of
    # its 21 pieces reached it. Only 2 of 21 cost more, which is a little less than a tenth.
    buy(week(0, FIRST_DAY_OF_YEAR_2), EDGE, 200, pieces=2)
    # In its first four weeks two prices are level, 200 and 190. The higher one is the early
    # price. 190 parts are exactly 95 percent: reduced.
    buy(week(3, FIRST_DAY_OF_YEAR_2), EDGE, 190, pieces=2)
    # 191 parts are 95.5 percent, which is rounded up to 96: not reduced. 189 parts are 94.5
    # percent, rounded up to 95: reduced.
    buy(week(4, FIRST_DAY_OF_YEAR_2), EDGE, 191)
    buy(week(4, FIRST_DAY_OF_YEAR_2), EDGE, 189)
    # 209 parts are 104.5 percent, rounded up to 105: above. 208 parts are 104 percent.
    buy(week(12, FIRST_DAY_OF_YEAR_2), EDGE, 209)
    buy(week(12, FIRST_DAY_OF_YEAR_2), EDGE, 208)
    buy(week(13, FIRST_DAY_OF_YEAR_2), EDGE, 200, pieces=8)
    # Week 51 of its life is the last week of the data.
    buy(week(51, FIRST_DAY_OF_YEAR_2), EDGE, 100, pieces=5)

    # STARTS_LOW is first sold in the last week of year 1, one week too early to count as a
    # product of year 2. Its early price is 100 parts, its regular price 200.
    buy(LAST_WEEK_OF_YEAR_1, STARTS_LOW, 100, pieces=6)
    buy(week(11, LAST_WEEK_OF_YEAR_1), STARTS_LOW, 200, pieces=4)

    # ODD_HIGH: two pieces at 400 parts in its first week, then 30 at 200. Two of 32 are less
    # than a tenth, so the regular price is 200, while the highest and the early price are 400.
    buy(date(2019, 1, 2), ODD_HIGH, 400, pieces=2)
    for day in (date(2019, 2, 13), date(2019, 2, 14), date(2019, 2, 15)):
        buy(day, ODD_HIGH, 200, pieces=10)

    # NEWEST has only its week 0.
    buy(LAST_WEEK_OF_THE_DATA, NEWEST, 150, pieces=3)

    # TENTH: 2 of 20 pieces at 128 parts. That is exactly a tenth, so 128 is the regular price
    # and the other 18 pieces, at half of it, are reduced.
    buy(date(2020, 1, 1), TENTH, 128, pieces=2)
    buy(date(2020, 1, 15), TENTH, 64, pieces=18)
    # UNDER_A_TENTH: 2 of 21 pieces at 128 parts. That is less than a tenth, so the regular
    # price is 64 parts and nothing is reduced.
    buy(date(2018, 11, 7), UNDER_A_TENTH, 64, pieces=19)
    buy(date(2018, 12, 12), UNDER_A_TENTH, 128, pieces=2)

    # DAYS: one product day of each size, on each side of every limit between the sizes. Its
    # regular price is 200 parts. Each day mixes prices in another way.
    first = date(2018, 10, 3)
    # 2 pieces, two prices level: the higher one is the price of the day.
    buy(first, DAYS, 200)
    buy(first, DAYS, 100)
    # 4 pieces: most are reduced, so the price of the day is a reduced price.
    buy(week(1, first), DAYS, 100, pieces=3)
    buy(week(1, first), DAYS, 200)
    # 5 pieces at one price.
    buy(week(2, first), DAYS, 200, pieces=5)
    # 9 pieces: 4 are reduced on a day when most paid the regular price.
    buy(week(3, first), DAYS, 200, pieces=5)
    buy(week(3, first), DAYS, 190, pieces=4)
    # 10 pieces, a busy day: 6 are reduced, and so is the price of the day. The other sales
    # channel has a product day of its own on the same day, with another price.
    buy(week(4, first), DAYS, 100, pieces=6)
    buy(week(4, first), DAYS, 200, pieces=4)
    buy(week(4, first), DAYS, 200, pieces=3, channel="2")
    # 19 pieces: 9 are reduced on a day when most paid the regular price.
    buy(week(5, first), DAYS, 200, pieces=10)
    buy(week(5, first), DAYS, 100, pieces=9)
    # 20 pieces, two prices level: the higher one is the price of the day, so the 10 reduced
    # pieces were not bought on a reduced day.
    buy(week(6, first), DAYS, 200, pieces=10)
    buy(week(6, first), DAYS, 100, pieces=10)
    # 49 pieces, all reduced.
    buy(week(7, first), DAYS, 100, pieces=49)
    # 50 pieces around a price of the day of 200 parts: 5 each at 104.5, 104, 95.5 and 95
    # percent of it. Only the middle two are "at" the price of the day.
    buy(week(8, first), DAYS, 200, pieces=30)
    for parts in (209, 208, 191, 190):
        buy(week(8, first), DAYS, parts, pieces=5)

    # The ladders: so many pieces on one day, each one part dearer than the one before.
    for place, (steps, article) in enumerate(LADDERS.items()):
        for step in range(steps):
            buy(date(2019, 3, 6) + timedelta(days=place), article, 300 + step)

    return customers, products, purchases


@pytest.fixture(scope="module")
def world(tmp_path_factory) -> tuple[Path, dict[str, str], list[Purchase]]:
    """The test bench after "dbt build" on the made-up world, and its purchases."""
    customers, products, purchases = made_up_world()
    work = tmp_path_factory.mktemp("markdown")
    database = work / "bench.duckdb"
    fill_raw_tables(database, customers, products, purchases)
    # Everything but the tables of step 2.2 that need the scores of a model. This file
    # does not test them.
    statuses = run_dbt("build", database, work, exclude=NEEDS_THE_SCORES)
    return database, statuses, [Purchase(row) for row in purchases]


@pytest.fixture
def bench(world):
    with duckdb.connect(str(world[0]), read_only=True) as connection:
        yield connection


@pytest.fixture(scope="module")
def purchases(world) -> list[Purchase]:
    return world[2]


def test_everything_builds_and_every_check_passes(world):
    _, statuses, _ = world
    assert {name for name, status in statuses.items() if status not in ("success", "pass")} == set()
    assert set(MARKDOWN_TABLES) <= set(statuses)


def test_the_made_up_world_has_a_piece_on_each_side_of_every_limit(purchases):
    products = by(purchases, lambda p: p.article)
    prices = {article: [p.price for p in rows] for article, rows in products.items()}
    regular = {article: price_reached_by_the_top_tenth(paid) for article, paid in prices.items()}

    # The regular price: a product whose top price was reached by exactly a tenth of its
    # pieces, and two where a little less than a tenth reached a higher price.
    def reached_the_top(article: str) -> tuple[int, int]:
        paid = prices[int(article)]
        return sum(1 for one in paid if one == max(paid)), len(paid)

    assert reached_the_top(TENTH) == (2, 20) and regular[int(TENTH)] == max(prices[int(TENTH)])
    assert reached_the_top(UNDER_A_TENTH) == (2, 21)
    assert regular[int(UNDER_A_TENTH)] == min(prices[int(UNDER_A_TENTH)])
    above_regular = [one for one in prices[int(EDGE)] if one > regular[int(EDGE)]]
    assert (len(above_regular), len(prices[int(EDGE)])) == (2, 21)

    # Reduced or not: percentages on both sides of the limit, and two prices that are exactly
    # half a percent away from a whole one. A half is rounded up.
    percents = Counter(percent_of(p.price, regular[p.article]) for p in purchases)
    assert {50, 95, 96, 100, 104, 105} <= set(percents)
    assert REDUCED_AT_MOST_PERCENT == 95 and ABOVE_AT_LEAST_PERCENT == 105
    assert 100 * 191 / 200 == 95.5 and percent_of(191 / 1024, 200 / 1024) == 96
    assert 100 * 189 / 200 == 94.5 and percent_of(189 / 1024, 200 / 1024) == 95
    assert 100 * 209 / 200 == 104.5 and percent_of(209 / 1024, 200 / 1024) == 105
    # Prices far above the regular price exist, so the row "105 and more" adds several up.
    assert max(percents) > ABOVE_AT_LEAST_PERCENT

    # The early price: a product whose first four weeks have two prices that are level, and
    # one whose early price is not its regular price.
    first_week = {article: min(p.week for p in rows) for article, rows in products.items()}

    def early_prices(article: str) -> list[float]:
        start = first_week[int(article)]
        rows = products[int(article)]
        return [p.price for p in rows if (p.week - start).days < 7 * EARLY_WEEKS]

    level = Counter(early_prices(EDGE)).most_common()
    assert len(level) == 2 and level[0][1] == level[1][1]
    assert most_common_price(early_prices(EDGE)) == max(early_prices(EDGE))
    assert most_common_price(early_prices(STARTS_LOW)) < regular[int(STARTS_LOW)]
    assert most_common_price(early_prices(ODD_HIGH)) > regular[int(ODD_HIGH)]
    # A piece in the last of the early weeks, and one in the week after.
    weeks_of_edge = {(p.week - first_week[int(EDGE)]).days // 7 for p in products[int(EDGE)]}
    assert {EARLY_WEEKS - 1, EARLY_WEEKS} <= weeks_of_edge

    # Product days: every size on each side of each limit, a day with two prices that are
    # level, and one product on one day in both sales channels.
    days = by(purchases, lambda p: (p.article, p.channel, p.day))
    assert {1, 2, 4, 5, 9, 10, 19, 20, 49, 50} <= {len(rows) for rows in days.values()}
    assert any(
        len(rows) >= 10 and len(set(Counter(p.price for p in rows).values())) == 1
        for rows in days.values()
        if len({p.price for p in rows}) == 2
    )
    assert any((article, 3 - channel, day) in days for article, channel, day in days)

    # The number of prices of a product: every group, with a product on each side of a limit.
    how_many_prices = {len(set(paid)) for paid in prices.values()}
    assert {1, 2, 3, 4, 5, 6, 10, 11, 20, 21} <= how_many_prices

    # The life of a product: one first sold in the first week of year 2 and one in the week
    # before, one that reaches week 51, and one that has only its week 0.
    assert first_week[int(EDGE)] == FIRST_DAY_OF_YEAR_2
    assert calendar(first_week[int(EDGE)])["data_year"] == 2
    assert first_week[int(STARTS_LOW)] == FIRST_DAY_OF_YEAR_2 - timedelta(days=7)
    assert calendar(first_week[int(STARTS_LOW)])["data_year"] == 1
    assert {0, 3, 4, 12, 13, 51} <= weeks_of_edge
    assert {p.week for p in products[int(NEWEST)]} == {LAST_WEEK_OF_THE_DATA}


@pytest.mark.parametrize("table", MARKDOWN_TABLES)
def test_the_sql_and_the_second_calculation_agree(bench, purchases, table):
    expected = expected_markdown_check(purchases)[table]
    assert_same(built_table(bench, table, MARKDOWN_TABLES[table]), expected)


def test_every_group_of_every_table_occurs(bench):
    counts = {
        "markdown_price_levels": 8,
        "markdown_same_day": 6,
        "markdown_weekly": 105,
        "markdown_by_channel": 2,
        # A piece that is reduced against a lower regular price is also reduced against the
        # highest price. That leaves five of the eight combinations of three answers.
        "markdown_methods": 5,
    }
    for table, rows in counts.items():
        assert bench.execute(f"select count(*) from reporting.{table}").fetchone() == (rows,)


def test_the_weeks_on_sale_as_worked_out_by_hand(bench):
    """Three products were first sold in year 2: EDGE, TENTH and NEWEST. STARTS_LOW was first
    sold one week before year 2 and is not counted."""
    rows = bench.execute(
        "select weeks_on_sale, products, pieces, reduced_pieces "
        "from reporting.markdown_by_weeks_on_sale order by 1"
    ).fetchall()
    assert rows == [
        # EDGE: 2 pieces at its regular price. TENTH: 2 pieces at its top price. NEWEST: 3.
        (0, 3, 7, 0),
        # TENTH: 18 pieces at half of the price that a tenth of its pieces reached.
        (2, 1, 18, 18),
        # EDGE at exactly 95 percent: reduced.
        (3, 1, 2, 2),
        # EDGE at 95.5 percent, which counts as 96, and at 94.5 percent, which counts as 95.
        (4, 1, 2, 1),
        # EDGE above its regular price.
        (12, 1, 2, 0),
        (13, 1, 8, 0),
        # EDGE at half of its regular price, in the last week of the data.
        (51, 1, 5, 5),
    ]


def test_the_busy_days_as_worked_out_by_hand(bench):
    rows = bench.execute(
        "select day_size_order, product_days, pieces, reduced_pieces, "
        "reduced_pieces_on_reduced_days from reporting.markdown_same_day "
        "where is_busy_day order by 1"
    ).fetchall()
    assert rows == [
        # 10 to 19 pieces. DAYS with 10 pieces: 6 reduced, on a reduced day. DAYS with 19: 9
        # reduced, on a day when most paid the regular price. TENTH with 18: all reduced, on a
        # reduced day. And without a reduced piece: UNDER_A_TENTH with 19, ODD_HIGH three
        # times with 10, the ladders with 10 and 11.
        (4, 9, 10 + 19 + 18 + 19 + 30 + 10 + 11, 6 + 9 + 18, 6 + 18),
        # 20 to 49 pieces. DAYS with 20: 10 reduced, but two prices are level and the higher
        # one is the price of the day. DAYS with 49: all reduced. The ladders with 20 and 21:
        # a tenth of their pieces reached 318 parts, and their four cheapest pieces, at 300 to
        # 303 parts, cost at most 95 percent of that (303 of 318 is 95.3 percent). All prices
        # of a ladder are level, so its highest price is the price of the day.
        (5, 4, 20 + 49 + 20 + 21, 10 + 49 + 4 + 4, 49),
        # 50 pieces or more. DAYS with 50: the 5 pieces at exactly 95 percent are reduced, on
        # a day when most paid the regular price.
        (6, 1, 50, 5, 0),
    ]


# ----------------------------------------------------------------------------------------
# The settings and the four pass lines
# ----------------------------------------------------------------------------------------


def test_the_sql_and_the_pass_lines_use_the_same_settings():
    project = yaml.safe_load((DBT_PROJECT / "dbt_project.yml").read_text(encoding="utf-8"))
    settings = project["vars"]
    assert settings["regular_price_top_percent"] == REGULAR_PRICE_TOP_PERCENT
    assert settings["reduced_at_most_percent"] == REDUCED_AT_MOST_PERCENT
    assert settings["above_at_least_percent"] == ABOVE_AT_LEAST_PERCENT
    assert settings["early_weeks"] == EARLY_WEEKS
    # "At" a price is as wide above it as below it.
    assert ABOVE_AT_LEAST_PERCENT - 100 == 100 - REDUCED_AT_MOST_PERCENT


def made_up_tables(
    reduced: float = 0.30,
    same_answer: float = 0.95,
    on_reduced_days: float = 0.90,
    early: float = 0.05,
    late: float = 0.40,
) -> dict[str, list[dict]]:
    """Four tiny tables with the figures a test asks for. Each counts 1,000 pieces."""

    def pieces(share: float) -> int:
        return round(1000 * share)

    return {
        "markdown_depth": [
            {"percent_of_regular_price": 60, "is_reduced": True, "pieces": pieces(reduced)},
            {"percent_of_regular_price": 100, "is_reduced": False, "pieces": pieces(1 - reduced)},
        ],
        "markdown_methods": [
            {"all_three_agree": True, "pieces": pieces(same_answer)},
            {"all_three_agree": False, "pieces": pieces(1 - same_answer)},
        ],
        "markdown_same_day": [
            # A day that is not busy does not count, whatever it says.
            {"is_busy_day": False, "reduced_pieces": 500, "reduced_pieces_on_reduced_days": 0},
            {
                "is_busy_day": True,
                "reduced_pieces": 1000,
                "reduced_pieces_on_reduced_days": pieces(on_reduced_days),
            },
        ],
        "markdown_by_weeks_on_sale": [
            {"weeks_on_sale": 0, "pieces": 500, "reduced_pieces": pieces(early) // 2},
            {"weeks_on_sale": EARLY_WEEKS - 1, "pieces": 500, "reduced_pieces": pieces(early) // 2},
            # The weeks between the early and the late ones do not count, whatever they say.
            {"weeks_on_sale": EARLY_WEEKS, "pieces": 1000, "reduced_pieces": 1000},
            {"weeks_on_sale": LATE_FROM_WEEK - 1, "pieces": 1000, "reduced_pieces": 0},
            {"weeks_on_sale": LATE_FROM_WEEK, "pieces": 500, "reduced_pieces": pieces(late) // 2},
            {"weeks_on_sale": 51, "pieces": 500, "reduced_pieces": pieces(late) // 2},
        ],
    }


def which_hold(**figures: float) -> list[bool]:
    return [line.holds for line in pass_lines(made_up_tables(**figures))]


def test_all_four_lines_hold_for_tables_that_are_well_inside_them():
    lines = pass_lines(made_up_tables())
    assert [line.number for line in lines] == [1, 2, 3, 4]
    assert [line.holds for line in lines] == [True, True, True, True]
    assert verdict(lines)
    assert lines[0].figures == {"reduced": 0.30}
    assert lines[1].figures == {"same_answer": 0.95}
    assert lines[2].figures == {"on_reduced_days": 0.90}
    assert lines[3].figures == {"early": 0.05, "late": 0.40}


@pytest.mark.parametrize(
    ("figures", "line", "holds"),
    [
        # Line 1: between a tenth and a half, with both ends inside.
        ({"reduced": REDUCED_SHARE_AT_LEAST}, 1, True),
        ({"reduced": REDUCED_SHARE_AT_LEAST - 0.001}, 1, False),
        ({"reduced": REDUCED_SHARE_AT_MOST}, 1, True),
        ({"reduced": REDUCED_SHARE_AT_MOST + 0.001}, 1, False),
        ({"reduced": 0.0}, 1, False),
        # Line 2: the three ways agree for at least nine pieces in ten.
        ({"same_answer": SAME_ANSWER_AT_LEAST}, 2, True),
        ({"same_answer": SAME_ANSWER_AT_LEAST - 0.001}, 2, False),
        # Line 3: at least eight in ten reduced pieces of busy days were bought on a reduced day.
        ({"on_reduced_days": ON_REDUCED_DAYS_AT_LEAST}, 3, True),
        ({"on_reduced_days": ON_REDUCED_DAYS_AT_LEAST - 0.001}, 3, False),
        # Line 4: early at most half of late.
        ({"early": 0.20, "late": 0.40}, 4, True),
        ({"early": 0.202, "late": 0.40}, 4, False),
        ({"early": 0.0, "late": 0.40}, 4, True),
        # No reduced piece at all in the later weeks: then nothing comes "late".
        ({"early": 0.0, "late": 0.0}, 4, False),
    ],
)
def test_each_line_on_both_sides_of_its_limit(figures, line, holds):
    found = which_hold(**figures)
    assert found[line - 1] is holds
    # The other three lines do not move with it.
    assert [other for place, other in enumerate(found) if place != line - 1] == [True] * 3
    assert verdict(pass_lines(made_up_tables(**figures))) is holds


def test_a_line_without_anything_to_judge_does_not_hold():
    tables = made_up_tables()
    tables["markdown_same_day"] = [
        row for row in tables["markdown_same_day"] if not row["is_busy_day"]
    ]
    tables["markdown_by_weeks_on_sale"] = tables["markdown_by_weeks_on_sale"][:2]
    lines = pass_lines(tables)
    assert [line.holds for line in lines] == [True, True, False, False]
    assert lines[2].figures == {"on_reduced_days": None}
    assert lines[3].figures["late"] is None
    assert not verdict(lines)


def test_the_words_of_the_lines_name_their_limits():
    lines = pass_lines(made_up_tables())
    assert "Between 10% and 50%" in lines[0].needs
    assert "at least 90%" in lines[1].needs
    assert "at least 80%" in lines[2].needs
    assert f"first {EARLY_WEEKS} weeks" in lines[3].needs
    assert f"from week {LATE_FROM_WEEK} on" in lines[3].needs
    # Line 4 says "half" in words.
    assert "at most half" in lines[3].needs and EARLY_SHARE_AT_MOST_OF_LATE == 0.5
    assert all(line.name and line.why for line in lines)


def test_no_lines_are_no_yes():
    assert verdict([]) is False
