-- The final list says where each product of a customer's list comes from (the column
-- "sources" of fct_final_list, which the view final_list_products reads place by place).
-- This check works the source of every place out a second time, day by day from the
-- purchases, by the rule of step 4.2:
--
--   1   Bought before     the customer bought the product in the 364 days before the week
--   3   Best-sellers      the customer did not, and it is one of the best-sellers of the
--                         week (fct_final_best_sellers)
--   2   Bought together   neither of the two
--
-- It returns every place whose source differs, every place that one side has and the
-- other has not, and every customer whose number of products or whose digits of "sources"
-- do not fit the places of their list.

with places as (
    select
        week_start,
        customer_key,
        place,
        article_id
    from {{ ref('int_final_list_places') }}
),

bought_before as (
    select distinct
        weeks.week_start,
        bought.customer_key,
        bought.article_id
    from {{ ref('int_final_list_weeks') }} as weeks
    inner join {{ ref('fct_purchases') }} as bought
        on bought.purchase_date < weeks.week_start
        and bought.purchase_date >= weeks.week_start - 364
),

expected as (
    select
        places.week_start,
        places.customer_key,
        places.place,
        places.article_id,
        case
            when bought_before.article_id is not null then 1
            when best_sellers.article_id is not null then 3
            else 2
        end as source_order
    from places
    left join bought_before
        on places.week_start = bought_before.week_start
        and places.customer_key = bought_before.customer_key
        and places.article_id = bought_before.article_id
    left join {{ ref('fct_final_best_sellers') }} as best_sellers
        on places.week_start = best_sellers.week_start
        and places.article_id = best_sellers.article_id
),

found as (
    select
        week_start,
        customer_key,
        place,
        article_id,
        source_order,
        source_name
    from {{ ref('final_list_products') }}
),

places_of_a_customer as (
    select
        week_start,
        customer_key,
        count(*) as products
    from places
    group by week_start, customer_key
)

select
    coalesce(expected.week_start, found.week_start) as week_start,
    coalesce(expected.customer_key, found.customer_key) as customer_key,
    coalesce(expected.place, found.place) as place,
    'the source of a place is not what the purchases before the week say' as what_is_wrong
from expected
full outer join found
    on expected.week_start = found.week_start
    and expected.customer_key = found.customer_key
    and expected.place = found.place
where expected.customer_key is null
    or found.customer_key is null
    or expected.article_id != found.article_id
    or found.source_order is null
    or expected.source_order != found.source_order
    or found.source_name != case expected.source_order
        when 1 then 'Bought before'
        when 2 then 'Bought together'
        else 'Best-sellers'
    end

union all

select
    final_list.week_start,
    final_list.customer_key,
    cast(null as int64) as place,
    'the number of products or the digits of the sources do not fit the list'
        as what_is_wrong
from {{ ref('fct_final_list') }} as final_list
left join places_of_a_customer
    on final_list.week_start = places_of_a_customer.week_start
    and final_list.customer_key = places_of_a_customer.customer_key
where final_list.products_on_the_list != coalesce(places_of_a_customer.products, 0)
    or length(final_list.sources) != final_list.products_on_the_list
