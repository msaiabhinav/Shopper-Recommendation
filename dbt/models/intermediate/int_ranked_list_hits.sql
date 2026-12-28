-- Stage 4, step 4.2: where a ranked list was right. The products of a ranked list that
-- its customer bought in the week.
--
-- The list was made from purchases before the first day of the week. Here it is compared
-- with what the customer bought in the seven days of the week. A product that is on the
-- list and was bought is a hit, once, however many pieces of it were bought.
--
-- One row per week, customer and product that was a hit:
--
--   place        the place of the product on the list, 1 to 12
--   article_id   the product
--
-- The hits of the two simple lists are stored (marts.fct_list_hits). These are not: the
-- number of rows of a stored table stands in the public log of a build, and here that
-- number would be a result. So the hits are counted inside the queries that need them.
with bought_in_the_week as (
    select distinct
        bought.week_start,
        bought.customer_key,
        bought.article_id
    from {{ ref('int_ranked_list_weeks') }} as list_weeks
    inner join {{ ref('fct_purchases') }} as bought
        on list_weeks.week_start = bought.week_start
)

select
    lists.week_start,
    lists.customer_key,
    lists.place,
    lists.article_id
from {{ ref('int_ranked_lists') }} as lists
inner join bought_in_the_week
    on lists.week_start = bought_in_the_week.week_start
    and lists.customer_key = bought_in_the_week.customer_key
    and lists.article_id = bought_in_the_week.article_id
