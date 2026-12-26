-- Step 2.2: the comparison of the models. Which one finds the most buyers?
--
-- One row for each model, each blend of models and each of the two simple rules. Every model
-- learned from the training weeks and then put the scored customers of each selection week
-- in a line, best first. The selection weeks come after the training weeks, so no model had
-- seen them. This table adds the selection weeks together.
--
--   candidate_order                 the place in the list, from simple to involved
--   candidate                       the name of the model, blend or rule
--   family                          the kind of model, such as "LightGBM"
--   kind                            a single model, a blend of models, or a simple rule
--   settings                        its main settings, in a few words
--   inputs                          how many numbers about a customer it is given
--   customer_weeks_learned_from     how many rows it learned from. The slower methods learn
--                                   from two million rows drawn by chance. Empty for a blend
--                                   and for a rule.
--   member_1, member_2, member_3    the models that a blend averages
--   selection_weeks                 how many weeks are added together
--   customer_weeks                  scored customers, added up over those weeks
--   customer_weeks_that_bought      how many of them bought in their week
--   customer_weeks_in_top_tenth     how many stand in the top tenth of their week
--   top_tenth_customer_weeks_that_bought   how many of those bought
--   share_of_buyers_found           that number divided by customer_weeks_that_bought. This
--                                   is the measure of the comparison. A tenth picked by
--                                   chance would hold a share of 0.1.
--   lowest_weekly_share, highest_weekly_share   the same share in the worst and in the best
--                                   single week
--   area_under_the_curve            AUC, averaged over the weeks. Take one customer who
--                                   bought and one who did not: how often does the one who
--                                   bought have the higher score? 0.5 is a coin toss.
--   log_loss                        how far the scores are from what happened, when each
--                                   score is read as a chance. Lower is better. Empty for a
--                                   rule, which gives an order and no chance.
--   is_the_best                     true for the model that the rule of the comparison names
--                                   as the best. A check works the rule out a second time.
--
-- The job that compares the models counts these figures week by week
-- (ml.propensity_contest). Checks compare its counts with the clean tables.
with weekly as (
    select
        *,
        top_tenth_customers_who_bought / nullif(scored_customers_who_bought, 0)
            as share_of_buyers_found
    from {{ source('ml', 'propensity_contest') }}
),

added_up as (
    select
        candidate_order,
        candidate,
        family,
        kind,
        settings,
        inputs,
        customer_weeks_learned_from,
        member_1,
        member_2,
        member_3,
        is_the_best,
        count(*) as selection_weeks,
        sum(scored_customers) as customer_weeks,
        sum(scored_customers_who_bought) as customer_weeks_that_bought,
        sum(customers_in_top_tenth) as customer_weeks_in_top_tenth,
        sum(top_tenth_customers_who_bought) as top_tenth_customer_weeks_that_bought,
        min(share_of_buyers_found) as lowest_weekly_share,
        max(share_of_buyers_found) as highest_weekly_share,
        -- Both are stored as whole millionths, so these sums are sums of whole numbers.
        sum(area_under_the_curve_in_millionths) / nullif(count(area_under_the_curve_in_millionths), 0)
            as area_under_the_curve_in_millionths,
        sum(log_loss_in_millionths * scored_customers)
        / nullif(sum(case when log_loss_in_millionths is not null then scored_customers end), 0)
            as log_loss_in_millionths
    from weekly
    group by
        candidate_order,
        candidate,
        family,
        kind,
        settings,
        inputs,
        customer_weeks_learned_from,
        member_1,
        member_2,
        member_3,
        is_the_best
)

select
    candidate_order,
    candidate,
    family,
    kind,
    settings,
    inputs,
    customer_weeks_learned_from,
    member_1,
    member_2,
    member_3,
    selection_weeks,
    customer_weeks,
    customer_weeks_that_bought,
    customer_weeks_in_top_tenth,
    top_tenth_customer_weeks_that_bought,
    top_tenth_customer_weeks_that_bought / nullif(customer_weeks_that_bought, 0)
        as share_of_buyers_found,
    lowest_weekly_share,
    highest_weekly_share,
    area_under_the_curve_in_millionths / 1000000 as area_under_the_curve,
    log_loss_in_millionths / 1000000 as log_loss,
    is_the_best
from added_up
