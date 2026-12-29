-- dim_voucher_customers holds the customers of the random part of the voucher test, each
-- with the quarter of the test they belong to (step 3.2). The voucher test is not H&M's
-- data. This check returns a row for every customer where something cannot be right:
--
--   a row of the file is missing from the table, or stands in it twice
--   the table holds a customer that the file lacks
--   the voucher or the response is not the one of the file
--   a code is not the code that the facts or the row number give
--   the quarter does not follow from the first character of the code of the facts. It is
--   worked out here in a second way: by the place of that character among the sixteen
--   characters a code is written with
--   the number of customers with the same facts is not what a second count gives
--   the view voucher_model_inputs, which is all that the job of the step reads, lacks the
--   customer, or says another quarter, voucher or response than the table does
with customers as (
    select * from {{ ref('dim_voucher_customers') }}
),

of_the_file as (
    select
        data_id,
        got_voucher,
        responded
    from {{ ref('stg_voucher_random') }}
),

as_written as (
    select
        data_id,
        facts_code,
        tie_code
    from {{ ref('stg_voucher_random_as_written') }}
),

recounted as (
    select
        data_id,
        count(*) over (partition by facts_code) as customers_with_these_facts,
        count(*) over (partition by data_id) as times_in_the_table
    from customers
)

select
    of_the_file.data_id,
    'A row of the file is missing' as problem
from of_the_file
left join customers
    on of_the_file.data_id = customers.data_id
where customers.data_id is null

union all

select
    customers.data_id,
    'Not what the file says' as problem
from customers
left join of_the_file
    on customers.data_id = of_the_file.data_id
left join as_written
    on customers.data_id = as_written.data_id
where
    of_the_file.data_id is null
    or as_written.data_id is null
    or customers.got_voucher != of_the_file.got_voucher
    or customers.responded != of_the_file.responded
    or customers.facts_code != as_written.facts_code
    or customers.tie_code != as_written.tie_code
    or length(customers.facts_code) != 32

union all

select
    data_id,
    'The quarter does not follow from the code' as problem
from customers
where
    test_quarter is distinct from cast(
        floor((strpos('0123456789abcdef', substr(facts_code, 1, 1)) - 1) / 4) as int64
    ) + 1
    or strpos('0123456789abcdef', substr(facts_code, 1, 1)) = 0

union all

select
    customers.data_id,
    'The customers with the same facts are miscounted' as problem
from customers
inner join recounted
    on customers.data_id = recounted.data_id
where
    customers.customers_with_these_facts != recounted.customers_with_these_facts
    or recounted.times_in_the_table != 1

union all

select
    customers.data_id,
    'The inputs of the model do not fit the customer' as problem
from customers
left join {{ ref('voucher_model_inputs') }} as inputs
    on customers.data_id = inputs.data_id
where
    inputs.data_id is null
    or customers.test_quarter != inputs.test_quarter
    or customers.got_voucher != inputs.got_voucher
    or customers.responded != inputs.responded
