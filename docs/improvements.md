# Improvements, only after stage 7

New ideas are collected here while the plan is being built. They are looked at only after
stage 7 is finished.

- A hand-built Tableau or Power BI version of the dashboard.
- Product pictures in the app, if H&M's rules allow.
- The ZOZOTOWN random test as extra proof for "what to show".
- Browsing data (Mercari) or a second retailer (The Complete Journey).
- A second warehouse, such as Snowflake or Databricks.

Noted in step 2.2, when the owner asked for a comparison of many models:

- Settings found by a search. Every model of step 2.2 has fixed settings that were written
  down before it was trained. A search would need weeks of its own to try settings on, apart
  from the selection weeks and the judging weeks.
- Stacking: a further model that learns how much to trust each model of a blend. The blends of
  step 2.2 are plain averages. Stacking would need weeks of its own to learn from as well.
- The neural network in PyTorch, with more layers or with one learned set of numbers for each
  product. The network of step 2.2 is written out in NumPy and sees the same 55 inputs as the
  other models.
- Checking the chances themselves: of the customers who are given a chance of 20 percent, do
  20 percent buy? Step 2.2 only uses the order of the customers.
- Features that step 2.1 left out and the owner can still add: the age and the club status
  from the customer file, the time of the year, and which kinds of products were bought.
- A faster way to read the features from BigQuery (its Storage Read API). The job of step 2.2
  packs the rows into text and reads them through the plain interface.
