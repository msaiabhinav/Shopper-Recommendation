-- The clean tables store a product id as a number. That is only safe while every id in the
-- file has ten characters and starts with 0. Then the number can always be turned back into
-- the id: put the 0 in front again.
--
-- This check returns the products whose id has another form. It passes when there are none.
select article_id
from {{ source('raw', 'articles') }}
where length(article_id) != 10
    or substr(article_id, 1, 1) != '0'
