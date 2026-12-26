-- Which model is the best one was fixed by a rule before anything was trained
-- (docs/decisions.md, "Step 2.2"):
--
--   The best single model is the one that found the most buyers in the top tenth, added up
--   over the selection weeks. If two found equally many, the one that stands earlier in the
--   list wins: the list runs from simple to involved.
--   The best blend is found the same way.
--   The blend is the best one only if it found at least one buyer more for every 1000
--   buyers than the best single model. Otherwise the best single model is.
--   A simple rule cannot be the best model.
--
-- The job applies this rule in Python. This check applies it a second time, in SQL, to
-- the counts of the result table. It returns every candidate that is marked as the best
-- without being the one the rule names, or the other way round. It also returns a row if
-- the rule names nobody, or if the one row about the last run names another model.
with candidates as (
    select
        candidate_order,
        candidate,
        kind,
        is_the_best,
        top_tenth_customer_weeks_that_bought as found,
        customer_weeks_that_bought as buyers
    from {{ ref('propensity_contest') }}
),

in_line as (
    select
        candidate,
        kind,
        found,
        -- The sum of whole numbers decides, and then the place in the list.
        row_number() over (partition by kind order by found desc, candidate_order) as place
    from candidates
    where kind != 'A simple rule'
),

best_single as (
    select
        candidate,
        found
    from in_line
    where kind = 'A single model' and place = 1
),

best_blend as (
    select
        candidate,
        found
    from in_line
    where kind = 'A blend of models' and place = 1
),

buyers as (
    select max(buyers) as buyers
    from candidates
),

named as (
    select
        case
            when
                (best_blend.found - best_single.found)
                * {{ var('a_blend_needs_one_more_buyer_in') }} >= buyers.buyers
                then best_blend.candidate
            else best_single.candidate
        end as candidate
    from best_single
    cross join best_blend
    cross join buyers
)

select candidates.candidate
from candidates
left join named
    on candidates.candidate = named.candidate
where candidates.is_the_best != (named.candidate is not null)

union all

select cast(null as string) as candidate
from (
    select count(*) as named_candidates
    from named
) as counted
where counted.named_candidates != 1

union all

select last_run.best_candidate as candidate
from {{ source('ml', 'propensity_run') }} as last_run
left join named
    on last_run.best_candidate = named.candidate
where named.candidate is null
