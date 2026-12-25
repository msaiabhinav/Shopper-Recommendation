-- The products with proper types. One row is one product in one colour or pattern.
--
-- What changes against the raw table: every column that holds a number becomes a number.
--
--   article_id     The id in the file has ten digits and always starts with 0, for example
--                  0108775015. As a number it is 108775015. Nothing is lost: put the 0 back in
--                  front and it is the id of the file again. A check makes sure that every id
--                  has that form (tests/raw_article_ids_have_ten_digits.sql).
--   product_code   The first seven digits of the id, as a number. Products that share a code
--                  are versions of one design.
--
-- The names and the description stay as they are.
select
    cast(article_id as int64) as article_id,
    cast(product_code as int64) as product_code,
    prod_name,
    cast(product_type_no as int64) as product_type_no,
    product_type_name,
    product_group_name,
    cast(graphical_appearance_no as int64) as graphical_appearance_no,
    graphical_appearance_name,
    cast(colour_group_code as int64) as colour_group_code,
    colour_group_name,
    cast(perceived_colour_value_id as int64) as perceived_colour_value_id,
    perceived_colour_value_name,
    cast(perceived_colour_master_id as int64) as perceived_colour_master_id,
    perceived_colour_master_name,
    cast(department_no as int64) as department_no,
    department_name,
    index_code,
    index_name,
    cast(index_group_no as int64) as index_group_no,
    index_group_name,
    cast(section_no as int64) as section_no,
    section_name,
    cast(garment_group_no as int64) as garment_group_no,
    garment_group_name,
    detail_desc
from {{ source('raw', 'articles') }}
