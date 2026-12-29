-- The products of the final list (step 5.1), one row for each customer and place.
--
-- The job of the products of the final list (src/retail/final_list/list_products.py) writes
-- one row for each customer, with the twelve products side by side in twelve columns. This
-- step turns that row into up to twelve rows, as int_judged_ranked_lists does for the lists
-- of the live weeks. A place that the job left empty gives no row.
--
--   week_start     the week of the list
--   customer_key   the customer
--   place          the place on the customer's list, 1 for the first
--   article_id     the product at that place

{% for place in range(1, var('list_places') + 1) -%}
{%- set column = 'product_' ~ ('%02d' % place) -%}
select
    week_start,
    customer_key,
    {{ place }} as place,
    {{ column }} as article_id
from {{ source('ml', 'final_recommendations') }}
where {{ column }} is not null
{% if not loop.last %}
union all
{% endif %}
{%- endfor %}
