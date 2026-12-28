-- discount_balance says for each of the 83 facts of the voucher test how far the customers
-- with a voucher and those without differ in it. This check works both figures out a
-- second time, in another way: the table lays the facts below each other and groups them,
-- and this check reads the random part once, with all facts side by side. It returns a row
-- for every fact where the two do not agree:
--
--   a figure differs by more than its rounding allows. Averages of decimal numbers can
--   differ in their last digits between two ways of adding, so each figure may be off by
--   two of its last shown digit.
--   a figure is empty in the table and not here, or the other way round
--   a figure is shown although one of the two groups has 1 to 9 customers
--
-- Here the spread of a fact comes from the standard deviation, which is the square root of
-- the variance that the table uses. And whether the values of a fact spread at all is read
-- from the lowest and the highest value in each group, where the table counts the
-- different values.
with side_by_side as (
    select
        count(case when got_voucher = 1 then 1 end) as customers_with_voucher,
        count(case when got_voucher = 0 then 1 end) as customers_without_voucher,
        {% for number in range(var('voucher_test_facts')) -%}
        avg(case when got_voucher = 1 then f{{ number }} end) as average_with_{{ number }},
        avg(case when got_voucher = 0 then f{{ number }} end) as average_without_{{ number }},
        stddev_samp(case when got_voucher = 1 then f{{ number }} end)
            as deviation_with_{{ number }},
        stddev_samp(case when got_voucher = 0 then f{{ number }} end)
            as deviation_without_{{ number }},
        coalesce(
            min(case when got_voucher = 1 then f{{ number }} end)
            < max(case when got_voucher = 1 then f{{ number }} end),
            false
        )
        or coalesce(
            min(case when got_voucher = 0 then f{{ number }} end)
            < max(case when got_voucher = 0 then f{{ number }} end),
            false
        ) as spreads_{{ number }}{{ "," if not loop.last else "" }}
        {% endfor -%}
    from {{ ref('stg_voucher_random') }}
),

all_facts as (
    {% for number in range(var('voucher_test_facts')) -%}
    select {{ number + 1 }} as fact_order
    {{ "union all" if not loop.last else "" }}
    {% endfor -%}
),

-- The one row with all facts side by side becomes one row per fact again.
by_fact as (
    select
        all_facts.fact_order,
        side_by_side.customers_with_voucher,
        side_by_side.customers_without_voucher,
        case all_facts.fact_order
            {% for number in range(var('voucher_test_facts')) -%}
            when {{ number + 1 }}
                then side_by_side.average_with_{{ number }}
                    - side_by_side.average_without_{{ number }}
            {% endfor -%}
        end as difference_of_the_averages,
        case all_facts.fact_order
            {% for number in range(var('voucher_test_facts')) -%}
            when {{ number + 1 }} then side_by_side.deviation_with_{{ number }}
            {% endfor -%}
        end as deviation_with_voucher,
        case all_facts.fact_order
            {% for number in range(var('voucher_test_facts')) -%}
            when {{ number + 1 }} then side_by_side.deviation_without_{{ number }}
            {% endfor -%}
        end as deviation_without_voucher,
        case all_facts.fact_order
            {% for number in range(var('voucher_test_facts')) -%}
            when {{ number + 1 }} then side_by_side.spreads_{{ number }}
            {% endfor -%}
        end as the_values_spread
    from all_facts
    cross join side_by_side
),

second_count as (
    select
        fact_order,
        (customers_with_voucher = 0 or customers_with_voucher >= {{ var('smallest_group') }})
        and (
            customers_without_voucher = 0
            or customers_without_voucher >= {{ var('smallest_group') }}
        ) as may_be_shown,
        case
            when the_values_spread
                then difference_of_the_averages / nullif(
                    sqrt(
                        (power(deviation_with_voucher, 2) + power(deviation_without_voucher, 2))
                        / 2
                    ),
                    0
                )
        end as standardised_difference,
        case
            when the_values_spread
                then difference_of_the_averages / nullif(
                    sqrt(
                        power(deviation_with_voucher, 2) / nullif(customers_with_voucher, 0)
                        + power(deviation_without_voucher, 2)
                        / nullif(customers_without_voucher, 0)
                    ),
                    0
                )
        end as difference_in_standard_errors
    from by_fact
)

select second_count.fact_order
from second_count
inner join {{ ref('discount_balance') }} as balance
    on second_count.fact_order = balance.fact_order
where
    (
        second_count.may_be_shown
        and (
            (second_count.standardised_difference is null)
            != (balance.standardised_difference is null)
            or (second_count.difference_in_standard_errors is null)
            != (balance.difference_in_standard_errors is null)
            or abs(second_count.standardised_difference - balance.standardised_difference)
            > 0.000002
            or abs(
                second_count.difference_in_standard_errors
                - balance.difference_in_standard_errors
            ) > 0.0002
        )
    )
    or (
        not second_count.may_be_shown
        and (
            balance.different_values is not null
            or balance.standardised_difference is not null
            or balance.difference_in_standard_errors is not null
        )
    )
