-- The table of the one test on another shop's data (step 5.2, seeds/project_tests_voucher.csv)
-- has one row, the read-out of the voucher test, and the columns of that row say related
-- things. This check returns a row for everything that does not fit together.
-- macros/tests_that_do_not_fit.sql has the rules.
--
-- The voucher test has a place of its own among all tests of the project, and this table
-- holds that place and no other.
{{ tests_that_do_not_fit(ref('project_tests_voucher'), [var('place_of_the_voucher_test')]) }}
