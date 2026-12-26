"""The plan of step 2.2: which weeks do what, and how the top tenth of a line is cut.

The numbers of the plan stand in two places: in src/retail/propensity/plan.py for the job
that compares the models, and in dbt/dbt_project.yml for the SQL. These tests make sure that
the two agree, that the weeks are split as the decisions page says, and that Python cuts a
line of customers exactly as SQL does.

No data is used here. The lines of customers in these tests are just numbers.
"""

from __future__ import annotations

from datetime import date, timedelta

import duckdb
import pytest
import yaml
from local_bench import DBT_PROJECT

from retail.propensity import plan
from retail.propensity.plan import customers_in_top_tenth, the_plan

SETTINGS = yaml.safe_load((DBT_PROJECT / "dbt_project.yml").read_text(encoding="utf-8"))["vars"]


def test_the_plan_and_dbt_hold_the_same_numbers():
    assert plan.LAST_DAY_OF_DATA == date.fromisoformat(SETTINGS["last_day_of_data"])
    assert plan.LIVE_WEEKS == SETTINGS["live_weeks"]
    assert plan.JUDGING_WEEKS == SETTINGS["judging_weeks"]
    assert plan.SELECTION_WEEKS == SETTINGS["selection_weeks"]
    assert plan.A_BLEND_NEEDS_ONE_MORE_BUYER_IN == SETTINGS["a_blend_needs_one_more_buyer_in"]


def test_the_weeks_are_split_in_three_in_the_order_of_time():
    weeks = the_plan()
    assert len(weeks.training_weeks) == 20
    assert len(weeks.selection_weeks) == 8
    assert len(weeks.judging_weeks) == 12
    assert weeks.training_weeks[0] == date(2019, 9, 25)
    assert weeks.selection_weeks[0] == date(2020, 2, 12)
    assert weeks.judging_weeks[0] == date(2020, 4, 8)
    assert weeks.judging_weeks[-1] == date(2020, 6, 24)
    assert weeks.first_live_week == date(2020, 7, 1)

    # One week after the other, each starting on a Wednesday, and none of them twice.
    in_a_row = weeks.training_weeks + weeks.selection_weeks + weeks.judging_weeks
    assert all(week.weekday() == 2 for week in in_a_row)
    assert all(
        later - earlier == timedelta(days=7)
        for earlier, later in zip(in_a_row, in_a_row[1:], strict=False)
    )
    assert weeks.weeks_to_learn_from == in_a_row[:28]
    # The live weeks come after them and reach to the last day of the data.
    assert weeks.first_live_week + timedelta(weeks=plan.LIVE_WEEKS) == (
        plan.LAST_DAY_OF_DATA + timedelta(days=1)
    )
    # 52 weeks are predicted: the 40 of the plan and the live weeks.
    assert len(in_a_row) + plan.LIVE_WEEKS == plan.PREDICTED_WEEKS


def test_the_numbers_that_were_fixed_in_advance():
    """A change to one of these is a new decision of the owner (docs/decisions.md)."""
    assert plan.SEED == 20261226
    assert plan.ROWS_FOR_SLOWER_METHODS == 2_000_000
    assert plan.ROWS_FOR_IMPORTANCE == 1_000_000
    assert (plan.PARTS, plan.TOP_PARTS) == (100, 10)
    assert plan.A_BLEND_NEEDS_ONE_MORE_BUYER_IN == 1000
    assert plan.WEEKS_TO_WIN == 10


def by_hand(customers: int) -> int:
    """Deal the customers out to 100 parts one by one, and count those of the first ten."""
    parts = [0] * plan.PARTS
    each, left_over = divmod(customers, plan.PARTS)
    for part in range(plan.PARTS):
        parts[part] = each + (1 if part < left_over else 0)
    assert sum(parts) == customers
    return sum(parts[: plan.TOP_PARTS])


def test_the_top_tenth_holds_the_first_ten_of_100_equal_parts():
    assert [customers_in_top_tenth(n) for n in (0, 1, 9, 10, 11, 99, 100, 101, 110, 199, 1000)] == [
        0,
        1,
        9,
        10,
        10,
        10,
        10,
        11,
        20,
        20,
        100,
    ]
    assert all(customers_in_top_tenth(n) == by_hand(n) for n in range(0, 1200))


@pytest.mark.parametrize("customers", [1, 7, 10, 99, 100, 101, 109, 110, 111, 250, 961, 1002])
def test_python_cuts_the_line_as_sql_does(customers):
    """ntile(100) is how the result tables cut a line of customers."""
    in_sql = duckdb.execute(
        "select count(*) from (select ntile(100) over (order by number) as part "
        f"from range({customers}) as line(number)) where part <= 10"
    ).fetchone()[0]
    assert customers_in_top_tenth(customers) == in_sql
