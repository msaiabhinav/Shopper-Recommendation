-- Stage 4, step 4.1: the list "Buy again" of every customer who bought in a week.
--
-- The list has up to twelve places (the setting "list_places" in dbt_project.yml). It is
-- made in two parts:
--
--   1. The customer's own products come first: the different products they bought in the
--      52 weeks before the week, the most recent first (int_own_products has the order).
--      If there are more than twelve, the list holds the first twelve.
--   2. If there are fewer than twelve, the best-sellers of the week fill the places that
--      are left, in their order (fct_best_sellers). A best-seller that is already on the
--      list as one of the customer's own products is not shown twice: the next one moves up.
--
-- So a customer who did not buy in the 52 weeks before gets the best-seller list, and no
-- product stands twice on a list.
--
-- One row per customer, week and place of the list:
--
--   place                1 to 12
--   article_id           the product at that place
--   from_own_purchases   true if the product is on the list because the customer bought it
--                        before, false if it is a best-seller that fills the list
--
-- The list is made for the customers who bought in the week, because only their lists can
-- be compared with what happened (int_list_buyers says why that is no look ahead).
--
-- These lists are not stored. Twelve rows for every buyer of 40 weeks would take more room
-- than the project has left in BigQuery. dbt pastes this query into fct_list_hits, which
-- keeps only the places where the customer bought the product.
with own_products as (
    select
        customer_key,
        week_start,
        article_id,
        own_place,
        own_products
    from {{ ref('int_own_products') }}
),

-- Every buyer of a week with the number of their own products. Nobody is left out: a buyer
-- without an earlier purchase has none.
buyers as (
    select
        buyers.customer_key,
        buyers.week_start,
        coalesce(max(own_products.own_products), 0) as own_products
    from {{ ref('int_list_buyers') }} as buyers
    left join own_products
        on buyers.customer_key = own_products.customer_key
        and buyers.week_start = own_products.week_start
    group by buyers.customer_key, buyers.week_start
),

-- Part 2: the best-sellers of the week that the customer has not bought before, in their
-- order, behind the customer's own products.
fill as (
    select
        buyers.customer_key,
        buyers.week_start,
        best_sellers.article_id,
        buyers.own_products + row_number() over (
            partition by buyers.customer_key, buyers.week_start
            order by best_sellers.place
        ) as place
    from buyers
    inner join {{ ref('fct_best_sellers') }} as best_sellers
        on buyers.week_start = best_sellers.week_start
    left join own_products
        on buyers.customer_key = own_products.customer_key
        and buyers.week_start = own_products.week_start
        and best_sellers.article_id = own_products.article_id
    where buyers.own_products < {{ var('list_places') }}
        and own_products.article_id is null
)

select
    customer_key,
    week_start,
    own_place as place,
    article_id,
    true as from_own_purchases
from own_products
where own_place <= {{ var('list_places') }}

union all

select
    customer_key,
    week_start,
    place,
    article_id,
    false as from_own_purchases
from fill
where place <= {{ var('list_places') }}
