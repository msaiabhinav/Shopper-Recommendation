-- Step 3.3: the scored customers of the live weeks by bands of the discount score.
--
-- One row per band of ten points: "0 to 9", "10 to 19" and so on. The last band, "90 to
-- 100", also holds a score of exactly 100. A row counts customer-weeks: a scored customer
-- in a live week. A customer who has a score in all 12 weeks counts 12 times.
--
--   lowest_score, highest_score   the scores that the band holds
--   answer_is_yes                 true for the bands from 50 on: the answer of the
--                                 discount score is yes ("give a discount") there
--   customer_weeks                how many customer-weeks have a score in the band
--   share_of_customer_weeks       that number divided by all scored customer-weeks
--   customer_weeks_that_bought    in how many of them the customer bought in the week
--   share_that_bought             the second count divided by the first
--
-- The score is high only if the purchase model thinks the customer unlikely to buy. So the
-- share that bought should fall from band to band. That was foreseeable, and it says
-- nothing about whether a discount would work (docs/decisions.md, "Step 3.3").
--
-- A count of 1 to 9 customer-weeks is left empty, together with the share that rests on it
-- (the setting "smallest_group" in dbt_project.yml).
with all_bands as (
    {{ all_discount_bands() }}
),

in_bands as (
    select
        {{ discount_band_order('discount_score') }} as band_order,
        bought
    from {{ ref('int_discount_customer_weeks') }}
),

counted as (
    select
        band_order,
        count(*) as customer_weeks,
        sum(case when bought then 1 else 0 end) as customer_weeks_that_bought
    from in_bands
    group by band_order
),

-- Every band has a row, also one that no customer-week falls into.
complete as (
    select
        all_bands.band_order,
        all_bands.band,
        all_bands.lowest_score,
        all_bands.highest_score,
        coalesce(counted.customer_weeks, 0) as customer_weeks,
        coalesce(counted.customer_weeks_that_bought, 0) as customer_weeks_that_bought
    from all_bands
    left join counted
        on all_bands.band_order = counted.band_order
),

with_the_rule as (
    select
        complete.*,
        sum(customer_weeks) over () as scored_customer_weeks,
        {{ count_may_be_shown('customer_weeks') }} as band_is_shown,
        {{ count_may_be_shown('customer_weeks_that_bought') }} as buyers_are_shown
    from complete
)

select
    band_order,
    band,
    lowest_score,
    highest_score,
    lowest_score >= {{ var('discount_yes_from_score') }} as answer_is_yes,
    case when band_is_shown then customer_weeks end as customer_weeks,
    case when band_is_shown then customer_weeks / nullif(scored_customer_weeks, 0) end
        as share_of_customer_weeks,
    case when band_is_shown and buyers_are_shown then customer_weeks_that_bought end
        as customer_weeks_that_bought,
    case
        when band_is_shown and buyers_are_shown
            then customer_weeks_that_bought / nullif(customer_weeks, 0)
    end as share_that_bought
from with_the_rule
