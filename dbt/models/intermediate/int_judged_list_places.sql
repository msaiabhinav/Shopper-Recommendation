-- Stage 4, step 4.3: every place of every ranked list of a live week, with where its
-- product comes from and whether the customer bought it in the week.
--
-- The split by source is the one of step 4.2 (int_ranked_list_places has the reasons). It
-- is read from the purchases before the week, in SQL, and not taken on trust from the job:
--
--   1  Bought before     the customer bought the product in the 52 weeks before the week
--   2  Bought together   the customer did not, and it is no best-seller of the week. It can
--                        only stand on the list because other customers bought it on the
--                        same day as a product that this customer bought.
--   3  Best-sellers      the customer did not buy it before, and it is one of the twelve
--                        best-sellers of the week
--
-- One row per live week, customer and place that holds a product:
--
--   place          1 to 12
--   article_id     the product at that place
--   source_order   1, 2 or 3, as above
--   was_bought     true if the customer bought the product in the seven days of the week
--
-- The list was made from purchases before the week. Only the last column looks at the week
-- itself: it is how a list is compared with what happened.
select
    lists.week_start,
    lists.customer_key,
    lists.place,
    lists.article_id,
    case
        when own_products.article_id is not null then 1
        when best_sellers.article_id is not null then 3
        else 2
    end as source_order,
    hits.article_id is not null as was_bought
from {{ ref('int_judged_ranked_lists') }} as lists
left join {{ ref('int_judged_own_products') }} as own_products
    on lists.week_start = own_products.week_start
    and lists.customer_key = own_products.customer_key
    and lists.article_id = own_products.article_id
left join {{ ref('fct_judged_best_sellers') }} as best_sellers
    on lists.week_start = best_sellers.week_start
    and lists.article_id = best_sellers.article_id
left join {{ ref('int_judged_ranked_list_hits') }} as hits
    on lists.week_start = hits.week_start
    and lists.customer_key = hits.customer_key
    and lists.article_id = hits.article_id
