-- Stage 4, step 4.2: the model of the ranked list, and what it had learned from before it
-- put the products in order.
--
-- One row. A candidate is a pair of a customer and a product that could stand on the
-- customer's list for a week: the three sources gathered it, and it passed the filter. The
-- model learned once, from the candidates of the buyers of the weeks before the judging
-- weeks. Then it gave every candidate of every buyer of the judging weeks a chance of
-- being bought, and the twelve with the highest chance are the list.
--
--   model, trees                        the kind of model, and how many trees it has
--   first_training_week, last_training_week   the weeks it learned from, by their first days
--   training_weeks                      how many weeks that is
--   training_customer_weeks             the buyers of those weeks, added up
--   training_candidates                 the candidates of those buyers
--   training_candidates_bought          how many of those candidates the customer bought
--                                       in the week. No list can hold a product that is
--                                       not a candidate, so this is the most that a list
--                                       of any length could have found in those weeks.
--   candidates_learned_from             how many candidates the model learned from: every
--                                       one that was bought, and one in ten of the others
--   first_list_week, last_list_week     the weeks it made lists for: the judging weeks
--   list_weeks                          how many weeks that is
--   customer_weeks_with_a_list          how many lists it made: one for each buyer of each
--                                       of those weeks
--   candidates_of_the_lists             the candidates that the lists were picked from.
--                                       The job did not read which of them were bought.
--   lists_fingerprint                   a short code worked out from all the lists. Two
--                                       runs that make the same lists give the same code.
--   run_on                              the day on which the job ran
--   version_of_...                      the versions of the libraries that built the model
--
-- The what-to-show job writes these facts next to its lists (ml.recommendation_run). A
-- check compares them with the clean tables: the model learned from the weeks before the
-- judging weeks and from no other, and every buyer of a judging week has a list.
select
    model,
    trees,
    first_training_week,
    last_training_week,
    cast({{ dbt.datediff('first_training_week', 'last_training_week', 'day') }} / 7 as int64) + 1
        as training_weeks,
    training_customer_weeks,
    training_candidates,
    training_candidates_bought,
    candidates_learned_from,
    first_list_week,
    last_list_week,
    cast({{ dbt.datediff('first_list_week', 'last_list_week', 'day') }} / 7 as int64) + 1
        as list_weeks,
    lists as customer_weeks_with_a_list,
    candidates_of_the_lists,
    lists_fingerprint,
    run_on,
    version_of_numpy,
    version_of_lightgbm
from {{ source('ml', 'recommendation_run') }}
