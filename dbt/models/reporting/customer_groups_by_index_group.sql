-- Stage 2B: what each customer group buys.
--
-- One row per customer group and index group, for the 52 weeks before the day of the groups,
-- 3 Jul 2019 to 30 Jun 2020. The customer groups are those of dim_customer_groups. An index
-- group is H&M's own broadest sorting of its products, such as "Ladieswear" or "Menswear"
-- (dim_articles).
--
-- Only the six groups that bought in those weeks have rows: Frequent, Regular, Occasional,
-- New, Back and Slipping away. "Gone" and "No purchase yet" bought nothing in them, by their
-- rules.
--
--   customers                  how many customers of the customer group bought at least one
--                              piece of the index group in the 52 weeks
--   share_of_group_customers   the same as a share of all customers of the customer group.
--                              A customer can buy from several index groups, so these
--                              shares add up to more than the whole.
--   pieces_last_52             how many pieces of the index group the customer group bought
--   share_of_group_pieces      the same as a share of all pieces that the customer group
--                              bought in the 52 weeks. These shares add up to the whole.
--
-- A row about 1 to 9 customers keeps its names and loses its figures: the smallest group
-- that a result may speak of has ten (the setting "smallest_group" in dbt_project.yml). A
-- row about nobody is shown.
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

bought as (
    select
        purchases.customer_key,
        articles.index_group_name,
        count(*) as pieces
    from {{ ref('fct_purchases') }} as purchases
    inner join {{ ref('dim_articles') }} as articles
        on purchases.article_id = articles.article_id
    where
        purchases.week_start < {{ day_of_the_groups() }}
        and purchases.week_start >= {{ day_of_the_groups() }} - {{ 7 * 52 }}
    group by purchases.customer_key, articles.index_group_name
),

counted as (
    select
        grouped.group_order,
        bought.index_group_name,
        count(*) as customers,
        sum(bought.pieces) as pieces_last_52
    from bought
    inner join {{ ref('dim_customer_groups') }} as grouped
        on bought.customer_key = grouped.customer_key
    group by grouped.group_order, bought.index_group_name
),

sizes as (
    select
        group_order,
        count(*) as customers_of_the_group
    from {{ ref('dim_customer_groups') }}
    group by group_order
),

-- Every pair of a buying group and an index group has a row, also one without a customer.
complete as (
    select
        buying_groups.group_order,
        index_groups.index_group_name,
        coalesce(counted.customers, 0) as customers,
        coalesce(counted.pieces_last_52, 0) as pieces_last_52,
        coalesce(sizes.customers_of_the_group, 0) as customers_of_the_group
    from buying_groups
    cross join index_groups
    left join counted
        on buying_groups.group_order = counted.group_order
        and index_groups.index_group_name = counted.index_group_name
    left join sizes
        on buying_groups.group_order = sizes.group_order
),

with_the_rule as (
    select
        complete.*,
        customers = 0 or customers >= {{ var('smallest_group') }} as is_shown,
        sum(pieces_last_52) over (partition by group_order) as pieces_of_the_group
    from complete
)

select
    group_order,
    {{ customer_group_name('group_order') }} as customer_group,
    index_group_name,
    case when is_shown then customers end as customers,
    case when is_shown then customers / nullif(customers_of_the_group, 0) end
        as share_of_group_customers,
    case when is_shown then pieces_last_52 end as pieces_last_52,
    case when is_shown then pieces_last_52 / nullif(pieces_of_the_group, 0) end
        as share_of_group_pieces
from with_the_rule
