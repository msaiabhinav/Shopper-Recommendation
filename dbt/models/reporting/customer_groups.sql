-- Stage 2B: the customer groups, how large each one is, what it is worth and what it did
-- next.
--
-- One row per customer group, eight in all. dim_customer_groups sorts every customer of the
-- customer file into one group, as the retailer would have seen them on the morning of the
-- day of the groups, 1 Jul 2020, and its file has the rule of each group. A group without
-- any customer keeps its row, with a count of nobody.
--
-- The row says three things about a group:
--
--   How large it is.
--   customers                      how many customers are in the group
--   share_of_customers             the same as a share of all customers of the customer file
--   customers_with_fashion_news    how many of them get the fashion news, regularly or
--                                  monthly, by the customer file
--
--   What it bought in the 52 weeks before the day of the groups.
--   customer_weeks_with_purchase   the weeks in which its customers bought, added up over
--                                  the customers. Divided by the customers it says in how
--                                  many of the 52 weeks a customer of the group bought.
--   pieces_last_52                 how many pieces they bought
--   share_of_pieces_last_52        the same as a share of all pieces sold in those weeks
--   spend_last_52                  what they spent, in the data's own price units. It is
--                                  not an amount in a currency.
--   share_of_spend_last_52         the same as a share of all that was spent in those weeks
--   pieces_channel_2_last_52       how many of the pieces came through sales channel 2
--   price_index_last_52            the average price of a piece of the group, compared with
--                                  the average price of all pieces of those weeks, which
--                                  is 100
--
--   What it did afterwards: in the weeks from the day of the groups to the end of the data,
--   1 Jul to 22 Sep 2020. These are the 12 live weeks. Nothing of them decides a group.
--   customers_who_bought_afterwards   how many customers of the group bought at least once
--   share_who_bought_afterwards       the same as a share of the customers of the group
--   pieces_afterwards                 how many pieces the group bought in those weeks
--   share_of_pieces_afterwards        the same as a share of all pieces sold in those weeks
--
-- The groups "Gone" and "No purchase yet" bought nothing in the 52 weeks, by their rules.
-- "No purchase yet" holds every customer of the file without a purchase before the day of
-- the groups. Whoever of them bought afterwards made a first purchase in those weeks.
--
-- A figure about 1 to 9 customers is left empty: the smallest group that a result may speak
-- of has ten (the setting "smallest_group" in dbt_project.yml). A group of that size keeps
-- its row and its name and loses all its figures.
--
-- Every sum of money is added up in whole billionths of a price unit and divided at the end,
-- so the table comes out the same on every build (models/marts/fct_customer_week.sql says
-- why).
with all_groups as (
    {{ all_customer_groups() }}
),

members as (
    select
        grouped.group_order,
        grouped.customer_key,
        grouped.weeks_with_purchase_last_52,
        grouped.pieces_last_52,
        grouped.spend_in_billionths_last_52,
        grouped.pieces_channel_2_last_52,
        case
            when customers.fashion_news_frequency in ('REGULARLY', 'MONTHLY') then 1
            else 0
        end as gets_fashion_news
    from {{ ref('dim_customer_groups') }} as grouped
    inner join {{ ref('dim_customers') }} as customers
        on grouped.customer_key = customers.customer_key
),

-- What each customer bought from the day of the groups on. A customer who did not buy in
-- those weeks has no row here.
afterwards as (
    select
        customer_key,
        sum(pieces) as pieces
    from {{ ref('fct_customer_week') }}
    where week_start >= {{ day_of_the_groups() }}
    group by customer_key
),

counted as (
    select
        members.group_order,
        count(*) as customers,
        sum(members.gets_fashion_news) as customers_with_fashion_news,
        sum(members.weeks_with_purchase_last_52) as customer_weeks_with_purchase,
        sum(members.pieces_last_52) as pieces_last_52,
        sum(members.spend_in_billionths_last_52) as spend_in_billionths_last_52,
        sum(members.pieces_channel_2_last_52) as pieces_channel_2_last_52,
        sum(case when afterwards.customer_key is null then 0 else 1 end)
            as customers_who_bought_afterwards,
        coalesce(sum(afterwards.pieces), 0) as pieces_afterwards
    from members
    left join afterwards
        on members.customer_key = afterwards.customer_key
    group by members.group_order
),

-- Every group has a row, also one without a customer.
complete as (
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

-- A count of customers may be shown if it is nobody or at least as many as the smallest
-- group that a result may speak of.
with_the_rule as (
    select
        complete.*,
        customers = 0 or customers >= {{ var('smallest_group') }} as group_is_shown,
        customers_with_fashion_news = 0
        or customers_with_fashion_news >= {{ var('smallest_group') }} as fashion_news_is_shown,
        customers_who_bought_afterwards = 0
        or customers_who_bought_afterwards >= {{ var('smallest_group') }}
            as afterwards_is_shown,
        sum(customers) over () as all_customers,
        sum(pieces_last_52) over () as all_pieces_last_52,
        sum(spend_in_billionths_last_52) over () as all_spend_in_billionths_last_52,
        sum(pieces_afterwards) over () as all_pieces_afterwards
    from complete
)

select
    group_order,
    {{ customer_group_name('group_order') }} as customer_group,
    case when group_is_shown then customers end as customers,
    case when group_is_shown then customers / nullif(all_customers, 0) end
        as share_of_customers,
    case when group_is_shown and fashion_news_is_shown then customers_with_fashion_news end
        as customers_with_fashion_news,
    case when group_is_shown then customer_weeks_with_purchase end
        as customer_weeks_with_purchase,
    case when group_is_shown then pieces_last_52 end as pieces_last_52,
    case when group_is_shown then pieces_last_52 / nullif(all_pieces_last_52, 0) end
        as share_of_pieces_last_52,
    case when group_is_shown then spend_in_billionths_last_52 / 1000000000 end
        as spend_last_52,
    case
        when group_is_shown
            then spend_in_billionths_last_52 / nullif(all_spend_in_billionths_last_52, 0)
    end as share_of_spend_last_52,
    case when group_is_shown then pieces_channel_2_last_52 end as pieces_channel_2_last_52,
    case
        when group_is_shown
            then
                100 * (spend_in_billionths_last_52 / nullif(pieces_last_52, 0))
                / nullif(all_spend_in_billionths_last_52 / nullif(all_pieces_last_52, 0), 0)
    end as price_index_last_52,
    case when group_is_shown and afterwards_is_shown then customers_who_bought_afterwards end
        as customers_who_bought_afterwards,
    case
        when group_is_shown and afterwards_is_shown
            then customers_who_bought_afterwards / nullif(customers, 0)
    end as share_who_bought_afterwards,
    case when group_is_shown and afterwards_is_shown then pieces_afterwards end
        as pieces_afterwards,
    case
        when group_is_shown and afterwards_is_shown
            then pieces_afterwards / nullif(all_pieces_afterwards, 0)
    end as share_of_pieces_afterwards
from with_the_rule
