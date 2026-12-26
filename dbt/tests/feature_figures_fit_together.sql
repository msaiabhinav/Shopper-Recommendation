-- The features of one customer and week must fit together. This check returns the rows where
-- they do not. It reads only features_customer_week.
--
--   an empty figure
--   a last purchase that is not 1 to 364 days before the cut-off date, or a first purchase
--   that is not 1 to 52 weeks before it, or a last purchase that is older than the first
--   more weeks with a purchase than the stretch of time has weeks, or than the weeks since
--   the first purchase
--   a shorter stretch of time with more weeks, shopping days, pieces or spend than a longer
--   one that holds it
--   fewer shopping days than weeks with a purchase, or more than seven for each such week
--   fewer pieces than shopping days, or a spend without pieces, or pieces without a spend
--   a last purchase within 4 or 13 weeks, but no week with a purchase in that time, or the
--   other way round
--   more pieces through sales channel 2 than pieces
--   a purchase a year ago, but a first purchase that is less than 49 weeks old, or the other
--   way round
select
    customer_key,
    week_start
from {{ ref('features_customer_week') }}
where days_since_last_purchase is null
    or weeks_since_first_purchase is null
    or pieces_channel_2_last_52 is null
    or weeks_with_purchase_a_year_ago is null
    or days_since_last_purchase < 1
    or days_since_last_purchase > 364
    or weeks_since_first_purchase < 1
    or weeks_since_first_purchase > 52
    or days_since_last_purchase > 7 * weeks_since_first_purchase
    or weeks_with_purchase_last_52 > weeks_since_first_purchase
    or weeks_with_purchase_last_4 > weeks_with_purchase_last_13
    or weeks_with_purchase_last_13 > weeks_with_purchase_last_52
    or shopping_days_last_4 > shopping_days_last_13
    or shopping_days_last_13 > shopping_days_last_52
    or pieces_last_4 > pieces_last_13
    or pieces_last_13 > pieces_last_52
    or spend_in_billionths_last_4 > spend_in_billionths_last_13
    or spend_in_billionths_last_13 > spend_in_billionths_last_52
    or weeks_with_purchase_last_52 < 1
    or (days_since_last_purchase <= 28) != (weeks_with_purchase_last_4 >= 1)
    or (days_since_last_purchase <= 91) != (weeks_with_purchase_last_13 >= 1)
    or pieces_channel_2_last_52 < 0
    or pieces_channel_2_last_52 > pieces_last_52
    or weeks_with_purchase_a_year_ago < 0
    or weeks_with_purchase_a_year_ago > 4
    or weeks_with_purchase_a_year_ago > weeks_with_purchase_last_52
    or (weeks_with_purchase_a_year_ago >= 1) != (weeks_since_first_purchase >= 49)
    {%- for weeks in [4, 13, 52] %}
    or weeks_with_purchase_last_{{ weeks }} is null
    or shopping_days_last_{{ weeks }} is null
    or pieces_last_{{ weeks }} is null
    or spend_in_billionths_last_{{ weeks }} is null
    or weeks_with_purchase_last_{{ weeks }} < 0
    or weeks_with_purchase_last_{{ weeks }} > {{ weeks }}
    or shopping_days_last_{{ weeks }} < weeks_with_purchase_last_{{ weeks }}
    or shopping_days_last_{{ weeks }} > 7 * weeks_with_purchase_last_{{ weeks }}
    or pieces_last_{{ weeks }} < shopping_days_last_{{ weeks }}
    or (spend_in_billionths_last_{{ weeks }} > 0) != (pieces_last_{{ weeks }} > 0)
    or spend_in_billionths_last_{{ weeks }} < 0
    {%- endfor %}
