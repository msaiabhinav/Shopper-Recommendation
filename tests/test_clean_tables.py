"""The clean tables, built on the local test bench from a few made-up rows.

Every customer, product and purchase in this file is made up. The rows only have the form of
the real files: the same columns, every value as text, ids of the same length. They feed no
result, no chart and no example of the project. They are here to answer two questions before
anything is sent to BigQuery:

1. Does dbt build the clean tables, and do they hold what the SQL files promise?
2. Does each check really fail when the thing it guards against happens?
3. Do the two pictures on docs/erd.md show the tables as dbt builds them?

The build includes the job of step 2.2, which compares the models and scores the customers.
On these few rows it has next to nothing to learn from. This file only makes sure that the
job and the SQL fit together, and that each check on its tables fails when it should.
tests/test_propensity_job.py tests the job itself on more made-up rows. The same goes for
the replay of step 2.3 (tests/test_replay_job.py) and for the what-to-show job of step 4.2,
which makes a ranked list of products for each buyer (tests/test_ranked_lists.py).

tests/local_bench.py holds the test bench itself: how the raw tables are filled and how dbt is run.
tests/test_result_tables.py tests the answers to the business questions on more made-up rows.
tests/test_target_and_features.py does the same for the features and the labels of stage 2.
"""

from __future__ import annotations

import json
import re
import shutil
from datetime import date
from pathlib import Path

import duckdb
import pytest
import yaml
from local_bench import (
    DBT_PROJECT,
    FIRST_DAY,
    LAST_DAY,
    ROOT,
    all_days,
    build_with_scores,
    fill_raw_tables,
    made_up_id,
    made_up_product,
    run_dbt,
    wednesday_on_or_before,
)

# customer_id, FN, Active, club_member_status, fashion_news_frequency, age, postal_code
MADE_UP_CUSTOMERS = [
    (made_up_id(1), "1.0", "1.0", "ACTIVE", "Regularly", "25", made_up_id(7)),
    (made_up_id(2), None, None, "PRE-CREATE", "NONE", None, made_up_id(7)),
    (made_up_id(3), None, None, None, "None", "99", made_up_id(5)),
    # Customers 4 and 5 never buy anything.
    (made_up_id(4), "1.0", None, "LEFT CLUB", "Monthly", "16", made_up_id(9)),
    (made_up_id(5), None, "1.0", "ACTIVE", None, "40", made_up_id(5)),
]


SHIRT_BLUE = "0100000001"
SHIRT_RED = "0100000002"
TROUSERS = "0200000001"
NEVER_BOUGHT = "0300000001"

MADE_UP_PRODUCTS = [
    made_up_product(SHIRT_BLUE, "Made-up shirt", "A shirt that does not exist."),
    made_up_product(SHIRT_RED, "Made-up shirt", "The same shirt in another colour."),
    made_up_product(TROUSERS, "Made-up trousers", None),
    made_up_product(NEVER_BOUGHT, "Made-up scarf", "Nobody buys it in these rows."),
]

HIGH_PRICE = "0.050830508474576264"
LOW_PRICE = "0.0000169491525423729"


def made_up_purchases() -> list[tuple]:
    """t_dat, customer_id, article_id, price, sales_channel_id."""
    one, two, three = made_up_id(1), made_up_id(2), made_up_id(3)
    # Customer 1 buys one blue shirt on every single day. So every day and every week of the
    # two years appears, and the weeks can be compared with a calendar.
    rows = [(day.isoformat(), one, SHIRT_BLUE, "0.01", "2") for day in all_days()]
    rows += [
        # Customer 2 buys three pairs of the same trousers on the last day: three equal rows.
        ("2020-09-22", two, TROUSERS, HIGH_PRICE, "1"),
        ("2020-09-22", two, TROUSERS, HIGH_PRICE, "1"),
        ("2020-09-22", two, TROUSERS, HIGH_PRICE, "1"),
        # And a red shirt on the Wednesday before. That is the same week.
        ("2020-09-16", two, SHIRT_RED, LOW_PRICE, "2"),
        # Customer 3 buys on a Tuesday, which is the last day of the week before ...
        ("2020-09-15", three, SHIRT_RED, HIGH_PRICE, "1"),
        # ... and on the two sides of the first change of week in the data.
        ("2018-09-25", three, SHIRT_BLUE, HIGH_PRICE, "2"),
        ("2018-09-26", three, SHIRT_BLUE, HIGH_PRICE, "2"),
    ]
    return rows


@pytest.fixture(scope="module")
def built(tmp_path_factory) -> tuple[Path, dict[str, str]]:
    """The test bench after the whole build: every table built and every check run, once.

    The build has nine parts, as on GitHub: dbt, then the job of step 2.2 that compares the
    models and gives the customers a score, then the replay of step 2.3 that scores the live
    weeks, then the what-to-show job of step 4.2 that makes the ranked lists, then the job
    of step 4.3 that makes the ranked lists of the live weeks, then the two jobs of step 5.1
    that put the customers of the final list in order and make their lists, then the job of
    step 3.2 that learns the yes or no rule on the made-up voucher test, then dbt again for
    what needs the tables of the seven jobs.
    """
    work = tmp_path_factory.mktemp("bench")
    database = work / "bench.duckdb"
    fill_raw_tables(database, MADE_UP_CUSTOMERS, MADE_UP_PRODUCTS, made_up_purchases())
    return database, build_with_scores(database, work)


@pytest.fixture
def bench(built):
    database, _ = built
    with duckdb.connect(str(database), read_only=True) as connection:
        yield connection


def test_everything_builds_and_every_check_passes(built):
    _, statuses = built
    assert {name for name, status in statuses.items() if status not in ("success", "pass")} == set()
    for table in ("dim_customers", "dim_articles", "fct_purchases", "fct_customer_week"):
        assert statuses[table] == "success"
    for table in ("kpi_weekly", "return_rates", "range_newness_weekly"):
        assert statuses[table] == "success"
    for table in ("markdown_depth", "markdown_same_day", "markdown_by_weeks_on_sale"):
        assert statuses[table] == "success"
    for table in ("features_customer_week", "labels_customer_week", "target_weekly"):
        assert statuses[table] == "success"
    for table in ("propensity_contest", "propensity_lift_weekly", "propensity_model"):
        assert statuses[table] == "success"
    for table in ("replay_weekly", "replay_model"):
        assert statuses[table] == "success"
    for table in ("dim_customer_groups", "customer_groups", "customer_groups_and_the_model"):
        assert statuses[table] == "success"
    for table in ("dim_customer_moves", "customer_moves", "customer_moves_by_earlier_group"):
        assert statuses[table] == "success"
    for table in ("fct_best_sellers", "fct_list_hits", "simple_lists", "simple_lists_by_place"):
        assert statuses[table] == "success"
    for table in ("ranked_lists", "ranked_lists_by_source", "ranked_lists_model"):
        assert statuses[table] == "success"
    for table in ("fct_judged_best_sellers", "judged_lists", "judged_lists_by_group"):
        assert statuses[table] == "success"
    for table in ("customer_examples", "customer_example_lists"):
        assert statuses[table] == "success"
    for table in ("stg_voucher_random", "stg_voucher_targeted"):
        assert statuses[table] == "success"
    for table in ("discount_readout", "discount_effect", "discount_balance"):
        assert statuses[table] == "success"
    for table in ("fct_discount_scores", "fct_discount_outcomes"):
        assert statuses[table] == "success"
    for table in ("discount_score_lines", "discount_score", "discount_score_weekly"):
        assert statuses[table] == "success"
    for table in ("discount_score_by_band", "discount_score_by_group", "discount_score_by_note"):
        assert statuses[table] == "success"
    for table in ("features_final_week", "fct_final_best_sellers", "fct_final_list"):
        assert statuses[table] == "success"
    for table in ("final_list", "final_list_products", "look_up_customers", "look_up_products"):
        assert statuses[table] == "success"
    for table in ("final_list_totals", "final_list_by_group", "final_list_by_note"):
        assert statuses[table] == "success"
    for table in ("final_list_by_knowledge", "final_list_by_source", "final_list_models"):
        assert statuses[table] == "success"
    # The yes or no rule of step 3.2, on the made-up voucher test.
    for table in ("stg_voucher_random_as_written", "dim_voucher_customers"):
        assert statuses[table] == "success"
    for table in ("voucher_model_inputs", "voucher_rule", "voucher_rule_check"):
        assert statuses[table] == "success"
    for table in ("voucher_rule_by_tenth", "voucher_rule_model", "voucher_same_facts"):
        assert statuses[table] == "success"
    assert statuses["voucher_effect_within_facts"] == "success"
    # The two tables of the tests of step 5.2 are loaded from files, and not built by a query.
    for table in ("project_tests", "project_tests_voucher"):
        assert statuses[table] == "success"
    # 123 checks are queries of their own, in dbt/tests: 14 on the clean tables, 12 on the
    # result tables of the business questions, 6 on those of the markdown check, 8 on the
    # features, the labels and the two result tables of step 2.1, 7 on the scores and the
    # comparison of the models of step 2.2, 4 on the replay of step 2.3, 6 on the customer
    # groups of step 2B.1, 4 on the moves between the groups of step 2B.2, 5 on the two
    # simple lists of products of step 4.1, 10 on the ranked list of step 4.2, 15 on the
    # judgement of step 4.3 with its example customers, 5 on the read-out of the voucher
    # test of step 3.1, 7 on the discount score of step 3.3, 13 on the final list of
    # step 5.1, 2 on the two tables of the tests of step 5.2, and 5 on the yes or no rule
    # of step 3.2.
    own_checks = {path.stem for path in (DBT_PROJECT / "tests").glob("*.sql")}
    assert len(own_checks) == 123
    assert own_checks <= set(statuses)


def test_no_purchase_is_lost_and_equal_rows_stay(bench):
    raw_rows = bench.execute("select count(*) from raw.transactions_train").fetchone()[0]
    assert raw_rows == len(all_days()) + 7
    assert bench.execute("select count(*) from marts.fct_purchases").fetchone()[0] == raw_rows
    three_equal_rows = bench.execute(
        "select count(*) from marts.fct_purchases where customer_key = 2 and article_id = 200000001"
    ).fetchone()[0]
    assert three_equal_rows == 3


def test_every_day_gets_the_wednesday_of_its_week(bench):
    found = dict(
        bench.execute(
            "select distinct purchase_date, week_start from marts.fct_purchases"
        ).fetchall()
    )
    assert found == {day: wednesday_on_or_before(day) for day in all_days()}
    # 104 full weeks, and the six days before them.
    assert len(set(found.values())) == 105
    assert found[LAST_DAY] == date(2020, 9, 16)
    assert found[FIRST_DAY] == date(2018, 9, 19)


def test_customers_get_short_keys_and_proper_types(bench):
    rows = bench.execute(
        "select customer_key, customer_id, fn_flag, active_flag, club_member_status, "
        "fashion_news_frequency, age, postal_code_key from marts.dim_customers order by 1"
    ).fetchall()
    assert rows == [
        (1, made_up_id(1), True, True, "ACTIVE", "REGULARLY", 25, 2),
        (2, made_up_id(2), False, False, "PRE-CREATE", "NONE", None, 2),
        (3, made_up_id(3), False, False, None, "NONE", 99, 1),
        (4, made_up_id(4), True, False, "LEFT CLUB", "MONTHLY", 16, 3),
        (5, made_up_id(5), False, True, "ACTIVE", None, 40, 1),
    ]


def test_products_get_numbers_for_ids_and_codes(bench):
    rows = bench.execute(
        "select article_id, product_code, prod_name, colour_group_code, detail_desc "
        "from marts.dim_articles order by 1"
    ).fetchall()
    assert rows == [
        (100000001, 100000, "Made-up shirt", 9, "A shirt that does not exist."),
        (100000002, 100000, "Made-up shirt", 9, "The same shirt in another colour."),
        (200000001, 200000, "Made-up trousers", 9, None),
        (300000001, 300000, "Made-up scarf", 9, "Nobody buys it in these rows."),
    ]


def test_customer_weeks_add_up_the_purchases_of_a_week(bench):
    rows = bench.execute(
        "select customer_key, week_start, pieces, shopping_days, different_articles, spend, "
        "pieces_channel_1, pieces_channel_2 from marts.fct_customer_week "
        "where customer_key in (2, 3) order by 1, 2"
    ).fetchall()
    high, low = float(HIGH_PRICE), float(LOW_PRICE)
    assert rows == [
        # Customer 2: three pairs of trousers on Tuesday and a shirt on the Wednesday before.
        (2, date(2020, 9, 16), 4, 2, 2, pytest.approx(3 * high + low), 3, 1),
        # Customer 3: the first, short week, the week after it, and one week in 2020.
        (3, date(2018, 9, 19), 1, 1, 1, pytest.approx(high), 0, 1),
        (3, date(2018, 9, 26), 1, 1, 1, pytest.approx(high), 0, 1),
        (3, date(2020, 9, 9), 1, 1, 1, pytest.approx(high), 1, 0),
    ]
    # The last day with a purchase, and the spend as a whole number of billionths of a price
    # unit. The high price is 50,830,508.47 billionths and the low one 16,949.15: each piece
    # is rounded before the pieces are added.
    exact = bench.execute(
        "select customer_key, week_start, last_purchase_date, spend_in_billionths "
        "from marts.fct_customer_week where customer_key in (2, 3) order by 1, 2"
    ).fetchall()
    assert exact == [
        (2, date(2020, 9, 16), date(2020, 9, 22), 3 * 50_830_508 + 16_949),
        (3, date(2018, 9, 19), date(2018, 9, 25), 50_830_508),
        (3, date(2018, 9, 26), date(2018, 9, 26), 50_830_508),
        (3, date(2020, 9, 9), date(2020, 9, 15), 50_830_508),
    ]
    # Customer 1 bought on every day: six days in the first week, seven in every other week.
    days_per_week = bench.execute(
        "select shopping_days, count(*) from marts.fct_customer_week "
        "where customer_key = 1 group by 1 order by 1"
    ).fetchall()
    assert days_per_week == [(6, 1), (7, 104)]
    # Customers 4 and 5 bought nothing, so they have no row.
    assert bench.execute(
        "select count(*) from marts.fct_customer_week where customer_key in (4, 5)"
    ).fetchone() == (0,)


def test_features_and_labels_of_three_customers(bench):
    """What stage 2 knows about a customer before a week, and whether they bought in it."""
    features = bench.execute(
        "select week_start, days_since_last_purchase, weeks_since_first_purchase, "
        "weeks_with_purchase_last_4, pieces_last_13, pieces_last_52, "
        "spend_in_billionths_last_52, pieces_channel_2_last_52, weeks_with_purchase_a_year_ago "
        "from marts.features_customer_week where customer_key = 3 order by 1"
    ).fetchall()
    assert features == [
        # The first week that is predicted starts on 25 Sep 2019. Customer 3 bought 364 days
        # before, on 26 Sep 2018: just inside the 52 weeks. The purchase of the day before
        # that is too old. So one piece counts, bought a year ago, through channel 2.
        (date(2019, 9, 25), 364, 52, 0, 0, 1, 50_830_508, 1, 1),
        # The last week starts on 16 Sep 2020. Customer 3 bought on the day before it.
        (date(2020, 9, 16), 1, 1, 1, 1, 1, 50_830_508, 0, 0),
    ]
    # In neither of those two weeks did customer 3 buy.
    assert bench.execute(
        "select bought from marts.labels_customer_week where customer_key = 3 order by week_start"
    ).fetchall() == [(False,), (False,)]

    # Customer 1 buys one piece on every day, at 0.01. So in every week that is predicted the
    # last purchase was the day before, and the customer buys again.
    always = bench.execute(
        "select count(*), min(days_since_last_purchase), max(days_since_last_purchase), "
        "min(weeks_with_purchase_last_52), min(shopping_days_last_13), "
        "min(spend_in_billionths_last_4), max(spend_in_billionths_last_4) "
        "from marts.features_customer_week where customer_key = 1"
    ).fetchone()
    assert always == (52, 1, 1, 52, 91, 280_000_000, 280_000_000)
    assert bench.execute(
        "select count(*) from marts.labels_customer_week where customer_key = 1 and bought"
    ).fetchone() == (52,)

    # Customer 2 buys for the first time in the last week of the data. Nothing is known
    # about them before it, so they have no row at all: no model could have found them.
    assert bench.execute(
        "select count(*) from marts.features_customer_week where customer_key in (2, 4, 5)"
    ).fetchone() == (0,)


# One fault for every check that is a query of its own, and for three kinds of the short
# checks. Each line breaks one rule in the finished tables or in the raw tables.
FAULTS = {
    "clean_purchases_equal_the_raw_purchases": (
        # One of the three equal rows disappears from the clean purchases.
        "delete from marts.fct_purchases where rowid = (select min(rowid) from "
        "marts.fct_purchases where customer_key = 2 and article_id = 200000001)"
    ),
    "customer_weeks_add_up_to_the_purchases": (
        "update marts.fct_customer_week set pieces = pieces + 1, pieces_channel_2 = "
        "pieces_channel_2 + 1 where customer_key = 3 and week_start = date '2018-09-26'"
    ),
    "customer_weeks_have_one_row_per_customer_and_week": (
        "insert into marts.fct_customer_week select * from marts.fct_customer_week "
        "where customer_key = 3 and week_start = date '2020-09-09'"
    ),
    "customer_week_figures_fit_together": (
        "update marts.fct_customer_week set shopping_days = 8 "
        "where customer_key = 3 and week_start = date '2018-09-19'"
    ),
    "weeks_run_from_wednesday_to_tuesday": (
        "update marts.fct_purchases set week_start = week_start + 1 "
        "where customer_key = 3 and purchase_date = date '2020-09-15'"
    ),
    "purchases_start_and_end_on_the_expected_days": (
        "delete from marts.fct_purchases where purchase_date = date '2018-09-20'"
    ),
    "prices_are_above_zero": (
        "update marts.fct_purchases set price = 0 "
        "where customer_key = 3 and purchase_date = date '2018-09-25'"
    ),
    "clean_customers_equal_the_raw_customers": (
        "update marts.dim_customers set fashion_news_frequency = 'MONTHLY' where customer_key = 2"
    ),
    "postal_code_keys_stand_for_one_postal_code_each": (
        "update marts.dim_customers set postal_code_key = 3 where customer_key = 1"
    ),
    "ages_are_between_16_and_99": (
        "update marts.dim_customers set age = 15 where customer_key = 4"
    ),
    "clean_products_equal_the_raw_products": (
        # Two columns are swapped, as could happen when the table is written by hand.
        "update marts.dim_articles set department_no = section_no, section_no = department_no"
    ),
    "product_codes_are_the_start_of_the_product_ids": (
        "update marts.dim_articles set product_code = 100001 where article_id = 100000002"
    ),
    "only_the_description_of_a_product_may_be_missing": (
        "update marts.dim_articles set prod_name = null where article_id = 300000001"
    ),
    "raw_article_ids_have_ten_digits": (
        "update raw.articles set article_id = '300000001' where article_id = '0300000001'"
    ),
    # The checks on the result tables. Each fault changes one figure in a finished result
    # table, so that it no longer adds up to the tables it was built from.
    "weekly_figures_equal_the_purchases": (
        "update reporting.kpi_weekly set pieces = pieces + 1 where week_start = date '2019-01-02'"
    ),
    "year_on_year_adds_up_to_the_weeks": (
        "update reporting.sales_year_on_year set pieces_year_2 = pieces_year_2 + 1 "
        "where period_order = 3"
    ),
    "channel_use_covers_every_buying_customer": (
        "update reporting.customers_by_channel_use set customers = customers + 1 "
        "where channel_use_order = 2"
    ),
    "return_rates_fit_together": (
        # Fewer customers would be back within a year than within half a year.
        "update reporting.return_rates set came_back = came_back - 1 where within_weeks = 52"
    ),
    "spend_percentiles_cover_every_buying_customer": (
        "update reporting.spend_by_customer_percentile set customers = customers + 1 "
        "where percentile = 1"
    ),
    "customers_across_years_add_up": (
        "update reporting.customers_across_years set customers = customers + 1 "
        "where group_order = 1"
    ),
    "age_groups_cover_every_customer": (
        "delete from reporting.customers_by_age_group where age_group_order = 9"
    ),
    "baskets_add_up_to_the_customer_weeks": (
        "update reporting.baskets_by_channel_and_size set shopping_days = shopping_days + 1 "
        "where channel_use_order = 1 and basket_size_order = 3"
    ),
    "basket_tables_agree": (
        "update reporting.baskets_by_size set pieces = pieces + 1 where basket_size_order = 1"
    ),
    "product_groups_add_up_to_the_purchases": (
        "update reporting.sales_by_index_and_product_group set products_sold = products_sold + 1"
    ),
    "product_group_tables_agree": ("update reporting.sales_by_product_group set spend = spend * 2"),
    "range_newness_fits_together": (
        "delete from reporting.range_newness_weekly where week_start = date '2020-01-01'"
    ),
    # The checks on the tables of the markdown check.
    "markdown_tables_cover_every_piece": (
        # One piece too many in one of the six tables that sort every piece into groups.
        "update reporting.markdown_by_channel set pieces = pieces + 1 where sales_channel = 1"
    ),
    "markdown_weekly_equals_the_weeks": (
        "delete from reporting.markdown_weekly where week_start = date '2019-06-05'"
    ),
    "markdown_tables_agree_on_the_reduced_pieces": (
        # The table by size of the product day finds one reduced piece more than the others.
        "update reporting.markdown_same_day set reduced_pieces = reduced_pieces + 1 "
        "where day_size_order = 2"
    ),
    "markdown_methods_fit_together": (
        # Reduced against the top tenth, yet not against the highest price: that cannot be.
        "update reporting.markdown_methods set reduced_by_highest_price = false "
        "where reduced_by_top_tenth"
    ),
    "markdown_same_day_figures_fit_together": (
        # On a product day with one piece, that piece is the price of the day.
        "update reporting.markdown_same_day set pieces_at_day_price = pieces_at_day_price - 1 "
        "where day_size_order = 1"
    ),
    "markdown_weeks_on_sale_fit_together": (
        # More products in their second week on sale than were ever first sold.
        "update reporting.markdown_by_weeks_on_sale set products = products + 2 "
        "where weeks_on_sale = 1"
    ),
    # The checks on the features and the labels of stage 2. The two are views. Before the
    # faults are made, the test turns them into tables that hold the same rows.
    "features_have_one_row_per_customer_and_week": (
        "insert into marts.features_customer_week select * from marts.features_customer_week "
        "where customer_key = 3 and week_start = date '2019-09-25'"
    ),
    "labels_have_one_row_per_customer_and_week": (
        "insert into marts.labels_customer_week select * from marts.labels_customer_week "
        "where customer_key = 3 and week_start = date '2020-09-16'"
    ),
    "features_and_labels_have_the_same_rows": (
        "delete from marts.labels_customer_week "
        "where customer_key = 1 and week_start = date '2019-10-02'"
    ),
    "feature_figures_fit_together": (
        # More pieces in the last 4 weeks than in the last 13, which hold those 4.
        "update marts.features_customer_week set pieces_last_4 = pieces_last_13 + 1 "
        "where customer_key = 1 and week_start = date '2019-10-09'"
    ),
    "features_use_only_purchases_from_before_the_cut_off": (
        # The seven pieces that customer 1 bought in the week itself are counted as well.
        "update marts.features_customer_week set pieces_last_52 = pieces_last_52 + 7 "
        "where customer_key = 1 and week_start = date '2019-10-16'"
    ),
    "labels_say_who_bought_in_the_week": (
        "update marts.labels_customer_week set bought = false "
        "where customer_key = 1 and week_start = date '2019-10-23'"
    ),
    "target_weekly_adds_up": (
        # A live week must not say how many of its customers bought.
        "update reporting.target_weekly set scored_customers_who_bought = 1 "
        "where week_start = date '2020-07-01'"
    ),
    "target_bands_cover_every_scored_customer_week": (
        "update reporting.target_by_feature_band set customer_weeks = customer_weeks + 1 "
        "where feature_order = 2 and band_order = 7"
    ),
    # The checks on what the job of step 2.2 wrote, and on the result tables built from it.
    # In this small world customer 1 is the only scored customer of every judging week.
    "every_scored_customer_of_a_judging_week_has_one_score": (
        # A score for a live week: the model was never meant to look at one.
        "insert into ml.propensity_scores values (1, date '2020-07-01', 500000)"
    ),
    "the_best_model_learned_only_from_earlier_weeks": (
        # The model would have learned from the first judging week as well.
        "update ml.propensity_scored_weeks set last_training_week = date '2020-04-08'"
    ),
    "comparison_counts_equal_the_clean_tables": (
        # One model was measured on a customer more than the week has.
        "update ml.propensity_contest set scored_customers = scored_customers + 1 "
        "where candidate = 'Random forest' and week_start = date '2020-02-12'"
    ),
    "comparison_and_sql_agree_on_the_simple_rules": (
        # The job found no buyer where the SQL finds one.
        "update ml.propensity_contest set top_tenth_customers_who_bought = 0 "
        "where candidate = 'Bought most often' and week_start = date '2020-03-04'"
    ),
    "the_best_model_is_the_one_the_rule_names": (
        # A simple rule is marked as the best model.
        "update reporting.propensity_contest set is_the_best = true "
        "where candidate = 'Bought most recently'"
    ),
    "lift_tables_add_up": (
        # More buyers among the first 10 percent than the weekly table counts.
        "update reporting.propensity_lift set customer_weeks_that_bought_model = "
        "customer_weeks_that_bought_model + 1 where top_percent = 10"
    ),
    "importance_figures_fit_together": (
        # After the shuffling the model would find more buyers than there are.
        "update reporting.propensity_feature_importance set "
        "top_tenth_customer_weeks_that_bought_when_shuffled = customer_weeks_that_bought + 1 "
        "where input_order = 1"
    ),
    # The checks on what the replay of step 2.3 wrote, and on its two result tables. In this
    # small world customer 1 has a score in every live week, and customer 3 in the last one.
    "every_scored_customer_of_a_live_week_has_one_score": (
        # A score for a judging week: the replay gives scores for the live weeks only.
        "insert into ml.replay_scores values (1, date '2020-04-08', 500000)"
    ),
    "the_replay_model_learned_from_the_weeks_before_the_live_weeks": (
        # The model would have learned from the first live week as well.
        "update ml.replay_run set last_training_week = date '2020-07-01'"
    ),
    "replay_job_and_sql_count_the_same": (
        # The job found a buyer more in the top tenth than the SQL finds.
        "update ml.evaluation_weekly set top_tenth_customers_who_bought = "
        "top_tenth_customers_who_bought + 1 "
        "where line_order = 2 and week_start = date '2020-07-08'"
    ),
    "replay_tables_add_up": (
        # More pieces than the weekly sales of step 1.2 count for the week.
        "update reporting.replay_weekly set pieces = pieces + 1 "
        "where week_start = date '2020-07-15'"
    ),
    # The checks on the customer groups of step 2B.1. On the day of the groups, 1 Jul 2020,
    # customer 1 is "Frequent", customer 3 is "Gone", and customers 2, 4 and 5 have not
    # bought yet.
    "customer_groups_follow_their_rules": (
        # Customer 1 buys every day and is put with the customers who buy now and then.
        "update marts.dim_customer_groups set group_order = 2, customer_group = 'Regular' "
        "where customer_key = 1"
    ),
    "customer_groups_cover_every_customer": (
        # One customer of the customer file is in no group.
        "delete from marts.dim_customer_groups where customer_key = 5"
    ),
    "customer_group_figures_fit_together": (
        # A group bought one piece more than its customers did.
        "update reporting.customer_groups set pieces_last_52 = pieces_last_52 + 1 "
        "where group_order = 1"
    ),
    "customer_groups_by_age_group_add_up": (
        # One customer more in an age group than the group has. Customer 3 is 99 years old.
        "update reporting.customer_groups_by_age_group set customers = customers + 1 "
        "where group_order = 7 and age_group_order = 8"
    ),
    "customer_groups_by_index_group_add_up": (
        # The index groups of a customer group hold a piece more than the group bought.
        "update reporting.customer_groups_by_index_group set pieces_last_52 = "
        "pieces_last_52 + 1 where group_order = 1"
    ),
    "customer_groups_and_the_model_fit_the_replay": (
        # One customer more in the top tenth of the model than the replay counted.
        "update reporting.customer_groups_and_the_model set customers_in_top_tenth_by_model "
        "= customers_in_top_tenth_by_model + 1 where group_order = 1"
    ),
    # The checks on the moves between the groups of step 2B.2. On the earlier day,
    # 25 Sep 2019, customer 1 is "Frequent", customer 3 is "Slipping away", and customers 2,
    # 4 and 5 are with "Gone or No purchase yet". On the later day, 23 Sep 2020, customer 1
    # is "Frequent", customer 2 is "New", customer 3 is "Back", and customers 4 and 5 are in
    # "No purchase yet".
    "customer_moves_follow_the_rules": (
        # Customer 1 buys every day and is put with the customers who buy now and then.
        "update marts.dim_customer_moves set later_group_order = 2, later_group = 'Regular' "
        "where customer_key = 1"
    ),
    "customer_moves_cover_every_customer": (
        # One customer of the customer file is in no pair of groups.
        "delete from marts.dim_customer_moves where customer_key = 5"
    ),
    "customer_moves_by_earlier_group_fit_together": (
        # A group bought one piece more in year 2 than its customers did.
        "update reporting.customer_moves_by_earlier_group set pieces_year_2 = "
        "pieces_year_2 + 1 where earlier_group_order = 1"
    ),
    "customer_moves_fit_the_two_years": (
        # One customer more went from "Slipping away" to "Gone" than question 6 counts as
        # lost. In these rows nobody bought in year 1 only.
        "update reporting.customer_moves set customers = customers + 1 "
        "where earlier_group_order = 6 and later_group_order = 7"
    ),
    # The checks on the two simple lists of products of step 4.1. In the weeks of the lists
    # only customer 1 buys, one blue shirt a day. So the best-seller list of every week is
    # that shirt with seven pieces, the customer's "Buy again" list is the same shirt, and
    # each list has one hit a week, at its first place.
    "best_sellers_follow_their_rule": (
        # A product on a list sold one piece more than the purchases of the week before say.
        "update marts.fct_best_sellers set pieces_in_the_week_before = "
        "pieces_in_the_week_before + 1 where week_start = date '2019-10-02' and place = 1"
    ),
    "list_hits_follow_the_lists": (
        # The customer bought the first product of their "Buy again" list, and the hit is gone.
        "delete from marts.fct_list_hits "
        "where customer_key = 1 and week_start = date '2019-10-02' and list_order = 2"
    ),
    "simple_lists_weekly_adds_up": (
        # A week has one buyer more than its customer-weeks.
        "update reporting.simple_lists_weekly set buying_customers = buying_customers + 1 "
        "where week_start = date '2019-10-09' and list_order = 1"
    ),
    "simple_lists_tables_fit_together": (
        # The best-seller list is ahead in one week more than the hits say. In these rows
        # the two lists are level in every week.
        "update reporting.simple_lists set weeks_ahead = weeks_ahead + 1 where list_order = 1"
    ),
    "simple_lists_by_place_fit_the_hits": (
        # The first place of the best-seller list was bought once more than the hits say.
        "update reporting.simple_lists_by_place set customer_weeks_that_bought_it = "
        "customer_weeks_that_bought_it + 1 where list_order = 1 and place = 1"
    ),
    # The checks on the ranked list of step 4.2. In the weeks of the lists only customer 1
    # buys, one blue shirt a day. So the ranked list of each of the 12 weeks holds that one
    # shirt, which the customer bought before and which is the only best-seller, and it has
    # one hit a week, at its first place.
    "ranked_lists_are_made_for_the_buyers": (
        # A list for customer 2, who bought nothing in that week.
        "insert into ml.recommendations (week_start, customer_key, product_01) "
        "values (date '2020-04-08', 2, 100000001)"
    ),
    "ranked_lists_hold_different_products": (
        # The blue shirt stands on a list twice.
        "update ml.recommendations set product_02 = product_01 where week_start = date '2020-04-15'"
    ),
    "ranked_lists_show_only_products_on_sale": (
        # A list shows the product that nobody ever bought.
        "update ml.recommendations set product_02 = 300000001 where week_start = date '2020-04-22'"
    ),
    "ranked_lists_come_from_their_sources": (
        # A list shows the red shirt, which was first sold months after that week: the
        # customer did not buy it before, nobody bought it together with the blue shirt, and
        # it is no best-seller.
        "update ml.recommendations set product_02 = 100000002 where week_start = date '2020-04-29'"
    ),
    "ranked_lists_weekly_adds_up": (
        # A week has one buyer more than its customer-weeks.
        "update reporting.ranked_lists_weekly set buying_customers = buying_customers + 1 "
        "where week_start = date '2020-05-06' and list_order = 3"
    ),
    "ranked_lists_tables_fit_together": (
        # The ranked list was tried on one week more than there are judging weeks.
        "update reporting.ranked_lists set weeks = weeks + 1 where list_order = 3"
    ),
    "ranked_lists_by_place_fit_the_hits": (
        # The first place of the ranked list was bought once more than the purchases say.
        "update reporting.ranked_lists_by_place set customer_weeks_that_bought_it = "
        "customer_weeks_that_bought_it + 1 where list_order = 3 and place = 1"
    ),
    "ranked_lists_by_source_fit_the_lists": (
        # One list fewer holds a product of the customer's own at its first place.
        "update reporting.ranked_lists_by_source set customer_weeks_with_the_source = "
        "customer_weeks_with_the_source - 1 where source_order = 1 and place = 1"
    ),
    "the_ranked_list_model_learned_only_from_earlier_weeks": (
        # The model would have learned from the first week of the lists as well.
        "update ml.recommendation_run set last_training_week = date '2020-04-08'"
    ),
    "ranked_list_inputs_are_complete": (
        # The table of what the model uses lost its last input.
        "delete from ml.recommendation_inputs where input_order = 22"
    ),
    # The checks on the judgement of step 4.3. In the first eleven live weeks customer 1 is
    # the only one who buys anything on a day that a list could know of: one blue shirt a
    # day. So each of the three lists of those weeks holds that one shirt, and each has one
    # hit a week, at its first place. On the day before the last live week customer 3 buys
    # a red shirt, so it is the second best-seller of that week, and customer 2 buys one on
    # its first day: a hit on all three lists.
    "judged_best_sellers_follow_their_rule": (
        # A product on a list sold one piece more than the purchases of the week before say.
        "update marts.fct_judged_best_sellers set pieces_in_the_week_before = "
        "pieces_in_the_week_before + 1 where week_start = date '2020-07-08' and place = 1"
    ),
    "judged_list_hits_follow_the_lists": (
        # The red shirt that customer 2 bought on the first day of the last live week is
        # filed under the week before. The tables find what was bought in a week by that
        # column, and the check by the day of the purchase: the hit is missing in the tables.
        "update marts.fct_purchases set week_start = date '2020-09-09' "
        "where customer_key = 2 and purchase_date = date '2020-09-16'"
    ),
    "judged_lists_are_made_for_the_buyers": (
        # A list for customer 2, who bought nothing in that week.
        "insert into ml.replay_recommendations (week_start, customer_key, product_01) "
        "values (date '2020-07-08', 2, 100000001)"
    ),
    "judged_lists_hold_different_products": (
        # The blue shirt stands on a list twice.
        "update ml.replay_recommendations set product_02 = product_01 "
        "where week_start = date '2020-07-15'"
    ),
    "judged_lists_show_only_products_on_sale": (
        # A list shows the product that nobody ever bought.
        "update ml.replay_recommendations set product_02 = 300000001 "
        "where week_start = date '2020-07-22'"
    ),
    "judged_lists_come_from_their_sources": (
        # A list shows the red shirt, which was first sold weeks after that week: the
        # customer did not buy it before, nobody bought it together with the blue shirt, and
        # it is no best-seller.
        "update ml.replay_recommendations set product_02 = 100000002 "
        "where week_start = date '2020-07-29'"
    ),
    "judged_lists_weekly_adds_up": (
        # A live week has one buyer more than its customer-weeks.
        "update reporting.judged_lists_weekly set buying_customers = buying_customers + 1 "
        "where week_start = date '2020-08-05' and list_order = 3"
    ),
    "judged_lists_tables_fit_together": (
        # The ranked list was tried on one week more than there are live weeks.
        "update reporting.judged_lists set weeks = weeks + 1 where list_order = 3"
    ),
    "judged_lists_by_place_fit_the_hits": (
        # The first place of the ranked list was bought once more than the purchases say.
        "update reporting.judged_lists_by_place set customer_weeks_that_bought_it = "
        "customer_weeks_that_bought_it + 1 where list_order = 3 and place = 1"
    ),
    "judged_lists_by_source_fit_the_lists": (
        # One list fewer holds a product of the customer's own at its first place.
        "update reporting.judged_lists_by_source set customer_weeks_with_the_source = "
        "customer_weeks_with_the_source - 1 where source_order = 1 and place = 1"
    ),
    "judged_lists_by_group_adds_up": (
        # The Frequent customers bought in one live week more than the purchases say.
        "update reporting.judged_lists_by_group set customer_weeks = customer_weeks + 1 "
        "where list_order = 1 and group_order = 1"
    ),
    "the_judged_list_model_learned_only_from_earlier_weeks": (
        # The model would have learned from the first live week as well.
        "update ml.replay_recommendation_run set last_training_week = date '2020-07-01'"
    ),
    "judged_list_inputs_are_complete": (
        # The table of what the model uses lost its last input.
        "delete from ml.replay_recommendation_inputs where input_order = 22"
    ),
    "customer_examples_follow_their_rule": (
        # The first place of the list of the first example says the opposite of what the
        # purchases say: customer 1 bought the blue shirt in that week.
        "update reporting.customer_example_lists set was_bought = not was_bought "
        "where example_order = 1 and place = 1"
    ),
    "product_names_can_be_shown": (
        # The name of a product has a line break in it.
        "update marts.dim_articles set prod_name = 'Made-up' || chr(10) || 'trousers' "
        "where article_id = 200000001"
    ),
    # The voucher test of step 3.1. Its tables are another company's data, made up here
    # like everything else on this bench.
    "voucher_readout_counts_every_customer": (
        # One customer more with a voucher than the raw table of the random part holds.
        "update reporting.discount_readout set customers = customers + 1 "
        "where part_order = 1 and group_order = 1"
    ),
    "voucher_readout_ranges_follow_their_rule": (
        # The range of a share reaches higher than its rule puts it.
        "update reporting.discount_readout set share_highest = share_highest + 0.001 "
        "where part_order = 1 and group_order = 2"
    ),
    "voucher_effect_follows_the_readout": (
        # The range of the difference reaches lower than the ranges of the two shares give.
        "update reporting.discount_effect set difference_lowest = difference_lowest - 0.001 "
        "where part_order = 2"
    ),
    "voucher_balance_covers_every_fact": (
        # The last fact of the files is missing from the table.
        "delete from reporting.discount_balance where fact_order = 83"
    ),
    "voucher_balance_holds_a_second_count": (
        # The two groups would differ in the second fact far more than its values say.
        "update reporting.discount_balance set standardised_difference = "
        "standardised_difference + 0.5 where fact_order = 2"
    ),
    # The yes or no rule of step 3.2, on the same made-up voucher test.
    "voucher_customers_follow_their_rule": (
        # A customer stands in another quarter of the test than their facts put them in.
        "update marts.dim_voucher_customers set test_quarter = test_quarter % 4 + 1 "
        "where data_id = '0'"
    ),
    "voucher_scores_fit_the_customers": (
        # A customer of the test has no scores.
        "delete from ml.voucher_scores where data_id = '1'"
    ),
    "voucher_rule_counts_every_customer": (
        # One customer more with a voucher in a tenth than the scores put there.
        "update reporting.voucher_rule_by_tenth "
        "set customers_with_voucher = customers_with_voucher + 1 "
        "where rule_order = 3 and tenth = 10"
    ),
    "voucher_rule_figures_follow_their_rule": (
        # The rule would save more vouchers than it has customers with a no.
        "update reporting.voucher_rule_check "
        "set share_of_vouchers_saved = share_of_vouchers_saved + 0.01 where rule_order = 2"
    ),
    "voucher_second_looks_hold_a_second_count": (
        # One set of facts more than the customers of the test have between them.
        "update reporting.voucher_same_facts set sets_of_facts = sets_of_facts + 1"
    ),
    # The discount score of step 3.3. Customer 1 buys a blue shirt every day at one price,
    # so no piece is reduced: they have a score in every live week, with both parts 0, and
    # the answer is no. Customer 3 has a score in the last live week only.
    "discount_scores_follow_their_rule": (
        # Part 2 of a customer is one point higher than the pieces of the customer give.
        "update marts.fct_discount_scores set part_2 = part_2 + 1 "
        "where customer_key = 1 and week_start = date '2020-07-01'"
    ),
    "discount_scores_count_only_earlier_purchases": (
        # The seven pieces that the customer bought in the week itself are counted in. A
        # score that knows them has looked ahead.
        "update marts.fct_discount_scores set pieces_last_52 = pieces_last_52 + 7 "
        "where customer_key = 1 and week_start = date '2020-07-08'"
    ),
    "discount_outcomes_follow_the_purchases": (
        # A buyer bought one reduced piece more than the purchases of the week say.
        "update marts.fct_discount_outcomes set reduced_pieces = reduced_pieces + 1 "
        "where customer_key = 1 and week_start = date '2020-07-15'"
    ),
    "discount_scores_fit_the_replay": (
        # A scored customer of a live week has no discount score.
        "delete from marts.fct_discount_scores "
        "where customer_key = 3 and week_start = date '2020-09-16'"
    ),
    "discount_score_weekly_adds_up": (
        # A live week has ten yes customers more than its answers give.
        "update reporting.discount_score_weekly set yes_customers = yes_customers + 10 "
        "where week_start = date '2020-08-05'"
    ),
    "discount_score_breakdowns_add_up": (
        # The lowest band of the score holds one customer-week more than there is.
        "update reporting.discount_score_by_band set customer_weeks = customer_weeks + 1 "
        "where band_order = 1"
    ),
    "discount_score_tables_fit_together": (
        # The first pass line would hold in one week more than the weekly table says.
        "update reporting.discount_score_lines set weeks_that_hold = weeks_that_hold + 1 "
        "where line_order = 1"
    ),
    # The final list of step 5.1, for the week from 23 Sep 2020. Three customers bought in
    # the 52 weeks before it and are on the list. Customer 1 stands first: a blue shirt on
    # every day. Customer 2 bought a red shirt and three pairs of trousers in the last week
    # of the data, and customer 3 a red shirt the day before that week. All three products
    # are best-sellers of that last week, so every list holds the three of them.
    "final_week_features_are_counted_like_the_others": (
        # In the week before the final one, the stored features count one piece more for a
        # customer than the copy of the query does that counts the features of the final week.
        "update marts.features_customer_week set pieces_last_52 = pieces_last_52 + 1 "
        "where customer_key = 3 and week_start = date '2020-09-16'"
    ),
    "final_list_counts_only_earlier_purchases": (
        # The list counts one piece more than the customer bought in the 52 weeks before.
        "update marts.fct_final_list set pieces_last_52 = pieces_last_52 + 1 where customer_key = 3"
    ),
    "final_list_follows_the_order_of_the_model": (
        # The model gives customer 2 the lowest score of all, and the list still has them at
        # the second place.
        "update ml.final_scores set score_in_millionths = 5 where customer_key = 2"
    ),
    "final_list_parts_follow_their_rule": (
        # Part 2 of a customer is one point higher than the pieces of the customer give.
        "update marts.fct_final_list set part_2 = part_2 + 1 where customer_key = 1"
    ),
    "final_list_sources_follow_their_rule": (
        # The list says that customer 1 bought the red shirt at its second place before. The
        # purchases say that they never did: it is there as a best-seller.
        "update marts.fct_final_list set sources = '113' where customer_key = 1"
    ),
    "final_list_answers_follow_the_parts": (
        # The words of the answer say yes for a customer whose two parts give a no.
        "update marts.final_list set discount_answer = 'give a discount' where customer_key = 1"
    ),
    "final_list_tables_add_up": (
        # Ten customers more have a yes than the answers of the list give.
        "update reporting.final_list_totals set customers_with_a_yes = customers_with_a_yes + 10"
    ),
    "the_final_models_learned_only_from_earlier_weeks": (
        # The purchase model would have learned from the week of the list itself.
        "update ml.final_score_run set last_training_week = date '2020-09-23'"
    ),
    "final_best_sellers_follow_their_rule": (
        # The first best-seller sold one piece more than the purchases of the week before say.
        "update marts.fct_final_best_sellers set pieces_in_the_week_before = "
        "pieces_in_the_week_before + 1 where place = 1"
    ),
    "final_lists_are_made_for_the_list": (
        # A list for customer 4, who never bought anything.
        "insert into ml.final_recommendations (week_start, customer_key, product_01) "
        "values (date '2020-09-23', 4, 100000001)"
    ),
    "final_lists_hold_different_products": (
        # The blue shirt stands on a list twice.
        "update ml.final_recommendations set product_02 = product_01 where customer_key = 1"
    ),
    "final_lists_show_only_products_on_sale": (
        # A list shows the product that nobody ever bought.
        "update ml.final_recommendations set product_03 = 300000001 where customer_key = 2"
    ),
    "final_lists_come_from_their_sources": (
        # A list shows the scarf: the customer did not buy it before, nobody bought it
        # together with anything, and it is no best-seller.
        "update ml.final_recommendations set product_03 = 300000001 where customer_key = 3"
    ),
    # The two tables of the tests of step 5.2. dbt loads them from two files, so on the test
    # bench they hold the tests of the project as they are, and no made-up rows.
    "project_tests_fit_together": (
        # More conditions of the first test would hold than it has.
        "update reporting.project_tests set conditions_that_hold = conditions + 1 "
        "where test_order = 1"
    ),
    "project_tests_voucher_fit_together": (
        # The voucher test would stand at a place that belongs to a test on H&M's data.
        "update reporting.project_tests_voucher set test_order = test_order + 1"
    ),
    # Three of the short checks that are written next to a column.
    "source_accepted_values_raw_customers_FN__1_0": (
        f"update raw.customers set \"FN\" = '0.0' where customer_id = '{made_up_id(3)}'"
    ),
    "relationships_fct_customer_week_customer_key__customer_key__ref_dim_customers_": (
        "update marts.fct_customer_week set customer_key = 77 "
        "where customer_key = 3 and week_start = date '2018-09-26'"
    ),
    "accepted_values_fct_purchases_sales_channel_id__False__1__2": (
        "update marts.fct_purchases set sales_channel_id = 3 "
        "where customer_key = 2 and purchase_date = date '2020-09-16'"
    ),
}


def test_every_check_fails_when_its_rule_is_broken(built, tmp_path):
    database, statuses_before = built
    assert set(FAULTS) <= set(statuses_before), "a check was renamed: update FAULTS"
    own_checks = {path.stem for path in (DBT_PROJECT / "tests").glob("*.sql")}
    assert own_checks <= set(FAULTS), "a check in dbt/tests has no fault yet: add one to FAULTS"
    broken = tmp_path / "broken.duckdb"
    shutil.copy(database, broken)
    with duckdb.connect(str(broken)) as bench:
        # A view holds no rows of its own, so none of them can be changed. Each view that a
        # fault changes becomes a table with the same rows first. The labels come before the
        # features, because the view of the labels reads the features. The view of the final
        # list adds the answers to the stored list.
        for view in ("labels_customer_week", "features_customer_week", "final_list"):
            bench.execute(f"create table marts.as_a_table as select * from marts.{view}")
            bench.execute(f"drop view marts.{view}")
            bench.execute(f"alter table marts.as_a_table rename to {view}")
        for fault in FAULTS.values():
            bench.execute(fault)

    statuses = run_dbt("test", broken, tmp_path)

    assert {name: statuses[name] for name in FAULTS} == dict.fromkeys(FAULTS, "fail")
    # The faults are small. Most of the checks have nothing to do with them and still pass.
    assert sum(status == "pass" for status in statuses.values()) >= 10


# ----------------------------------------------------------------------------------------
# The two pictures on docs/erd.md
# ----------------------------------------------------------------------------------------

ERD_PAGE = ROOT / "docs" / "erd.md"
# The word that the first picture uses for the kind of value in a column, by the word of the
# test bench. BigQuery has other words again: INT64, FLOAT64, DATE, STRING and BOOL.
KIND_IN_THE_PICTURE = {
    "BIGINT": "number",
    "HUGEINT": "number",
    "DOUBLE": "decimal",
    "DATE": "date",
    "VARCHAR": "text",
    "BOOLEAN": "true_or_false",
    # The views of the final list write some numbers down themselves, such as the order of
    # a note. The test bench keeps such a number in a smaller kind of whole number.
    "INTEGER": "number",
}
# In eight tables a row is named by several columns together. dbt's short checks take one
# column, so each of these keys has a longer check, named here. In five tables the customer
# and the week name a row: the customer-weeks, the features, the labels and the two tables
# of the discount score of step 3.3. A row of the best-seller lists is named by its week and
# its place, in the table of step 4.1 and in the one of step 4.3 for the live weeks. A hit
# of a list is named by the week, the customer, the product and the list.
BY_CUSTOMER_AND_WEEK_KEY = ("customer_key", "week_start")
KEYS_OF_SEVERAL_COLUMNS = {
    "fct_customer_week": (
        BY_CUSTOMER_AND_WEEK_KEY,
        "customer_weeks_have_one_row_per_customer_and_week",
    ),
    "features_customer_week": (
        BY_CUSTOMER_AND_WEEK_KEY,
        "features_have_one_row_per_customer_and_week",
    ),
    "labels_customer_week": (
        BY_CUSTOMER_AND_WEEK_KEY,
        "labels_have_one_row_per_customer_and_week",
    ),
    "fct_best_sellers": (("week_start", "place"), "best_sellers_follow_their_rule"),
    "fct_judged_best_sellers": (
        ("week_start", "place"),
        "judged_best_sellers_follow_their_rule",
    ),
    "fct_list_hits": (
        ("week_start", "customer_key", "article_id", "list_order"),
        "list_hits_follow_the_lists",
    ),
    "fct_discount_scores": (BY_CUSTOMER_AND_WEEK_KEY, "discount_scores_follow_their_rule"),
    "fct_discount_outcomes": (
        BY_CUSTOMER_AND_WEEK_KEY,
        "discount_outcomes_follow_the_purchases",
    ),
}
# The same two columns link these tables with each other. Each link is written as the picture
# draws it: the table on the left, the sign for how many rows stand on each side, and the
# table on the right. Behind each is a longer check, named here.
BY_CUSTOMER_AND_WEEK = "customer_key and week_start"
TWO_COLUMN_LINKS = {
    # A customer-week adds up one or more purchases.
    ("fct_customer_week", "||--|{", "fct_purchases"): "customer_weeks_add_up_to_the_purchases",
    # A row of features has exactly one row of labels.
    ("features_customer_week", "||--||", "labels_customer_week"): (
        "features_and_labels_have_the_same_rows"
    ),
    # A label has a customer-week if the customer bought in the week, and none if not.
    ("labels_customer_week", "|o--o|", "fct_customer_week"): "labels_say_who_bought_in_the_week",
    # A hit of a list is a product that the customer bought in that week. A customer-week
    # has many hits, or none.
    ("fct_customer_week", "||--o{", "fct_list_hits"): "list_hits_follow_the_lists",
    # A customer-week of a live week has exactly one row that says what the buyer paid, and
    # a customer-week of another week has none.
    ("fct_customer_week", "||--o|", "fct_discount_outcomes"): (
        "discount_outcomes_follow_the_purchases"
    ),
    # A scored customer of a live week has such a row if they bought in the week, and none
    # if not. A buyer has a discount score if they bought in the 52 weeks before.
    ("fct_discount_scores", "|o--o|", "fct_discount_outcomes"): ("discount_scores_fit_the_replay"),
}
# A link through one column: one row on the left, many rows or none on the right.
ONE_TO_MANY = "||--o{"
# Three links through one column have exactly one row on each side: every customer has one row
# in the table of the customer groups, and one in the table of the moves between them, and
# every customer of the voucher test has one in the view of what a model may read. The
# short check makes sure that a row there belongs to a customer that exists, and the longer
# check named here that no customer is missing.
ONE_TO_ONE = "||--||"
ONE_TO_ONE_LINKS = {
    ("dim_customers", "dim_customer_groups"): "customer_groups_cover_every_customer",
    ("dim_customers", "dim_customer_moves"): "customer_moves_cover_every_customer",
    # The voucher test of step 3.2, which is not H&M's data: every customer of that test
    # has one row in the view that the job of the step reads.
    ("dim_voucher_customers", "voucher_model_inputs"): "voucher_customers_follow_their_rule",
}
# A link through one column that also names a row of the table on the right: one row on
# the left, one row or none on the right. Two short checks stand behind such a line: the
# one that follows the link, and "unique" on the same column. The features of the week of
# the final list and the stored final list are such tables: a customer is on the list
# once, or not at all.
ONE_TO_ONE_OR_NONE = "||--o|"
# Links that no short check follows, each with the longer check that does. dbt's short
# checks stand next to a column of a stored table. The four views of the final list store
# nothing, so one longer check compares each of them with the table that it reads. And two
# links of the stored list take more than a pointer: the list has exactly the customers of
# the features of its week, in the order of their scores, and it copies the customer group
# from the table of the moves.
LINKS_WITH_A_LONGER_CHECK = {
    ("features_final_week", "||--||", "fct_final_list", "customer_key"): (
        "final_list_follows_the_order_of_the_model"
    ),
    ("dim_customer_moves", "||--o|", "fct_final_list", "customer_key"): (
        "final_list_parts_follow_their_rule"
    ),
    ("fct_final_list", "||--||", "final_list", "customer_key"): (
        "final_list_answers_follow_the_parts"
    ),
    ("fct_final_list", "||--o{", "final_list_products", "customer_key"): (
        "final_list_sources_follow_their_rule"
    ),
    ("dim_articles", "||--o{", "final_list_products", "article_id"): (
        "final_list_answers_follow_the_parts"
    ),
    ("final_list", "||--o|", "look_up_customers", "customer_key"): (
        "final_list_answers_follow_the_parts"
    ),
    ("dim_articles", "||--o|", "look_up_products", "article_id"): (
        "final_list_answers_follow_the_parts"
    ),
}
# In the second picture all result tables are one box.
RESULT_TABLES_BOX = "result_tables"
# The job of step 2.2 is not a table and dbt does not run it. The second picture draws it as
# a rounded box of its own, between the tables it reads and the tables it writes.
JOB_BOX = "likely_buyer_job"
THE_JOB_READS = ("features_customer_week", "labels_customer_week")
# The replay of step 2.3 is a second job, drawn in the same way. It also reads the weekly
# purchases of the customers, for the number of all buyers of a live week, and the two
# tables in which the comparison names its best model.
REPLAY_BOX = "replay_job"
THE_REPLAY_READS = (
    "features_customer_week",
    "labels_customer_week",
    "fct_customer_week",
    "propensity_contest",
    "propensity_run",
)
# The what-to-show job of step 4.2 is the third job, drawn in the same way. It reads the
# purchases themselves, who bought in each week of the lists, and the products table.
WHAT_TO_SHOW_BOX = "what_to_show_job"
THE_WHAT_TO_SHOW_JOB_READS = ("fct_purchases", "fct_customer_week", "dim_articles")
# The job of the live lists of step 4.3 is the fourth job. It makes the same kind of list
# for the buyers of the live weeks, with the program of the third job, and reads the same
# three tables.
LIVE_LISTS_BOX = "live_lists_job"
THE_LIVE_LISTS_JOB_READS = THE_WHAT_TO_SHOW_JOB_READS
# The two jobs of the final list of step 5.1 are the fifth and the sixth. The first puts
# the customers of the list in the order of the purchase model. It reads the features and
# the labels of the weeks that the model learns from, the features of the week of the
# list, and the two tables in which the comparison names its best model. The second makes
# the products of the list with the program of the third job, and reads the same three
# tables as that one.
FINAL_ORDER_BOX = "final_order_job"
THE_FINAL_ORDER_JOB_READS = (
    "features_customer_week",
    "labels_customer_week",
    "features_final_week",
    "propensity_contest",
    "propensity_run",
)
FINAL_PRODUCTS_BOX = "final_products_job"
THE_FINAL_PRODUCTS_JOB_READS = THE_WHAT_TO_SHOW_JOB_READS
# The job of the yes or no rule of step 3.2 is the seventh. It reads one view of the
# voucher test, which is another company's data, and no table of H&M's.
VOUCHER_RULE_BOX = "voucher_rule_job"
THE_VOUCHER_RULE_JOB_READS = ("voucher_model_inputs",)


def pictures() -> tuple[str, str]:
    """The text of the two pictures: the tables with their links, and the way of the data."""
    found = re.findall(r"```mermaid\n(.*?)```", ERD_PAGE.read_text(encoding="utf-8"), flags=re.S)
    assert [text.split("\n", 1)[0] for text in found] == ["erDiagram", "flowchart LR"]
    return found[0], found[1]


def boxes_of_the_first_picture() -> dict[str, list[list[str]]]:
    """Every table in the first picture, and the words of each line in its box."""
    tables, _ = pictures()
    found = re.findall(r"^    (\w+) \{\n(.*?)^    \}", tables, flags=re.S | re.M)
    return {name: [line.split() for line in body.splitlines()] for name, body in found}


def short_checks(kind: str) -> dict[tuple[str, str], dict]:
    """The columns of the clean tables that have a short check of one kind, by table and column.

    A short check is written next to its column in dbt/models/marts/marts.yml. "unique" has
    no settings, so it is written as a word. A check with settings is written as a small table.
    """
    file = DBT_PROJECT / "models" / "marts" / "marts.yml"
    found = {}
    for table in yaml.safe_load(file.read_text(encoding="utf-8"))["models"]:
        for column in table["columns"]:
            for check in column.get("data_tests", []):
                if check == kind:
                    found[table["name"], column["name"]] = {}
                elif isinstance(check, dict) and kind in check:
                    found[table["name"], column["name"]] = check[kind]["arguments"]
    return found


def test_the_erd_shows_every_column_of_every_clean_table(bench):
    drawn = {
        table: [(column, kind) for kind, column, *_ in lines]
        for table, lines in boxes_of_the_first_picture().items()
    }
    built: dict[str, list[tuple[str, str]]] = {}
    for table, column, kind in bench.execute(
        "select table_name, column_name, data_type from information_schema.columns "
        "where table_schema = 'marts' order by table_name, ordinal_position"
    ).fetchall():
        built.setdefault(table, []).append((column, KIND_IN_THE_PICTURE[kind]))
    # The same tables, the same columns in the same order, and the same kind of value in each.
    assert drawn == built


def test_every_key_in_the_erd_has_a_check_behind_it():
    boxes = boxes_of_the_first_picture()
    marks = {(table, column): mark for table, lines in boxes.items() for _, column, *mark in lines}
    assert {mark for marks_of_column in marks.values() for mark in marks_of_column} == {"PK", "FK"}
    primary = {column for column, mark in marks.items() if mark == ["PK"]}
    foreign = {column for column, mark in marks.items() if mark == ["FK"]}
    assert len(primary) + len(foreign) == sum(bool(mark) for mark in marks.values())

    # A column marked PK names one row of its table, so a check makes sure that no value of
    # it appears twice. A table with such a column has exactly one PK. Where several columns
    # name a row together, each of them is marked, and the longer check stands behind them.
    never_twice = set(short_checks("unique"))
    for table in boxes:
        keys = {key for key in primary if key[0] == table}
        could_be_the_key = {key for key in never_twice if key[0] == table}
        if table in KEYS_OF_SEVERAL_COLUMNS:
            columns, check = KEYS_OF_SEVERAL_COLUMNS[table]
            assert keys == {(table, column) for column in columns}
            assert (DBT_PROJECT / "tests" / f"{check}.sql").exists()
        else:
            assert keys <= could_be_the_key and len(keys) == min(1, len(could_be_the_key))
    # A column marked FK points to another table, and a check follows every pointer. A column
    # that is part of a key keeps its PK: the line in the picture shows where it points.
    assert foreign == set(short_checks("relationships")) - primary


def test_the_erd_draws_a_line_for_every_link_that_is_checked():
    tables, _ = pictures()
    # dim_customers ||--o{ fct_purchases : "customer_key" reads: one customer, many purchases.
    drawn = set(re.findall(r'^    (\w+) (\S+) (\w+) : "([^"]+)"$', tables, flags=re.M))
    checked = set()
    for (left, how_many, right), check in TWO_COLUMN_LINKS.items():
        assert (DBT_PROJECT / "tests" / f"{check}.sql").exists()
        checked.add((left, how_many, right, BY_CUSTOMER_AND_WEEK))
    never_twice = set(short_checks("unique"))
    for (table, column), settings in short_checks("relationships").items():
        assert settings["field"] == column, "the picture names a link by one shared column"
        points_to = re.fullmatch(r"ref\('(\w+)'\)", settings["to"])[1]
        if (points_to, table) in ONE_TO_ONE_LINKS:
            # Both checks, and a longer one that makes sure that no row is missing.
            assert (table, column) in never_twice
            how_many = ONE_TO_ONE
        elif (table, column) in never_twice:
            how_many = ONE_TO_ONE_OR_NONE
        else:
            how_many = ONE_TO_MANY
        checked.add((points_to, how_many, table, column))
    for check in ONE_TO_ONE_LINKS.values():
        assert (DBT_PROJECT / "tests" / f"{check}.sql").exists()
    for link, check in LINKS_WITH_A_LONGER_CHECK.items():
        # The longer check reads both tables of its link, or it could not compare them.
        left, _, right, _ = link
        query = (DBT_PROJECT / "tests" / f"{check}.sql").read_text(encoding="utf-8")
        assert f"ref('{left}')" in query and f"ref('{right}')" in query, link
        assert link not in checked
        checked.add(link)
    assert drawn == checked
    # Every line in the picture is one of these, so the picture has no line of another kind.
    assert len(re.findall(r"^    \w+ \S+ \w+ : ", tables, flags=re.M)) == len(checked)


def test_the_way_of_the_data_in_the_erd_is_the_one_dbt_follows(built):
    """dbt writes down which table is built from which. The second picture has to say the same."""
    database, _ = built
    plan = json.loads((database.parent / "target" / "manifest.json").read_text(encoding="utf-8"))
    everything = {**plan["sources"], **plan["nodes"]}

    def is_stored_or_a_view(name: str) -> bool:
        # A check is not a table. Nor is a query that dbt only pastes into other queries.
        about = everything[name]
        return about["resource_type"] in ("source", "model") and (
            about["config"].get("materialized") != "ephemeral"
        )

    def box(name: str) -> str:
        about = everything[name]
        if about["schema"] == "reporting":
            return RESULT_TABLES_BOX
        # The raw tables have the names of their files, which the picture marks with "raw_".
        return f"raw_{about['name']}" if about["schema"] == "raw" else about["name"]

    def built_from(name: str) -> set[str]:
        """The tables and views that this one reads, seen through the pasted queries."""
        found = set()
        for parent in plan["parent_map"][name]:
            found |= {parent} if is_stored_or_a_view(parent) else built_from(parent)
        return found

    tables = [name for name in everything if is_stored_or_a_view(name)]
    datasets: dict[str, set[str]] = {}
    arrows = set()
    for name in tables:
        datasets.setdefault(everything[name]["schema"], set()).add(box(name))
        arrows |= {(box(parent), box(name)) for parent in built_from(name)}
    # One result table is often built from another. Inside the one box that is no arrow.
    arrows.discard((RESULT_TABLES_BOX, RESULT_TABLES_BOX))
    # dbt knows the tables of the dataset "ml" only as tables that are already there. The
    # job of step 2.2 writes five of them, from the features and the labels. The replay of
    # step 2.3 writes three more, the what-to-show job of step 4.2 three, the job of the
    # live lists of step 4.3 three, the two jobs of the final list of step 5.1 two each,
    # and the job of the yes or no rule of step 3.2 two.
    from retail.discount.learn_voucher_rule import TABLES as TABLES_OF_THE_VOUCHER_RULE
    from retail.final_list.list_products import TABLES as TABLES_OF_THE_FINAL_PRODUCTS
    from retail.final_list.order_customers import TABLES as TABLES_OF_THE_FINAL_ORDER
    from retail.propensity.compare_models import TABLES
    from retail.recommend.rank_products import TABLES as TABLES_OF_THE_LISTS
    from retail.replay.live_lists import TABLES as TABLES_OF_THE_LIVE_LISTS
    from retail.replay.live_weeks import TABLES as TABLES_OF_THE_REPLAY

    of_the_jobs = (
        TABLES,
        TABLES_OF_THE_REPLAY,
        TABLES_OF_THE_LISTS,
        TABLES_OF_THE_LIVE_LISTS,
        TABLES_OF_THE_FINAL_ORDER,
        TABLES_OF_THE_FINAL_PRODUCTS,
        TABLES_OF_THE_VOUCHER_RULE,
    )
    assert datasets["ml"] == {table for tables in of_the_jobs for table in tables}
    assert len(datasets["ml"]) == sum(len(tables) for tables in of_the_jobs) == 20
    arrows |= {(table, JOB_BOX) for table in THE_JOB_READS}
    arrows |= {(JOB_BOX, table) for table in TABLES}
    arrows |= {(table, REPLAY_BOX) for table in THE_REPLAY_READS}
    arrows |= {(REPLAY_BOX, table) for table in TABLES_OF_THE_REPLAY}
    arrows |= {(table, WHAT_TO_SHOW_BOX) for table in THE_WHAT_TO_SHOW_JOB_READS}
    arrows |= {(WHAT_TO_SHOW_BOX, table) for table in TABLES_OF_THE_LISTS}
    arrows |= {(table, LIVE_LISTS_BOX) for table in THE_LIVE_LISTS_JOB_READS}
    arrows |= {(LIVE_LISTS_BOX, table) for table in TABLES_OF_THE_LIVE_LISTS}
    arrows |= {(table, FINAL_ORDER_BOX) for table in THE_FINAL_ORDER_JOB_READS}
    arrows |= {(FINAL_ORDER_BOX, table) for table in TABLES_OF_THE_FINAL_ORDER}
    arrows |= {(table, FINAL_PRODUCTS_BOX) for table in THE_FINAL_PRODUCTS_JOB_READS}
    arrows |= {(FINAL_PRODUCTS_BOX, table) for table in TABLES_OF_THE_FINAL_PRODUCTS}
    arrows |= {(table, VOUCHER_RULE_BOX) for table in THE_VOUCHER_RULE_JOB_READS}
    arrows |= {(VOUCHER_RULE_BOX, table) for table in TABLES_OF_THE_VOUCHER_RULE}

    _, way = pictures()
    drawn_datasets = {
        dataset: set(re.findall(r"^        (\w+)", body, flags=re.M))
        for dataset, body in re.findall(
            r"^    subgraph (\w+)\[[^\n]*\n(.*?)^    end$", way, flags=re.S | re.M
        )
    }
    assert drawn_datasets == datasets
    assert set(re.findall(r"^    (\w+) --> (\w+)$", way, flags=re.M)) == arrows
    assert len(re.findall("-->", way)) == len(arrows)
    # Each of the seven jobs is drawn once, outside every dataset.
    for job in (
        JOB_BOX,
        REPLAY_BOX,
        WHAT_TO_SHOW_BOX,
        LIVE_LISTS_BOX,
        FINAL_ORDER_BOX,
        FINAL_PRODUCTS_BOX,
        VOUCHER_RULE_BOX,
    ):
        assert len(re.findall(rf"^    {job}\(\[", way, flags=re.M)) == 1
