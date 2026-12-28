-- Step 3.3: how many scored customers get each of the four notes, week by week.
--
-- One row for each live week and note. A note is a hint for the marketing team, in words.
-- The first rule that fits decides (macros/discount_score.sql):
--
--   1  Give the discount with their 12 products   the answer of the discount score is yes
--   2  Show their 12 products as a combo          no, and part 2 is 50 or more: the
--                                                 customer buys at reduced prices and is
--                                                 likely to buy anyway. The idea to test
--                                                 is a price for the combination.
--   3  Show their 12 products                     no, part 2 is below 50 and part 1 is
--                                                 below 50: likely to buy, at regular
--                                                 prices
--   4  Show something new                         no, part 2 is below 50 and part 1 is 50
--                                                 or more: unlikely to buy, and price may
--                                                 not be the reason
--
-- "Their 12 products" is the ranked list of stage 4. This table only counts the notes.
--
--   customers                   how many scored customers of the week get the note
--   share_of_scored_customers   that number divided by the scored customers of the week
--
-- The customers of note 1 are the yes customers of discount_score_weekly.
--
-- A count of 1 to 9 customers is left empty, together with the share that rests on it (the
-- setting "smallest_group" in dbt_project.yml).
with live_weeks as (
    select week_start
    from {{ ref('int_target_weeks') }}
    where is_live_week
),

all_notes as (
    {{ all_discount_notes() }}
),

counted as (
    select
        week_start,
        note_order,
        count(*) as customers
    from {{ ref('int_discount_customer_weeks') }}
    group by week_start, note_order
),

-- Every note has a row in every week, also a note that no customer has.
complete as (
    select
        live_weeks.week_start,
        all_notes.note_order,
        coalesce(counted.customers, 0) as customers
    from live_weeks
    cross join all_notes
    left join counted
        on live_weeks.week_start = counted.week_start
        and all_notes.note_order = counted.note_order
),

with_the_rule as (
    select
        complete.*,
        sum(customers) over (partition by week_start) as scored_customers,
        {{ count_may_be_shown('customers') }} as note_is_shown
    from complete
)

select
    week_start,
    note_order,
    {{ discount_note_name('note_order') }} as note,
    case when note_is_shown then customers end as customers,
    case when note_is_shown then customers / nullif(scored_customers, 0) end
        as share_of_scored_customers
from with_the_rule
