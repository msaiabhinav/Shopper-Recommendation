-- Stage 3, step 3.2: the customers of the voucher test tenth by tenth, for each of the
-- three orders.
--
-- The voucher test is not H&M's data. The online shop Lazada published it with the research
-- paper DESCN (KDD 2022). docs/data_card.md has the source.
--
-- An order puts the customers of each quarter of the test in ten tenths: the first tenth
-- holds the customers with the highest scores (models/intermediate/
-- int_voucher_rule_places.sql). The rule of the step says yes to the first
-- voucher_rule_tenths_with_a_yes tenths. This table shows every tenth by itself, so that a
-- reader can see what another line between yes and no would have meant: the design leaves
-- that line to the owner.
--
-- One row per order and tenth, 30 in all. The columns are those of the table voucher_rule,
-- without the ranges: the page of the step works a range out from the counts where it
-- shows one.
--
-- The rule on small groups (docs/decisions.md): a row says nothing if one of its six counts
-- is 1 to 9 customers.
with places as (
    select
        rule_order,
        tenth,
        got_voucher,
        responded
    from {{ ref('int_voucher_rule_places') }}
),

counted as (
    select
        rule_order,
        tenth,
        sum(got_voucher) as with_voucher,
        sum(got_voucher * responded) as with_voucher_responded,
        sum(1 - got_voucher) as without_voucher,
        sum((1 - got_voucher) * responded) as without_voucher_responded
    from places
    group by rule_order, tenth
),

all_rules as (
    {{ all_voucher_rules() }}
),

all_tenths as (
    {{ whole_numbers(1, 10, 'tenth') }}
),

-- Every order has all ten tenths, also a tenth that no customer stands in.
all_rows as (
    select
        all_rules.rule_order,
        all_tenths.tenth,
        coalesce(counted.with_voucher, 0) as with_voucher,
        coalesce(counted.with_voucher_responded, 0) as with_voucher_responded,
        coalesce(counted.without_voucher, 0) as without_voucher,
        coalesce(counted.without_voucher_responded, 0) as without_voucher_responded
    from all_rules
    cross join all_tenths
    left join counted
        on
            all_rules.rule_order = counted.rule_order
            and all_tenths.tenth = counted.tenth
),

with_the_rule as (
    select
        *,
        {{ voucher_counts_may_be_said(
            'with_voucher', 'with_voucher_responded',
            'without_voucher', 'without_voucher_responded'
        ) }} as is_shown
    from all_rows
)

select
    rule_order,
    {{ voucher_rule_name('rule_order') }} as rule_name,
    tenth,
    case when is_shown then with_voucher + without_voucher end as customers,
    case when is_shown then with_voucher end as customers_with_voucher,
    case when is_shown then with_voucher_responded end as customers_with_voucher_who_responded,
    case when is_shown then without_voucher end as customers_without_voucher,
    case when is_shown then without_voucher_responded end
        as customers_without_voucher_who_responded,
    case when is_shown then with_voucher_responded / nullif(with_voucher, 0) end
        as share_with_voucher,
    case when is_shown then without_voucher_responded / nullif(without_voucher, 0) end
        as share_without_voucher,
    case
        when is_shown
            then
                with_voucher_responded / nullif(with_voucher, 0)
                - without_voucher_responded / nullif(without_voucher, 0)
    end as difference
from with_the_rule
