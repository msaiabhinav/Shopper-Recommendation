-- ml.replay_recommendations holds the ranked lists of the live weeks (step 4.3): one row
-- for each customer who bought in a live week, and no other row. A list can only be tried
-- on a customer who bought in the week, and all three lists have to be judged on the same
-- buyers. This check returns every customer and week in which that cannot be right:
--
--   a customer who bought in a live week has no list for that week
--   a list is there for a customer who did not buy in that week, or for a week that is no
--   live week
--   a customer has more than one list for a week
with buyers as (
    select
        bought.week_start,
        bought.customer_key
    from {{ ref('int_judged_list_weeks') }} as list_weeks
    inner join {{ ref('fct_customer_week') }} as bought
        on list_weeks.week_start = bought.week_start
),

lists as (
    select
        week_start,
        customer_key,
        count(*) as lists
    from {{ source('ml', 'replay_recommendations') }}
    group by week_start, customer_key
),

side_by_side as (
    select
        coalesce(buyers.week_start, lists.week_start) as week_start,
        coalesce(buyers.customer_key, lists.customer_key) as customer_key,
        buyers.customer_key is not null as bought_in_the_week,
        coalesce(lists.lists, 0) as lists
    from buyers
    full outer join lists
        on buyers.week_start = lists.week_start
        and buyers.customer_key = lists.customer_key
)

select
    week_start,
    customer_key,
    case
        when not bought_in_the_week
            then 'a list for a customer who did not buy in that week, or for a week that is no live week'
        when lists = 0 then 'a buyer of a live week has no list'
        else 'a customer has more than one list for a week'
    end as what_is_wrong
from side_by_side
where not bought_in_the_week
    or lists != 1
