-- ml.propensity_scored_weeks says, for every week that was scored, which model gave the
-- scores and which weeks it had learned from. The rule of the project is that a model is
-- judged on weeks it has never seen. This check returns every week for which that cannot
-- be shown:
--
--   a judging week has no row, or a week that is not a judging week has one
--   the model did not learn from exactly the weeks before the judging weeks: the first
--   training week to the last selection week
--   the customers of those weeks, or how many of them bought, are not what target_weekly
--   counts from the clean tables
--   the model learned from more rows than those weeks hold, or from none
--   the scored customers of the week are not those of target_weekly
--   the model is not the one that the last run named as the best
--
-- It also returns a row if the weeks do not all name the same model and the same code of
-- the scores, or if there is not exactly one row about the last run.
with weeks as (
    select
        weeks.week_start,
        weeks.is_training_week,
        weeks.is_selection_week,
        weeks.is_judging_week,
        target_weekly.scored_customers,
        target_weekly.scored_customers_who_bought
    from {{ ref('int_target_weeks') }} as weeks
    inner join {{ ref('target_weekly') }} as target_weekly
        on weeks.week_start = target_weekly.week_start
),

-- What the best model may learn from: every training week and every selection week.
allowed as (
    select
        min(week_start) as first_week,
        max(week_start) as last_week,
        sum(scored_customers) as customer_weeks,
        sum(scored_customers_who_bought) as customer_weeks_that_bought
    from weeks
    where is_training_week or is_selection_week
),

judging as (
    select
        week_start,
        scored_customers
    from weeks
    where is_judging_week
),

last_run as (
    select
        count(*) as run_rows,
        min(best_candidate) as best_candidate
    from {{ source('ml', 'propensity_run') }}
),

found as (
    select
        coalesce(scored.week_start, judging.week_start) as week_start,
        scored.week_start is not null as is_in_the_table,
        judging.week_start is not null as is_a_judging_week,
        judging.scored_customers as customers_to_score,
        scored.model,
        scored.models_in_the_blend,
        scored.first_training_week,
        scored.last_training_week,
        scored.training_customer_weeks,
        scored.training_customer_weeks_that_bought,
        scored.customer_weeks_learned_from,
        scored.scored_customers
    from {{ source('ml', 'propensity_scored_weeks') }} as scored
    full outer join judging
        on scored.week_start = judging.week_start
)

select found.week_start
from found
cross join allowed
cross join last_run
where not found.is_in_the_table
    or not found.is_a_judging_week
    or found.scored_customers != found.customers_to_score
    or found.first_training_week != allowed.first_week
    or found.last_training_week != allowed.last_week
    or found.last_training_week >= found.week_start
    or found.training_customer_weeks != allowed.customer_weeks
    or found.training_customer_weeks_that_bought != allowed.customer_weeks_that_bought
    or found.customer_weeks_learned_from < 1
    or found.customer_weeks_learned_from > found.training_customer_weeks
    or found.models_in_the_blend < 1
    or found.models_in_the_blend > 3
    or last_run.best_candidate is null
    or found.model != last_run.best_candidate

union all

select cast(null as date) as week_start
from (
    select
        count(distinct model) as models,
        count(distinct scores_fingerprint) as codes
    from {{ source('ml', 'propensity_scored_weeks') }}
) as counted
cross join last_run
where counted.models != 1
    or counted.codes != 1
    or last_run.run_rows != 1
