-- Question 5: how much of the sales comes from the best customers?
--
-- Every customer who bought is put in a line, from the one who spent the most to the one who
-- spent the least, over the whole time of the data. The line is cut into 100 parts of equal
-- size. Part 1 is the top 1% of the customers, part 100 the bottom 1%.
--
-- One row per part: how many customers it holds, what they spent, and which share of all
-- spend that is. cumulative_share_of_spend adds the shares up from the top, so the row of
-- part 10 says which share of the spend the top 10% of the customers stand for.
--
-- Customers with the same spend are put in the order of their customer number, so that the
-- table comes out the same every time it is built.
with customers as (
    select
        customer_key,
        sum(pieces) as pieces,
        sum(spend) as spend
    from {{ ref('fct_customer_week') }}
    group by customer_key
),

in_a_line as (
    select
        customer_key,
        pieces,
        spend,
        ntile(100) over (order by spend desc, customer_key) as percentile
    from customers
),

parts as (
    select
        percentile,
        count(*) as customers,
        sum(pieces) as pieces,
        sum(spend) as spend
    from in_a_line
    group by percentile
),

shares as (
    select
        percentile,
        customers,
        pieces,
        spend,
        pieces / sum(pieces) over () as share_of_pieces,
        spend / sum(spend) over () as share_of_spend
    from parts
)

select
    percentile,
    customers,
    pieces,
    spend,
    share_of_pieces,
    share_of_spend,
    sum(share_of_spend) over (order by percentile) as cumulative_share_of_spend
from shares
