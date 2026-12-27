-- Stage 2B, step 2B.2: what each group of the earlier day did in the year that followed.
--
-- One row per group of the earlier day, 25 Sep 2019, six in all. dim_customer_moves sorts
-- every customer of the customer file into one of them, from their purchases in the 52 weeks
-- before that day. Those weeks are year 1 of the data. The 52 weeks from that day to the end
-- of the data are year 2. Nothing of year 2 decides a group of the earlier day, so year 2
-- shows what a group did afterwards. A group without any customer keeps its row, with a
-- count of nobody.
--
--   How large the group is.
--   customers                             how many customers were in the group
--   share_of_customers                    the same as a share of all customers of the file
--
--   How many of them bought in the year afterwards.
--   customers_who_bought_in_year_2        how many bought at least once in year 2
--   share_who_bought_in_year_2            the same as a share of the customers of the group
--
--   How often they bought, before and after.
--   customer_weeks_with_purchase_year_1   the weeks in which its customers bought in year 1,
--                                         added up over the customers. Divided by the
--                                         customers it says in how many of the 52 weeks a
--                                         customer of the group bought.
--   customer_weeks_with_purchase_year_2   the same for year 2
--
--   What the group was worth, before and after.
--   pieces_year_1, pieces_year_2          how many pieces the group bought in each year
--   share_of_pieces_year_1, share_of_pieces_year_2
--                                         the same as a share of all pieces sold in the year
--   spend_year_1, spend_year_2            what the group spent in each year, in the data's
--                                         own price units. It is not an amount in a currency.
--   share_of_spend_year_1, share_of_spend_year_2
--                                         the same as a share of all that was spent in the
--                                         year
--
-- "Gone or No purchase yet" bought nothing in year 1, by its rule. It holds every customer of
-- the file who did not buy in that year. Whoever of them bought in year 2 made their first
-- purchase of these two years then. So its share who bought in year 2 says how the customer
-- file is made up, and nothing about what people do who have not bought yet. Its shares of
-- the pieces and of the spend of year 2 do say something: how much of the year's sales came
-- from customers who had not bought in the year before.
--
-- A figure about 1 to 9 customers is left empty: the smallest group that a result may speak
-- of has ten (the setting "smallest_group" in dbt_project.yml). A group of that size keeps
-- its row and its name and loses all its figures. If 1 to 9 of its customers bought in
-- year 2, the figures of year 2 are left empty.
--
-- Every sum of money is added up in whole billionths of a price unit and divided at the end,
-- so the table comes out the same on every build (models/marts/fct_customer_week.sql says
-- why).
with earlier_groups as (
    {{ earlier_customer_groups() }}
),

counted as (
    select
        earlier_group_order,
        count(*) as customers,
        sum(case when weeks_with_purchase_year_2 > 0 then 1 else 0 end)
            as customers_who_bought_in_year_2,
        sum(weeks_with_purchase_year_1) as customer_weeks_with_purchase_year_1,
        sum(weeks_with_purchase_year_2) as customer_weeks_with_purchase_year_2,
        sum(pieces_year_1) as pieces_year_1,
        sum(pieces_year_2) as pieces_year_2,
        sum(spend_in_billionths_year_1) as spend_in_billionths_year_1,
        sum(spend_in_billionths_year_2) as spend_in_billionths_year_2
    from {{ ref('dim_customer_moves') }}
    group by earlier_group_order
),

-- Every group has a row, also one without a customer.
complete as (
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

-- A count of customers may be shown if it is nobody or at least as many as the smallest
-- group that a result may speak of.
with_the_rule as (
    select
        complete.*,
        customers = 0 or customers >= {{ var('smallest_group') }} as group_is_shown,
        customers_who_bought_in_year_2 = 0
        or customers_who_bought_in_year_2 >= {{ var('smallest_group') }} as year_2_is_shown,
        sum(customers) over () as all_customers,
        sum(pieces_year_1) over () as all_pieces_year_1,
        sum(pieces_year_2) over () as all_pieces_year_2,
        sum(spend_in_billionths_year_1) over () as all_spend_in_billionths_year_1,
        sum(spend_in_billionths_year_2) over () as all_spend_in_billionths_year_2
    from complete
)

select
    earlier_group_order,
    {{ earlier_group_name('earlier_group_order') }} as earlier_group,
    case when group_is_shown then customers end as customers,
    case when group_is_shown then customers / nullif(all_customers, 0) end
        as share_of_customers,
    case when group_is_shown and year_2_is_shown then customers_who_bought_in_year_2 end
        as customers_who_bought_in_year_2,
    case
        when group_is_shown and year_2_is_shown
            then customers_who_bought_in_year_2 / nullif(customers, 0)
    end as share_who_bought_in_year_2,
    case when group_is_shown then customer_weeks_with_purchase_year_1 end
        as customer_weeks_with_purchase_year_1,
    case when group_is_shown and year_2_is_shown then customer_weeks_with_purchase_year_2 end
        as customer_weeks_with_purchase_year_2,
    case when group_is_shown then pieces_year_1 end as pieces_year_1,
    case when group_is_shown then pieces_year_1 / nullif(all_pieces_year_1, 0) end
        as share_of_pieces_year_1,
    case when group_is_shown and year_2_is_shown then pieces_year_2 end as pieces_year_2,
    case
        when group_is_shown and year_2_is_shown
            then pieces_year_2 / nullif(all_pieces_year_2, 0)
    end as share_of_pieces_year_2,
    case when group_is_shown then spend_in_billionths_year_1 / 1000000000 end
        as spend_year_1,
    case
        when group_is_shown
            then spend_in_billionths_year_1 / nullif(all_spend_in_billionths_year_1, 0)
    end as share_of_spend_year_1,
    case
        when group_is_shown and year_2_is_shown
            then spend_in_billionths_year_2 / 1000000000
    end as spend_year_2,
    case
        when group_is_shown and year_2_is_shown
            then spend_in_billionths_year_2 / nullif(all_spend_in_billionths_year_2, 0)
    end as share_of_spend_year_2
from with_the_rule
