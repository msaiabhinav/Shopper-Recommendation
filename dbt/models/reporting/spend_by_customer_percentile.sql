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
--
-- For the same reason the spend that sorts the customers is added up in whole numbers. Every
-- price is first turned into a whole number of billionths of a price unit, and a half is
-- rounded up. Whole numbers give the same total in whatever order they are added. A sum of
-- decimal numbers does not: its last digits depend on the order, and BigQuery adds in
-- another order on every build. Sorted by such a sum, customers with the same spend changed
-- places from one build to the next, and a few pieces moved between neighbouring parts.
--
-- The spend that the table shows is still the plain sum of the prices.
with customers as (
    select
        customer_key,
        count(*) as pieces,
        sum(price) as spend,
        sum(cast(round(price * 1000000000) as int64)) as spend_in_billionths
    from {{ ref('fct_purchases') }}
    group by customer_key
),

in_a_line as (
    select
        customer_key,
        pieces,
        spend,
        ntile(100) over (order by spend_in_billionths desc, customer_key) as percentile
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
