{#
  The two days of step 2B.2, and the names of the groups on the earlier one.

  Step 2B.1 sorts every customer into one group on one day. Step 2B.2 asks how customers move
  between the groups over a year. So it sorts every customer twice, on two days that lie
  52 weeks apart, and counts how many went from each group to each group.

  Why these two days. A group looks back 52 weeks from its day. So each of the two days needs
  a full year of purchases before it, and the two have to lie a year apart. The data holds
  two years and six days. With weeks that run from Wednesday to Tuesday, exactly one pair of
  days fits:

      the earlier day   Wed 25 Sep 2019, the first day of year 2 of the data. The 52 weeks
                        before it are year 1, from 26 Sep 2018 to 24 Sep 2019.
      the later day     Wed 23 Sep 2020, the morning after the last day of the data. The
                        52 weeks before it are year 2, from 25 Sep 2019 to 22 Sep 2020.

  Each day is a cut-off date: a group is worked out from purchases before its day and from
  nothing after. Both days are counted back from the day after the last day of the data, like
  every week of the project (macros/week_start.sql), so they need no table.

  Use them like this:   where week_start < {{ earlier_day_of_the_moves() }}
#}
{% macro later_day_of_the_moves() -%}
    (cast('{{ var("last_day_of_data") }}' as date) + 1)
{%- endmacro %}

{% macro earlier_day_of_the_moves() -%}
    ((cast('{{ var("last_day_of_data") }}' as date) + 1) - {{ 7 * 52 }})
{%- endmacro %}


{#
  The name of a customer group on the earlier day, from its number.

  The rules of the groups are those of step 2B.1 on both days. But on the earlier day the
  data has only six days of purchases from before the 52 weeks, 20 to 25 Sep 2018. The rules
  need such purchases to tell "New" from "Back", and "Gone" from "No purchase yet". Groups
  that rest on six days would carry names they do not deserve. So on the earlier day each
  pair is one group, and the day has six groups where the later day has eight:

      4   New or Back               every purchase of the 52 weeks before was in the last 13
      7   Gone or No purchase yet   no purchase in the 52 weeks before

  The other four keep the number and the name they have on the later day (the macro
  customer_group_name in macros/day_of_the_groups.sql).

  Use it like this:   {{ earlier_group_name('earlier_group_order') }} as earlier_group
#}
{% macro earlier_group_name(group_order) -%}
    case {{ group_order }}
        when 1 then 'Frequent'
        when 2 then 'Regular'
        when 3 then 'Occasional'
        when 4 then 'New or Back'
        when 6 then 'Slipping away'
        else 'Gone or No purchase yet'
    end
{%- endmacro %}


{#
  The numbers of the six groups of the earlier day, one row each. With it a result table has
  a row for every group, also for a group that has no customer at all.

  Use it like this:   with earlier_groups as ({{ earlier_customer_groups() }})
#}
{% macro earlier_customer_groups() -%}
    {%- for number in [1, 2, 3, 4, 6, 7] %}
    select {{ number }} as group_order
    {%- if not loop.last %}
    union all
    {%- endif %}
    {%- endfor %}
{%- endmacro %}
