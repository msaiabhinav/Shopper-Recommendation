"""The customer groups of step 2B.1, tested on made-up rows.

Step 2B.1 sorts every customer of the customer file into one of eight groups, as the retailer
would have seen them on the morning of one day, the day of the groups. dbt builds one table
with the group of every customer (dim_customer_groups) and four small result tables that
describe the groups.

Every customer, product and purchase in this file is made up. They feed no result, no chart
and no example of the project. They are here to answer four questions before anything is sent
to BigQuery:

1. Does every rule put a customer where its words say? Made-up customers buy on days that sit
   on each side of every limit, and each of them has the group written next to them here.
2. Do the table of the groups and the four result tables hold what their SQL files promise?
   Every figure is worked out a second time in plain Python, day by day and straight from the
   raw rows, and the two calculations are compared. This is done twice: with the rule on
   small groups switched off, and with it switched on as for the real tables.
3. Does a group ever use a purchase from the day of the groups or later? Those purchases are
   removed, and no group may change. And would these tests notice if one did? A copy of the
   table is made to look ahead on purpose, and the tests have to fail on it.
4. Does the check of the step say "the groups tell the customers apart" only when the share
   who buy afterwards falls in the order that was set in advance?

The made-up world is the one of tests/test_result_tables.py, where customers buy by chance,
and a few more customers who buy on days that sit on each side of every limit.
tests/test_clean_tables.py breaks each rule of the six new checks on purpose.
"""

from __future__ import annotations

import shutil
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
    fill_raw_tables,
    made_up_id,
    run_dbt,
)
from test_propensity_job import first_parts, in_line
from test_result_tables import (
    AGE_GROUPS,
    PRICES,
    PRODUCTS,
    Purchase,
    assert_same,
    built_table,
    by,
    in_billionths,
    made_up_world,
)

from retail.reports import customer_groups
from retail.reports.answers import CUSTOMER_GROUPS, SMALLEST_GROUP, check_table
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
    ORDER_OF_THE_CHECK,
    RECENT_WEEKS,
    REGULAR,
    REGULAR_FROM_WEEKS,
    RULES,
    SLIPPING_AWAY,
    THE_GROUPS_DO_NOT_TELL_APART,
    THE_GROUPS_TELL_APART,
    the_check,
)

SETTINGS = yaml.safe_load((DBT_PROJECT / "dbt_project.yml").read_text(encoding="utf-8"))["vars"]
# The day of the groups: the first day of the first live week. The live weeks are the last
# weeks of the data, and their number is a setting in dbt_project.yml.
DAY = LAST_DAY + timedelta(days=1) - timedelta(weeks=SETTINGS["live_weeks"])
# A group looks back this many days from the day of the groups: 52 weeks.
LOOKS_BACK = 7 * LOOKS_BACK_WEEKS

# ----------------------------------------------------------------------------------------
# The made-up world
# ----------------------------------------------------------------------------------------


def in_week(number: int, day: int = 3) -> date:
    """A day of the week that began so many weeks before the day of the groups.

    Week 1 is the week that ends on the day before the day of the groups. Without a second
    number the day is the Saturday of the week: a week starts on a Wednesday.
    """
    return DAY - timedelta(weeks=number) + timedelta(days=day)


def days_before(number: int) -> date:
    return DAY - timedelta(days=number)


# Customers who buy one piece on each of these days, and the group that the rules give them.
# The days sit on both sides of every limit: 12 weeks and 4 weeks with a purchase, half a year
# (182 days), a quarter (91 days) and a year (364 days) before the day of the groups, and the
# day of the groups itself.
CASES: list[tuple[str, list[date], str]] = [
    # How often. The first purchase lies 20 weeks back and the last one in the last weeks, so
    # the customer is neither new nor slipping away.
    ("bought in 1 week", [in_week(20)], OCCASIONAL),
    ("bought in 3 weeks", [in_week(20), in_week(5), in_week(1)], OCCASIONAL),
    ("bought in 4 weeks", [in_week(20), in_week(5), in_week(2), in_week(1)], REGULAR),
    ("bought in 11 weeks", [in_week(20)] + [in_week(n) for n in range(1, 11)], REGULAR),
    ("bought in 12 weeks", [in_week(20)] + [in_week(n) for n in range(1, 12)], FREQUENT),
    ("bought in all 52 weeks", [in_week(n) for n in range(1, 53)], FREQUENT),
    # Many days in few weeks: the weeks count, not the days.
    (
        "bought on 12 days in 3 weeks",
        [in_week(n, day) for n in (20, 5, 1) for day in range(4)],
        OCCASIONAL,
    ),
    # Slipping away: nothing in the last 26 weeks, which are the last 182 days.
    ("last bought 182 days before", [days_before(182)], OCCASIONAL),
    ("last bought 183 days before", [days_before(183)], SLIPPING_AWAY),
    ("last bought 364 days before", [days_before(364)], SLIPPING_AWAY),
    # Slipping away comes before "how often": 26 weeks with a purchase, none of them lately.
    (
        "bought in 26 weeks, all more than half a year back",
        [in_week(n) for n in range(27, 53)],
        SLIPPING_AWAY,
    ),
    # Gone: nothing in the last 52 weeks, which are the last 364 days.
    ("last bought 365 days before", [days_before(365)], GONE),
    ("bought on the first day of the data only", [FIRST_DAY], GONE),
    # A purchase on the day of the groups, or after it, is not known on that morning.
    ("bought long ago, and again on the day of the groups", [days_before(400), DAY], GONE),
    ("bought long ago, and again on the last day of the data", [days_before(400), LAST_DAY], GONE),
    # New: every purchase of the last 52 weeks in the last 13 weeks, which are the last 91
    # days, and none before the 52 weeks.
    ("first bought on the day before", [days_before(1)], NEW),
    ("first bought 91 days before", [days_before(91)], NEW),
    ("first bought 92 days before", [days_before(92)], OCCASIONAL),
    # New comes before "how often": 13 weeks with a purchase, and still new.
    ("first bought 13 weeks before, and every week since", [in_week(n) for n in range(1, 14)], NEW),
    # Back: the same, but the customer had bought before the 52 weeks.
    ("back after more than a year, 91 days before", [days_before(365), days_before(91)], BACK),
    (
        "back after more than a year, 92 days before",
        [days_before(365), days_before(92)],
        OCCASIONAL,
    ),
    (
        "bought 364 days before, and again 91 days before",
        [days_before(364), days_before(91)],
        OCCASIONAL,
    ),
    (
        "back after a long time, and every week since",
        [days_before(500)] + [in_week(n) for n in range(1, 14)],
        BACK,
    ),
    # No purchase yet.
    ("never bought", [], NO_PURCHASE_YET),
    ("first bought on the day of the groups", [DAY], NO_PURCHASE_YET),
    ("first bought on the last day of the data", [LAST_DAY], NO_PURCHASE_YET),
]

# The products that the added customers buy: one of each of the two index groups that are
# sold. The second one is on sale from day 200 of the data.
ARTICLE_A = PRODUCTS[0][0]
ARTICLE_B, FIRST_DAY_OF_B = PRODUCTS[2][0], PRODUCTS[2][3]


def made_up_rows() -> tuple[list[tuple], list[tuple], list[tuple], dict[int, int | None], dict]:
    """The raw rows, the age of every customer, and the numbers of the added customers."""
    customers, products, purchases, ages = made_up_world()
    added: dict[str, int] = {}
    for place, (what, shopping_days, _) in enumerate(CASES):
        number = len(customers) + 1
        added[what] = number
        # The ages go through the age groups, and every fourth customer has none.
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
            assert FIRST_DAY <= day <= LAST_DAY
            on_sale = (day - FIRST_DAY).days >= FIRST_DAY_OF_B
            purchases.append(
                (
                    day.isoformat(),
                    made_up_id(number),
                    ARTICLE_B if on_sale and (number + turn) % 2 else ARTICLE_A,
                    PRICES[(number + turn) % len(PRICES)],
                    "2" if (number + turn) % 3 else "1",
                )
            )
    return customers, products, purchases, ages, added


@pytest.fixture(scope="module")
def world(tmp_path_factory):
    """The test bench after "dbt build" on the made-up world, and the raw rows themselves.

    The rule on small groups is switched off here, so that every figure can be compared.
    What needs the scores of the model is left out: the shared world further down has them.
    """
    customers, products, purchases, ages, added = made_up_rows()
    work = tmp_path_factory.mktemp("groups")
    database = work / "bench.duckdb"
    fill_raw_tables(database, customers, products, purchases)
    statuses = run_dbt("build", database, work, exclude=NEEDS_THE_SCORES)
    return {
        "database": database,
        "work": work,
        "statuses": statuses,
        "customers": customers,
        "purchases": [Purchase(row) for row in purchases],
        "ages": ages,
        "added": added,
    }


@pytest.fixture
def bench(world):
    with duckdb.connect(str(world["database"]), read_only=True) as connection:
        yield connection


# ----------------------------------------------------------------------------------------
# The second calculation. It reads the raw rows, never a table that dbt built, and it counts
# in days where the SQL counts in weeks.
# ----------------------------------------------------------------------------------------


def weeks_before(days: int) -> int:
    """1 for a purchase 1 to 7 days before the day of the groups, 2 for 8 to 14, and so on."""
    return (days + 6) // 7


def expected_groups(purchases: list[Purchase], numbers: list[int]) -> dict[int, dict]:
    """The row of dim_customer_groups for every customer, by the customer's number."""
    bought = by(purchases, lambda p: p.customer)
    expected = {}
    for number in sorted(numbers):
        # Every purchase from before the day of the groups, with the number of days it lies
        # before that day.
        before = [((DAY - p.day).days, p) for p in bought.get(number, []) if p.day < DAY]
        inside = [(days, p) for days, p in before if days <= LOOKS_BACK]
        long_ago = [days for days, _ in before if days > LOOKS_BACK]
        weeks = {weeks_before(days) for days, _ in inside}
        if not before:
            group = NO_PURCHASE_YET
        elif not inside:
            group = GONE
        elif min(days for days, _ in inside) > 7 * RECENT_WEEKS:
            group = SLIPPING_AWAY
        elif max(weeks) <= NEW_WITHIN_WEEKS:
            group = BACK if long_ago else NEW
        elif len(weeks) >= FREQUENT_FROM_WEEKS:
            group = FREQUENT
        elif len(weeks) >= REGULAR_FROM_WEEKS:
            group = REGULAR
        else:
            group = OCCASIONAL
        expected[number] = {
            "customer_key": number,
            "cut_off_date": DAY,
            "group_order": GROUPS.index(group) + 1,
            "customer_group": group,
            "bought_before_the_last_52_weeks": bool(long_ago),
            "weeks_with_purchase_last_52": len(weeks),
            "shopping_days_last_52": len({days for days, _ in inside}),
            "pieces_last_52": len(inside),
            "spend_in_billionths_last_52": sum(in_billionths(p.price) for _, p in inside),
            "pieces_channel_2_last_52": sum(1 for _, p in inside if p.channel == 2),
            "days_since_last_purchase": min((days for days, _ in inside), default=None),
            "weeks_since_first_purchase": max(weeks, default=None),
        }
    return expected


def may_be_shown(count: int, smallest_group: int) -> bool:
    """A count of customers is shown if it is nobody, or at least the smallest group."""
    return count == 0 or count >= smallest_group


def divided(top: float, bottom: float) -> float | None:
    return top / bottom if bottom else None


def gets_fashion_news(customers: list[tuple]) -> dict[int, bool]:
    """Whether a customer gets the fashion news, regularly or monthly, by the raw file."""
    return {
        int(customer_id, 16): news is not None and news.upper() in ("REGULARLY", "MONTHLY")
        for customer_id, _, _, _, news, _, _ in customers
    }


def expected_customer_groups(
    groups: dict[int, dict], customers: list[tuple], purchases: list[Purchase], smallest_group: int
) -> list[dict]:
    news = gets_fashion_news(customers)
    afterwards = by([p for p in purchases if p.day >= DAY], lambda p: p.customer)
    all_pieces = sum(row["pieces_last_52"] for row in groups.values())
    all_spend = sum(row["spend_in_billionths_last_52"] for row in groups.values())
    all_pieces_afterwards = sum(len(rows) for rows in afterwards.values())
    expected = []
    for order, name in enumerate(GROUPS, start=1):
        members = [row for row in groups.values() if row["group_order"] == order]
        with_news = sum(1 for row in members if news[row["customer_key"]])
        pieces = sum(row["pieces_last_52"] for row in members)
        spend = sum(row["spend_in_billionths_last_52"] for row in members)
        came_again = sum(1 for row in members if row["customer_key"] in afterwards)
        pieces_afterwards = sum(len(afterwards.get(row["customer_key"], [])) for row in members)
        shown = may_be_shown(len(members), smallest_group)
        news_shown = shown and may_be_shown(with_news, smallest_group)
        afterwards_shown = shown and may_be_shown(came_again, smallest_group)
        price_index = (
            100 * (spend / pieces) / (all_spend / all_pieces) if pieces and all_pieces else None
        )
        expected.append(
            {
                "group_order": order,
                "customer_group": name,
                "customers": len(members) if shown else None,
                "share_of_customers": len(members) / len(groups) if shown else None,
                "customers_with_fashion_news": with_news if news_shown else None,
                "customer_weeks_with_purchase": (
                    sum(row["weeks_with_purchase_last_52"] for row in members) if shown else None
                ),
                "pieces_last_52": pieces if shown else None,
                "share_of_pieces_last_52": divided(pieces, all_pieces) if shown else None,
                "spend_last_52": spend / 1_000_000_000 if shown else None,
                "share_of_spend_last_52": divided(spend, all_spend) if shown else None,
                "pieces_channel_2_last_52": (
                    sum(row["pieces_channel_2_last_52"] for row in members) if shown else None
                ),
                "price_index_last_52": price_index if shown else None,
                "customers_who_bought_afterwards": came_again if afterwards_shown else None,
                "share_who_bought_afterwards": (
                    divided(came_again, len(members)) if afterwards_shown else None
                ),
                "pieces_afterwards": pieces_afterwards if afterwards_shown else None,
                "share_of_pieces_afterwards": (
                    divided(pieces_afterwards, all_pieces_afterwards) if afterwards_shown else None
                ),
            }
        )
    return expected


def age_group_of(age: int | None) -> int:
    if age is None:
        return 9
    return next(order for order, _, low, high in AGE_GROUPS if low <= age <= high)


AGE_GROUP_NAMES = {order: name for order, name, _, _ in AGE_GROUPS} | {9: "Age not known"}


def expected_by_age_group(
    groups: dict[int, dict], ages: dict[int, int | None], smallest_group: int
) -> list[dict]:
    expected = []
    for order, name in enumerate(GROUPS, start=1):
        members = [number for number, row in groups.items() if row["group_order"] == order]
        for age_order, age_name in sorted(AGE_GROUP_NAMES.items()):
            customers = sum(1 for number in members if age_group_of(ages[number]) == age_order)
            shown = may_be_shown(customers, smallest_group)
            expected.append(
                {
                    "group_order": order,
                    "customer_group": name,
                    "age_group_order": age_order,
                    "age_group": age_name,
                    "customers": customers if shown else None,
                    "share_of_group": divided(customers, len(members)) if shown else None,
                }
            )
    return expected


INDEX_GROUP_OF = {int(article): index_group for article, index_group, _, _ in PRODUCTS}
# The six groups whose customers bought in the 52 weeks before the day of the groups.
BUYING_GROUPS = GROUPS[:6]


def expected_by_index_group(
    groups: dict[int, dict], purchases: list[Purchase], smallest_group: int
) -> list[dict]:
    inside = [p for p in purchases if 1 <= (DAY - p.day).days <= LOOKS_BACK]
    expected = []
    for order, name in enumerate(BUYING_GROUPS, start=1):
        members = {number for number, row in groups.items() if row["group_order"] == order}
        own = [p for p in inside if p.customer in members]
        for index_group in sorted(set(INDEX_GROUP_OF.values())):
            pieces = [p for p in own if INDEX_GROUP_OF[p.article] == index_group]
            customers = len({p.customer for p in pieces})
            shown = may_be_shown(customers, smallest_group)
            expected.append(
                {
                    "group_order": order,
                    "customer_group": name,
                    "index_group_name": index_group,
                    "customers": customers if shown else None,
                    "share_of_group_customers": (
                        divided(customers, len(members)) if shown else None
                    ),
                    "pieces_last_52": len(pieces) if shown else None,
                    "share_of_group_pieces": divided(len(pieces), len(own)) if shown else None,
                }
            )
    return expected


def expected_groups_and_the_model(
    groups: dict[int, dict],
    purchases: list[Purchase],
    scores: dict[tuple[int, date], int],
    smallest_group: int,
) -> list[dict]:
    """The groups against the scores of the first live week, counted with plain lists."""
    buyers = {p.customer for p in purchases if 0 <= (p.day - DAY).days <= 6}
    # A customer has a score for the week if they bought in the 52 weeks before it.
    scored = [
        {**row, "week_start": DAY, "bought": number in buyers}
        for number, row in groups.items()
        if row["weeks_with_purchase_last_52"] > 0
    ]
    assert {(row["customer_key"], DAY) for row in scored} == set(scores)
    top = {
        line: {row["customer_key"] for row in first_parts(in_line(scored, line, scores), 10)}
        for line in ("model", "most_often")
    }
    expected = []
    for order, name in enumerate(GROUPS, start=1):
        members = [row for row in scored if row["group_order"] == order]
        by_model = sum(1 for row in members if row["customer_key"] in top["model"])
        by_rule = sum(1 for row in members if row["customer_key"] in top["most_often"])
        expected_to_buy = (
            sum(scores[row["customer_key"], DAY] for row in members) + 500_000
        ) // 1_000_000
        bought = sum(1 for row in members if row["bought"])
        shown = may_be_shown(len(members), smallest_group)
        model_shown = shown and may_be_shown(by_model, smallest_group)
        rule_shown = shown and may_be_shown(by_rule, smallest_group)
        bought_shown = shown and may_be_shown(bought, smallest_group)
        expected.append(
            {
                "group_order": order,
                "customer_group": name,
                "scored_customers": len(members) if shown else None,
                "customers_in_top_tenth_by_model": by_model if model_shown else None,
                "share_in_top_tenth_by_model": (
                    divided(by_model, len(members)) if model_shown else None
                ),
                "share_of_top_tenth_by_model": (
                    divided(by_model, len(top["model"])) if model_shown else None
                ),
                "customers_in_top_tenth_by_rule": by_rule if rule_shown else None,
                "share_of_top_tenth_by_rule": (
                    divided(by_rule, len(top["most_often"])) if rule_shown else None
                ),
                "customers_expected_to_buy": (
                    expected_to_buy
                    if shown and may_be_shown(expected_to_buy, smallest_group)
                    else None
                ),
                "customers_who_bought": bought if bought_shown else None,
                "share_who_bought": divided(bought, len(members)) if bought_shown else None,
            }
        )
    return expected


# ----------------------------------------------------------------------------------------
# The settings and the names
# ----------------------------------------------------------------------------------------


def test_the_limits_are_the_settings_of_dbt():
    assert SETTINGS["frequent_from_weeks"] == FREQUENT_FROM_WEEKS == 12
    assert SETTINGS["regular_from_weeks"] == REGULAR_FROM_WEEKS == 4
    assert SETTINGS["recent_weeks"] == RECENT_WEEKS == 26
    assert SETTINGS["new_within_weeks"] == NEW_WITHIN_WEEKS == 13
    assert LOOKS_BACK_WEEKS == 52
    # The limits are in an order that lets every group have customers.
    assert 1 < REGULAR_FROM_WEEKS < FREQUENT_FROM_WEEKS <= LOOKS_BACK_WEEKS
    assert NEW_WITHIN_WEEKS < RECENT_WEEKS < LOOKS_BACK_WEEKS


def test_the_day_of_the_groups_is_the_first_day_of_the_first_live_week(bench):
    assert DAY == date(2020, 7, 1)
    # A Wednesday, like the first day of every week of the project. Monday is 0 in Python.
    assert DAY.weekday() == 2
    assert bench.execute(
        "select min(week_start) from reporting.target_weekly where is_live_week"
    ).fetchone() == (DAY,)
    assert bench.execute(
        "select distinct cut_off_date from marts.dim_customer_groups"
    ).fetchall() == [(DAY,)]


def test_the_names_of_the_groups_are_the_ones_of_the_sql(bench):
    assert len(GROUPS) == len(set(GROUPS)) == 8
    for table in ("customer_groups", "customer_groups_by_age_group"):
        assert bench.execute(
            f"select distinct group_order, customer_group from reporting.{table} order by 1"
        ).fetchall() == list(enumerate(GROUPS, start=1))
    assert bench.execute(
        "select distinct group_order, customer_group "
        "from reporting.customer_groups_by_index_group order by 1"
    ).fetchall() == list(enumerate(BUYING_GROUPS, start=1))
    # Every group has its rule in plain words, and the check names five of the groups.
    assert list(RULES) == list(GROUPS)
    assert set(ORDER_OF_THE_CHECK) <= set(GROUPS)
    assert ORDER_OF_THE_CHECK == (FREQUENT, REGULAR, OCCASIONAL, SLIPPING_AWAY, GONE)


# ----------------------------------------------------------------------------------------
# The rules, and the second calculation
# ----------------------------------------------------------------------------------------


def test_everything_builds_and_every_check_passes(world):
    statuses = world["statuses"]
    assert {name for name, status in statuses.items() if status not in ("success", "pass")} == set()
    for table in (
        "dim_customer_groups",
        "customer_groups",
        "customer_groups_by_age_group",
        "customer_groups_by_index_group",
    ):
        assert statuses[table] == "success"
    for check in (
        "customer_groups_follow_their_rules",
        "customer_groups_cover_every_customer",
        "customer_group_figures_fit_together",
        "customer_groups_by_age_group_add_up",
        "customer_groups_by_index_group_add_up",
    ):
        assert statuses[check] == "pass"


def test_every_made_up_customer_at_a_limit_is_in_the_group_written_next_to_them(world, bench):
    found = dict(
        bench.execute(
            "select customer_key, customer_group from marts.dim_customer_groups"
        ).fetchall()
    )
    for what, _, group in CASES:
        assert found[world["added"][what]] == group, what
    # The cases reach every group, and both sides of every limit.
    assert {group for _, _, group in CASES} == set(GROUPS)


def test_the_made_up_world_has_customers_in_every_group(world):
    groups = expected_groups(world["purchases"], list(world["ages"]))
    sizes = {name: 0 for name in GROUPS}
    for row in groups.values():
        sizes[row["customer_group"]] += 1
    assert all(size >= 2 for size in sizes.values()), sizes
    # Some customers of every group that can buy afterwards did so, and some did not.
    afterwards = {p.customer for p in world["purchases"] if p.day >= DAY}
    for name in (FREQUENT, REGULAR, OCCASIONAL, SLIPPING_AWAY, GONE, NO_PURCHASE_YET):
        members = {number for number, row in groups.items() if row["customer_group"] == name}
        assert members & afterwards, name
        assert name == FREQUENT or members - afterwards, name


def test_the_groups_equal_the_second_calculation(world, bench):
    expected = expected_groups(world["purchases"], list(world["ages"]))
    answer = bench.execute("select * from marts.dim_customer_groups order by customer_key")
    names = [column[0] for column in answer.description]
    found = [dict(zip(names, row, strict=True)) for row in answer.fetchall()]
    assert found == list(expected.values())


def test_customer_groups_equals_the_second_calculation(world, bench):
    groups = expected_groups(world["purchases"], list(world["ages"]))
    assert_same(
        built_table(bench, "customer_groups", "group_order"),
        expected_customer_groups(groups, world["customers"], world["purchases"], 1),
    )


def test_customer_groups_by_age_group_equals_the_second_calculation(world, bench):
    groups = expected_groups(world["purchases"], list(world["ages"]))
    assert_same(
        built_table(bench, "customer_groups_by_age_group", "group_order, age_group_order"),
        expected_by_age_group(groups, world["ages"], 1),
    )


def test_customer_groups_by_index_group_equals_the_second_calculation(world, bench):
    groups = expected_groups(world["purchases"], list(world["ages"]))
    assert_same(
        built_table(bench, "customer_groups_by_index_group", "group_order, index_group_name"),
        expected_by_index_group(groups, world["purchases"], 1),
    )


# ----------------------------------------------------------------------------------------
# The same on the world that all test files share. It was built with the scores of the model
# and with the rule on small groups switched on, as for the real tables.
# ----------------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def shared(built_world):
    database, statuses, purchases, ages = built_world
    customers, _, _, _ = made_up_world()
    rows = [Purchase(row) for row in purchases]
    with duckdb.connect(str(database), read_only=True) as connection:
        scores = {
            (customer, DAY): score
            for customer, score in connection.execute(
                "select customer_key, score_in_millionths from ml.replay_scores "
                "where week_start = ?",
                [DAY],
            ).fetchall()
        }
    return {
        "database": database,
        "statuses": statuses,
        "customers": customers,
        "purchases": rows,
        "ages": ages,
        "groups": expected_groups(rows, list(ages)),
        "scores": scores,
    }


@pytest.fixture
def shared_bench(shared):
    with duckdb.connect(str(shared["database"]), read_only=True) as connection:
        yield connection


def test_the_six_checks_pass_on_the_shared_world(shared):
    for check in (
        "customer_groups_follow_their_rules",
        "customer_groups_cover_every_customer",
        "customer_group_figures_fit_together",
        "customer_groups_by_age_group_add_up",
        "customer_groups_by_index_group_add_up",
        "customer_groups_and_the_model_fit_the_replay",
    ):
        assert shared["statuses"][check] == "pass"
    assert shared["statuses"]["customer_groups_and_the_model"] == "success"


def test_the_four_tables_equal_the_second_calculation_with_small_groups_left_empty(
    shared, shared_bench
):
    groups, purchases = shared["groups"], shared["purchases"]
    expected = {
        "customer_groups": expected_customer_groups(
            groups, shared["customers"], purchases, SMALLEST_GROUP
        ),
        "customer_groups_by_age_group": expected_by_age_group(
            groups, shared["ages"], SMALLEST_GROUP
        ),
        "customer_groups_by_index_group": expected_by_index_group(
            groups, purchases, SMALLEST_GROUP
        ),
        "customer_groups_and_the_model": expected_groups_and_the_model(
            groups, purchases, shared["scores"], SMALLEST_GROUP
        ),
    }
    for table in CUSTOMER_GROUPS.tables:
        found = built_table(shared_bench, table.name, ", ".join(table.keys))
        assert_same(found, expected[table.name])
        # This world sits on both sides of the rule: every table has a count that is left
        # empty and a count that is shown.
        counts = [row[name] for row in expected[table.name] for name in row if "customers" in name]
        assert any(count is None for count in counts), table.name
        assert any(count is not None and count >= SMALLEST_GROUP for count in counts), table.name


def test_the_four_tables_may_be_printed_as_they_are(shared_bench):
    """The rules for a public log find no count of 1 to 9 customers in the four tables."""
    for table in CUSTOMER_GROUPS.tables:
        answer = shared_bench.execute(f"select * from reporting.{table.name}")
        names = [column[0] for column in answer.description]
        check_table(table, names, answer.fetchall(), SMALLEST_GROUP)


def test_the_groups_and_the_model_with_every_count_shown(shared, tmp_path):
    """The table that needs the scores, built once more with the rule on small groups off."""
    copy = tmp_path / shared["database"].name
    shutil.copy(shared["database"], copy)
    # All four tables are built again, so that the checks compare tables of one kind.
    tables = " ".join(table.name for table in CUSTOMER_GROUPS.tables)
    statuses = run_dbt("build", copy, tmp_path, select=tables)
    assert {name for name, status in statuses.items() if status not in ("success", "pass")} == set()
    assert statuses["customer_groups_and_the_model_fit_the_replay"] == "pass"
    with duckdb.connect(str(copy), read_only=True) as connection:
        assert_same(
            built_table(connection, "customer_groups_and_the_model", "group_order"),
            expected_groups_and_the_model(
                shared["groups"], shared["purchases"], shared["scores"], 1
            ),
        )
        # Nobody without a purchase in the last 52 weeks has a score.
        assert connection.execute(
            "select sum(scored_customers) from reporting.customer_groups_and_the_model "
            "where group_order >= 7"
        ).fetchone() == (0,)


# ----------------------------------------------------------------------------------------
# The day of the groups is a cut-off date
# ----------------------------------------------------------------------------------------

GROUPS_TABLE = "select * from marts.dim_customer_groups order by customer_key"


def rows_of(database: Path, query: str) -> list[tuple]:
    with duckdb.connect(str(database), read_only=True) as connection:
        return connection.execute(query).fetchall()


def without_the_purchases_from_the_day_on(database: Path, copy: Path) -> Path:
    """A copy of the test bench in which nothing was bought from the day of the groups on."""
    shutil.copy(database, copy)
    with duckdb.connect(str(copy)) as connection:
        connection.execute("delete from marts.fct_purchases where purchase_date >= ?", [DAY])
        connection.execute("delete from marts.fct_customer_week where week_start >= ?", [DAY])
    return copy


def test_no_group_changes_when_the_purchases_from_the_day_on_are_removed(world, tmp_path):
    """Remove every purchase from the day of the groups on, and build the groups again.

    Every customer has to be in the same group, with the same counts. If a group had used a
    purchase from that day or later, it would now be another one.
    """
    database = world["database"]
    before = rows_of(database, GROUPS_TABLE)
    cut = without_the_purchases_from_the_day_on(database, tmp_path / database.name)
    statuses = run_dbt("run", cut, tmp_path, select="dim_customer_groups customer_groups")
    assert statuses["dim_customer_groups"] == statuses["customer_groups"] == "success"
    assert rows_of(cut, GROUPS_TABLE) == before

    # The other way round for what happened afterwards: with those purchases gone, nobody
    # bought afterwards any more. So the removal is seen where it should be.
    bought_afterwards = "select sum(customers_who_bought_afterwards) from reporting.customer_groups"
    assert rows_of(database, bought_afterwards)[0][0] > 0
    assert rows_of(cut, bought_afterwards) == [(0,)]


# Two ways in which the SQL of the groups could look ahead. Each is one changed line.
LOOKS_AHEAD = {
    # Every purchase of the data counts as "bought before", also all the later ones.
    "later purchases count as earlier ones": (
        "    where week_start < ((cast('2020-09-22' as date) + 1) - 84)\n    group by",
        "    where week_start < ((cast('2020-09-22' as date) + 1) - 84) + 7000\n    group by",
    ),
    # The counts are those of a week later, so they hold the first week after the day.
    "the counts of the following week": (
        "    where week_start = ((cast('2020-09-22' as date) + 1) - 84)",
        "    where week_start = ((cast('2020-09-22' as date) + 1) - 84) + 7",
    ),
}


@pytest.mark.parametrize("how", LOOKS_AHEAD)
def test_a_group_that_looks_ahead_is_noticed(world, tmp_path, how):
    """Change the SQL of the groups so that it looks ahead, and both guards have to fail."""
    database, work = world["database"], world["work"]
    # The query of the table as dbt sent it to the test bench.
    query = (work / "target/compiled/retail/models/marts/dim_customer_groups.sql").read_text(
        encoding="utf-8"
    )
    right, wrong = LOOKS_AHEAD[how]
    assert query.count(right) == 1

    def build_the_faulty_table(where: Path) -> None:
        with duckdb.connect(str(where)) as connection:
            connection.execute(
                "create or replace table marts.dim_customer_groups as "
                + query.replace(right, wrong)
            )

    # The query names the database by the name of its file, so each copy keeps that name.
    faulty = tmp_path / "faulty" / database.name
    faulty.parent.mkdir()
    shutil.copy(database, faulty)
    build_the_faulty_table(faulty)
    assert rows_of(faulty, GROUPS_TABLE) != rows_of(database, GROUPS_TABLE)

    # The test on made-up rows: with the later purchases removed, a group changes.
    cut = tmp_path / "cut" / database.name
    cut.parent.mkdir()
    without_the_purchases_from_the_day_on(faulty, cut)
    build_the_faulty_table(cut)
    assert rows_of(cut, GROUPS_TABLE) != rows_of(faulty, GROUPS_TABLE)

    # The check in dbt, which also runs on the real data at every build.
    check = "customer_groups_follow_their_rules"
    assert run_dbt("test", faulty, tmp_path, select=check)[check] == "fail"


# ----------------------------------------------------------------------------------------
# The check of the step: do the groups tell the customers apart?
# ----------------------------------------------------------------------------------------


def made_up_tables(shares: dict[str, float | None]) -> dict[str, list[dict]]:
    """A table customer_groups that holds only what the check reads. The shares are made up."""
    return {
        "customer_groups": [
            {
                "group_order": order,
                "customer_group": name,
                "share_who_bought_afterwards": shares.get(name),
            }
            for order, name in enumerate(GROUPS, start=1)
            if name in shares
        ]
    }


FALLING = {FREQUENT: 0.9, REGULAR: 0.6, OCCASIONAL: 0.3, SLIPPING_AWAY: 0.1, GONE: 0.05}


def test_the_check_holds_when_the_share_falls_from_group_to_group():
    # New and Back have no place in the order, so their shares can be anything.
    found = the_check(made_up_tables(FALLING | {NEW: 0.95, BACK: 0.01, NO_PURCHASE_YET: 0.5}))
    assert found.holds and found.first_break is None
    assert found.verdict == THE_GROUPS_TELL_APART
    assert found.shares == tuple(FALLING.items())


@pytest.mark.parametrize(
    ("change", "first_break"),
    [
        # Two neighbours are level: "lower" means lower.
        ({REGULAR: 0.9}, (FREQUENT, REGULAR)),
        # One group is above the one before it.
        ({SLIPPING_AWAY: 0.4}, (OCCASIONAL, SLIPPING_AWAY)),
        ({GONE: 0.2}, (SLIPPING_AWAY, GONE)),
        # A share that the table does not show cannot be in order.
        ({OCCASIONAL: None}, (REGULAR, OCCASIONAL)),
        ({FREQUENT: None}, (FREQUENT, REGULAR)),
    ],
)
def test_the_check_does_not_hold_when_one_step_is_out_of_order(change, first_break):
    found = the_check(made_up_tables(FALLING | change))
    assert not found.holds
    assert found.first_break == first_break
    assert found.verdict == THE_GROUPS_DO_NOT_TELL_APART


def test_the_check_does_not_hold_when_a_group_is_missing_from_the_table():
    shares = {name: share for name, share in FALLING.items() if name != GONE}
    found = the_check(made_up_tables(shares))
    assert not found.holds
    assert found.first_break == (SLIPPING_AWAY, GONE)
    assert dict(found.shares)[GONE] is None


def test_the_check_reads_the_table_of_the_made_up_world(world, bench):
    """On the made-up world the check gives the answer that its shares give, whatever it is."""
    tables = {"customer_groups": built_table(bench, "customer_groups", "group_order")}
    found = the_check(tables)
    shares = [share for _, share in found.shares]
    in_order = all(
        before is not None and after is not None and after < before
        for before, after in zip(shares, shares[1:], strict=False)
    )
    assert found.holds == in_order
    assert [name for name, _ in found.shares] == list(ORDER_OF_THE_CHECK)
    assert customer_groups.group_rows(tables)[FREQUENT]["group_order"] == 1
