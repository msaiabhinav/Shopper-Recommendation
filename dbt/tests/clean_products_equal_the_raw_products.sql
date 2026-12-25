-- dim_articles holds exactly the products of the raw table, with the same values.
--
-- Every product of the raw table is matched with the clean table by its id. A product is
-- returned when it is on one side only, or when any of its other 24 columns differs. With so
-- many columns it is easy to mix two of them up when writing the table. This check would
-- notice.
--
-- The two lists below name the columns. The loop writes one comparison for each of them.
-- "is distinct from" compares like "!=", and also sees a difference when one side is missing.
--
-- The check passes when nothing is returned.
{% set number_columns = [
    'product_code',
    'product_type_no',
    'graphical_appearance_no',
    'colour_group_code',
    'perceived_colour_value_id',
    'perceived_colour_master_id',
    'department_no',
    'index_group_no',
    'section_no',
    'garment_group_no',
] %}
{% set text_columns = [
    'prod_name',
    'product_type_name',
    'product_group_name',
    'graphical_appearance_name',
    'colour_group_name',
    'perceived_colour_value_name',
    'perceived_colour_master_name',
    'department_name',
    'index_code',
    'index_name',
    'index_group_name',
    'section_name',
    'garment_group_name',
    'detail_desc',
] %}
select
    raw_products.article_id as id_in_the_raw_table,
    clean_products.article_id as id_in_the_clean_table
from {{ source('raw', 'articles') }} as raw_products
full outer join {{ ref('dim_articles') }} as clean_products
    on raw_products.article_id = lpad(cast(clean_products.article_id as string), 10, '0')
where raw_products.article_id is null
    or clean_products.article_id is null
    {%- for column in number_columns %}
    or clean_products.{{ column }} is distinct from cast(raw_products.{{ column }} as int64)
    {%- endfor %}
    {%- for column in text_columns %}
    or clean_products.{{ column }} is distinct from raw_products.{{ column }}
    {%- endfor %}
