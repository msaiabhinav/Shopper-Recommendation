-- Step 2.3: the replay of the live weeks. How many of a week's buyers stand in the top
-- tenth, by the best model and by two simple rules, and what did that tenth buy?
--
-- One row per live week. The live weeks are the last 12 weeks of the data. Nothing about
-- what happened in them was looked at while the model was built. In the replay, the best
-- model of step 2.2 gave every scored customer a score for each of these weeks first, and
-- only then was it read who bought (src/retail/replay/live_weeks.py).
--
-- The scored customers of a week stand in a line, best first, in three ways: by the score of
-- the model, by "bought most often" and by "bought most recently"
-- (intermediate/int_live_customers_in_order.sql). The top tenth of a line are its first ten
-- of 100 equal parts. If a marketing team could reach only this tenth of its customers, how
-- many of the week's buyers would be among them?
--
--   scored_customers                    customers with a score for the week
--   scored_customers_who_bought         how many of them bought in the week
--   buying_customers                    everybody who bought in the week, with or without a
--                                       score
--   buying_customers_not_scored         how many of those had no score. They are new, or
--                                       back after more than a year, and stand in no line.
--   customers_in_top_tenth              how many customers the top tenth holds. It is the
--                                       same number for all three lines.
--   top_tenth_customers_who_bought_*    how many customers of the top tenth bought in the week
--   share_of_all_buyers_found_*         that number divided by buying_customers
--   share_of_scored_buyers_found_*      that number divided by scored_customers_who_bought.
--                                       This is the measure of step 2.2.
--
-- The owner decided on 26 Dec 2026 that the read-out shows both shares, the share of all
-- buyers first. A tenth of the scored customers picked by chance would hold a tenth of the
-- buyers with a score: a share of 0.1 of them, and a little less of all buyers.
--
-- The forecast. A score is the chance that a customer buys in the week. So the scores of a
-- week, added up, are the number of buyers that the model expects among the scored customers.
--
--   scored_customers_expected_to_buy     the scores of all scored customers of the week added
--                                        up, rounded to a whole customer
--   top_tenth_customers_expected_to_buy  the same for the top tenth of the model's line
--
-- What the top tenth bought, set against everything that was sold in the week to any
-- customer, with or without a score:
--
--   pieces               all pieces sold in the week
--   top_tenth_pieces_*   the pieces that the customers of the top tenth bought
--   share_of_pieces_*    the second divided by the first
--   spend                the prices of all pieces sold in the week added up, in the data's
--                        own price units. It is not a currency.
--   top_tenth_spend_*    what the customers of the top tenth spent
--   share_of_spend_*     the second divided by the first
--
-- The spend is added up from whole numbers of billionths of a price unit, so it comes out
-- the same on every build (marts/fct_customer_week.sql).
{%- set orders = ['model', 'most_often', 'most_recent'] %}

with counted as (
    select
        week_start,
        count(*) as scored_customers,
        sum(case when bought then 1 else 0 end) as scored_customers_who_bought,
        sum(case when part_by_model <= 10 then 1 else 0 end) as customers_in_top_tenth,
        sum(score_in_millionths) as sum_of_scores_in_millionths,
        sum(case when part_by_model <= 10 then score_in_millionths else 0 end)
            as top_tenth_sum_of_scores_in_millionths
        {%- for order in orders %},
        sum(case when bought and part_by_{{ order }} <= 10 then 1 else 0 end)
            as top_tenth_customers_who_bought_{{ order }},
        sum(case when part_by_{{ order }} <= 10 then pieces else 0 end)
            as top_tenth_pieces_{{ order }},
        sum(case when part_by_{{ order }} <= 10 then spend_in_billionths else 0 end)
            as top_tenth_spend_in_billionths_{{ order }}
        {%- endfor %}
    from {{ ref('int_live_customers_in_order') }}
    group by week_start
),

-- Everything that was sold in a live week, to customers with and without a score.
all_sales as (
    select
        sales.week_start,
        count(*) as buying_customers,
        sum(sales.pieces) as pieces,
        sum(sales.spend_in_billionths) as spend_in_billionths
    from {{ ref('fct_customer_week') }} as sales
    inner join {{ ref('int_target_weeks') }} as weeks
        on sales.week_start = weeks.week_start
    where weeks.is_live_week
    group by sales.week_start
),

-- A week in which nobody bought has no row in all_sales. It counts as a week with no buyer.
together as (
    select
        counted.*,
        coalesce(all_sales.buying_customers, 0) as buying_customers,
        coalesce(all_sales.pieces, 0) as pieces,
        coalesce(all_sales.spend_in_billionths, 0) as spend_in_billionths
    from counted
    left join all_sales
        on counted.week_start = all_sales.week_start
)

select
    week_start,
    week_start + 6 as last_day,
    scored_customers,
    scored_customers_who_bought,
    buying_customers,
    buying_customers - scored_customers_who_bought as buying_customers_not_scored,
    customers_in_top_tenth
    {%- for order in orders %},
    top_tenth_customers_who_bought_{{ order }}
    {%- endfor %}
    {%- for order in orders %},
    top_tenth_customers_who_bought_{{ order }} / nullif(buying_customers, 0)
        as share_of_all_buyers_found_{{ order }}
    {%- endfor %}
    {%- for order in orders %},
    top_tenth_customers_who_bought_{{ order }} / nullif(scored_customers_who_bought, 0)
        as share_of_scored_buyers_found_{{ order }}
    {%- endfor %},
    -- Half a customer is added before the last six digits are cut off: that rounds to the
    -- nearest whole customer with whole numbers only.
    cast(floor((sum_of_scores_in_millionths + 500000) / 1000000) as int64)
        as scored_customers_expected_to_buy,
    cast(floor((top_tenth_sum_of_scores_in_millionths + 500000) / 1000000) as int64)
        as top_tenth_customers_expected_to_buy,
    pieces
    {%- for order in orders %},
    top_tenth_pieces_{{ order }}
    {%- endfor %}
    {%- for order in orders %},
    top_tenth_pieces_{{ order }} / nullif(pieces, 0) as share_of_pieces_{{ order }}
    {%- endfor %},
    spend_in_billionths / 1000000000 as spend
    {%- for order in orders %},
    top_tenth_spend_in_billionths_{{ order }} / 1000000000 as top_tenth_spend_{{ order }}
    {%- endfor %}
    {%- for order in orders %},
    top_tenth_spend_in_billionths_{{ order }} / nullif(spend_in_billionths, 0)
        as share_of_spend_{{ order }}
    {%- endfor %}
from together
