-- The customers of the look-up page (step 5.1): the rows of the final list that a person of
-- the marketing team looks at first.
--
-- The design that the owner approved on 28 Dec 2026 says that the look-up page shows "the
-- customers most likely to buy and those with a yes". Read here as: the customers in the top
-- tenth of the order of the purchase model, and the customers whose discount answer is yes.
-- That the top tenth stands for "most likely to buy" is Claude's reading, by the measure of
-- steps 2.2 and 2.3, and the owner can change it.
--
-- One row for each such customer, with every column of the view final_list and one more:
--
--   products   the numbers of the customer's products in the order of the places, with a
--              comma between two of them. The column "sources" of final_list has the source
--              of each place in the same order.
--
-- The look-up page reads one extract of this view and of look_up_products, made once on the
-- owner's own machine. Nothing public reads it: it is about single customers.

{{ config(materialized='view') }}

with products as (
    select
        week_start,
        customer_key,
        string_agg(cast(article_id as string), ',' order by place) as products
    from {{ ref('int_final_list_places') }}
    group by week_start, customer_key
)

select
    final_list.*,
    coalesce(products.products, '') as products
from {{ ref('final_list') }} as final_list
left join products
    on final_list.week_start = products.week_start
    and final_list.customer_key = products.customer_key
where final_list.in_top_tenth
    or final_list.is_yes
