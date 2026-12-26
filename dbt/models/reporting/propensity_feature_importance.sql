-- Step 2.2: what does the best model lean on?
--
-- A model is given 55 numbers about a customer. Which of them does it need? To find out, the
-- values of one input are shuffled among the customers of a week, so that every customer
-- gets the value of somebody else. Then the model puts the customers in a line again. If the
-- top tenth still holds as many buyers, the model did not need that input. If many buyers
-- drop out, it leans on it.
--
-- Several inputs say similar things, such as the pieces and the spend. Shuffle one of them
-- and the model still has the other, so each looks less needed than it is. So each group of
-- inputs is also shuffled as a whole.
--
-- One row for each input and for each group of inputs.
--
--   kind            one input, or a group of inputs
--   input_order     the place in the list: the groups first, then the single inputs
--   input_name      the name of the input or of the group
--   group_name      the group that an input belongs to
--   customer_weeks  the rows this was measured on: scored customers of the selection weeks.
--                   If those are more than a million, every k-th customer is taken.
--   customer_weeks_that_bought              how many of them bought in their week
--   top_tenth_customer_weeks_that_bought    how many buyers the model finds in the top tenth
--                                           of these rows, with nothing shuffled
--   top_tenth_customer_weeks_that_bought_when_shuffled   the same after the shuffling
--   share_of_found_buyers_lost              how many of the found buyers drop out, as a
--                                           share. Around zero: the model does not lean on
--                                           it. It can be slightly below zero by chance.
--
-- This is measured in the selection weeks, with the best model as it stood in the
-- comparison, when it had not learned from these weeks.
--
-- A large share says that the model leans on the input. It does not say that the input
-- makes a customer buy.
select
    kind,
    input_order,
    input_name,
    group_name,
    customer_weeks,
    customer_weeks_that_bought,
    top_tenth_customer_weeks_that_bought,
    top_tenth_customer_weeks_that_bought_when_shuffled,
    (top_tenth_customer_weeks_that_bought - top_tenth_customer_weeks_that_bought_when_shuffled)
    / nullif(top_tenth_customer_weeks_that_bought, 0) as share_of_found_buyers_lost
from {{ source('ml', 'propensity_importance') }}
