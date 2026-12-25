{#
  Decides in which dataset a table or view is built.

  dbt_project.yml gives every folder of models a layer: "staging" or "marts". This macro turns
  the layer into the name of the dataset:

      target bigquery          staging          marts
      target bigquery_sample   sample_staging   sample_marts
      target test_bench        staging          marts     (inside the local test database)

  So the tables built from one customer in ten never mix with the real ones.

  dbt calls this macro by itself for every model. Without it, dbt would glue the two names
  together and build "staging_marts".
#}
{% macro generate_schema_name(custom_schema_name, node) -%}
    {%- if custom_schema_name is none -%}
        {{ target.schema }}
    {%- elif target.name == 'bigquery_sample' -%}
        sample_{{ custom_schema_name | trim }}
    {%- else -%}
        {{ custom_schema_name | trim }}
    {%- endif -%}
{%- endmacro %}
