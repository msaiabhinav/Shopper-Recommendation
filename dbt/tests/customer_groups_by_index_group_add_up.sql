-- customer_groups_by_index_group says what each customer group bought in the 52 weeks before
-- the day of the groups, by index group. This check returns a row for everything that cannot
-- be right:
--
--   the table does not have exactly one row for every pair of an index group of the
--   products and one of the six customer groups that bought in those weeks, or a name is
--   not the name of its number
--   a count of 1 to 9 customers is shown, or a row has some of its figures and not all
--   more customers of a group bought from an index group than the group has
--   a share is not its figure divided by the customers, or by the pieces, of the customer
--   group in customer_groups
--   the index groups of a customer group do not add up to the pieces of that group in
--   customer_groups
--   the customer groups of an index group do not add up to the pieces of that index group
--   that were sold in the 52 weeks, counted here straight from the purchases
--
-- The last two are asked only where every row is shown.
with buying_groups as (
    select group_order
    from (
        {{ all_customer_groups() }}
    ) as all_groups
    -- 7 is "Gone" and 8 is "No purchase yet".
    where group_order <= 6
),

index_groups as (
    select distinct index_group_name
    from {{ ref('dim_articles') }}
),

expected as (
    select
        buying_groups.group_order,
        index_groups.index_group_name
    from buying_groups
    cross join index_groups
),

found as (
    select
        group_order,
        index_group_name,
        count(*) as how_often,
        min(customer_group) as customer_group,
        min(customers) as customers,
        min(share_of_group_customers) as share_of_group_customers,
        min(pieces_last_52) as pieces_last_52,
        min(share_of_group_pieces) as share_of_group_pieces
    from {{ ref('customer_groups_by_index_group') }}
    group by group_order, index_group_name
),

by_customer_group as (
    select
        group_order,
        sum(case when pieces_last_52 is null then 1 else 0 end) as rows_not_shown,
        sum(pieces_last_52) as pieces_last_52
    from {{ ref('customer_groups_by_index_group') }}
    group by group_order
),

by_index_group as (
    select
        index_group_name,
        sum(case when pieces_last_52 is null then 1 else 0 end) as rows_not_shown,
        sum(pieces_last_52) as pieces_last_52
    from {{ ref('customer_groups_by_index_group') }}
    group by index_group_name
),

-- The pieces of each index group that were sold in the 52 weeks, whoever bought them.
sold as (
    select
        articles.index_group_name,
        count(*) as pieces_last_52
    from {{ ref('fct_purchases') }} as purchases
    inner join {{ ref('dim_articles') }} as articles
        on purchases.article_id = articles.article_id
    where
        purchases.purchase_date < {{ day_of_the_groups() }}
        and purchases.purchase_date >= {{ day_of_the_groups() }} - {{ 7 * 52 }}
    group by articles.index_group_name
)

select 'a pair of a customer group and an index group is missing, twice or wrong'
    as what_is_wrong
from expected
full outer join found
    on expected.group_order = found.group_order
    and expected.index_group_name = found.index_group_name
left join {{ ref('customer_groups') }} as all_of_them
    on expected.group_order = all_of_them.group_order
where expected.group_order is null
    or found.group_order is null
    or found.how_often != 1
    or found.customer_group is null
    or found.customer_group != {{ customer_group_name('expected.group_order') }}
    or (found.customers > 0 and found.customers < {{ var('smallest_group') }})
    -- A row is shown with its customers and its pieces, or with neither of them.
    or (found.customers is null) != (found.pieces_last_52 is null)
    or (
        found.customers is null
        and (
            found.share_of_group_customers is not null
            or found.share_of_group_pieces is not null
        )
    )
    or found.pieces_last_52 < found.customers
    or (found.customers = 0 and found.pieces_last_52 != 0)
    or found.customers > all_of_them.customers
    -- A customer group without customers, or without pieces, has no shares.
    or (
        found.customers is not null
        and all_of_them.customers > 0
        and (
            found.share_of_group_customers is null
            or abs(
                found.share_of_group_customers
                - found.customers / nullif(all_of_them.customers, 0)
            ) > 0.000000001
        )
    )
    or (
        found.pieces_last_52 is not null
        and all_of_them.pieces_last_52 > 0
        and (
            found.share_of_group_pieces is null
            or abs(
                found.share_of_group_pieces
                - found.pieces_last_52 / nullif(all_of_them.pieces_last_52, 0)
            ) > 0.000000001
        )
    )

union all

select 'the index groups of a customer group do not add up to its pieces' as what_is_wrong
from by_customer_group
left join {{ ref('customer_groups') }} as all_of_them
    on by_customer_group.group_order = all_of_them.group_order
where by_customer_group.rows_not_shown = 0
    and all_of_them.pieces_last_52 is not null
    and by_customer_group.pieces_last_52 != all_of_them.pieces_last_52

union all

select 'the customer groups of an index group do not add up to its pieces' as what_is_wrong
from by_index_group
left join sold
    on by_index_group.index_group_name = sold.index_group_name
where by_index_group.rows_not_shown = 0
    and by_index_group.pieces_last_52 != coalesce(sold.pieces_last_52, 0)
