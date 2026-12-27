-- Stage 2B: who is in each customer group, by age.
--
-- One row per customer group and age group: 8 times 9 rows. The customer groups are those of
-- dim_customer_groups, on the day of the groups, 1 Jul 2020. The age groups are those of
-- question 7 of step 1.2 (customers_by_age_group.sql), and a check makes sure that the two
-- tables count the same customers in every age group.
--
-- The age is the one in the customer file. It is one number for each customer and does not
-- change over the two years. Ages are shown in groups only, never for a single customer.
--
--   customers        how many customers of the customer group are in the age group
--   share_of_group   the same as a share of all customers of the customer group
--
-- A count of 1 to 9 customers is left empty, together with its share: the smallest group
-- that a result may speak of has ten (the setting "smallest_group" in dbt_project.yml). A
-- count of nobody is shown.
with all_groups as (
    {{ all_customer_groups() }}
),

all_age_groups as (
    {%- for number in range(1, 10) %}
    select {{ number }} as age_group_order
    {%- if not loop.last %}
    union all
    {%- endif %}
    {%- endfor %}
),

sorted as (
    select
        grouped.group_order,
        case
            when customers.age is null then 9
            when customers.age < 20 then 1
            when customers.age < 25 then 2
            when customers.age < 30 then 3
            when customers.age < 40 then 4
            when customers.age < 50 then 5
            when customers.age < 60 then 6
            when customers.age < 70 then 7
            else 8
        end as age_group_order
    from {{ ref('dim_customer_groups') }} as grouped
    inner join {{ ref('dim_customers') }} as customers
        on grouped.customer_key = customers.customer_key
),

counted as (
    select
        group_order,
        age_group_order,
        count(*) as customers
    from sorted
    group by group_order, age_group_order
),

-- Every pair of a customer group and an age group has a row, also one without a customer.
complete as (
    select
        all_groups.group_order,
        all_age_groups.age_group_order,
        coalesce(counted.customers, 0) as customers
    from all_groups
    cross join all_age_groups
    left join counted
        on all_groups.group_order = counted.group_order
        and all_age_groups.age_group_order = counted.age_group_order
),

with_the_rule as (
    select
        complete.*,
        customers = 0 or customers >= {{ var('smallest_group') }} as is_shown,
        sum(customers) over (partition by group_order) as customers_of_the_group
    from complete
)

select
    group_order,
    {{ customer_group_name('group_order') }} as customer_group,
    age_group_order,
    case age_group_order
        when 1 then '16 to 19'
        when 2 then '20 to 24'
        when 3 then '25 to 29'
        when 4 then '30 to 39'
        when 5 then '40 to 49'
        when 6 then '50 to 59'
        when 7 then '60 to 69'
        when 8 then '70 and older'
        else 'Age not known'
    end as age_group,
    case when is_shown then customers end as customers,
    case when is_shown then customers / nullif(customers_of_the_group, 0) end
        as share_of_group
from with_the_rule
