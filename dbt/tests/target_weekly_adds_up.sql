-- target_weekly counts, for every week that is predicted, the scored customers and how many
-- of them bought. This check returns every week in which the table cannot be right:
--
--   the week is not one of the 52 weeks of year 2, or one of those weeks is missing
--   the scored customers are not the rows of labels_customer_week for the week
--   in a week to learn from: the customers who bought are not the labels that say "bought",
--   or the buyers of the week are not those of the purchases, or the buyers without a score
--   are not the difference of the two, or a share is not between 0 and 1
--   in a live week: one of the five columns about what happened in the week is filled
--
-- It also returns a row if the live weeks are not the last weeks of the table, or not as
-- many as the setting "live_weeks" says.
with from_the_labels as (
    select
        week_start,
        count(*) as scored_customers,
        sum(case when bought then 1 else 0 end) as scored_customers_who_bought
    from {{ ref('labels_customer_week') }}
    group by week_start
),

from_the_purchases as (
    select
        week_start,
        count(distinct customer_key) as buying_customers
    from {{ ref('fct_purchases') }}
    group by week_start
),

year_2 as (
    select week_start
    from {{ ref('kpi_weekly') }}
    where data_year = 2
),

found as (
    select
        coalesce(target_weekly.week_start, year_2.week_start) as week_start,
        target_weekly.week_start is not null as is_in_the_table,
        year_2.week_start is not null as is_in_year_2,
        target_weekly.last_day,
        target_weekly.is_live_week,
        target_weekly.scored_customers,
        target_weekly.scored_customers_who_bought,
        target_weekly.share_of_scored_who_bought,
        target_weekly.buying_customers,
        target_weekly.buying_customers_not_scored,
        target_weekly.share_of_buyers_scored
    from {{ ref('target_weekly') }} as target_weekly
    full outer join year_2
        on target_weekly.week_start = year_2.week_start
)

select found.week_start
from found
left join from_the_labels
    on found.week_start = from_the_labels.week_start
left join from_the_purchases
    on found.week_start = from_the_purchases.week_start
where not found.is_in_the_table
    or not found.is_in_year_2
    or found.last_day != found.week_start + 6
    or found.is_live_week is null
    or from_the_labels.scored_customers is null
    or found.scored_customers != from_the_labels.scored_customers
    or (
        not found.is_live_week
        and (
            found.scored_customers_who_bought is null
            or found.scored_customers_who_bought != from_the_labels.scored_customers_who_bought
            or found.buying_customers is null
            or found.buying_customers != from_the_purchases.buying_customers
            or found.buying_customers_not_scored is null
            or found.buying_customers_not_scored
            != found.buying_customers - found.scored_customers_who_bought
            or found.buying_customers_not_scored < 0
            or found.share_of_scored_who_bought is null
            or found.share_of_scored_who_bought < 0
            or found.share_of_scored_who_bought > 1
            or found.share_of_buyers_scored is null
            or found.share_of_buyers_scored < 0
            or found.share_of_buyers_scored > 1
        )
    )
    or (
        found.is_live_week
        and (
            found.scored_customers_who_bought is not null
            or found.share_of_scored_who_bought is not null
            or found.buying_customers is not null
            or found.buying_customers_not_scored is not null
            or found.share_of_buyers_scored is not null
        )
    )

union all

select cast(null as date) as week_start
from (
    select
        sum(case when is_live_week then 1 else 0 end) as live_weeks,
        max(case when not is_live_week then week_start end) as last_week_to_learn_from,
        min(case when is_live_week then week_start end) as first_live_week
    from {{ ref('target_weekly') }}
) as counted
where live_weeks != {{ var('live_weeks') }}
    or last_week_to_learn_from >= first_live_week
