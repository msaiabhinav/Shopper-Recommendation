-- A product id has ten digits. Its first seven digits are the product code, and the last three
-- number the colours and patterns of that design. As numbers: the id without its last three
-- digits is the code.
--
-- This check returns the products where that is not so. It passes when there are none.
select
    article_id,
    product_code
from {{ ref('dim_articles') }}
where cast(floor(article_id / 1000) as int64) != product_code
