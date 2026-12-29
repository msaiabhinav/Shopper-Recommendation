-- The tables of the yes or no rule on the voucher test hold shares, ranges and differences
-- next to their counts (step 3.2). The voucher test is not H&M's data. This check works
-- every such figure out a second time from the counts of the tables, and the figures of
-- voucher_rule_check from the two rows that voucher_rule has for each order. It returns a
-- row for every row of a table where something cannot be right:
--
--   a share is not its count of customers who responded, divided by its customers
--   an end of a range is not where the rule of the range puts it, or a range does not hold
--   its figure
--   a difference is not the one share minus the other
--   a figure of the check is not what the two rows of voucher_rule give: the two shares
--   with a yes and what is made of them, the difference of the two differences and its
--   range, the vouchers saved and the three shares who respond
--   voucher_rule_check does not have each order exactly once
with answers as (
    select * from {{ ref('voucher_rule') }}
),

answers_again as (
    select
        *,
        customers_with_voucher_who_responded / nullif(customers_with_voucher, 0) as share_with,
        {{ wilson_lowest('customers_with_voucher_who_responded', 'customers_with_voucher') }}
            as lowest_with,
        {{ wilson_highest('customers_with_voucher_who_responded', 'customers_with_voucher') }}
            as highest_with,
        customers_without_voucher_who_responded / nullif(customers_without_voucher, 0)
            as share_without,
        {{ wilson_lowest(
            'customers_without_voucher_who_responded', 'customers_without_voucher'
        ) }} as lowest_without,
        {{ wilson_highest(
            'customers_without_voucher_who_responded', 'customers_without_voucher'
        ) }} as highest_without
    from answers
),

tenths_again as (
    select
        *,
        customers_with_voucher_who_responded / nullif(customers_with_voucher, 0) as share_with,
        customers_without_voucher_who_responded / nullif(customers_without_voucher, 0)
            as share_without
    from {{ ref('voucher_rule_by_tenth') }}
),

paired as (
    select
        with_a_yes.rule_order,
        with_a_yes.customers + with_a_no.customers as customers,
        with_a_yes.customers_with_voucher + with_a_no.customers_with_voucher as with_voucher,
        with_a_yes.customers_without_voucher + with_a_no.customers_without_voucher
            as without_voucher,
        with_a_yes.customers_with_voucher
        / nullif(with_a_yes.customers_with_voucher + with_a_no.customers_with_voucher, 0)
            as yes_among_with,
        with_a_yes.customers_without_voucher
        / nullif(with_a_yes.customers_without_voucher + with_a_no.customers_without_voucher, 0)
            as yes_among_without,
        with_a_yes.difference as yes_difference,
        with_a_no.difference as no_difference,
        with_a_yes.difference - with_a_no.difference as difference_of_differences,
        sqrt(
            power(with_a_yes.difference - with_a_yes.difference_lowest, 2)
            + power(with_a_no.difference_highest - with_a_no.difference, 2)
        ) as reach_down,
        sqrt(
            power(with_a_yes.difference_highest - with_a_yes.difference, 2)
            + power(with_a_no.difference - with_a_no.difference_lowest, 2)
        ) as reach_up,
        with_a_no.customers / nullif(with_a_yes.customers + with_a_no.customers, 0)
            as vouchers_saved,
        with_a_yes.customers * with_a_yes.share_with_voucher as yes_responses_with,
        with_a_yes.customers * with_a_yes.share_without_voucher as yes_responses_without,
        with_a_no.customers * with_a_no.share_with_voucher as no_responses_with,
        with_a_no.customers * with_a_no.share_without_voucher as no_responses_without
    from answers as with_a_yes
    inner join answers as with_a_no
        on with_a_yes.rule_order = with_a_no.rule_order
    where with_a_yes.answer_order = 1 and with_a_no.answer_order = 2
),

check_again as (
    select
        *,
        (yes_among_with - yes_among_without) / nullif(
            sqrt(
                (
                    yes_among_with * (1 - yes_among_with)
                    + yes_among_without * (1 - yes_among_without)
                ) / 2
            ),
            0
        ) as standardised_difference,
        (yes_among_with - yes_among_without) / nullif(
            sqrt(
                yes_among_with * (1 - yes_among_with) / nullif(with_voucher, 0)
                + yes_among_without * (1 - yes_among_without) / nullif(without_voucher, 0)
            ),
            0
        ) as difference_in_standard_errors
    from paired
),

times_in_the_check as (
    select
        all_rules.rule_order,
        count(found.rule_order) as times
    from ({{ all_voucher_rules() }}) as all_rules
    left join {{ ref('voucher_rule_check') }} as found
        on all_rules.rule_order = found.rule_order
    group by all_rules.rule_order
)

select
    rule_order,
    'voucher_rule' as result_table,
    answer_order as place
from answers_again
where
    {{ figure_differs('share_with_voucher', 'share_with') }}
    or {{ figure_differs('share_with_voucher_lowest', 'lowest_with') }}
    or {{ figure_differs('share_with_voucher_highest', 'highest_with') }}
    or {{ figure_differs('share_without_voucher', 'share_without') }}
    or {{ figure_differs('share_without_voucher_lowest', 'lowest_without') }}
    or {{ figure_differs('share_without_voucher_highest', 'highest_without') }}
    or {{ figure_differs('difference', 'share_with - share_without') }}
    or {{ figure_differs(
        'difference_lowest',
        'share_with - share_without - sqrt(power(share_with - lowest_with, 2)
            + power(highest_without - share_without, 2))'
    ) }}
    or {{ figure_differs(
        'difference_highest',
        'share_with - share_without + sqrt(power(highest_with - share_with, 2)
            + power(share_without - lowest_without, 2))'
    ) }}
    or difference_lowest > difference
    or difference_highest < difference
    or customers != customers_with_voucher + customers_without_voucher

union all

select
    rule_order,
    'voucher_rule_by_tenth' as result_table,
    tenth as place
from tenths_again
where
    {{ figure_differs('share_with_voucher', 'share_with') }}
    or {{ figure_differs('share_without_voucher', 'share_without') }}
    or {{ figure_differs('difference', 'share_with - share_without') }}
    or customers != customers_with_voucher + customers_without_voucher

union all

select
    check_again.rule_order,
    'voucher_rule_check' as result_table,
    0 as place
from check_again
inner join {{ ref('voucher_rule_check') }} as found
    on check_again.rule_order = found.rule_order
where
    found.customers is distinct from check_again.customers
    or found.customers_with_voucher is distinct from check_again.with_voucher
    or found.customers_without_voucher is distinct from check_again.without_voucher
    or {{ figure_differs('found.share_with_a_yes_with_voucher', 'check_again.yes_among_with') }}
    or {{ figure_differs(
        'found.share_with_a_yes_without_voucher', 'check_again.yes_among_without'
    ) }}
    or {{ figure_differs(
        'found.standardised_difference', 'check_again.standardised_difference'
    ) }}
    or {{ figure_differs(
        'found.difference_in_standard_errors', 'check_again.difference_in_standard_errors'
    ) }}
    or {{ figure_differs('found.difference_with_a_yes', 'check_again.yes_difference') }}
    or {{ figure_differs('found.difference_with_a_no', 'check_again.no_difference') }}
    or {{ figure_differs(
        'found.difference_of_differences', 'check_again.difference_of_differences'
    ) }}
    or {{ figure_differs(
        'found.difference_of_differences_lowest',
        'check_again.difference_of_differences - check_again.reach_down'
    ) }}
    or {{ figure_differs(
        'found.difference_of_differences_highest',
        'check_again.difference_of_differences + check_again.reach_up'
    ) }}
    or {{ figure_differs('found.share_of_vouchers_saved', 'check_again.vouchers_saved') }}
    or {{ figure_differs(
        'found.share_responding_with_vouchers_for_all',
        '(check_again.yes_responses_with + check_again.no_responses_with)
            / nullif(check_again.customers, 0)'
    ) }}
    or {{ figure_differs(
        'found.share_responding_with_the_rule',
        '(check_again.yes_responses_with + check_again.no_responses_without)
            / nullif(check_again.customers, 0)'
    ) }}
    or {{ figure_differs(
        'found.share_responding_with_no_vouchers',
        '(check_again.yes_responses_without + check_again.no_responses_without)
            / nullif(check_again.customers, 0)'
    ) }}
    or {{ figure_differs(
        'found.share_of_responses_kept',
        '(check_again.yes_responses_with + check_again.no_responses_without)
            / nullif(check_again.yes_responses_with + check_again.no_responses_with, 0)'
    ) }}

union all

select
    rule_order,
    'voucher_rule_check' as result_table,
    times as place
from times_in_the_check
where times != 1
