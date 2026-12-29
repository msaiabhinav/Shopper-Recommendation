{#
  Step 5.1, the final list: one row for each customer for the week from 23 Sep 2020, the
  first week after the data ends. docs/decisions.md has the rules under "Step 5.1".

  The week of the list. Its first day is the day after the last day of the data, and it is
  the cut-off date of everything on the list: nothing on it uses a purchase from that day
  on, and the data holds none.

  Use it like this:   select {{ first_day_of_the_final_week() }} as week_start
#}
{% macro first_day_of_the_final_week() -%}
    (cast('{{ var("last_day_of_data") }}' as date) + 1)
{%- endmacro %}

{#
  The features of step 2.1 and step 2.2 for any list of weeks.

  The view marts.features_customer_week counts 30 features for the 52 weeks of year 2. The
  final list needs the same 30 features for one more week, the week after the data ends.
  That view is part of what the model comparison of step 2.2 read, so it is left exactly as
  it is. This macro holds a copy of its query, word for word, with one change: the weeks
  come from "list_of_weeks" and not from the 52 weeks of year 2.

  Two things keep the copy from drifting. A test compares the text of this macro with the
  text of the view (tests/test_final_list.py). And the check
  dbt/tests/final_week_features_are_counted_like_the_others.sql runs the macro for the last
  week of year 2 and compares every feature with the view, at every build.

  models/marts/features_customer_week.sql explains each feature.

  list_of_weeks is a table, or a query in brackets, with one column: week_start.

  Use it like this:   {{ features_of_weeks(ref('int_final_list_weeks')) }}
#}
{% macro features_of_weeks(list_of_weeks) -%}
with purchases_before as (
    select
        weeks.week_start,
        bought.customer_key,
        cast(
            {{ dbt.datediff('bought.week_start', 'weeks.week_start', 'day') }} / 7 as int64
        ) as weeks_before,
        bought.week_start as purchase_week,
        bought.last_purchase_date,
        bought.shopping_days,
        bought.pieces,
        bought.different_articles,
        bought.pieces_channel_1,
        bought.pieces_channel_2,
        bought.spend_in_billionths
    from {{ list_of_weeks }} as weeks
    inner join {{ ref('fct_customer_week') }} as bought
        on bought.week_start < weeks.week_start
        and bought.week_start >= weeks.week_start - {{ 7 * 52 }}
)

select
    customer_key,
    week_start,
    {{ dbt.datediff('max(last_purchase_date)', 'week_start', 'day') }}
        as days_since_last_purchase,
    max(weeks_before) as weeks_since_first_purchase,
    {%- for weeks in [4, 13, 52] %}
    sum(case when weeks_before <= {{ weeks }} then 1 else 0 end)
        as weeks_with_purchase_last_{{ weeks }},
    sum(case when weeks_before <= {{ weeks }} then shopping_days else 0 end)
        as shopping_days_last_{{ weeks }},
    sum(case when weeks_before <= {{ weeks }} then pieces else 0 end)
        as pieces_last_{{ weeks }},
    sum(case when weeks_before <= {{ weeks }} then spend_in_billionths else 0 end)
        as spend_in_billionths_last_{{ weeks }},
    {%- endfor %}
    sum(pieces_channel_2) as pieces_channel_2_last_52,
    sum(case when weeks_before >= 49 then 1 else 0 end) as weeks_with_purchase_a_year_ago,

    sum(case when weeks_before <= 26 then 1 else 0 end) as weeks_with_purchase_last_26,
    sum(case when weeks_before <= 26 then shopping_days else 0 end) as shopping_days_last_26,
    sum(case when weeks_before <= 26 then pieces else 0 end) as pieces_last_26,
    sum(case when weeks_before <= 26 then spend_in_billionths else 0 end)
        as spend_in_billionths_last_26,
    sum(case when weeks_before <= 4 then pieces_channel_2 else 0 end) as pieces_channel_2_last_4,
    sum(case when weeks_before <= 13 then pieces_channel_2 else 0 end)
        as pieces_channel_2_last_13,
    sum(case when pieces_channel_1 > 0 then 1 else 0 end) as weeks_with_channel_1_last_52,
    sum(case when pieces_channel_2 > 0 then 1 else 0 end) as weeks_with_channel_2_last_52,
    sum(different_articles) as different_articles_by_week_last_52,
    max(pieces) as most_pieces_in_a_week_last_52,
    max_by(pieces, purchase_week) as pieces_in_last_purchase_week,
    max_by(spend_in_billionths, purchase_week) as spend_in_billionths_in_last_purchase_week,
    max_by(pieces_channel_2, purchase_week) as pieces_channel_2_in_last_purchase_week,
    cast(
        sum(
            case
                when weeks_before between 1 and 52 then cast(1 as int64) << (weeks_before - 1)
                else 0
            end
        ) as int64
    ) as purchase_weeks_as_bits
from purchases_before
group by customer_key, week_start
{%- endmacro %}

{#
  The chance of buying in the week, in a word. The purchase model gives an order of the
  customers, and step 2.3 found that its scores are less sure as chances than as an order.
  So a list never shows a percentage. Part 1 of the discount score says how far down the
  order a customer stands: 0 for the most likely buyer and 100 for the least likely one.
  "high" is the upper half of the order, a part 1 below 50, and "low" is the rest
  (docs/decisions.md, "Step 3.3, first half").

  Use it like this:   {{ chance_of_buying('part_1') }} as chance_of_buying
#}
{% macro chance_of_buying(part_1) -%}
    case
        when {{ part_1 }} < {{ var('discount_part_is_high_from') }} then 'high'
        else 'low'
    end
{%- endmacro %}

{#
  "How much we know" about a customer: on how many pieces the second part of the discount
  score rests. Part 2 is a share of the pieces that the customer bought in the 52 weeks
  before the week. A share of two pieces says little, and a share of forty says a lot.
      1   high     10 pieces or more
      2   medium   4 to 9 pieces
      3   low      1 to 3 pieces
  Everybody on the list has bought at least one piece in those 52 weeks.

  Use it like this:   {{ knowledge_order('pieces_last_52') }} as knowledge_order
                      {{ knowledge_name('knowledge_order') }} as how_much_we_know
#}
{% macro knowledge_order(pieces) -%}
    case
        when {{ pieces }} >= {{ var('discount_known_high_from_pieces') }} then 1
        when {{ pieces }} >= {{ var('discount_known_medium_from_pieces') }} then 2
        else 3
    end
{%- endmacro %}

{% macro knowledge_name(knowledge_order) -%}
    case {{ knowledge_order }}
        when 1 then 'high'
        when 2 then 'medium'
        else 'low'
    end
{%- endmacro %}

{#
  The numbers of the three levels of "how much we know", one row each.

  Use it like this:   with three_levels as ({{ all_levels_of_knowledge() }})
#}
{% macro all_levels_of_knowledge() -%}
    {{ whole_numbers(1, 3, 'knowledge_order') }}
{%- endmacro %}

{#
  The two answers of the discount question, in the words of the project. Never a
  percentage and never an amount.

  Use it like this:   {{ discount_answer('is_yes') }} as discount_answer
#}
{% macro discount_answer(is_yes) -%}
    case when {{ is_yes }} then 'give a discount' else 'no discount needed' end
{%- endmacro %}
