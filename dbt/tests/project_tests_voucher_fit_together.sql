-- The table of the tests on another shop's data (step 5.2, seeds/project_tests_voucher.csv)
-- has two rows: the read-out of the voucher test, and the yes or no rule that was made from
-- that test. The columns of a row say related things. This check returns a row for
-- everything that does not fit together. macros/tests_that_do_not_fit.sql has the rules.
--
-- The two tests have places of their own among all tests of the project, and this table
-- holds those places and no other.
{{ tests_that_do_not_fit(ref('project_tests_voucher'), var('places_of_the_voucher_tests')) }}
