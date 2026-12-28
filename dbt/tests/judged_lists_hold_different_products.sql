-- A ranked list of a live week holds up to twelve different products, from place 1 on and
-- without a gap (ml.replay_recommendations, step 4.3). This check returns every list where
-- that cannot be right:
--
--   a product stands on the list twice
--   a place is empty though a later place holds a product
--   a product is not in the products table
--   the list is shorter than twelve though a best-seller of the week is not on it. The
--   best-sellers of the week are candidates for every buyer, and each of them sold in the
--   week before, so it passes the filter. A list can only be shorter than twelve if the
--   buyer has fewer than twelve candidates, and then it holds all of them.
with all_lists as (
    select
        week_start,
        customer_key
    from {{ source('ml', 'replay_recommendations') }}
),

places as (
    select
        week_start,
        customer_key,
        place,
        article_id
    from {{ ref('int_judged_ranked_lists') }}
),

per_list as (
    select
        week_start,
        customer_key,
        count(*) as products,
        count(distinct article_id) as different_products,
        max(place) as last_place
    from places
    group by week_start, customer_key
),

not_in_the_products_table as (
    select
        places.week_start,
        places.customer_key,
        count(*) as products
    from places
    left join {{ ref('dim_articles') }} as articles
        on places.article_id = articles.article_id
    where articles.article_id is null
    group by places.week_start, places.customer_key
),

best_sellers_of_the_week as (
    select
        week_start,
        count(*) as best_sellers
    from {{ ref('fct_judged_best_sellers') }}
    group by week_start
),

best_sellers_on_the_list as (
    select
        places.week_start,
        places.customer_key,
        count(*) as best_sellers
    from places
    inner join {{ ref('fct_judged_best_sellers') }} as best_sellers
        on places.week_start = best_sellers.week_start
        and places.article_id = best_sellers.article_id
    group by places.week_start, places.customer_key
),

side_by_side as (
    select
        all_lists.week_start,
        all_lists.customer_key,
        coalesce(per_list.products, 0) as products,
        coalesce(per_list.different_products, 0) as different_products,
        coalesce(per_list.last_place, 0) as last_place,
        coalesce(not_in_the_products_table.products, 0) as products_not_in_the_table,
        coalesce(best_sellers_of_the_week.best_sellers, 0) as best_sellers_of_the_week,
        coalesce(best_sellers_on_the_list.best_sellers, 0) as best_sellers_on_the_list
    from all_lists
    left join per_list
        on all_lists.week_start = per_list.week_start
        and all_lists.customer_key = per_list.customer_key
    left join not_in_the_products_table
        on all_lists.week_start = not_in_the_products_table.week_start
        and all_lists.customer_key = not_in_the_products_table.customer_key
    left join best_sellers_of_the_week
        on all_lists.week_start = best_sellers_of_the_week.week_start
    left join best_sellers_on_the_list
        on all_lists.week_start = best_sellers_on_the_list.week_start
        and all_lists.customer_key = best_sellers_on_the_list.customer_key
),

judged as (
    select
        week_start,
        customer_key,
        case
            when different_products != products then 'a product stands on the list twice'
            when last_place != products
                then 'a place is empty though a later place holds a product'
            when products_not_in_the_table > 0 then 'a product is not in the products table'
            when
                products < {{ var('list_places') }}
                and best_sellers_on_the_list < best_sellers_of_the_week
                then 'the list is shorter than twelve though a best-seller is not on it'
        end as what_is_wrong
    from side_by_side
)

select
    week_start,
    customer_key,
    what_is_wrong
from judged
where what_is_wrong is not null
