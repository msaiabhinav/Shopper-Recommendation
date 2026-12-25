-- Question 9: which parts of the range sell the most?
--
-- H&M sorts its products in several ways. This table uses two of them:
--
--   index_group_name     for whom the product is: Ladieswear, Divided, Menswear,
--                        Baby/Children or Sport
--   product_group_name   what kind of thing it is, for example "Garment Upper body"
--
-- One row for each pair of the two that exists in the product table: how many products it
-- has, how many of them were sold at least once, and the pieces and the spend over the whole
-- time of the data. sales_by_index_group and sales_by_product_group add these rows up and
-- are the tables to read.
with products as (
    select
        index_group_name,
        product_group_name,
        count(*) as products
    from {{ ref('dim_articles') }}
    group by index_group_name, product_group_name
),

sold as (
    select
        articles.index_group_name,
        articles.product_group_name,
        count(distinct purchases.article_id) as products_sold,
        count(*) as pieces,
        sum(purchases.price) as spend
    from {{ ref('fct_purchases') }} as purchases
    inner join {{ ref('dim_articles') }} as articles
        on purchases.article_id = articles.article_id
    group by articles.index_group_name, articles.product_group_name
)

select
    products.index_group_name,
    products.product_group_name,
    products.products,
    coalesce(sold.products_sold, 0) as products_sold,
    coalesce(sold.pieces, 0) as pieces,
    coalesce(sold.spend, 0) as spend
from products
left join sold
    on products.index_group_name = sold.index_group_name
    and products.product_group_name = sold.product_group_name
