-- The buyers that a line of customers finds in its top tenth are counted in two places: in
-- Python, by the job that compares the models (src/retail/propensity/measure.py), and in
-- SQL, for the result tables of the judging weeks (intermediate/int_customers_in_order.sql).
-- The two have to cut the line in exactly the same way, or a model and a simple rule would
-- not be measured alike.
--
-- The two simple rules need no model, so both places can count them. This check returns
-- every selection week in which the job and the SQL do not find the same number of buyers
-- for "Bought most often" or for "Bought most recently", and every week that only one of
-- the two has.
with counted_in_sql as (
    select
        week_start,
        sum(case when bought and part_by_most_often <= 10 then 1 else 0 end)
            as found_by_most_often,
        sum(case when bought and part_by_most_recent <= 10 then 1 else 0 end)
            as found_by_most_recent
    from {{ ref('int_customers_in_order') }}
    where not is_judging_week
    group by week_start
),

counted_by_the_job as (
    select
        week_start,
        max(case when candidate = 'Bought most often' then top_tenth_customers_who_bought end)
            as found_by_most_often,
        max(
            case when candidate = 'Bought most recently' then top_tenth_customers_who_bought end
        ) as found_by_most_recent
    from {{ source('ml', 'propensity_contest') }}
    where kind = 'A simple rule'
    group by week_start
)

select coalesce(counted_in_sql.week_start, counted_by_the_job.week_start) as week_start
from counted_in_sql
full outer join counted_by_the_job
    on counted_in_sql.week_start = counted_by_the_job.week_start
where counted_in_sql.week_start is null
    or counted_by_the_job.week_start is null
    or counted_by_the_job.found_by_most_often is null
    or counted_by_the_job.found_by_most_recent is null
    or counted_in_sql.found_by_most_often != counted_by_the_job.found_by_most_often
    or counted_in_sql.found_by_most_recent != counted_by_the_job.found_by_most_recent
