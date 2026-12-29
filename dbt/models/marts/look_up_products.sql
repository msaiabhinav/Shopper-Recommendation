-- The products of the look-up page (step 5.1): one row for each product that stands on the
-- list of at least one customer of look_up_customers.
--
--   article_id     the product, as its number in dim_articles
--   product_name   its name
--   product_type   what kind of product it is
--   colour_group   its colour group
--
-- With this view the look-up page can show a customer's twelve products by name without
-- reading twelve rows for each customer. It names products and no customer.

{{ config(materialized='view') }}

with shown as (
    select distinct products.article_id
    from {{ ref('final_list_products') }} as products
    inner join {{ ref('final_list') }} as final_list
        on products.week_start = final_list.week_start
        and products.customer_key = final_list.customer_key
    where final_list.in_top_tenth
        or final_list.is_yes
)

select
    articles.article_id,
    trim(articles.prod_name) as product_name,
    trim(articles.product_type_name) as product_type,
    trim(articles.colour_group_name) as colour_group
from shown
inner join {{ ref('dim_articles') }} as articles
    on shown.article_id = articles.article_id
