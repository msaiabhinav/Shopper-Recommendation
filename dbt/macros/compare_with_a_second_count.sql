{#
  Two helpers for the checks that count a result table a second time (dbt/tests, the checks
  of the discount score of step 3.3).

  Such a check has the rows of the result table under the name "found" and its own count
  under the name "expected". A result table leaves a count of 1 to 9 customers empty,
  together with the figures that rest on it. So a figure has to be compared in two ways at
  once: is it empty exactly when it may not be said, and is it right when it may?

  "allowed" is a condition in SQL that is true if the figure may be said. The macro
  count_may_be_shown (macros/discount_score.sql) writes the usual one.
#}


{#
  True if a count of the result table is not what it should be: the count of the check
  where it may be said, and nothing where it may not.

  Use it like this:   or {{ count_differs('yes_customers', 'allowed.yes_ok') }}
#}
{% macro count_differs(name, allowed) -%}
    found.{{ name }} is distinct from (case when {{ allowed }} then expected.{{ name }} end)
{%- endmacro %}


{#
  True if a share of the result table is not what it should be: the count "top" of the
  check divided by its count "bottom" where it may be said and the bottom is not nothing,
  and empty everywhere else. Two decimal numbers that should be equal can differ in their
  last digits, so a very small difference is let through.

  Use it like this:
      or {{ share_differs('share_yes', 'yes_customers', 'scored_customers', 'allowed.yes_ok') }}
#}
{% macro share_differs(name, top, bottom, allowed) -%}
    (
        (found.{{ name }} is null)
        != (not ({{ allowed }}) or expected.{{ bottom }} = 0)
        or abs(found.{{ name }} - expected.{{ top }} / nullif(expected.{{ bottom }}, 0))
        > 0.000000001
    )
{%- endmacro %}
