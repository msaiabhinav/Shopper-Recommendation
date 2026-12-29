-- The features of the week of the final list (features_final_week, step 5.1) are counted by
-- a copy of the query of features_customer_week: the macro features_of_weeks in
-- dbt/macros/final_list.sql. A copy can drift. This check runs the macro for a week that
-- the view holds as well, the last week of year 2, and compares all 30 features of every
-- customer. It returns every customer of that week who is missing on one side, or for whom
-- one feature differs.
--
-- So the features of the final week are counted exactly like the features that the
-- purchase model was compared on, tried on and judged on. A test compares the two texts
-- as well (tests/test_final_list.py).
{%- set features = [
    'days_since_last_purchase',
    'weeks_since_first_purchase',
    'weeks_with_purchase_last_4',
    'shopping_days_last_4',
    'pieces_last_4',
    'spend_in_billionths_last_4',
    'weeks_with_purchase_last_13',
    'shopping_days_last_13',
    'pieces_last_13',
    'spend_in_billionths_last_13',
    'weeks_with_purchase_last_52',
    'shopping_days_last_52',
    'pieces_last_52',
    'spend_in_billionths_last_52',
    'pieces_channel_2_last_52',
    'weeks_with_purchase_a_year_ago',
    'weeks_with_purchase_last_26',
    'shopping_days_last_26',
    'pieces_last_26',
    'spend_in_billionths_last_26',
    'pieces_channel_2_last_4',
    'pieces_channel_2_last_13',
    'weeks_with_channel_1_last_52',
    'weeks_with_channel_2_last_52',
    'different_articles_by_week_last_52',
    'most_pieces_in_a_week_last_52',
    'pieces_in_last_purchase_week',
    'spend_in_billionths_in_last_purchase_week',
    'pieces_channel_2_in_last_purchase_week',
    'purchase_weeks_as_bits',
] %}
{%- set last_week_of_year_2 -%}
    ({{ first_day_of_the_final_week() }} - 7)
{%- endset %}

with by_the_macro as (
    {{ features_of_weeks('(select ' ~ last_week_of_year_2 ~ ' as week_start)') }}
),

by_the_view as (
    select *
    from {{ ref('features_customer_week') }}
    where week_start = {{ last_week_of_year_2 }}
)

select
    coalesce(by_the_macro.customer_key, by_the_view.customer_key) as customer_key,
    coalesce(by_the_macro.week_start, by_the_view.week_start) as week_start
from by_the_macro
full outer join by_the_view
    on by_the_macro.customer_key = by_the_view.customer_key
    and by_the_macro.week_start = by_the_view.week_start
where by_the_macro.customer_key is null
    or by_the_view.customer_key is null
    {%- for feature in features %}
    or by_the_macro.{{ feature }} != by_the_view.{{ feature }}
    {%- endfor %}
