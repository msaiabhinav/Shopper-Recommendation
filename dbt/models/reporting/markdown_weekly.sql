-- Markdown check: when in the year are pieces bought at a reduced price?
--
-- One row per week: the pieces sold and how many of them were reduced. If the reduced
-- prices are markdowns, their share should rise and fall with the times of the year in which
-- a fashion retailer holds its sales.
--
-- data_year and week_of_year come from kpi_weekly, which explains how they are counted. The
-- same week number means the same time of the year in both years.
--
-- The first weeks of the data show too few reduced pieces. A product that was already
-- reduced when the data starts, and stayed so, has no higher price in the data. It looks
-- regular, and nothing in the prices can show otherwise.
--
-- The table is not split by sales channel. In one week of spring 2020 a channel had only a
-- handful of customers, and a figure about so few people is not shown (kpi_weekly).
with by_week as (
    select
        week_start,
        sum(pieces) as pieces,
        sum(case when is_reduced then pieces else 0 end) as reduced_pieces
    from {{ ref('int_labelled_prices') }}
    group by week_start
)

select
    by_week.week_start,
    weeks.data_year,
    weeks.week_of_year,
    by_week.pieces,
    by_week.reduced_pieces,
    by_week.reduced_pieces / by_week.pieces as share_reduced
from by_week
inner join {{ ref('kpi_weekly') }} as weeks
    on by_week.week_start = weeks.week_start
