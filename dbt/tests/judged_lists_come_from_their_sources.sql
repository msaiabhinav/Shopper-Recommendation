-- A ranked list of a live week (ml.replay_recommendations, step 4.3) picks its products
-- from the three sources of step 4.2, and from nowhere else. The job that makes the lists
-- works in Python. This check works the three sources out a second time, in SQL and by the
-- day, and returns every product of a list that none of them explains:
--
--   Bought before     one of the first 24 products of the customer's own, in the order of
--                     "Buy again": the different products they bought in the 52 weeks
--                     before the week, the most recently bought first
--   Best-sellers      one of the twelve best-sellers of the week (fct_judged_best_sellers)
--   Bought together   a partner of one of those first 24 own products. Two different
--                     products are a pair on a shopping day, a customer and a day, that
--                     held both. The pairs are counted on the shopping days of all
--                     customers in the 91 days before the week. A pair counts if it was
--                     seen on at least two shopping days, and each product keeps its
--                     twelve strongest partners. Among partners that are level, the one
--                     with the lower product number comes first.
--
-- Every day that is counted here lies before the first day of the week. So a list that
-- took a product from the week itself, or counted a pair of that week, holds a product
-- that this check cannot explain, and the check fails. For a later live week those days
-- reach into the earlier live weeks, which are the past by then.
--
-- One limit of the job is not counted again here: a customer gets at most 24 products from
-- "Bought together", the strongest first. The tests of the job count that one
-- (tests/test_ranked_lists.py).
with list_weeks as (
    select week_start
    from {{ ref('int_judged_list_weeks') }}
),

places as (
    select
        week_start,
        customer_key,
        place,
        article_id
    from {{ ref('int_judged_ranked_lists') }}
),

-- Source "Bought before": the first own products of each buyer.
own as (
    select
        own_products.week_start,
        own_products.customer_key,
        own_products.article_id
    from {{ ref('int_judged_own_products') }} as own_products
    inner join list_weeks
        on own_products.week_start = list_weeks.week_start
    where own_products.own_place <= {{ var('ranked_own_products') }}
),

-- What the first two sources do not explain.
left_to_explain as (
    select
        places.week_start,
        places.customer_key,
        places.place,
        places.article_id
    from places
    left join own
        on places.week_start = own.week_start
        and places.customer_key = own.customer_key
        and places.article_id = own.article_id
    left join {{ ref('fct_judged_best_sellers') }} as best_sellers
        on places.week_start = best_sellers.week_start
        and places.article_id = best_sellers.article_id
    where own.article_id is null
        and best_sellers.article_id is null
),

-- Each product once on each shopping day: everything one customer bought on one day.
on_a_shopping_day as (
    select distinct
        customer_key,
        purchase_date,
        article_id
    from {{ ref('fct_purchases') }}
),

-- Source "Bought together": on how many shopping days before each week two different
-- products were bought together.
pairs as (
    select
        list_weeks.week_start,
        first_product.article_id,
        second_product.article_id as partner_id,
        count(*) as shopping_days
    from list_weeks
    inner join on_a_shopping_day as first_product
        on first_product.purchase_date < list_weeks.week_start
        and first_product.purchase_date
        >= list_weeks.week_start - {{ 7 * var('ranked_together_weeks') }}
    inner join on_a_shopping_day as second_product
        on first_product.customer_key = second_product.customer_key
        and first_product.purchase_date = second_product.purchase_date
        and first_product.article_id != second_product.article_id
    group by list_weeks.week_start, first_product.article_id, second_product.article_id
),

partners_in_order as (
    select
        week_start,
        article_id,
        partner_id,
        row_number() over (
            partition by week_start, article_id
            order by shopping_days desc, partner_id
        ) as partner_place
    from pairs
    where shopping_days >= {{ var('ranked_together_at_least') }}
),

partners as (
    select
        week_start,
        article_id,
        partner_id
    from partners_in_order
    where partner_place <= {{ var('ranked_partners') }}
),

explained as (
    select distinct
        left_to_explain.week_start,
        left_to_explain.customer_key,
        left_to_explain.article_id
    from left_to_explain
    inner join own
        on left_to_explain.week_start = own.week_start
        and left_to_explain.customer_key = own.customer_key
    inner join partners
        on own.week_start = partners.week_start
        and own.article_id = partners.article_id
        and left_to_explain.article_id = partners.partner_id
)

select
    left_to_explain.week_start,
    left_to_explain.customer_key,
    left_to_explain.place,
    left_to_explain.article_id
from left_to_explain
left join explained
    on left_to_explain.week_start = explained.week_start
    and left_to_explain.customer_key = explained.customer_key
    and left_to_explain.article_id = explained.article_id
where explained.article_id is null
