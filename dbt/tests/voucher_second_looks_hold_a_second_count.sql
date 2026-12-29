-- Two tables of step 3.2 take a second look at what step 3.1 left open about the voucher
-- test, which is not H&M's data: voucher_same_facts counts the customers who are written
-- alike in all 83 facts, and voucher_effect_within_facts works the effect of the voucher
-- out among customers who are alike in three facts. This check counts both a second time,
-- by another route. It returns a row for each table where something cannot be right:
--
--   voucher_same_facts: a count is not the count of the check where it may be said, or it
--   is said although it gives away a count of 1 to 9 customers. The check counts customers
--   by the number that dim_voucher_customers keeps for each of them, where the table
--   groups the customers by their code
--   voucher_effect_within_facts: the cells, the customers or the difference are not what a
--   second count gives, the range does not hold its difference, or a figure stands there
--   although no cell can be compared
--   a table does not have exactly one row
{% set facts = [] %}
{% for number in var('voucher_facts_held_fixed') %}
    {% do facts.append('f' ~ number) %}
{% endfor %}

with customers as (
    select * from {{ ref('dim_voucher_customers') }}
),

with_their_sets as (
    select
        facts_code,
        customers_with_these_facts,
        min(got_voucher) over (partition by facts_code) as lowest_flag,
        max(got_voucher) over (partition by facts_code) as highest_flag
    from customers
),

recounted as (
    select
        count(*) as customers,
        count(distinct facts_code) as sets_of_facts,
        count(distinct case when customers_with_these_facts >= 2 then facts_code end)
            as shared_sets,
        coalesce(sum(case when customers_with_these_facts >= 2 then 1 else 0 end), 0)
            as sharing,
        coalesce(
            sum(
                case
                    when customers_with_these_facts >= 2 and lowest_flag != highest_flag then 1
                    else 0
                end
            ),
            0
        ) as in_both_groups,
        coalesce(sum(case when customers_with_these_facts >= 10 then 1 else 0 end), 0)
            as in_large_sets
    from with_their_sets
),

allowed as (
    select
        *,
        {{ may_be_said('customers') }} as all_may_be_said,
        {{ may_be_said('customers') }}
        and {{ may_be_said('sharing') }}
        and {{ may_be_said('customers - sharing') }} as sharing_may_be_said
    from recounted
),

same_facts as (
    select * from {{ ref('voucher_same_facts') }}
),

cells as (
    select
        {{ facts | join(', ') }},
        sum(got_voucher) as with_voucher,
        sum(got_voucher * responded) as with_voucher_responded,
        sum(1 - got_voucher) as without_voucher,
        sum((1 - got_voucher) * responded) as without_voucher_responded
    from {{ ref('stg_voucher_random') }}
    group by {{ facts | join(', ') }}
),

cells_again as (
    select
        count(*) as cells,
        coalesce(
            sum(case when with_voucher > 0 and without_voucher > 0 then 1 else 0 end), 0
        ) as cells_compared,
        coalesce(sum(with_voucher + without_voucher), 0) as customers,
        coalesce(
            sum(
                case
                    when with_voucher > 0 and without_voucher > 0 then 0
                    else with_voucher + without_voucher
                end
            ),
            0
        ) as customers_left_out,
        sum(
            case
                when with_voucher > 0 and without_voucher > 0
                    then
                        (with_voucher + without_voucher) * (
                            with_voucher_responded / nullif(with_voucher, 0)
                            - without_voucher_responded / nullif(without_voucher, 0)
                        )
            end
        ) / nullif(
            sum(
                case
                    when with_voucher > 0 and without_voucher > 0
                        then with_voucher + without_voucher
                end
            ),
            0
        ) as difference
    from cells
),

within_facts as (
    select * from {{ ref('voucher_effect_within_facts') }}
)

select 'voucher_same_facts' as result_table
from same_facts
cross join allowed
where
    same_facts.customers is distinct from (
        case when allowed.all_may_be_said then allowed.customers end
    )
    or same_facts.sets_of_facts is distinct from (
        case when allowed.sharing_may_be_said then allowed.sets_of_facts end
    )
    or same_facts.sets_of_facts_shared is distinct from (
        case when allowed.sharing_may_be_said then allowed.shared_sets end
    )
    or same_facts.customers_sharing_their_facts is distinct from (
        case when allowed.sharing_may_be_said then allowed.sharing end
    )
    or {{ figure_differs(
        'same_facts.share_of_customers_sharing_their_facts',
        'case when allowed.sharing_may_be_said
            then allowed.sharing / nullif(allowed.customers, 0) end'
    ) }}
    or same_facts.customers_in_sets_with_both_groups is distinct from (
        case
            when
                allowed.sharing_may_be_said
                and {{ may_be_said('allowed.in_both_groups') }}
                and {{ may_be_said('allowed.sharing - allowed.in_both_groups') }}
                then allowed.in_both_groups
        end
    )
    or same_facts.customers_in_sets_of_ten_or_more is distinct from (
        case
            when
                allowed.sharing_may_be_said
                and {{ may_be_said('allowed.in_large_sets') }}
                and {{ may_be_said('allowed.sharing - allowed.in_large_sets') }}
                then allowed.in_large_sets
        end
    )

union all

select 'voucher_effect_within_facts' as result_table
from within_facts
cross join cells_again
where
    within_facts.facts_held_fixed != {{ facts | length }}
    or within_facts.cells is distinct from cells_again.cells
    or within_facts.cells_compared is distinct from cells_again.cells_compared
    or within_facts.customers is distinct from (
        case when {{ may_be_said('cells_again.customers') }} then cells_again.customers end
    )
    or within_facts.customers_left_out is distinct from (
        case
            when
                {{ may_be_said('cells_again.customers') }}
                and {{ may_be_said('cells_again.customers_left_out') }}
                then cells_again.customers_left_out
        end
    )
    or (within_facts.difference is null) != (cells_again.difference is null)
    -- The table rounds to eight places, so the two may differ by a little more than a hair.
    or abs(within_facts.difference - cells_again.difference) > 0.0000001
    or (within_facts.difference_lowest is null) != (within_facts.difference is null)
    or (within_facts.difference_highest is null) != (within_facts.difference is null)
    or within_facts.difference_lowest > within_facts.difference
    or within_facts.difference_highest < within_facts.difference

union all

select 'voucher_same_facts' as result_table
from (select count(*) as times from same_facts) as counted
where counted.times != 1

union all

select 'voucher_effect_within_facts' as result_table
from (select count(*) as times from within_facts) as counted
where counted.times != 1
