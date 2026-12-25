-- The purchases start on the first day and end on the last day that dbt_project.yml names, and
-- there is one week for every seven days in between.
--
-- The weeks are counted back from the last day. So if the data ever ended on another day, all
-- the weeks would shift without any error. This check would fail instead.
--
-- From the first day to the day after the last day there are 734 days. That is 104 full weeks
-- and six days, so the purchases must fall into 105 different weeks.
{% set first_day = "cast('" ~ var('first_day_of_data') ~ "' as date)" %}
{% set last_day = "cast('" ~ var('last_day_of_data') ~ "' as date)" %}
{% set day_after_the_last_day = "(" ~ last_day ~ " + 1)" %}
with found as (
    select
        min(purchase_date) as first_day,
        max(purchase_date) as last_day,
        count(distinct week_start) as weeks
    from {{ ref('fct_purchases') }}
)

select *
from found
where first_day is null
    or first_day != {{ first_day }}
    or last_day != {{ last_day }}
    or weeks != cast(
        ceil({{ dbt.datediff(first_day, day_after_the_last_day, "day") }} / 7.0) as int64
    )
