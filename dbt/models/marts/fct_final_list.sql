-- The final list (step 5.1): one row for each customer for the week from 23 Sep 2020, the
-- first week after the data ends. It brings the three answers of the project together for
-- one customer: how likely they are to buy, which twelve products to show them, and how
-- strongly their purchases speak for a discount.
--
-- Who is on it: every customer who bought at least one piece in the 52 weeks before the
-- week (int_final_list_customers). Everything in a row comes from purchases before
-- 23 Sep 2020. The data ends on 22 Sep 2020, so nobody can ever check this list against
-- what happened in its week. What is known about how well each part works comes from the
-- 12 live weeks before (steps 2.3, 4.3 and 3.3).
--
-- This table stores facts only:
--
--   week_start                    the week of the list, and its cut-off date
--   customer_key                  the customer
--   group_order                   the customer group on 23 Sep 2020, by the rules of
--                                 step 2B.1 (dim_customer_moves, the later day)
--   weeks_with_purchase_last_52   in how many of the 52 weeks before the customer bought
--   different_products_last_52    how many different products the customer bought in them
--   pieces_last_52                how many pieces
--   reduced_pieces_last_52        how many of the pieces cost 95 percent or less of the
--                                 regular price that their product had on 23 Sep 2020
--   place_by_the_model            the place in the order of the purchase model: 1 for the
--                                 customer who is most likely to buy in the week. Two
--                                 customers with the same score stand in the order of
--                                 their customer numbers, as in step 2.2.
--   in_top_tenth                  true for the first ten of 100 equal parts of that
--                                 order, the "top tenth" of steps 2.2 and 2.3
--   part_1                        the first part of the discount score, 0 to 100: how
--                                 unlikely the customer is to buy on their own
--   part_2                        the second part, 0 to 100: how much of what the customer
--                                 bought was bought at a reduced price
--   products_on_the_list          how many products the customer's list holds, 12 as a rule
--   sources                       where each product of the list comes from, one digit for
--                                 each place in the order of the places: 1 bought before,
--                                 2 bought together, 3 best-sellers
--
-- What follows from the two parts is not stored: the discount score, the yes or no, the
-- note, the word for the chance of buying and "how much we know". The view final_list
-- works them out from this table when it is read. So a change to the score, or leaving the
-- yes or no out, changes that view and leaves this table as it is.
--
-- The two parts follow the rules of step 3.3 without a change (fct_discount_scores.sql has
-- them in full). Part 1 is 100 times the customers of the list whom the model puts above
-- this one, divided by all others, rounded down. Customers with the same score share a
-- part 1. Part 2 is the share of reduced pieces, pulled towards the share of all customers
-- of the list as if the customer had bought ten pieces more at that share, rounded down.
--
-- The twelve products themselves are in ml.final_recommendations, which the job of the
-- products of the final list wrote. The view final_list_products shows them by name.
--
-- A customer is a number here, never a name or an id, and nothing public reads this table.

with customers as (
    select
        week_start,
        customer_key,
        weeks_with_purchase_last_52
    from {{ ref('int_final_list_customers') }}
),

-- The order of the purchase model. The job wrote one score for each customer of the list.
in_order as (
    select
        week_start,
        customer_key,
        row_number() over (
            partition by week_start
            order by score_in_millionths desc, customer_key
        ) as place_by_the_model,
        -- 100 equal parts of the line, as int_live_customers_in_order cuts it.
        ntile(100) over (
            partition by week_start
            order by score_in_millionths desc, customer_key
        ) as part_of_the_line,
        -- How many customers have a higher score. Customers with the same score share it.
        rank() over (
            partition by week_start
            order by score_in_millionths desc
        ) - 1 as customers_above,
        count(*) over (partition by week_start) as scored_customers
    from {{ source('ml', 'final_scores') }}
),

-- What each customer bought in the 52 weeks before the week, and how much of it at a
-- reduced price.
pieces_before as (
    select
        weeks.week_start,
        purchases.customer_key,
        count(*) as pieces_last_52,
        count(distinct purchases.article_id) as different_products_last_52,
        sum(
            case
                when
                    cast(round(100 * purchases.price / regular.regular_price) as int64)
                    <= {{ var('reduced_at_most_percent') }}
                    then 1
                else 0
            end
        ) as reduced_pieces_last_52
    from {{ ref('int_final_list_weeks') }} as weeks
    inner join {{ ref('fct_purchases') }} as purchases
        -- Only purchases before the cut-off date ...
        on purchases.week_start < weeks.week_start
        -- ... and not more than 52 weeks before it.
        and purchases.week_start >= weeks.week_start - {{ 7 * 52 }}
    inner join {{ ref('int_final_regular_prices') }} as regular
        on weeks.week_start = regular.week_start
        and purchases.article_id = regular.article_id
    group by weeks.week_start, purchases.customer_key
),

-- The pieces of all customers of the list together: part 2 is pulled towards their share.
all_together as (
    select
        week_start,
        sum(pieces_last_52) as pieces_of_all,
        sum(reduced_pieces_last_52) as reduced_pieces_of_all
    from pieces_before
    group by week_start
),

-- Which products each customer bought in the 52 weeks before the week: the first source.
bought_before as (
    select distinct
        weeks.week_start,
        purchases.customer_key,
        purchases.article_id
    from {{ ref('int_final_list_weeks') }} as weeks
    inner join {{ ref('fct_purchases') }} as purchases
        on purchases.week_start < weeks.week_start
        and purchases.week_start >= weeks.week_start - {{ 7 * var('buy_again_weeks') }}
),

-- Where the product at each place of a list comes from, by the rule of step 4.2
-- (dbt/macros/names_of_the_ranked_lists.sql).
places_with_sources as (
    select
        places.week_start,
        places.customer_key,
        places.place,
        case
            when bought_before.article_id is not null then 1
            when best_sellers.article_id is not null then 3
            else 2
        end as source_order
    from {{ ref('int_final_list_places') }} as places
    left join bought_before
        on places.week_start = bought_before.week_start
        and places.customer_key = bought_before.customer_key
        and places.article_id = bought_before.article_id
    left join {{ ref('fct_final_best_sellers') }} as best_sellers
        on places.week_start = best_sellers.week_start
        and places.article_id = best_sellers.article_id
),

sources_of_a_list as (
    select
        week_start,
        customer_key,
        count(*) as products_on_the_list,
        string_agg(cast(source_order as string), '' order by place) as sources
    from places_with_sources
    group by week_start, customer_key
)

select
    customers.week_start,
    customers.customer_key,
    moves.later_group_order as group_order,
    customers.weeks_with_purchase_last_52,
    coalesce(pieces_before.different_products_last_52, 0) as different_products_last_52,
    coalesce(pieces_before.pieces_last_52, 0) as pieces_last_52,
    coalesce(pieces_before.reduced_pieces_last_52, 0) as reduced_pieces_last_52,
    in_order.place_by_the_model,
    in_order.part_of_the_line <= 10 as in_top_tenth,
    case
        when in_order.scored_customers > 1
            then
                cast(
                    floor(100 * in_order.customers_above / (in_order.scored_customers - 1))
                    as int64
                )
        when in_order.scored_customers = 1 then 0
    end as part_1,
    coalesce(
        cast(
            floor(
                100 * (
                    coalesce(pieces_before.reduced_pieces_last_52, 0)
                    * all_together.pieces_of_all
                    + {{ var('discount_pull_pieces') }} * all_together.reduced_pieces_of_all
                )
                / nullif(
                    (coalesce(pieces_before.pieces_last_52, 0) + {{ var('discount_pull_pieces') }})
                    * all_together.pieces_of_all,
                    0
                )
            ) as int64
        ),
        0
    ) as part_2,
    coalesce(sources_of_a_list.products_on_the_list, 0) as products_on_the_list,
    coalesce(sources_of_a_list.sources, '') as sources
from customers
left join in_order
    on customers.week_start = in_order.week_start
    and customers.customer_key = in_order.customer_key
left join pieces_before
    on customers.week_start = pieces_before.week_start
    and customers.customer_key = pieces_before.customer_key
left join all_together
    on customers.week_start = all_together.week_start
left join {{ ref('dim_customer_moves') }} as moves
    on customers.customer_key = moves.customer_key
    -- The later day of the moves is the first day of the week of the list.
    and customers.week_start = moves.later_day
left join sources_of_a_list
    on customers.week_start = sources_of_a_list.week_start
    and customers.customer_key = sources_of_a_list.customer_key
