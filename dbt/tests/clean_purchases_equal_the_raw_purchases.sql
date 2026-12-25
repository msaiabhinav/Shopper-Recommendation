-- The most important check of the clean tables: fct_purchases holds exactly the purchases of
-- the raw table. Every purchase is there, as often as in the raw table, and nothing else is.
--
-- How it works. The clean table is turned back into the form of the raw table: the date as
-- text, the long customer id in place of the short number, the product id with its 0 in front
-- again. Then both sides are folded: rows that are equal in every column become one line with
-- the number of copies. A line that is on one side only, or has more copies on one side, is
-- returned. The check passes when nothing is returned.
--
-- It follows that both tables have the same number of rows, the same customers, the same
-- products, the same days and the same prices.
--
-- The price is compared as a number. Both sides read the same text of the file, so they get
-- exactly the same number.
with raw_lines as (
    select
        t_dat,
        customer_id,
        article_id,
        cast(price as float64) as price,
        sales_channel_id,
        count(*) as copies
    from {{ source('raw', 'transactions_train') }}
    group by 1, 2, 3, 4, 5
),

clean_lines as (
    select
        cast(purchases.purchase_date as string) as t_dat,
        customers.customer_id,
        lpad(cast(purchases.article_id as string), 10, '0') as article_id,
        purchases.price,
        cast(purchases.sales_channel_id as string) as sales_channel_id,
        count(*) as copies
    from {{ ref('fct_purchases') }} as purchases
    left join {{ ref('dim_customers') }} as customers
        on purchases.customer_key = customers.customer_key
    group by 1, 2, 3, 4, 5
)

select
    coalesce(raw_lines.copies, 0) as copies_in_the_raw_table,
    coalesce(clean_lines.copies, 0) as copies_in_the_clean_table
from raw_lines
full outer join clean_lines
    on raw_lines.t_dat = clean_lines.t_dat
    and raw_lines.customer_id = clean_lines.customer_id
    and raw_lines.article_id = clean_lines.article_id
    and raw_lines.price = clean_lines.price
    and raw_lines.sales_channel_id = clean_lines.sales_channel_id
where raw_lines.copies is null
    or clean_lines.copies is null
    or raw_lines.copies != clean_lines.copies
