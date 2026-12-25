-- sales_by_index_group and sales_by_product_group are two ways to add up the same products
-- and sales. This check returns a row if one of them does not add up to the table they are
-- built from: the same products, the same products sold, the same pieces and the same spend.
with detail as (
    select
        sum(products) as products,
        sum(products_sold) as products_sold,
        sum(pieces) as pieces,
        sum(spend) as spend
    from {{ ref('sales_by_index_and_product_group') }}
),

added_up as (
    select
        'sales_by_index_group' as result_table,
        sum(products) as products,
        sum(products_sold) as products_sold,
        sum(pieces) as pieces,
        sum(spend) as spend
    from {{ ref('sales_by_index_group') }}

    union all

    select
        'sales_by_product_group' as result_table,
        sum(products) as products,
        sum(products_sold) as products_sold,
        sum(pieces) as pieces,
        sum(spend) as spend
    from {{ ref('sales_by_product_group') }}
)

select added_up.result_table
from added_up
cross join detail
where added_up.products is null
    or added_up.products != detail.products
    or added_up.products_sold != detail.products_sold
    or added_up.pieces != detail.pieces
    or abs(added_up.spend - detail.spend) > 0.000000001 * detail.spend
