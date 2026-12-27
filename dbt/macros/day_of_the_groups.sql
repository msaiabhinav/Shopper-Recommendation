{#
  The day of the customer groups of stage 2B, and the names of the groups.

  Step 2B.1 sorts every customer into one group, as the retailer would have seen them on the
  morning of one day. That day is the first day of the first live week: with the settings of
  dbt_project.yml it is Wednesday 1 Jul 2020. It is the cut-off date of the groups. A group
  is worked out from purchases before that day and from nothing after.

  Why this day. The live weeks follow it, so there are weeks of data left to see what each
  group did next. And the replay of step 2.3 gave every scored customer a score for the week
  that starts on it.

  The day is counted back from the day after the last day of the data, like every week of
  the project (macros/week_start.sql), so it needs no table.

  Use it like this:   where week_start < {{ day_of_the_groups() }}
#}
{% macro day_of_the_groups() -%}
    ((cast('{{ var("last_day_of_data") }}' as date) + 1) - {{ 7 * var('live_weeks') }})
{%- endmacro %}


{#
  The name of a customer group, from its number. The numbers put the groups in the order in
  which a page shows them: the customers who buy most often first, the ones who are gone or
  have not bought yet last. models/marts/dim_customer_groups.sql has the rule of each group.

  Use it like this:   {{ customer_group_name('group_order') }} as customer_group
#}
{% macro customer_group_name(group_order) -%}
    case {{ group_order }}
        when 1 then 'Frequent'
        when 2 then 'Regular'
        when 3 then 'Occasional'
        when 4 then 'New'
        when 5 then 'Back'
        when 6 then 'Slipping away'
        when 7 then 'Gone'
        else 'No purchase yet'
    end
{%- endmacro %}


{#
  The numbers of all customer groups, one row each. With it a result table has a row for
  every group, also for a group that has no customer at all.

  Use it like this:   with all_groups as ({{ all_customer_groups() }})
#}
{% macro all_customer_groups() -%}
    {%- for number in range(1, 9) %}
    select {{ number }} as group_order
    {%- if not loop.last %}
    union all
    {%- endif %}
    {%- endfor %}
{%- endmacro %}
