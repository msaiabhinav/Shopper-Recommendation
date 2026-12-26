-- ml.propensity_scores holds the chance to buy that the best model of step 2.2 gives a
-- customer for a week. This check returns every customer and week for which the scores
-- cannot be right:
--
--   a scored customer of a judging week has no score, or more than one
--   there is a score for a week that is not a judging week, or for a customer who is not
--   scored in that week
--   a score is not between 0 and 1,000,000 millionths
--
-- "Scored customer" means: the customer has a row in features_customer_week for the week.
with scores as (
    select
        customer_key,
        week_start,
        count(*) as scores,
        min(score_in_millionths) as lowest_score,
        max(score_in_millionths) as highest_score
    from {{ source('ml', 'propensity_scores') }}
    group by customer_key, week_start
),

to_score as (
    select
        features.customer_key,
        features.week_start
    from {{ ref('features_customer_week') }} as features
    inner join {{ ref('int_target_weeks') }} as weeks
        on features.week_start = weeks.week_start
    where weeks.is_judging_week
)

select
    coalesce(to_score.customer_key, scores.customer_key) as customer_key,
    coalesce(to_score.week_start, scores.week_start) as week_start
from to_score
full outer join scores
    on to_score.customer_key = scores.customer_key
    and to_score.week_start = scores.week_start
where to_score.customer_key is null
    or scores.customer_key is null
    or scores.scores != 1
    or scores.lowest_score < 0
    or scores.highest_score > 1000000
