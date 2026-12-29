-- The features of the purchase model for the week of the final list (step 5.1): one row for
-- each customer who bought in the 52 weeks before the week from 23 Sep 2020.
--
-- features_customer_week holds the same 30 features for the 52 weeks of year 2, and it
-- stops there: the week from 23 Sep 2020 lies after the data, so nobody can ever say who
-- bought in it. The final list is made for exactly that week. It needs the features and no
-- answers.
--
-- The features are counted by the same query, word for word. That query lives in a macro
-- (dbt/macros/final_list.sql, features_of_weeks), because features_customer_week is part of
-- what the model comparison of step 2.2 read and is not touched. A test compares the two
-- texts, and the check final_week_features_are_counted_like_the_others compares the two
-- results for the last week of year 2 at every build.
--
-- The job that puts the customers of the list in the order of the purchase model reads this
-- view (src/retail/final_list/order_customers.py). Every feature uses purchases before
-- 23 Sep 2020 only, and the data holds no later one.
--
-- A view stores nothing. It is a saved query that reads fct_customer_week when it is used.
-- A customer is a number here, never a name or an id, and nothing public reads this view.
-- features_customer_week.sql explains each column.

{{ config(materialized='view') }}

{{ features_of_weeks(ref('int_final_list_weeks')) }}
