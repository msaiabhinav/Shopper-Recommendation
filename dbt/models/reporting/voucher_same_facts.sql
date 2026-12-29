-- Stage 3, step 3.2: how many customers of the voucher test are written alike in all 83
-- facts.
--
-- The voucher test is not H&M's data. The online shop Lazada published it with the research
-- paper DESCN (KDD 2022). docs/data_card.md has the source.
--
-- Step 3.1 left a question open. Its ranges take every row of the file as a customer of
-- their own, and the authors do not say whether one customer of the shop can stand in
-- several rows. If one does, the ranges are too narrow. The files cannot settle that, but
-- one count says something about it: the rows that are alike in every fact. This table
-- holds that count. It decides nothing.
--
-- One row, about the random part of the test.
--
--   customers                           the rows of the random part
--   sets_of_facts                       how many different sets of 83 facts they hold
--   sets_of_facts_shared                how many of those sets stand in two or more rows
--   customers_sharing_their_facts       the rows of those shared sets
--   share_of_customers_sharing_their_facts
--                                       the same as a share of all rows
--   customers_in_sets_with_both_groups  of the rows of the shared sets, those whose set
--                                       holds both a customer with a voucher and one
--                                       without. If the rows of a set were one customer
--                                       with one draw, no set would hold both groups.
--   customers_in_sets_of_ten_or_more    of the rows of the shared sets, those whose set has
--                                       ten rows or more
--
-- The rule on small groups (docs/decisions.md): no figure may give away a count of 1 to 9
-- customers, also not as the difference of two figures. So everything about the shared
-- sets is left empty if 1 to 9 customers share their facts, or if all but 1 to 9 do. Each
-- of the last two columns is left empty if it, or what it leaves of the customers who
-- share their facts, is 1 to 9 customers.
with customers as (
    select
        facts_code,
        got_voucher
    from {{ ref('dim_voucher_customers') }}
),

sets_of_facts as (
    select
        facts_code,
        count(*) as customers,
        sum(got_voucher) as with_voucher
    from customers
    group by facts_code
),

counted as (
    select
        coalesce(sum(customers), 0) as customers,
        count(*) as sets_of_facts,
        coalesce(sum(case when customers >= 2 then 1 else 0 end), 0) as shared_sets,
        coalesce(sum(case when customers >= 2 then customers else 0 end), 0) as sharing,
        coalesce(
            sum(
                case
                    when customers >= 2 and with_voucher > 0 and with_voucher < customers
                        then customers
                    else 0
                end
            ),
            0
        ) as in_both_groups,
        -- Ten is part of what the column means. It is not the setting of the rule on small
        -- groups, though that is ten as well.
        coalesce(sum(case when customers >= 10 then customers else 0 end), 0) as in_large_sets
    from sets_of_facts
),

with_the_rule as (
    select
        *,
        {{ may_be_said('customers') }} as all_may_be_said,
        {{ may_be_said('customers') }}
        and {{ may_be_said('sharing') }}
        and {{ may_be_said('customers - sharing') }} as sharing_may_be_said
    from counted
)

select
    1 as part_order,
    'Random part' as part,
    case when all_may_be_said then customers end as customers,
    case when sharing_may_be_said then sets_of_facts end as sets_of_facts,
    case when sharing_may_be_said then shared_sets end as sets_of_facts_shared,
    case when sharing_may_be_said then sharing end as customers_sharing_their_facts,
    case when sharing_may_be_said then sharing / nullif(customers, 0) end
        as share_of_customers_sharing_their_facts,
    case
        when
            sharing_may_be_said
            and {{ may_be_said('in_both_groups') }}
            and {{ may_be_said('sharing - in_both_groups') }}
            then in_both_groups
    end as customers_in_sets_with_both_groups,
    case
        when
            sharing_may_be_said
            and {{ may_be_said('in_large_sets') }}
            and {{ may_be_said('sharing - in_large_sets') }}
            then in_large_sets
    end as customers_in_sets_of_ten_or_more
from with_the_rule
