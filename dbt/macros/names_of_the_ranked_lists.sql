{#
  The lists of step 4.2 and the sources of the ranked list: their numbers and their names.

  Step 4.2 adds a third list to the two simple ones of step 4.1 (names_of_the_lists.sql):

      1   Best-sellers   the products that sold the most pieces in the week before
      2   Buy again      the customer's own products of the 52 weeks before
      3   Ranked list    twelve products that a model put first, picked from three sources

  The numbers put the lists in the order in which a page shows them.

  Use it like this:   {{ ranked_list_name('list_order') }} as list_name
#}
{% macro ranked_list_name(list_order) -%}
    case {{ list_order }}
        when 3 then 'Ranked list'
        else {{ list_name(list_order) }}
    end
{%- endmacro %}


{#
  The numbers of the three lists, one row each. With it a result table has a row for each
  list, also when a list found nothing.

  Use it like this:   with three_lists as ({{ all_ranked_lists() }})
#}
{% macro all_ranked_lists() -%}
    {{ whole_numbers(1, 3, 'list_order') }}
{%- endmacro %}


{#
  Where a product of a ranked list comes from, as the purchases before the week say it:

      1   Bought before     the customer bought the product in the 52 weeks before the week
      2   Bought together   the customer did not, and the product is no best-seller of the
                            week. So it stands on the list because other customers bought it
                            on the same day as a product that this customer bought.
      3   Best-sellers      the customer did not buy it before, and it is one of the twelve
                            best-sellers of the week

  A product that the customer bought before counts as "Bought before" whatever else is true
  of it. So "Bought together" holds exactly the products that neither simple list of
  step 4.1 could have shown.

  Use it like this:   {{ source_name('source_order') }} as source_name
#}
{% macro source_name(source_order) -%}
    case {{ source_order }}
        when 1 then 'Bought before'
        when 2 then 'Bought together'
        else 'Best-sellers'
    end
{%- endmacro %}


{#
  The numbers of the three sources, one row each.

  Use it like this:   with three_sources as ({{ all_sources() }})
#}
{% macro all_sources() -%}
    {{ whole_numbers(1, 3, 'source_order') }}
{%- endmacro %}
