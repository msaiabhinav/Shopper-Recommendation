-- Title: Products (articles)
--
-- One answer row per fact about the products table.
with sold as (
    select distinct article_id
    from {{ source('raw', 'transactions_train') }}
),

totals as (
    select
        count(*) as n_rows,
        count(distinct articles.article_id) as different_ids,
        countif(not coalesce(regexp_contains(articles.article_id, r'^[0-9]+$'), false))
            as ids_not_digits_only,
        min(length(articles.article_id)) as shortest_id,
        max(length(articles.article_id)) as longest_id,
        countif(starts_with(articles.article_id, '0')) as ids_starting_with_zero,
        count(distinct product_code) as product_codes,
        min(length(product_code)) as shortest_product_code,
        max(length(product_code)) as longest_product_code,
        countif(not coalesce(starts_with(articles.article_id, product_code), false))
            as ids_not_starting_with_their_code,
        count(distinct prod_name) as product_names,
        count(distinct product_type_name) as product_types,
        count(distinct product_group_name) as product_groups,
        count(distinct graphical_appearance_name) as appearances,
        count(distinct colour_group_name) as colour_groups,
        count(distinct department_no) as departments,
        count(distinct index_name) as index_names,
        count(distinct index_group_name) as index_groups,
        count(distinct section_name) as sections,
        count(distinct garment_group_name) as garment_groups,
        countif(detail_desc is null) as descriptions_no_value,
        countif(detail_desc = '') as descriptions_empty_text,
        countif(sold.article_id is null) as never_bought
    from {{ source('raw', 'articles') }} as articles
    left join sold on articles.article_id = sold.article_id
)

select
    item.name as fact,
    item.value as value
from totals
cross join
    unnest([
        struct(1 as position, 'Rows' as name, format("%'d", n_rows) as value),
        struct(2, 'Different product ids (article_id)', format("%'d", different_ids)),
        struct(3, 'Ids that are not digits only', format("%'d", ids_not_digits_only)),
        struct(4, 'Shortest id, in characters', format("%'d", shortest_id)),
        struct(5, 'Longest id, in characters', format("%'d", longest_id)),
        struct(6, 'Ids that start with the digit 0', format("%'d", ids_starting_with_zero)),
        struct(7, 'Different product codes (one code, several colours)', format("%'d", product_codes)),
        struct(
            8,
            'Ids that do not start with their product code',
            format("%'d", ids_not_starting_with_their_code)
        ),
        struct(9, 'Different product names', format("%'d", product_names)),
        struct(10, 'Different product types', format("%'d", product_types)),
        struct(11, 'Different product groups', format("%'d", product_groups)),
        struct(12, 'Different patterns (graphical appearance)', format("%'d", appearances)),
        struct(13, 'Different colour groups', format("%'d", colour_groups)),
        struct(14, 'Different departments', format("%'d", departments)),
        struct(15, 'Different index names', format("%'d", index_names)),
        struct(16, 'Different index groups', format("%'d", index_groups)),
        struct(17, 'Different sections', format("%'d", sections)),
        struct(18, 'Different garment groups', format("%'d", garment_groups)),
        struct(19, 'Description: no value (NULL)', format("%'d", descriptions_no_value)),
        struct(20, 'Description: empty text', format("%'d", descriptions_empty_text)),
        struct(21, 'Products never bought in the purchases table', format("%'d", never_bought)),
        struct(22, 'Shortest product code, in characters', format("%'d", shortest_product_code)),
        struct(23, 'Longest product code, in characters', format("%'d", longest_product_code))
    ]) as item
order by item.position
