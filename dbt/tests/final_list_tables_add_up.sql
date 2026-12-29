-- The six result tables of the final list (step 5.1) are counted here a second time, from
-- the stored list and in plain arithmetic, without the macros that the tables use for the
-- answers. A result table leaves a count of 1 to 9 customers empty, together with the
-- figures that rest on it. So every figure is compared in two ways at once: it has to be
-- empty exactly when it may not be said, and right when it may (the two helpers of
-- macros/compare_with_a_second_count.sql).
--
-- The check returns a row for every row of a result table that is missing, is there more
-- than once, should not be there, or holds a figure that differs from this second count:
--
--   final_list_totals         the one row about the whole list
--   final_list_by_group       one row for each of the eight customer groups
--   final_list_by_note        one row for each of the four notes
--   final_list_by_knowledge   one row for each of the three levels of "how much we know"
--   final_list_by_source      one row for each of the three sources at each of the places
--   final_list_models         the one row about the two models, against the two tables of
--                             ml that the jobs wrote about their runs
{%- set yes_from = var('discount_yes_from_score') %}
{%- set high_from = var('discount_part_is_high_from') %}
{%- set known_high = var('discount_known_high_from_pieces') %}
{%- set known_medium = var('discount_known_medium_from_pieces') %}
{%- set list_shown = count_may_be_shown('expected.customers') %}

with answered as (
    select
        week_start,
        customer_key,
        group_order,
        in_top_tenth,
        part_1 < {{ high_from }} as has_a_high_chance,
        part_1 * part_2 >= {{ 100 * yes_from }} as is_yes,
        case
            when part_1 * part_2 >= {{ 100 * yes_from }} then 1
            when part_2 >= {{ high_from }} then 2
            when part_1 >= {{ high_from }} then 4
            else 3
        end as note_order,
        case
            when pieces_last_52 >= {{ known_high }} then 1
            when pieces_last_52 >= {{ known_medium }} then 2
            else 3
        end as knowledge_order,
        sources
    from {{ ref('fct_final_list') }}
),

everybody as (
    select count(*) as customers_of_the_list
    from answered
),

-- The one row about the whole list.
totals_counted as (
    select
        week_start,
        count(*) as customers,
        sum(case when in_top_tenth then 1 else 0 end) as customers_in_top_tenth,
        sum(case when has_a_high_chance then 1 else 0 end) as customers_with_a_high_chance,
        sum(case when is_yes then 1 else 0 end) as customers_with_a_yes,
        sum(case when in_top_tenth or is_yes then 1 else 0 end) as customers_to_look_up
    from answered
    group by week_start
),

places_counted as (
    select
        week_start,
        count(*) as products_on_the_lists,
        count(distinct article_id) as different_products
    from {{ ref('final_list_products') }}
    group by week_start
),

totals_expected as (
    select
        weeks.week_start,
        coalesce(totals_counted.customers, 0) as customers,
        coalesce(totals_counted.customers_in_top_tenth, 0) as customers_in_top_tenth,
        coalesce(totals_counted.customers_with_a_high_chance, 0)
            as customers_with_a_high_chance,
        coalesce(totals_counted.customers_with_a_yes, 0) as customers_with_a_yes,
        coalesce(totals_counted.customers_to_look_up, 0) as customers_to_look_up,
        coalesce(places_counted.products_on_the_lists, 0) as products_on_the_lists,
        coalesce(places_counted.different_products, 0) as different_products
    from {{ ref('int_final_list_weeks') }} as weeks
    left join totals_counted
        on weeks.week_start = totals_counted.week_start
    left join places_counted
        on weeks.week_start = places_counted.week_start
),

totals_found as (
    select
        week_start,
        count(*) as how_often
    from {{ ref('final_list_totals') }}
    group by week_start
),

-- By customer group.
groups_counted as (
    select
        group_order,
        count(*) as customers,
        sum(case when is_yes then 1 else 0 end) as customers_with_a_yes
    from answered
    group by group_order
),

groups_expected as (
    select
        all_groups.group_order,
        case all_groups.group_order
            when 1 then 'Frequent'
            when 2 then 'Regular'
            when 3 then 'Occasional'
            when 4 then 'New'
            when 5 then 'Back'
            when 6 then 'Slipping away'
            when 7 then 'Gone'
            when 8 then 'No purchase yet'
        end as customer_group,
        coalesce(groups_counted.customers, 0) as customers,
        coalesce(groups_counted.customers_with_a_yes, 0) as customers_with_a_yes,
        everybody.customers_of_the_list
    from ({{ all_customer_groups() }}) as all_groups
    cross join everybody
    left join groups_counted
        on all_groups.group_order = groups_counted.group_order
),

groups_found as (
    select
        group_order,
        count(*) as how_often
    from {{ ref('final_list_by_group') }}
    group by group_order
),

-- By note.
notes_counted as (
    select
        note_order,
        count(*) as customers
    from answered
    group by note_order
),

notes_expected as (
    select
        all_notes.note_order,
        case all_notes.note_order
            when 1 then 'Give the discount with their 12 products'
            when 2 then 'Show their 12 products as a combo'
            when 3 then 'Show their 12 products'
            when 4 then 'Show something new'
        end as note,
        coalesce(notes_counted.customers, 0) as customers,
        everybody.customers_of_the_list
    from ({{ all_discount_notes() }}) as all_notes
    cross join everybody
    left join notes_counted
        on all_notes.note_order = notes_counted.note_order
),

notes_found as (
    select
        note_order,
        count(*) as how_often
    from {{ ref('final_list_by_note') }}
    group by note_order
),

-- By how much is known about a customer.
levels_counted as (
    select
        knowledge_order,
        count(*) as customers,
        sum(case when is_yes then 1 else 0 end) as customers_with_a_yes
    from answered
    group by knowledge_order
),

levels_expected as (
    select
        all_levels.knowledge_order,
        case all_levels.knowledge_order
            when 1 then 'high'
            when 2 then 'medium'
            when 3 then 'low'
        end as how_much_we_know,
        coalesce(levels_counted.customers, 0) as customers,
        coalesce(levels_counted.customers_with_a_yes, 0) as customers_with_a_yes,
        everybody.customers_of_the_list
    from ({{ whole_numbers(1, 3, 'knowledge_order') }}) as all_levels
    cross join everybody
    left join levels_counted
        on all_levels.knowledge_order = levels_counted.knowledge_order
),

levels_found as (
    select
        knowledge_order,
        count(*) as how_often
    from {{ ref('final_list_by_knowledge') }}
    group by knowledge_order
),

-- By source and place. The stored list holds the sources of a customer's list as one digit
-- for each place.
all_places as (
    {{ whole_numbers(1, var('list_places'), 'place') }}
),

sources_counted as (
    select
        cast(substr(answered.sources, all_places.place, 1) as int64) as source_order,
        all_places.place,
        count(*) as customers_with_the_source
    from answered
    inner join all_places
        on length(answered.sources) >= all_places.place
    group by 1, 2
),

lists_counted as (
    select count(*) as customers
    from {{ source('ml', 'final_recommendations') }}
),

sources_expected as (
    select
        all_sources.source_order,
        case all_sources.source_order
            when 1 then 'Bought before'
            when 2 then 'Bought together'
            when 3 then 'Best-sellers'
        end as source_name,
        all_places.place,
        lists_counted.customers,
        coalesce(sources_counted.customers_with_the_source, 0) as customers_with_the_source
    from ({{ whole_numbers(1, 3, 'source_order') }}) as all_sources
    cross join all_places
    cross join lists_counted
    left join sources_counted
        on all_sources.source_order = sources_counted.source_order
        and all_places.place = sources_counted.place
),

sources_found as (
    select
        source_order,
        place,
        count(*) as how_often
    from {{ ref('final_list_by_source') }}
    group by source_order, place
),

models_found as (
    select count(*) as how_often
    from {{ ref('final_list_models') }}
)

select
    'final_list_totals' as result_table,
    cast(null as int64) as row_order,
    cast(null as int64) as place
from totals_expected as expected
full outer join totals_found as how_often
    on expected.week_start = how_often.week_start
left join {{ ref('final_list_totals') }} as found
    on expected.week_start = found.week_start
where expected.week_start is null
    or how_often.week_start is null
    or how_often.how_often != 1
    or {{ count_differs('customers', list_shown) }}
    or {{ count_differs(
        'customers_in_top_tenth',
        list_shown ~ ' and ' ~ count_may_be_shown('expected.customers_in_top_tenth'),
    ) }}
    or {{ count_differs(
        'customers_with_a_high_chance',
        list_shown ~ ' and ' ~ count_may_be_shown('expected.customers_with_a_high_chance'),
    ) }}
    or {{ share_differs(
        'share_with_a_high_chance',
        'customers_with_a_high_chance',
        'customers',
        list_shown ~ ' and ' ~ count_may_be_shown('expected.customers_with_a_high_chance'),
    ) }}
    or {{ count_differs(
        'customers_with_a_yes',
        list_shown ~ ' and ' ~ count_may_be_shown('expected.customers_with_a_yes'),
    ) }}
    or {{ share_differs(
        'share_with_a_yes',
        'customers_with_a_yes',
        'customers',
        list_shown ~ ' and ' ~ count_may_be_shown('expected.customers_with_a_yes'),
    ) }}
    or {{ count_differs(
        'customers_to_look_up',
        list_shown ~ ' and ' ~ count_may_be_shown('expected.customers_to_look_up'),
    ) }}
    or {{ count_differs('products_on_the_lists', list_shown) }}
    or {{ count_differs('different_products', list_shown) }}

union all

select
    'final_list_by_group' as result_table,
    coalesce(expected.group_order, how_often.group_order) as row_order,
    cast(null as int64) as place
from groups_expected as expected
full outer join groups_found as how_often
    on expected.group_order = how_often.group_order
left join {{ ref('final_list_by_group') }} as found
    on expected.group_order = found.group_order
where expected.group_order is null
    or how_often.group_order is null
    or how_often.how_often != 1
    or found.customer_group is distinct from expected.customer_group
    or {{ count_differs('customers', list_shown) }}
    or {{ share_differs('share_of_customers', 'customers', 'customers_of_the_list', list_shown) }}
    or {{ count_differs(
        'customers_with_a_yes',
        list_shown ~ ' and ' ~ count_may_be_shown('expected.customers_with_a_yes'),
    ) }}
    or {{ share_differs(
        'share_with_a_yes',
        'customers_with_a_yes',
        'customers',
        list_shown ~ ' and ' ~ count_may_be_shown('expected.customers_with_a_yes'),
    ) }}

union all

select
    'final_list_by_note' as result_table,
    coalesce(expected.note_order, how_often.note_order) as row_order,
    cast(null as int64) as place
from notes_expected as expected
full outer join notes_found as how_often
    on expected.note_order = how_often.note_order
left join {{ ref('final_list_by_note') }} as found
    on expected.note_order = found.note_order
where expected.note_order is null
    or how_often.note_order is null
    or how_often.how_often != 1
    or found.note is distinct from expected.note
    or {{ count_differs('customers', list_shown) }}
    or {{ share_differs('share_of_customers', 'customers', 'customers_of_the_list', list_shown) }}

union all

select
    'final_list_by_knowledge' as result_table,
    coalesce(expected.knowledge_order, how_often.knowledge_order) as row_order,
    cast(null as int64) as place
from levels_expected as expected
full outer join levels_found as how_often
    on expected.knowledge_order = how_often.knowledge_order
left join {{ ref('final_list_by_knowledge') }} as found
    on expected.knowledge_order = found.knowledge_order
where expected.knowledge_order is null
    or how_often.knowledge_order is null
    or how_often.how_often != 1
    or found.how_much_we_know is distinct from expected.how_much_we_know
    or {{ count_differs('customers', list_shown) }}
    or {{ share_differs('share_of_customers', 'customers', 'customers_of_the_list', list_shown) }}
    or {{ count_differs(
        'customers_with_a_yes',
        list_shown ~ ' and ' ~ count_may_be_shown('expected.customers_with_a_yes'),
    ) }}
    or {{ share_differs(
        'share_with_a_yes',
        'customers_with_a_yes',
        'customers',
        list_shown ~ ' and ' ~ count_may_be_shown('expected.customers_with_a_yes'),
    ) }}

union all

select
    'final_list_by_source' as result_table,
    coalesce(expected.source_order, how_often.source_order) as row_order,
    coalesce(expected.place, how_often.place) as place
from sources_expected as expected
full outer join sources_found as how_often
    on expected.source_order = how_often.source_order
    and expected.place = how_often.place
left join {{ ref('final_list_by_source') }} as found
    on expected.source_order = found.source_order
    and expected.place = found.place
where expected.source_order is null
    or how_often.source_order is null
    or how_often.how_often != 1
    or found.source_name is distinct from expected.source_name
    or {{ count_differs('customers', list_shown) }}
    or {{ count_differs(
        'customers_with_the_source',
        list_shown ~ ' and ' ~ count_may_be_shown('expected.customers_with_the_source'),
    ) }}
    or {{ share_differs(
        'share_of_customers',
        'customers_with_the_source',
        'customers',
        list_shown ~ ' and ' ~ count_may_be_shown('expected.customers_with_the_source'),
    ) }}

union all

select
    'final_list_models' as result_table,
    cast(null as int64) as row_order,
    cast(null as int64) as place
from models_found
where models_found.how_often != 1

union all

select
    'final_list_models' as result_table,
    cast(null as int64) as row_order,
    cast(null as int64) as place
from {{ ref('final_list_models') }} as found
cross join {{ source('ml', 'final_score_run') }} as scores_run
cross join {{ source('ml', 'final_recommendation_run') }} as lists_run
cross join {{ ref('int_final_list_weeks') }} as weeks
where found.week_start is distinct from weeks.week_start
    or found.purchase_model is distinct from scores_run.model
    or found.purchase_model_first_training_week
    is distinct from weeks.week_start - {{ 7 * var('final_models_learn_from_weeks') }}
    or found.purchase_model_last_training_week is distinct from weeks.week_start - 7
    or found.purchase_model_training_weeks
    is distinct from {{ var('final_models_learn_from_weeks') }}
    or found.purchase_model_customer_weeks is distinct from scores_run.training_customer_weeks
    or found.purchase_model_customer_weeks_that_bought
    is distinct from scores_run.training_customer_weeks_that_bought
    or found.scored_customers is distinct from scores_run.scored_customers
    or found.purchase_model_run_on is distinct from scores_run.run_on
    or found.product_model is distinct from lists_run.model
    or found.product_model_first_training_week
    is distinct from weeks.week_start - {{ 7 * var('final_models_learn_from_weeks') }}
    or found.product_model_last_training_week is distinct from weeks.week_start - 7
    or found.product_model_training_weeks
    is distinct from {{ var('final_models_learn_from_weeks') }}
    or found.product_model_customer_weeks is distinct from lists_run.training_customer_weeks
    or found.product_model_candidates is distinct from lists_run.training_candidates
    or found.product_model_candidates_bought is distinct from lists_run.training_candidates_bought
    or found.product_model_candidates_learned_from
    is distinct from lists_run.candidates_learned_from
    or found.customers_with_a_list is distinct from lists_run.lists
    or found.candidates_of_the_lists is distinct from lists_run.candidates_of_the_lists
    or found.product_model_run_on is distinct from lists_run.run_on
