-- Stage 4, step 4.3: what the model behind the ranked lists of the live weeks is told, and
-- how much it uses it.
--
-- The inputs are the 22 of step 4.2 (ranked_lists_inputs explains the columns, and
-- src/retail/recommend/pipeline.py every input). One row for each of them:
--
--   input_order, input_name   the input
--   group_order, group_name   the group it belongs to: what the inputs of the group are
--                             about
--   splits                    how often the model split its candidates by this input
--   share_of_splits           that as a share of all splits of the model
--   gain                      how much better the model fitted what it learned from after
--                             the splits on this input, added up and rounded to a whole
--                             number. This is the model's own measure.
--   share_of_gain             that as a share of the gain of all inputs
--
-- A large share says that the model leans on the input. It does not say that the input
-- makes a customer buy.
select
    input_order,
    input_name,
    group_order,
    group_name,
    splits,
    splits / nullif(sum(splits) over (), 0) as share_of_splits,
    gain,
    gain / nullif(sum(gain) over (), 0) as share_of_gain
from {{ source('ml', 'replay_recommendation_inputs') }}
