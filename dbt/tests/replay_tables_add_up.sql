-- replay_weekly and replay_model are the result tables of the replay of step 2.3. This
-- check returns a row for every figure that cannot be right.
--
-- replay_weekly, one row per live week:
--
--   a live week is missing, or a week is not a live week
--   the scored customers are not those of target_weekly
--   all buyers and all pieces of the week are not those of the weekly sales of step 1.2
--   (kpi_weekly), or the spend is further from it than rounding can explain
--   more scored customers bought than have a score or than bought at all
--   the top tenth does not hold the first ten of 100 equal parts of the customers
--   a line finds more buyers than the top tenth has customers or the week has buyers with a
--   score, or fewer than there have to be
--   a share is not the buyers found divided by all buyers, or by the buyers with a score
--   the model expects fewer buyers than none, more than there are customers, or more in its
--   top tenth than in the whole line
--   the top tenth bought more pieces or spent more than the whole week holds, or fewer
--   pieces than it has buyers
--   a share of the pieces or of the spend is not the top tenth divided by the week
--
-- replay_model, one row:
--
--   there is not exactly one row
--   the weeks it gave scores for are not the live weeks, or the weeks it learned from are
--   not all the weeks before them
--   the number of scores is not the scored customers of replay_weekly added up
{%- set orders = ['model', 'most_often', 'most_recent'] %}

with live as (
    select
        weeks.week_start,
        target_weekly.scored_customers,
        kpi_weekly.buying_customers,
        kpi_weekly.pieces,
        kpi_weekly.spend
    from {{ ref('int_target_weeks') }} as weeks
    inner join {{ ref('target_weekly') }} as target_weekly
        on weeks.week_start = target_weekly.week_start
    inner join {{ ref('kpi_weekly') }} as kpi_weekly
        on weeks.week_start = kpi_weekly.week_start
    where weeks.is_live_week
),

weekly as (
    select
        coalesce(replay.week_start, live.week_start) as week_start,
        replay.week_start is not null as is_in_the_table,
        live.week_start is not null as is_a_live_week,
        live.scored_customers as customers_to_score,
        live.buying_customers as all_buyers,
        live.pieces as all_pieces,
        live.spend as all_spend,
        replay.last_day,
        replay.scored_customers,
        replay.scored_customers_who_bought,
        replay.buying_customers,
        replay.buying_customers_not_scored,
        replay.customers_in_top_tenth,
        replay.scored_customers_expected_to_buy,
        replay.top_tenth_customers_expected_to_buy,
        replay.pieces,
        replay.spend
        {%- for order in orders %},
        replay.top_tenth_customers_who_bought_{{ order }},
        replay.share_of_all_buyers_found_{{ order }},
        replay.share_of_scored_buyers_found_{{ order }},
        replay.top_tenth_pieces_{{ order }},
        replay.share_of_pieces_{{ order }},
        replay.top_tenth_spend_{{ order }},
        replay.share_of_spend_{{ order }}
        {%- endfor %}
    from {{ ref('replay_weekly') }} as replay
    full outer join live
        on replay.week_start = live.week_start
),

weeks as (
    select
        sum(case when is_live_week then 1 else 0 end) as live_weeks,
        sum(case when is_live_week then 0 else 1 end) as weeks_before,
        min(case when is_live_week then week_start end) as first_live_week,
        max(case when is_live_week then week_start end) as last_live_week,
        min(case when not is_live_week then week_start end) as first_week_before,
        max(case when not is_live_week then week_start end) as last_week_before
    from {{ ref('int_target_weeks') }}
),

weekly_totals as (
    select sum(scored_customers) as scored_customers
    from {{ ref('replay_weekly') }}
)

select
    'replay_weekly' as result_table,
    weekly.week_start
from weekly
where not weekly.is_in_the_table
    or not weekly.is_a_live_week
    or weekly.last_day != weekly.week_start + 6
    or weekly.scored_customers != weekly.customers_to_score
    or weekly.buying_customers != weekly.all_buyers
    or weekly.pieces != weekly.all_pieces
    -- The spend here is added up from prices rounded to a billionth of a price unit, the
    -- spend of kpi_weekly from the prices as they are. Each piece can differ by half a
    -- billionth at most.
    or abs(weekly.spend - weekly.all_spend) > weekly.pieces * 0.000000001
    or weekly.scored_customers_who_bought is null
    or weekly.scored_customers_who_bought < 0
    or weekly.scored_customers_who_bought > weekly.scored_customers
    or weekly.scored_customers_who_bought > weekly.buying_customers
    or weekly.buying_customers_not_scored
    != weekly.buying_customers - weekly.scored_customers_who_bought
    or weekly.customers_in_top_tenth
    != 10 * cast(floor(weekly.scored_customers / 100) as int64)
    + least(mod(weekly.scored_customers, 100), 10)
    or weekly.scored_customers_expected_to_buy is null
    or weekly.scored_customers_expected_to_buy < 0
    or weekly.scored_customers_expected_to_buy > weekly.scored_customers
    or weekly.top_tenth_customers_expected_to_buy is null
    or weekly.top_tenth_customers_expected_to_buy < 0
    or weekly.top_tenth_customers_expected_to_buy > weekly.customers_in_top_tenth
    or weekly.top_tenth_customers_expected_to_buy > weekly.scored_customers_expected_to_buy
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
        weekly.buying_customers > 0
        and (
            weekly.share_of_all_buyers_found_{{ order }} is null
            or abs(
                weekly.share_of_all_buyers_found_{{ order }}
                - weekly.top_tenth_customers_who_bought_{{ order }} / weekly.buying_customers
            ) > 0.000000001
        )
    )
    or (
        weekly.scored_customers_who_bought > 0
        and (
            weekly.share_of_scored_buyers_found_{{ order }} is null
            or abs(
                weekly.share_of_scored_buyers_found_{{ order }}
                - weekly.top_tenth_customers_who_bought_{{ order }}
                / weekly.scored_customers_who_bought
            ) > 0.000000001
        )
    )
    or weekly.top_tenth_pieces_{{ order }} is null
    or weekly.top_tenth_pieces_{{ order }} > weekly.pieces
    or weekly.top_tenth_pieces_{{ order }} < weekly.top_tenth_customers_who_bought_{{ order }}
    or weekly.top_tenth_spend_{{ order }} is null
    or weekly.top_tenth_spend_{{ order }} < 0
    or weekly.top_tenth_spend_{{ order }} > weekly.spend
    or (
        weekly.pieces > 0
        and (
            weekly.share_of_pieces_{{ order }} is null
            or abs(
                weekly.share_of_pieces_{{ order }}
                - weekly.top_tenth_pieces_{{ order }} / weekly.pieces
            ) > 0.000000001
        )
    )
    or (
        weekly.spend > 0
        and (
            weekly.share_of_spend_{{ order }} is null
            or abs(
                weekly.share_of_spend_{{ order }}
                - weekly.top_tenth_spend_{{ order }} / weekly.spend
            ) > 0.000000001
        )
    )
    {%- endfor %}

union all

select
    'replay_model' as result_table,
    cast(null as date) as week_start
from (
    select
        count(*) as model_rows,
        min(training_weeks) as training_weeks,
        min(first_training_week) as first_training_week,
        min(last_training_week) as last_training_week,
        min(scored_weeks) as scored_weeks,
        min(first_scored_week) as first_scored_week,
        min(last_scored_week) as last_scored_week,
        min(scored_customer_weeks) as scored_customer_weeks
    from {{ ref('replay_model') }}
) as about_the_model
cross join weeks
cross join weekly_totals
where about_the_model.model_rows != 1
    or about_the_model.training_weeks != weeks.weeks_before
    or about_the_model.first_training_week != weeks.first_week_before
    or about_the_model.last_training_week != weeks.last_week_before
    or about_the_model.scored_weeks != weeks.live_weeks
    or about_the_model.first_scored_week != weeks.first_live_week
    or about_the_model.last_scored_week != weeks.last_live_week
    or about_the_model.scored_customer_weeks != weekly_totals.scored_customers
