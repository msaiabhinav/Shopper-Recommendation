-- ml.propensity_contest holds, for every model, blend and simple rule of the comparison
-- and for every selection week, the buyers found in the top tenth of the customers. The
-- job that compares the models counts them in Python. This check returns every row that
-- cannot be right:
--
--   the week is not a selection week
--   the scored customers of the week, or how many of them bought, are not what
--   target_weekly counts from the clean tables
--   the top tenth does not hold the first ten of 100 equal parts of the customers
--   more buyers in the top tenth than it has customers or than the week has buyers, or
--   fewer than there have to be
--   the AUC is not between 0 and 1, or the log loss is below 0
--   a single model names members, or does not say how many rows it learned from, or
--   learned from more rows than the training weeks hold
--   a blend names fewer than two members, or a rule has a log loss
--
-- It also returns a row for a candidate that does not have exactly one row for every
-- selection week, or whose place in the list is shared with another name. And it returns a
-- row if the one row about the last run (ml.propensity_run) does not describe the training
-- weeks and the selection weeks as the clean tables do.
with weeks as (
    select
        weeks.week_start,
        weeks.is_training_week,
        weeks.is_selection_week,
        target_weekly.scored_customers,
        target_weekly.scored_customers_who_bought
    from {{ ref('int_target_weeks') }} as weeks
    inner join {{ ref('target_weekly') }} as target_weekly
        on weeks.week_start = target_weekly.week_start
    where weeks.is_training_week or weeks.is_selection_week
),

expected as (
    select
        min(case when is_training_week then week_start end) as first_training_week,
        max(case when is_training_week then week_start end) as last_training_week,
        sum(case when is_training_week then scored_customers else 0 end)
            as training_customer_weeks,
        sum(case when is_training_week then scored_customers_who_bought else 0 end)
            as training_customer_weeks_that_bought,
        min(case when is_selection_week then week_start end) as first_selection_week,
        max(case when is_selection_week then week_start end) as last_selection_week,
        sum(case when is_selection_week then 1 else 0 end) as selection_weeks,
        sum(case when is_selection_week then scored_customers else 0 end)
            as selection_customer_weeks,
        sum(case when is_selection_week then scored_customers_who_bought else 0 end)
            as selection_customer_weeks_that_bought
    from weeks
),

by_candidate as (
    select
        candidate,
        count(*) as contest_rows,
        count(distinct week_start) as different_weeks,
        count(distinct candidate_order) as places
    from {{ source('ml', 'propensity_contest') }}
    group by candidate
),

by_place as (
    select
        candidate_order,
        min(candidate) as candidate,
        count(distinct candidate) as names
    from {{ source('ml', 'propensity_contest') }}
    group by candidate_order
)

select
    contest.candidate,
    contest.week_start
from {{ source('ml', 'propensity_contest') }} as contest
cross join expected
left join weeks
    on contest.week_start = weeks.week_start
    and weeks.is_selection_week
where weeks.week_start is null
    or contest.scored_customers != weeks.scored_customers
    or contest.scored_customers_who_bought != weeks.scored_customers_who_bought
    or contest.customers_in_top_tenth
    != 10 * cast(floor(contest.scored_customers / 100) as int64)
    + least(mod(contest.scored_customers, 100), 10)
    or contest.top_tenth_customers_who_bought
    > least(contest.customers_in_top_tenth, contest.scored_customers_who_bought)
    or contest.top_tenth_customers_who_bought
    < greatest(
        0,
        contest.customers_in_top_tenth
        - (contest.scored_customers - contest.scored_customers_who_bought)
    )
    or contest.area_under_the_curve_in_millionths < 0
    or contest.area_under_the_curve_in_millionths > 1000000
    or contest.log_loss_in_millionths < 0
    or (
        contest.kind = 'A single model'
        and (
            contest.customer_weeks_learned_from is null
            or contest.customer_weeks_learned_from < 1
            or contest.customer_weeks_learned_from > expected.training_customer_weeks
            or contest.member_1 is not null
            or contest.member_2 is not null
            or contest.member_3 is not null
            or contest.log_loss_in_millionths is null
        )
    )
    or (
        contest.kind = 'A blend of models'
        and (
            contest.customer_weeks_learned_from is not null
            or contest.member_1 is null
            or contest.member_2 is null
            or contest.log_loss_in_millionths is null
        )
    )
    or (
        contest.kind = 'A simple rule'
        and (
            contest.customer_weeks_learned_from is not null
            or contest.member_1 is not null
            or contest.member_2 is not null
            or contest.member_3 is not null
            or contest.log_loss_in_millionths is not null
        )
    )

union all

select
    by_candidate.candidate,
    cast(null as date) as week_start
from by_candidate
cross join expected
where by_candidate.contest_rows != expected.selection_weeks
    or by_candidate.different_weeks != expected.selection_weeks
    or by_candidate.places != 1

union all

select
    by_place.candidate,
    cast(null as date) as week_start
from by_place
where by_place.names != 1

union all

select
    last_run.best_candidate as candidate,
    cast(null as date) as week_start
from {{ source('ml', 'propensity_run') }} as last_run
cross join expected
where last_run.first_training_week != expected.first_training_week
    or last_run.last_training_week != expected.last_training_week
    or last_run.training_customer_weeks != expected.training_customer_weeks
    or last_run.training_customer_weeks_that_bought
    != expected.training_customer_weeks_that_bought
    or last_run.first_selection_week != expected.first_selection_week
    or last_run.last_selection_week != expected.last_selection_week
    or last_run.selection_customer_weeks != expected.selection_customer_weeks
    or last_run.selection_customer_weeks_that_bought
    != expected.selection_customer_weeks_that_bought
