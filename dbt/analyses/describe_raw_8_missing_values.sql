-- Title: Customers and products: columns with missing values
--
-- One answer row per column that has at least one missing value. A value can be missing in
-- two ways: there is no value at all (NULL), or the value is a text without characters.
-- The purchases table has its own two rows for this in the first table of facts.
with customer_values as (
    select
        column_name,
        value
    from {{ source('raw', 'customers') }}
    unpivot include nulls (
        value for column_name in (
            customer_id, FN, Active, club_member_status, fashion_news_frequency, age, postal_code
        )
    )
),

product_values as (
    select
        column_name,
        value
    from {{ source('raw', 'articles') }}
    unpivot include nulls (
        value for column_name in (
            article_id, product_code, prod_name, product_type_no, product_type_name,
            product_group_name, graphical_appearance_no, graphical_appearance_name,
            colour_group_code, colour_group_name, perceived_colour_value_id,
            perceived_colour_value_name, perceived_colour_master_id,
            perceived_colour_master_name, department_no, department_name, index_code,
            index_name, index_group_no, index_group_name, section_no, section_name,
            garment_group_no, garment_group_name, detail_desc
        )
    )
),

counted as (
    select
        'customers' as table_name,
        column_name,
        count(*) as n_rows,
        countif(value is null) as no_value,
        countif(value = '') as empty_text
    from customer_values
    group by column_name
    union all
    select
        'articles' as table_name,
        column_name,
        count(*) as n_rows,
        countif(value is null) as no_value,
        countif(value = '') as empty_text
    from product_values
    group by column_name
)

select
    table_name,
    column_name,
    format("%'d", no_value) as no_value_null,
    format("%'d", empty_text) as empty_text,
    format('%.2f%%', 100 * (no_value + empty_text) / n_rows) as share_missing
from counted
where no_value + empty_text > 0
order by table_name, no_value + empty_text desc
