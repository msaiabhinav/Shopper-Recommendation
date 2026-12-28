# Improvements, only after stage 7

New ideas are collected here while the plan is being built. They are looked at only after
stage 7 is finished.

- A hand-built Tableau version of the dashboard. A Power BI version stood here as well. Since
  26 Dec 2026 Power BI is the tool of the dashboard itself, on the owner's word.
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

Noted in step 2.3, the replay of the live weeks:

- Training again every week. The model of the replay learned once, from the 40 weeks before
  the live weeks, and then scored all twelve of them. A retailer could let it learn again each
  week from everything up to then. That is twelve trainings in place of one, and a second
  replay to compare with the first.
- How much of the list changes from week to week. A marketing team that writes to the top
  tenth every week wants to know how many of last week's names are on this week's list. The
  scores of all twelve live weeks are stored, so it can be counted without a new model.
- The chances by part of the line. Step 2.3 sets the model's forecast against what happened
  for all scored customers and for the top tenth. The same can be done for each tenth of the
  line, which shows where the chances are too high and where too low.
- Setting the chances right after the fact. If the forecast is off in the same direction week
  after week, a simple correction learned on earlier weeks could bring it into line without
  changing the order of the customers.
- A margin of error for the read-out, worked out by drawing the customers of a week again and
  again by chance. The page of step 2.3 gives none.

Noted in step 2B.1, the customer groups:

- A stricter rule on small counts. The rule of step 1.2 leaves a count of 1 to 9 customers
  empty. It does not look at what can be worked out from the counts that are shown. Where a
  table shows the size of a group and nearly all of its customers, the few that are missing
  follow by subtraction. And where two counts of one column are left empty, their sum follows
  from the total of the column. Both happen once in the tables of step 2B.1, and
  [decisions.md](decisions.md) says where, without the numbers. A stricter rule would leave
  a second figure empty on purpose in such a case. It needs new SQL, a new check and a new
  build, and it is the owner's to decide.
- A margin of error for the shares of the groups, worked out by drawing the customers of a
  group again and again by chance. The page of step 2B.1 gives none, and the share of a small
  group moves more by chance than the share of a large one.
- A day of the groups for which the customer file is known as it stood on that day. The file
  of the data is one list for its whole time, so the group "No purchase yet" also holds
  everybody who first bought after the day of the groups. The data does not say when a
  customer came into the file. With another source that did, the group could hold only the
  customers the retailer knew on that day.

Noted in step 2B.2, the moves between the groups:

- The way a customer takes between the two days. Step 2B.2 sets the group of one day against
  the group of the day a year later. A customer who is Regular on both days may have stayed
  away for months in between. The groups of a day in every quarter would show the way, at
  the price of days with fewer weeks of purchases behind them.
- How much of a fall is to be expected. A group that is picked because its customers bought
  often will on average buy less often in the year after, even if no customer changes. The
  page of step 2B.2 says so and does not measure it. It could be measured inside one year:
  draw the groups from every second week of a year and count the purchases of the weeks in
  between. The customers and the year are then the same, and what is left of the difference
  comes from the picking.
- A second pair of years. The data holds one pair, and its second year has five weeks
  without sales through one of the two sales channels. With more years of data the same
  table could be counted for a pair of ordinary years.
- A margin of error for the shares of the moves, worked out by drawing the customers of a
  group again and again by chance. The page of step 2B.2 gives none.

Noted in step 4.2, the ranked list:

- More sources of products. The three sources of step 4.2 are what a customer bought before,
  what was bought on the same day as those products, and the best-sellers. Only a small part
  of what the buyers went on to buy was among the candidates that these three bring: the page
  of step 4.2 has the share. Other sources could bring more of it: the newest products of the
  departments a customer buys from, what customers of the same age group buy, what a
  customer's next purchase tends to be after a product, and not only what is bought on the
  same day. Each new source is a change of the rules and needs weeks of its own to be tried on.
- Settings found by a search, and a second kind of model. The model of step 4.2 has settings
  that were fixed in advance, and it is compared with no other model. A model that learns the
  order of a customer's candidates directly, and not a yes or no for each candidate, is one
  to try.
- A rule on variety. A ranked list may hold the same design in two colours. A rule could keep
  only the best colour of a design, or spread the list over several kinds of product. Whether
  that finds more buyers or fewer would have to be counted.
- A score that can be read as a chance. The model learns from every candidate that was bought
  and from one in ten of the others, so its number is too high as a chance and is used only
  as an order. It could be set right for that draw and then checked against what was bought.
- Lists for customers who did not buy in the week. Step 4.2 makes a list for every buyer of a
  week, because a list can only be tried on somebody who bought. Whether the lists of the
  customers who stayed away look sensible is a question that hits cannot answer.
