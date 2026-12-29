"""The final list (step 5.1): one row for each customer for the week after the data ends.

The list brings the three answers of the project together for one customer: how likely they
are to buy in the week, which twelve products to show them, and how strongly their purchases
speak for a discount. Two jobs fill it, and dbt does the rest (dbt/models/marts,
fct_final_list.sql).

order_customers.py puts the customers of the list in the order of the purchase model of
stage 2. list_products.py makes twelve products for each of them with the program of
step 4.2. plan.py names the week and what the two models learn from.

docs/decisions.md has the rules under "Step 5.1".
"""
