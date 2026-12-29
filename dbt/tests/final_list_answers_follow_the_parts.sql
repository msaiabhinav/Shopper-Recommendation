-- The stored final list holds facts only (fct_final_list, step 5.1). What a reader sees
-- follows from them in the view final_list: the name of the group, a word for the chance of
-- buying, the discount score, its yes or no, the note, and how much is known. So a rule can
-- be changed without making the list again. This check works every one of them out a second
-- time, in plain arithmetic and without the macros that the view uses, and returns a row if
--
--   a customer is not in both the stored list and the view, or the view shows another fact
--     than the stored list,
--   the name of the group, the word for the chance of buying, the discount score, the yes
--     or no, the words of the answer, the note or "how much we know" differs from its rule
--     (docs/decisions.md, "Step 3.3, first half" and "Step 5.1"),
--   the look-up view of the customers does not hold exactly the customers of the top tenth
--     and the customers with a yes, or shows something else about one of them than the
--     list, or its column "products" is not the customer's list in the order of the places,
--   the look-up view of the products does not hold exactly the products on the lists of
--     those customers, each once, or
--   a product of a list or of the look-up view is not named as the product table names it.
{%- set yes_from = var('discount_yes_from_score') %}
{%- set high_from = var('discount_part_is_high_from') %}
{%- set known_high = var('discount_known_high_from_pieces') %}
{%- set known_medium = var('discount_known_medium_from_pieces') %}

with stored as (
    select *
    from {{ ref('fct_final_list') }}
),

by_the_rules as (
    select
        stored.*,
        case group_order
            when 1 then 'Frequent'
            when 2 then 'Regular'
            when 3 then 'Occasional'
            when 4 then 'New'
            when 5 then 'Back'
            when 6 then 'Slipping away'
            when 7 then 'Gone'
            when 8 then 'No purchase yet'
        end as expected_group,
        case when part_1 <= {{ high_from - 1 }} then 'high' else 'low' end as expected_chance,
        part_1 * part_2 as product_of_the_parts,
        part_1 * part_2 >= {{ 100 * yes_from }} as expected_yes,
        case
            when part_1 * part_2 >= {{ 100 * yes_from }} then 1
            when part_2 >= {{ high_from }} then 2
            when part_1 >= {{ high_from }} then 4
            else 3
        end as expected_note_order,
        case
            when pieces_last_52 >= {{ known_high }} then 1
            when pieces_last_52 >= {{ known_medium }} then 2
            else 3
        end as expected_knowledge_order
    from stored
),

lists_in_a_row as (
    select
        week_start,
        customer_key,
        rtrim(
            coalesce(cast(product_01 as string) || ',', '')
            || coalesce(cast(product_02 as string) || ',', '')
            || coalesce(cast(product_03 as string) || ',', '')
            || coalesce(cast(product_04 as string) || ',', '')
            || coalesce(cast(product_05 as string) || ',', '')
            || coalesce(cast(product_06 as string) || ',', '')
            || coalesce(cast(product_07 as string) || ',', '')
            || coalesce(cast(product_08 as string) || ',', '')
            || coalesce(cast(product_09 as string) || ',', '')
            || coalesce(cast(product_10 as string) || ',', '')
            || coalesce(cast(product_11 as string) || ',', '')
            || coalesce(cast(product_12 as string) || ',', ''),
            ','
        ) as products
    from {{ source('ml', 'final_recommendations') }}
),

to_look_up as (
    select
        week_start,
        customer_key
    from by_the_rules
    where in_top_tenth
        or expected_yes
),

products_to_look_up as (
    select
        places.article_id,
        count(*) as how_many_places
    from {{ ref('int_final_list_places') }} as places
    inner join to_look_up
        on places.week_start = to_look_up.week_start
        and places.customer_key = to_look_up.customer_key
    group by places.article_id
),

products_found as (
    select
        article_id,
        count(*) as how_often
    from {{ ref('look_up_products') }}
    group by article_id
)

select
    coalesce(expected.week_start, found.week_start) as week_start,
    coalesce(expected.customer_key, found.customer_key) as customer_key,
    cast(null as int64) as article_id,
    'the view of the final list does not follow the rules of the answers' as what_is_wrong
from by_the_rules as expected
full outer join {{ ref('final_list') }} as found
    on expected.week_start = found.week_start
    and expected.customer_key = found.customer_key
where expected.customer_key is null
    or found.customer_key is null
    or found.group_order is distinct from expected.group_order
    or found.weeks_with_purchase_last_52 is distinct from expected.weeks_with_purchase_last_52
    or found.different_products_last_52 is distinct from expected.different_products_last_52
    or found.pieces_last_52 is distinct from expected.pieces_last_52
    or found.reduced_pieces_last_52 is distinct from expected.reduced_pieces_last_52
    or found.place_by_the_model is distinct from expected.place_by_the_model
    or found.in_top_tenth is distinct from expected.in_top_tenth
    or found.part_1 is distinct from expected.part_1
    or found.part_2 is distinct from expected.part_2
    or found.products_on_the_list is distinct from expected.products_on_the_list
    or found.sources is distinct from expected.sources
    or found.customer_group is distinct from expected.expected_group
    or found.chance_of_buying is distinct from expected.expected_chance
    -- The score is the product of the two parts, divided by 100 and rounded down. Without a
    -- division: 100 times the score is at most the product, and 100 times the next number
    -- is more than it.
    or found.discount_score is null
    or 100 * found.discount_score > expected.product_of_the_parts
    or 100 * (found.discount_score + 1) <= expected.product_of_the_parts
    or found.is_yes is distinct from expected.expected_yes
    or found.discount_answer is distinct from (
        case when expected.expected_yes then 'give a discount' else 'no discount needed' end
    )
    or found.note_order is distinct from expected.expected_note_order
    or found.note is distinct from (
        case expected.expected_note_order
            when 1 then 'Give the discount with their 12 products'
            when 2 then 'Show their 12 products as a combo'
            when 3 then 'Show their 12 products'
            when 4 then 'Show something new'
        end
    )
    or found.knowledge_order is distinct from expected.expected_knowledge_order
    or found.how_much_we_know is distinct from (
        case expected.expected_knowledge_order
            when 1 then 'high'
            when 2 then 'medium'
            when 3 then 'low'
        end
    )

union all

select
    coalesce(expected.week_start, found.week_start) as week_start,
    coalesce(expected.customer_key, found.customer_key) as customer_key,
    cast(null as int64) as article_id,
    'the look-up view of the customers does not hold who it should, or not their list'
        as what_is_wrong
from to_look_up as expected
full outer join {{ ref('look_up_customers') }} as found
    on expected.week_start = found.week_start
    and expected.customer_key = found.customer_key
left join {{ ref('final_list') }} as final_list
    on found.week_start = final_list.week_start
    and found.customer_key = final_list.customer_key
left join lists_in_a_row
    on found.week_start = lists_in_a_row.week_start
    and found.customer_key = lists_in_a_row.customer_key
where expected.customer_key is null
    or found.customer_key is null
    or final_list.customer_key is null
    or found.customer_group is distinct from final_list.customer_group
    or found.place_by_the_model is distinct from final_list.place_by_the_model
    or found.in_top_tenth is distinct from final_list.in_top_tenth
    or found.chance_of_buying is distinct from final_list.chance_of_buying
    or found.part_1 is distinct from final_list.part_1
    or found.part_2 is distinct from final_list.part_2
    or found.discount_score is distinct from final_list.discount_score
    or found.is_yes is distinct from final_list.is_yes
    or found.discount_answer is distinct from final_list.discount_answer
    or found.note_order is distinct from final_list.note_order
    or found.note is distinct from final_list.note
    or found.how_much_we_know is distinct from final_list.how_much_we_know
    or found.products_on_the_list is distinct from final_list.products_on_the_list
    or found.sources is distinct from final_list.sources
    or found.products is distinct from coalesce(lists_in_a_row.products, '')

union all

select
    cast(null as date) as week_start,
    cast(null as int64) as customer_key,
    coalesce(expected.article_id, found.article_id) as article_id,
    'the look-up view of the products does not hold exactly the products of those lists'
        as what_is_wrong
from products_to_look_up as expected
full outer join products_found as found
    on expected.article_id = found.article_id
where expected.article_id is null
    or found.article_id is null
    or found.how_often != 1

union all

select
    cast(null as date) as week_start,
    cast(null as int64) as customer_key,
    found.article_id,
    'a product of the look-up view is not named as the product table names it'
        as what_is_wrong
from {{ ref('look_up_products') }} as found
left join {{ ref('dim_articles') }} as articles
    on found.article_id = articles.article_id
where articles.article_id is null
    or found.product_name is distinct from trim(articles.prod_name)
    or found.product_type is distinct from trim(articles.product_type_name)
    or found.colour_group is distinct from trim(articles.colour_group_name)

union all

select
    found.week_start,
    found.customer_key,
    found.article_id,
    'a product of a list is not named as the product table names it' as what_is_wrong
from {{ ref('final_list_products') }} as found
left join {{ ref('dim_articles') }} as articles
    on found.article_id = articles.article_id
where articles.article_id is null
    or found.product_name is distinct from trim(articles.prod_name)
    or found.product_type is distinct from trim(articles.product_type_name)
    or found.colour_group is distinct from trim(articles.colour_group_name)
