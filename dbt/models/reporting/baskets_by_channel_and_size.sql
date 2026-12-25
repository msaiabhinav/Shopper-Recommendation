-- Question 8: how much does a customer buy on one shopping day?
--
-- The data has no order number. So a "basket" here is a shopping day: everything one
-- customer bought on one day. This table counts the shopping days by two things:
--
--   channel_use   whether the pieces of the day came through channel 1, channel 2 or both
--   basket_size   how many pieces were bought that day: 1, 2, 3, 4, 5, 6 to 9, 10 or more
--
-- One row for each pair of the two. baskets_by_size and baskets_by_channel add these rows up
-- and are the tables to read.
with shopping_days as (
    select
        customer_key,
        purchase_date,
        count(*) as pieces,
        sum(price) as spend,
        sum(case when sales_channel_id = 1 then 1 else 0 end) as pieces_channel_1,
        sum(case when sales_channel_id = 2 then 1 else 0 end) as pieces_channel_2
    from {{ ref('fct_purchases') }}
    group by customer_key, purchase_date
),

sorted as (
    select
        case
            when pieces_channel_1 > 0 and pieces_channel_2 > 0 then 3
            when pieces_channel_1 > 0 then 1
            else 2
        end as channel_use_order,
        case
            when pieces <= 5 then pieces
            when pieces <= 9 then 6
            else 7
        end as basket_size_order,
        pieces,
        spend
    from shopping_days
)

select
    channel_use_order,
    basket_size_order,
    count(*) as shopping_days,
    sum(pieces) as pieces,
    sum(spend) as spend
from sorted
group by channel_use_order, basket_size_order
