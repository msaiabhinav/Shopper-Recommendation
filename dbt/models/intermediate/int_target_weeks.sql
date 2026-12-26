-- The weeks for which a purchase is predicted: the 52 weeks of year 2, one row each.
--
-- Stage 2 asks, for a customer and a week: will this customer buy in that week? This list
-- says for which weeks the question is asked. They are the last 52 weeks of the data, from
-- 25 Sep 2019 to 22 Sep 2020. Each of them has 52 full weeks of data before it, so every
-- customer can be described from a full year of purchases, whichever week is predicted.
--
--   week_start     the Wednesday that starts the week. It is also the cut-off date of the
--                  week: what is known about a customer is everything before this day.
--   is_live_week   true for the last weeks of the data, which the design treats as live
--                  weeks. The model is judged on them. Until the replay of step 2.3, nothing
--                  is looked at about what happened in them. The setting "live_weeks" in
--                  dbt_project.yml says how many they are.
--
-- The weeks are counted back from the day after the last day of the data, like all weeks of
-- the project (macros/week_start.sql). So this list does not read any table. It would be the
-- same list if a week had no purchase at all.
{%- set day_after_the_data -%}
    (cast('{{ var("last_day_of_data") }}' as date) + 1)
{%- endset %}

{% for weeks_before_the_end in range(52, 0, -1) -%}
select
    {{ day_after_the_data }} - {{ 7 * weeks_before_the_end }} as week_start,
    {{ 'true' if weeks_before_the_end <= var('live_weeks') else 'false' }} as is_live_week
{% if not loop.last %}union all
{% endif %}
{%- endfor %}
