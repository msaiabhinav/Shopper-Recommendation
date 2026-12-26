-- The replay of step 2.3 is counted in two places: in Python, by the job that gave the
-- scores (src/retail/replay/live_weeks.py writes ml.evaluation_weekly), and in SQL, for the
-- result table of the live weeks (reporting/replay_weekly.sql). The two have to put the
-- customers in a line and cut the line in exactly the same way.
--
-- This check returns every live week and line for which the two do not agree:
--
--   the job or the SQL has a week or a line that the other one lacks, or the job has a
--   week and line twice
--   the scored customers, the scored customers who bought, all buyers of the week, the
--   customers in the top tenth or the buyers in the top tenth are not the same number
--   line 1 is not the line of the model of the replay, or lines 2 and 3 are not the two
--   simple rules
--   the buyers that the model expected are not its scores added up: over all scored
--   customers of the week as ml.replay_scores holds them, and over its top tenth
--   a simple rule has a sum of scores, although it gives an order and no chance
{%- set orders = ['model', 'most_often', 'most_recent'] %}

with counted_in_sql as (
    {% for order in orders -%}
    select
        week_start,
        {{ loop.index }} as line_order,
        scored_customers,
        scored_customers_who_bought,
        buying_customers,
        customers_in_top_tenth,
        top_tenth_customers_who_bought_{{ order }} as top_tenth_customers_who_bought,
        scored_customers_expected_to_buy,
        top_tenth_customers_expected_to_buy
    from {{ ref('replay_weekly') }}
    {% if not loop.last %}union all
    {% endif %}
    {%- endfor %}
),

counted_by_the_job as (
    select
        week_start,
        line_order,
        count(*) as how_often,
        min(line_name) as line_name,
        min(kind) as kind,
        min(scored_customers) as scored_customers,
        min(scored_customers_who_bought) as scored_customers_who_bought,
        min(buying_customers) as buying_customers,
        min(customers_in_top_tenth) as customers_in_top_tenth,
        min(top_tenth_customers_who_bought) as top_tenth_customers_who_bought,
        min(sum_of_scores_in_millionths) as sum_of_scores_in_millionths,
        min(top_tenth_sum_of_scores_in_millionths) as top_tenth_sum_of_scores_in_millionths
    from {{ source('ml', 'evaluation_weekly') }}
    group by week_start, line_order
),

-- The scores themselves, added up once more for every week.
scores as (
    select
        week_start,
        sum(score_in_millionths) as sum_of_scores_in_millionths
    from {{ source('ml', 'replay_scores') }}
    group by week_start
),

the_run as (
    select min(model) as model
    from {{ source('ml', 'replay_run') }}
),

compared as (
    select
        coalesce(in_sql.week_start, by_job.week_start) as week_start,
        coalesce(in_sql.line_order, by_job.line_order) as line_order,
        in_sql.week_start is not null as is_counted_in_sql,
        by_job.week_start is not null as is_counted_by_the_job,
        by_job.how_often,
        by_job.line_name,
        by_job.kind,
        by_job.scored_customers as job_scored_customers,
        by_job.scored_customers_who_bought as job_scored_customers_who_bought,
        by_job.buying_customers as job_buying_customers,
        by_job.customers_in_top_tenth as job_customers_in_top_tenth,
        by_job.top_tenth_customers_who_bought as job_top_tenth_customers_who_bought,
        by_job.sum_of_scores_in_millionths,
        by_job.top_tenth_sum_of_scores_in_millionths,
        in_sql.scored_customers,
        in_sql.scored_customers_who_bought,
        in_sql.buying_customers,
        in_sql.customers_in_top_tenth,
        in_sql.top_tenth_customers_who_bought,
        in_sql.scored_customers_expected_to_buy,
        in_sql.top_tenth_customers_expected_to_buy
    from counted_in_sql as in_sql
    full outer join counted_by_the_job as by_job
        on in_sql.week_start = by_job.week_start
        and in_sql.line_order = by_job.line_order
)

select
    compared.week_start,
    compared.line_order
from compared
left join scores
    on compared.week_start = scores.week_start
cross join the_run
where not compared.is_counted_in_sql
    or not compared.is_counted_by_the_job
    or compared.how_often != 1
    or compared.job_scored_customers != compared.scored_customers
    or compared.job_scored_customers_who_bought != compared.scored_customers_who_bought
    or compared.job_buying_customers != compared.buying_customers
    or compared.job_customers_in_top_tenth != compared.customers_in_top_tenth
    or compared.job_top_tenth_customers_who_bought != compared.top_tenth_customers_who_bought
    or (
        compared.line_order = 1
        and (
            the_run.model is null
            or compared.line_name != the_run.model
            or compared.kind not in ('A single model', 'A blend of models')
            or compared.sum_of_scores_in_millionths is null
            or compared.top_tenth_sum_of_scores_in_millionths is null
            or scores.sum_of_scores_in_millionths is null
            or compared.sum_of_scores_in_millionths != scores.sum_of_scores_in_millionths
            or cast(floor((compared.sum_of_scores_in_millionths + 500000) / 1000000) as int64)
            != compared.scored_customers_expected_to_buy
            or cast(
                floor((compared.top_tenth_sum_of_scores_in_millionths + 500000) / 1000000)
                as int64
            ) != compared.top_tenth_customers_expected_to_buy
        )
    )
    or (
        compared.line_order = 2
        and (compared.line_name != 'Bought most often' or compared.kind != 'A simple rule')
    )
    or (
        compared.line_order = 3
        and (compared.line_name != 'Bought most recently' or compared.kind != 'A simple rule')
    )
    or (
        compared.line_order != 1
        and (
            compared.sum_of_scores_in_millionths is not null
            or compared.top_tenth_sum_of_scores_in_millionths is not null
        )
    )
