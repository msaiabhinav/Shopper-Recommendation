-- Two tables of ml say what the two models behind the final list learned from (step 5.1):
-- final_score_run for the purchase model, which puts the customers in order, and
-- final_recommendation_run for the product model, which makes their lists. Every model
-- input uses only data from before its cut-off date, and the cut-off date of the final list
-- is the first day of its week. This check returns a row if that cannot be shown:
--
--   there is not exactly one row about each of the two runs
--   a model did not learn from exactly the weeks that the rules of the step name: the
--     {{ var('final_models_learn_from_weeks') }} weeks before the week of the list
--     (the setting "final_models_learn_from_weeks")
--   the week of the scores or of the lists is not the week of the final list
--   the purchase model is not the best model of the comparison of step 2.2, or its number
--     of models in the blend is not the one the comparison names
--   the customer-weeks that the purchase model learned from are not the scored customers
--     of those weeks (labels_customer_week), or the ones that bought are not
--   the purchase model learned from more rows than there were, or from none
--   the scored customers are not the rows of ml.final_scores, or not the customers who
--     bought in the 52 weeks before the week of the list
--   the buyers that the product model learned from are not the customers of
--     fct_customer_week for those weeks
--   the lists are not the rows of ml.final_recommendations, or not the customers who
--     bought in the 52 weeks before the week of the list
--   the product model learned from more candidates than there were, from fewer than were
--     bought, or from none, or more candidates were bought than the buyers bought products
--   a customer has more candidates than the three sources can bring: 24 own products, 24
--     bought together and 12 best-sellers
--   the lists hold more products than there were candidates to pick from
{%- set most_candidates -%}
    (
        {{ var('ranked_own_products') }}
        + {{ var('ranked_together_products') }}
        + {{ var('list_places') }}
    )
{%- endset %}

with the_weeks as (
    select
        week_start as list_week,
        week_start - {{ 7 * var('final_models_learn_from_weeks') }} as first_week,
        week_start - 7 as last_week,
        -- The 52 weeks before the week of the list, in days.
        week_start - 364 as first_day_of_the_year_before
    from {{ ref('int_final_list_weeks') }}
),

scored as (
    select
        count(*) as customer_weeks,
        coalesce(sum(case when labels.bought then 1 else 0 end), 0)
            as customer_weeks_that_bought
    from {{ ref('labels_customer_week') }} as labels
    inner join the_weeks
        on labels.week_start >= the_weeks.first_week
        and labels.week_start <= the_weeks.last_week
),

buyers as (
    select
        count(*) as customer_weeks,
        coalesce(sum(bought.different_articles), 0) as bought_products
    from {{ ref('fct_customer_week') }} as bought
    inner join the_weeks
        on bought.week_start >= the_weeks.first_week
        and bought.week_start <= the_weeks.last_week
),

on_the_list as (
    select count(distinct bought.customer_key) as customers
    from {{ ref('fct_customer_week') }} as bought
    inner join the_weeks
        on bought.week_start >= the_weeks.first_day_of_the_year_before
        and bought.week_start < the_weeks.list_week
),

scores as (
    select count(*) as scores
    from {{ source('ml', 'final_scores') }}
),

lists as (
    select count(*) as lists
    from {{ source('ml', 'final_recommendations') }}
),

products_on_the_lists as (
    select count(*) as products
    from {{ ref('int_final_list_places') }}
),

comparison as (
    select
        count(*) as run_rows,
        min(best_candidate) as best_candidate
    from {{ source('ml', 'propensity_run') }}
),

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

select
    'the purchase model' as which_model,
    run.model
from {{ source('ml', 'final_score_run') }} as run
cross join the_weeks
cross join scored
cross join on_the_list
cross join scores
cross join comparison
cross join named
where comparison.run_rows != 1
    or comparison.best_candidate is null
    or run.model != comparison.best_candidate
    or named.best_models != 1
    or run.models_in_the_blend != named.models_in_the_blend
    or run.first_training_week != the_weeks.first_week
    or run.last_training_week != the_weeks.last_week
    or run.last_training_week >= run.list_week
    or run.list_week != the_weeks.list_week
    or run.training_customer_weeks != scored.customer_weeks
    or run.training_customer_weeks_that_bought != scored.customer_weeks_that_bought
    or run.customer_weeks_learned_from < 1
    or run.customer_weeks_learned_from > run.training_customer_weeks
    or run.scored_customers != scores.scores
    or run.scored_customers != on_the_list.customers

union all

select
    'the product model' as which_model,
    run.model
from {{ source('ml', 'final_recommendation_run') }} as run
cross join the_weeks
cross join buyers
cross join on_the_list
cross join lists
cross join products_on_the_lists
where run.first_training_week != the_weeks.first_week
    or run.last_training_week != the_weeks.last_week
    or run.last_training_week >= run.first_list_week
    or run.first_list_week != the_weeks.list_week
    or run.last_list_week != the_weeks.list_week
    or run.training_customer_weeks != buyers.customer_weeks
    or run.lists != lists.lists
    or run.lists != on_the_list.customers
    or run.candidates_learned_from < 1
    or run.candidates_learned_from > run.training_candidates
    or run.training_candidates_bought > run.candidates_learned_from
    or run.training_candidates_bought > buyers.bought_products
    or run.training_candidates > run.training_customer_weeks * {{ most_candidates }}
    or run.candidates_of_the_lists > run.lists * {{ most_candidates }}
    or run.candidates_of_the_lists < products_on_the_lists.products
    or run.trees < 1

union all

select
    'the purchase model' as which_model,
    cast(null as string) as model
from (
    select count(*) as run_rows
    from {{ source('ml', 'final_score_run') }}
) as counted
where counted.run_rows != 1

union all

select
    'the product model' as which_model,
    cast(null as string) as model
from (
    select count(*) as run_rows
    from {{ source('ml', 'final_recommendation_run') }}
) as counted
where counted.run_rows != 1
