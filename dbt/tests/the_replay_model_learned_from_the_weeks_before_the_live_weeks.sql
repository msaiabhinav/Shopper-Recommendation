-- ml.replay_run says which model gave the scores of the live weeks and which weeks it had
-- learned from (step 2.3). The rule of the project is that a model is judged on weeks it has
-- never seen, and the replay may not pick a model of its own. This check returns a row if
-- that cannot be shown:
--
--   there is not exactly one row about the run of the replay, or about the run of the
--   comparison
--   the model is not the one that the comparison of step 2.2 named as the best, or it does
--   not hold as many models as the comparison says
--   the model did not learn from exactly the weeks before the live weeks: the first
--   training week to the last judging week
--   the customers of those weeks, or how many of them bought, are not what target_weekly
--   counts from the clean tables
--   the model learned from more rows than those weeks hold, or from none
--   the weeks that were scored are not exactly the live weeks
--   the number of scores is not the number of scored customers of the live weeks, or not
--   the number of rows of ml.replay_scores
with weeks as (
    select
        weeks.week_start,
        weeks.is_live_week,
        target_weekly.scored_customers,
        target_weekly.scored_customers_who_bought
    from {{ ref('int_target_weeks') }} as weeks
    inner join {{ ref('target_weekly') }} as target_weekly
        on weeks.week_start = target_weekly.week_start
),

-- What the model may learn from: every week before the live weeks.
allowed as (
    select
        min(week_start) as first_week,
        max(week_start) as last_week,
        sum(scored_customers) as customer_weeks,
        sum(scored_customers_who_bought) as customer_weeks_that_bought
    from weeks
    where not is_live_week
),

live as (
    select
        min(week_start) as first_week,
        max(week_start) as last_week,
        sum(scored_customers) as customer_weeks
    from weeks
    where is_live_week
),

scores as (
    select count(*) as scores
    from {{ source('ml', 'replay_scores') }}
),

-- What the comparison of step 2.2 says about its best model.
comparison as (
    select
        count(*) as run_rows,
        min(best_candidate) as best_candidate
    from {{ source('ml', 'propensity_run') }}
),

-- A blend names the two or three models that it averages. A single model names none.
named as (
    select
        count(distinct candidate) as best_models,
        max(
            greatest(
                1,
                case when member_1 is not null then 1 else 0 end
                + case when member_2 is not null then 1 else 0 end
                + case when member_3 is not null then 1 else 0 end
            )
        ) as models_in_the_blend
    from {{ source('ml', 'propensity_contest') }}
    where is_the_best
)

select replay.model
from {{ source('ml', 'replay_run') }} as replay
cross join allowed
cross join live
cross join scores
cross join comparison
cross join named
where comparison.run_rows != 1
    or comparison.best_candidate is null
    or replay.model != comparison.best_candidate
    or named.best_models != 1
    or replay.models_in_the_blend != named.models_in_the_blend
    or replay.first_training_week != allowed.first_week
    or replay.last_training_week != allowed.last_week
    or replay.last_training_week >= replay.first_live_week
    or replay.training_customer_weeks != allowed.customer_weeks
    or replay.training_customer_weeks_that_bought != allowed.customer_weeks_that_bought
    or replay.customer_weeks_learned_from < 1
    or replay.customer_weeks_learned_from > replay.training_customer_weeks
    or replay.first_live_week != live.first_week
    or replay.last_live_week != live.last_week
    or replay.scored_customer_weeks != live.customer_weeks
    or replay.scored_customer_weeks != scores.scores

union all

select cast(null as string) as model
from (
    select count(*) as run_rows
    from {{ source('ml', 'replay_run') }}
) as counted
where counted.run_rows != 1
