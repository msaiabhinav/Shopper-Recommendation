"""The target and the features of stage 2, tested on made-up rows.

Stage 2 predicts whether a customer buys in the next week. dbt builds two views for it:
features_customer_week says what is known about a customer on the first day of a week, the
cut-off date, and labels_customer_week says whether the customer bought in that week. Two small
result tables count what is in them.

Every customer, product and purchase in this file is made up. They feed no result, no chart and
no example of the project. They are here to answer three questions before anything is sent to
BigQuery:

1. Do the two views and the two result tables hold what their SQL files promise? Every figure
   is worked out a second time in plain Python, day by day and straight from the raw rows, and
   the two calculations are compared.
2. Does a feature ever use a purchase from its cut-off date or later? The purchases from a
   cut-off date on are removed, and no feature up to that week may change.
3. Would these tests notice if one did? A copy of the view is made to look ahead on purpose,
   and the tests have to fail on it.

The made-up world is the one of tests/test_result_tables.py, where customers buy by chance,
and a few more customers who buy on days that sit on each side of every limit.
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
from test_result_tables import (
    PRICES,
    PRODUCTS,
    Purchase,
    assert_same,
    built_table,
    by,
    calendar,
    in_billionths,
    made_up_world,
)

DAY_AFTER_THE_DATA = LAST_DAY + timedelta(days=1)
# The last weeks of the data are the live weeks. The number is a setting in dbt_project.yml.
LIVE_WEEKS = yaml.safe_load((DBT_PROJECT / "dbt_project.yml").read_text(encoding="utf-8"))["vars"][
    "live_weeks"
]
# A feature looks back this many days from its cut-off date: 52 weeks.
LOOKS_BACK = 364
# The three stretches of time, in weeks, for which purchases are counted.
STRETCHES = (4, 13, 52)

# ----------------------------------------------------------------------------------------
# The made-up world
# ----------------------------------------------------------------------------------------

# One week that is predicted. The customers below buy on days that are counted from it. It is
# a Wednesday in year 2 and one of the weeks to learn from.
THE_WEEK = date(2020, 1, 8)
# Customers who buy exactly once, this many days before THE_WEEK. The numbers sit on both
# sides of every limit: of the groups of "days since the last purchase" (7, 14, 28, 56, 91,
# 182), of the stretches of 4, 13 and 52 weeks (28, 91, 364), and of the four weeks a year
# ago, which begin 337 days before.
DAYS_BEFORE = [1, 7, 8, 14, 15, 28, 29, 56, 57, 91, 92, 182, 183, 336, 337, 343, 344, 364, 365]
# Customers who buy once in each of the last so many weeks before THE_WEEK. The numbers sit
# on both sides of every limit of the groups of "weeks with a purchase".
WEEKS_IN_A_ROW = [1, 2, 3, 4, 5, 8, 9, 13, 14, 26, 27]
# Customers who buy in so many of the four weeks that began a year before THE_WEEK.
WEEKS_A_YEAR_AGO = [1, 2, 3, 4]
# Customers who bought ten days before THE_WEEK and buy again so many days after its first
# day. 0 and 6 are the first and the last day of the week. 7 is the first day of the next.
DAYS_INTO_THE_WEEK = [0, 6, 7]


def made_up_rows() -> tuple[list[tuple], list[tuple], list[tuple], dict[str, list[int]]]:
    """The raw rows, and the numbers of the customers who were added for the limits."""
    customers, products, purchases, _ = made_up_world()
    article = PRODUCTS[0][0]  # on sale from the first day of the data
    added: dict[str, list[int]] = {}

    def new_customer(kind: str, shopping_days: list[date]) -> None:
        number = len(customers) + 1
        added.setdefault(kind, []).append(number)
        customers.append(
            (made_up_id(number), None, None, "ACTIVE", "NONE", "30", made_up_id(number % 9 + 1))
        )
        for place, day in enumerate(shopping_days):
            assert FIRST_DAY <= day <= LAST_DAY
            purchases.append(
                (
                    day.isoformat(),
                    made_up_id(number),
                    article,
                    PRICES[(number + place) % len(PRICES)],
                    "2" if (number + place) % 2 else "1",
                )
            )

    for days in DAYS_BEFORE:
        new_customer("days_before", [THE_WEEK - timedelta(days=days)])
    for weeks in WEEKS_IN_A_ROW:
        # The Saturday of each of the last weeks before THE_WEEK.
        new_customer(
            "weeks_in_a_row",
            [THE_WEEK - timedelta(weeks=week) + timedelta(days=3) for week in range(1, weeks + 1)],
        )
    for weeks in WEEKS_A_YEAR_AGO:
        # The Friday of the week that began 52 weeks before THE_WEEK, of the week after it,
        # and so on.
        new_customer(
            "weeks_a_year_ago",
            [THE_WEEK - timedelta(weeks=52 - n) + timedelta(days=2) for n in range(weeks)],
        )
    for days in DAYS_INTO_THE_WEEK:
        new_customer(
            "days_into_the_week",
            [THE_WEEK - timedelta(days=10), THE_WEEK + timedelta(days=days)],
        )
    # Somebody whose very first purchase is on the first day of THE_WEEK. Nothing is known
    # about them before it, so they are a buyer of the week who has no score.
    new_customer("new_in_the_week", [THE_WEEK])
    return customers, products, purchases, added


@pytest.fixture(scope="module")
def world(tmp_path_factory):
    """The test bench after "dbt build" on the made-up world, and the raw rows themselves."""
    customers, products, purchases, added = made_up_rows()
    work = tmp_path_factory.mktemp("target")
    database = work / "bench.duckdb"
    fill_raw_tables(database, customers, products, purchases)
    # The features and the labels come before any model. What needs the scores of step 2.2
    # is left out here and is tested in tests/test_propensity_job.py.
    statuses = run_dbt("build", database, work, exclude=NEEDS_THE_SCORES)
    return database, statuses, [Purchase(row) for row in purchases], added, work


@pytest.fixture
def bench(world):
    with duckdb.connect(str(world[0]), read_only=True) as connection:
        yield connection


@pytest.fixture(scope="module")
def purchases(world) -> list[Purchase]:
    return world[2]


# ----------------------------------------------------------------------------------------
# The second calculation. It reads the raw rows, never a table that dbt built, and it counts
# in days where the SQL counts in weeks.
# ----------------------------------------------------------------------------------------


def weeks_that_are_predicted() -> list[date]:
    """The 52 weeks of year 2, by their first day."""
    return [DAY_AFTER_THE_DATA - timedelta(weeks=n) for n in range(52, 0, -1)]


def is_live(week: date) -> bool:
    return (DAY_AFTER_THE_DATA - week).days // 7 <= LIVE_WEEKS


def weeks_before(days_before: int) -> int:
    """1 for a purchase 1 to 7 days before the cut-off date, 2 for 8 to 14 days, and so on."""
    return (days_before + 6) // 7


def expected_features(purchases: list[Purchase], weeks: list[date] | None = None) -> list[dict]:
    """The features of every scored customer of every week, worked out in plain Python.

    Without "weeks" these are the 52 weeks of year 2, the weeks of features_customer_week.
    Step 5.1 asks for one more week, the week after the data ends, whose features are in a
    view of their own (tests/test_final_list.py).
    """
    expected = []
    for customer, bought in by(purchases, lambda p: p.customer).items():
        for week in weeks or weeks_that_are_predicted():
            # Every purchase from 364 days before the cut-off date up to the day before it,
            # with the number of days it lies before the cut-off date.
            before = [
                ((week - p.day).days, p) for p in bought if 1 <= (week - p.day).days <= LOOKS_BACK
            ]
            if not before:
                continue
            row = {
                "customer_key": customer,
                "week_start": week,
                "days_since_last_purchase": min(days for days, _ in before),
                "weeks_since_first_purchase": weeks_before(max(days for days, _ in before)),
            }
            for stretch in STRETCHES:
                inside = [(days, p) for days, p in before if days <= 7 * stretch]
                row[f"weeks_with_purchase_last_{stretch}"] = len(
                    {weeks_before(days) for days, _ in inside}
                )
                row[f"shopping_days_last_{stretch}"] = len({days for days, _ in inside})
                row[f"pieces_last_{stretch}"] = len(inside)
                row[f"spend_in_billionths_last_{stretch}"] = sum(
                    in_billionths(p.price) for _, p in inside
                )
            row["pieces_channel_2_last_52"] = sum(1 for _, p in before if p.channel == 2)
            # The four weeks that began a year before the week: 337 to 364 days before it.
            row["weeks_with_purchase_a_year_ago"] = len(
                {weeks_before(days) for days, _ in before if days >= 337}
            )
            row.update(features_of_step_2_2(before))
            expected.append(row)
    return expected


def features_of_step_2_2(before: list[tuple[int, Purchase]]) -> dict:
    """The 14 features that step 2.2 added, from the same purchases and in the same order.

    before holds every purchase of the 364 days before the cut-off date, each with the number
    of days it lies before that date.
    """
    row = {}
    inside = [(days, p) for days, p in before if days <= 7 * 26]
    row["weeks_with_purchase_last_26"] = len({weeks_before(days) for days, _ in inside})
    row["shopping_days_last_26"] = len({days for days, _ in inside})
    row["pieces_last_26"] = len(inside)
    row["spend_in_billionths_last_26"] = sum(in_billionths(p.price) for _, p in inside)
    for stretch in (4, 13):
        row[f"pieces_channel_2_last_{stretch}"] = sum(
            1 for days, p in before if days <= 7 * stretch and p.channel == 2
        )
    for channel in (1, 2):
        row[f"weeks_with_channel_{channel}_last_52"] = len(
            {weeks_before(days) for days, p in before if p.channel == channel}
        )
    row["different_articles_by_week_last_52"] = len(
        {(weeks_before(days), p.article) for days, p in before}
    )
    by_week = by(before, lambda pair: weeks_before(pair[0]))
    row["most_pieces_in_a_week_last_52"] = max(len(pairs) for pairs in by_week.values())
    # The week with the lowest number is the last one in which the customer bought.
    last_week = [p for _, p in by_week[min(by_week)]]
    row["pieces_in_last_purchase_week"] = len(last_week)
    row["spend_in_billionths_in_last_purchase_week"] = sum(
        in_billionths(p.price) for p in last_week
    )
    row["pieces_channel_2_in_last_purchase_week"] = sum(1 for p in last_week if p.channel == 2)
    # One binary digit for each week with a purchase: 1 for the week before the cut-off
    # date, 2 for the week before that, then 4, 8 and so on.
    row["purchase_weeks_as_bits"] = sum(2 ** (week - 1) for week in by_week)
    return row


def buyers_of(purchases: list[Purchase], week: date) -> set[int]:
    """The customers who bought on one of the seven days of the week."""
    return {p.customer for p in purchases if 0 <= (p.day - week).days <= 6}


def expected_labels(purchases: list[Purchase]) -> list[dict]:
    buyers = {week: buyers_of(purchases, week) for week in weeks_that_are_predicted()}
    return [
        {
            "customer_key": row["customer_key"],
            "week_start": row["week_start"],
            "bought": row["customer_key"] in buyers[row["week_start"]],
        }
        for row in expected_features(purchases)
    ]


def expected_target_weekly(purchases: list[Purchase]) -> list[dict]:
    labels = by(expected_labels(purchases), lambda row: row["week_start"])
    expected = []
    for week in weeks_that_are_predicted():
        scored = len(labels[week])
        who_bought = sum(1 for row in labels[week] if row["bought"])
        buying = len(buyers_of(purchases, week))
        happened = {
            "scored_customers_who_bought": who_bought,
            "share_of_scored_who_bought": who_bought / scored,
            "buying_customers": buying,
            "buying_customers_not_scored": buying - who_bought,
            "share_of_buyers_scored": who_bought / buying,
        }
        if is_live(week):
            happened = dict.fromkeys(happened)
        expected.append(
            {
                "week_start": week,
                "last_day": week + timedelta(days=6),
                "is_live_week": is_live(week),
                "scored_customers": scored,
                "scored_customers_who_bought": happened["scored_customers_who_bought"],
                "share_of_scored_who_bought": happened["share_of_scored_who_bought"],
                "buying_customers": happened["buying_customers"],
                "buying_customers_not_scored": happened["buying_customers_not_scored"],
                "share_of_buyers_scored": happened["share_of_buyers_scored"],
            }
        )
    return expected


def group_of(value: int, limits: list[int]) -> int:
    """The place of the first limit that the value does not go beyond, counted from 1."""
    return next(place for place, limit in enumerate(limits, start=1) if value <= limit)


# For each of the three features: its name, the column, the highest value of each group, and
# the name of each group.
BANDS = [
    (
        "Days since the last purchase",
        "days_since_last_purchase",
        [7, 14, 28, 56, 91, 182, 364],
        [
            "1 to 7 days",
            "8 to 14 days",
            "15 to 28 days",
            "29 to 56 days",
            "57 to 91 days",
            "92 to 182 days",
            "183 to 364 days",
        ],
    ),
    (
        "Weeks with a purchase in the last 52 weeks",
        "weeks_with_purchase_last_52",
        [1, 2, 4, 8, 13, 26, 52],
        [
            "1 week",
            "2 weeks",
            "3 to 4 weeks",
            "5 to 8 weeks",
            "9 to 13 weeks",
            "14 to 26 weeks",
            "27 to 52 weeks",
        ],
    ),
    (
        "Weeks with a purchase a year ago",
        "weeks_with_purchase_a_year_ago",
        [0, 1, 2, 3, 4],
        [
            "None of the 4 weeks",
            "1 of the 4 weeks",
            "2 of the 4 weeks",
            "3 of the 4 weeks",
            "All 4 weeks",
        ],
    ),
]


def expected_target_by_feature_band(purchases: list[Purchase]) -> list[dict]:
    features = expected_features(purchases)
    labels = expected_labels(purchases)
    to_learn_from = [
        (row, label["bought"])
        for row, label in zip(features, labels, strict=True)
        if not is_live(row["week_start"])
    ]
    expected = []
    for feature_order, (feature_name, column, limits, names) in enumerate(BANDS, start=1):
        groups: dict[int, list[bool]] = {}
        for row, bought in to_learn_from:
            groups.setdefault(group_of(row[column], limits), []).append(bought)
        for band_order, answers in sorted(groups.items()):
            expected.append(
                {
                    "feature_order": feature_order,
                    "feature_name": feature_name,
                    "band_order": band_order,
                    "band_name": names[band_order - 1],
                    "customer_weeks": len(answers),
                    "customer_weeks_that_bought": sum(answers),
                    "share_that_bought": sum(answers) / len(answers),
                }
            )
    return expected


# ----------------------------------------------------------------------------------------
# The comparison
# ----------------------------------------------------------------------------------------

FEATURES = "select * from marts.features_customer_week order by customer_key, week_start"
LABELS = "select * from marts.labels_customer_week order by customer_key, week_start"


def rows_of(bench, query: str) -> list[dict]:
    answer = bench.execute(query)
    names = [column[0] for column in answer.description]
    return [dict(zip(names, row, strict=True)) for row in answer.fetchall()]


def test_everything_builds_and_every_check_passes(world):
    statuses = world[1]
    assert {name for name, status in statuses.items() if status not in ("success", "pass")} == set()
    for table in ("features_customer_week", "labels_customer_week", "target_weekly"):
        assert statuses[table] == "success"
    for check in (
        "features_use_only_purchases_from_before_the_cut_off",
        "feature_figures_fit_together",
        "labels_say_who_bought_in_the_week",
        "target_weekly_adds_up",
    ):
        assert statuses[check] == "pass"


def test_the_weeks_that_are_predicted_are_year_2_and_the_last_12_are_live(bench):
    weeks = weeks_that_are_predicted()
    assert len(weeks) == 52
    assert (weeks[0], weeks[-1]) == (date(2019, 9, 25), date(2020, 9, 16))
    assert {calendar(week)["data_year"] for week in weeks} == {2}
    assert weeks[0] - timedelta(days=LOOKS_BACK) == date(2018, 9, 26), "the first week of year 1"
    # The design: the last 12 weeks of the data are the live weeks, 1 Jul to 22 Sep 2020.
    assert LIVE_WEEKS == 12
    live = [week for week in weeks if is_live(week)]
    assert (live[0], live[-1] + timedelta(days=6)) == (date(2020, 7, 1), LAST_DAY)
    assert THE_WEEK in weeks and not is_live(THE_WEEK)

    found = bench.execute(
        "select week_start, is_live_week from reporting.target_weekly order by 1"
    ).fetchall()
    assert found == [(week, is_live(week)) for week in weeks]
    in_the_features = bench.execute(
        "select distinct week_start from marts.features_customer_week order by 1"
    ).fetchall()
    assert [week for (week,) in in_the_features] == weeks


def test_the_two_tables_are_views_and_every_feature_is_a_whole_number(bench):
    kinds = dict(
        bench.execute(
            "select table_name, table_type from information_schema.tables "
            "where table_schema = 'marts'"
        ).fetchall()
    )
    assert kinds["features_customer_week"] == kinds["labels_customer_week"] == "VIEW"
    assert kinds["fct_customer_week"] == "BASE TABLE"
    columns = bench.execute(
        "select column_name, data_type from information_schema.columns "
        "where table_schema = 'marts' and table_name = 'features_customer_week' "
        "order by ordinal_position"
    ).fetchall()
    assert [name for name, _ in columns[:2]] == ["customer_key", "week_start"]
    features = columns[2:]
    # 16 from step 2.1 and 14 that step 2.2 added.
    assert len(features) == 16 + 14
    # A sum of decimal numbers changes in its last digits from build to build. A model cuts
    # customers by their features, so every feature has to be a whole number.
    assert {kind for _, kind in features} <= {"BIGINT", "HUGEINT"}
    assert not any(name == "spend" or name.startswith("spend_last") for name, _ in features)


def test_the_made_up_world_sits_on_both_sides_of_every_limit(world, bench, purchases):
    added = world[3]

    def of_the_week(kind: str, column: str) -> list:
        """The feature of the added customers of one kind in THE_WEEK, in their order."""
        found = dict(
            bench.execute(
                f"select customer_key, {column} from marts.features_customer_week "
                "where week_start = ?",
                [THE_WEEK],
            ).fetchall()
        )
        return [found.get(customer) for customer in added[kind]]

    # One purchase, so many days before the week. 365 days before is too long ago for a row.
    assert of_the_week("days_before", "days_since_last_purchase") == [*DAYS_BEFORE[:-1], None]
    assert DAYS_BEFORE[-1] == LOOKS_BACK + 1
    # 28 days before is inside the last 4 weeks, and 29 days is not. The same at 91 and 92.
    last_4 = dict(zip(DAYS_BEFORE, of_the_week("days_before", "pieces_last_4"), strict=True))
    last_13 = dict(zip(DAYS_BEFORE, of_the_week("days_before", "pieces_last_13"), strict=True))
    assert (last_4[28], last_4[29], last_13[91], last_13[92]) == (1, 0, 1, 0)
    # 337 days before is inside the four weeks a year ago, and 336 days is not.
    a_year_ago = dict(
        zip(
            DAYS_BEFORE,
            of_the_week("days_before", "weeks_with_purchase_a_year_ago"),
            strict=True,
        )
    )
    assert (a_year_ago[336], a_year_ago[337], a_year_ago[364]) == (0, 1, 1)
    # 182 days before is inside the last 26 weeks, and 183 days is not.
    last_26 = dict(zip(DAYS_BEFORE, of_the_week("days_before", "pieces_last_26"), strict=True))
    assert (last_26[182], last_26[183]) == (1, 0)
    # One purchase so many days before the week sets one binary digit: the digit of its week.
    bits = dict(zip(DAYS_BEFORE, of_the_week("days_before", "purchase_weeks_as_bits"), strict=True))
    assert (bits[1], bits[7], bits[8], bits[14], bits[15]) == (1, 1, 2, 2, 4)
    assert (bits[357 + 7], bits[337]) == (2**51, 2**48)
    # So many weeks in a row before the week set that many digits from the lowest up.
    assert of_the_week("weeks_in_a_row", "purchase_weeks_as_bits") == [
        2**weeks - 1 for weeks in WEEKS_IN_A_ROW
    ]

    assert of_the_week("weeks_in_a_row", "weeks_with_purchase_last_52") == WEEKS_IN_A_ROW
    assert of_the_week("weeks_a_year_ago", "weeks_with_purchase_a_year_ago") == WEEKS_A_YEAR_AGO

    # A purchase on the first or the last day of the week is "bought". One on the day after
    # the week is not.
    labels = dict(
        bench.execute(
            "select customer_key, bought from marts.labels_customer_week where week_start = ?",
            [THE_WEEK],
        ).fetchall()
    )
    assert [labels[customer] for customer in added["days_into_the_week"]] == [True, True, False]
    # Somebody who buys for the first time in the week has no row, and is counted as a buyer
    # without a score.
    (new,) = added["new_in_the_week"]
    assert new not in labels and new in buyers_of(purchases, THE_WEEK)
    not_scored = bench.execute(
        "select buying_customers_not_scored from reporting.target_weekly where week_start = ?",
        [THE_WEEK],
    ).fetchone()[0]
    assert not_scored >= 1

    # Every group of the three features holds somebody.
    groups = bench.execute(
        "select feature_order, count(*) from reporting.target_by_feature_band group by 1 order by 1"
    ).fetchall()
    assert groups == [(1, 7), (2, 7), (3, 5)]
    # Some customers of the world never buy at all, so they never have a row.
    customers = bench.execute("select count(*) from marts.dim_customers").fetchone()[0]
    assert len({p.customer for p in purchases}) < customers


def test_the_features_equal_the_second_calculation(bench, purchases):
    expected = expected_features(purchases)
    assert len(expected) > 5000, "the made-up world fills many customer-weeks"
    assert_same(rows_of(bench, FEATURES), expected)


def test_the_labels_equal_the_second_calculation(bench, purchases):
    expected = expected_labels(purchases)
    answers = {row["bought"] for row in expected}
    assert answers == {True, False}
    assert_same(rows_of(bench, LABELS), expected)


def test_target_weekly_equals_the_second_calculation(bench, purchases):
    found = built_table(bench, "target_weekly", "week_start")
    assert_same(found, expected_target_weekly(purchases))


def test_target_by_feature_band_equals_the_second_calculation(bench, purchases):
    assert_same(
        built_table(bench, "target_by_feature_band", "feature_order, band_order"),
        expected_target_by_feature_band(purchases),
    )


# ----------------------------------------------------------------------------------------
# The cut-off date
# ----------------------------------------------------------------------------------------


def without_the_purchases_from(database: Path, cut_off: date, copy: Path) -> Path:
    """A copy of the test bench in which nothing was bought from the cut-off date on."""
    shutil.copy(database, copy)
    with duckdb.connect(str(copy)) as bench:
        bench.execute("delete from marts.fct_purchases where purchase_date >= ?", [cut_off])
        bench.execute("delete from marts.fct_customer_week where week_start >= ?", [cut_off])
    return copy


def features_and_labels(database: Path) -> tuple[list[dict], list[dict]]:
    with duckdb.connect(str(database), read_only=True) as bench:
        return rows_of(bench, FEATURES), rows_of(bench, LABELS)


def up_to(rows: list[dict], week: date) -> list[dict]:
    return [row for row in rows if row["week_start"] <= week]


CUT_OFFS = [date(2019, 9, 25), THE_WEEK, date(2020, 7, 1), date(2020, 9, 16)]


@pytest.mark.parametrize("cut_off", CUT_OFFS)
def test_no_feature_changes_when_later_purchases_are_removed(world, tmp_path, cut_off):
    """The test that the design asks for, on every column of the features at once.

    The features and the labels are views, so they are worked out anew from the tables they
    read. Remove every purchase from a cut-off date on, and the features of that week and of
    every week before it must be exactly as they were. If a feature had used a purchase from
    the cut-off date or later, it would now be another number.
    """
    database = world[0]
    features, labels = features_and_labels(database)
    cut = without_the_purchases_from(database, cut_off, tmp_path / "cut.duckdb")
    features_after, labels_after = features_and_labels(cut)

    assert up_to(features, cut_off), "the made-up world has rows up to this week"
    assert up_to(features_after, cut_off) == up_to(features, cut_off)

    # The labels are the other way round. They say what happened from the cut-off date on,
    # so with those purchases gone nobody "bought" in that week any more.
    this_week = [row for row in labels if row["week_start"] == cut_off]
    this_week_after = [row for row in labels_after if row["week_start"] == cut_off]
    assert any(row["bought"] for row in this_week)
    assert [row["bought"] for row in this_week_after] == [False] * len(this_week)
    earlier = cut_off - timedelta(days=7)
    assert up_to(labels_after, earlier) == up_to(labels, earlier)

    # And the removal is seen where it should be: the features of the weeks after the
    # cut-off date did use those purchases, so they are different now.
    if cut_off < weeks_that_are_predicted()[-1]:
        assert features_after != features


# Two ways in which the SQL of the features could look ahead. Each is one changed line.
LOOKS_AHEAD = {
    # The week that is predicted is counted among the weeks before it.
    "the week itself": (
        "on bought.week_start < weeks.week_start",
        "on bought.week_start <= weeks.week_start",
    ),
    # Every week of the data is counted, also all the later ones.
    "every later week": (
        "on bought.week_start < weeks.week_start",
        "on bought.week_start < weeks.week_start + 7000",
    ),
}


@pytest.mark.parametrize("how", LOOKS_AHEAD)
def test_a_feature_that_looks_ahead_is_noticed(world, tmp_path, how):
    """Change the SQL of the features so that it looks ahead, and both guards have to fail."""
    database, work = world[0], world[4]
    # The query of the view as dbt sent it to the test bench.
    query = (work / "target/compiled/retail/models/marts/features_customer_week.sql").read_text(
        encoding="utf-8"
    )
    right, wrong = LOOKS_AHEAD[how]
    assert query.count(right) == 1
    # The query names the database by the name of its file, so the copy keeps that name.
    faulty = tmp_path / "faulty" / database.name
    faulty.parent.mkdir()
    shutil.copy(database, faulty)
    with duckdb.connect(str(faulty)) as bench:
        bench.execute(
            "create or replace view marts.features_customer_week as " + query.replace(right, wrong)
        )

    # The test on made-up rows: with the later purchases removed, a feature changes.
    features, _ = features_and_labels(faulty)
    cut = without_the_purchases_from(faulty, THE_WEEK, tmp_path / "cut.duckdb")
    features_after, _ = features_and_labels(cut)
    assert up_to(features_after, THE_WEEK) != up_to(features, THE_WEEK)

    # The check in dbt, which also runs on the real data at every build.
    check = "features_use_only_purchases_from_before_the_cut_off"
    assert run_dbt("test", faulty, tmp_path, select=check)[check] == "fail"
