-- Stage 2B: what the model of stage 2 thinks of each customer group.
--
-- One row per customer group of dim_customer_groups, eight in all. The groups are formed on
-- the day of the groups, 1 Jul 2020, which is the first day of the first live week. The
-- replay of step 2.3 gave every scored customer a score for that week: the chance to buy in
-- it, by the best model of step 2.2. This table sets the groups against those scores and
-- against what happened in that one week.
--
-- A customer has a score if they bought in the 52 weeks before the week. So every customer
-- of the groups Frequent, Regular, Occasional, New, Back and Slipping away has one, and
-- nobody in "Gone" or "No purchase yet" has.
--
--   scored_customers                    how many customers of the group have a score
--   customers_in_top_tenth_by_model     how many of them stand in the top tenth of the
--                                       scored customers of the week, by the model's score
--   share_in_top_tenth_by_model         the same as a share of the scored customers of the
--                                       group
--   share_of_top_tenth_by_model         the same as a share of the whole top tenth: which
--                                       part of the model's top tenth the group makes up
--   customers_in_top_tenth_by_rule      how many stand in the top tenth by the simple rule
--                                       "Bought most often"
--   share_of_top_tenth_by_rule          which part of the rule's top tenth the group makes
--                                       up
--   customers_expected_to_buy           how many buyers the model expected in the group in
--                                       that week: the scores of its customers added up,
--                                       rounded to a whole customer
--   customers_who_bought                how many customers of the group bought in the week
--   share_who_bought                    the same as a share of the scored customers of the
--                                       group
--
-- The lines of customers and the top tenth are those of steps 2.2 and 2.3
-- (intermediate/int_live_customers_in_order.sql). A check makes sure that this table and
-- replay_weekly count the same customers in that week.
--
-- A count of 1 to 9 customers is left empty, together with the shares that rest on it (the
-- setting "smallest_group" in dbt_project.yml).
with all_groups as (
    {{ all_customer_groups() }}
),

scored as (
    select
        customer_key,
        bought,
        score_in_millionths,
        part_by_model,
        part_by_most_often
    from {{ ref('int_live_customers_in_order') }}
    where week_start = {{ day_of_the_groups() }}
),

counted as (
    select
        grouped.group_order,
        sum(case when scored.customer_key is null then 0 else 1 end) as scored_customers,
        -- The line of customers is cut into 100 parts. The first ten are the top tenth.
        sum(case when scored.part_by_model <= 10 then 1 else 0 end)
            as customers_in_top_tenth_by_model,
        sum(case when scored.part_by_most_often <= 10 then 1 else 0 end)
            as customers_in_top_tenth_by_rule,
        coalesce(sum(scored.score_in_millionths), 0) as sum_of_scores_in_millionths,
        sum(case when scored.bought then 1 else 0 end) as customers_who_bought
    from {{ ref('dim_customer_groups') }} as grouped
    left join scored
        on grouped.customer_key = scored.customer_key
    group by grouped.group_order
),

-- Every group has a row, also one without a customer.
complete as (
    select
        all_groups.group_order,
        coalesce(counted.scored_customers, 0) as scored_customers,
        coalesce(counted.customers_in_top_tenth_by_model, 0)
            as customers_in_top_tenth_by_model,
        coalesce(counted.customers_in_top_tenth_by_rule, 0) as customers_in_top_tenth_by_rule,
        coalesce(counted.sum_of_scores_in_millionths, 0) as sum_of_scores_in_millionths,
        coalesce(counted.customers_who_bought, 0) as customers_who_bought
    from all_groups
    left join counted
        on all_groups.group_order = counted.group_order
),

rounded as (
    select
        complete.*,
        -- Half a customer is rounded up, as in replay_weekly.
        cast(floor((sum_of_scores_in_millionths + 500000) / 1000000) as int64)
            as customers_expected_to_buy,
        sum(customers_in_top_tenth_by_model) over () as top_tenth_by_model,
        sum(customers_in_top_tenth_by_rule) over () as top_tenth_by_rule
    from complete
),

-- A count may be shown if it is nobody or at least as many as the smallest group that a
-- result may speak of.
with_the_rule as (
    select
        rounded.*,
        scored_customers = 0
        or scored_customers >= {{ var('smallest_group') }} as group_is_shown,
        customers_in_top_tenth_by_model = 0
        or customers_in_top_tenth_by_model >= {{ var('smallest_group') }} as model_is_shown,
        customers_in_top_tenth_by_rule = 0
        or customers_in_top_tenth_by_rule >= {{ var('smallest_group') }} as rule_is_shown,
        customers_expected_to_buy = 0
        or customers_expected_to_buy >= {{ var('smallest_group') }} as expected_is_shown,
        customers_who_bought = 0
        or customers_who_bought >= {{ var('smallest_group') }} as bought_is_shown
    from rounded
)

select
    group_order,
    {{ customer_group_name('group_order') }} as customer_group,
    case when group_is_shown then scored_customers end as scored_customers,
    case when group_is_shown and model_is_shown then customers_in_top_tenth_by_model end
        as customers_in_top_tenth_by_model,
    case
        when group_is_shown and model_is_shown
            then customers_in_top_tenth_by_model / nullif(scored_customers, 0)
    end as share_in_top_tenth_by_model,
    case
        when group_is_shown and model_is_shown
            then customers_in_top_tenth_by_model / nullif(top_tenth_by_model, 0)
    end as share_of_top_tenth_by_model,
    case when group_is_shown and rule_is_shown then customers_in_top_tenth_by_rule end
        as customers_in_top_tenth_by_rule,
    case
        when group_is_shown and rule_is_shown
            then customers_in_top_tenth_by_rule / nullif(top_tenth_by_rule, 0)
    end as share_of_top_tenth_by_rule,
    case when group_is_shown and expected_is_shown then customers_expected_to_buy end
        as customers_expected_to_buy,
    case when group_is_shown and bought_is_shown then customers_who_bought end
        as customers_who_bought,
    case
        when group_is_shown and bought_is_shown
            then customers_who_bought / nullif(scored_customers, 0)
    end as share_who_bought
from with_the_rule
