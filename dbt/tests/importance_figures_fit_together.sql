-- propensity_feature_importance says how many buyers the best model finds in the top
-- tenth before and after the values of an input are shuffled among the customers. This
-- check returns every row that cannot be right:
--
--   the rows were not all measured on the same customer-weeks: another number of rows, of
--   buyers, or of buyers found with nothing shuffled
--   more rows or more buyers than the selection weeks hold, or no row at all
--   more buyers found than there are buyers, before or after the shuffling
--   the share is not the buyers lost divided by the buyers found before
--   a group of inputs whose group is not itself, or an input whose group is not in the
--   table
--
-- It also returns a row if the table holds no group of inputs or no single input.
with importance as (
    select *
    from {{ ref('propensity_feature_importance') }}
),

shared as (
    select
        min(customer_weeks) as customer_weeks,
        min(customer_weeks_that_bought) as customer_weeks_that_bought,
        min(top_tenth_customer_weeks_that_bought) as top_tenth_customer_weeks_that_bought,
        sum(case when kind = 'A group of inputs' then 1 else 0 end) as group_rows,
        sum(case when kind = 'One input' then 1 else 0 end) as input_rows
    from importance
),

groups_of_inputs as (
    select input_name as group_name
    from importance
    where kind = 'A group of inputs'
)

select importance.input_name
from importance
cross join shared
cross join {{ source('ml', 'propensity_run') }} as last_run
left join groups_of_inputs
    on importance.group_name = groups_of_inputs.group_name
where importance.customer_weeks != shared.customer_weeks
    or importance.customer_weeks_that_bought != shared.customer_weeks_that_bought
    or importance.top_tenth_customer_weeks_that_bought
    != shared.top_tenth_customer_weeks_that_bought
    or importance.customer_weeks < 1
    or importance.customer_weeks > last_run.selection_customer_weeks
    or importance.customer_weeks_that_bought > last_run.selection_customer_weeks_that_bought
    or importance.customer_weeks_that_bought > importance.customer_weeks
    or importance.customer_weeks_that_bought < 0
    or importance.top_tenth_customer_weeks_that_bought > importance.customer_weeks_that_bought
    or importance.top_tenth_customer_weeks_that_bought < 0
    or importance.top_tenth_customer_weeks_that_bought_when_shuffled
    > importance.customer_weeks_that_bought
    or importance.top_tenth_customer_weeks_that_bought_when_shuffled < 0
    or (
        importance.top_tenth_customer_weeks_that_bought > 0
        and (
            importance.share_of_found_buyers_lost is null
            or abs(
                importance.share_of_found_buyers_lost
                - (
                    importance.top_tenth_customer_weeks_that_bought
                    - importance.top_tenth_customer_weeks_that_bought_when_shuffled
                )
                / importance.top_tenth_customer_weeks_that_bought
            ) > 0.000000001
        )
    )
    or groups_of_inputs.group_name is null
    or (importance.kind = 'A group of inputs' and importance.group_name != importance.input_name)

union all

select cast(null as string) as input_name
from shared
where shared.group_rows is null
    or shared.group_rows < 1
    or shared.input_rows < 1
