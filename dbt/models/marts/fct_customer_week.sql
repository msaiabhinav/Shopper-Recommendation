-- One row per customer and week in which the customer bought something.
--
-- A week without a purchase has no row. A customer who bought at all did so in about 6 of the
-- 105 weeks on average. A table with a row for every customer in every week would be about
-- 18 times larger, and almost all of it would be zeros.
--
--   pieces               how many pieces the customer bought in the week
--   shopping_days        on how many different days of the week they bought (1 to 7)
--   different_articles   how many different products were among the pieces
--   spend                the prices of the pieces added up, in the data's own price units.
--                        It is not an amount in a currency.
--   pieces_channel_1     how many of the pieces came through sales channel 1
--   pieces_channel_2     how many came through sales channel 2
--   last_purchase_date   the last day of the week on which the customer bought
--   spend_in_billionths  the spend once more, as a whole number
--
-- Why the spend is here twice. "spend" is a sum of numbers with many decimals. The last
-- digits of such a sum depend on the order of adding, and BigQuery adds in another order on
-- every build. That does no harm in a total that is only shown. A model sorts and cuts
-- customers by their figures, though, and there the same customer has to get the same number
-- every time. So every price is also turned into a whole number of billionths of a price
-- unit, with a half rounded up, and those are added. Whole numbers give the same total in
-- any order. The features of stage 2 use this column and never "spend".
select
    customer_key,
    week_start,
    count(*) as pieces,
    count(distinct purchase_date) as shopping_days,
    count(distinct article_id) as different_articles,
    sum(price) as spend,
    sum(case when sales_channel_id = 1 then 1 else 0 end) as pieces_channel_1,
    sum(case when sales_channel_id = 2 then 1 else 0 end) as pieces_channel_2,
    max(purchase_date) as last_purchase_date,
    sum(cast(round(price * 1000000000) as int64)) as spend_in_billionths
from {{ ref('fct_purchases') }}
group by customer_key, week_start
