-- Stage 4, step 4.2: the ranked lists, one row per place.
--
-- The what-to-show job (src/retail/recommend) writes one row for each customer who bought
-- in a judging week, with the twelve products of the list side by side: product_01 to
-- product_12. That takes a third of the room of twelve rows. This query turns each list
-- into rows again, so that it can be joined with the purchases.
--
-- One row per week, customer and place that holds a product:
--
--   place        1 for the product that the model gives the highest chance, up to 12
--   article_id   the product at that place
--
-- A list is shorter than twelve only where fewer than twelve products could be shown. Then
-- the places behind its last product are empty in the table of the job and have no row here.
{% for place in range(1, var('list_places') + 1) -%}
{%- set column = 'product_' ~ ('%02d' % place) -%}
select
    week_start,
    customer_key,
    {{ place }} as place,
    {{ column }} as article_id
from {{ source('ml', 'recommendations') }}
where {{ column }} is not null
{% if not loop.last %}
union all

{% endif %}
{%- endfor %}
