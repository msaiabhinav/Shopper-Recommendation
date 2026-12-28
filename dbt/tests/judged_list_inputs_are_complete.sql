-- ml.replay_recommendation_inputs has one row for each input of the model behind the
-- ranked lists of the live weeks (step 4.3), and judged_lists_inputs shows the same rows
-- with two shares. This check returns a row for everything that cannot be right:
--
--   there is no input, or the inputs are not numbered from 1 on without a gap, or a name
--   stands twice
--   a group of inputs has two names, or one name stands for two groups
--   an input has a negative figure, or a gain though the model never split on it
--   judged_lists_inputs does not have exactly the rows that the job wrote
--   the inputs are not those of the model of step 4.2 (ml.recommendation_inputs): the same
--   inputs, in the same order and in the same groups. The model of the live weeks may
--   differ in what it learned from, never in what it looks at.
--   a share is not the figure divided by the total of all inputs
with inputs as (
    select
        input_order,
        input_name,
        group_order,
        group_name,
        splits,
        gain
    from {{ source('ml', 'replay_recommendation_inputs') }}
),

shown as (
    select
        input_order,
        input_name,
        group_order,
        group_name,
        splits,
        share_of_splits,
        gain,
        share_of_gain
    from {{ ref('judged_lists_inputs') }}
),

in_all as (
    select
        count(*) as inputs,
        coalesce(min(input_order), 0) as first_order,
        coalesce(max(input_order), 0) as last_order,
        count(distinct input_order) as different_orders,
        count(distinct input_name) as different_names,
        coalesce(sum(splits), 0) as splits,
        coalesce(sum(gain), 0) as gain
    from inputs
),

names_of_a_group as (
    select
        group_order,
        count(distinct group_name) as names
    from inputs
    group by group_order
),

orders_of_a_name as (
    select
        group_name,
        count(distinct group_order) as orders
    from inputs
    group by group_name
)

select 'the inputs are not numbered from 1 on without a gap, or a name stands twice'
    as what_is_wrong
from in_all
where inputs = 0
    or first_order != 1
    or last_order != inputs
    or different_orders != inputs
    or different_names != inputs

union all

select 'a group of inputs has two names' as what_is_wrong
from names_of_a_group
where names != 1

union all

select 'one name stands for two groups of inputs' as what_is_wrong
from orders_of_a_name
where orders != 1

union all

select 'an input has a negative figure, or a gain without a split' as what_is_wrong
from inputs
where splits < 0
    or gain < 0
    or (splits = 0 and gain != 0)

union all

select 'judged_lists_inputs does not have exactly the rows that the job wrote'
    as what_is_wrong
from inputs
full outer join shown
    on inputs.input_order = shown.input_order
where inputs.input_order is null
    or shown.input_order is null
    or inputs.input_name != shown.input_name
    or inputs.group_order != shown.group_order
    or inputs.group_name != shown.group_name
    or inputs.splits != shown.splits
    or inputs.gain != shown.gain

union all

select 'a share is not the figure divided by the total of all inputs' as what_is_wrong
from shown
cross join in_all
where (in_all.splits > 0 and shown.share_of_splits is null)
    or (in_all.gain > 0 and shown.share_of_gain is null)
    or abs(shown.share_of_splits - shown.splits / nullif(in_all.splits, 0)) > 0.000000000001
    or abs(shown.share_of_gain - shown.gain / nullif(in_all.gain, 0)) > 0.000000000001

union all

select 'the inputs are not those of the model of step 4.2' as what_is_wrong
from inputs
full outer join {{ source('ml', 'recommendation_inputs') }} as of_step_4_2
    on inputs.input_order = of_step_4_2.input_order
where inputs.input_order is null
    or of_step_4_2.input_order is null
    or inputs.input_name != of_step_4_2.input_name
    or inputs.group_order != of_step_4_2.group_order
    or inputs.group_name != of_step_4_2.group_name
