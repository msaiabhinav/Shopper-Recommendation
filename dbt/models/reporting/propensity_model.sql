-- Step 2.2: the best model, and what it had learned from before it gave its scores.
--
-- One row. After the comparison, the best model learned once more, from the training weeks
-- and the selection weeks together. Then it gave every scored customer of the judging weeks
-- a score.
--
--   model                              the name of the best model
--   models_in_the_blend                1 for a single model. 2 or 3 if the best one is a
--                                      blend of models.
--   first_training_week, last_training_week   the weeks it learned from, by their first days
--   training_weeks                     how many weeks that is
--   training_customer_weeks            the scored customers of those weeks, added up
--   training_customer_weeks_that_bought   how many of them bought in their week
--   customer_weeks_learned_from        how many of those rows the model learned from: all of
--                                      them, or two million drawn by chance for a slower
--                                      method. For a blend: the most that one of its models
--                                      learned from.
--   first_scored_week, last_scored_week   the weeks it gave scores for: the judging weeks
--   scored_weeks                       how many weeks that is
--   scored_customer_weeks              how many scores it gave
--   scores_fingerprint                 a short code worked out from all the scores. Two runs
--                                      that give the same scores give the same code.
--   run_on                             the day on which the job ran
--   version_of_...                     the versions of the libraries that built the models
--
-- The job that compares the models writes these facts next to its scores
-- (ml.propensity_scored_weeks and ml.propensity_run). A check compares them with the clean
-- tables: the model learned from the weeks before the judging weeks and from no other.
with scored as (
    select
        model,
        models_in_the_blend,
        first_training_week,
        last_training_week,
        training_customer_weeks,
        training_customer_weeks_that_bought,
        customer_weeks_learned_from,
        scores_fingerprint,
        min(week_start) as first_scored_week,
        max(week_start) as last_scored_week,
        count(*) as scored_weeks,
        sum(scored_customers) as scored_customer_weeks
    from {{ source('ml', 'propensity_scored_weeks') }}
    group by
        model,
        models_in_the_blend,
        first_training_week,
        last_training_week,
        training_customer_weeks,
        training_customer_weeks_that_bought,
        customer_weeks_learned_from,
        scores_fingerprint
)

select
    scored.model,
    scored.models_in_the_blend,
    scored.first_training_week,
    scored.last_training_week,
    cast(
        {{ dbt.datediff('scored.first_training_week', 'scored.last_training_week', 'day') }} / 7
        as int64
    ) + 1 as training_weeks,
    scored.training_customer_weeks,
    scored.training_customer_weeks_that_bought,
    scored.customer_weeks_learned_from,
    scored.first_scored_week,
    scored.last_scored_week,
    scored.scored_weeks,
    scored.scored_customer_weeks,
    scored.scores_fingerprint,
    last_run.run_on,
    last_run.version_of_numpy,
    last_run.version_of_scipy,
    last_run.version_of_scikit_learn,
    last_run.version_of_lightgbm,
    last_run.version_of_xgboost_cpu
from scored
cross join {{ source('ml', 'propensity_run') }} as last_run
