-- The six result tables of step 3.3 say related things about the same scored customers.
-- This check returns a row for everything in which two of them do not fit together:
--
--   discount_score_lines   does not have its two lines, or does not count the weeks of
--                          discount_score_weekly in which a line holds, or says "holds"
--                          though the line holds in too few weeks
--   discount_score         does not have its four rows, or its rows are not the weeks of
--                          discount_score_weekly added up, or "yes" and "no" together are
--                          not everybody, or the simple rule does not pick as many
--                          customer-weeks as the score gives a yes
--   discount_score_by_band the bands together are not everybody, or the bands from 50 on
--                          are not the customer-weeks with a yes
--   discount_score_by_group  the groups together are not the scored customers and the yes
--                          customers of the week that starts on the day of the groups, or
--                          a group without a purchase in the last 52 weeks has a score
--   discount_score_by_note the first note is not the yes customers of its week, or the
--                          four notes of a week together are not its scored customers
--
-- A sum is compared only where every part of it is shown. A table leaves a count of 1 to 9
-- customers empty, and a sum with a part that is not shown is no sum.
{%- set needed = var('discount_lines_hold_in_weeks') %}
{%- set yes_from = var('discount_yes_from_score') %}

with weekly as (
    select *
    from {{ ref('discount_score_weekly') }}
),

-- The weeks added up. "complete" is true if no week leaves the count empty.
weeks_added_up as (
    select
        count(*) as weeks,
        sum(case when bought_anyway_holds then 1 else 0 end) as weeks_bought_anyway_holds,
        sum(case when bought_anyway_holds is null then 1 else 0 end)
            as weeks_bought_anyway_not_judged,
        sum(case when reduced_share_later_holds then 1 else 0 end)
            as weeks_reduced_share_later_holds,
        sum(case when reduced_share_later_holds is null then 1 else 0 end)
            as weeks_reduced_share_later_not_judged,
        sum(scored_customers) as scored_customers,
        count(scored_customers) = count(*) as scored_is_complete,
        sum(scored_customers_who_bought) as scored_customers_who_bought,
        count(scored_customers_who_bought) = count(*) as scored_buyers_are_complete,
        sum(yes_customers) as yes_customers,
        count(yes_customers) = count(*) as yes_is_complete,
        sum(yes_customers_who_bought) as yes_customers_who_bought,
        count(yes_customers_who_bought) = count(*) as yes_buyers_are_complete,
        sum(yes_pieces) as yes_pieces,
        sum(yes_reduced_pieces) as yes_reduced_pieces,
        sum(no_pieces) as no_pieces,
        sum(no_reduced_pieces) as no_reduced_pieces,
        count(no_pieces) = count(*) as no_buyers_are_complete,
        sum(part_2_alone_customers_who_bought) as part_2_alone_customers_who_bought,
        sum(part_2_alone_pieces) as part_2_alone_pieces,
        sum(part_2_alone_reduced_pieces) as part_2_alone_reduced_pieces,
        count(part_2_alone_customers_who_bought) = count(*) as part_2_alone_is_complete
    from weekly
),

lines as (
    select *
    from {{ ref('discount_score_lines') }}
),

totals as (
    select *
    from {{ ref('discount_score') }}
),

-- The four rows of discount_score side by side.
totals_in_a_row as (
    select
        count(*) as how_many,
        count(distinct who_order) as different_rows,
        min(case when who_order = 1 then who end) as who_1,
        min(case when who_order = 2 then who end) as who_2,
        min(case when who_order = 3 then who end) as who_3,
        min(case when who_order = 4 then who end) as who_4
        {%- for number in [1, 2, 3, 4] %}
        {%- for column in [
            'customer_weeks', 'customer_weeks_that_bought', 'pieces', 'reduced_pieces'
        ] %},
        min(case when who_order = {{ number }} then {{ column }} end)
            as {{ column }}_{{ number }}
        {%- endfor %}
        {%- endfor %}
    from totals
),

bands as (
    select
        count(*) as how_many,
        sum(customer_weeks) as customer_weeks,
        count(customer_weeks) = count(*) as is_complete,
        sum(customer_weeks_that_bought) as customer_weeks_that_bought,
        count(customer_weeks_that_bought) = count(*) as buyers_are_complete,
        sum(case when answer_is_yes then customer_weeks else 0 end) as customer_weeks_with_a_yes,
        sum(case when answer_is_yes != (lowest_score >= {{ yes_from }}) then 1 else 0 end)
            as bands_with_the_wrong_answer
    from {{ ref('discount_score_by_band') }}
),

by_group as (
    select
        count(*) as how_many,
        sum(scored_customers) as scored_customers,
        count(scored_customers) = count(*) as is_complete,
        sum(yes_customers) as yes_customers,
        count(yes_customers) = count(*) as yes_is_complete,
        sum(case when group_order >= 7 and scored_customers != 0 then 1 else 0 end)
            as groups_that_cannot_have_a_score
    from {{ ref('discount_score_by_group') }}
),

-- The table of the weeks has one row for each week. max() without "group by" gives one row
-- in every case: if the week is missing, both figures are empty, and the check reports it.
the_week_of_the_groups as (
    select
        max(scored_customers) as scored_customers,
        max(yes_customers) as yes_customers
    from weekly
    where week_start = {{ day_of_the_groups() }}
),

notes as (
    select
        week_start,
        count(*) as how_many,
        sum(customers) as customers,
        count(customers) = count(*) as is_complete,
        min(case when note_order = 1 then customers end) as customers_of_the_first_note,
        sum(case when note_order = 1 then 1 else 0 end) as first_notes
    from {{ ref('discount_score_by_note') }}
    group by week_start
)

select
    'discount_score_lines' as result_table,
    'the two lines do not count the weeks of discount_score_weekly' as what_is_wrong
from (
    select
        count(*) as how_many,
        min(case when line_order = 1 then line end) as line_1,
        min(case when line_order = 2 then line end) as line_2,
        min(weeks) as fewest_weeks,
        max(weeks) as most_weeks,
        min(weeks_needed) as fewest_needed,
        max(weeks_needed) as most_needed,
        min(case when line_order = 1 then weeks_that_hold end) as hold_1,
        min(case when line_order = 2 then weeks_that_hold end) as hold_2,
        min(case when line_order = 1 then weeks_not_judged end) as not_judged_1,
        min(case when line_order = 2 then weeks_not_judged end) as not_judged_2,
        sum(case when holds != (weeks_that_hold >= weeks_needed) then 1 else 0 end)
            as lines_with_the_wrong_answer
    from lines
) as the_lines
cross join weeks_added_up
where the_lines.how_many != 2
    or the_lines.line_1 is distinct from 'Bought anyway'
    or the_lines.line_2 is distinct from 'Reduced share later'
    or the_lines.fewest_weeks is distinct from weeks_added_up.weeks
    or the_lines.most_weeks is distinct from weeks_added_up.weeks
    or the_lines.fewest_needed is distinct from {{ needed }}
    or the_lines.most_needed is distinct from {{ needed }}
    or the_lines.hold_1 is distinct from weeks_added_up.weeks_bought_anyway_holds
    or the_lines.hold_2 is distinct from weeks_added_up.weeks_reduced_share_later_holds
    or the_lines.not_judged_1 is distinct from weeks_added_up.weeks_bought_anyway_not_judged
    or the_lines.not_judged_2
    is distinct from weeks_added_up.weeks_reduced_share_later_not_judged
    or the_lines.lines_with_the_wrong_answer != 0

union all

select
    'discount_score' as result_table,
    'the four rows are not the weeks of discount_score_weekly added up' as what_is_wrong
from totals_in_a_row as rows_of_totals
cross join weeks_added_up
where rows_of_totals.how_many != 4
    or rows_of_totals.different_rows != 4
    or rows_of_totals.who_1 is distinct from 'All scored customers'
    or rows_of_totals.who_2 is distinct from 'Yes by the score'
    or rows_of_totals.who_3 is distinct from 'No by the score'
    or rows_of_totals.who_4 is distinct from 'Yes by part 2 alone'
    -- Row 1, all scored customers.
    or (
        weeks_added_up.scored_is_complete
        and rows_of_totals.customer_weeks_1 != weeks_added_up.scored_customers
    )
    or (
        weeks_added_up.scored_buyers_are_complete
        and rows_of_totals.customer_weeks_that_bought_1
        != weeks_added_up.scored_customers_who_bought
    )
    -- Row 2, the yes of the score.
    or (
        weeks_added_up.yes_is_complete
        and rows_of_totals.customer_weeks_2 != weeks_added_up.yes_customers
    )
    or (
        weeks_added_up.yes_buyers_are_complete
        and (
            rows_of_totals.customer_weeks_that_bought_2
            != weeks_added_up.yes_customers_who_bought
            or rows_of_totals.pieces_2 != weeks_added_up.yes_pieces
            or rows_of_totals.reduced_pieces_2 != weeks_added_up.yes_reduced_pieces
        )
    )
    -- Row 3, the no of the score.
    or (
        weeks_added_up.no_buyers_are_complete
        and (
            rows_of_totals.pieces_3 != weeks_added_up.no_pieces
            or rows_of_totals.reduced_pieces_3 != weeks_added_up.no_reduced_pieces
        )
    )
    -- Yes and no together are everybody.
    or rows_of_totals.customer_weeks_2 + rows_of_totals.customer_weeks_3
    != rows_of_totals.customer_weeks_1
    or rows_of_totals.customer_weeks_that_bought_2 + rows_of_totals.customer_weeks_that_bought_3
    != rows_of_totals.customer_weeks_that_bought_1
    or rows_of_totals.pieces_2 + rows_of_totals.pieces_3 != rows_of_totals.pieces_1
    or rows_of_totals.reduced_pieces_2 + rows_of_totals.reduced_pieces_3
    != rows_of_totals.reduced_pieces_1
    -- Row 4, the simple rule: as many customer-weeks as the score gives a yes.
    or rows_of_totals.customer_weeks_4 != rows_of_totals.customer_weeks_2
    or (
        weeks_added_up.part_2_alone_is_complete
        and (
            rows_of_totals.customer_weeks_that_bought_4
            != weeks_added_up.part_2_alone_customers_who_bought
            or rows_of_totals.pieces_4 != weeks_added_up.part_2_alone_pieces
            or rows_of_totals.reduced_pieces_4 != weeks_added_up.part_2_alone_reduced_pieces
        )
    )
    {%- for number in [1, 2, 3, 4] %}
    or rows_of_totals.customer_weeks_that_bought_{{ number }}
    > rows_of_totals.customer_weeks_{{ number }}
    or rows_of_totals.reduced_pieces_{{ number }} > rows_of_totals.pieces_{{ number }}
    {%- endfor %}

union all

select
    'discount_score_by_band' as result_table,
    'the bands together are not the rows of discount_score' as what_is_wrong
from bands
cross join totals_in_a_row as rows_of_totals
where bands.how_many != {{ 100 // var('discount_band_width') }}
    or bands.bands_with_the_wrong_answer != 0
    or (bands.is_complete and bands.customer_weeks != rows_of_totals.customer_weeks_1)
    or (
        bands.buyers_are_complete
        and bands.customer_weeks_that_bought != rows_of_totals.customer_weeks_that_bought_1
    )
    or (
        bands.is_complete
        and bands.customer_weeks_with_a_yes != rows_of_totals.customer_weeks_2
    )

union all

select
    'discount_score_by_group' as result_table,
    'the groups together are not the week that starts on the day of the groups'
        as what_is_wrong
from by_group
cross join the_week_of_the_groups
where by_group.how_many != 8
    or by_group.groups_that_cannot_have_a_score != 0
    or the_week_of_the_groups.scored_customers is null
    or (
        by_group.is_complete
        and by_group.scored_customers != the_week_of_the_groups.scored_customers
    )
    or (
        by_group.yes_is_complete
        and by_group.yes_customers != the_week_of_the_groups.yes_customers
    )

union all

select
    'discount_score_by_note' as result_table,
    'the notes of a week are not its scored customers and its yes customers'
        as what_is_wrong
from weekly
full outer join notes
    on weekly.week_start = notes.week_start
where weekly.week_start is null
    or notes.week_start is null
    or notes.how_many != 4
    or notes.first_notes != 1
    or notes.customers_of_the_first_note != weekly.yes_customers
    or (notes.is_complete and notes.customers != weekly.scored_customers)
