-- Question 3: how do the two sales channels share the sales?
--
-- kpi_weekly shows the split week by week. This table looks at the customers: who used only
-- channel 1, who used only channel 2, and who used both over the whole time of the data.
--
-- The data calls the channels 1 and 2. Which one is the shop and which is online is not
-- confirmed, so they keep their numbers here.
with customers as (
    select
        customer_key,
        sum(pieces_channel_1) as pieces_channel_1,
        sum(pieces_channel_2) as pieces_channel_2,
        sum(shopping_days) as shopping_days,
        sum(pieces) as pieces,
        sum(spend) as spend
    from {{ ref('fct_customer_week') }}
    group by customer_key
),

sorted as (
    select
        case
            when pieces_channel_1 > 0 and pieces_channel_2 > 0 then 3
            when pieces_channel_1 > 0 then 1
            else 2
        end as channel_use_order,
        shopping_days,
        pieces,
        spend
    from customers
),

by_use as (
    select
        channel_use_order,
        count(*) as customers,
        sum(shopping_days) as shopping_days,
        sum(pieces) as pieces,
        sum(spend) as spend
    from sorted
    group by channel_use_order
)

select
    channel_use_order,
    case channel_use_order
        when 1 then 'Only channel 1'
        when 2 then 'Only channel 2'
        else 'Both channels'
    end as channel_use,
    customers,
    customers / sum(customers) over () as share_of_customers,
    shopping_days,
    pieces,
    pieces / sum(pieces) over () as share_of_pieces,
    spend,
    spend / sum(spend) over () as share_of_spend,
    shopping_days / customers as shopping_days_per_customer,
    pieces / customers as pieces_per_customer
from by_use
