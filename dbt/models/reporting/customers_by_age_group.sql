-- Question 7: which age groups buy the most?
--
-- One row per age group, and one row for the customers whose age is not known. For each:
-- how many customers it has, how many of them bought, and what they bought and spent over
-- the whole time of the data.
--
-- The age is the one in the customer file. It is one number for each customer and does not
-- change over the two years. Ages are shown in groups only, never for a single customer.
--
-- price_index compares the average price of a piece in the group with the average price of
-- all pieces, which is 100.
with bought as (
    select
        customer_key,
        sum(pieces) as pieces,
        sum(spend) as spend
    from {{ ref('fct_customer_week') }}
    group by customer_key
),

sorted as (
    select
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
        end as age_group_order,
        case when bought.customer_key is null then 0 else 1 end as has_bought,
        coalesce(bought.pieces, 0) as pieces,
        coalesce(bought.spend, 0) as spend
    from {{ ref('dim_customers') }} as customers
    left join bought
        on customers.customer_key = bought.customer_key
),

by_group as (
    select
        age_group_order,
        count(*) as customers,
        sum(has_bought) as buying_customers,
        sum(pieces) as pieces,
        sum(spend) as spend
    from sorted
    group by age_group_order
)

select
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
    customers,
    customers / sum(customers) over () as share_of_customers,
    buying_customers,
    pieces,
    pieces / sum(pieces) over () as share_of_pieces,
    spend,
    spend / sum(spend) over () as share_of_spend,
    pieces / nullif(buying_customers, 0) as pieces_per_buying_customer,
    spend / nullif(buying_customers, 0) as spend_per_buying_customer,
    100 * (spend / nullif(pieces, 0)) / (sum(spend) over () / sum(pieces) over ()) as price_index
from by_group
