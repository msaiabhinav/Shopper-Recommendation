-- Stage 4, step 4.2: every place of every ranked list, with where its product comes from
-- and whether the customer bought it in the week.
--
-- The ranked list picks its twelve products from three sources: what the customer bought
-- before, what other customers bought together with that, and the best-sellers of the week.
-- The job does not write down which source brought a product. This query reads it from the
-- purchases before the week, so the split is counted here, in SQL, and not taken on trust:
--
--   1  Bought before     the customer bought the product in the 52 weeks before the week
--   2  Bought together   the customer did not, and it is no best-seller of the week. It can
--                        only stand on the list because other customers bought it on the
--                        same day as a product that this customer bought.
--   3  Best-sellers      the customer did not buy it before, and it is one of the twelve
--                        best-sellers of the week
--
-- A product that the customer bought before counts as "Bought before", whatever else is
-- true of it. So "Bought together" holds exactly the products that neither simple list of
-- step 4.1 could have shown.
--
-- One row per week, customer and place that holds a product:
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
from {{ ref('int_ranked_lists') }} as lists
left join {{ ref('int_own_products') }} as own_products
    on lists.week_start = own_products.week_start
    and lists.customer_key = own_products.customer_key
    and lists.article_id = own_products.article_id
left join {{ ref('fct_best_sellers') }} as best_sellers
    on lists.week_start = best_sellers.week_start
    and lists.article_id = best_sellers.article_id
left join {{ ref('int_ranked_list_hits') }} as hits
    on lists.week_start = hits.week_start
    and lists.customer_key = hits.customer_key
    and lists.article_id = hits.article_id
