-- Title: How much each customer bought
--
-- One answer row per fact. A "shopping day" is one customer on one day.
with per_customer as (
    select
        customer_id,
        count(*) as items,
        count(distinct t_dat) as shopping_days
    from {{ source('raw', 'transactions_train') }}
    group by customer_id
),

everyone as (
    select
        customers.customer_id,
        per_customer.items,
        per_customer.shopping_days
    from {{ source('raw', 'customers') }} as customers
    left join per_customer on customers.customer_id = per_customer.customer_id
),

totals as (
    select
        count(*) as customers,
        countif(items is null) as never_bought,
        countif(items = 1) as one_item,
        countif(shopping_days = 1) as one_day,
        countif(shopping_days >= 10) as ten_days_or_more,
        avg(items) as mean_items,
        max(items) as most_items,
        avg(shopping_days) as mean_days,
        max(shopping_days) as most_days
    from everyone
),

-- The middle customer and the customers near the top, among those who bought something.
middle as (
    select distinct
        percentile_cont(items, 0.5) over () as median_items,
        percentile_cont(items, 0.9) over () as items_90,
        percentile_cont(items, 0.99) over () as items_99,
        percentile_cont(shopping_days, 0.5) over () as median_days,
        percentile_cont(shopping_days, 0.9) over () as days_90,
        percentile_cont(shopping_days, 0.99) over () as days_99
    from everyone
    where items is not null
)

select
    item.name as fact,
    item.value as value
from totals
cross join middle
cross join
    unnest([
        struct(1 as position, 'Customers in the customers table' as name, format("%'d", customers) as value),
        struct(2, 'Customers without any purchase', format("%'d", never_bought)),
        struct(3, 'Customers with at least one purchase', format("%'d", customers - never_bought)),
        struct(4, 'Customers with exactly one purchase row', format("%'d", one_item)),
        struct(5, 'Customers with exactly one shopping day', format("%'d", one_day)),
        struct(6, 'Customers with ten or more shopping days', format("%'d", ten_days_or_more)),
        struct(7, 'Purchase rows per buying customer: mean', format('%.1f', mean_items)),
        struct(8, 'Purchase rows per buying customer: median', format('%.1f', median_items)),
        struct(9, 'Purchase rows per buying customer: 9 in 10 have at most', format('%.1f', items_90)),
        struct(10, 'Purchase rows per buying customer: 99 in 100 have at most', format('%.1f', items_99)),
        struct(11, 'Purchase rows per buying customer: most', format("%'d", most_items)),
        struct(12, 'Shopping days per buying customer: mean', format('%.1f', mean_days)),
        struct(13, 'Shopping days per buying customer: median', format('%.1f', median_days)),
        struct(14, 'Shopping days per buying customer: 9 in 10 have at most', format('%.1f', days_90)),
        struct(15, 'Shopping days per buying customer: 99 in 100 have at most', format('%.1f', days_99)),
        struct(16, 'Shopping days per buying customer: most', format("%'d", most_days))
    ]) as item
order by item.position
