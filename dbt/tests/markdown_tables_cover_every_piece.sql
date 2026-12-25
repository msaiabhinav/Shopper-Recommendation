-- Six tables of the markdown check sort every piece that was ever sold into groups: by the
-- number of prices of its product, by its percentage of the regular price, by the three
-- answers to "was it reduced?", by the size of its product day, by its week and by its
-- sales channel. So each of them has to add up to all pieces of the purchases. The products
-- in markdown_price_levels have to add up to all products that were ever sold.
--
-- This check returns a row for every table that does not add up.
with purchases as (
    select
        count(*) as pieces,
        count(distinct article_id) as products
    from {{ ref('fct_purchases') }}
),

added_up as (
    select
        'markdown_price_levels' as result_table,
        sum(pieces) as pieces,
        sum(products) as products
    from {{ ref('markdown_price_levels') }}

    union all

    select
        'markdown_depth' as result_table,
        sum(pieces) as pieces,
        cast(null as int64) as products
    from {{ ref('markdown_depth') }}

    union all

    select
        'markdown_methods' as result_table,
        sum(pieces) as pieces,
        cast(null as int64) as products
    from {{ ref('markdown_methods') }}

    union all

    select
        'markdown_same_day' as result_table,
        sum(pieces) as pieces,
        cast(null as int64) as products
    from {{ ref('markdown_same_day') }}

    union all

    select
        'markdown_weekly' as result_table,
        sum(pieces) as pieces,
        cast(null as int64) as products
    from {{ ref('markdown_weekly') }}

    union all

    select
        'markdown_by_channel' as result_table,
        sum(pieces) as pieces,
        cast(null as int64) as products
    from {{ ref('markdown_by_channel') }}
)

select added_up.result_table
from added_up
cross join purchases
where added_up.pieces is null
    or added_up.pieces != purchases.pieces
    or (
        added_up.result_table = 'markdown_price_levels'
        and (added_up.products is null or added_up.products != purchases.products)
    )
