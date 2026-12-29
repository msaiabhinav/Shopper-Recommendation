-- The products of the final list by name (step 5.1): one row for each customer and place.
--
-- ml.final_recommendations holds the twelve products of a customer side by side, as
-- numbers. This view turns them into rows and adds what a person needs to read a list:
--
--   week_start     the week of the list
--   customer_key   the customer
--   place          the place on the customer's list, 1 for the product the model put first
--   article_id     the product, as its number in dim_articles
--   product_name   its name
--   product_type   what kind of product it is
--   colour_group   its colour group
--   source_order,  where the product comes from: 1 "Bought before", the customer bought it
--   source_name    in the 52 weeks before the week. 2 "Bought together", other customers
--                  bought it on the same day as a product of this customer. 3 "Best-sellers",
--                  one of the twelve best-sellers of the week before.
--
-- Two rows of one list can show the same name, type and colour group: they are different
-- products all the same, with different numbers.
--
-- A view stores nothing. It is about single customers, so nothing public reads it.

{{ config(materialized='view') }}

with places_with_sources as (
    select
        places.week_start,
        places.customer_key,
        places.place,
        places.article_id,
        cast(substr(final_list.sources, places.place, 1) as int64) as source_order
    from {{ ref('int_final_list_places') }} as places
    inner join {{ ref('fct_final_list') }} as final_list
        on places.week_start = final_list.week_start
        and places.customer_key = final_list.customer_key
)

select
    places_with_sources.week_start,
    places_with_sources.customer_key,
    places_with_sources.place,
    places_with_sources.article_id,
    trim(articles.prod_name) as product_name,
    trim(articles.product_type_name) as product_type,
    trim(articles.colour_group_name) as colour_group,
    places_with_sources.source_order,
    {{ source_name('places_with_sources.source_order') }} as source_name
from places_with_sources
inner join {{ ref('dim_articles') }} as articles
    on places_with_sources.article_id = articles.article_id
