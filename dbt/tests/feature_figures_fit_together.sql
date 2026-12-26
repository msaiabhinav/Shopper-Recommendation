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
--
-- And for the features that step 2.2 added:
--
--   more pieces through sales channel 2 in a stretch of time than pieces, or more in a
--   shorter stretch than in a longer one, for either channel
--   more weeks with one channel than weeks with a purchase, or a week with a purchase that
--   has neither channel, or weeks with a channel but no pieces through it
--   fewer different products than weeks with a purchase, or more than pieces
--   a largest week that cannot be: larger than all pieces allow, or too small to make them up
--   a last week with a purchase that is larger than the largest week, or than a stretch of
--   time that holds it, or that is not the whole year of a customer who bought in one week
--   binary digits of the weeks with a purchase that do not fit the counts of weeks: in all
--   52 weeks, in the last 4, 13 and 26, in the four weeks a year ago, and the places of the
--   first and of the last purchase
{%- set week_of_last_purchase -%}
    cast(floor((days_since_last_purchase + 6) / 7) as int64)
{%- endset %}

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
    {%- for what in ['weeks_with_purchase', 'shopping_days', 'pieces', 'spend_in_billionths'] %}
    or {{ what }}_last_4 > {{ what }}_last_13
    or {{ what }}_last_13 > {{ what }}_last_26
    or {{ what }}_last_26 > {{ what }}_last_52
    {%- endfor %}
    or weeks_with_purchase_last_52 < 1
    or (days_since_last_purchase <= 28) != (weeks_with_purchase_last_4 >= 1)
    or (days_since_last_purchase <= 91) != (weeks_with_purchase_last_13 >= 1)
    or (days_since_last_purchase <= 182) != (weeks_with_purchase_last_26 >= 1)
    or pieces_channel_2_last_52 < 0
    or pieces_channel_2_last_52 > pieces_last_52
    or weeks_with_purchase_a_year_ago < 0
    or weeks_with_purchase_a_year_ago > 4
    or weeks_with_purchase_a_year_ago > weeks_with_purchase_last_52
    or (weeks_with_purchase_a_year_ago >= 1) != (weeks_since_first_purchase >= 49)
    {%- for weeks in [4, 13, 26, 52] %}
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

    -- The sales channels.
    or pieces_channel_2_last_4 is null
    or pieces_channel_2_last_13 is null
    or weeks_with_channel_1_last_52 is null
    or weeks_with_channel_2_last_52 is null
    or pieces_channel_2_last_4 < 0
    or pieces_channel_2_last_4 > pieces_channel_2_last_13
    or pieces_channel_2_last_13 > pieces_channel_2_last_52
    or pieces_channel_2_last_4 > pieces_last_4
    or pieces_channel_2_last_13 > pieces_last_13
    -- What is left of the pieces came through channel 1.
    or pieces_last_4 - pieces_channel_2_last_4 > pieces_last_13 - pieces_channel_2_last_13
    or pieces_last_13 - pieces_channel_2_last_13 > pieces_last_52 - pieces_channel_2_last_52
    or weeks_with_channel_1_last_52 < 0
    or weeks_with_channel_2_last_52 < 0
    or weeks_with_channel_1_last_52 > weeks_with_purchase_last_52
    or weeks_with_channel_2_last_52 > weeks_with_purchase_last_52
    or weeks_with_channel_1_last_52 + weeks_with_channel_2_last_52 < weeks_with_purchase_last_52
    or weeks_with_channel_2_last_52 > pieces_channel_2_last_52
    or weeks_with_channel_1_last_52 > pieces_last_52 - pieces_channel_2_last_52
    or (weeks_with_channel_2_last_52 >= 1) != (pieces_channel_2_last_52 >= 1)
    or (weeks_with_channel_1_last_52 >= 1) != (pieces_channel_2_last_52 < pieces_last_52)

    -- The different products and the largest week.
    or different_articles_by_week_last_52 is null
    or most_pieces_in_a_week_last_52 is null
    or different_articles_by_week_last_52 < weeks_with_purchase_last_52
    or different_articles_by_week_last_52 > pieces_last_52
    or most_pieces_in_a_week_last_52 < 1
    -- If every week were as large as the largest, there would be at least all the pieces.
    or most_pieces_in_a_week_last_52 * weeks_with_purchase_last_52 < pieces_last_52
    -- Every other week with a purchase has at least one piece.
    or most_pieces_in_a_week_last_52 + weeks_with_purchase_last_52 - 1 > pieces_last_52

    -- The last week with a purchase.
    or pieces_in_last_purchase_week is null
    or spend_in_billionths_in_last_purchase_week is null
    or pieces_channel_2_in_last_purchase_week is null
    or pieces_in_last_purchase_week < 1
    or pieces_in_last_purchase_week > most_pieces_in_a_week_last_52
    or spend_in_billionths_in_last_purchase_week <= 0
    or spend_in_billionths_in_last_purchase_week > spend_in_billionths_last_52
    or pieces_channel_2_in_last_purchase_week < 0
    or pieces_channel_2_in_last_purchase_week > pieces_in_last_purchase_week
    or pieces_channel_2_in_last_purchase_week > pieces_channel_2_last_52
    {%- for weeks in [4, 13, 26] %}
    or (
        weeks_with_purchase_last_{{ weeks }} >= 1
        and (
            pieces_in_last_purchase_week > pieces_last_{{ weeks }}
            or spend_in_billionths_in_last_purchase_week > spend_in_billionths_last_{{ weeks }}
        )
    )
    {%- endfor %}
    or (
        weeks_with_purchase_last_52 = 1
        and (
            pieces_in_last_purchase_week != pieces_last_52
            or spend_in_billionths_in_last_purchase_week != spend_in_billionths_last_52
            or pieces_channel_2_in_last_purchase_week != pieces_channel_2_last_52
            or most_pieces_in_a_week_last_52 != pieces_last_52
        )
    )

    -- The weeks with a purchase as binary digits. bit_count says how many digits are 1.
    -- "& 15" keeps the lowest 4 digits, "& 8191" the lowest 13 and "& 67108863" the lowest
    -- 26. ">> 48" drops the lowest 48 digits, which leaves weeks 49 to 52.
    or purchase_weeks_as_bits is null
    or purchase_weeks_as_bits < 1
    -- 2 to the power of 52: a number with a digit for a 53rd week.
    or purchase_weeks_as_bits >= 4503599627370496
    or bit_count(purchase_weeks_as_bits) != weeks_with_purchase_last_52
    or bit_count(purchase_weeks_as_bits & 15) != weeks_with_purchase_last_4
    or bit_count(purchase_weeks_as_bits & 8191) != weeks_with_purchase_last_13
    or bit_count(purchase_weeks_as_bits & 67108863) != weeks_with_purchase_last_26
    or bit_count(purchase_weeks_as_bits >> 48) != weeks_with_purchase_a_year_ago
    -- The highest digit is the week of the first purchase.
    or (purchase_weeks_as_bits >> (weeks_since_first_purchase - 1)) != 1
    -- The lowest digit is the week of the last purchase: up to that week, only its own
    -- digit is 1.
    or (purchase_weeks_as_bits & ((cast(1 as int64) << {{ week_of_last_purchase }}) - 1))
    != (cast(1 as int64) << ({{ week_of_last_purchase }} - 1))
