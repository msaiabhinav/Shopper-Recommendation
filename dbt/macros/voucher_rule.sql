{#
  Step 3.2: the yes or no rule on the customers of the voucher test. The voucher test is not
  H&M's data: the online shop Lazada published it with the research paper DESCN (KDD 2022).
  docs/decisions.md has the rules of the step under "Step 3.2", and
  src/retail/discount/rule_plan.py holds the same settings for the job that learns the rule.
#}


{#
  The code of the 83 facts of a customer of the voucher test: the MD5 hash of the facts as
  the file writes them, with "|" between them, as 32 characters. Two customers have the same
  code exactly if they are written alike in all 83 facts. Python gives the same code with
  hashlib.md5("|".join(facts).encode()).hexdigest(), which is how the tests work it out a
  second time.

  Use it like this, on the raw table of the random part:
      {{ facts_code_of_a_voucher_customer() }} as facts_code
#}
{% macro facts_code_of_a_voucher_customer() -%}
    {%- set facts = [] -%}
    {%- for number in range(var('voucher_test_facts')) -%}
        {%- do facts.append('f' ~ number) -%}
    {%- endfor -%}
    {{ dbt.hash("concat(" ~ facts | join(", '|', ") ~ ")") }}
{%- endmacro %}


{#
  The code that puts customers with the same score in an order: the MD5 hash of the words
  "voucher customer" and the number of the row. A hash scatters its input, so the order has
  nothing to do with the order of the rows in the file, with the voucher or with the
  response. Python gives the same code with
  hashlib.md5(f"voucher customer {data_id}".encode()).hexdigest().

  Use it like this:   {{ tie_code_of_a_voucher_customer('data_id') }} as tie_code
#}
{% macro tie_code_of_a_voucher_customer(data_id) -%}
    {{ dbt.hash("concat('voucher customer ', " ~ data_id ~ ")") }}
{%- endmacro %}


{#
  The quarter of the test that a customer belongs to, from the code of their facts: 1 if the
  code starts with 0 to 3, 2 for 4 to 7, 3 for 8 to b and 4 for c to f. A hash scatters, so
  each quarter holds about a quarter of the customers, and customers who are alike in all 83
  facts are always in the same quarter.

  Use it like this:   {{ quarter_of_the_voucher_test('facts_code') }} as test_quarter
#}
{% macro quarter_of_the_voucher_test(facts_code) -%}
    case
        when substr({{ facts_code }}, 1, 1) in ('0', '1', '2', '3') then 1
        when substr({{ facts_code }}, 1, 1) in ('4', '5', '6', '7') then 2
        when substr({{ facts_code }}, 1, 1) in ('8', '9', 'a', 'b') then 3
        else 4
    end
{%- endmacro %}


{#
  The three orders of the customers that step 3.2 tries, by their numbers:

      1   Two models          the rule of the step. One model learns who responds with a
                              voucher, one who responds without, and the score is the first
                              chance minus the second.
      2   X-learner           a second way to learn the same thing. Shown, decides nothing.
      3   Likely to respond   the plain way: one model of who responds at all. Shown, decides
                              nothing.

  Use it like this:   {{ voucher_rule_name('rule_order') }} as rule_name
#}
{% macro voucher_rule_name(rule_order) -%}
    case {{ rule_order }}
        when 1 then 'Two models'
        when 2 then 'X-learner'
        else 'Likely to respond'
    end
{%- endmacro %}


{#
  The numbers of the three orders, one row each.

  Use it like this:   with all_rules as ({{ all_voucher_rules() }})
#}
{% macro all_voucher_rules() -%}
    {{ whole_numbers(1, 3, 'rule_order') }}
{%- endmacro %}


{#
  The two answers, by their numbers: 1 is a yes and 2 is a no. The words are those of the
  design: a yes is "give a discount", which is a voucher in this shop.

  Use it like this:   {{ voucher_answer('answer_order') }} as answer
#}
{% macro voucher_answer(answer_order) -%}
    case {{ answer_order }}
        when 1 then 'Give a discount'
        else 'No discount needed'
    end
{%- endmacro %}


{#
  The answer for a customer, from the tenth of their quarter that they stand in: a yes for
  the first voucher_rule_tenths_with_a_yes tenths, and a no for the others.

  Use it like this:   {{ voucher_answer_order('tenth') }} as answer_order
#}
{% macro voucher_answer_order(tenth) -%}
    case when {{ tenth }} <= {{ var('voucher_rule_tenths_with_a_yes') }} then 1 else 2 end
{%- endmacro %}


{#
  The two ends of the range of a share: the Wilson score interval, the range of step 3.1
  (models/reporting/discount_readout.sql explains it). "top" customers of "bottom"
  responded. A group that nobody is in has no range.

  Use it like this:   {{ wilson_lowest('responded', 'customers') }} as share_lowest
#}
{% macro wilson_lowest(top, bottom) -%}
    {%- set z = var('z_of_95_percent') -%}
    case
        when {{ bottom }} > 0
            then greatest(
                (
                    {{ top }} / nullif({{ bottom }}, 0)
                    + {{ z }} * {{ z }} / nullif(2 * {{ bottom }}, 0)
                ) / (1 + {{ z }} * {{ z }} / nullif({{ bottom }}, 0))
                - {{ z }} * sqrt(
                    ({{ top }} / nullif({{ bottom }}, 0))
                    * (1 - {{ top }} / nullif({{ bottom }}, 0))
                    / nullif({{ bottom }}, 0)
                    + {{ z }} * {{ z }} / nullif(4.0 * {{ bottom }} * {{ bottom }}, 0)
                ) / (1 + {{ z }} * {{ z }} / nullif({{ bottom }}, 0)),
                0
            )
    end
{%- endmacro %}

{% macro wilson_highest(top, bottom) -%}
    {%- set z = var('z_of_95_percent') -%}
    case
        when {{ bottom }} > 0
            then least(
                (
                    {{ top }} / nullif({{ bottom }}, 0)
                    + {{ z }} * {{ z }} / nullif(2 * {{ bottom }}, 0)
                ) / (1 + {{ z }} * {{ z }} / nullif({{ bottom }}, 0))
                + {{ z }} * sqrt(
                    ({{ top }} / nullif({{ bottom }}, 0))
                    * (1 - {{ top }} / nullif({{ bottom }}, 0))
                    / nullif({{ bottom }}, 0)
                    + {{ z }} * {{ z }} / nullif(4.0 * {{ bottom }} * {{ bottom }}, 0)
                ) / (1 + {{ z }} * {{ z }} / nullif({{ bottom }}, 0)),
                1
            )
    end
{%- endmacro %}


{#
  True if a count of customers may be said: nobody, or at least smallest_group customers
  (docs/decisions.md has the rule on small groups).

  Use it like this:   {{ may_be_said('customers') }}
#}
{% macro may_be_said(count) -%}
    ({{ count }} = 0 or {{ count }} >= {{ var('smallest_group') }})
{%- endmacro %}


{#
  True if a group of customers of the voucher test may be shown with its figures: the
  customers with a voucher and without, those of each who responded and those of each who
  did not. Each of the six counts has to be nobody or at least smallest_group customers,
  because each can be worked out from the others.

  Use it like this:
      {{ voucher_counts_may_be_said('with_voucher', 'with_voucher_responded',
                                    'without_voucher', 'without_voucher_responded') }}
#}
{% macro voucher_counts_may_be_said(with_voucher, with_responded, without, without_responded) -%}
    (
        {{ may_be_said(with_voucher) }}
        and {{ may_be_said(with_responded) }}
        and {{ may_be_said(with_voucher ~ ' - ' ~ with_responded) }}
        and {{ may_be_said(without) }}
        and {{ may_be_said(without_responded) }}
        and {{ may_be_said(without ~ ' - ' ~ without_responded) }}
    )
{%- endmacro %}


{#
  True if a figure of a result table is not what a check works out for it: one of the two
  is empty and the other is not, or they differ by more than a hair. Two decimal numbers
  that should be equal can differ in their last digits, so a very small difference is let
  through.

  Use it like this:   or {{ figure_differs('found.difference', 'expected.difference') }}
#}
{% macro figure_differs(found, expected) -%}
    (
        ({{ found }} is null) != (({{ expected }}) is null)
        or abs({{ found }} - ({{ expected }})) > 0.000000001
    )
{%- endmacro %}
