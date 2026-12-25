-- Question 6: how many of the first year's customers were kept in the second year?
--
-- Every customer who bought in year 1 or year 2 falls into one of three groups:
--
--   kept   bought in both years
--   lost   bought in the first year only
--   new    bought in the second year only
--
-- One row per group, with what the group bought and spent in each year.
--
-- "New" means new to these two years. The data starts in September 2018, so a customer who
-- last bought before that and came back in year 2 counts as new here. In the same way "lost"
-- means not seen in year 2. kpi_weekly explains how the years are counted.
with customers as (
    select
        customer_weeks.customer_key,
        sum(case when weeks.data_year = 1 then customer_weeks.pieces else 0 end) as pieces_year_1,
        sum(case when weeks.data_year = 2 then customer_weeks.pieces else 0 end) as pieces_year_2,
        sum(case when weeks.data_year = 1 then customer_weeks.spend else 0 end) as spend_year_1,
        sum(case when weeks.data_year = 2 then customer_weeks.spend else 0 end) as spend_year_2
    from {{ ref('fct_customer_week') }} as customer_weeks
    inner join {{ ref('kpi_weekly') }} as weeks
        on customer_weeks.week_start = weeks.week_start
    where weeks.data_year is not null
    group by customer_weeks.customer_key
),

sorted as (
    select
        case
            when pieces_year_1 > 0 and pieces_year_2 > 0 then 1
            when pieces_year_1 > 0 then 2
            else 3
        end as group_order,
        pieces_year_1,
        pieces_year_2,
        spend_year_1,
        spend_year_2
    from customers
),

by_group as (
    select
        group_order,
        count(*) as customers,
        sum(pieces_year_1) as pieces_year_1,
        sum(pieces_year_2) as pieces_year_2,
        sum(spend_year_1) as spend_year_1,
        sum(spend_year_2) as spend_year_2
    from sorted
    group by group_order
)

select
    group_order,
    case group_order
        when 1 then 'Kept: bought in both years'
        when 2 then 'Lost: bought in the first year only'
        else 'New: bought in the second year only'
    end as customer_group,
    customers,
    -- Of the customers who bought in year 1, the share in this group. Empty for the new ones.
    case
        when group_order in (1, 2)
            then customers / sum(case when group_order in (1, 2) then customers end) over ()
    end as share_of_year_1_customers,
    -- Of the customers who bought in year 2, the share in this group. Empty for the lost ones.
    case
        when group_order in (1, 3)
            then customers / sum(case when group_order in (1, 3) then customers end) over ()
    end as share_of_year_2_customers,
    pieces_year_1,
    pieces_year_2,
    spend_year_1,
    spend_year_2,
    spend_year_1 / nullif(sum(spend_year_1) over (), 0) as share_of_spend_year_1,
    spend_year_2 / nullif(sum(spend_year_2) over (), 0) as share_of_spend_year_2
from by_group
