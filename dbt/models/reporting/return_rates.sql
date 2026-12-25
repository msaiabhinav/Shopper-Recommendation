-- Question 4: how many customers come back after a purchase, and how soon?
--
-- Take a customer who bought in some week. Did the same customer buy again in a later week,
-- within 1, 2, 4, 8, 13, 26 or 52 weeks? This table says for what share of them the answer
-- is yes. One row per number of weeks.
--
-- Who is counted. Every customer in every week of year 1 in which they bought. A customer
-- who bought in ten weeks of that year is counted ten times, once for each of those weeks.
-- So the answer reads: "of the customers who buy in a week, this share is back within N
-- weeks."
--
-- Why only year 1. To know whether someone came back within 52 weeks, the data must go on
-- for 52 more weeks. That is true for every week of year 1 and for no week of year 2. All
-- seven rows use the same customers and weeks, so they can be compared with each other.
with customer_weeks as (
    select
        customer_key,
        week_start,
        lead(week_start) over (partition by customer_key order by week_start) as next_week_start
    from {{ ref('fct_customer_week') }}
),

-- weeks_until_next is 1 when the customer bought again in the very next week. It is empty
-- when the customer never bought again before the data ends.
first_year as (
    select
        customer_weeks.customer_key,
        customer_weeks.week_start,
        {{ dbt.datediff('customer_weeks.week_start', 'customer_weeks.next_week_start', 'day') }} / 7
            as weeks_until_next
    from customer_weeks
    inner join {{ ref('kpi_weekly') }} as weeks
        on customer_weeks.week_start = weeks.week_start
    where weeks.data_year = 1
),

horizons as (
    select 1 as within_weeks
    union all select 2
    union all select 4
    union all select 8
    union all select 13
    union all select 26
    union all select 52
),

counted as (
    select
        horizons.within_weeks,
        count(*) as customer_weeks,
        sum(case when first_year.weeks_until_next <= horizons.within_weeks then 1 else 0 end)
            as came_back
    from first_year
    cross join horizons
    group by horizons.within_weeks
)

select
    within_weeks,
    customer_weeks,
    came_back,
    came_back / customer_weeks as share_came_back
from counted
