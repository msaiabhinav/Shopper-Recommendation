-- Stage 3, step 3.2: one row about the run of the job that learned the yes or no rule on
-- the voucher test.
--
-- The voucher test is not H&M's data (docs/data_card.md).
--
-- The job (src/retail/discount/learn_voucher_rule.py) cuts the customers of the random part
-- into four quarters and scores each quarter with models that learned from the other three.
-- It writes one row about its run into the dataset of the model jobs, and this table shows
-- what a reader of the page needs of it.
--
--   part_order, part                    the part of the test that the row is about: 1,
--                                       the random part. The rule uses no other part.
--   customers                           the customers of the random part, all of whom got
--                                       their scores
--   quarters                            into how many parts they were cut
--   inputs                              how many facts about a customer a model reads
--   customers_in_the_smallest_quarter, customers_in_the_largest_quarter
--                                       the sizes of the quarters. A model learns from all
--                                       customers but those of the quarter it scores.
--   trees, leaves                       two settings of every model, fixed in advance
--   run_on                              the day of the run, in world time
--
-- The rule on small groups: a count of 1 to 9 customers is left empty, and the sizes of the
-- quarters are left empty together.
with run as (
    select * from {{ source('ml', 'voucher_run') }}
)

select
    1 as part_order,
    'Random part' as part,
    run_on,
    case when {{ may_be_said('customers') }} then customers end as customers,
    quarters,
    inputs,
    case
        when
            {{ may_be_said('customers') }}
            and {{ may_be_said('customers_in_the_smallest_quarter') }}
            and {{ may_be_said('customers_in_the_largest_quarter') }}
            then customers_in_the_smallest_quarter
    end as customers_in_the_smallest_quarter,
    case
        when
            {{ may_be_said('customers') }}
            and {{ may_be_said('customers_in_the_smallest_quarter') }}
            and {{ may_be_said('customers_in_the_largest_quarter') }}
            then customers_in_the_largest_quarter
    end as customers_in_the_largest_quarter,
    trees,
    leaves
from run
