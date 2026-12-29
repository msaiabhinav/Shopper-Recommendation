{#
  The rows of a table of tests (step 5.2) in which something does not fit together. The two
  checks project_tests_fit_together and project_tests_voucher_fit_together use it, one for
  each of the two tables. A check passes when this query returns no row.

  table    the table to look at
  places   the places (test_order) that belong to this table: every one of them has to be
           there, and no other

  What has to fit:

    the table has exactly one row for each of its places
    a test has at least one condition, and no more conditions hold than there are
    the outcome is "failed" if a condition does not hold, and otherwise it is not
    a caution stands next to the outcome "passed with a caution", and next to no other

  The two files are written by code that makes sure of the same things
  (src/retail/reports/project_tests.py). This check looks at the tables as they arrived in
  the warehouse.
#}
{% macro tests_that_do_not_fit(table, places) %}
with tests as (
    select
        test_order,
        conditions,
        conditions_that_hold,
        outcome,
        -- An empty cell of the file arrives as "nothing". Both count as no caution.
        coalesce(caution, '') as caution
    from {{ table }}
),

-- Counted apart: a table without any row has no row that could break a rule.
size as (
    select count(*) as tests
    from tests
),

does_not_fit as (
    select
        'the table does not have a row for each of its places' as problem,
        cast(null as int64) as test_order
    from size
    where tests != {{ places | length }}

    union all

    select 'the place does not belong to this table' as problem, test_order
    from tests
    where test_order not in ({{ places | join(', ') }})

    union all

    select 'there is no condition, or more hold than there are' as problem, test_order
    from tests
    where conditions < 1 or conditions_that_hold < 0 or conditions_that_hold > conditions

    union all

    select 'the outcome does not follow from the conditions' as problem, test_order
    from tests
    where (outcome = 'failed') != (conditions_that_hold < conditions)

    union all

    select 'a caution goes with the outcome "passed with a caution" only' as problem, test_order
    from tests
    where (outcome = 'passed with a caution') != (caution != '')
)

select *
from does_not_fit
{% endmacro %}
