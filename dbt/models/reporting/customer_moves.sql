-- Stage 2B, step 2B.2: how many customers moved from each group to each group over a year.
--
-- dim_customer_moves sorts every customer of the customer file into a group on two days:
-- the earlier day, 25 Sep 2019, and the later day, 23 Sep 2020, the morning after the last
-- day of the data. This table counts the customers of every pair of an earlier group and a
-- later group. The earlier day has six groups and the later day has eight, so the table has
-- 6 times 8 rows. A pair that no customer is in keeps its row, with a count of nobody.
--
--   customers                        how many customers were in the earlier group on the
--                                    earlier day and are in the later group on the later day
--   customers_of_the_earlier_group   how many customers the earlier group had in all
--   share_of_the_earlier_group       customers as a share of them: of the customers who
--                                    were in the earlier group, the share who are in the
--                                    later group a year later
--   customers_of_the_later_group     how many customers the later group has in all
--   share_of_the_later_group         customers as a share of them: of the customers who are
--                                    in the later group, the share who came from the earlier
--                                    group
--
-- Ten of the pairs cannot happen. A customer of one of the five earlier groups that bought
-- in year 1 has bought before the later day, and before its 52 weeks. So a year later they
-- are neither "New" nor in "No purchase yet". Those pairs count nobody.
--
-- "Gone or No purchase yet" holds every customer of the file who did not buy in year 1.
-- Whoever of them is in a group that buys a year later made their first purchase of these
-- two years in year 2. The file lists nobody who never became a customer, so the shares of
-- that earlier group say how the file is made up. The share of a later group that came from
-- it says something: which part of that group had not bought in the year before.
--
-- A count of 1 to 9 customers is left empty, and so is a share that rests on it: the
-- smallest group that a result may speak of has ten (the setting "smallest_group" in
-- dbt_project.yml).
with earlier_groups as (
    {{ earlier_customer_groups() }}
),

later_groups as (
    {{ all_customer_groups() }}
),

counted as (
    select
        earlier_group_order,
        later_group_order,
        count(*) as customers
    from {{ ref('dim_customer_moves') }}
    group by earlier_group_order, later_group_order
),

-- Every pair has a row, also one without a customer.
complete as (
    select
        earlier_groups.group_order as earlier_group_order,
        later_groups.group_order as later_group_order,
        coalesce(counted.customers, 0) as customers
    from earlier_groups
    cross join later_groups
    left join counted
        on earlier_groups.group_order = counted.earlier_group_order
        and later_groups.group_order = counted.later_group_order
),

with_the_groups as (
    select
        earlier_group_order,
        later_group_order,
        customers,
        sum(customers) over (partition by earlier_group_order)
            as customers_of_the_earlier_group,
        sum(customers) over (partition by later_group_order) as customers_of_the_later_group
    from complete
),

-- A count of customers may be shown if it is nobody or at least as many as the smallest
-- group that a result may speak of.
with_the_rule as (
    select
        with_the_groups.*,
        customers = 0 or customers >= {{ var('smallest_group') }} as count_is_shown,
        customers_of_the_earlier_group = 0
        or customers_of_the_earlier_group >= {{ var('smallest_group') }}
            as earlier_group_is_shown,
        customers_of_the_later_group = 0
        or customers_of_the_later_group >= {{ var('smallest_group') }} as later_group_is_shown
    from with_the_groups
)

select
    earlier_group_order,
    {{ earlier_group_name('earlier_group_order') }} as earlier_group,
    later_group_order,
    {{ customer_group_name('later_group_order') }} as later_group,
    case when count_is_shown then customers end as customers,
    case when earlier_group_is_shown then customers_of_the_earlier_group end
        as customers_of_the_earlier_group,
    case
        when count_is_shown and earlier_group_is_shown
            then customers / nullif(customers_of_the_earlier_group, 0)
    end as share_of_the_earlier_group,
    case when later_group_is_shown then customers_of_the_later_group end
        as customers_of_the_later_group,
    case
        when count_is_shown and later_group_is_shown
            then customers / nullif(customers_of_the_later_group, 0)
    end as share_of_the_later_group
from with_the_rule
