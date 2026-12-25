{#
  Proves that the Google Cloud project has billing switched on.

  Why this matters: BigQuery without a billing account runs in a trial mode called the "sandbox".
  There, tables delete themselves after 60 days and only 10 GiB can ever be stored. That is too
  small for this project.

  How the proof works: the sandbox refuses every statement that changes rows, such as INSERT.
  So this macro makes a scratch dataset, inserts one row into it and removes the dataset again.
  If the INSERT is accepted, billing is on. If not, BigQuery's own error message says so.

  It is a check, not part of the build. It leaves nothing behind when it passes.

  Run it with:  dbt run-operation check_billing --target bigquery
#}
{% macro check_billing() %}
  {% if target.type != 'bigquery' %}
    {{ exceptions.raise_compiler_error("check_billing only makes sense on BigQuery. Add: --target bigquery") }}
  {% endif %}

  {% set scratch = '`' ~ target.project ~ '`.`access_check`' %}
  {{ log("Scratch dataset for this check: " ~ scratch ~ " in location " ~ target.location, info=True) }}

  {% do run_query('create schema if not exists ' ~ scratch ~ ' options (location = "' ~ target.location ~ '")') %}
  {{ log("1 of 4: the scratch dataset exists.", info=True) }}

  {% do run_query('create or replace table ' ~ scratch ~ '.probe (checked_at timestamp)') %}
  {{ log("2 of 4: the scratch table exists.", info=True) }}

  {% do run_query('insert into ' ~ scratch ~ '.probe (checked_at) values (current_timestamp())') %}
  {{ log("3 of 4: BigQuery accepted an INSERT. Billing is switched on.", info=True) }}

  {% do run_query('drop schema ' ~ scratch ~ ' cascade') %}
  {{ log("4 of 4: the scratch dataset is removed again.", info=True) }}
{% endmacro %}
