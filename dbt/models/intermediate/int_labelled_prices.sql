-- One row for each product, sales channel, day and price, as in int_daily_prices. Here every
-- row also says how its price compares with the regular price of the product, and with what
-- most buyers of the product paid on that day.
--
-- A price is compared as a whole percentage: 100 times the price, divided by the price it
-- is compared with, rounded to the nearest whole number. A half is rounded up.
--
--   percent_of_regular       the price as a percentage of the regular price ("top tenth")
--   is_reduced               that percentage is 95 or less. This is what the project means
--                            by a reduced price.
--   is_reduced_by_highest    the same, against the highest price the product was ever sold at
--   is_reduced_by_early      the same, against the most common price of the first four weeks
--   weeks_on_sale            full weeks since the week of the product's first sale, which is 0
--
-- The day. A markdown is a price for everybody: on a day when a product is marked down, most
-- of its buyers pay the reduced price. A price that only one customer gets is something
-- else, such as a personal offer. So every row also looks at its day:
--
--   pieces_that_day          all pieces of the product sold in the same channel on that day
--   price_of_the_day         the price at which most of them were sold. If two prices are
--                            level, the higher one counts.
--   day_is_reduced           the price of the day is itself 95% of the regular price or less
--   is_at_day_price          the row's own price is within 96% and 104% of the price of the day
--
-- The limits of 95 and 105 percent are settings in dbt_project.yml.
--
-- dbt does not store this query as a table. It pastes it into every table that uses it.
with with_the_day as (
    select
        article_id,
        sales_channel_id,
        purchase_date,
        week_start,
        price,
        pieces,
        sum(pieces) over (
            partition by article_id, sales_channel_id, purchase_date
        ) as pieces_that_day,
        first_value(price) over (
            partition by article_id, sales_channel_id, purchase_date
            order by pieces desc, price desc
            rows between unbounded preceding and unbounded following
        ) as price_of_the_day
    from {{ ref('int_daily_prices') }}
),

compared as (
    select
        with_the_day.article_id,
        with_the_day.sales_channel_id,
        with_the_day.purchase_date,
        with_the_day.week_start,
        with_the_day.price,
        with_the_day.pieces,
        with_the_day.pieces_that_day,
        with_the_day.price_of_the_day,
        regular.first_week,
        cast(
            {{ dbt.datediff('regular.first_week', 'with_the_day.week_start', 'day') }} / 7
            as int64
        ) as weeks_on_sale,
        cast(round(100 * with_the_day.price / regular.regular_price) as int64)
            as percent_of_regular,
        cast(round(100 * with_the_day.price / regular.highest_price) as int64)
            as percent_of_highest,
        cast(round(100 * with_the_day.price / regular.early_price) as int64)
            as percent_of_early,
        cast(round(100 * with_the_day.price_of_the_day / regular.regular_price) as int64)
            as day_percent_of_regular,
        cast(round(100 * with_the_day.price / with_the_day.price_of_the_day) as int64)
            as percent_of_day_price
    from with_the_day
    inner join {{ ref('int_regular_prices') }} as regular
        on with_the_day.article_id = regular.article_id
)

select
    article_id,
    sales_channel_id,
    purchase_date,
    week_start,
    first_week,
    weeks_on_sale,
    price,
    pieces,
    percent_of_regular,
    percent_of_regular <= {{ var('reduced_at_most_percent') }} as is_reduced,
    percent_of_highest <= {{ var('reduced_at_most_percent') }} as is_reduced_by_highest,
    percent_of_early <= {{ var('reduced_at_most_percent') }} as is_reduced_by_early,
    pieces_that_day,
    price_of_the_day,
    day_percent_of_regular <= {{ var('reduced_at_most_percent') }} as day_is_reduced,
    percent_of_day_price > {{ var('reduced_at_most_percent') }}
    and percent_of_day_price < {{ var('above_at_least_percent') }} as is_at_day_price
from compared
