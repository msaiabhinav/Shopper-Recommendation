{#
  The discount score of step 3.3: how its two parts become a score, an answer and a note.

  Every scored customer of a week has two parts, each a whole number from 0 to 100
  (models/marts/fct_discount_scores.sql has their rules):

      part 1   how unlikely the customer is to buy in the week on their own
      part 2   how much of what the customer bought was bought at a reduced price

  The discount score is part 1 times part 2, divided by 100 and rounded down. So it is high
  only if both parts are high. The answer is yes ("give a discount") from a score of 50 on,
  and no ("no discount needed") below it. The limits are settings in dbt_project.yml.

  The owner approved this design on 28 Dec 2026, and docs/decisions.md has the rules under
  "Step 3.3". The score is not the chance that a discount works: H&M's data never says who
  was offered a discount.

  Use it like this:   {{ discount_score('part_1', 'part_2') }} as discount_score

  A product of two parts is at most 10,000. A computer divides such a number by 100 exactly
  enough: the result is never a hair's breadth off a whole number.
#}
{% macro discount_score(part_1, part_2) -%}
    cast(floor({{ part_1 }} * {{ part_2 }} / 100) as int64)
{%- endmacro %}


{#
  True if the answer for a customer is yes: the discount score is at least the setting
  discount_yes_from_score. It is written without a division: part 1 times part 2 is at
  least 100 times that setting.

  Use it like this:   {{ is_a_yes('part_1', 'part_2') }} as is_yes
#}
{% macro is_a_yes(part_1, part_2) -%}
    ({{ part_1 }} * {{ part_2 }} >= {{ 100 * var('discount_yes_from_score') }})
{%- endmacro %}


{#
  The number of the note of a customer. A note is a hint for the marketing team, in words.
  The first rule that fits decides:

      1   the answer is yes                         give the discount with their products
      2   no, and part 2 is high                    show their products as a combo
      3   no, part 2 is low and part 1 is low       show their products
      4   no, part 2 is low and part 1 is high      show something new

  A part is high from the setting discount_part_is_high_from on.

  Use it like this:   {{ discount_note_order('part_1', 'part_2') }} as note_order
#}
{% macro discount_note_order(part_1, part_2) -%}
    case
        when {{ is_a_yes(part_1, part_2) }} then 1
        when {{ part_2 }} >= {{ var('discount_part_is_high_from') }} then 2
        when {{ part_1 }} < {{ var('discount_part_is_high_from') }} then 3
        else 4
    end
{%- endmacro %}


{#
  The short name of a note, from its number. A result table may hold only short, plain
  labels, so the full sentence of a note is written on the page and in the dashboard.

  Use it like this:   {{ discount_note_name('note_order') }} as note
#}
{% macro discount_note_name(note_order) -%}
    case {{ note_order }}
        when 1 then 'Give the discount with their 12 products'
        when 2 then 'Show their 12 products as a combo'
        when 3 then 'Show their 12 products'
        else 'Show something new'
    end
{%- endmacro %}


{#
  The numbers of the four notes, one row each. With it a result table has a row for every
  note, also for a note that no customer has.

  Use it like this:   with all_notes as ({{ all_discount_notes() }})
#}
{% macro all_discount_notes() -%}
    {%- for number in range(1, 5) %}
    select {{ number }} as note_order
    {%- if not loop.last %}
    union all
    {%- endif %}
    {%- endfor %}
{%- endmacro %}


{#
  The band of a discount score: 1 for a score of 0 to 9, 2 for 10 to 19, and so on. The
  last band also holds a score of exactly 100. A band is discount_band_width points wide.

  Use it like this:   {{ discount_band_order('discount_score') }} as band_order
#}
{% macro discount_band_order(discount_score) -%}
    {%- set width = var('discount_band_width') -%}
    least(cast(floor({{ discount_score }} / {{ width }}) as int64) + 1, {{ 100 // width }})
{%- endmacro %}


{#
  The bands of the discount score, one row each: the number of the band, its lowest and
  its highest score, and its name, such as "50 to 59".

  Use it like this:   with all_bands as ({{ all_discount_bands() }})
#}
{% macro all_discount_bands() -%}
    {%- set width = var('discount_band_width') -%}
    {%- set bands = 100 // width -%}
    {%- for number in range(1, bands + 1) %}
    select
        {{ number }} as band_order,
        {{ (number - 1) * width }} as lowest_score,
        {{ 100 if number == bands else number * width - 1 }} as highest_score,
        '{{ (number - 1) * width }} to {{ 100 if number == bands else number * width - 1 }}'
            as band
    {%- if not loop.last %}
    union all
    {%- endif %}
    {%- endfor %}
{%- endmacro %}


{#
  The four groups of customer-weeks that the table of totals of the discount score sets
  side by side, from their number.

  Use it like this:   {{ discount_who_name('who_order') }} as who
#}
{% macro discount_who_name(who_order) -%}
    case {{ who_order }}
        when 1 then 'All scored customers'
        when 2 then 'Yes by the score'
        when 3 then 'No by the score'
        else 'Yes by part 2 alone'
    end
{%- endmacro %}


{#
  True if a count of customers may be shown in a result table: it is nobody, or at least as
  many as the smallest group that a result may speak of (the setting smallest_group).

  Use it like this:   {{ count_may_be_shown('yes_customers') }} as yes_is_shown
#}
{% macro count_may_be_shown(count) -%}
    ({{ count }} = 0 or {{ count }} >= {{ var('smallest_group') }})
{%- endmacro %}
