-- sales_by_index_and_product_group sorts every product, and every piece sold, into one pair
-- of index group and product group. This check returns a row for everything that cannot be
-- right:
--
--   its products are not exactly the products of the product table
--   its products sold are not exactly the different products in the purchases
--   its pieces and spend are not those of the customer-weeks
--   a pair of index group and product group appears twice
--   a pair has more products sold than products
with all_products as (
    select count(*) as products
    from {{ ref('dim_articles') }}
),

products_in_the_purchases as (
    select count(distinct article_id) as products_sold
    from {{ ref('fct_purchases') }}
),

from_customer_weeks as (
    select
        sum(pieces) as pieces,
        sum(spend) as spend
    from {{ ref('fct_customer_week') }}
),

pairs as (
    select
        index_group_name,
        product_group_name,
        count(*) as times
    from {{ ref('sales_by_index_and_product_group') }}
    group by index_group_name, product_group_name
),

from_the_groups as (
    select
        sum(products) as products,
        sum(products_sold) as products_sold,
        sum(pieces) as pieces,
        sum(spend) as spend,
        sum(case when products_sold > products then 1 else 0 end)
            as pairs_with_more_sold_than_there_are
    from {{ ref('sales_by_index_and_product_group') }}
)

select 'the groups are not exactly the products and their sales' as what_is_wrong
from from_the_groups
cross join all_products
cross join products_in_the_purchases
cross join from_customer_weeks
where from_the_groups.products != all_products.products
    or from_the_groups.products_sold != products_in_the_purchases.products_sold
    or from_the_groups.pieces != from_customer_weeks.pieces
    or abs(from_the_groups.spend - from_customer_weeks.spend)
    > 0.000000001 * from_customer_weeks.spend
    or from_the_groups.pairs_with_more_sold_than_there_are != 0

union all

select 'a pair of index group and product group appears twice' as what_is_wrong
from pairs
where times > 1
