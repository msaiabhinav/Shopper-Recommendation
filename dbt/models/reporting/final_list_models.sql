-- Step 5.1, the two models behind the final list: what each of them learned from before
-- the list for the week from 23 Sep 2020 was made. One row.
--
-- Both models learned once more for this list, with the settings that were fixed in steps
-- 2.2 and 4.2, from the 40 weeks before the week of the list. Neither of these two fits
-- was ever judged: the week of the list lies after the data. The models of the same kind
-- that learned from the 40 weeks before the live weeks were judged on the 12 live weeks
-- (docs/replay.md and docs/judged_lists.md).
--
-- The purchase model, which puts the customers in order:
--
--   week_start                                the week of the list
--   purchase_model                            the best model of the comparison of step 2.2
--   purchase_model_first_training_week,       the first and the last of the weeks it
--   purchase_model_last_training_week         learned from
--   purchase_model_training_weeks             how many weeks that is
--   purchase_model_customer_weeks             how many scored customer-weeks those weeks hold
--   purchase_model_customer_weeks_that_bought in how many of them the customer bought
--   scored_customers                          how many customers got a score for the week
--                                             of the list
--   purchase_model_run_on                     the day on which the job ran, on the clock of
--                                             the machine that ran it
--
-- The product model, which puts the candidates of a customer in order:
--
--   product_model                             the kind of model
--   product_model_first_training_week,        the first and the last of the weeks it
--   product_model_last_training_week          learned from
--   product_model_training_weeks              how many weeks that is
--   product_model_customer_weeks              how many buyers those weeks hold. A customer
--                                             who bought in three weeks counts three times.
--   product_model_candidates                  how many candidates their lists had
--   product_model_candidates_bought           how many of the candidates were bought
--   product_model_candidates_learned_from     how many candidates the model learned from
--   customers_with_a_list                     how many customers got a list
--   candidates_of_the_lists                   how many candidates those lists were picked from
--   product_model_run_on                      the day on which the job ran

select
    lists_run.first_list_week as week_start,
    scores_run.model as purchase_model,
    scores_run.first_training_week as purchase_model_first_training_week,
    scores_run.last_training_week as purchase_model_last_training_week,
    cast(
        {{ dbt.datediff('scores_run.first_training_week', 'scores_run.last_training_week', 'day') }}
        / 7 as int64
    ) + 1 as purchase_model_training_weeks,
    scores_run.training_customer_weeks as purchase_model_customer_weeks,
    scores_run.training_customer_weeks_that_bought as purchase_model_customer_weeks_that_bought,
    scores_run.scored_customers,
    scores_run.run_on as purchase_model_run_on,
    lists_run.model as product_model,
    lists_run.first_training_week as product_model_first_training_week,
    lists_run.last_training_week as product_model_last_training_week,
    cast(
        {{ dbt.datediff('lists_run.first_training_week', 'lists_run.last_training_week', 'day') }}
        / 7 as int64
    ) + 1 as product_model_training_weeks,
    lists_run.training_customer_weeks as product_model_customer_weeks,
    lists_run.training_candidates as product_model_candidates,
    lists_run.training_candidates_bought as product_model_candidates_bought,
    lists_run.candidates_learned_from as product_model_candidates_learned_from,
    lists_run.lists as customers_with_a_list,
    lists_run.candidates_of_the_lists,
    lists_run.run_on as product_model_run_on
from {{ source('ml', 'final_score_run') }} as scores_run
cross join {{ source('ml', 'final_recommendation_run') }} as lists_run
