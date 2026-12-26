-- The design asks for this check: it fails the build if a feature uses a purchase from its
-- cut-off date or later.
--
-- How it works. For every customer and every week that is predicted, the purchases are
-- counted a second time, and in another way than features_customer_week counts them. That
-- table adds up whole weeks from fct_customer_week. This check goes back to the single
-- purchases in fct_purchases and takes them day by day: every purchase from 364 days before
-- the cut-off date up to the day before it, and no other. From those it works out
--
--   the pieces, the shopping days and the spend of the 52 weeks, and
--   the last day with a purchase.
--
-- The check returns every customer and week for which the features say something else, and
-- every row that only one of the two counts has. A customer who bought nothing in those 364
-- days must have no row, and everybody else must have one.
--
-- Why this guards every feature. All features of a row are added up from the same weeks of
-- purchases. If one of those weeks lay on the cut-off date or after it, its pieces would be
-- in pieces_last_52 as well, and its days would move the last purchase. Both would differ
-- from the count made here. A test on made-up rows guards the single features a second way:
-- it removes every purchase from a cut-off date on and makes sure that no feature up to
-- that week changes (tests/test_target_and_features.py).
--
-- The weeks that are predicted are read here from the purchases themselves: the weeks that
-- start in the last 364 days of the data.
{%- set day_after_the_data -%}
    (cast('{{ var("last_day_of_data") }}' as date) + 1)
{%- endset %}

with weeks as (
    select distinct week_start
    from {{ ref('fct_purchases') }}
    where week_start >= {{ day_after_the_data }} - 364
),

shopping_days as (
    select
        customer_key,
        purchase_date,
        count(*) as pieces,
        sum(cast(round(price * 1000000000) as int64)) as spend_in_billionths
    from {{ ref('fct_purchases') }}
    group by customer_key, purchase_date
),

counted_again as (
    select
        shopping_days.customer_key,
        weeks.week_start,
        count(*) as shopping_days,
        sum(shopping_days.pieces) as pieces,
        sum(shopping_days.spend_in_billionths) as spend_in_billionths,
        max(shopping_days.purchase_date) as last_purchase_date
    from shopping_days
    inner join weeks
        on shopping_days.purchase_date < weeks.week_start
        and shopping_days.purchase_date >= weeks.week_start - 364
    group by shopping_days.customer_key, weeks.week_start
)

select
    coalesce(features.customer_key, counted_again.customer_key) as customer_key,
    coalesce(features.week_start, counted_again.week_start) as week_start
from {{ ref('features_customer_week') }} as features
full outer join counted_again
    on features.customer_key = counted_again.customer_key
    and features.week_start = counted_again.week_start
where features.customer_key is null
    or counted_again.customer_key is null
    or features.pieces_last_52 != counted_again.pieces
    or features.shopping_days_last_52 != counted_again.shopping_days
    or features.spend_in_billionths_last_52 != counted_again.spend_in_billionths
    or features.days_since_last_purchase
    != {{ dbt.datediff('counted_again.last_purchase_date', 'counted_again.week_start', 'day') }}
