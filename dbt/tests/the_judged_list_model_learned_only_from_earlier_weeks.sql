-- ml.replay_recommendation_run says what the model behind the ranked lists of the live
-- weeks learned from and which weeks it made lists for (step 4.3). The rule of the project
-- is that a model is judged on weeks it has not learned from. This check returns a row if
-- that cannot be shown:
--
--   there is not exactly one row about the run
--   the model did not learn from exactly the weeks that the rules of the step name. With
--   the setting "judged_model_learns_from_all_weeks_before" switched on, those are all 40
--   weeks before the live weeks. With it switched off, they are the 28 weeks that the
--   model of step 4.2 learned from: the training weeks and the selection weeks of stage 2.
--   the weeks of the lists are not exactly the live weeks
--   the buyers of the weeks to learn from are not the customers of fct_customer_week for
--   those weeks, or the lists are not the buyers of the live weeks, or not the rows of
--   ml.replay_recommendations
--   the model learned from more candidates than there were, from fewer than were bought,
--   or from none
--   more candidates were bought than the buyers bought products in those weeks
--   a buyer has more candidates than the three sources can bring: 24 own products, 24
--   bought together and 12 best-sellers
--   the lists hold more products than there were candidates to pick from
with weeks as (
    select
        week_start,
        {% if var('judged_model_learns_from_all_weeks_before') -%}
        not is_live_week
        {%- else -%}
        is_training_week or is_selection_week
        {%- endif %} as is_a_week_to_learn_from,
        is_live_week
    from {{ ref('int_target_weeks') }}
),

to_learn_from as (
    select
        min(week_start) as first_week,
        max(week_start) as last_week
    from weeks
    where is_a_week_to_learn_from
),

of_the_lists as (
    select
        min(week_start) as first_week,
        max(week_start) as last_week
    from weeks
    where is_live_week
),

buyers as (
    select
        coalesce(sum(case when weeks.is_a_week_to_learn_from then 1 else 0 end), 0)
            as training_customer_weeks,
        coalesce(
            sum(case when weeks.is_a_week_to_learn_from then bought.different_articles else 0 end),
            0
        ) as training_bought_products,
        coalesce(sum(case when weeks.is_live_week then 1 else 0 end), 0)
            as buyers_of_the_live_weeks
    from {{ ref('fct_customer_week') }} as bought
    inner join weeks
        on bought.week_start = weeks.week_start
),

lists as (
    select count(*) as lists
    from {{ source('ml', 'replay_recommendations') }}
),

products_on_the_lists as (
    select count(*) as products
    from {{ ref('int_judged_ranked_lists') }}
)

select run.model
from {{ source('ml', 'replay_recommendation_run') }} as run
cross join to_learn_from
cross join of_the_lists
cross join buyers
cross join lists
cross join products_on_the_lists
where run.first_training_week != to_learn_from.first_week
    or run.last_training_week != to_learn_from.last_week
    or run.last_training_week >= run.first_list_week
    or run.first_list_week != of_the_lists.first_week
    or run.last_list_week != of_the_lists.last_week
    or run.training_customer_weeks != buyers.training_customer_weeks
    or run.lists != buyers.buyers_of_the_live_weeks
    or run.lists != lists.lists
    or run.candidates_learned_from < 1
    or run.candidates_learned_from > run.training_candidates
    or run.training_candidates_bought > run.candidates_learned_from
    or run.training_candidates_bought > buyers.training_bought_products
    or run.training_candidates
    > run.training_customer_weeks
    * (
        {{ var('ranked_own_products') }}
        + {{ var('ranked_together_products') }}
        + {{ var('list_places') }}
    )
    or run.candidates_of_the_lists
    > run.lists
    * (
        {{ var('ranked_own_products') }}
        + {{ var('ranked_together_products') }}
        + {{ var('list_places') }}
    )
    or run.candidates_of_the_lists < products_on_the_lists.products
    or run.trees < 1

union all

select cast(null as string) as model
from (
    select count(*) as run_rows
    from {{ source('ml', 'replay_recommendation_run') }}
) as counted
where counted.run_rows != 1
