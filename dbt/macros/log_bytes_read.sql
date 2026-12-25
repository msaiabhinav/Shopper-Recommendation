{#
  Says how much data BigQuery read during one dbt run, so that nobody has to guess what a run
  costs.

  BigQuery charges for the amount of data its queries read, not for the time they take. The
  first 1 TiB (1,024 GiB) of a month is free. BigQuery counts at least 10 MB for every query
  that reads a table, and this macro adds up exactly what BigQuery counted.

  The line often says 0.00 GiB. BigQuery keeps the answer of every query for about 24 hours.
  If the same query comes again and its tables have not changed, BigQuery gives the kept answer,
  reads nothing and charges nothing.

  dbt calls the macro at the end of every run: see "on-run-end" in dbt_project.yml. On the
  local DuckDB test bench there is nothing to count, so it prints nothing.
#}
{% macro log_bytes_read(results) %}
  {% if execute and target.type == 'bigquery' %}
    {% set total = namespace(bytes=0) %}
    {% for result in results %}
      {% set total.bytes = total.bytes + (result.adapter_response.get('bytes_billed') or 0) %}
    {% endfor %}
    {% set gib = '%.2f' | format(total.bytes / 1073741824) %}
    {{ log("BigQuery read " ~ gib ~ " GiB for this run. The first 1,024 GiB of a month are free.", info=True) }}
  {% endif %}
{% endmacro %}
