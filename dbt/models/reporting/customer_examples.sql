-- Stage 4, step 4.3: the example customers, one row each.
--
-- The design asks for a small fixed set of example customers under neutral labels, each
-- with the products that the project would show them and a short summary of what they
-- bought before. This table is the summary, and customer_example_lists holds their ranked
-- lists.
--
-- An example is a single customer. So this table and customer_example_lists are the only
-- result tables that are not tables of totals. What limits them: at most one customer from
-- each of the groups named in "example_groups" of dbt_project.yml, picked by a fixed draw
-- that looks at nothing they bought (int_example_customers). No customer number, no id, no
-- age, no postal code, no date of a purchase and no price is shown, and no row of the
-- purchases. The label says nothing about the customer.
--
--   example_order                 1, 2, 3, ... in the order of the groups
--   example_label                 the neutral label: "Customer A", "Customer B", ...
--   group_order, customer_group   the customer's group of step 2B.1, on the first day of
--                                 the week of the list
--   week_start                    the week of the list: the first live week. It is the
--                                 same for every example.
--   weeks_with_a_purchase_before  in how many of the 52 weeks before that week the
--                                 customer bought. Step 2B.1 sorts by this number.
--   products_bought_before        how many different products the customer bought in
--                                 those 52 weeks
--   products_bought_in_the_week   how many different products the customer bought in the
--                                 week of the list
--   best_seller_hits              how many of those stood on the best-seller list
--   buy_again_hits                how many of them stood on the customer's "Buy again" list
--   ranked_list_hits              how many of them stood on the customer's ranked list
--
-- An example is one customer in one week. It shows what a list looks like. It is no
-- evidence of how good the lists are: the tables whose names start with "judged_lists"
-- hold that, for all buyers.
with examples as (
    select
        example_order,
        group_order,
        customer_key,
        week_start,
        bought_products
    from {{ ref('int_example_customers') }}
),

bought_before as (
    select
        examples.example_order,
        count(*) as products_bought_before
    from examples
    inner join {{ ref('int_judged_own_products') }} as own_products
        on examples.customer_key = own_products.customer_key
        and examples.week_start = own_products.week_start
    group by examples.example_order
),

found as (
    select
        examples.example_order,
        sum(case when results.list_order = 1 then results.products_found else 0 end)
            as best_seller_hits,
        sum(case when results.list_order = 2 then results.products_found else 0 end)
            as buy_again_hits,
        sum(case when results.list_order = 3 then results.products_found else 0 end)
            as ranked_list_hits
    from examples
    inner join {{ ref('int_judged_list_results') }} as results
        on examples.customer_key = results.customer_key
        and examples.week_start = results.week_start
    group by examples.example_order
)

select
    examples.example_order,
    {{ example_label('examples.example_order') }} as example_label,
    examples.group_order,
    {{ customer_group_name('examples.group_order') }} as customer_group,
    examples.week_start,
    customer_groups.weeks_with_purchase_last_52 as weeks_with_a_purchase_before,
    coalesce(bought_before.products_bought_before, 0) as products_bought_before,
    examples.bought_products as products_bought_in_the_week,
    coalesce(found.best_seller_hits, 0) as best_seller_hits,
    coalesce(found.buy_again_hits, 0) as buy_again_hits,
    coalesce(found.ranked_list_hits, 0) as ranked_list_hits
from examples
inner join {{ ref('dim_customer_groups') }} as customer_groups
    on examples.customer_key = customer_groups.customer_key
left join bought_before
    on examples.example_order = bought_before.example_order
left join found
    on examples.example_order = found.example_order
