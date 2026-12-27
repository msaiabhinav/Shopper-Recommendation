-- customer_groups says for every customer group what its customers bought in the 52 weeks
-- before the day of the groups and what they did afterwards. This check counts every figure
-- a second time, from the customers of each group and their customer-weeks, and returns a
-- row for everything that cannot be right:
--
--   a figure of a group is not what its customers add up to, or a share is not the figure
--   divided by the whole
--   a figure about 1 to 9 customers is shown, or a figure of a group that may be shown is
--   empty
--   "Gone" or "No purchase yet" bought something in the 52 weeks, against their rules
--   the pieces of all groups together are not the pieces of the weekly sales (kpi_weekly):
--   in the 52 weeks before the day of the groups, and in the weeks from that day on
with members as (
    select
        grouped.group_order,
        grouped.customer_key,
        case
            when customers.fashion_news_frequency in ('REGULARLY', 'MONTHLY') then 1
            else 0
        end as gets_fashion_news
    from {{ ref('dim_customer_groups') }} as grouped
    inner join {{ ref('dim_customers') }} as customers
        on grouped.customer_key = customers.customer_key
),

-- What each customer bought in the 52 weeks before the day of the groups, and from that day
-- on. One row per customer who bought at least once in the whole time of the data.
by_customer as (
    select
        customer_key,
        sum(
            case
                when
                    week_start < {{ day_of_the_groups() }}
                    and week_start >= {{ day_of_the_groups() }} - {{ 7 * 52 }}
                    then 1
                else 0
            end
        ) as weeks_with_purchase_last_52,
        sum(
            case
                when
                    week_start < {{ day_of_the_groups() }}
                    and week_start >= {{ day_of_the_groups() }} - {{ 7 * 52 }}
                    then pieces
                else 0
            end
        ) as pieces_last_52,
        sum(
            case
                when
                    week_start < {{ day_of_the_groups() }}
                    and week_start >= {{ day_of_the_groups() }} - {{ 7 * 52 }}
                    then spend_in_billionths
                else 0
            end
        ) as spend_in_billionths_last_52,
        sum(
            case
                when
                    week_start < {{ day_of_the_groups() }}
                    and week_start >= {{ day_of_the_groups() }} - {{ 7 * 52 }}
                    then pieces_channel_2
                else 0
            end
        ) as pieces_channel_2_last_52,
        max(case when week_start >= {{ day_of_the_groups() }} then 1 else 0 end)
            as bought_afterwards,
        sum(case when week_start >= {{ day_of_the_groups() }} then pieces else 0 end)
            as pieces_afterwards
    from {{ ref('fct_customer_week') }}
    group by customer_key
),

counted as (
    select
        members.group_order,
        count(*) as customers,
        sum(members.gets_fashion_news) as customers_with_fashion_news,
        coalesce(sum(by_customer.weeks_with_purchase_last_52), 0)
            as customer_weeks_with_purchase,
        coalesce(sum(by_customer.pieces_last_52), 0) as pieces_last_52,
        coalesce(sum(by_customer.spend_in_billionths_last_52), 0)
            as spend_in_billionths_last_52,
        coalesce(sum(by_customer.pieces_channel_2_last_52), 0) as pieces_channel_2_last_52,
        coalesce(sum(by_customer.bought_afterwards), 0) as customers_who_bought_afterwards,
        coalesce(sum(by_customer.pieces_afterwards), 0) as pieces_afterwards
    from members
    left join by_customer
        on members.customer_key = by_customer.customer_key
    group by members.group_order
),

all_groups as (
    {{ all_customer_groups() }}
),

-- Everything that was sold, by all customers together.
sold as (
    select
        sum(pieces_last_52) as pieces_last_52,
        sum(spend_in_billionths_last_52) as spend_in_billionths_last_52,
        sum(pieces_afterwards) as pieces_afterwards
    from by_customer
),

expected as (
    select
        all_groups.group_order,
        coalesce(counted.customers, 0) as customers,
        coalesce(counted.customers_with_fashion_news, 0) as customers_with_fashion_news,
        coalesce(counted.customer_weeks_with_purchase, 0) as customer_weeks_with_purchase,
        coalesce(counted.pieces_last_52, 0) as pieces_last_52,
        coalesce(counted.spend_in_billionths_last_52, 0) as spend_in_billionths_last_52,
        coalesce(counted.pieces_channel_2_last_52, 0) as pieces_channel_2_last_52,
        coalesce(counted.customers_who_bought_afterwards, 0)
            as customers_who_bought_afterwards,
        coalesce(counted.pieces_afterwards, 0) as pieces_afterwards
    from all_groups
    left join counted
        on all_groups.group_order = counted.group_order
),

compared as (
    select
        expected.group_order,
        expected.customers = 0
        or expected.customers >= {{ var('smallest_group') }} as group_is_shown,
        expected.customers_with_fashion_news = 0
        or expected.customers_with_fashion_news >= {{ var('smallest_group') }}
            as fashion_news_is_shown,
        expected.customers_who_bought_afterwards = 0
        or expected.customers_who_bought_afterwards >= {{ var('smallest_group') }}
            as afterwards_is_shown,
        expected.customers,
        expected.customers_with_fashion_news,
        expected.customer_weeks_with_purchase,
        expected.pieces_last_52,
        expected.spend_in_billionths_last_52,
        expected.pieces_channel_2_last_52,
        expected.customers_who_bought_afterwards,
        expected.pieces_afterwards,
        sold.pieces_last_52 as all_pieces_last_52,
        sold.spend_in_billionths_last_52 as all_spend_in_billionths_last_52,
        sold.pieces_afterwards as all_pieces_afterwards,
        found.customers_with_fashion_news as found_customers_with_fashion_news,
        found.customer_weeks_with_purchase as found_customer_weeks_with_purchase,
        found.pieces_last_52 as found_pieces_last_52,
        found.share_of_pieces_last_52 as found_share_of_pieces_last_52,
        found.spend_last_52 as found_spend_last_52,
        found.share_of_spend_last_52 as found_share_of_spend_last_52,
        found.pieces_channel_2_last_52 as found_pieces_channel_2_last_52,
        found.price_index_last_52 as found_price_index_last_52,
        found.customers_who_bought_afterwards as found_customers_who_bought_afterwards,
        found.share_who_bought_afterwards as found_share_who_bought_afterwards,
        found.pieces_afterwards as found_pieces_afterwards,
        found.share_of_pieces_afterwards as found_share_of_pieces_afterwards
    from expected
    cross join sold
    left join {{ ref('customer_groups') }} as found
        on expected.group_order = found.group_order
),

-- The weekly sales of step 1.2, added up over the same two stretches of time.
weekly_sales as (
    select
        sum(
            case
                when
                    week_start < {{ day_of_the_groups() }}
                    and week_start >= {{ day_of_the_groups() }} - {{ 7 * 52 }}
                    then pieces
                else 0
            end
        ) as pieces_last_52,
        sum(case when week_start >= {{ day_of_the_groups() }} then pieces else 0 end)
            as pieces_afterwards
    from {{ ref('kpi_weekly') }}
),

from_the_groups as (
    select
        sum(case when pieces_last_52 is null then 1 else 0 end) as groups_without_pieces,
        sum(case when pieces_afterwards is null then 1 else 0 end)
            as groups_without_pieces_afterwards,
        sum(pieces_last_52) as pieces_last_52,
        sum(pieces_afterwards) as pieces_afterwards
    from {{ ref('customer_groups') }}
)

select 'a figure of a group is not what its customers add up to' as what_is_wrong
from compared
where group_is_shown
    and (
        found_customer_weeks_with_purchase is null
        or found_customer_weeks_with_purchase != customer_weeks_with_purchase
        or found_pieces_last_52 is null
        or found_pieces_last_52 != pieces_last_52
        or found_share_of_pieces_last_52 is null
        or abs(found_share_of_pieces_last_52 - pieces_last_52 / nullif(all_pieces_last_52, 0))
        > 0.000000001
        or found_spend_last_52 is null
        or abs(found_spend_last_52 - spend_in_billionths_last_52 / 1000000000)
        > 0.000000001 * (found_spend_last_52 + 1)
        or found_share_of_spend_last_52 is null
        or abs(
            found_share_of_spend_last_52
            - spend_in_billionths_last_52 / nullif(all_spend_in_billionths_last_52, 0)
        ) > 0.000000001
        or found_pieces_channel_2_last_52 is null
        or found_pieces_channel_2_last_52 != pieces_channel_2_last_52
        or found_pieces_channel_2_last_52 > found_pieces_last_52
        -- A group that bought nothing has no average price, so its index is empty.
        or (pieces_last_52 = 0 and found_price_index_last_52 is not null)
        or (
            pieces_last_52 > 0
            and (
                found_price_index_last_52 is null
                or abs(
                    found_price_index_last_52
                    - 100 * (spend_in_billionths_last_52 / nullif(pieces_last_52, 0))
                    / nullif(
                        all_spend_in_billionths_last_52 / nullif(all_pieces_last_52, 0), 0
                    )
                ) > 0.000000001 * (found_price_index_last_52 + 1)
            )
        )
        or (
            fashion_news_is_shown
            and (
                found_customers_with_fashion_news is null
                or found_customers_with_fashion_news != customers_with_fashion_news
            )
        )
        or (
            afterwards_is_shown
            and (
                found_customers_who_bought_afterwards is null
                or found_customers_who_bought_afterwards != customers_who_bought_afterwards
                or found_pieces_afterwards is null
                or found_pieces_afterwards != pieces_afterwards
                or found_share_of_pieces_afterwards is null
                or abs(
                    found_share_of_pieces_afterwards
                    - pieces_afterwards / nullif(all_pieces_afterwards, 0)
                ) > 0.000000001
                -- A group without any customer has no share of customers who bought.
                or (customers = 0 and found_share_who_bought_afterwards is not null)
                or (
                    customers > 0
                    and (
                        found_share_who_bought_afterwards is null
                        or abs(
                            found_share_who_bought_afterwards
                            - customers_who_bought_afterwards / nullif(customers, 0)
                        ) > 0.000000001
                    )
                )
            )
        )
    )

union all

select 'a figure about 1 to 9 customers is shown' as what_is_wrong
from compared
where (
    not group_is_shown
    and (
        found_customers_with_fashion_news is not null
        or found_customer_weeks_with_purchase is not null
        or found_pieces_last_52 is not null
        or found_share_of_pieces_last_52 is not null
        or found_spend_last_52 is not null
        or found_share_of_spend_last_52 is not null
        or found_pieces_channel_2_last_52 is not null
        or found_price_index_last_52 is not null
        or found_customers_who_bought_afterwards is not null
        or found_share_who_bought_afterwards is not null
        or found_pieces_afterwards is not null
        or found_share_of_pieces_afterwards is not null
    )
)
or (not fashion_news_is_shown and found_customers_with_fashion_news is not null)
or (
    not afterwards_is_shown
    and (
        found_customers_who_bought_afterwards is not null
        or found_share_who_bought_afterwards is not null
        or found_pieces_afterwards is not null
        or found_share_of_pieces_afterwards is not null
    )
)

union all

select 'a group that cannot have bought in the 52 weeks did buy in them' as what_is_wrong
from compared
-- 7 is "Gone" and 8 is "No purchase yet".
where group_order >= 7
    and (pieces_last_52 != 0 or customer_weeks_with_purchase != 0)

union all

select 'the pieces of the groups are not the pieces of the weekly sales' as what_is_wrong
from from_the_groups
cross join weekly_sales
where (
    from_the_groups.groups_without_pieces = 0
    and from_the_groups.pieces_last_52 != weekly_sales.pieces_last_52
)
or (
    from_the_groups.groups_without_pieces_afterwards = 0
    and from_the_groups.pieces_afterwards != weekly_sales.pieces_afterwards
)
