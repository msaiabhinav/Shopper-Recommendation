{#
  The first day of the week that a day belongs to.

  In this project a week runs from Wednesday to Tuesday. The data ends on a Tuesday,
  22 Sep 2020, and the project keeps asking what a customer does "in the next seven days".
  Weeks that are counted back from the last day end exactly with the data, so the last week is
  a full one.

  How it is counted. The day after the last day of the data is a Wednesday. Take the number of
  days from the given day to that Wednesday, round it up to whole weeks, and go back that many
  weeks from that Wednesday:

      day                           days to Wed 23 Sep 2020   weeks back   week starts on
      Tue 22 Sep 2020 (last day)              1                    1        Wed 16 Sep 2020
      Wed 16 Sep 2020                         7                    1        Wed 16 Sep 2020
      Tue 15 Sep 2020                         8                    2        Wed  9 Sep 2020

  The data starts on Thursday 20 Sep 2018. Its first week starts on Wednesday 19 Sep 2018 and
  holds only six days of purchases. Every other week holds seven.

  Use it like this:   {{ week_start('purchase_date') }} as week_start

  dbt.datediff is dbt's own way to count the days between two dates. BigQuery and the local
  test bench write that differently, and dbt picks the right form for each.

  The number of weeks is cast to "int" and not to "int64" as everywhere else. In BigQuery the
  two words mean the same. The local test bench only takes a small whole number away from a
  date, and "int" is its word for that.
#}
{% macro week_start(day) -%}
    {%- set wednesday_after_the_data -%}
        (cast('{{ var("last_day_of_data") }}' as date) + 1)
    {%- endset -%}
    (
        {{ wednesday_after_the_data }}
        - 7 * cast(
            ceil({{ dbt.datediff(day, wednesday_after_the_data, "day") }} / 7.0) as int
        )
    )
{%- endmacro %}
