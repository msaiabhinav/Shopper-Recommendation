-- range_newness_weekly says, for every week of year 2, how many of the pieces came from new
-- products. This check returns every week that cannot be right:
--
--   the pieces of the week are not those of the same week in kpi_weekly
--   a week of year 2 is missing, or a week is there that is not in year 2
--   the figures do not fit together: a product that is under 4 weeks old is also under 13
--   weeks old, so each of these figures must be at least as large as the one before it, and
--   none can be larger than all pieces of the week
--   more products were sold for the first time than were sold at all
select
    weeks.week_start as week_in_kpi_weekly,
    newness.week_start as week_in_range_newness_weekly
from (
    select
        week_start,
        pieces
    from {{ ref('kpi_weekly') }}
    where data_year = 2
) as weeks
full outer join {{ ref('range_newness_weekly') }} as newness
    on weeks.week_start = newness.week_start
where weeks.week_start is null
    or newness.week_start is null
    or weeks.pieces != newness.pieces
    or newness.pieces_under_4_weeks < 0
    or newness.pieces_under_4_weeks > newness.pieces_under_13_weeks
    or newness.pieces_under_13_weeks > newness.pieces_under_26_weeks
    or newness.pieces_under_26_weeks > newness.pieces_under_52_weeks
    or newness.pieces_under_52_weeks > newness.pieces
    or newness.products_first_sold > newness.products_sold
