-- A label says whether the customer bought in the week that is predicted. This check looks
-- the answer up a second time, in the single purchases: a customer bought in a week if
-- fct_purchases holds at least one piece of theirs in it.
--
-- It returns every customer and week whose label says something else.
with buyers as (
    select distinct
        customer_key,
        week_start
    from {{ ref('fct_purchases') }}
)

select
    labels.customer_key,
    labels.week_start
from {{ ref('labels_customer_week') }} as labels
left join buyers
    on labels.customer_key = buyers.customer_key
    and labels.week_start = buyers.week_start
where labels.bought is null
    or labels.bought != (buyers.customer_key is not null)
