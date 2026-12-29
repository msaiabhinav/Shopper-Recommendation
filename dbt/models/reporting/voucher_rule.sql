-- Stage 3, step 3.2: what the voucher did among the customers with a yes and among the
-- customers with a no, for each of the three orders.
--
-- The voucher test is not H&M's data. The online shop Lazada published it with the research
-- paper DESCN (KDD 2022). docs/data_card.md has the source. The project only reads those
-- published results, and nothing is sent to anybody.
--
-- A rule puts the customers of each quarter of the test in an order and says yes, "give a
-- discount", to the upper half: the first voucher_rule_tenths_with_a_yes tenths. The others
-- get a no, "no discount needed". In this shop the discount is a voucher. Whether a
-- customer really got a voucher was decided by chance, long before, and has nothing to do
-- with the answer. So among the customers with a yes, some got a voucher and some did not,
-- and the difference between their shares who responded is what a voucher did for the
-- customers that the rule picks. The same holds for the customers with a no.
--
-- One row per order and answer, six in all (macros/voucher_rule.sql has the names).
--
--   customers                                  the customers with this answer
--   customers_with_voucher, customers_without_voucher
--                                              how many of them got a voucher, and did not
--   ..._who_responded                          how many of each responded
--   share_with_voucher, share_without_voucher  the share of each who responded, with the
--                                              range of step 3.1 (the Wilson score interval)
--   difference                                 the first share minus the second: what a
--                                              voucher did for the customers with this answer
--   difference_lowest, difference_highest      its range (Newcombe's, as in step 3.1)
--
-- The rule on small groups (docs/decisions.md): a row says nothing if one of its six counts
-- is 1 to 9 customers: the customers with a voucher and without, those of each who
-- responded, and those of each who did not.
with places as (
    select
        rule_order,
        {{ voucher_answer_order('tenth') }} as answer_order,
        got_voucher,
        responded
    from {{ ref('int_voucher_rule_places') }}
),

counted as (
    select
        rule_order,
        answer_order,
        sum(got_voucher) as with_voucher,
        sum(got_voucher * responded) as with_voucher_responded,
        sum(1 - got_voucher) as without_voucher,
        sum((1 - got_voucher) * responded) as without_voucher_responded
    from places
    group by rule_order, answer_order
),

all_rules as (
    {{ all_voucher_rules() }}
),

all_answers as (
    {{ whole_numbers(1, 2, 'answer_order') }}
),

-- Every order has both answers, also an answer that no customer has.
all_rows as (
    select
        all_rules.rule_order,
        all_answers.answer_order,
        coalesce(counted.with_voucher, 0) as with_voucher,
        coalesce(counted.with_voucher_responded, 0) as with_voucher_responded,
        coalesce(counted.without_voucher, 0) as without_voucher,
        coalesce(counted.without_voucher_responded, 0) as without_voucher_responded
    from all_rules
    cross join all_answers
    left join counted
        on
            all_rules.rule_order = counted.rule_order
            and all_answers.answer_order = counted.answer_order
),

with_the_ranges as (
    select
        *,
        {{ voucher_counts_may_be_said(
            'with_voucher', 'with_voucher_responded',
            'without_voucher', 'without_voucher_responded'
        ) }} as is_shown,
        with_voucher_responded / nullif(with_voucher, 0) as share_with,
        {{ wilson_lowest('with_voucher_responded', 'with_voucher') }} as lowest_with,
        {{ wilson_highest('with_voucher_responded', 'with_voucher') }} as highest_with,
        without_voucher_responded / nullif(without_voucher, 0) as share_without,
        {{ wilson_lowest('without_voucher_responded', 'without_voucher') }} as lowest_without,
        {{ wilson_highest('without_voucher_responded', 'without_voucher') }} as highest_without
    from all_rows
)

select
    rule_order,
    {{ voucher_rule_name('rule_order') }} as rule_name,
    answer_order,
    {{ voucher_answer('answer_order') }} as answer,
    case when is_shown then with_voucher + without_voucher end as customers,
    case when is_shown then with_voucher end as customers_with_voucher,
    case when is_shown then with_voucher_responded end as customers_with_voucher_who_responded,
    case when is_shown then without_voucher end as customers_without_voucher,
    case when is_shown then without_voucher_responded end
        as customers_without_voucher_who_responded,
    case when is_shown then share_with end as share_with_voucher,
    case when is_shown then lowest_with end as share_with_voucher_lowest,
    case when is_shown then highest_with end as share_with_voucher_highest,
    case when is_shown then share_without end as share_without_voucher,
    case when is_shown then lowest_without end as share_without_voucher_lowest,
    case when is_shown then highest_without end as share_without_voucher_highest,
    case when is_shown then share_with - share_without end as difference,
    case
        when is_shown
            then share_with - share_without - sqrt(
                power(share_with - lowest_with, 2) + power(highest_without - share_without, 2)
            )
    end as difference_lowest,
    case
        when is_shown
            then share_with - share_without + sqrt(
                power(highest_with - share_with, 2) + power(share_without - lowest_without, 2)
            )
    end as difference_highest
from with_the_ranges
