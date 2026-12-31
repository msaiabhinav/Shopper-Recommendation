-- The first table of the tests (step 5.2, seeds/project_tests.csv) has one row for each test
-- on H&M's data and one for the test of the ask-the-data assistant, and the columns of a row
-- say related things. This check returns a row for everything that does not fit together.
-- macros/tests_that_do_not_fit.sql has the rules.
--
-- The places of the tests run from 1 to the number of all tests. Two of them belong to the
-- tests on the data of another shop, which are in a table of their own. So this table has
-- every place but those two.
{%- set places = [] %}
{%- for place in range(1, var('project_tests') + 1) %}
    {%- if place not in var('places_of_the_voucher_tests') %}
        {%- do places.append(place) %}
    {%- endif %}
{%- endfor %}

{{ tests_that_do_not_fit(ref('project_tests'), places) }}
