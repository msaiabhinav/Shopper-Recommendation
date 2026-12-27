-- customer_groups_and_the_model sets the customer groups against the scores that the replay
-- of step 2.3 gave for the week that starts on the day of the groups. This check counts the
-- table a second time, in another way, and returns a row for everything that cannot be
-- right:
--
--   a customer of "Gone" or "No purchase yet" has a score for that week, or a customer of
--   one of the six other groups has none
--   the table does not have exactly the eight groups, each once, under its own name
--   a count is not what this check counts, or a count of 1 to 9 customers is shown, or a
--   share is not its count divided by the whole
--   the groups together are not what replay_weekly says about that week
--
-- How this check counts. The table reads a line of customers that is cut into 100 parts
-- (intermediate/int_live_customers_in_order.sql). This check takes the scores as the replay
-- wrote them (ml.replay_scores), puts the customers in a line itself and takes as many from
-- the front as replay_weekly says the top tenth holds. For the simple rule "Bought most
-- often" it puts them in line by the counts in dim_customer_groups. Who bought in the week
-- it reads from the customer-weeks.
with the_week as (
    select
        scored_customers,
        scored_customers_who_bought,
        customers_in_top_tenth,
        scored_customers_expected_to_buy
    from {{ ref('replay_weekly') }}
    where week_start = {{ day_of_the_groups() }}
),

scores as (
    select
        customer_key,
        score_in_millionths
    from {{ source('ml', 'replay_scores') }}
    where week_start = {{ day_of_the_groups() }}
),

buyers as (
    select customer_key
    from {{ ref('fct_customer_week') }}
    where week_start = {{ day_of_the_groups() }}
),

in_line as (
    select
        grouped.customer_key,
        grouped.group_order,
        scores.score_in_millionths,
        case when buyers.customer_key is null then 0 else 1 end as has_bought,
        -- The highest score first.
        row_number() over (
            order by scores.score_in_millionths desc, grouped.customer_key
        ) as place_by_model,
        -- The most weeks with a purchase first, then the most recent purchase.
        row_number() over (
            order by
                grouped.weeks_with_purchase_last_52 desc,
                grouped.days_since_last_purchase,
                grouped.customer_key
        ) as place_by_rule
    from {{ ref('dim_customer_groups') }} as grouped
    inner join scores
        on grouped.customer_key = scores.customer_key
    left join buyers
        on grouped.customer_key = buyers.customer_key
),

counted as (
    select
        in_line.group_order,
        count(*) as scored_customers,
        sum(
            case when in_line.place_by_model <= the_week.customers_in_top_tenth then 1 else 0 end
        ) as customers_in_top_tenth_by_model,
        sum(
            case when in_line.place_by_rule <= the_week.customers_in_top_tenth then 1 else 0 end
        ) as customers_in_top_tenth_by_rule,
        sum(in_line.score_in_millionths) as sum_of_scores_in_millionths,
        sum(in_line.has_bought) as customers_who_bought
    from in_line
    cross join the_week
    group by in_line.group_order
),

all_groups as (
    {{ all_customer_groups() }}
),

-- One row per group. If replay_weekly did not have the week, there would be no row here,
-- and every group of the table would be reported below.
expected as (
    select
        all_groups.group_order,
        the_week.customers_in_top_tenth,
        coalesce(counted.scored_customers, 0) as scored_customers,
        coalesce(counted.customers_in_top_tenth_by_model, 0)
            as customers_in_top_tenth_by_model,
        coalesce(counted.customers_in_top_tenth_by_rule, 0) as customers_in_top_tenth_by_rule,
        -- Half a customer is rounded up, as in replay_weekly.
        cast(
            floor((coalesce(counted.sum_of_scores_in_millionths, 0) + 500000) / 1000000)
            as int64
        ) as customers_expected_to_buy,
        coalesce(counted.customers_who_bought, 0) as customers_who_bought
    from all_groups
    cross join the_week
    left join counted
        on all_groups.group_order = counted.group_order
),

found as (
    select
        group_order,
        count(*) as how_often,
        min(customer_group) as customer_group,
        min(scored_customers) as scored_customers,
        min(customers_in_top_tenth_by_model) as customers_in_top_tenth_by_model,
        min(share_in_top_tenth_by_model) as share_in_top_tenth_by_model,
        min(share_of_top_tenth_by_model) as share_of_top_tenth_by_model,
        min(customers_in_top_tenth_by_rule) as customers_in_top_tenth_by_rule,
        min(share_of_top_tenth_by_rule) as share_of_top_tenth_by_rule,
        min(customers_expected_to_buy) as customers_expected_to_buy,
        min(customers_who_bought) as customers_who_bought,
        min(share_who_bought) as share_who_bought
    from {{ ref('customer_groups_and_the_model') }}
    group by group_order
),

compared as (
    select
        expected.group_order as expected_group_order,
        found.group_order as found_group_order,
        found.how_often,
        found.customer_group,
        {{ customer_group_name('expected.group_order') }} as expected_customer_group,
        expected.scored_customers = 0
        or expected.scored_customers >= {{ var('smallest_group') }} as group_is_shown,
        expected.customers_in_top_tenth_by_model = 0
        or expected.customers_in_top_tenth_by_model >= {{ var('smallest_group') }}
            as model_is_shown,
        expected.customers_in_top_tenth_by_rule = 0
        or expected.customers_in_top_tenth_by_rule >= {{ var('smallest_group') }}
            as rule_is_shown,
        expected.customers_expected_to_buy = 0
        or expected.customers_expected_to_buy >= {{ var('smallest_group') }}
            as expected_is_shown,
        expected.customers_who_bought = 0
        or expected.customers_who_bought >= {{ var('smallest_group') }} as bought_is_shown,
        expected.scored_customers,
        expected.customers_in_top_tenth_by_model,
        expected.customers_in_top_tenth_by_rule,
        expected.customers_expected_to_buy,
        expected.customers_who_bought,
        expected.customers_in_top_tenth,
        found.scored_customers as found_scored_customers,
        found.customers_in_top_tenth_by_model as found_customers_in_top_tenth_by_model,
        found.share_in_top_tenth_by_model as found_share_in_top_tenth_by_model,
        found.share_of_top_tenth_by_model as found_share_of_top_tenth_by_model,
        found.customers_in_top_tenth_by_rule as found_customers_in_top_tenth_by_rule,
        found.share_of_top_tenth_by_rule as found_share_of_top_tenth_by_rule,
        found.customers_expected_to_buy as found_customers_expected_to_buy,
        found.customers_who_bought as found_customers_who_bought,
        found.share_who_bought as found_share_who_bought
    from expected
    full outer join found
        on expected.group_order = found.group_order
),

from_the_groups as (
    select
        sum(case when scored_customers is null then 1 else 0 end) as scored_not_shown,
        sum(case when customers_in_top_tenth_by_model is null then 1 else 0 end)
            as model_not_shown,
        sum(case when customers_in_top_tenth_by_rule is null then 1 else 0 end)
            as rule_not_shown,
        sum(case when customers_expected_to_buy is null then 1 else 0 end)
            as expected_not_shown,
        sum(case when customers_who_bought is null then 1 else 0 end) as bought_not_shown,
        sum(scored_customers) as scored_customers,
        sum(customers_in_top_tenth_by_model) as customers_in_top_tenth_by_model,
        sum(customers_in_top_tenth_by_rule) as customers_in_top_tenth_by_rule,
        sum(customers_expected_to_buy) as customers_expected_to_buy,
        sum(customers_who_bought) as customers_who_bought
    from {{ ref('customer_groups_and_the_model') }}
)

select 'a customer has a score who should have none, or has none and should have one'
    as what_is_wrong
from {{ ref('dim_customer_groups') }} as grouped
left join scores
    on grouped.customer_key = scores.customer_key
-- 7 is "Gone" and 8 is "No purchase yet": no purchase in the 52 weeks before the week.
where (grouped.group_order >= 7 and scores.customer_key is not null)
    or (grouped.group_order <= 6 and scores.customer_key is null)

union all

select 'a group is missing, is there twice, has a wrong name or a wrong figure'
    as what_is_wrong
from compared
where expected_group_order is null
    or found_group_order is null
    or how_often != 1
    or customer_group is null
    or customer_group != expected_customer_group
    or (
        group_is_shown
        and (
            found_scored_customers is null
            or found_scored_customers != scored_customers
            or (
                model_is_shown
                and (
                    found_customers_in_top_tenth_by_model is null
                    or found_customers_in_top_tenth_by_model != customers_in_top_tenth_by_model
                    or (
                        scored_customers > 0
                        and (
                            found_share_in_top_tenth_by_model is null
                            or abs(
                                found_share_in_top_tenth_by_model
                                - customers_in_top_tenth_by_model / nullif(scored_customers, 0)
                            ) > 0.000000001
                        )
                    )
                    or found_share_of_top_tenth_by_model is null
                    or abs(
                        found_share_of_top_tenth_by_model
                        - customers_in_top_tenth_by_model / nullif(customers_in_top_tenth, 0)
                    ) > 0.000000001
                )
            )
            or (
                rule_is_shown
                and (
                    found_customers_in_top_tenth_by_rule is null
                    or found_customers_in_top_tenth_by_rule != customers_in_top_tenth_by_rule
                    or found_share_of_top_tenth_by_rule is null
                    or abs(
                        found_share_of_top_tenth_by_rule
                        - customers_in_top_tenth_by_rule / nullif(customers_in_top_tenth, 0)
                    ) > 0.000000001
                )
            )
            or (
                expected_is_shown
                and (
                    found_customers_expected_to_buy is null
                    or found_customers_expected_to_buy != customers_expected_to_buy
                )
            )
            or (
                bought_is_shown
                and (
                    found_customers_who_bought is null
                    or found_customers_who_bought != customers_who_bought
                    or (
                        scored_customers > 0
                        and (
                            found_share_who_bought is null
                            or abs(
                                found_share_who_bought
                                - customers_who_bought / nullif(scored_customers, 0)
                            ) > 0.000000001
                        )
                    )
                )
            )
        )
    )

union all

select 'a figure about 1 to 9 customers is shown' as what_is_wrong
from compared
where (
    not group_is_shown
    and (
        found_scored_customers is not null
        or found_customers_in_top_tenth_by_model is not null
        or found_share_in_top_tenth_by_model is not null
        or found_share_of_top_tenth_by_model is not null
        or found_customers_in_top_tenth_by_rule is not null
        or found_share_of_top_tenth_by_rule is not null
        or found_customers_expected_to_buy is not null
        or found_customers_who_bought is not null
        or found_share_who_bought is not null
    )
)
or (
    not model_is_shown
    and (
        found_customers_in_top_tenth_by_model is not null
        or found_share_in_top_tenth_by_model is not null
        or found_share_of_top_tenth_by_model is not null
    )
)
or (
    not rule_is_shown
    and (
        found_customers_in_top_tenth_by_rule is not null
        or found_share_of_top_tenth_by_rule is not null
    )
)
or (not expected_is_shown and found_customers_expected_to_buy is not null)
or (
    not bought_is_shown
    and (found_customers_who_bought is not null or found_share_who_bought is not null)
)

union all

select 'the groups together are not what the replay counted for the week' as what_is_wrong
from from_the_groups
cross join the_week
where (
    from_the_groups.scored_not_shown = 0
    and from_the_groups.scored_customers != the_week.scored_customers
)
or (
    from_the_groups.model_not_shown = 0
    and from_the_groups.customers_in_top_tenth_by_model != the_week.customers_in_top_tenth
)
or (
    from_the_groups.rule_not_shown = 0
    and from_the_groups.customers_in_top_tenth_by_rule != the_week.customers_in_top_tenth
)
or (
    from_the_groups.bought_not_shown = 0
    and from_the_groups.customers_who_bought != the_week.scored_customers_who_bought
)
-- Each of the eight groups is rounded to a whole customer, so together they can be up to
-- four customers away from the figure of the week, which is rounded once.
or (
    from_the_groups.expected_not_shown = 0
    and abs(
        from_the_groups.customers_expected_to_buy - the_week.scored_customers_expected_to_buy
    ) > 4
)
