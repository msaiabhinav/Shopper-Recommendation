-- propensity_lift_weekly and propensity_lift say how many buyers stand at the front of a
-- line of customers in the judging weeks, for the best model and for two simple rules.
-- This check returns a row for every figure that cannot be right.
--
-- propensity_lift_weekly, one row per judging week:
--
--   a judging week is missing, or a week is not a judging week
--   the scored customers, or how many of them bought, are not those of target_weekly
--   the top tenth does not hold the first ten of 100 equal parts of the customers
--   a line finds more buyers than the top tenth has customers or the week has buyers, or
--   fewer than there have to be
--   a share is not the buyers found divided by the buyers of the week
--
-- propensity_lift, one row per cut of the line:
--
--   the cuts are not the 13 of the list
--   the customers before a cut are not the sum, over the judging weeks, of the first so
--   many of 100 equal parts
--   the row for 10 percent is not the sum of the weekly table
--   the row for 100 percent does not hold every buyer, for each of the three lines
--   a line finds fewer buyers when more customers are reached
{%- set orders = ['model', 'most_often', 'most_recent'] %}
{%- set cuts = [1, 2, 3, 4, 5, 10, 15, 20, 25, 30, 40, 50, 100] %}

with judging as (
    select
        weeks.week_start,
        target_weekly.scored_customers,
        target_weekly.scored_customers_who_bought
    from {{ ref('int_target_weeks') }} as weeks
    inner join {{ ref('target_weekly') }} as target_weekly
        on weeks.week_start = target_weekly.week_start
    where weeks.is_judging_week
),

weekly as (
    select
        coalesce(lift.week_start, judging.week_start) as week_start,
        lift.week_start is not null as is_in_the_table,
        judging.week_start is not null as is_a_judging_week,
        judging.scored_customers as customers_to_score,
        judging.scored_customers_who_bought as buyers,
        lift.last_day,
        lift.scored_customers,
        lift.scored_customers_who_bought,
        lift.customers_in_top_tenth
        {%- for order in orders %},
        lift.top_tenth_customers_who_bought_{{ order }},
        lift.share_of_buyers_found_{{ order }}
        {%- endfor %}
    from {{ ref('propensity_lift_weekly') }} as lift
    full outer join judging
        on lift.week_start = judging.week_start
),

cuts as (
    {% for cut in cuts -%}
    select {{ cut }} as top_percent
    {% if not loop.last %}union all
    {% endif %}
    {%- endfor %}
),

-- How many customers stand before each cut, worked out from the customers of each week.
expected_by_cut as (
    select
        cuts.top_percent,
        sum(
            cuts.top_percent * cast(floor(judging.scored_customers / 100) as int64)
            + least(mod(judging.scored_customers, 100), cuts.top_percent)
        ) as customer_weeks,
        sum(judging.scored_customers_who_bought) as all_that_bought
    from cuts
    cross join judging
    group by cuts.top_percent
),

by_cut as (
    select
        coalesce(lift.top_percent, expected_by_cut.top_percent) as top_percent,
        lift.top_percent is not null as is_in_the_table,
        expected_by_cut.top_percent is not null as is_a_cut,
        expected_by_cut.customer_weeks as expected_customer_weeks,
        expected_by_cut.all_that_bought,
        lift.customer_weeks
        {%- for order in orders %},
        lift.customer_weeks_that_bought_{{ order }},
        lift.share_of_buyers_found_{{ order }},
        lag(lift.customer_weeks_that_bought_{{ order }})
            over (order by lift.top_percent) as bought_at_the_cut_before_{{ order }}
        {%- endfor %}
    from {{ ref('propensity_lift') }} as lift
    full outer join expected_by_cut
        on lift.top_percent = expected_by_cut.top_percent
),

weekly_totals as (
    select
        sum(customers_in_top_tenth) as customers_in_top_tenth
        {%- for order in orders %},
        sum(top_tenth_customers_who_bought_{{ order }}) as bought_{{ order }}
        {%- endfor %}
    from {{ ref('propensity_lift_weekly') }}
)

select
    'propensity_lift_weekly' as result_table,
    weekly.week_start,
    cast(null as int64) as top_percent
from weekly
where not weekly.is_in_the_table
    or not weekly.is_a_judging_week
    or weekly.last_day != weekly.week_start + 6
    or weekly.scored_customers != weekly.customers_to_score
    or weekly.scored_customers_who_bought != weekly.buyers
    or weekly.customers_in_top_tenth
    != 10 * cast(floor(weekly.scored_customers / 100) as int64)
    + least(mod(weekly.scored_customers, 100), 10)
    {%- for order in orders %}
    or weekly.top_tenth_customers_who_bought_{{ order }} is null
    or weekly.top_tenth_customers_who_bought_{{ order }}
    > least(weekly.customers_in_top_tenth, weekly.scored_customers_who_bought)
    or weekly.top_tenth_customers_who_bought_{{ order }}
    < greatest(
        0,
        weekly.customers_in_top_tenth
        - (weekly.scored_customers - weekly.scored_customers_who_bought)
    )
    or (
        weekly.scored_customers_who_bought > 0
        and (
            weekly.share_of_buyers_found_{{ order }} is null
            or abs(
                weekly.share_of_buyers_found_{{ order }}
                - weekly.top_tenth_customers_who_bought_{{ order }}
                / weekly.scored_customers_who_bought
            ) > 0.000000001
        )
    )
    {%- endfor %}

union all

select
    'propensity_lift' as result_table,
    cast(null as date) as week_start,
    by_cut.top_percent
from by_cut
cross join weekly_totals
where not by_cut.is_in_the_table
    or not by_cut.is_a_cut
    or by_cut.customer_weeks != by_cut.expected_customer_weeks
    or (by_cut.top_percent = 10 and by_cut.customer_weeks != weekly_totals.customers_in_top_tenth)
    {%- for order in orders %}
    or by_cut.customer_weeks_that_bought_{{ order }} is null
    or by_cut.customer_weeks_that_bought_{{ order }} > by_cut.all_that_bought
    or by_cut.customer_weeks_that_bought_{{ order }} > by_cut.customer_weeks
    or by_cut.customer_weeks_that_bought_{{ order }} < by_cut.bought_at_the_cut_before_{{ order }}
    or (
        by_cut.top_percent = 10
        and by_cut.customer_weeks_that_bought_{{ order }} != weekly_totals.bought_{{ order }}
    )
    or (
        by_cut.top_percent = 100
        and by_cut.customer_weeks_that_bought_{{ order }} != by_cut.all_that_bought
    )
    or (
        by_cut.all_that_bought > 0
        and (
            by_cut.share_of_buyers_found_{{ order }} is null
            or abs(
                by_cut.share_of_buyers_found_{{ order }}
                - by_cut.customer_weeks_that_bought_{{ order }} / by_cut.all_that_bought
            ) > 0.000000001
        )
    )
    {%- endfor %}
