-- The table of the tests on H&M's data (step 5.2, seeds/project_tests.csv) has one row for
-- each test, and the columns of a row say related things. This check returns a row for
-- everything that does not fit together. macros/tests_that_do_not_fit.sql has the rules.
--
-- The places of the tests run from 1 to the number of all tests. One of them belongs to the
-- voucher test of another shop, which is in a table of its own. So this table has every
-- place but that one.
{%- set places = [] %}
{%- for place in range(1, var('project_tests') + 1) %}
    {%- if place != var('place_of_the_voucher_test') %}
        {%- do places.append(place) %}
    {%- endif %}
{%- endfor %}

{{ tests_that_do_not_fit(ref('project_tests'), places) }}
