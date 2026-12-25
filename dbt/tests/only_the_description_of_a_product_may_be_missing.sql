-- In the products table only the description in words (detail_desc) has missing values. Every
-- other column is filled for every product. If that ever changes, something went wrong when
-- the file was loaded, and this check returns the products concerned.
{% set columns_that_are_always_filled = [
    'article_id',
    'product_code',
    'prod_name',
    'product_type_no',
    'product_type_name',
    'product_group_name',
    'graphical_appearance_no',
    'graphical_appearance_name',
    'colour_group_code',
    'colour_group_name',
    'perceived_colour_value_id',
    'perceived_colour_value_name',
    'perceived_colour_master_id',
    'perceived_colour_master_name',
    'department_no',
    'department_name',
    'index_code',
    'index_name',
    'index_group_no',
    'index_group_name',
    'section_no',
    'section_name',
    'garment_group_no',
    'garment_group_name',
] %}
select article_id
from {{ ref('dim_articles') }}
where
    {% for column in columns_that_are_always_filled -%}
    {{ column }} is null{{ ' or' if not loop.last }}
    {% endfor %}
