-- The final list as a person reads it (step 5.1): one row for each customer for the week
-- from 23 Sep 2020, with the facts of fct_final_list and everything that follows from them.
--
-- This view adds what is not stored, by the same macros as the tables of step 3.3
-- (dbt/macros/discount_score.sql and dbt/macros/final_list.sql):
--
--   customer_group     the name of the customer group on 23 Sep 2020
--   chance_of_buying   "high" for a part 1 below 50 and "low" otherwise. A word and never
--                      a percentage: the model gives an order, and its scores are less
--                      sure as chances.
--   discount_score     part 1 times part 2, divided by 100 and rounded down: 0 to 100. It
--                      is no percentage of anything, and never the chance that a discount
--                      works.
--   is_yes             true from a discount score of 50 on
--   discount_answer    "give a discount" or "no discount needed". Never an amount: how
--                      much a discount is worth is a person's decision.
--   note_order, note   one of four notes for the marketing team, by the first rule that
--                      fits (src/retail/reports/discount_score.py has the sentences)
--   knowledge_order,   on how many pieces part 2 rests: high from 10 pieces in the
--   how_much_we_know   52 weeks before the week, medium from 4 to 9, low from 1 to 3
--
-- What to say wherever a row of this view is shown: the discount score passed one of the
-- two pass lines of its test and missed the other (docs/discount_score.md). A yes says
-- reliably that a customer seldom buys on their own. It does not say reliably that the
-- customer buys at reduced prices when they buy. So a yes is a hint for a person to look
-- at a customer, and nothing in H&M's data can show that a discount works.
--
-- If the owner changes the score or leaves the yes or no out, this view changes and the
-- stored table stays as it is.
--
-- A view stores nothing. A customer is a number here, never a name or an id, and nothing
-- public reads this view.

{{ config(materialized='view') }}

select
    week_start,
    customer_key,
    group_order,
    {{ customer_group_name('group_order') }} as customer_group,
    weeks_with_purchase_last_52,
    different_products_last_52,
    pieces_last_52,
    reduced_pieces_last_52,
    place_by_the_model,
    in_top_tenth,
    {{ chance_of_buying('part_1') }} as chance_of_buying,
    part_1,
    part_2,
    {{ discount_score('part_1', 'part_2') }} as discount_score,
    {{ is_a_yes('part_1', 'part_2') }} as is_yes,
    {{ discount_answer(is_a_yes('part_1', 'part_2')) }} as discount_answer,
    {{ discount_note_order('part_1', 'part_2') }} as note_order,
    {{ discount_note_name(discount_note_order('part_1', 'part_2')) }} as note,
    {{ knowledge_order('pieces_last_52') }} as knowledge_order,
    {{ knowledge_name(knowledge_order('pieces_last_52')) }} as how_much_we_know,
    products_on_the_list,
    sources
from {{ ref('fct_final_list') }}
