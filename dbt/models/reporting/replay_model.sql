-- Step 2.3: the model of the replay, and what it had learned from before it gave its scores.
--
-- One row. The replay takes the best model of the comparison of step 2.2, with the same
-- settings. The model learns once more, from all the weeks before the live weeks. Then it
-- gives every scored customer of the 12 live weeks a score. It is not trained again as the
-- weeks go by.
--
--   model                              the name of the model
--   models_in_the_blend                1 for a single model. 2 or 3 if it is a blend of
--                                      models.
--   first_training_week, last_training_week   the weeks it learned from, by their first days
--   training_weeks                     how many weeks that is
--   training_customer_weeks            the scored customers of those weeks, added up
--   training_customer_weeks_that_bought   how many of them bought in their week
--   customer_weeks_learned_from        how many of those rows the model learned from: all of
--                                      them, or two million drawn by chance for a slower
--                                      method. For a blend: the most that one of its models
--                                      learned from.
--   first_scored_week, last_scored_week   the weeks it gave scores for: the live weeks
--   scored_weeks                       how many weeks that is
--   scored_customer_weeks              how many scores it gave
--   scores_fingerprint                 a short code worked out from all the scores, before
--                                      the job read what happened in the live weeks. Two
--                                      runs that give the same scores give the same code.
--   run_on                             the day on which the job ran
--   version_of_...                     the versions of the libraries that built the model
--
-- The replay job writes these facts next to its scores (ml.replay_run). A check compares
-- them with the clean tables: the model learned from the weeks before the live weeks and
-- from no other, and it is the model that the comparison named.
select
    model,
    models_in_the_blend,
    first_training_week,
    last_training_week,
    cast({{ dbt.datediff('first_training_week', 'last_training_week', 'day') }} / 7 as int64) + 1
        as training_weeks,
    training_customer_weeks,
    training_customer_weeks_that_bought,
    customer_weeks_learned_from,
    first_live_week as first_scored_week,
    last_live_week as last_scored_week,
    cast({{ dbt.datediff('first_live_week', 'last_live_week', 'day') }} / 7 as int64) + 1
        as scored_weeks,
    scored_customer_weeks,
    scores_fingerprint,
    run_on,
    version_of_numpy,
    version_of_scipy,
    version_of_scikit_learn,
    version_of_lightgbm,
    version_of_xgboost_cpu
from {{ source('ml', 'replay_run') }}
