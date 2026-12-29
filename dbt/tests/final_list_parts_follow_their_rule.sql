-- The second part of the discount score and the customer group of the final list
-- (fct_final_list, step 5.1) follow their rules. The check is modelled on
-- discount_scores_follow_their_rule of step 3.3 and returns a row if
--
--   the pieces cannot be right: nobody on the list bought no piece, more reduced pieces
--     than pieces, more different products than pieces, or a week count outside 1 to 52,
--   part 2 is not between 0 and 100,
--   part 2 does not follow its rule: 100 times (reduced pieces + 10 times the average
--     share), divided by (pieces + 10), rounded down, where the average share is that of
--     all customers of the list. It is counted here without a division, or
--   the group is not the one that the rules of step 2B.1 give the customer on the first
--     day of the week of the list (dim_customer_moves, the later day).
--
-- final_list_follows_the_order_of_the_model looks at part 1, and
-- final_list_counts_only_earlier_purchases counts the pieces again.
{%- set pull = var('discount_pull_pieces') %}

with found as (
    select
        week_start,
        customer_key,
        group_order,
        weeks_with_purchase_last_52,
        different_products_last_52,
        pieces_last_52 as pieces,
        reduced_pieces_last_52 as reduced_pieces,
        part_2
    from {{ ref('fct_final_list') }}
),

all_together as (
    select
        week_start,
        sum(pieces) as pieces_of_all,
        sum(reduced_pieces) as reduced_pieces_of_all
    from found
    group by week_start
),

side_by_side as (
    select
        found.*,
        moves.later_group_order,
        100 * (
            found.reduced_pieces * all_together.pieces_of_all
            + {{ pull }} * all_together.reduced_pieces_of_all
        ) as top_of_part_2,
        (found.pieces + {{ pull }}) * all_together.pieces_of_all as bottom_of_part_2
    from found
    inner join all_together
        on found.week_start = all_together.week_start
    left join {{ ref('dim_customer_moves') }} as moves
        on found.customer_key = moves.customer_key
        and found.week_start = moves.later_day
),

judged as (
    select
        week_start,
        customer_key,
        case
            when
                pieces < 1
                or reduced_pieces < 0
                or reduced_pieces > pieces
                or different_products_last_52 < 1
                or different_products_last_52 > pieces
                or weeks_with_purchase_last_52 < 1
                or weeks_with_purchase_last_52 > 52
                or weeks_with_purchase_last_52 > pieces
                then 'the pieces cannot be right'
            when part_2 < 0 or part_2 > 100 then 'part 2 is not between 0 and 100'
            when
                part_2 * bottom_of_part_2 > top_of_part_2
                or (part_2 + 1) * bottom_of_part_2 <= top_of_part_2
                then 'part 2 does not follow its rule'
            when later_group_order is null or group_order != later_group_order
                then 'the group is not the group of the customer on the first day of the week'
        end as what_is_wrong
    from side_by_side
)

select
    week_start,
    customer_key,
    what_is_wrong
from judged
where what_is_wrong is not null
