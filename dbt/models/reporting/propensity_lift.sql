-- Step 2.2: how many buyers are found when more or fewer customers are reached?
--
-- propensity_lift_weekly cuts each line of customers after its first tenth. This table cuts
-- it at 13 places, from the first hundredth to the whole line, and adds the 12 judging
-- weeks together. One row per cut.
--
--   top_percent                   where the line is cut: its first 1, 2, 3, 4, 5, 10, 15,
--                                 20, 25, 30, 40 or 50 percent, or all of it (100)
--   customer_weeks                how many customers stand before the cut, added up over
--                                 the judging weeks. A customer who is scored in all 12
--                                 weeks is counted in each of them. It is the same number
--                                 for all three lines.
--   customer_weeks_that_bought_*  how many of them bought in their week
--   share_of_buyers_found_*       that number divided by all scored customers who bought
--
-- The three lines are the ones of intermediate/int_customers_in_order.sql: by the score of
-- the best model, by "bought most often" and by "bought most recently". The line is cut
-- within each week, so "the first 10 percent" are the top tenth of every week.
--
-- With a line in no useful order, the first 10 percent would hold 10 percent of the buyers.
-- How many times more a line finds is called its lift.
--
-- The row for 100 percent holds everybody, so it is the same for all three lines.
{%- set orders = ['model', 'most_often', 'most_recent'] %}
{%- set cuts = [1, 2, 3, 4, 5, 10, 15, 20, 25, 30, 40, 50, 100] %}

-- Everything is counted in one pass over the customers: one column for each cut and line.
with counted as (
    select
        sum(case when bought then 1 else 0 end) as all_that_bought
        {%- for cut in cuts %},
        sum(case when part_by_model <= {{ cut }} then 1 else 0 end) as customer_weeks_{{ cut }}
        {%- for order in orders %},
        sum(case when bought and part_by_{{ order }} <= {{ cut }} then 1 else 0 end)
            as bought_{{ order }}_{{ cut }}
        {%- endfor %}
        {%- endfor %}
    from {{ ref('int_customers_in_order') }}
    where is_judging_week
),

cuts as (
    {% for cut in cuts -%}
    select {{ cut }} as top_percent
    {% if not loop.last %}union all
    {% endif %}
    {%- endfor %}
),

-- One row per cut: the columns of that cut are picked out of the one row of "counted".
by_cut as (
    select
        cuts.top_percent,
        counted.all_that_bought,
        case cuts.top_percent
            {%- for cut in cuts %}
            when {{ cut }} then counted.customer_weeks_{{ cut }}
            {%- endfor %}
        end as customer_weeks
        {%- for order in orders %},
        case cuts.top_percent
            {%- for cut in cuts %}
            when {{ cut }} then counted.bought_{{ order }}_{{ cut }}
            {%- endfor %}
        end as customer_weeks_that_bought_{{ order }}
        {%- endfor %}
    from counted
    cross join cuts
)

select
    top_percent,
    customer_weeks
    {%- for order in orders %},
    customer_weeks_that_bought_{{ order }}
    {%- endfor %}
    {%- for order in orders %},
    customer_weeks_that_bought_{{ order }} / nullif(all_that_bought, 0)
        as share_of_buyers_found_{{ order }}
    {%- endfor %}
from by_cut
