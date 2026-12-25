-- Every purchase has a price above zero. A price of zero or less would be a return, a gift or
-- a fault in the data, and the project would have to decide what to do with it. The data has
-- none, and this check makes sure it stays that way.
select price
from {{ ref('fct_purchases') }}
where price <= 0
