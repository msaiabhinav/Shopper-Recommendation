{#
  The two simple lists of step 4.1: their numbers, their names, and the places of a list.

  Step 4.1 makes two lists of products for a customer and a week, without a model:

      1   Best-sellers   the products that sold the most pieces in the week before the week
                         of the list. The same list for every customer.
      2   Buy again      the products the customer bought in the 52 weeks before the week of
                         the list, the most recent first. Where fewer than twelve are known,
                         best-sellers fill the places that are left.

  models/marts/fct_best_sellers.sql and models/intermediate/int_buy_again_lists.sql have the
  rules of the two lists. The numbers put the lists in the order in which a page shows them.

  Use it like this:   {{ list_name('list_order') }} as list_name
#}
{% macro list_name(list_order) -%}
    case {{ list_order }}
        when 1 then 'Best-sellers'
        else 'Buy again'
    end
{%- endmacro %}


{#
  The numbers of the two lists, one row each. With it a result table has a row for each
  list, also when a list found nothing.

  Use it like this:   with both_lists as ({{ all_lists() }})
#}
{% macro all_lists() -%}
    {%- for number in [1, 2] %}
    select {{ number }} as list_order
    {%- if not loop.last %}
    union all
    {%- endif %}
    {%- endfor %}
{%- endmacro %}


{#
  Whole numbers from one number to another, one row each, in a column of the given name.
  A list has the places 1 to 12, and a customer has 0 to 12 products of their own on it.

  Use it like this:   with all_places as ({{ whole_numbers(1, var('list_places'), 'place') }})
#}
{% macro whole_numbers(first, last, name) -%}
    {%- for number in range(first, last + 1) %}
    select {{ number }} as {{ name }}
    {%- if not loop.last %}
    union all
    {%- endif %}
    {%- endfor %}
{%- endmacro %}
