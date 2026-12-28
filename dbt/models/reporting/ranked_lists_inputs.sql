-- Stage 4, step 4.2: what the model of the ranked list is told, and how much it uses it.
--
-- The model looks at one candidate at a time: a customer, a product and a week. It is told
-- a row of whole numbers about the candidate, all worked out from purchases before the
-- week, and gives back the chance that the customer buys the product in the week. One row
-- for each of those inputs (src/retail/recommend/pipeline.py explains every one).
--
--   input_order, input_name   the input
--   group_order, group_name   the group it belongs to: what the inputs of the group are
--                             about
--   splits                    how often the model split its candidates by this input. The
--                             model is many small trees, and a tree asks one question
--                             after the other. Each question is a split.
--   share_of_splits           that as a share of all splits of the model
--   gain                      how much better the model fitted what it learned from after
--                             the splits on this input, added up and rounded to a whole
--                             number. This is the model's own measure.
--   share_of_gain             that as a share of the gain of all inputs
--
-- A large share says that the model leans on the input. It does not say that the input
-- makes a customer buy. Several inputs say similar things, so the model can use one in
-- place of another, and each of them then looks less needed than it is.
select
    input_order,
    input_name,
    group_order,
    group_name,
    splits,
    splits / nullif(sum(splits) over (), 0) as share_of_splits,
    gain,
    gain / nullif(sum(gain) over (), 0) as share_of_gain
from {{ source('ml', 'recommendation_inputs') }}
