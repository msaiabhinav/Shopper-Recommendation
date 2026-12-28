-- Stage 4, step 4.3: the hits of the three lists on the live weeks, counted a second time
-- and in another way. Only the checks read this query (dbt/tests, the checks whose names
-- start with "judged"). The result tables are built from int_judged_list_hits.
--
-- How the second way differs. It counts in days where the tables count in weeks. And for
-- the two simple lists it never builds a list. For a product that was bought, it works out
-- directly at which place of the list the product must have stood, by counting the
-- products that come before it (dbt/tests/list_hits_follow_the_lists.sql does the same for
-- the 40 weeks of step 4.1):
--
--   Best-sellers   the place of the product on the best-seller list of the week.
--   Buy again      for a product that the customer had bought in the 364 days before the
--                  week: 1 plus the number of the customer's own products that come before
--                  it. Those are the ones bought more recently, then the ones bought in
--                  more pieces, then the ones with the lower product number. It is a hit if
--                  that place is 12 or lower.
--                  for a best-seller that the customer had not bought before: the number
--                  of the customer's own products, plus its place among the best-sellers
--                  that the customer had not bought before. It is a hit if the customer has
--                  fewer than 12 own products and that place is 12 or lower.
--   Ranked list    the lists that the job wrote, set against the purchases of the seven
--                  days of the week.
--
-- A purchase from the first day of the week on is never among "the 364 days before". So a
-- list that looks ahead gives other hits than this second way, and a check fails.
--
-- One row per live week, customer, list and product that was a hit:
--
--   list_order   1 Best-sellers, 2 Buy again, 3 Ranked list
--   place        the place of the product on that list, 1 to 12
with list_weeks as (
    select week_start
    from {{ ref('int_judged_list_weeks') }}
),

days_of_the_week as (
    {{ whole_numbers(0, 6, 'days_after') }}
),

-- The different products that each customer bought in each live week.
bought_in_the_week as (
    select distinct
        list_weeks.week_start,
        bought.customer_key,
        bought.article_id
    from list_weeks
    cross join days_of_the_week
    inner join {{ ref('fct_purchases') }} as bought
        on bought.purchase_date = list_weeks.week_start + days_of_the_week.days_after
),

best_seller_hits as (
    select
        bought_in_the_week.week_start,
        bought_in_the_week.customer_key,
        bought_in_the_week.article_id,
        best_sellers.place
    from bought_in_the_week
    inner join {{ ref('fct_judged_best_sellers') }} as best_sellers
        on bought_in_the_week.week_start = best_sellers.week_start
        and bought_in_the_week.article_id = best_sellers.article_id
),

-- The products that a customer bought in the week and had bought in the 364 days before.
bought_again as (
    select
        bought_in_the_week.week_start,
        bought_in_the_week.customer_key,
        bought_in_the_week.article_id,
        max(earlier.purchase_date) as last_purchase_date,
        count(*) as pieces_before
    from bought_in_the_week
    inner join {{ ref('fct_purchases') }} as earlier
        on bought_in_the_week.customer_key = earlier.customer_key
        and bought_in_the_week.article_id = earlier.article_id
        and earlier.purchase_date < bought_in_the_week.week_start
        and earlier.purchase_date
        >= bought_in_the_week.week_start - {{ 7 * var('buy_again_weeks') }}
    group by
        bought_in_the_week.week_start,
        bought_in_the_week.customer_key,
        bought_in_the_week.article_id
),

-- Only these customers and weeks can have a hit on "Buy again": the ones who bought a
-- product again, and the ones who bought a best-seller.
to_look_at as (
    select distinct
        week_start,
        customer_key
    from (
        select
            week_start,
            customer_key
        from bought_again
        union all
        select
            week_start,
            customer_key
        from best_seller_hits
    ) as both_kinds
),

-- Everything those customers bought in the 364 days before the week, product by product.
own_products as (
    select
        to_look_at.week_start,
        to_look_at.customer_key,
        earlier.article_id,
        max(earlier.purchase_date) as last_purchase_date,
        count(*) as pieces_before
    from to_look_at
    inner join {{ ref('fct_purchases') }} as earlier
        on to_look_at.customer_key = earlier.customer_key
        and earlier.purchase_date < to_look_at.week_start
        and earlier.purchase_date >= to_look_at.week_start - {{ 7 * var('buy_again_weeks') }}
    group by to_look_at.week_start, to_look_at.customer_key, earlier.article_id
),

how_many_own as (
    select
        week_start,
        customer_key,
        count(*) as own_products
    from own_products
    group by week_start, customer_key
),

-- The place of a product that was bought again: 1 plus the own products that come before.
own_places as (
    select
        bought_again.week_start,
        bought_again.customer_key,
        bought_again.article_id,
        1 + sum(
            case
                when own_products.last_purchase_date > bought_again.last_purchase_date then 1
                when
                    own_products.last_purchase_date = bought_again.last_purchase_date
                    and own_products.pieces_before > bought_again.pieces_before
                    then 1
                when
                    own_products.last_purchase_date = bought_again.last_purchase_date
                    and own_products.pieces_before = bought_again.pieces_before
                    and own_products.article_id < bought_again.article_id
                    then 1
                else 0
            end
        ) as place
    from bought_again
    inner join own_products
        on bought_again.week_start = own_products.week_start
        and bought_again.customer_key = own_products.customer_key
    group by bought_again.week_start, bought_again.customer_key, bought_again.article_id
),

-- The best-sellers that a customer bought in the week and had not bought before.
new_best_sellers as (
    select
        best_seller_hits.week_start,
        best_seller_hits.customer_key,
        best_seller_hits.article_id,
        best_seller_hits.place as best_seller_place
    from best_seller_hits
    left join own_products
        on best_seller_hits.week_start = own_products.week_start
        and best_seller_hits.customer_key = own_products.customer_key
        and best_seller_hits.article_id = own_products.article_id
    where own_products.article_id is null
),

-- How many best-sellers ahead of such a product the customer had bought before. Those are
-- left out when the list is filled, so the product moves up by that many places.
left_out_ahead as (
    select
        new_best_sellers.week_start,
        new_best_sellers.customer_key,
        new_best_sellers.article_id,
        count(*) as best_sellers_left_out
    from new_best_sellers
    inner join {{ ref('fct_judged_best_sellers') }} as ahead
        on new_best_sellers.week_start = ahead.week_start
        and new_best_sellers.best_seller_place > ahead.place
    inner join own_products
        on new_best_sellers.week_start = own_products.week_start
        and new_best_sellers.customer_key = own_products.customer_key
        and ahead.article_id = own_products.article_id
    group by
        new_best_sellers.week_start,
        new_best_sellers.customer_key,
        new_best_sellers.article_id
),

fill_places as (
    select
        new_best_sellers.week_start,
        new_best_sellers.customer_key,
        new_best_sellers.article_id,
        coalesce(how_many_own.own_products, 0) as own_products,
        coalesce(how_many_own.own_products, 0)
        + new_best_sellers.best_seller_place
        - coalesce(left_out_ahead.best_sellers_left_out, 0) as place
    from new_best_sellers
    left join how_many_own
        on new_best_sellers.week_start = how_many_own.week_start
        and new_best_sellers.customer_key = how_many_own.customer_key
    left join left_out_ahead
        on new_best_sellers.week_start = left_out_ahead.week_start
        and new_best_sellers.customer_key = left_out_ahead.customer_key
        and new_best_sellers.article_id = left_out_ahead.article_id
),

-- The hits of the ranked list: a product of a list that its customer bought in the week.
ranked_hits as (
    select
        lists.week_start,
        lists.customer_key,
        lists.article_id,
        lists.place
    from {{ ref('int_judged_ranked_lists') }} as lists
    inner join bought_in_the_week
        on lists.week_start = bought_in_the_week.week_start
        and lists.customer_key = bought_in_the_week.customer_key
        and lists.article_id = bought_in_the_week.article_id
)

select
    week_start,
    customer_key,
    article_id,
    1 as list_order,
    place
from best_seller_hits

union all

select
    week_start,
    customer_key,
    article_id,
    2 as list_order,
    place
from own_places
where place <= {{ var('list_places') }}

union all

select
    week_start,
    customer_key,
    article_id,
    2 as list_order,
    place
from fill_places
where own_products < {{ var('list_places') }}
    and place <= {{ var('list_places') }}

union all

select
    week_start,
    customer_key,
    article_id,
    3 as list_order,
    place
from ranked_hits
