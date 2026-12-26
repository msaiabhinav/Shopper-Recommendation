-- Every row of features has its row of labels, and the other way round. A model is given the
-- features of a customer and a week, and has to predict the label of the same customer and
-- week. A row without its partner could not be used, or would be a customer who is judged
-- without having been scored.
--
-- This check returns every customer and week that is in one of the two tables only, and
-- every label that says neither yes nor no.
select
    coalesce(features.customer_key, labels.customer_key) as customer_key,
    coalesce(features.week_start, labels.week_start) as week_start
from {{ ref('features_customer_week') }} as features
full outer join {{ ref('labels_customer_week') }} as labels
    on features.customer_key = labels.customer_key
    and features.week_start = labels.week_start
where features.customer_key is null
    or labels.customer_key is null
    or labels.bought is null
