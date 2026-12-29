-- Stage 3, step 3.2: the figures behind the check of the yes or no rule, and what the rule
-- saves and keeps, for each of the three orders.
--
-- The voucher test is not H&M's data. The online shop Lazada published it with the research
-- paper DESCN (KDD 2022). docs/data_card.md has the source. Nothing is sent to anybody.
--
-- One row per order, three in all. Every figure is worked out from the two rows that the
-- table voucher_rule has for the order: the customers with a yes and those with a no.
--
-- Step one of the check: does the answer hang together with who got a voucher? Chance
-- decided who got a voucher, and the answer comes from facts about the customer alone. So
-- the share with a yes should be the same among the customers with a voucher and among
-- those without, apart from chance.
--
--   share_with_a_yes_with_voucher, share_with_a_yes_without_voucher
--                                    the two shares
--   standardised_difference          their difference, divided by the square root of the
--                                    mean of the two variances p * (1 - p): the measure of
--                                    step 3.1, here for the answer in place of a fact
--   difference_in_standard_errors    their difference, divided by its standard error
--
-- Step two of the check: does a voucher do more for the customers with a yes?
--
--   difference_with_a_yes, difference_with_a_no
--                                    what a voucher did in each group (voucher_rule)
--   difference_of_differences        the first minus the second
--   ..._lowest, ..._highest          its range: the two ranges of voucher_rule put together
--                                    by squaring and adding, the way Newcombe's range puts
--                                    two ranges of shares together
--
-- What the rule saves and keeps. Three ways to hand out vouchers are set next to each
-- other, each as the share of all customers who would respond:
--
--   share_responding_with_vouchers_for_all   everybody gets one: the customers with a yes
--                                            and with a no respond as those of them did who
--                                            got a voucher
--   share_responding_with_the_rule           only the customers with a yes get one: the
--                                            customers with a no respond as those of them
--                                            did who got none
--   share_responding_with_no_vouchers        nobody gets one
--   share_of_vouchers_saved                  the customers with a no, as a share of all
--   share_of_responses_kept                  the second of the three shares, divided by the
--                                            first
--
-- A figure is left empty where a figure it needs is empty in voucher_rule: because of the
-- rule on small groups, or because no customer has one of the two answers.
with answers as (
    select * from {{ ref('voucher_rule') }}
),

paired as (
    select
        with_a_yes.rule_order,
        with_a_yes.rule_name,
        with_a_yes.customers as yes_customers,
        with_a_yes.customers_with_voucher as yes_with_voucher,
        with_a_yes.customers_without_voucher as yes_without_voucher,
        with_a_yes.share_with_voucher as yes_share_with,
        with_a_yes.share_without_voucher as yes_share_without,
        with_a_yes.difference as yes_difference,
        with_a_yes.difference_lowest as yes_lowest,
        with_a_yes.difference_highest as yes_highest,
        with_a_no.customers as no_customers,
        with_a_no.customers_with_voucher as no_with_voucher,
        with_a_no.customers_without_voucher as no_without_voucher,
        with_a_no.share_with_voucher as no_share_with,
        with_a_no.share_without_voucher as no_share_without,
        with_a_no.difference as no_difference,
        with_a_no.difference_lowest as no_lowest,
        with_a_no.difference_highest as no_highest
    from answers as with_a_yes
    inner join answers as with_a_no
        on with_a_yes.rule_order = with_a_no.rule_order
    where with_a_yes.answer_order = 1 and with_a_no.answer_order = 2
),

shares as (
    select
        *,
        yes_customers + no_customers as customers,
        yes_with_voucher / nullif(yes_with_voucher + no_with_voucher, 0) as yes_among_with,
        yes_without_voucher / nullif(yes_without_voucher + no_without_voucher, 0)
            as yes_among_without
    from paired
)

select
    rule_order,
    rule_name,
    customers,
    yes_with_voucher + no_with_voucher as customers_with_voucher,
    yes_without_voucher + no_without_voucher as customers_without_voucher,
    yes_among_with as share_with_a_yes_with_voucher,
    yes_among_without as share_with_a_yes_without_voucher,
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
            yes_among_with * (1 - yes_among_with)
            / nullif(yes_with_voucher + no_with_voucher, 0)
            + yes_among_without * (1 - yes_among_without)
            / nullif(yes_without_voucher + no_without_voucher, 0)
        ),
        0
    ) as difference_in_standard_errors,
    yes_difference as difference_with_a_yes,
    no_difference as difference_with_a_no,
    yes_difference - no_difference as difference_of_differences,
    yes_difference - no_difference - sqrt(
        power(yes_difference - yes_lowest, 2) + power(no_highest - no_difference, 2)
    ) as difference_of_differences_lowest,
    yes_difference - no_difference + sqrt(
        power(yes_highest - yes_difference, 2) + power(no_difference - no_lowest, 2)
    ) as difference_of_differences_highest,
    no_customers / nullif(customers, 0) as share_of_vouchers_saved,
    (yes_customers * yes_share_with + no_customers * no_share_with) / nullif(customers, 0)
        as share_responding_with_vouchers_for_all,
    (yes_customers * yes_share_with + no_customers * no_share_without) / nullif(customers, 0)
        as share_responding_with_the_rule,
    (yes_customers * yes_share_without + no_customers * no_share_without)
    / nullif(customers, 0) as share_responding_with_no_vouchers,
    (yes_customers * yes_share_with + no_customers * no_share_without)
    / nullif(yes_customers * yes_share_with + no_customers * no_share_with, 0)
        as share_of_responses_kept
from shares
