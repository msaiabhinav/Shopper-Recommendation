"""The moves between the customer groups of step 2B.2, tested on made-up rows.

Step 2B.2 sorts every customer of the customer file into a group on two days that lie a year
apart, by the rules of step 2B.1, and counts how many went from each group to each group.
dbt builds one table with the two groups of every customer (dim_customer_moves) and two small
result tables with the totals.

Every customer, product and purchase in this file is made up. They feed no result, no chart
and no example of the project. They are here to answer five questions before anything is sent
to BigQuery:

1. Does every rule put a customer where its words say, on both days? Made-up customers buy on
   days that sit on each side of every limit of each day, and each of them has both groups
   written next to them here.
2. Are the rules really those of step 2B.1? The same few lines of Python that give the groups
   of the two days here also give the groups of step 2B.1 on its own day.
3. Do the table of the moves and the two result tables hold what their SQL files promise?
   Every figure is worked out a second time in plain Python, day by day and straight from the
   raw rows, and the two calculations are compared. This is done twice: with the rule on
   small groups switched off, and with it switched on as for the real tables.
4. Does the group of the earlier day ever use a purchase from that day or later? Those
   purchases are removed, and no group of the earlier day may change. And would these tests
   notice if one did? A copy of the table is made to look ahead on purpose, and the tests
   have to fail on it.
5. Does the check of the step say "the order of the groups lasts a year" only when both of
   its orders hold?

The made-up world is the one of tests/test_result_tables.py, where customers buy by chance,
and a few more customers who buy on days that sit on each side of every limit.
tests/test_clean_tables.py breaks each rule of the four new checks on purpose.
"""

from __future__ import annotations

import shutil
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

import duckdb
import pytest
from local_bench import (
    FIRST_DAY,
    LAST_DAY,
    NEEDS_THE_SCORES,
    fill_raw_tables,
    made_up_id,
    run_dbt,
)
from test_result_tables import (
    PRICES,
    PRODUCTS,
    Purchase,
    assert_same,
    built_table,
    by,
    calendar,
    expected_customers_across_years,
    in_billionths,
    made_up_world,
)

from retail.reports import customer_moves
from retail.reports.answers import CUSTOMER_MOVES, SMALLEST_GROUP, check_table
from retail.reports.customer_groups import (
    BACK,
    FREQUENT,
    FREQUENT_FROM_WEEKS,
    GONE,
    GROUPS,
    LOOKS_BACK_WEEKS,
    NEW,
    NEW_WITHIN_WEEKS,
    NO_PURCHASE_YET,
    OCCASIONAL,
    RECENT_WEEKS,
    REGULAR,
    REGULAR_FROM_WEEKS,
    SLIPPING_AWAY,
)
from retail.reports.customer_moves import (
    EARLIER_GROUP_ORDER,
    EARLIER_GROUPS,
    GONE_OR_NO_PURCHASE_YET,
    LATER_GROUPS,
    NEW_OR_BACK,
    ON_BOTH_DAYS,
    ORDER_OF_FREQUENT,
    ORDER_OF_GONE,
    RULES_OF_THE_PAIRS,
    THE_ORDER_DOES_NOT_LAST,
    THE_ORDER_LASTS,
    WEEKS_APART,
    the_check,
)

# The later day: the morning after the last day of the data.
LATER_DAY = LAST_DAY + timedelta(days=1)
# The earlier day lies a year of 52 weeks before it.
EARLIER_DAY = LATER_DAY - timedelta(weeks=WEEKS_APART)
# A group looks back this many days from its day: 52 weeks.
LOOKS_BACK = 7 * LOOKS_BACK_WEEKS
# The day of the groups of step 2B.1, for the test that the rules are the same.
DAY_OF_STEP_2B1 = date(2020, 7, 1)

# ----------------------------------------------------------------------------------------
# The made-up world
# ----------------------------------------------------------------------------------------


def in_week(day: date, number: int, weekday: int = 3) -> date:
    """A day of the week that began so many weeks before a day.

    Week 1 is the week that ends on the day before that day. Without a third number it is
    the Saturday of the week: a week starts on a Wednesday.
    """
    return day - timedelta(weeks=number) + timedelta(days=weekday)


def before(day: date, days: int) -> date:
    return day - timedelta(days=days)


def in_12_weeks(day: date) -> list[date]:
    """Bought in 12 of the 52 weeks before a day. The first purchase lies 20 weeks back."""
    return [in_week(day, 20)] + [in_week(day, n) for n in range(1, 12)]


def in_11_weeks(day: date) -> list[date]:
    return [in_week(day, 20)] + [in_week(day, n) for n in range(1, 11)]


def in_4_weeks(day: date) -> list[date]:
    return [in_week(day, 20), in_week(day, 5), in_week(day, 2), in_week(day, 1)]


def in_3_weeks(day: date) -> list[date]:
    return [in_week(day, 20), in_week(day, 5), in_week(day, 1)]


E, L = EARLIER_DAY, LATER_DAY

# Customers who buy one piece on each of these days, the group that the rules give them on
# the earlier day, and the group on the later day. The days sit on both sides of every limit
# of each day: 12 weeks and 4 weeks with a purchase, half a year (182 days), a quarter
# (91 days) and a year (364 days) before the day, and the day itself.
CASES: list[tuple[str, list[date], str, str]] = [
    # Nobody to count on either day.
    ("never bought", [], GONE_OR_NO_PURCHASE_YET, NO_PURCHASE_YET),
    # The six days before year 1. On the earlier day they are all that is known from before
    # the 52 weeks, so a customer who bought only in them is with "Gone or No purchase yet".
    ("bought on the first day of the data only", [FIRST_DAY], GONE_OR_NO_PURCHASE_YET, GONE),
    (
        "bought on the last of the six days before year 1 only",
        [before(E, 365)],
        GONE_OR_NO_PURCHASE_YET,
        GONE,
    ),
    # The earlier day: a year, half a year and a quarter before it.
    ("bought on the first day of year 1 only", [before(E, 364)], SLIPPING_AWAY, GONE),
    ("last bought 183 days before the earlier day", [before(E, 183)], SLIPPING_AWAY, GONE),
    ("last bought 182 days before the earlier day", [before(E, 182)], OCCASIONAL, GONE),
    ("first bought 92 days before the earlier day", [before(E, 92)], OCCASIONAL, GONE),
    ("first bought 91 days before the earlier day", [before(E, 91)], NEW_OR_BACK, GONE),
    ("first bought on the day before the earlier day", [before(E, 1)], NEW_OR_BACK, GONE),
    # By the rules of step 2B.1 this customer would be "Back" on the earlier day, and the one
    # before would be "New". Six days of data cannot tell the two apart, so both are one group.
    (
        "bought in the six days, and again 91 days before the earlier day",
        [FIRST_DAY, before(E, 91)],
        NEW_OR_BACK,
        GONE,
    ),
    # New comes before "how often": 13 weeks with a purchase, and still with the new ones.
    (
        "first bought 13 weeks before the earlier day, and every week up to it",
        [in_week(E, n) for n in range(1, 14)],
        NEW_OR_BACK,
        GONE,
    ),
    # Many days in few weeks: the weeks count, not the days.
    (
        "bought on 12 days in 3 weeks of year 1",
        [in_week(E, n, day) for n in (20, 5, 1) for day in range(4)],
        OCCASIONAL,
        GONE,
    ),
    # A purchase on the earlier day, or after it, is not known on that morning.
    ("first bought on the earlier day", [E], GONE_OR_NO_PURCHASE_YET, SLIPPING_AWAY),
    (
        "bought on the day before the earlier day and on the earlier day",
        [before(E, 1), E],
        NEW_OR_BACK,
        SLIPPING_AWAY,
    ),
    # The later day: half a year and a quarter before it.
    (
        "first bought 183 days before the later day",
        [before(L, 183)],
        GONE_OR_NO_PURCHASE_YET,
        SLIPPING_AWAY,
    ),
    (
        "first bought 182 days before the later day",
        [before(L, 182)],
        GONE_OR_NO_PURCHASE_YET,
        OCCASIONAL,
    ),
    (
        "first bought 92 days before the later day",
        [before(L, 92)],
        GONE_OR_NO_PURCHASE_YET,
        OCCASIONAL,
    ),
    ("first bought 91 days before the later day", [before(L, 91)], GONE_OR_NO_PURCHASE_YET, NEW),
    ("first bought on the last day of the data", [LAST_DAY], GONE_OR_NO_PURCHASE_YET, NEW),
    # Back: the same, but the customer had bought before the 52 weeks of the later day.
    (
        "bought in the six days, and again 91 days before the later day",
        [FIRST_DAY, before(L, 91)],
        GONE_OR_NO_PURCHASE_YET,
        BACK,
    ),
    (
        "bought in year 1, and again 91 days before the later day",
        [before(E, 30), before(L, 91)],
        NEW_OR_BACK,
        BACK,
    ),
    (
        "bought in year 1, and again 92 days before the later day",
        [before(E, 30), before(L, 92)],
        NEW_OR_BACK,
        OCCASIONAL,
    ),
    # How often, on both sides of 12 weeks and of 4 weeks, in each of the two years.
    ("12 weeks in year 1 and 12 in year 2", in_12_weeks(E) + in_12_weeks(L), FREQUENT, FREQUENT),
    ("12 weeks in year 1 and 11 in year 2", in_12_weeks(E) + in_11_weeks(L), FREQUENT, REGULAR),
    ("11 weeks in year 1 and 12 in year 2", in_11_weeks(E) + in_12_weeks(L), REGULAR, FREQUENT),
    ("4 weeks in year 1 and 3 in year 2", in_4_weeks(E) + in_3_weeks(L), REGULAR, OCCASIONAL),
    ("3 weeks in year 1 and 4 in year 2", in_3_weeks(E) + in_4_weeks(L), OCCASIONAL, REGULAR),
    ("3 weeks in each year", in_3_weeks(E) + in_3_weeks(L), OCCASIONAL, OCCASIONAL),
    (
        "bought in every week of both years",
        [in_week(L, n) for n in range(1, 105)],
        FREQUENT,
        FREQUENT,
    ),
    # Where a customer who bought often can stand a year later.
    ("12 weeks in year 1 and nothing since", in_12_weeks(E), FREQUENT, GONE),
    (
        "12 weeks in year 1, and once 183 days before the later day",
        in_12_weeks(E) + [before(L, 183)],
        FREQUENT,
        SLIPPING_AWAY,
    ),
    (
        "12 weeks in year 1, and once 182 days before the later day",
        in_12_weeks(E) + [before(L, 182)],
        FREQUENT,
        OCCASIONAL,
    ),
    (
        "12 weeks in year 1, and back 91 days before the later day",
        in_12_weeks(E) + [before(L, 91)],
        FREQUENT,
        BACK,
    ),
    # Slipping away comes before "how often", and a customer can come back from it.
    (
        "26 weeks in the first half of year 1, and 12 weeks in year 2",
        [in_week(E, n) for n in range(27, 53)] + in_12_weeks(L),
        SLIPPING_AWAY,
        FREQUENT,
    ),
    (
        "once 300 days before each of the two days",
        [before(E, 300), before(L, 300)],
        SLIPPING_AWAY,
        SLIPPING_AWAY,
    ),
]

# The products that the added customers buy: one of each of the two index groups that are
# sold. The second one is on sale from day 200 of the data.
ARTICLE_A = PRODUCTS[0][0]
ARTICLE_B, FIRST_DAY_OF_B = PRODUCTS[2][0], PRODUCTS[2][3]


def made_up_rows() -> tuple[list[tuple], list[tuple], list[tuple], dict[int, int | None], dict]:
    """The raw rows, the age of every customer, and the numbers of the added customers."""
    customers, products, purchases, ages = made_up_world()
    added: dict[str, int] = {}
    for place, (what, shopping_days, _, _) in enumerate(CASES):
        number = len(customers) + 1
        added[what] = number
        age = None if place % 4 == 3 else 16 + 7 * (place % 10)
        ages[number] = age
        customers.append(
            (
                made_up_id(number),
                None,
                None,
                "ACTIVE",
                ["NONE", "Regularly", "Monthly", None][place % 4],
                None if age is None else str(age),
                made_up_id(number % 9 + 1),
            )
        )
        for turn, day in enumerate(shopping_days):
            assert FIRST_DAY <= day <= LAST_DAY, what
            on_sale = (day - FIRST_DAY).days >= FIRST_DAY_OF_B
            # Every third shopping day has two pieces, so that pieces and days differ.
            for _ in range(2 if turn % 3 == 0 else 1):
                purchases.append(
                    (
                        day.isoformat(),
                        made_up_id(number),
                        ARTICLE_B if on_sale and (number + turn) % 2 else ARTICLE_A,
                        PRICES[(number + turn) % len(PRICES)],
                        "2" if (number + turn) % 3 else "1",
                    )
                )
    assert len(added) == len(CASES), "two cases have the same words"
    return customers, products, purchases, ages, added


@pytest.fixture(scope="module")
def world(tmp_path_factory):
    """The test bench after "dbt build" on the made-up world, and the raw rows themselves.

    The rule on small groups is switched off here, so that every figure can be compared.
    What needs the scores of the model is left out: the shared world further down has them.
    """
    customers, products, purchases, ages, added = made_up_rows()
    work = tmp_path_factory.mktemp("moves")
    database = work / "bench.duckdb"
    fill_raw_tables(database, customers, products, purchases)
    statuses = run_dbt("build", database, work, exclude=NEEDS_THE_SCORES)
    return {
        "database": database,
        "work": work,
        "statuses": statuses,
        "customers": customers,
        "purchases": [Purchase(row) for row in purchases],
        "numbers": sorted(ages),
        "added": added,
    }


@pytest.fixture
def bench(world):
    with duckdb.connect(str(world["database"]), read_only=True) as connection:
        yield connection


# ----------------------------------------------------------------------------------------
# The second calculation. It reads the raw rows, never a table that dbt built, and it counts
# in days where the SQL of the table counts in weeks.
# ----------------------------------------------------------------------------------------


def weeks_before(days: int) -> int:
    """1 for a purchase 1 to 7 days before a day, 2 for 8 to 14, and so on."""
    return (days + 6) // 7


def group_on(day: date, shopping_days: list[date]) -> str:
    """The group that the rules of step 2B.1 give a customer on a day.

    Only the days with a purchase before that day are looked at.
    """
    known = [(day - shopping_day).days for shopping_day in shopping_days if shopping_day < day]
    inside = [days for days in known if days <= LOOKS_BACK]
    if not known:
        return NO_PURCHASE_YET
    if not inside:
        return GONE
    if min(inside) > 7 * RECENT_WEEKS:
        return SLIPPING_AWAY
    weeks = {weeks_before(days) for days in inside}
    if max(weeks) <= NEW_WITHIN_WEEKS:
        return BACK if len(known) > len(inside) else NEW
    if len(weeks) >= FREQUENT_FROM_WEEKS:
        return FREQUENT
    if len(weeks) >= REGULAR_FROM_WEEKS:
        return REGULAR
    return OCCASIONAL


# On the earlier day each of the two pairs is one group.
AS_ONE_GROUP = {
    NEW: NEW_OR_BACK,
    BACK: NEW_OR_BACK,
    GONE: GONE_OR_NO_PURCHASE_YET,
    NO_PURCHASE_YET: GONE_OR_NO_PURCHASE_YET,
}


def expected_moves(purchases: list[Purchase], numbers: list[int]) -> dict[int, dict]:
    """The row of dim_customer_moves for every customer, by the customer's number."""
    bought = by(purchases, lambda p: p.customer)
    expected = {}
    for number in sorted(numbers):
        own = bought.get(number, [])
        shopping_days = sorted({p.day for p in own})
        by_the_rules = group_on(EARLIER_DAY, shopping_days)
        earlier = AS_ONE_GROUP.get(by_the_rules, by_the_rules)
        later = group_on(LATER_DAY, shopping_days)
        year_1 = [p for p in own if 1 <= (EARLIER_DAY - p.day).days <= LOOKS_BACK]
        year_2 = [p for p in own if 1 <= (LATER_DAY - p.day).days <= LOOKS_BACK]
        expected[number] = {
            "customer_key": number,
            "earlier_day": EARLIER_DAY,
            "later_day": LATER_DAY,
            "earlier_group_order": EARLIER_GROUP_ORDER[earlier],
            "earlier_group": earlier,
            "later_group_order": LATER_GROUPS.index(later) + 1,
            "later_group": later,
            "weeks_with_purchase_year_1": len(
                {weeks_before((EARLIER_DAY - p.day).days) for p in year_1}
            ),
            "weeks_with_purchase_year_2": len(
                {weeks_before((LATER_DAY - p.day).days) for p in year_2}
            ),
            "pieces_year_1": len(year_1),
            "pieces_year_2": len(year_2),
            "spend_in_billionths_year_1": sum(in_billionths(p.price) for p in year_1),
            "spend_in_billionths_year_2": sum(in_billionths(p.price) for p in year_2),
        }
    return expected


def may_be_shown(count: int, smallest_group: int) -> bool:
    """A count of customers is shown if it is nobody, or at least the smallest group."""
    return count == 0 or count >= smallest_group


def divided(top: float, bottom: float) -> float | None:
    return top / bottom if bottom else None


def expected_customer_moves(moves: dict[int, dict], smallest_group: int) -> list[dict]:
    pairs = Counter((row["earlier_group"], row["later_group"]) for row in moves.values())
    earlier_sizes = Counter(row["earlier_group"] for row in moves.values())
    later_sizes = Counter(row["later_group"] for row in moves.values())
    expected = []
    for earlier in EARLIER_GROUPS:
        for later_order, later in enumerate(LATER_GROUPS, start=1):
            customers = pairs[earlier, later]
            shown = may_be_shown(customers, smallest_group)
            earlier_shown = may_be_shown(earlier_sizes[earlier], smallest_group)
            later_shown = may_be_shown(later_sizes[later], smallest_group)
            expected.append(
                {
                    "earlier_group_order": EARLIER_GROUP_ORDER[earlier],
                    "earlier_group": earlier,
                    "later_group_order": later_order,
                    "later_group": later,
                    "customers": customers if shown else None,
                    "customers_of_the_earlier_group": (
                        earlier_sizes[earlier] if earlier_shown else None
                    ),
                    "share_of_the_earlier_group": (
                        divided(customers, earlier_sizes[earlier])
                        if shown and earlier_shown
                        else None
                    ),
                    "customers_of_the_later_group": later_sizes[later] if later_shown else None,
                    "share_of_the_later_group": (
                        divided(customers, later_sizes[later]) if shown and later_shown else None
                    ),
                }
            )
    return expected


def expected_by_earlier_group(moves: dict[int, dict], smallest_group: int) -> list[dict]:
    everything = {
        name: sum(row[name] for row in moves.values())
        for name in (
            "pieces_year_1",
            "pieces_year_2",
            "spend_in_billionths_year_1",
            "spend_in_billionths_year_2",
        )
    }
    expected = []
    for earlier in EARLIER_GROUPS:
        members = [row for row in moves.values() if row["earlier_group"] == earlier]
        came_again = sum(1 for row in members if row["weeks_with_purchase_year_2"] > 0)
        total = {name: sum(row[name] for row in members) for name in everything}
        shown = may_be_shown(len(members), smallest_group)
        year_2_shown = shown and may_be_shown(came_again, smallest_group)
        expected.append(
            {
                "earlier_group_order": EARLIER_GROUP_ORDER[earlier],
                "earlier_group": earlier,
                "customers": len(members) if shown else None,
                "share_of_customers": len(members) / len(moves) if shown else None,
                "customers_who_bought_in_year_2": came_again if year_2_shown else None,
                "share_who_bought_in_year_2": (
                    divided(came_again, len(members)) if year_2_shown else None
                ),
                "customer_weeks_with_purchase_year_1": (
                    sum(row["weeks_with_purchase_year_1"] for row in members) if shown else None
                ),
                "customer_weeks_with_purchase_year_2": (
                    sum(row["weeks_with_purchase_year_2"] for row in members)
                    if year_2_shown
                    else None
                ),
                "pieces_year_1": total["pieces_year_1"] if shown else None,
                "share_of_pieces_year_1": (
                    divided(total["pieces_year_1"], everything["pieces_year_1"]) if shown else None
                ),
                "pieces_year_2": total["pieces_year_2"] if year_2_shown else None,
                "share_of_pieces_year_2": (
                    divided(total["pieces_year_2"], everything["pieces_year_2"])
                    if year_2_shown
                    else None
                ),
                "spend_year_1": (
                    total["spend_in_billionths_year_1"] / 1_000_000_000 if shown else None
                ),
                "share_of_spend_year_1": (
                    divided(
                        total["spend_in_billionths_year_1"],
                        everything["spend_in_billionths_year_1"],
                    )
                    if shown
                    else None
                ),
                "spend_year_2": (
                    total["spend_in_billionths_year_2"] / 1_000_000_000 if year_2_shown else None
                ),
                "share_of_spend_year_2": (
                    divided(
                        total["spend_in_billionths_year_2"],
                        everything["spend_in_billionths_year_2"],
                    )
                    if year_2_shown
                    else None
                ),
            }
        )
    return expected


# ----------------------------------------------------------------------------------------
# The two days and the names
# ----------------------------------------------------------------------------------------


def test_the_two_days_are_a_year_apart_and_each_has_a_full_year_before_it(bench):
    assert EARLIER_DAY == date(2019, 9, 25)
    assert LATER_DAY == date(2020, 9, 23)
    assert WEEKS_APART == LOOKS_BACK_WEEKS == 52
    assert LATER_DAY - EARLIER_DAY == timedelta(weeks=52)
    # Both are Wednesdays, like the first day of every week of the project. Monday is 0.
    assert EARLIER_DAY.weekday() == LATER_DAY.weekday() == 2
    assert bench.execute(
        "select distinct earlier_day, later_day from marts.dim_customer_moves"
    ).fetchall() == [(EARLIER_DAY, LATER_DAY)]
    # The 52 weeks before the earlier day are year 1 of the project's calendar, and the 52
    # weeks before the later day are year 2. Nothing of the data comes after the later day.
    assert bench.execute(
        "select data_year, min(week_start), max(week_start) + 7 from reporting.kpi_weekly "
        "where data_year is not null group by data_year order by data_year"
    ).fetchall() == [
        (1, EARLIER_DAY - timedelta(weeks=52), EARLIER_DAY),
        (2, EARLIER_DAY, LATER_DAY),
    ]
    assert LAST_DAY + timedelta(days=1) == LATER_DAY
    # The earlier day is the first day of the first week that stage 2 predicts.
    assert bench.execute("select min(week_start) from reporting.target_weekly").fetchone() == (
        EARLIER_DAY,
    )
    # No other pair of Wednesdays a year apart has a full year of data before each: the data
    # starts on a Thursday, six days before year 1.
    assert EARLIER_DAY - timedelta(weeks=52) - FIRST_DAY == timedelta(days=6)
    assert FIRST_DAY.weekday() == 3


def test_the_names_of_the_groups_are_the_ones_of_the_sql(bench):
    assert LATER_GROUPS == GROUPS and len(LATER_GROUPS) == 8
    assert EARLIER_GROUPS == (
        FREQUENT,
        REGULAR,
        OCCASIONAL,
        NEW_OR_BACK,
        SLIPPING_AWAY,
        GONE_OR_NO_PURCHASE_YET,
    )
    # A group that both days have keeps its number, and a pair has the number of its first
    # group.
    for name, order in EARLIER_GROUP_ORDER.items():
        first = {NEW_OR_BACK: NEW, GONE_OR_NO_PURCHASE_YET: GONE}.get(name, name)
        assert order == GROUPS.index(first) + 1
    assert set(ON_BOTH_DAYS) == set(EARLIER_GROUPS) & set(LATER_GROUPS)
    assert set(RULES_OF_THE_PAIRS) == set(EARLIER_GROUPS) - set(LATER_GROUPS)
    assert set(AS_ONE_GROUP.values()) == set(RULES_OF_THE_PAIRS)
    earlier_in_the_sql = sorted((order, name) for name, order in EARLIER_GROUP_ORDER.items())
    for table in ("customer_moves", "customer_moves_by_earlier_group"):
        assert (
            bench.execute(
                f"select distinct earlier_group_order, earlier_group from reporting.{table} "
                "order by 1"
            ).fetchall()
            == earlier_in_the_sql
        )
    assert bench.execute(
        "select distinct later_group_order, later_group from reporting.customer_moves order by 1"
    ).fetchall() == list(enumerate(LATER_GROUPS, start=1))
    # The check names groups of the earlier day, and looks at two groups of the later day.
    assert ORDER_OF_GONE == (FREQUENT, REGULAR, OCCASIONAL, SLIPPING_AWAY)
    assert ORDER_OF_FREQUENT == (FREQUENT, REGULAR, OCCASIONAL)
    assert set(ORDER_OF_GONE) | set(ORDER_OF_FREQUENT) <= set(EARLIER_GROUPS)


# ----------------------------------------------------------------------------------------
# The rules, and the second calculation
# ----------------------------------------------------------------------------------------


def test_everything_builds_and_every_check_passes(world):
    statuses = world["statuses"]
    assert {name for name, status in statuses.items() if status not in ("success", "pass")} == set()
    for table in ("dim_customer_moves", "customer_moves", "customer_moves_by_earlier_group"):
        assert statuses[table] == "success"
    for check in (
        "customer_moves_follow_the_rules",
        "customer_moves_cover_every_customer",
        "customer_moves_by_earlier_group_fit_together",
        "customer_moves_fit_the_two_years",
    ):
        assert statuses[check] == "pass"


def test_every_made_up_customer_at_a_limit_is_in_the_groups_written_next_to_them(world, bench):
    found = {
        number: (earlier, later)
        for number, earlier, later in bench.execute(
            "select customer_key, earlier_group, later_group from marts.dim_customer_moves"
        ).fetchall()
    }
    for what, _, earlier, later in CASES:
        assert found[world["added"][what]] == (earlier, later), what
    # The cases reach every group of each day, and both sides of every limit.
    assert {earlier for _, _, earlier, _ in CASES} == set(EARLIER_GROUPS)
    assert {later for _, _, _, later in CASES} == set(LATER_GROUPS)


def test_the_rules_are_those_of_step_2b1(world, bench):
    """The lines of Python that give the groups of the two days give those of step 2B.1 too."""
    bought = by(world["purchases"], lambda p: p.customer)
    expected = {
        number: group_on(DAY_OF_STEP_2B1, sorted({p.day for p in bought.get(number, [])}))
        for number in world["numbers"]
    }
    found = dict(
        bench.execute(
            "select customer_key, customer_group from marts.dim_customer_groups"
        ).fetchall()
    )
    assert bench.execute(
        "select distinct cut_off_date from marts.dim_customer_groups"
    ).fetchall() == [(DAY_OF_STEP_2B1,)]
    assert found == expected
    assert set(expected.values()) == set(GROUPS)


def test_the_made_up_world_has_customers_in_every_group_of_each_day(world):
    moves = expected_moves(world["purchases"], world["numbers"])
    earlier = Counter(row["earlier_group"] for row in moves.values())
    later = Counter(row["later_group"] for row in moves.values())
    assert all(earlier[name] >= 2 for name in EARLIER_GROUPS), earlier
    assert all(later[name] >= 2 for name in LATER_GROUPS), later
    # Customers stay in each of the four groups that both days have, and leave each of them.
    pairs = Counter((row["earlier_group"], row["later_group"]) for row in moves.values())
    for name in ON_BOTH_DAYS:
        assert pairs[name, name] >= 1, name
        assert earlier[name] > pairs[name, name], name
    # A pair that cannot happen has nobody: whoever bought in year 1 is neither new nor
    # without a purchase a year later.
    for name in EARLIER_GROUPS:
        if name != GONE_OR_NO_PURCHASE_YET:
            assert pairs[name, NEW] == pairs[name, NO_PURCHASE_YET] == 0


def test_the_moves_equal_the_second_calculation(world, bench):
    expected = expected_moves(world["purchases"], world["numbers"])
    answer = bench.execute("select * from marts.dim_customer_moves order by customer_key")
    names = [column[0] for column in answer.description]
    found = [dict(zip(names, row, strict=True)) for row in answer.fetchall()]
    assert found == list(expected.values())


def test_customer_moves_equals_the_second_calculation(world, bench):
    moves = expected_moves(world["purchases"], world["numbers"])
    expected = expected_customer_moves(moves, 1)
    assert len(expected) == len(EARLIER_GROUPS) * len(LATER_GROUPS) == 48
    assert_same(
        built_table(bench, "customer_moves", "earlier_group_order, later_group_order"), expected
    )
    # Every customer of the file is in exactly one pair.
    assert sum(row["customers"] for row in expected) == len(world["numbers"])


def test_customer_moves_by_earlier_group_equals_the_second_calculation(world, bench):
    moves = expected_moves(world["purchases"], world["numbers"])
    assert_same(
        built_table(bench, "customer_moves_by_earlier_group", "earlier_group_order"),
        expected_by_earlier_group(moves, 1),
    )


def test_the_moves_tell_the_story_of_question_6_in_more_detail(world):
    """Kept, lost and new customers of step 1.2, counted once more from the two groups."""
    moves = expected_moves(world["purchases"], world["numbers"])
    bought_in_year_1 = [
        row for row in moves.values() if row["earlier_group"] != GONE_OR_NO_PURCHASE_YET
    ]
    others = [row for row in moves.values() if row["earlier_group"] == GONE_OR_NO_PURCHASE_YET]
    buys_now = set(LATER_GROUPS) - {GONE, NO_PURCHASE_YET}
    from_the_moves = {
        1: sum(1 for row in bought_in_year_1 if row["later_group"] in buys_now),
        2: sum(1 for row in bought_in_year_1 if row["later_group"] == GONE),
        3: sum(1 for row in others if row["later_group"] in buys_now),
    }
    question_6 = {
        row["group_order"]: row["customers"]
        for row in expected_customers_across_years(world["purchases"])
    }
    assert from_the_moves == question_6
    assert all(count > 0 for count in question_6.values())
    # Whoever is left bought only in the six days before year 1, or never.
    only_in_the_six_days = {
        number
        for number, rows in by(world["purchases"], lambda p: p.customer).items()
        if {calendar(p.week)["data_year"] for p in rows} == {None}
    }
    assert only_in_the_six_days
    assert {row["customer_key"] for row in others if row["later_group"] == GONE} == (
        only_in_the_six_days
    )
    never = {row["customer_key"] for row in others if row["later_group"] == NO_PURCHASE_YET}
    assert never == set(world["numbers"]) - {p.customer for p in world["purchases"]}
    assert never


# ----------------------------------------------------------------------------------------
# The same on the world that all test files share. It was built with the rule on small
# groups switched on, as for the real tables.
# ----------------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def shared(built_world):
    database, statuses, purchases, ages = built_world
    rows = [Purchase(row) for row in purchases]
    return {
        "database": database,
        "statuses": statuses,
        "moves": expected_moves(rows, sorted(ages)),
    }


@pytest.fixture
def shared_bench(shared):
    with duckdb.connect(str(shared["database"]), read_only=True) as connection:
        yield connection


def test_the_four_checks_pass_on_the_shared_world(shared):
    for check in (
        "customer_moves_follow_the_rules",
        "customer_moves_cover_every_customer",
        "customer_moves_by_earlier_group_fit_together",
        "customer_moves_fit_the_two_years",
    ):
        assert shared["statuses"][check] == "pass"
    for table in ("dim_customer_moves", "customer_moves", "customer_moves_by_earlier_group"):
        assert shared["statuses"][table] == "success"


def test_the_two_tables_equal_the_second_calculation_with_small_groups_left_empty(
    shared, shared_bench
):
    expected = {
        "customer_moves": expected_customer_moves(shared["moves"], SMALLEST_GROUP),
        "customer_moves_by_earlier_group": expected_by_earlier_group(
            shared["moves"], SMALLEST_GROUP
        ),
    }
    for table in CUSTOMER_MOVES.tables:
        found = built_table(shared_bench, table.name, ", ".join(table.keys))
        assert_same(found, expected[table.name])
        # This world sits on both sides of the rule: every table has a count that is left
        # empty and a count that is shown.
        counts = [row[name] for row in expected[table.name] for name in row if "customers" in name]
        assert any(count is None for count in counts), table.name
        assert any(count is not None and count >= SMALLEST_GROUP for count in counts), table.name


def test_the_two_tables_may_be_printed_as_they_are(shared_bench):
    """The rules for a public log find no count of 1 to 9 customers in the two tables."""
    for table in CUSTOMER_MOVES.tables:
        answer = shared_bench.execute(f"select * from reporting.{table.name}")
        names = [column[0] for column in answer.description]
        check_table(table, names, answer.fetchall(), SMALLEST_GROUP)


# ----------------------------------------------------------------------------------------
# The earlier day is a cut-off date
# ----------------------------------------------------------------------------------------

# Everything the table says about the earlier day and about year 1.
THE_EARLIER_DAY = (
    "select customer_key, earlier_day, earlier_group_order, earlier_group, "
    "weeks_with_purchase_year_1, pieces_year_1, spend_in_billionths_year_1 "
    "from marts.dim_customer_moves order by customer_key"
)
WHOLE_TABLE = "select * from marts.dim_customer_moves order by customer_key"
THE_THREE_TABLES = "dim_customer_moves customer_moves customer_moves_by_earlier_group"


def rows_of(database: Path, query: str) -> list[tuple]:
    with duckdb.connect(str(database), read_only=True) as connection:
        return connection.execute(query).fetchall()


def without_the_purchases_from_the_earlier_day_on(database: Path, copy: Path) -> Path:
    """A copy of the test bench in which nothing was bought from the earlier day on."""
    shutil.copy(database, copy)
    with duckdb.connect(str(copy)) as connection:
        connection.execute(
            "delete from marts.fct_purchases where purchase_date >= ?", [EARLIER_DAY]
        )
        connection.execute(
            "delete from marts.fct_customer_week where week_start >= ?", [EARLIER_DAY]
        )
    return copy


def test_no_earlier_group_changes_when_the_purchases_of_year_2_are_removed(world, tmp_path):
    """Remove every purchase from the earlier day on, and build the moves again.

    Every customer has to be in the same group on the earlier day, with the same counts of
    year 1. If that group had used a purchase from the earlier day or later, it would now be
    another one.
    """
    database = world["database"]
    was = rows_of(database, THE_EARLIER_DAY)
    cut = without_the_purchases_from_the_earlier_day_on(database, tmp_path / database.name)
    statuses = run_dbt("run", cut, tmp_path, select=THE_THREE_TABLES)
    for table in THE_THREE_TABLES.split():
        assert statuses[table] == "success"
    assert rows_of(cut, THE_EARLIER_DAY) == was

    # The other way round for the later day: with those purchases gone, nobody bought in
    # year 2. So every customer who had bought before is "Gone" a year later, and the
    # removal is seen where it should be.
    later_groups = "select distinct later_group from marts.dim_customer_moves order by 1"
    assert len(rows_of(database, later_groups)) == len(LATER_GROUPS)
    assert rows_of(cut, later_groups) == [(GONE,), (NO_PURCHASE_YET,)]
    bought_in_year_2 = (
        "select sum(customers_who_bought_in_year_2) from reporting.customer_moves_by_earlier_group"
    )
    assert rows_of(database, bought_in_year_2)[0][0] > 0
    assert rows_of(cut, bought_in_year_2) == [(0,)]


# Two ways in which the SQL of the moves could look ahead. Each is one changed line.
LOOKS_AHEAD = {
    # The earlier day is taken a week too late, so its 52 weeks hold the first week of year 2.
    "the earlier day lies a week later": (
        "        52 as weeks_back\n",
        "        51 as weeks_back\n",
    ),
    # Every week of the data counts as lying before the earlier day, also all of year 2.
    "later weeks count as earlier ones": (
        "    where customer_weeks.weeks_before_the_later_day - days.weeks_back >= 1\n",
        "    where customer_weeks.weeks_before_the_later_day - days.weeks_back >= -51\n",
    ),
}


@pytest.mark.parametrize("how", LOOKS_AHEAD)
def test_an_earlier_group_that_looks_ahead_is_noticed(world, tmp_path, how):
    """Change the SQL of the moves so that it looks ahead, and both guards have to fail."""
    database, work = world["database"], world["work"]
    # The query of the table as dbt sent it to the test bench.
    query = (work / "target/compiled/retail/models/marts/dim_customer_moves.sql").read_text(
        encoding="utf-8"
    )
    right, wrong = LOOKS_AHEAD[how]
    assert query.count(right) == 1

    def build_the_faulty_table(where: Path) -> None:
        with duckdb.connect(str(where)) as connection:
            connection.execute(
                "create or replace table marts.dim_customer_moves as " + query.replace(right, wrong)
            )

    # The query names the database by the name of its file, so each copy keeps that name.
    faulty = tmp_path / "faulty" / database.name
    faulty.parent.mkdir()
    shutil.copy(database, faulty)
    build_the_faulty_table(faulty)
    assert rows_of(faulty, THE_EARLIER_DAY) != rows_of(database, THE_EARLIER_DAY)

    # The test on made-up rows: with the purchases of year 2 removed, an earlier group or a
    # count of year 1 changes.
    cut = tmp_path / "cut" / database.name
    cut.parent.mkdir()
    without_the_purchases_from_the_earlier_day_on(faulty, cut)
    build_the_faulty_table(cut)
    assert rows_of(cut, THE_EARLIER_DAY) != rows_of(faulty, THE_EARLIER_DAY)

    # The check in dbt, which also runs on the real data at every build.
    check = "customer_moves_follow_the_rules"
    assert run_dbt("test", faulty, tmp_path, select=check)[check] == "fail"


# ----------------------------------------------------------------------------------------
# The check of the step: does the order of the groups last a year?
# ----------------------------------------------------------------------------------------


def made_up_tables(
    gone: dict[str, float | None], frequent: dict[str, float | None]
) -> dict[str, list[dict]]:
    """A table customer_moves that holds only what the check reads. The shares are made up."""
    rows = []
    for earlier in EARLIER_GROUPS:
        for later_order, later in enumerate(LATER_GROUPS, start=1):
            shares = {GONE: gone, FREQUENT: frequent}.get(later)
            if shares is None or earlier not in shares:
                continue
            rows.append(
                {
                    "earlier_group_order": EARLIER_GROUP_ORDER[earlier],
                    "earlier_group": earlier,
                    "later_group_order": later_order,
                    "later_group": later,
                    "share_of_the_earlier_group": shares[earlier],
                }
            )
    return {"customer_moves": rows}


GONE_RISES = {FREQUENT: 0.02, REGULAR: 0.1, OCCASIONAL: 0.4, SLIPPING_AWAY: 0.6}
FREQUENT_FALLS = {FREQUENT: 0.5, REGULAR: 0.08, OCCASIONAL: 0.01}
# The groups that have no place in either order. Their shares can be anything.
NO_PLACE = {NEW_OR_BACK: 0.99, GONE_OR_NO_PURCHASE_YET: 0.0}


def test_the_check_holds_when_both_orders_hold():
    found = the_check(
        made_up_tables(
            GONE_RISES | NO_PLACE,
            # "Slipping away" is not in the order of "Frequent a year later": more of its
            # customers may buy often again than of the "Occasional" ones.
            FREQUENT_FALLS | {SLIPPING_AWAY: 0.3} | NO_PLACE,
        )
    )
    assert found.holds and found.gone.holds and found.frequent.holds
    assert found.gone.first_break is None and found.frequent.first_break is None
    assert found.verdict == THE_ORDER_LASTS
    assert found.gone.shares == tuple(GONE_RISES.items())
    assert found.frequent.shares == tuple(FREQUENT_FALLS.items())
    assert (found.gone.later_group, found.gone.rises) == (GONE, True)
    assert (found.frequent.later_group, found.frequent.rises) == (FREQUENT, False)


@pytest.mark.parametrize(
    ("change", "first_break"),
    [
        # Two neighbours are level: "higher" means higher.
        ({REGULAR: 0.02}, (FREQUENT, REGULAR)),
        # One group is below the one before it.
        ({OCCASIONAL: 0.05}, (REGULAR, OCCASIONAL)),
        ({SLIPPING_AWAY: 0.3}, (OCCASIONAL, SLIPPING_AWAY)),
        # A share that the table does not show cannot be in order.
        ({OCCASIONAL: None}, (REGULAR, OCCASIONAL)),
        ({FREQUENT: None}, (FREQUENT, REGULAR)),
    ],
)
def test_the_check_does_not_hold_when_gone_does_not_rise(change, first_break):
    found = the_check(made_up_tables(GONE_RISES | change, FREQUENT_FALLS))
    assert not found.holds
    assert not found.gone.holds and found.frequent.holds
    assert found.gone.first_break == first_break
    assert found.verdict == THE_ORDER_DOES_NOT_LAST


@pytest.mark.parametrize(
    ("change", "first_break"),
    [
        ({REGULAR: 0.5}, (FREQUENT, REGULAR)),
        ({OCCASIONAL: 0.2}, (REGULAR, OCCASIONAL)),
        ({REGULAR: None}, (FREQUENT, REGULAR)),
    ],
)
def test_the_check_does_not_hold_when_frequent_does_not_fall(change, first_break):
    found = the_check(made_up_tables(GONE_RISES, FREQUENT_FALLS | change))
    assert not found.holds
    assert found.gone.holds and not found.frequent.holds
    assert found.frequent.first_break == first_break
    assert found.verdict == THE_ORDER_DOES_NOT_LAST


def test_the_check_does_not_hold_when_a_pair_is_missing_from_the_table():
    gone = {name: share for name, share in GONE_RISES.items() if name != SLIPPING_AWAY}
    found = the_check(made_up_tables(gone, FREQUENT_FALLS))
    assert not found.holds
    assert found.gone.first_break == (OCCASIONAL, SLIPPING_AWAY)
    assert dict(found.gone.shares)[SLIPPING_AWAY] is None


def test_the_check_reads_the_table_of_the_made_up_world(world, bench):
    """On the made-up world the check gives the answer that its shares give, whatever it is."""
    tables = {
        "customer_moves": built_table(
            bench, "customer_moves", "earlier_group_order, later_group_order"
        )
    }
    found = the_check(tables)

    def in_order(shares: list[float | None], rises: bool) -> bool:
        return all(
            first is not None
            and second is not None
            and (second > first) == rises
            and second != first
            for first, second in zip(shares, shares[1:], strict=False)
        )

    assert found.gone.holds == in_order([share for _, share in found.gone.shares], True)
    assert found.frequent.holds == in_order([share for _, share in found.frequent.shares], False)
    assert found.holds == (found.gone.holds and found.frequent.holds)
    assert [name for name, _ in found.gone.shares] == list(ORDER_OF_GONE)
    assert [name for name, _ in found.frequent.shares] == list(ORDER_OF_FREQUENT)
    rows = customer_moves.moves(tables)
    assert len(rows) == 48
    assert rows[FREQUENT, FREQUENT]["earlier_group_order"] == 1
    assert rows[GONE_OR_NO_PURCHASE_YET, NO_PURCHASE_YET]["later_group_order"] == 8
