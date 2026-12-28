-- The hits of the three lists on the live weeks (int_judged_list_hits, step 4.3) are
-- counted a second time here, product by product, and in another way. The second way is
-- int_judged_list_hits_by_the_day: it counts in days where the tables count in weeks, and
-- for the two simple lists it never builds a list. It works out directly at which place a
-- bought product must have stood. A purchase from the first day of a week on is never
-- among its "364 days before", so a list that looks ahead gives other hits, and this check
-- fails.
--
-- The check returns every hit that the two ways do not agree on:
--
--   a hit is missing from the hits that the result tables are built from
--   those hits hold a hit that is none
--   a hit stands at another place of the list
--   a hit stands twice
--
-- The check of step 4.1 does the same for the 40 weeks before the live weeks
-- (list_hits_follow_the_lists).
with built as (
    select
        week_start,
        customer_key,
        article_id,
        list_order,
        place
    from {{ ref('int_judged_list_hits') }}
),

second_way as (
    select
        week_start,
        customer_key,
        article_id,
        list_order,
        place
    from {{ ref('int_judged_list_hits_by_the_day') }}
),

built_twice as (
    select
        week_start,
        customer_key,
        article_id,
        list_order
    from built
    group by week_start, customer_key, article_id, list_order
    having count(*) > 1
)

select
    coalesce(built.week_start, second_way.week_start) as week_start,
    coalesce(built.customer_key, second_way.customer_key) as customer_key,
    coalesce(built.article_id, second_way.article_id) as article_id,
    coalesce(built.list_order, second_way.list_order) as list_order,
    case
        when built.week_start is null then 'a hit is missing from the hits of the tables'
        when second_way.week_start is null then 'the tables count a hit that is none'
        else 'a hit stands at another place'
    end as what_is_wrong
from built
full outer join second_way
    on built.week_start = second_way.week_start
    and built.customer_key = second_way.customer_key
    and built.article_id = second_way.article_id
    and built.list_order = second_way.list_order
where built.week_start is null
    or second_way.week_start is null
    or built.place != second_way.place

union all

select
    week_start,
    customer_key,
    article_id,
    list_order,
    'a hit stands twice' as what_is_wrong
from built_twice
