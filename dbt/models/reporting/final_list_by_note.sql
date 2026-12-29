-- Step 5.1, the final list by note: how many customers of the list for the week from
-- 23 Sep 2020 carry each of the four notes.
--
-- A note is a hint for the marketing team, in words. It follows from the two parts of the
-- discount score by the first rule that fits (dbt/macros/discount_score.sql, and
-- src/retail/reports/discount_score.py for the sentences):
--
--   1   Give the discount with their 12 products   the answer is yes
--   2   Show their 12 products as a combo          the answer is no, and part 2 is 50 or more
--   3   Show their 12 products                     the answer is no, and both parts are below 50
--   4   Show something new                         the rest
--
--   note_order, note     the note
--   customers            how many customers of the list carry it
--   share_of_customers   that number as a share of all customers of the list
--
-- The discount score behind the notes passed one of the two pass lines of its test and
-- missed the other (docs/discount_score.md).
--
-- A count of 1 to 9 customers is not shown, and neither is a share that is built on one.

with all_notes as (
    {{ all_discount_notes() }}
),

counted as (
    select
        note_order,
        count(*) as customers
    from {{ ref('final_list') }}
    group by note_order
),

complete as (
    select
        all_notes.note_order,
        coalesce(counted.customers, 0) as customers
    from all_notes
    left join counted
        on all_notes.note_order = counted.note_order
),

with_the_rule as (
    select
        complete.*,
        sum(customers) over () as customers_of_the_list,
        {{ count_may_be_shown('customers') }} as the_note_is_shown
    from complete
)

select
    note_order,
    {{ discount_note_name('note_order') }} as note,
    case when the_note_is_shown then customers end as customers,
    case when the_note_is_shown then customers / nullif(customers_of_the_list, 0) end
        as share_of_customers
from with_the_rule
