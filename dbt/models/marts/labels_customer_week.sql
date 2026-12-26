-- What a model of stage 2 has to predict: did the customer buy in the week? The target.
--
-- One row per customer and week that is predicted, for exactly the customers and weeks of
-- features_customer_week. week_start is the first day of the week and its cut-off date.
--
--   bought   true if the customer bought at least one piece in the seven days of the week,
--            from the cut-off date on. False if not.
--
-- The features of a row describe the time before the cut-off date, and this table says what
-- happened after it. That is why the two are kept apart: the answer must never be among the
-- facts a model is given.
--
-- A piece that was returned later still counts as bought. The data holds no returns.
--
-- This is a view, like features_customer_week: it stores nothing, and BigQuery works the
-- rows out whenever somebody reads it.
{{ config(materialized='view') }}

select
    scored.customer_key,
    scored.week_start,
    in_the_week.customer_key is not null as bought
from {{ ref('features_customer_week') }} as scored
-- fct_customer_week has a row for a customer and a week only if the customer bought in it.
left join {{ ref('fct_customer_week') }} as in_the_week
    on scored.customer_key = in_the_week.customer_key
    and scored.week_start = in_the_week.week_start
