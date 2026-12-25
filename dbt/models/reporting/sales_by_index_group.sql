-- Question 9: which parts of the range sell the most?
--
-- One row per index group. The index group says for whom a product is: Ladieswear, Divided,
-- Menswear, Baby/Children or Sport. The names are those of the product table.
--
-- For each group: how many products it has, how many of them were sold at least once, the
-- pieces and the spend over the whole time of the data, and the share of each in the total.
--
-- price_index compares the average price of a piece in the group with the average price of
-- all pieces, which is 100.
with by_group as (
    select
        index_group_name,
        sum(products) as products,
        sum(products_sold) as products_sold,
        sum(pieces) as pieces,
        sum(spend) as spend
    from {{ ref('sales_by_index_and_product_group') }}
    group by index_group_name
)

select
    index_group_name,
    products,
    products / sum(products) over () as share_of_products,
    products_sold,
    pieces,
    pieces / sum(pieces) over () as share_of_pieces,
    spend,
    spend / sum(spend) over () as share_of_spend,
    pieces / nullif(products_sold, 0) as pieces_per_product_sold,
    100 * (spend / nullif(pieces, 0)) / (sum(spend) over () / sum(pieces) over ()) as price_index
from by_group
