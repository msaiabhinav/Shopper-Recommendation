-- The job that learns the yes or no rule on the voucher test writes three scores for every
-- customer of the random part (step 3.2, ml.voucher_scores). The voucher test is not H&M's
-- data. This check returns a row for everything that does not fit the customers of
-- dim_voucher_customers:
--
--   a customer has no scores, or the scores name a customer that the test does not have
--   the scores put a customer in another quarter of the test than the customer is in. A
--   quarter is scored by models that learned from the other three, so a wrong quarter
--   would mean that a model had seen the customer it scored
--   the row about the run is missing, stands there twice, or counts another number of
--   customers than the test has
with customers as (
    select
        data_id,
        test_quarter
    from {{ ref('dim_voucher_customers') }}
),

scores as (
    select
        data_id,
        test_quarter
    from {{ source('ml', 'voucher_scores') }}
),

about_the_run as (
    select
        count(*) as times_written,
        max(customers) as customers
    from {{ source('ml', 'voucher_run') }}
),

counted as (
    select count(*) as customers
    from customers
)

select
    coalesce(customers.data_id, scores.data_id) as data_id,
    'The scores do not fit the customer' as problem
from customers
full outer join scores
    on customers.data_id = scores.data_id
where
    customers.data_id is null
    or scores.data_id is null
    or customers.test_quarter != scores.test_quarter

union all

select
    'the row about the run' as data_id,
    'The row about the run does not fit the customers' as problem
from about_the_run
cross join counted
where
    about_the_run.times_written != 1
    or about_the_run.customers is distinct from counted.customers
