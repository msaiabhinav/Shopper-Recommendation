-- Five tables of the markdown check count the reduced pieces, each in another way: by their
-- percentage of the regular price, by the three answers to "was it reduced?", by the size of
-- the product day, by week and by sales channel. All five have to find the same number.
--
-- This check returns a row for every table that disagrees with markdown_depth. It also
-- returns a row if markdown_depth is not right in itself: a percentage below 0 or above the
-- row that stands for "105 and more", or a row that is marked as reduced although its
-- percentage says otherwise.
with reduced as (
    select
        'markdown_depth' as result_table,
        sum(case when is_reduced then pieces else 0 end) as reduced_pieces
    from {{ ref('markdown_depth') }}

    union all

    select
        'markdown_methods' as result_table,
        sum(case when reduced_by_top_tenth then pieces else 0 end) as reduced_pieces
    from {{ ref('markdown_methods') }}

    union all

    select
        'markdown_same_day' as result_table,
        sum(reduced_pieces) as reduced_pieces
    from {{ ref('markdown_same_day') }}

    union all

    select
        'markdown_weekly' as result_table,
        sum(reduced_pieces) as reduced_pieces
    from {{ ref('markdown_weekly') }}

    union all

    select
        'markdown_by_channel' as result_table,
        sum(reduced_pieces) as reduced_pieces
    from {{ ref('markdown_by_channel') }}
),

by_depth as (
    select reduced_pieces
    from reduced
    where result_table = 'markdown_depth'
)

select reduced.result_table
from reduced
cross join by_depth
where reduced.reduced_pieces is null
    or reduced.reduced_pieces != by_depth.reduced_pieces

union all

select 'markdown_depth, a row that is not right in itself' as result_table
from {{ ref('markdown_depth') }}
where percent_of_regular_price < 0
    or percent_of_regular_price > {{ var('above_at_least_percent') }}
    or is_reduced != (percent_of_regular_price <= {{ var('reduced_at_most_percent') }})
    or pieces <= 0
