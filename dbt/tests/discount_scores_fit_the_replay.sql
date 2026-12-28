-- The discount score of step 3.3 is given to the scored customers of the live weeks, and
-- its test reads who of them bought. The replay of step 2.3 counted the same customers and
-- the same buyers (replay_weekly). This check returns every live week in which the two
-- steps do not agree:
--
--   fct_discount_scores does not have as many rows as the week has scored customers
--   the scored customers with a row in fct_discount_outcomes are not as many as the scored
--   customers who bought in the week
--   one of the two has a week that the other lacks
--
-- So the two pass lines of the discount score are judged on exactly the customers and the
-- buyers on which the purchase model was judged.
with counted as (
    select
        scores.week_start,
        count(*) as scored_customers,
        sum(case when outcomes.customer_key is null then 0 else 1 end)
            as scored_customers_who_bought
    from {{ ref('fct_discount_scores') }} as scores
    left join {{ ref('fct_discount_outcomes') }} as outcomes
        on scores.week_start = outcomes.week_start
        and scores.customer_key = outcomes.customer_key
    group by scores.week_start
),

replay as (
    select
        week_start,
        scored_customers,
        scored_customers_who_bought
    from {{ ref('replay_weekly') }}
)

select coalesce(counted.week_start, replay.week_start) as week_start
from counted
full outer join replay
    on counted.week_start = replay.week_start
where counted.week_start is null
    or replay.week_start is null
    or counted.scored_customers != replay.scored_customers
    or counted.scored_customers_who_bought != replay.scored_customers_who_bought
