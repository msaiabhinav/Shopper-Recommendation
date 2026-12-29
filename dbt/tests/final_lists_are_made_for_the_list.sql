-- Every customer of the final list (step 5.1) has exactly one list of products, and nobody
-- else has one. A customer of the list is a customer who bought in the 52 weeks before the
-- week of the list. Steps 4.2 and 4.3 made lists for the buyers of a week. Nobody can know
-- who buys in the week after the data, so here everybody on the list gets one.
--
-- Who bought is counted here from the purchases themselves, day by day: the 364 days
-- before the first day of the week. The check returns
--
--   a list for a customer who did not buy in those days, or for another week,
--   a customer of the list without a list, and
--   a customer with more than one list.
with on_the_list as (
    select distinct
        weeks.week_start,
        bought.customer_key
    from {{ ref('int_final_list_weeks') }} as weeks
    inner join {{ ref('fct_purchases') }} as bought
        on bought.purchase_date < weeks.week_start
        and bought.purchase_date >= weeks.week_start - 364
),

lists as (
    select
        week_start,
        customer_key,
        count(*) as lists
    from {{ source('ml', 'final_recommendations') }}
    group by week_start, customer_key
),

side_by_side as (
    select
        coalesce(on_the_list.week_start, lists.week_start) as week_start,
        coalesce(on_the_list.customer_key, lists.customer_key) as customer_key,
        on_the_list.customer_key is not null as is_on_the_list,
        coalesce(lists.lists, 0) as lists
    from on_the_list
    full outer join lists
        on on_the_list.week_start = lists.week_start
        and on_the_list.customer_key = lists.customer_key
)

select
    week_start,
    customer_key,
    case
        when not is_on_the_list
            then 'a list for a customer who is not on the final list, or for another week'
        when lists = 0 then 'a customer of the final list has no list of products'
        else 'a customer has more than one list'
    end as what_is_wrong
from side_by_side
where not is_on_the_list
    or lists != 1
