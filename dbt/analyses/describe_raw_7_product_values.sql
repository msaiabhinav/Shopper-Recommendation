-- Title: Products: every value of four grouping columns
--
-- How H&M sorts its products, from the coarsest grouping (index group) to finer ones, with
-- the number of products in each.
with picked as (
    select
        '1 index_group_name' as column_name,
        index_group_name as raw_value
    from {{ source('raw', 'articles') }}
    union all
    select
        '2 index_name' as column_name,
        index_name as raw_value
    from {{ source('raw', 'articles') }}
    union all
    select
        '3 product_group_name' as column_name,
        product_group_name as raw_value
    from {{ source('raw', 'articles') }}
    union all
    select
        '4 garment_group_name' as column_name,
        garment_group_name as raw_value
    from {{ source('raw', 'articles') }}
)

select
    column_name,
    case
        when raw_value is null then '(no value: NULL)'
        when raw_value = '' then '(empty text)'
        else raw_value
    end as value,
    format("%'d", count(*)) as products,
    format('%.2f%%', 100 * count(*) / sum(count(*)) over (partition by column_name)) as share
from picked
group by column_name, raw_value
order by column_name, count(*) desc
