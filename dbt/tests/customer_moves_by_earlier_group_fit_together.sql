-- customer_moves_by_earlier_group says for every group of the earlier day how many of its
-- customers bought in the year that followed, how often they bought before and after, and
-- what the group was worth in each year. This check counts every figure a second time, from
-- the customers of each group and their customer-weeks, with the two years taken from the
-- calendar of the project (kpi_weekly). It returns a row for everything that cannot be
-- right:
--
--   the table does not have exactly the six groups of the earlier day, each once, under its
--   own name
--   a figure of a group is not what its customers add up to, or a share is not the figure
--   divided by the whole
--   a figure about 1 to 9 customers is shown, or a figure of a group that may be shown is
--   empty
--   "Gone or No purchase yet" bought something in year 1, against its rule
--   the pieces of all groups together are not the pieces of the weekly sales of that year
--   the customers of a group are not the customers that customer_moves gives the same group
with calendar as (
    select
        week_start,
        data_year
    from {{ ref('kpi_weekly') }}
    where data_year is not null
),

-- What each customer bought in each of the two years. One row per customer who bought at
-- least once in them.
by_customer as (
    select
        customer_weeks.customer_key,
        sum(case when calendar.data_year = 1 then 1 else 0 end) as weeks_with_purchase_year_1,
        sum(case when calendar.data_year = 2 then 1 else 0 end) as weeks_with_purchase_year_2,
        sum(case when calendar.data_year = 1 then customer_weeks.pieces else 0 end)
            as pieces_year_1,
        sum(case when calendar.data_year = 2 then customer_weeks.pieces else 0 end)
            as pieces_year_2,
        sum(
            case when calendar.data_year = 1 then customer_weeks.spend_in_billionths else 0 end
        ) as spend_in_billionths_year_1,
        sum(
            case when calendar.data_year = 2 then customer_weeks.spend_in_billionths else 0 end
        ) as spend_in_billionths_year_2
    from {{ ref('fct_customer_week') }} as customer_weeks
    inner join calendar
        on customer_weeks.week_start = calendar.week_start
    group by customer_weeks.customer_key
),

counted as (
    select
        moves.earlier_group_order,
        count(*) as customers,
        sum(case when coalesce(by_customer.weeks_with_purchase_year_2, 0) > 0 then 1 else 0 end)
            as customers_who_bought_in_year_2,
        coalesce(sum(by_customer.weeks_with_purchase_year_1), 0)
            as customer_weeks_with_purchase_year_1,
        coalesce(sum(by_customer.weeks_with_purchase_year_2), 0)
            as customer_weeks_with_purchase_year_2,
        coalesce(sum(by_customer.pieces_year_1), 0) as pieces_year_1,
        coalesce(sum(by_customer.pieces_year_2), 0) as pieces_year_2,
        coalesce(sum(by_customer.spend_in_billionths_year_1), 0) as spend_in_billionths_year_1,
        coalesce(sum(by_customer.spend_in_billionths_year_2), 0) as spend_in_billionths_year_2
    from {{ ref('dim_customer_moves') }} as moves
    left join by_customer
        on moves.customer_key = by_customer.customer_key
    group by moves.earlier_group_order
),

earlier_groups as (
    {{ earlier_customer_groups() }}
),

-- Everything that was sold in each year, to all customers together.
sold as (
    select
        sum(pieces_year_1) as pieces_year_1,
        sum(pieces_year_2) as pieces_year_2,
        sum(spend_in_billionths_year_1) as spend_in_billionths_year_1,
        sum(spend_in_billionths_year_2) as spend_in_billionths_year_2
    from by_customer
),

all_customers as (
    select count(*) as customers
    from {{ ref('dim_customers') }}
),

expected as (
    select
        earlier_groups.group_order as earlier_group_order,
        coalesce(counted.customers, 0) as customers,
        coalesce(counted.customers_who_bought_in_year_2, 0) as customers_who_bought_in_year_2,
        coalesce(counted.customer_weeks_with_purchase_year_1, 0)
            as customer_weeks_with_purchase_year_1,
        coalesce(counted.customer_weeks_with_purchase_year_2, 0)
            as customer_weeks_with_purchase_year_2,
        coalesce(counted.pieces_year_1, 0) as pieces_year_1,
        coalesce(counted.pieces_year_2, 0) as pieces_year_2,
        coalesce(counted.spend_in_billionths_year_1, 0) as spend_in_billionths_year_1,
        coalesce(counted.spend_in_billionths_year_2, 0) as spend_in_billionths_year_2
    from earlier_groups
    left join counted
        on earlier_groups.group_order = counted.earlier_group_order
),

found_groups as (
    select
        earlier_group_order,
        count(*) as how_often,
        min(earlier_group) as earlier_group
    from {{ ref('customer_moves_by_earlier_group') }}
    group by earlier_group_order
),

compared as (
    select
        expected.earlier_group_order,
        expected.customers = 0 or expected.customers >= {{ var('smallest_group') }}
            as group_is_shown,
        expected.customers_who_bought_in_year_2 = 0
        or expected.customers_who_bought_in_year_2 >= {{ var('smallest_group') }}
            as year_2_is_shown,
        expected.customers,
        expected.customers_who_bought_in_year_2,
        expected.customer_weeks_with_purchase_year_1,
        expected.customer_weeks_with_purchase_year_2,
        expected.pieces_year_1,
        expected.pieces_year_2,
        expected.spend_in_billionths_year_1,
        expected.spend_in_billionths_year_2,
        all_customers.customers as all_customers,
        sold.pieces_year_1 as all_pieces_year_1,
        sold.pieces_year_2 as all_pieces_year_2,
        sold.spend_in_billionths_year_1 as all_spend_in_billionths_year_1,
        sold.spend_in_billionths_year_2 as all_spend_in_billionths_year_2,
        found.customers as found_customers,
        found.share_of_customers as found_share_of_customers,
        found.customers_who_bought_in_year_2 as found_customers_who_bought_in_year_2,
        found.share_who_bought_in_year_2 as found_share_who_bought_in_year_2,
        found.customer_weeks_with_purchase_year_1 as found_customer_weeks_with_purchase_year_1,
        found.customer_weeks_with_purchase_year_2 as found_customer_weeks_with_purchase_year_2,
        found.pieces_year_1 as found_pieces_year_1,
        found.share_of_pieces_year_1 as found_share_of_pieces_year_1,
        found.pieces_year_2 as found_pieces_year_2,
        found.share_of_pieces_year_2 as found_share_of_pieces_year_2,
        found.spend_year_1 as found_spend_year_1,
        found.share_of_spend_year_1 as found_share_of_spend_year_1,
        found.spend_year_2 as found_spend_year_2,
        found.share_of_spend_year_2 as found_share_of_spend_year_2
    from expected
    cross join sold
    cross join all_customers
    left join {{ ref('customer_moves_by_earlier_group') }} as found
        on expected.earlier_group_order = found.earlier_group_order
),

-- The weekly sales of step 1.2, added up over each of the two years.
weekly_sales as (
    select
        sum(case when data_year = 1 then pieces else 0 end) as pieces_year_1,
        sum(case when data_year = 2 then pieces else 0 end) as pieces_year_2
    from {{ ref('kpi_weekly') }}
),

from_the_groups as (
    select
        sum(case when pieces_year_1 is null then 1 else 0 end) as groups_without_year_1,
        sum(case when pieces_year_2 is null then 1 else 0 end) as groups_without_year_2,
        sum(pieces_year_1) as pieces_year_1,
        sum(pieces_year_2) as pieces_year_2
    from {{ ref('customer_moves_by_earlier_group') }}
),

-- The size that the table of moves gives each earlier group. It is the same in the eight
-- rows of a group.
in_the_table_of_moves as (
    select
        earlier_group_order,
        min(customers_of_the_earlier_group) as lowest,
        max(customers_of_the_earlier_group) as highest,
        sum(case when customers_of_the_earlier_group is null then 1 else 0 end) as not_shown
    from {{ ref('customer_moves') }}
    group by earlier_group_order
)

select 'a group of the earlier day is missing, is there twice or has a wrong name'
    as what_is_wrong
from expected
full outer join found_groups
    on expected.earlier_group_order = found_groups.earlier_group_order
where expected.earlier_group_order is null
    or found_groups.earlier_group_order is null
    or found_groups.how_often != 1
    or found_groups.earlier_group is null
    or found_groups.earlier_group != {{ earlier_group_name('expected.earlier_group_order') }}

union all

select 'a figure of a group is not what its customers add up to' as what_is_wrong
from compared
where group_is_shown
    and (
        found_customers is null
        or found_customers != customers
        or found_share_of_customers is null
        or abs(found_share_of_customers - customers / nullif(all_customers, 0)) > 0.000000001
        or found_customer_weeks_with_purchase_year_1 is null
        or found_customer_weeks_with_purchase_year_1 != customer_weeks_with_purchase_year_1
        or found_pieces_year_1 is null
        or found_pieces_year_1 != pieces_year_1
        or found_share_of_pieces_year_1 is null
        or abs(found_share_of_pieces_year_1 - pieces_year_1 / nullif(all_pieces_year_1, 0))
        > 0.000000001
        or found_spend_year_1 is null
        or abs(found_spend_year_1 - spend_in_billionths_year_1 / 1000000000)
        > 0.000000001 * (found_spend_year_1 + 1)
        or found_share_of_spend_year_1 is null
        or abs(
            found_share_of_spend_year_1
            - spend_in_billionths_year_1 / nullif(all_spend_in_billionths_year_1, 0)
        ) > 0.000000001
        or (
            year_2_is_shown
            and (
                found_customers_who_bought_in_year_2 is null
                or found_customers_who_bought_in_year_2 != customers_who_bought_in_year_2
                or found_customer_weeks_with_purchase_year_2 is null
                or found_customer_weeks_with_purchase_year_2
                != customer_weeks_with_purchase_year_2
                or found_pieces_year_2 is null
                or found_pieces_year_2 != pieces_year_2
                or found_share_of_pieces_year_2 is null
                or abs(
                    found_share_of_pieces_year_2 - pieces_year_2 / nullif(all_pieces_year_2, 0)
                ) > 0.000000001
                or found_spend_year_2 is null
                or abs(found_spend_year_2 - spend_in_billionths_year_2 / 1000000000)
                > 0.000000001 * (found_spend_year_2 + 1)
                or found_share_of_spend_year_2 is null
                or abs(
                    found_share_of_spend_year_2
                    - spend_in_billionths_year_2 / nullif(all_spend_in_billionths_year_2, 0)
                ) > 0.000000001
                -- A group without any customer has no share of customers who bought.
                or (customers = 0 and found_share_who_bought_in_year_2 is not null)
                or (
                    customers > 0
                    and (
                        found_share_who_bought_in_year_2 is null
                        or abs(
                            found_share_who_bought_in_year_2
                            - customers_who_bought_in_year_2 / nullif(customers, 0)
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
        found_customers is not null
        or found_share_of_customers is not null
        or found_customers_who_bought_in_year_2 is not null
        or found_share_who_bought_in_year_2 is not null
        or found_customer_weeks_with_purchase_year_1 is not null
        or found_customer_weeks_with_purchase_year_2 is not null
        or found_pieces_year_1 is not null
        or found_share_of_pieces_year_1 is not null
        or found_pieces_year_2 is not null
        or found_share_of_pieces_year_2 is not null
        or found_spend_year_1 is not null
        or found_share_of_spend_year_1 is not null
        or found_spend_year_2 is not null
        or found_share_of_spend_year_2 is not null
    )
)
or (
    not year_2_is_shown
    and (
        found_customers_who_bought_in_year_2 is not null
        or found_share_who_bought_in_year_2 is not null
        or found_customer_weeks_with_purchase_year_2 is not null
        or found_pieces_year_2 is not null
        or found_share_of_pieces_year_2 is not null
        or found_spend_year_2 is not null
        or found_share_of_spend_year_2 is not null
    )
)

union all

select 'a group that cannot have bought in year 1 did buy in it' as what_is_wrong
from compared
-- 7 is "Gone or No purchase yet".
where earlier_group_order = 7
    and (pieces_year_1 != 0 or customer_weeks_with_purchase_year_1 != 0)

union all

select 'the pieces of the groups are not the pieces of the weekly sales' as what_is_wrong
from from_the_groups
cross join weekly_sales
where (
    from_the_groups.groups_without_year_1 = 0
    and from_the_groups.pieces_year_1 != weekly_sales.pieces_year_1
)
or (
    from_the_groups.groups_without_year_2 = 0
    and from_the_groups.pieces_year_2 != weekly_sales.pieces_year_2
)

union all

select 'a group has another size here than in the table of moves' as what_is_wrong
from in_the_table_of_moves
inner join {{ ref('customer_moves_by_earlier_group') }} as by_group
    on in_the_table_of_moves.earlier_group_order = by_group.earlier_group_order
where in_the_table_of_moves.lowest != in_the_table_of_moves.highest
    -- A size that is left empty is left empty in both tables.
    or (in_the_table_of_moves.not_shown > 0) != (by_group.customers is null)
    or (
        by_group.customers is not null
        and in_the_table_of_moves.lowest != by_group.customers
    )
