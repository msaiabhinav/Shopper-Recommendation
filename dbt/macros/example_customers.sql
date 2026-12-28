{#
  The example customers of step 4.3: which groups get one, and under which label.

  Step 4.3 shows the ranked lists of a few example customers, with the products by name.
  An example is one customer, so it is the one place where a public table is not a table of
  totals. That is why the examples are few, why they are picked by a fixed draw that looks
  at nothing they bought, and why they appear under a neutral label and never with their
  number (models/intermediate/int_example_customers.sql has the rule, and docs/decisions.md
  the reasons).

  One example is picked from each group that is named in "example_groups" of
  dbt_project.yml, in that order. The groups are those of step 2B.1
  (macros/day_of_the_groups.sql).

  Use it like this:   with example_groups as ({{ example_groups() }})
#}
{% macro example_groups() -%}
    {%- for group_order in var('example_groups') %}
    select
        {{ loop.index }} as example_order,
        {{ group_order }} as group_order
    {%- if not loop.last %}
    union all
    {%- endif %}
    {%- endfor %}
{%- endmacro %}


{#
  The neutral label of an example customer, from its number: "Customer A" for the first,
  "Customer B" for the second, and so on. The label says nothing about the customer.

  Use it like this:   {{ example_label('example_order') }} as example_label
#}
{% macro example_label(example_order) -%}
    {%- set letters = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ' -%}
    case {{ example_order }}
        {%- for group_order in var('example_groups') %}
        when {{ loop.index }} then 'Customer {{ letters[loop.index0] }}'
        {%- endfor %}
    end
{%- endmacro %}


{#
  The code that orders the customers in the draw of the examples: the MD5 hash of the words
  "example customer" and the customer's number, written as 32 characters. A hash scatters
  its input: customers with neighbouring numbers get codes that have nothing to do with
  each other, and the code depends on nothing that the customer bought. The customer with
  the lowest code of a group is its example. Python gives the same code with
  hashlib.md5(f"example customer {number}".encode()).hexdigest(), which is how the tests
  work the draw out a second time.

  Use it like this:   {{ draw_code_of_an_example('buyers.customer_key') }} as draw_code
#}
{% macro draw_code_of_an_example(customer_key) -%}
    {{ dbt.hash("concat('example customer ', cast(" ~ customer_key ~ " as " ~ dbt.type_string() ~ "))") }}
{%- endmacro %}
