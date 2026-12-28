-- The two tables of the example customers (step 4.3) are worked out a second time here, in
-- another way, and compared. customer_examples has one row for each example and
-- customer_example_lists one row for each place of its ranked list.
--
-- The second way. The draw is done without putting the customers in order: the lowest code
-- of each group is looked up, and then the customer who has it. What the customer bought
-- is counted by the day, from the purchases, where the tables count in weeks. And the hits
-- come from int_judged_list_hits_by_the_day, which never builds a simple list.
--
-- The check returns a row for everything that cannot be right:
--
--   an example is missing, or the table has an example that is none: a group of
--   "example_groups" has exactly one example if one of its customers bought in the first
--   live week, and no other group has one
--   the label or the name of the group is wrong, or the week is not the first live week
--   the number of weeks with a purchase is not the one that decided the customer's group
--   the products bought before are not the different products of the 364 days before the
--   week, or the products bought in the week not those of its seven days
--   the hits of a list are not those counted in another way
--   a place of the list is missing, or the table has a place that is none
--   the name, the type or the colour is not the one of the product at that place of the
--   list that the job wrote
--   the source is wrong: "Bought before" if the customer bought the product in the 364
--   days before the week, else "Best-sellers" if it is a best-seller of the week, else
--   "Bought together"
--   a product is marked as bought though the customer did not buy it in the week, or the
--   other way
with first_week as (
    select min(week_start) as week_start
    from {{ ref('int_judged_list_weeks') }}
),

example_groups as (
    {{ example_groups() }}
),

-- Everybody who can be an example, with the code of the draw.
in_the_draw as (
    select
        bought.customer_key,
        bought.week_start,
        example_groups.example_order,
        example_groups.group_order,
        customer_groups.weeks_with_purchase_last_52,
        {{ draw_code_of_an_example('bought.customer_key') }} as draw_code
    from {{ ref('fct_customer_week') }} as bought
    inner join first_week
        on bought.week_start = first_week.week_start
    inner join {{ ref('dim_customer_groups') }} as customer_groups
        on bought.customer_key = customer_groups.customer_key
    inner join example_groups
        on customer_groups.group_order = example_groups.group_order
),

lowest_code as (
    select
        example_order,
        min(draw_code) as draw_code
    from in_the_draw
    group by example_order
),

with_the_lowest_code as (
    select
        in_the_draw.example_order,
        min(in_the_draw.customer_key) as customer_key
    from in_the_draw
    inner join lowest_code
        on in_the_draw.example_order = lowest_code.example_order
        and in_the_draw.draw_code = lowest_code.draw_code
    group by in_the_draw.example_order
),

chosen as (
    select
        in_the_draw.example_order,
        in_the_draw.group_order,
        in_the_draw.customer_key,
        in_the_draw.week_start,
        in_the_draw.weeks_with_purchase_last_52
    from in_the_draw
    inner join with_the_lowest_code
        on in_the_draw.example_order = with_the_lowest_code.example_order
        and in_the_draw.customer_key = with_the_lowest_code.customer_key
),

-- The different products that an example bought in the 364 days before the week.
bought_before as (
    select distinct
        chosen.example_order,
        earlier.article_id
    from chosen
    inner join {{ ref('fct_purchases') }} as earlier
        on chosen.customer_key = earlier.customer_key
        and earlier.purchase_date < chosen.week_start
        and earlier.purchase_date >= chosen.week_start - {{ 7 * var('buy_again_weeks') }}
),

-- The different products that an example bought in the seven days of the week.
bought_in_the_week as (
    select distinct
        chosen.example_order,
        bought.article_id
    from chosen
    inner join {{ ref('fct_purchases') }} as bought
        on chosen.customer_key = bought.customer_key
        and bought.purchase_date >= chosen.week_start
        and bought.purchase_date <= chosen.week_start + 6
),

how_many_before as (
    select
        example_order,
        count(*) as products
    from bought_before
    group by example_order
),

how_many_in_the_week as (
    select
        example_order,
        count(*) as products
    from bought_in_the_week
    group by example_order
),

hits as (
    select
        chosen.example_order,
        sum(case when by_the_day.list_order = 1 then 1 else 0 end) as best_seller_hits,
        sum(case when by_the_day.list_order = 2 then 1 else 0 end) as buy_again_hits,
        sum(case when by_the_day.list_order = 3 then 1 else 0 end) as ranked_list_hits
    from chosen
    inner join {{ ref('int_judged_list_hits_by_the_day') }} as by_the_day
        on chosen.customer_key = by_the_day.customer_key
        and chosen.week_start = by_the_day.week_start
    group by chosen.example_order
),

expected_examples as (
    select
        chosen.example_order,
        chosen.group_order,
        chosen.week_start,
        chosen.weeks_with_purchase_last_52,
        coalesce(how_many_before.products, 0) as products_bought_before,
        coalesce(how_many_in_the_week.products, 0) as products_bought_in_the_week,
        coalesce(hits.best_seller_hits, 0) as best_seller_hits,
        coalesce(hits.buy_again_hits, 0) as buy_again_hits,
        coalesce(hits.ranked_list_hits, 0) as ranked_list_hits
    from chosen
    left join how_many_before
        on chosen.example_order = how_many_before.example_order
    left join how_many_in_the_week
        on chosen.example_order = how_many_in_the_week.example_order
    left join hits
        on chosen.example_order = hits.example_order
),

shown_examples as (
    select
        example_order,
        example_label,
        group_order,
        customer_group,
        week_start,
        weeks_with_a_purchase_before,
        products_bought_before,
        products_bought_in_the_week,
        best_seller_hits,
        buy_again_hits,
        ranked_list_hits
    from {{ ref('customer_examples') }}
),

-- The ranked list of each example, as the job wrote it, with what the product table says.
expected_places as (
    select
        chosen.example_order,
        lists.place,
        trim(articles.prod_name) as product_name,
        trim(articles.product_type_name) as product_type,
        trim(articles.colour_group_name) as colour,
        case
            when bought_before.article_id is not null then 1
            when best_sellers.article_id is not null then 3
            else 2
        end as source_order,
        bought_in_the_week.article_id is not null as was_bought
    from chosen
    inner join {{ ref('int_judged_ranked_lists') }} as lists
        on chosen.customer_key = lists.customer_key
        and chosen.week_start = lists.week_start
    inner join {{ ref('dim_articles') }} as articles
        on lists.article_id = articles.article_id
    left join bought_before
        on chosen.example_order = bought_before.example_order
        and lists.article_id = bought_before.article_id
    left join {{ ref('fct_judged_best_sellers') }} as best_sellers
        on chosen.week_start = best_sellers.week_start
        and lists.article_id = best_sellers.article_id
    left join bought_in_the_week
        on chosen.example_order = bought_in_the_week.example_order
        and lists.article_id = bought_in_the_week.article_id
),

shown_places as (
    select
        example_order,
        example_label,
        place,
        product_name,
        product_type,
        colour,
        source_order,
        source_name,
        was_bought
    from {{ ref('customer_example_lists') }}
)

select
    coalesce(shown_examples.example_order, expected_examples.example_order) as example_order,
    0 as place,
    case
        when shown_examples.example_order is null then 'an example is missing'
        when expected_examples.example_order is null
            then 'the table has an example that is none'
        when
            shown_examples.example_label
            != {{ example_label('expected_examples.example_order') }}
            then 'the label of an example is wrong'
        when
            shown_examples.group_order != expected_examples.group_order
            or shown_examples.customer_group
            != {{ customer_group_name('expected_examples.group_order') }}
            then 'the group of an example is wrong'
        when shown_examples.week_start != expected_examples.week_start
            then 'the week of an example is not the first live week'
        when
            shown_examples.weeks_with_a_purchase_before
            != expected_examples.weeks_with_purchase_last_52
            then 'the weeks with a purchase are not those that decided the group'
        when shown_examples.products_bought_before != expected_examples.products_bought_before
            then 'the products bought before are not those of the 364 days before the week'
        when
            shown_examples.products_bought_in_the_week
            != expected_examples.products_bought_in_the_week
            then 'the products bought in the week are not those of its seven days'
        else 'the hits of a list are not those counted in another way'
    end as what_is_wrong
from shown_examples
full outer join expected_examples
    on shown_examples.example_order = expected_examples.example_order
where shown_examples.example_order is null
    or expected_examples.example_order is null
    or shown_examples.example_label != {{ example_label('expected_examples.example_order') }}
    or shown_examples.group_order != expected_examples.group_order
    or shown_examples.customer_group
    != {{ customer_group_name('expected_examples.group_order') }}
    or shown_examples.week_start != expected_examples.week_start
    or shown_examples.weeks_with_a_purchase_before
    != expected_examples.weeks_with_purchase_last_52
    or shown_examples.products_bought_before != expected_examples.products_bought_before
    or shown_examples.products_bought_in_the_week
    != expected_examples.products_bought_in_the_week
    or shown_examples.best_seller_hits != expected_examples.best_seller_hits
    or shown_examples.buy_again_hits != expected_examples.buy_again_hits
    or shown_examples.ranked_list_hits != expected_examples.ranked_list_hits

union all

select
    coalesce(shown_places.example_order, expected_places.example_order) as example_order,
    coalesce(shown_places.place, expected_places.place) as place,
    case
        when shown_places.example_order is null then 'a place of the list is missing'
        when expected_places.example_order is null then 'the table has a place that is none'
        when shown_places.example_label != {{ example_label('expected_places.example_order') }}
            then 'the label of an example is wrong'
        when
            shown_places.product_name != expected_places.product_name
            or shown_places.product_type != expected_places.product_type
            or shown_places.colour != expected_places.colour
            then 'the name, the type or the colour is not that of the product on the list'
        when
            shown_places.source_order != expected_places.source_order
            or shown_places.source_name != {{ source_name('expected_places.source_order') }}
            then 'the source of a product is wrong'
        else 'a product is marked as bought though it was not, or the other way'
    end as what_is_wrong
from shown_places
full outer join expected_places
    on shown_places.example_order = expected_places.example_order
    and shown_places.place = expected_places.place
where shown_places.example_order is null
    or expected_places.example_order is null
    or shown_places.example_label != {{ example_label('expected_places.example_order') }}
    or shown_places.product_name != expected_places.product_name
    or shown_places.product_type != expected_places.product_type
    or shown_places.colour != expected_places.colour
    or shown_places.source_order != expected_places.source_order
    or shown_places.source_name != {{ source_name('expected_places.source_order') }}
    or shown_places.was_bought != expected_places.was_bought
