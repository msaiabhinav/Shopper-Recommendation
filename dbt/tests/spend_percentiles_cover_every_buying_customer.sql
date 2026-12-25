-- spend_by_customer_percentile cuts the customers who bought into 100 parts, from the
-- highest spend to the lowest. This check returns a row for everything that cannot be right:
--
--   the parts together are not exactly the customers who bought, with their pieces and spend
--   the shares of spend do not add up to 1
--   two parts differ in size by more than one customer
--   a part further down the line has a higher average spend than the part above it
with from_customer_weeks as (
    select
        count(distinct customer_key) as customers,
        sum(pieces) as pieces,
        sum(spend) as spend
    from {{ ref('fct_customer_week') }}
),

from_the_parts as (
    select
        sum(customers) as customers,
        sum(pieces) as pieces,
        sum(spend) as spend,
        max(cumulative_share_of_spend) as last_cumulative_share,
        max(customers) - min(customers) as largest_difference_in_size
    from {{ ref('spend_by_customer_percentile') }}
),

in_a_row as (
    select
        percentile,
        spend / customers as average_spend,
        lag(spend / customers) over (order by percentile) as average_spend_of_the_part_above
    from {{ ref('spend_by_customer_percentile') }}
)

select 'the parts are not exactly the customers who bought' as what_is_wrong
from from_customer_weeks
cross join from_the_parts
where from_customer_weeks.customers != from_the_parts.customers
    or from_customer_weeks.pieces != from_the_parts.pieces
    or abs(from_customer_weeks.spend - from_the_parts.spend)
    > 0.000000001 * from_customer_weeks.spend
    or abs(from_the_parts.last_cumulative_share - 1) > 0.000000001
    or from_the_parts.largest_difference_in_size > 1

union all

select 'a part has a higher average spend than the part above it' as what_is_wrong
from in_a_row
where average_spend > average_spend_of_the_part_above * 1.000000001
