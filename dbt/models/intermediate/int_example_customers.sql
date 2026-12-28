-- Stage 4, step 4.3: the example customers. A few single customers whose ranked list a page
-- may show, with the products by name.
--
-- Who can be an example: a customer who bought in the first live week, the week that starts
-- on the day of the customer groups of step 2B.1 (with the settings of dbt_project.yml that
-- is 1 Jul 2020). So the group that is shown next to an example is the group the customer
-- had on the morning of the week of the list. And the example is a buyer, so the page can
-- say whether the list was right.
--
-- How the examples are picked: one from each group that "example_groups" of
-- dbt_project.yml names, by a fixed draw. Every customer gets a code that is worked out
-- from their number and from nothing else (macros/example_customers.sql), and the customer
-- with the lowest code of a group is its example. If two had the same code, the lower
-- number would win. The draw looks at nothing that the customer bought and at nothing that
-- a list found. So an example is not picked because its list looks good. Most buyers have
-- no hit, so most examples will show none.
--
-- One row per example customer:
--
--   example_order     1 for the first group of "example_groups", 2 for the second, ...
--   group_order       the customer's group of step 2B.1
--   customer_key      the customer. Nothing public may show it: the two result tables that
--                     are built from this query show a neutral label in its place.
--   week_start        the week of the list: the first live week
--   bought_products   how many different products the customer bought in that week
--
-- This query is not stored: dbt pastes it into the two result tables of the examples and
-- into their check.
with first_week as (
    select min(week_start) as week_start
    from {{ ref('int_judged_list_weeks') }}
),

example_groups as (
    {{ example_groups() }}
),

in_the_draw as (
    select
        buyers.customer_key,
        buyers.week_start,
        buyers.bought_products,
        example_groups.example_order,
        example_groups.group_order,
        {{ draw_code_of_an_example('buyers.customer_key') }} as draw_code
    from {{ ref('int_judged_list_buyers') }} as buyers
    inner join first_week
        on buyers.week_start = first_week.week_start
    inner join {{ ref('dim_customer_groups') }} as customer_groups
        on buyers.customer_key = customer_groups.customer_key
    inner join example_groups
        on customer_groups.group_order = example_groups.group_order
),

drawn as (
    select
        customer_key,
        week_start,
        bought_products,
        example_order,
        group_order,
        row_number() over (
            partition by example_order
            order by draw_code, customer_key
        ) as place_in_the_draw
    from in_the_draw
)

select
    example_order,
    group_order,
    customer_key,
    week_start,
    bought_products
from drawn
where place_in_the_draw = 1
