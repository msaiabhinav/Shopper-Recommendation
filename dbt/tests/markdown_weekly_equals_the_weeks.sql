-- markdown_weekly says for every week how many pieces were sold and how many of them were
-- reduced. This check returns every week that cannot be right:
--
--   a week of kpi_weekly is missing, or a week is there that kpi_weekly does not have
--   the pieces of the week are not those of the same week in kpi_weekly
--   the year or the place of the week in its year is not as in kpi_weekly
--   more pieces were reduced than were sold, or fewer than none
select
    weeks.week_start as week_in_kpi_weekly,
    markdown.week_start as week_in_markdown_weekly
from {{ ref('kpi_weekly') }} as weeks
full outer join {{ ref('markdown_weekly') }} as markdown
    on weeks.week_start = markdown.week_start
where weeks.week_start is null
    or markdown.week_start is null
    or weeks.pieces != markdown.pieces
    or coalesce(weeks.data_year, 0) != coalesce(markdown.data_year, 0)
    or coalesce(weeks.week_of_year, 0) != coalesce(markdown.week_of_year, 0)
    or markdown.reduced_pieces < 0
    or markdown.reduced_pieces > markdown.pieces
