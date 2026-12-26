-- Step 2.2: how many of a week's buyers stand in the top tenth, by the best model and by
-- two simple rules?
--
-- One row per judging week. These are the weeks that no model has seen: the best model of
-- the comparison is tried on them once. The scored customers of the week stand in a line,
-- best first, in three ways: by the score of the model, by "bought most often" and by
-- "bought most recently" (intermediate/int_customers_in_order.sql). The top tenth of a line
-- are its first ten of 100 equal parts. If a marketing team could reach only this tenth of
-- its customers, how many of the week's buyers would be among them?
--
--   scored_customers                  customers with a score for the week
--   scored_customers_who_bought       how many of them bought in the week
--   customers_in_top_tenth            how many customers the top tenth holds. It is the
--                                     same number for all three lines.
--   top_tenth_customers_who_bought_*  how many customers of the top tenth bought in the week
--   share_of_buyers_found_*           that number divided by scored_customers_who_bought
--
-- A tenth picked by chance would hold a tenth of the buyers: a share of 0.1.
--
-- Buyers without a score are not counted. They stand in none of the lines.
{%- set orders = ['model', 'most_often', 'most_recent'] %}

with counted as (
    select
        week_start,
        count(*) as scored_customers,
        sum(case when bought then 1 else 0 end) as scored_customers_who_bought,
        sum(case when part_by_model <= 10 then 1 else 0 end) as customers_in_top_tenth
        {%- for order in orders %},
        sum(case when bought and part_by_{{ order }} <= 10 then 1 else 0 end)
            as top_tenth_customers_who_bought_{{ order }}
        {%- endfor %}
    from {{ ref('int_customers_in_order') }}
    where is_judging_week
    group by week_start
)

select
    week_start,
    week_start + 6 as last_day,
    scored_customers,
    scored_customers_who_bought,
    customers_in_top_tenth
    {%- for order in orders %},
    top_tenth_customers_who_bought_{{ order }}
    {%- endfor %}
    {%- for order in orders %},
    top_tenth_customers_who_bought_{{ order }} / nullif(scored_customers_who_bought, 0)
        as share_of_buyers_found_{{ order }}
    {%- endfor %}
from counted
