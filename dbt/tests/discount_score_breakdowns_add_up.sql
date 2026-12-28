-- Four result tables of step 3.3 count the scored customers of the live weeks in groups:
-- discount_score (all, yes and no), discount_score_by_band, discount_score_by_group and
-- discount_score_by_note. This check counts each of them a second time, straight from the
-- two stored tables fct_discount_scores and fct_discount_outcomes, and returns a row for
-- everything that cannot be right:
--
--   a table does not have exactly its rows, each once, under its own name
--   a count is not what this check counts
--   a count of 1 to 9 customers or customer-weeks is shown, or a figure that rests on one
--   a share is not its count divided by the whole
--
-- How this check counts. The tables read the score, the answer and the note from one
-- shared step (intermediate/int_discount_customer_weeks.sql). This check works them out
-- from the two parts itself, each in another form: the answer from the score, the band
-- from the lowest and the highest score of each band, and the note from the answer and the
-- two parts. The fourth row of discount_score, the simple rule "part 2 alone", is counted a
-- second time week by week (discount_score_weekly_adds_up.sql), and
-- discount_score_tables_fit_together.sql compares the two.
{%- set yes_from = var('discount_yes_from_score') %}
{%- set high_from = var('discount_part_is_high_from') %}

with scored as (
    select
        scores.week_start,
        scores.customer_key,
        scores.part_1,
        scores.part_2,
        {{ discount_score('scores.part_1', 'scores.part_2') }} as discount_score,
        outcomes.customer_key is not null as bought,
        coalesce(outcomes.pieces_with_regular_price, 0) as priced_pieces,
        coalesce(outcomes.reduced_pieces, 0) as reduced_pieces
    from {{ ref('fct_discount_scores') }} as scores
    left join {{ ref('fct_discount_outcomes') }} as outcomes
        on scores.week_start = outcomes.week_start
        and scores.customer_key = outcomes.customer_key
),

answered as (
    select
        scored.*,
        discount_score >= {{ yes_from }} as is_yes,
        case
            when discount_score >= {{ yes_from }} then 1
            when part_2 >= {{ high_from }} then 2
            when part_1 >= {{ high_from }} then 4
            else 3
        end as note_order
    from scored
),

everybody as (
    select count(*) as scored_customer_weeks
    from scored
),

-- discount_score, rows 1 to 3: all scored customers, the yes and the no.
totals_counted as (
    select
        1 as who_order,
        count(*) as customer_weeks,
        sum(case when bought then 1 else 0 end) as customer_weeks_that_bought,
        coalesce(sum(priced_pieces), 0) as pieces,
        coalesce(sum(reduced_pieces), 0) as reduced_pieces
    from answered
    union all
    select
        2 as who_order,
        count(*) as customer_weeks,
        sum(case when bought then 1 else 0 end) as customer_weeks_that_bought,
        coalesce(sum(priced_pieces), 0) as pieces,
        coalesce(sum(reduced_pieces), 0) as reduced_pieces
    from answered
    where is_yes
    union all
    select
        3 as who_order,
        count(*) as customer_weeks,
        sum(case when bought then 1 else 0 end) as customer_weeks_that_bought,
        coalesce(sum(priced_pieces), 0) as pieces,
        coalesce(sum(reduced_pieces), 0) as reduced_pieces
    from answered
    where not is_yes
),

totals_expected as (
    select
        who_order,
        case who_order
            when 1 then 'All scored customers'
            when 2 then 'Yes by the score'
            else 'No by the score'
        end as who,
        customer_weeks,
        coalesce(customer_weeks_that_bought, 0) as customer_weeks_that_bought,
        pieces,
        reduced_pieces
    from totals_counted
),

-- discount_score_by_band: every band from its lowest to its highest score.
all_bands as (
    {{ all_discount_bands() }}
),

bands_counted as (
    select
        all_bands.band_order,
        count(*) as customer_weeks,
        sum(case when answered.bought then 1 else 0 end) as customer_weeks_that_bought
    from answered
    inner join all_bands
        on answered.discount_score >= all_bands.lowest_score
        and answered.discount_score <= all_bands.highest_score
    group by all_bands.band_order
),

bands_expected as (
    select
        all_bands.band_order,
        all_bands.band,
        coalesce(bands_counted.customer_weeks, 0) as customer_weeks,
        coalesce(bands_counted.customer_weeks_that_bought, 0) as customer_weeks_that_bought
    from all_bands
    left join bands_counted
        on all_bands.band_order = bands_counted.band_order
),

-- discount_score_by_group: the week that starts on the day of the groups.
groups_counted as (
    select
        grouped.group_order,
        count(*) as scored_customers,
        sum(case when answered.is_yes then 1 else 0 end) as yes_customers
    from answered
    inner join {{ ref('dim_customer_groups') }} as grouped
        on answered.customer_key = grouped.customer_key
    where answered.week_start = {{ day_of_the_groups() }}
    group by grouped.group_order
),

groups_expected as (
    select
        all_groups.group_order,
        {{ customer_group_name('all_groups.group_order') }} as customer_group,
        coalesce(groups_counted.scored_customers, 0) as scored_customers,
        coalesce(groups_counted.yes_customers, 0) as yes_customers,
        coalesce(sum(groups_counted.yes_customers) over (), 0) as yes_customers_of_the_week
    from ({{ all_customer_groups() }}) as all_groups
    left join groups_counted
        on all_groups.group_order = groups_counted.group_order
),

-- discount_score_by_note: every note in every live week.
notes_counted as (
    select
        week_start,
        note_order,
        count(*) as customers
    from answered
    group by week_start, note_order
),

weeks_counted as (
    select
        week_start,
        count(*) as scored_customers
    from answered
    group by week_start
),

notes_expected as (
    select
        live_weeks.week_start,
        all_notes.note_order,
        {{ discount_note_name('all_notes.note_order') }} as note,
        coalesce(notes_counted.customers, 0) as customers,
        coalesce(weeks_counted.scored_customers, 0) as scored_customers
    from {{ ref('int_target_weeks') }} as live_weeks
    cross join ({{ all_discount_notes() }}) as all_notes
    left join notes_counted
        on live_weeks.week_start = notes_counted.week_start
        and all_notes.note_order = notes_counted.note_order
    left join weeks_counted
        on live_weeks.week_start = weeks_counted.week_start
    where live_weeks.is_live_week
),

totals_found as (
    select
        who_order,
        count(*) as how_often
    from {{ ref('discount_score') }}
    group by who_order
),

bands_found as (
    select
        band_order,
        count(*) as how_often
    from {{ ref('discount_score_by_band') }}
    group by band_order
),

groups_found as (
    select
        group_order,
        count(*) as how_often
    from {{ ref('discount_score_by_group') }}
    group by group_order
),

notes_found as (
    select
        week_start,
        note_order,
        count(*) as how_often
    from {{ ref('discount_score_by_note') }}
    group by week_start, note_order
)

-- discount_score, rows 1 to 3. Row 4 must be there once, and nothing else.
select
    'discount_score' as result_table,
    coalesce(expected.who_order, how_often.who_order) as row_order,
    cast(null as date) as week_start
from totals_expected as expected
full outer join totals_found as how_often
    on expected.who_order = how_often.who_order
left join {{ ref('discount_score') }} as found
    on expected.who_order = found.who_order
cross join everybody
where (expected.who_order is null and how_often.who_order != 4)
    or how_often.who_order is null
    or how_often.how_often != 1
    or (
        expected.who_order is not null
        and (
            found.who is distinct from expected.who
            or {{ count_differs('customer_weeks', count_may_be_shown('expected.customer_weeks')) }}
            or (
                (found.share_of_scored_customer_weeks is null)
                != (
                    not {{ count_may_be_shown('expected.customer_weeks') }}
                    or everybody.scored_customer_weeks = 0
                )
                or abs(
                    found.share_of_scored_customer_weeks
                    - expected.customer_weeks / nullif(everybody.scored_customer_weeks, 0)
                ) > 0.000000001
            )
            or {{ count_differs(
                'customer_weeks_that_bought',
                count_may_be_shown('expected.customer_weeks') ~ ' and '
                ~ count_may_be_shown('expected.customer_weeks_that_bought'),
            ) }}
            or {{ share_differs(
                'share_that_bought',
                'customer_weeks_that_bought',
                'customer_weeks',
                count_may_be_shown('expected.customer_weeks') ~ ' and '
                ~ count_may_be_shown('expected.customer_weeks_that_bought'),
            ) }}
            or {{ count_differs(
                'pieces',
                count_may_be_shown('expected.customer_weeks') ~ ' and '
                ~ count_may_be_shown('expected.customer_weeks_that_bought'),
            ) }}
            or {{ count_differs(
                'reduced_pieces',
                count_may_be_shown('expected.customer_weeks') ~ ' and '
                ~ count_may_be_shown('expected.customer_weeks_that_bought'),
            ) }}
            or {{ share_differs(
                'reduced_share',
                'reduced_pieces',
                'pieces',
                count_may_be_shown('expected.customer_weeks') ~ ' and '
                ~ count_may_be_shown('expected.customer_weeks_that_bought'),
            ) }}
        )
    )

union all

select
    'discount_score_by_band' as result_table,
    coalesce(expected.band_order, how_often.band_order) as row_order,
    cast(null as date) as week_start
from bands_expected as expected
full outer join bands_found as how_often
    on expected.band_order = how_often.band_order
left join {{ ref('discount_score_by_band') }} as found
    on expected.band_order = found.band_order
cross join everybody
where expected.band_order is null
    or how_often.band_order is null
    or how_often.how_often != 1
    or found.band is distinct from expected.band
    or {{ count_differs('customer_weeks', count_may_be_shown('expected.customer_weeks')) }}
    or (
        (found.share_of_customer_weeks is null)
        != (not {{ count_may_be_shown('expected.customer_weeks') }} or everybody.scored_customer_weeks = 0)
        or abs(
            found.share_of_customer_weeks
            - expected.customer_weeks / nullif(everybody.scored_customer_weeks, 0)
        ) > 0.000000001
    )
    or {{ count_differs(
        'customer_weeks_that_bought',
        count_may_be_shown('expected.customer_weeks') ~ ' and '
        ~ count_may_be_shown('expected.customer_weeks_that_bought'),
    ) }}
    or {{ share_differs(
        'share_that_bought',
        'customer_weeks_that_bought',
        'customer_weeks',
        count_may_be_shown('expected.customer_weeks') ~ ' and '
        ~ count_may_be_shown('expected.customer_weeks_that_bought'),
    ) }}

union all

select
    'discount_score_by_group' as result_table,
    coalesce(expected.group_order, how_often.group_order) as row_order,
    cast(null as date) as week_start
from groups_expected as expected
full outer join groups_found as how_often
    on expected.group_order = how_often.group_order
left join {{ ref('discount_score_by_group') }} as found
    on expected.group_order = found.group_order
where expected.group_order is null
    or how_often.group_order is null
    or how_often.how_often != 1
    or found.customer_group is distinct from expected.customer_group
    or {{ count_differs('scored_customers', count_may_be_shown('expected.scored_customers')) }}
    or {{ count_differs(
        'yes_customers',
        count_may_be_shown('expected.scored_customers') ~ ' and ' ~ count_may_be_shown('expected.yes_customers'),
    ) }}
    or {{ share_differs(
        'share_of_scored_customers_with_a_yes',
        'yes_customers',
        'scored_customers',
        count_may_be_shown('expected.scored_customers') ~ ' and ' ~ count_may_be_shown('expected.yes_customers'),
    ) }}
    or {{ share_differs(
        'share_of_yes_customers',
        'yes_customers',
        'yes_customers_of_the_week',
        count_may_be_shown('expected.scored_customers') ~ ' and ' ~ count_may_be_shown('expected.yes_customers'),
    ) }}

union all

select
    'discount_score_by_note' as result_table,
    coalesce(expected.note_order, how_often.note_order) as row_order,
    coalesce(expected.week_start, how_often.week_start) as week_start
from notes_expected as expected
full outer join notes_found as how_often
    on expected.week_start = how_often.week_start
    and expected.note_order = how_often.note_order
left join {{ ref('discount_score_by_note') }} as found
    on expected.week_start = found.week_start
    and expected.note_order = found.note_order
where expected.note_order is null
    or how_often.note_order is null
    or how_often.how_often != 1
    or found.note is distinct from expected.note
    or {{ count_differs('customers', count_may_be_shown('expected.customers')) }}
    or {{ share_differs(
        'share_of_scored_customers',
        'customers',
        'scored_customers',
        count_may_be_shown('expected.customers'),
    ) }}
