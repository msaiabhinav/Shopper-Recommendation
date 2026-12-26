-- Stage 2: how many customers can be given a score in a week, and how many of them buy?
--
-- One row per week that is predicted: the 52 weeks of year 2.
--
-- A customer is scored for a week if they bought in the 52 weeks before it. That is when
-- features_customer_week has a row for them. This table counts those customers, and for how
-- many of them the answer turned out to be "yes, bought in the week".
--
-- It also counts who is missed. Somebody who buys in the week without having bought in the
-- 52 weeks before has no row and gets no score. They are new, or back after more than a
-- year. No model that is built on purchases can find them.
--
--   scored_customers             customers with a row for the week
--   scored_customers_who_bought  how many of them bought in the week
--   share_of_scored_who_bought   the second divided by the first: how often the target is
--                                "yes" in the week
--   buying_customers             everybody who bought in the week, scored or not
--   buying_customers_not_scored  how many of those had no row
--   share_of_buyers_scored       which share of the week's buyers a model can find at best
--
-- The live weeks. is_live_week is true for the last weeks of the data. The model is judged
-- on them, so nothing about what happened in them is looked at before the replay of step
-- 2.3. In a live week the five columns about what happened in the week are left empty. How
-- many customers are scored is known on the cut-off date, so that column is always filled.
with scored as (
    select
        week_start,
        count(*) as scored_customers,
        sum(case when bought then 1 else 0 end) as scored_customers_who_bought
    from {{ ref('labels_customer_week') }}
    group by week_start
),

buyers as (
    select
        week_start,
        count(*) as buying_customers
    from {{ ref('fct_customer_week') }}
    group by week_start
),

-- The figures about what happened in the week, for the weeks in which they may be seen.
seen as (
    select
        weeks.week_start,
        weeks.is_live_week,
        scored.scored_customers,
        case when not weeks.is_live_week then scored.scored_customers_who_bought end
            as scored_customers_who_bought,
        case when not weeks.is_live_week then buyers.buying_customers end as buying_customers
    from {{ ref('int_target_weeks') }} as weeks
    inner join scored
        on weeks.week_start = scored.week_start
    inner join buyers
        on weeks.week_start = buyers.week_start
)

select
    week_start,
    week_start + 6 as last_day,
    is_live_week,
    scored_customers,
    scored_customers_who_bought,
    scored_customers_who_bought / scored_customers as share_of_scored_who_bought,
    buying_customers,
    buying_customers - scored_customers_who_bought as buying_customers_not_scored,
    scored_customers_who_bought / buying_customers as share_of_buyers_scored
from seen
