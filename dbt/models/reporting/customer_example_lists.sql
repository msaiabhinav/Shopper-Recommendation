-- Stage 4, step 4.3: the ranked lists of the example customers, with the products by name.
--
-- One row per example customer and place of the list: up to twelve rows for each of the
-- examples of customer_examples. It is the only table of the project that names products.
-- The design asks for it: a reader can judge a list of twelve names, and cannot judge a
-- share of buyers with a hit.
--
--   example_order, example_label   the example, as in customer_examples
--   place                          the place on the customer's ranked list, 1 to 12
--   product_name                   the name of the product, as the product table has it
--   product_type                   what kind of thing it is, such as trousers
--   colour                         its colour group
--   source_order, source_name      where the product comes from: 1 "Bought before" (the
--                                  customer bought it in the 52 weeks before the week),
--                                  2 "Bought together", 3 "Best-sellers"
--                                  (macros/names_of_the_ranked_lists.sql)
--   was_bought                     true if the customer bought the product in the week of
--                                  the list: a hit
--
-- What the table does not show: the customer's number or id, the number of a product, a
-- picture, a description, a price, a date. "Bought before" says that the customer bought
-- the product at some time in a year, and was_bought that they bought it in one week. That
-- is as close as anything public comes to a purchase, and it is shown for the examples
-- only. docs/decisions.md says why.
select
    examples.example_order,
    {{ example_label('examples.example_order') }} as example_label,
    places.place,
    trim(articles.prod_name) as product_name,
    trim(articles.product_type_name) as product_type,
    trim(articles.colour_group_name) as colour,
    places.source_order,
    {{ source_name('places.source_order') }} as source_name,
    places.was_bought
from {{ ref('int_example_customers') }} as examples
inner join {{ ref('int_judged_list_places') }} as places
    on examples.customer_key = places.customer_key
    and examples.week_start = places.week_start
inner join {{ ref('dim_articles') }} as articles
    on places.article_id = articles.article_id
