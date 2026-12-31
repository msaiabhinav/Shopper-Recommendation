# The result tables

Step 1.2 answered ten business questions. The answers are on the
[findings page](findings.md). This page is about what stands behind them: the 14 small tables
that hold the answers, how they are checked, how a number gets from BigQuery onto the findings
page, and what it costs.

Step 1.3 added seven tables of the same kind for the [markdown check](markdown_check.md). They
take the same way onto their page, and they have
[a part of their own](#the-tables-of-the-markdown-check) further down.

Step 2.1 added two more for the page on [the target and the features](target_and_features.md)
of stage 2. [Their part](#the-tables-of-the-target-and-the-features) comes after that.

Step 2.2 added five for the page on [the model comparison](model_comparison.md). They are the
first result tables that dbt cannot work out from the purchases alone: a job that lets models
learn stands in between. [Their part](#the-tables-of-the-model-comparison) explains that.

Step 2.3 added two for the page on [the replay of the live weeks](replay.md). A second job
stands behind them: it lets the best model score the last 12 weeks of the data and only then
reads who bought. [Their part](#the-tables-of-the-replay) comes after that.

Step 2B.1 added four for the page on [the customer groups](customer_groups.md). They need no
job of their own: dbt sorts the customers into eight groups and counts each group.
[Their part](#the-tables-of-the-customer-groups) comes after that.

Step 2B.2 added two for the page on [the moves between the groups](customer_moves.md). dbt
sorts every customer on two days that lie a year apart and counts the customers of every pair
of groups. [Their part](#the-tables-of-the-moves-between-the-groups) comes after that.

Step 4.1 added four for the page on [the two simple lists of products](simple_lists.md). dbt
makes the best-seller list of each week and the list "Buy again" of each buyer, and counts the
products of a list that its customer bought. [Their part](#the-tables-of-the-two-simple-lists)
comes after that.

Step 4.2 added seven for the page on [the ranked list of products](ranked_lists.md). A third
job stands behind them: it gathers products for each buyer from three sources and lets a model
put them in order. dbt then counts the products of a list that its customer bought.
[Their part](#the-tables-of-the-ranked-list) comes after that.

Step 4.3 added ten for the page on [the judgement of the three lists](judged_lists.md). A
fourth job makes the ranked lists of the last 12 weeks of the data, and dbt makes the two
simple lists of those weeks and counts the hits of all three. Eight of the ten hold totals.
Two show six example customers under neutral labels, and they are the only result tables
about single customers. [Their part](#the-tables-of-the-judgement) comes after that.

Step 3.1 added three for the read-out of the voucher test, the real test behind the discount
question. They are the only result tables that are not built from H&M's data: dbt counts the
customers of a test that another shop published. Its page is
[the read-out of the voucher test](voucher_test.md).
[Their part](#the-tables-of-the-voucher-test) comes after that.

Step 3.3 added six for the discount score of H&M's own customers and for its test on the
last 12 weeks of the data. No job stands behind them: dbt works the score out from the
purchases and from the scores of the replay, and counts what the customers with a yes and
those with a no did in each week. [Their part](#the-tables-of-the-discount-score) comes
after that.

Step 5.1 added six for the final list: one row for each customer for the first week after the
data ends, with the three answers of the project side by side. Two more jobs stand behind
them, and the list itself stays in BigQuery: the six tables hold its totals. Its page is
[the final list](final_list.md). [Their part](#the-tables-of-the-final-list) comes after
that.

Step 5.2 added no result table. It set the verdicts of the ten tests that the project had by
then side by side, in two small tables that are made from the saved result tables, for the
dashboard. Two more tests got their rows afterwards, so the tables hold twelve. Their
page is [every test of the project](project_tests.md).
[The part on them](#the-table-of-the-tests) comes after that.

Step 3.2 added six for a yes or no rule for vouchers, tried on the voucher test. A seventh job
stands behind them: it lets models learn on the test which customers respond more with a
voucher than without, and it gives every customer of the test three scores. dbt turns the
scores into a yes or a no and counts what the customers with each answer did. Like the three
tables of step 3.1 they are built from another shop's data, and from nothing of H&M's.
[Their part](#the-tables-of-the-yes-or-no-rule-for-vouchers) comes last.

## What was built

dbt builds one or more small tables for each question, in the dataset `reporting`. A result
table holds totals only. One row is a week, a group of customers or a part of the range. It is
never a customer or a purchase. The two tables of the example customers of step 4.3 are the
one exception, and [their part](#the-tables-of-the-judgement) says how narrow it is.

| Question | Table | One row is | Rows |
| ---: | --- | --- | ---: |
| 1 and 3 | `kpi_weekly` | one week: customers, shopping days, pieces and spend, in total and by sales channel | 105 |
| 2 | `sales_year_on_year` | one quarter, or the whole year: year 2 next to year 1 | 5 |
| 3 | `customers_by_channel_use` | the customers who used only channel 1, only channel 2, or both | 3 |
| 4 | `return_rates` | a length of time: the share of customers who bought again within it | 7 |
| 5 | `spend_by_customer_percentile` | one hundredth of the customers, sorted by spend | 100 |
| 6 | `customers_across_years` | the customers kept, lost or new from year 1 to year 2 | 3 |
| 7 | `customers_by_age_group` | one age group | 9 |
| 8 | `baskets_by_size` | the shopping days with so many pieces | 7 |
| 8 | `baskets_by_channel` | the shopping days in one channel, in the other, or in both | 4 |
| 8 | `baskets_by_channel_and_size` | the two above together | 20 |
| 9 | `sales_by_index_group` | one index group, such as Ladieswear | 5 |
| 9 | `sales_by_product_group` | one product group, such as Shoes | 19 |
| 9 | `sales_by_index_and_product_group` | one index group and one product group together | 61 |
| 10 | `range_newness_weekly` | one week of year 2: how many of its pieces came from new products | 52 |

Built from the full data on 25 Dec 2026 by the job "Build the tables":
[this run](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/51828216966).

The SQL is in `dbt/models/reporting`. Every file starts with a note in plain words on what it
counts and how. `dbt/models/reporting/reporting.yml` describes every column, and BigQuery shows
those descriptions next to the columns. [decisions.md](decisions.md) says why each answer is
counted the way it is.

The dashboard and the weekly brief of the later stages read these tables. They never read the
purchases.

## The tables of the markdown check

Step 1.3 asks whether a reduced price can be read from the prices. Its answer and its charts
are on the page of the [markdown check](markdown_check.md). Seven more tables in `reporting`
hold the numbers. Their names start with `markdown_`.

| Table | One row is | Rows |
| --- | --- | ---: |
| `markdown_price_levels` | the products that were sold at so many different prices | 8 |
| `markdown_depth` | one whole percentage of the regular price, with the pieces that cost so much | 106 |
| `markdown_methods` | one combination of the answers that three ways of finding the regular price give | 5 |
| `markdown_same_day` | the days of a product with so many pieces: did the buyers pay the same? | 6 |
| `markdown_by_weeks_on_sale` | one week in the life of the products first sold in year 2 | 52 |
| `markdown_weekly` | one week of the data: the share of its pieces that were reduced | 105 |
| `markdown_by_channel` | one sales channel | 2 |

Built from the full data on 25 Dec 2026, for the first time by
[this run](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/51862263852).
The rules of the check were pushed before that run started:
[decisions.md](decisions.md) has them.

**Three shared steps that are not stored.** All seven tables need the same three steps first:
the prices that were paid for each product on each day, the regular price of each product, and
the label "reduced" for each price. These steps are the three files in
`dbt/models/intermediate`. dbt does not store them as tables. It pastes their SQL into every
table that uses them. That costs no storage, and it is why a build now reads more data than
before.

**What the tables count.** Pieces, products and product days. A product day is one product in
one sales channel on one day. None of the seven counts customers, and the weekly table is not
split by sales channel, so the week whose split `kpi_weekly` hides stays hidden.

**22 new checks**, 108 in all. They pass on the full data and on the sample.

| What is checked | Checks |
| --- | ---: |
| The key of each table is filled and appears once, and a sales channel is 1 or 2 | 16 |
| Six tables sort every piece that was ever sold into groups, and each adds up to all pieces of the purchases. The products of the price levels add up to all products that were ever sold | 1 |
| Five tables count the reduced pieces, each in another way, and all find the same number. A row is marked as reduced exactly up to the limit | 1 |
| The three ways of finding the regular price fit together: a piece that is reduced against a lower regular price is also reduced against the highest price | 1 |
| The days of a product fit together: the pieces fit the size of the day, a day with one piece has one price, and no figure is larger than the one it is a part of | 1 |
| The weeks are exactly the weeks of `kpi_weekly`, with the same pieces | 1 |
| The weeks of a product's life fit together: week 0 holds every product first sold in year 2, as `range_newness_weekly` counts them, and no later week holds more products | 1 |

The six longer checks are queries in `dbt/tests`, and `tests/test_clean_tables.py` breaks the
rule of each one on purpose to see it fail.

The second calculation in plain Python covers these tables too. It runs on the made-up rows
of step 1.2 and on a second set (`tests/test_markdown_check.py`), built so that a piece sits on
each side of every limit and often right on it: a price at exactly 95 percent of the regular
price, a product day of exactly 10 pieces, a product that sold exactly a tenth of its pieces at
its full price. The made-up rows feed no result.

The answer of the check is not typed either. `src/retail/reports/markdown_check.py` holds the
limits of the four pass lines and works out "yes" or "no" from the saved tables.

## The tables of the target and the features

Stage 2 asks who is likely to buy in the next week. Step 2.1 says what exactly is predicted,
for whom and from which facts about a customer, and takes a first look. The page of
[the target and the features](target_and_features.md) has the words and the charts. Two more
tables in `reporting` hold its numbers. Their names start with `target_`.

| Table | One row is | Rows |
| --- | --- | ---: |
| `target_weekly` | one week that is predicted: how many customers get a score, how many of them bought, and how many of the week's buyers had no score | 52 |
| `target_by_feature_band` | one group of one of three features: how many of its customers bought in the following week | 19 |

Built from the full data on 25 Dec 2026, for the first time by
[this run](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/51875589164).
What is predicted and from which features was pushed before that run started:
[decisions.md](decisions.md#during-stage-2) has the rules.

**Two views that are not stored.** Both tables read `features_customer_week` and
`labels_customer_week` in `marts`. These hold one row for each scored customer in each of the
52 weeks: 50,967,878 rows. They are views, so BigQuery stores nothing for them and works the
rows out from `fct_customer_week` whenever they are read.
[clean_tables.md](clean_tables.md#what-was-built-on-them-next) and [erd.md](erd.md) describe
them.

**What the tables count.** Customers, and customers in a week. So the rule about small groups
applies to every count in them. The smallest count in the two tables is 5,640 customers.

**The live weeks stay empty.** The last 12 weeks of the data are kept for judging the model.
`target_weekly` has a row for each of them and says how many customers get a score, which is
known on the first day of the week. The five columns about what happened in the week are left
empty there. `target_by_feature_band` counts the 40 weeks before them only. A check makes sure
of both.

**18 new checks**, 126 in all. They pass on the full data and on the sample.

| What is checked | Checks |
| --- | ---: |
| The two new columns of `fct_customer_week` are filled, every customer of the two views is in `dim_customers`, and the keys of the two result tables are filled and appear once | 10 |
| Each view has one row for each customer and week, and the two views have the same rows | 3 |
| No feature uses a purchase from its cut-off date on. The pieces, the shopping days, the spend and the last purchase of every row are counted a second time, day by day and straight from the purchases | 1 |
| The features of a row fit together: no shorter stretch of time holds more than a longer one, and every figure stays in its range | 1 |
| The label says "bought" exactly when the customer has a purchase in that week | 1 |
| `target_weekly` adds up to the labels, to the purchases and to `kpi_weekly`, has exactly the 52 weeks of year 2, and is empty where it would say what happened in a live week | 1 |
| The groups of each feature hold every scored customer of the 40 weeks to learn from exactly once | 1 |

The eight longer checks are queries in `dbt/tests`. Two older checks on `fct_customer_week`
were made longer as well, for its two new columns.

**The same tables, worked out twice.** `tests/test_target_and_features.py` works out every
feature, every label and both result tables once more in plain Python, day by day, on made-up
rows that sit on each side of every limit. The same file removes every purchase from a cut-off
date on and makes sure that no feature up to that week changes. It also makes a copy of the
features look ahead on purpose, and both guards have to notice. The made-up rows feed no
result.

## The tables of the model comparison

Step 2.2 compared 13 models and 3 blends of them and tried the best one against a simple rule.
The page of [the model comparison](model_comparison.md) has the words and the charts. Five
more tables in `reporting` hold its numbers. Their names start with `propensity_`, the word of
the design for how likely a customer is to buy.

| Table | One row is | Rows |
| --- | --- | ---: |
| `propensity_contest` | one candidate of the comparison, which is a model, a blend or a simple rule: the buyers it found in its top tenth of the customers over the 8 selection weeks | 18 |
| `propensity_model` | the best model: the weeks it learned from, the weeks it scored, and the versions of the libraries | 1 |
| `propensity_lift_weekly` | one judging week: the buyers that the best model and the two simple rules found in their top tenth | 12 |
| `propensity_lift` | one cut of the line of customers, from the first 1 percent to the whole line, over the 12 judging weeks together | 13 |
| `propensity_feature_importance` | one input of the best model, or one group of inputs: the buyers that the model no longer finds when that input is shuffled among the customers | 63 |

Built from the full data on 26 Dec 2026 by
[this run](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/51977540086).
Which models are compared, how the best one is named and what counts as beating the simple
rule was pushed before that run started: [decisions.md](decisions.md#during-stage-2) has the
rules under "Step 2.2".

**A job stands between the purchases and these tables.** Every other result table is worked
out by dbt, in SQL, from the clean tables. Letting a model learn is not SQL. So the
likely-buyer job (`python -m retail.propensity.compare_models`) reads the features and the
labels, lets the models learn, and writes five tables into the dataset `ml`:

| Table in `ml` | One row is | Rows |
| --- | --- | ---: |
| `propensity_scores` | one scored customer in one judging week: the score that the best model gives | 11,788,455 |
| `propensity_scored_weeks` | one judging week: which model gave the scores and which weeks it had learned from | 12 |
| `propensity_contest` | one candidate in one selection week: the buyers it found in its top tenth | 144 |
| `propensity_importance` | one input or one group of inputs: the buyers found with it shuffled | 63 |
| `propensity_run` | the run: what it read and with which libraries | 1 |

dbt knows these five as a source. It checks them and builds the five result tables from them
and from the clean tables. So a build has three parts since step 2.2: dbt up to the features,
then the job, then dbt for everything that needs the scores.

**What the job never reads.** A live week, and what happened in a judging week. The job gives
every scored customer of a judging week a score. Who bought in that week is counted
afterwards, in SQL, for the best model and for the two simple rules in the same way. A test
takes everything away that the job may not read, and the job has to write the same tables.

**The scores stay in BigQuery.** `ml.propensity_scores` has a row for a customer in a week, so
it is never printed. Only the five tables of totals above are printed and saved.

**What the tables count.** Customer-weeks: a customer who gets a score in a week. So the rule
about small groups applies to every count in them. The smallest count in the five tables is
11,553 customer-weeks.

**No live week.** No row of the five tables is about a live week. A test makes sure of that on
the saved tables, and a check in dbt refuses a score for any week but a judging week.

**The job does nothing when nothing has changed.** It keeps a short code of its own program
with the versions of its libraries, and one of the features and labels it would read. If both
are those of the last run, the stored tables are kept. So a build after a change to a page
does not let the models learn again, and the result stays the result of one run.

**71 new checks**, 197 in all. They pass on the full data and on the sample.

| What is checked | Checks |
| --- | ---: |
| The columns of the five tables that the job writes are filled, each week and each input appears once, every kind is one of the kinds that exist, and every customer with a score is in `dim_customers` | 51 |
| The keys of the five result tables are filled and appear once | 13 |
| Every scored customer of a judging week has exactly one score, and nobody else has one: no live week and no earlier week | 1 |
| The best model had learned only from the weeks before the ones it scored | 1 |
| The job counted the same customers and buyers in the selection weeks as the clean tables hold, and no candidate found more buyers than there are | 1 |
| The job, in Python, and dbt, in SQL, find the same buyers with the two simple rules in every selection week. So a model and a rule are cut in the same way | 1 |
| The best model is the one that the written rule names. The rule is applied a second time, in SQL | 1 |
| The two tables of the judging weeks add up: to the clean tables and to each other | 1 |
| The figures on what the best model leans on fit together | 1 |

The seven longer checks are queries in `dbt/tests`. An older one was made longer as well: the
check that compares the features of a row with each other now covers all 30 features.

**The same tables, worked out twice.** `tests/test_propensity_job.py` runs the whole job on
the test bench, on made-up rows, and works out every table of the job and every result table
once more in plain Python. It takes everything away that the job may not read and expects the
same tables, and it makes sure that the job's log names no result.
`tests/test_propensity_models.py` tests the inputs, the measure, the neural network and every
candidate. The made-up rows feed no result.

## The tables of the replay

Step 2.3 replayed the 12 live weeks, the last weeks of the data: the best model of step 2.2
gave every scored customer a score for each of these weeks, and only then was it read who
bought. The page of [the replay](replay.md) has the words and the charts. Two more tables in
`reporting` hold its numbers.

| Table | One row is | Rows |
| --- | --- | ---: |
| `replay_weekly` | one live week: the buyers that the model and the two simple rules found in their top tenth of the customers, as a share of all buyers and of the buyers with a score, the buyers that the model expected, and what the top tenth bought | 12 |
| `replay_model` | the model of the replay: the weeks it learned from, the weeks it scored, a short code of all its scores, and the versions of the libraries | 1 |

Built from the full data on 26 Dec 2026 by
[this run](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52002484830).
What is replayed, with which model and what counts as holding up was pushed before that run
started: [decisions.md](decisions.md#during-stage-2) has the rules under "Step 2.3".

**A second job stands between the purchases and these tables.** The replay
(`python -m retail.replay.live_weeks`) takes the name of the best model from the tables of
the comparison, lets that model learn from the 40 weeks before the live weeks, and writes
three tables into the dataset `ml`:

| Table in `ml` | One row is | Rows |
| --- | --- | ---: |
| `replay_scores` | one scored customer in one live week: the score that the model gives | 11,832,242 |
| `evaluation_weekly` | one live week and one of the three lines of customers: the customers, the buyers and the buyers in the top tenth, as the job counted them | 36 |
| `replay_run` | the run: what the model learned from, a short code of all the scores, and the libraries | 1 |

dbt knows these three as a source, next to the five of the comparison. It checks them and
builds the two result tables from them and from the clean tables. So a build has four parts
since step 2.3: dbt up to the features, then the comparison of the models, then the replay,
then dbt for everything that needs the scores.

**A score first, then what happened.** The job reads the features of the live weeks without
the answers and gives every score. It works out a short code from all the scores. Only then
does it read who bought. One test takes the answers of the live weeks away, another turns
them round, and the scores have to come out the same to the last digit.

**Counted twice.** The job counts the customers, the buyers and the buyers in the top tenth
in Python and writes them into `evaluation_weekly`. dbt counts the same in SQL, from the
scores and the clean tables, for `replay_weekly`. A check compares the two for each of the
three lines in every live week. So the main figure of stage 2 has a second calculation on the
real data, and not only on made-up rows.

**The scores stay in BigQuery.** `ml.replay_scores` has a row for a customer in a week, so it
is never printed. Only the two tables of totals above are printed and saved.

**What the tables count.** Customers in a week. So the rule about small groups applies to
every count in them. The smallest count in the two tables is 6,373 customers.

**The pages of steps 2.1 and 2.2 still show nothing about what happened in a live week.**
`target_weekly` leaves its columns about that empty, and no table of the model comparison
holds a live week. The live weeks are shown on the page of the replay only.

**The job does nothing when nothing has changed.** It keeps a short code of its own program
with the versions of its libraries, and one of the features, of the answers of the 40 weeks
and of what the last run of the comparison wrote about itself. If both are those of the last
run, the stored tables are kept. The answers of the live weeks are no part of that code: they
decide no score.

**37 new checks**, 234 in all. They pass on the full data and on the sample.

| What is checked | Checks |
| --- | ---: |
| The columns of the three tables that the job writes are filled, every line and every kind is one that exists, and every customer with a score is in `dim_customers` | 29 |
| The keys of the two result tables are filled and appear once | 4 |
| Every scored customer of a live week has exactly one score, and nobody else has one: no judging week and no earlier week | 1 |
| The model learned from exactly the 40 weeks before the live weeks, and it is the model that the comparison named | 1 |
| The job, in Python, and dbt, in SQL, count the same customers, the same buyers and the same buyers in the top tenth, for each of the three lines in every live week | 1 |
| The result tables add up: to the scored customers of step 2.1, and to the buyers, the pieces and the spend of the weekly sales of step 1.2 | 1 |

The four longer checks are queries in `dbt/tests`.

**The same tables, worked out twice.** `tests/test_replay_job.py` runs the replay on the test
bench, on made-up rows, and works out the three tables of the job and the two result tables
once more in plain Python. It marks another model as the best one in the tables of the
comparison, and the replay has to follow. It removes every purchase from the first live week
on, and the scores of that week may not change. And it makes sure that the job's log names no
result and no model. The made-up rows feed no result.

## The tables of the customer groups

Step 2B.1 sorted every customer of the customer file into one of eight groups by plain rules,
as the retailer would have seen them on the morning of 1 Jul 2020, and described each group.
The page of [the customer groups](customer_groups.md) has the words and the charts. Four more
tables in `reporting` hold its numbers.

| Table | One row is | Rows |
| --- | --- | ---: |
| `customer_groups` | one customer group: its customers, what they bought and spent in the 52 weeks before the day of the groups, and how many of them bought in the 12 weeks afterwards | 8 |
| `customer_groups_by_age_group` | one customer group and one age group: the customers | 72 |
| `customer_groups_by_index_group` | one customer group that bought in the 52 weeks, and one index group: the customers who bought from it, and their pieces | 30 |
| `customer_groups_and_the_model` | one customer group in the week from 1 Jul 2020: the customers with a score, those in the top tenth of the model and of the rule "Bought most often", the buyers that the model expected, and the buyers | 8 |

Built from the full data on 26 Dec 2026 by
[this run](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52032611694).
Which groups there are, the four limits, what the profile shows and the check on the groups
were pushed before that run started: [decisions.md](decisions.md#during-stage-2b) has the
rules under "Step 2B.1".

**One table of customers stands behind them.** dbt builds it, and no job stands in between.

| Table in `marts` | One row is | Rows |
| --- | --- | ---: |
| `dim_customer_groups` | one customer of the customer file: the group, and the counts that gave it | 1,371,980 |

It is the only table of this step that is about single customers. So it is never printed, and
nothing public reads it. The four result tables count its rows.
`customer_groups_and_the_model` also reads the scores of the replay, so it is built in the
fourth part of a build, after the two model jobs.

**A group comes from purchases before the day of the groups, and from nothing after.** The
counts that decide a group are the features of stage 2 for the week that starts on that day,
and those hold only purchases from before it. What a group did in the 12 weeks afterwards is
counted in the result tables and decides no group. A check works every customer's group out
a second time, straight from the customer-weeks and not from the features. A test removes
every purchase from the day of the groups on, and no group may change.

**What the tables count.** Customers. So the rule about small groups applies to every count
in them: a count of 1 to 9 customers is left empty, together with the figures that rest on
it, and a group without any customer keeps its row with a count of nobody. The smallest
count in the four tables is 96 customers. Two counts are left empty: how many customers of
the groups New and Back stand in the top tenth of the simple rule.

**What the rule about small groups does not do here.** It looks at each count by itself. It
does not look at what follows from the counts that are shown. Where a table shows the size of
a group, and next to it nearly all of its customers, anyone who subtracts knows how many are
missing. And where two counts of one column are left empty, their sum follows from the total
of the column, though neither count alone. Each happens once in these tables. Neither number
is on any page, and [decisions.md](decisions.md#during-stage-2b) says what was decided about
them.

**The group "No purchase yet" is not a group of people who have not bought yet.** The
customer file is one list for the whole time of the data. So it also holds everybody who
first bought after the day of the groups, and they are in that group. What the group did in
the 12 weeks afterwards says how the file is made up. The page of the step says so next to
the figure.

**40 new checks**, 274 in all. They pass on the full data and on the sample.

| What is checked | Checks |
| --- | ---: |
| The columns of `dim_customer_groups` are filled, every customer is in it once and is a customer of `dim_customers`, and every group is one of the eight | 14 |
| The keys of the four result tables are filled, a group stands once in each table that has one row per group, and every group and every age group is one that exists | 20 |
| Every customer's group, worked out a second time straight from the customer-weeks, from purchases before the day of the groups only | 1 |
| Every customer of the customer file is in exactly one group | 1 |
| Every figure of the table of the groups, counted a second time, and its pieces set against the weekly sales of step 1.2 | 1 |
| The age groups add up to the groups, and to the table of question 7 | 1 |
| The index groups add up to the pieces of each group | 1 |
| The customers are put in line by their scores once more, and the groups are set against the replay of step 2.3 | 1 |

The six longer checks are queries in `dbt/tests`.

**The same tables, worked out twice.** `tests/test_customer_groups.py` builds the tables on
the test bench from made-up customers who buy on days that sit on each side of every limit.
Each of them has their group written next to them in the test. The table of the groups and
the four result tables are worked out once more in plain Python, with the rule on small
groups switched off and switched on. A copy of the table is made to look ahead on purpose,
and the tests have to notice. The made-up rows feed no result.

## The tables of the moves between the groups

Step 2B.2 asks how long the picture of the groups lasts. It sorts every customer of the
customer file twice, by the rules of step 2B.1, on two days that lie a year apart: 25 Sep 2019
and 23 Sep 2020. Two tables in `reporting` hold the totals. The page on [the moves between the
groups](customer_moves.md) is written from them.

| Table | One row is | Rows |
| --- | --- | ---: |
| `customer_moves` | one group of the earlier day and one group of the later day: the customers who were in the one and are in the other, as a count, as a share of the earlier group and as a share of the later group | 48 |
| `customer_moves_by_earlier_group` | one group of the earlier day: its customers, how many of them bought in year 2, and their weeks with a purchase, their pieces and their spend in each of the two years | 6 |

Built from the full data on 27 Dec 2026 by
[this run](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52130591000).
The two days, the groups of each day, what the page reads out and the check on the moves were
pushed before that run started: [decisions.md](decisions.md#during-stage-2b) has the rules
under "Step 2B.2".

**One table of customers stands behind them.** dbt builds it, and no job stands in between.

| Table in `marts` | One row is | Rows |
| --- | --- | ---: |
| `dim_customer_moves` | one customer of the customer file: the group on the earlier day, the group on the later day, and the weeks with a purchase, the pieces and the spend of each of the two years | 1,371,980 |

It is about single customers. So it is never printed, and nothing public reads it. The two
result tables count its rows. All three are built in the first part of a build: they need no
score.

**Each group comes from purchases before its day, and from nothing after.** Both days are
cut-off dates. The table counts the weeks with a purchase in the 52 weeks before each day,
straight from the customer-weeks. A check works both groups of every customer out a second
time, straight from the purchases and in days where the table counts in weeks. A test removes
every purchase from the earlier day on, and no group of the earlier day may change.

**The earlier day has six groups and the later day eight.** The data starts six days before the
52 weeks of the earlier day. The rules need purchases from before the 52 weeks to tell New from
Back, and Gone from "No purchase yet". So each of those two pairs is one group on the earlier
day. That makes 48 pairs of an earlier and a later group, and each has its row.

**What the tables count.** Customers. So the rule about small groups applies to every count in
them: a count of 1 to 9 customers is left empty, together with the figures that rest on it. No
count is left empty. Ten pairs hold nobody, and they are the ten that cannot happen: a customer
who bought in year 1 is neither New nor in "No purchase yet" a year later. Every other count in
the two tables is at least 251 customers. So no number that is not shown can be worked out from
these tables, as it can in two places of the tables of step 2B.1.

**The group "Gone or No purchase yet" says how the customer file is made up.** The customer
file is one list for the whole time of the data. So that group of the earlier day holds
everybody who first bought in year 2. Its shares are no finding about people who have not
bought yet, and the page of the step says so next to the figures.

**34 new checks**, 308 in all. They pass on the full data and on the sample.

| What is checked | Checks |
| --- | ---: |
| The columns of `dim_customer_moves` are filled, every customer is in it once and is a customer of `dim_customers`, and every group of each of the two days is one that exists | 19 |
| The keys of the two result tables are filled, a group of the earlier day stands once in the table that has one row per group, and every number of a group is one that exists | 11 |
| Both groups of every customer and what they bought in each of the two years, worked out a second time straight from the purchases and in days, from purchases before each day only | 1 |
| Every customer of the customer file is in exactly one pair of groups, the 48 pairs add up to the groups, and the ten pairs that cannot happen count nobody | 1 |
| Every figure of the six groups of the earlier day, counted a second time, and its pieces set against the weekly sales of step 1.2 | 1 |
| The moves set against question 6 of step 1.2: the customers who were kept, lost and new from year 1 to year 2, and the customers without any purchase | 1 |

The four longer checks are queries in `dbt/tests`.

**The same tables, worked out twice.** `tests/test_customer_moves.py` builds the tables on the
test bench from made-up customers who buy on days that sit on each side of every limit of each
of the two days. Each of them has their two groups written next to them in the test. The second
calculation of that test, set to the day of step 2B.1, has to give the groups of step 2B.1. The
table of the moves and the two result tables are worked out once more in plain Python, with the
rule on small groups switched off and switched on. A copy of the table is made to look ahead on
purpose, in two ways, and the tests have to notice both. The made-up rows feed no result.

## The tables of the two simple lists

Step 4.1 begins stage 4, which asks what to show each customer. It makes the two simplest
lists of twelve products: the best-sellers of the week before, and "Buy again", the products
that the customer bought before. Both are tried on the customers who bought in each of the
40 weeks from 25 Sep 2019 to 30 Jun 2020. Four tables in `reporting` hold the totals. The page
on [the two simple lists](simple_lists.md) is written from them.

| Table | One row is | Rows |
| --- | --- | ---: |
| `simple_lists` | one of the two lists, over the 40 weeks together: the buyers, the buyers with a hit, the bought products and how many of them stood on the list, the measure of the competition, in how many weeks the list was ahead of the other one, and whether it is the list to beat | 2 |
| `simple_lists_weekly` | one week and one list: the same read-outs for the buyers of that week | 80 |
| `simple_lists_by_own_products` | one list and one number of own products on a buyer's "Buy again" list, from none to twelve: the buyers with that number, and the read-outs for them | 26 |
| `simple_lists_by_place` | one list and one place of the list, from 1 to 12: how many buyers bought the product at that place, and for "Buy again" how many lists held an own product there and how many of those products were bought again | 24 |

Built from the full data on 27 Dec 2026 by
[this run](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52173689840).
The two lists, the weeks, what the page reads out and the check were pushed before that run
started: [decisions.md](decisions.md#during-stage-4) has the rules under "Step 4.1".

**Two tables stand behind them.** dbt builds both, and no job stands in between.

| Table in `marts` | One row is | Rows |
| --- | --- | ---: |
| `fct_best_sellers` | one week and one place: the product at that place of the week's best-seller list, and the pieces it sold in the seven days before the week | 480 |
| `fct_list_hits` | one product that a customer bought in a week and that stood on one of their two lists: the list, the place, and whether it stood there as a product of the customer's own | 483,270 |

`fct_list_hits` is about single customers. So it is never printed, and nothing public reads
it. The four result tables count its rows. All six tables are built in the first part of a
build: they need no score.

**The lists "Buy again" are not stored.** Twelve rows for every buyer of every week would take
more room than the project has left in BigQuery. dbt works the lists out inside its queries,
in five shared steps in `dbt/models/intermediate` that are not stored either, and keeps only
the hits. A check works every hit out a second time without building a list.

**Each list comes from purchases before its week, and from nothing after.** The first day of
a week is the cut-off date of its lists. The best-sellers are counted in the seven days before
that day, and "Buy again" reads the 52 weeks before it. A test changes what is bought from the
first day of a week on, and no list of that week or of an earlier one may change.

**What the tables count.** Buyers: a customer who bought in a week is a buyer of that week,
and over several weeks a customer who bought in three of them counts three times. So the rule
about small groups applies to every count of buyers: a count of 1 to 9 is left empty,
together with the figures that rest on it. No count is left empty. The three columns about
own products are empty in the rows of the best-seller list, because that list has no own
products. Every count of buyers in the four tables is at least 1,647. And no count of 1 to 9
buyers can be worked out by taking one count from another: a test tries every such pair. The
tables also count products, where a product counts once for each buyer who bought it in a
week. The measure of the competition is added up in whole numbers and divided only at the
end, so it comes out the same on every build.

**No product is named.** The tables hold totals. The job that prints them refuses a column
with the name or the number of a product, and that guard stays until step 4.3 shows products
with its example customers.

**43 new checks**, 351 in all. They pass on the full data and on the sample.

| What is checked | Checks |
| --- | ---: |
| The columns of `fct_best_sellers` and `fct_list_hits` are filled, every product is one of `dim_articles` and every customer one of `dim_customers`, and every list and every place is one that exists | 16 |
| The keys of the four result tables are filled, a list stands once in the table that has one row per list, and every list, every number of own products and every place is one that exists | 22 |
| The pieces of every best-seller, counted a second time by the day, each list in its order, and no product outside a list that sold more than its last one | 1 |
| Every hit, worked out a second time without building a list, from purchases before the week only | 1 |
| The weekly table set against the customer-weeks, against the purchases and against the buyers that question 1 of step 1.2 counted | 1 |
| The table of the 40 weeks together and the table by own products set against the hits, and the buyers with an own product against the buyers with a score of step 2.1 | 1 |
| The hits of every place, counted again, and the places of "Buy again" that hold an own product set against the table by own products | 1 |

The five longer checks are queries in `dbt/tests`.

**The same tables, worked out twice.** `tests/test_simple_lists.py` builds the tables on the
test bench from made-up customers who buy on days and in numbers that sit on each side of
every limit: eleven, twelve and thirteen own products, a product bought 364 days before the
week and one bought 365 days before, products that are level at the end of the best-seller
list. Each of them has their list written next to them in the test. Every list, every hit and
the four result tables are worked out once more in plain Python, with the rule on small groups
switched off and switched on. The SQL is made to look ahead on purpose, in two ways, and the
tests have to notice both. The made-up rows feed no result.

## The tables of the ranked list

Step 4.2 builds the first list of stage 4 that takes effort. Products for a customer and a
week come from three sources: what the customer bought before, what other customers bought
on the same day as those products, and the best-sellers of the week. A model puts them in
order, and the first twelve are the list. The ranked list is tried next to the two simple
lists of step 4.1, on the customers who bought in each of the 12 weeks from 8 Apr 2020 to
30 Jun 2020. Seven tables in `reporting` hold the totals. The page on
[the ranked list](ranked_lists.md) is written from them.

| Table | One row is | Rows |
| --- | --- | ---: |
| `ranked_lists` | one of the three lists, over the 12 weeks together: the buyers, the buyers with a hit, the bought products and how many of them stood on the list, the measure of the competition, whether it is the list to beat, and in how many weeks it was ahead of the list to beat | 3 |
| `ranked_lists_weekly` | one week and one list: the same read-outs for the buyers of that week | 36 |
| `ranked_lists_by_own_products` | one list and one number of own products on a buyer's "Buy again" list, from none to twelve: the buyers with that number, and the read-outs for them | 39 |
| `ranked_lists_by_place` | one list and one place of the list, from 1 to 12: how many buyers bought the product at that place | 36 |
| `ranked_lists_by_source` | one source and one place of the ranked list: on how many ranked lists the product at that place comes from the source, and how many of those products were bought | 36 |
| `ranked_lists_inputs` | one of the 22 things that the model is told about a product: its group, how often the model split by it and how much that helped, each as a count and as a share | 22 |
| `ranked_lists_model` | the model and its run: the weeks it learned from, the buyers and the candidates of those weeks, how many candidates were bought, how many it learned from, the weeks and the candidates of the lists, a short code of all lists, and the versions of the libraries | 1 |

Built from the full data on 27 Dec 2026 by
[this run](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52203931645).
The three sources, what the model is told, its settings, the weeks, what the page reads out
and the check were pushed before that run started: [decisions.md](decisions.md#during-stage-4)
has the rules under "Step 4.2".

**A third job stands between the purchases and these tables.** The what-to-show job
(`python -m retail.recommend.rank_products`) gathers the candidates of every buyer, lets a
model learn from the 28 weeks before the weeks of the lists, and keeps the twelve candidates
with the highest score for each buyer. It writes three tables into the dataset `ml`:

| Table in `ml` | One row is | Rows |
| --- | --- | ---: |
| `recommendations` | one buyer of one of the 12 weeks: the twelve products of their ranked list, in order | 946,645 |
| `recommendation_inputs` | one thing that the model is told: how often the model split by it and how much that helped | 22 |
| `recommendation_run` | the run: what the model learned from, how many candidates and lists there were, a short code of all the lists, and the libraries | 1 |

dbt knows these three as a source, next to the eight of the two older jobs. It checks them
and builds the seven result tables from them and from the clean tables. So a build has five
parts since step 4.2: dbt for everything that needs no table of a model job, then the
comparison of the models, then the replay, then the what-to-show job, then dbt for everything
that needs their tables.

**A list first, then what was bought.** The job reads the purchases from before the first day
of the last of the 12 weeks, and for each of the 12 weeks who bought in it. It never reads
what was bought in a week of the lists, and it counts no hit. dbt compares the lists with the
purchases afterwards, in five shared steps in `dbt/models/intermediate` whose names start
with `int_ranked`. They are not stored, and neither is a table of hits: the log of a build
shows the number of rows of every stored table, and the number of hits is a result. A test
changes what is bought from the first day of a week on, and no list of that week or of an
earlier one may change.

**The lists stay in BigQuery.** `ml.recommendations` has a row for a customer in a week, so
it is never printed, and nothing public reads it. Only the seven tables of totals above are
printed and saved. Its number of rows is the buyers of the 12 weeks added up, which the weekly
table of step 4.1 already shows.

**The two simple lists stand in the same tables.** Their rows are those of step 4.1, for
these 12 weeks only: dbt counts them from the hits that step 4.1 stored. So the three lists
are tried on the same buyers by the same read-outs. A check makes sure that the weekly rows
of the two simple lists are the rows of the weekly table of step 4.1. Their figures over the
12 weeks differ from those on the page of step 4.1, which counts all 40 weeks.

**Where a product of a ranked list comes from is counted in SQL.** The job does not write
down which source brought a product. dbt gives each product of a list one source, by one
rule: "Bought before" if the customer bought it in the 52 weeks before the week, else
"Best-sellers" if it is one of the twelve best-sellers of the week, else "Bought together".

**What the tables count.** Buyers: a customer who bought in a week is a buyer of that week,
and over several weeks a customer who bought in three of them counts three times. So the rule
about small groups applies to every count of buyers: a count of 1 to 9 is left empty,
together with the figures that rest on it. No count is left empty. One cell is empty on
purpose: the list to beat has no number of weeks in which it was ahead of itself. Every count
of buyers in the seven tables is at least 1,021. And no count of 1 to 9 buyers can be worked
out by taking one count from another: a test tries every such pair. The tables also count
products, where a product counts once for each buyer who bought it in a week, and candidates,
where a candidate is a product that a source brought for a buyer. The measure of the
competition and the two figures about each input are added up in whole numbers and divided
only at the end, so they come out the same on every build.

**No product is named.** The tables hold totals. The job that prints them refuses a column
with the name or the number of a product, and that guard stays until step 4.3 shows products
with its example customers.

**The job does nothing when nothing has changed.** It keeps a short code of its own program
with the versions of its libraries, and one of the weeks, the products, the purchases and the
buyers that it reads. If both are those of the last run, the stored tables are kept. What was
bought in the last week of the lists and in the live weeks is no part of that code: the job
does not read it.

**74 new checks**, 425 in all. They pass on the full data and on the sample.

| What is checked | Checks |
| --- | ---: |
| The columns of the three tables that the job writes are filled, every input and every group of inputs is one that exists, and every customer with a list is in `dim_customers` | 28 |
| The keys of the seven result tables are filled, a list stands once in the table that has one row per list, and every list, every source, every number of own products and every place is one that exists | 36 |
| Every buyer of one of the 12 weeks has exactly one list, and nobody else has one | 1 |
| A list holds different, known products without a gap, and a list of fewer than twelve holds every best-seller of the week | 1 |
| Every product of a list sold a piece in the 28 days before the week, counted by the day | 1 |
| Every product of a list comes from one of the three sources, which SQL works out a second time from purchases before the week | 1 |
| The model learned from exactly the 28 weeks before the weeks of the lists, the lists are made for exactly the 12 weeks, and the counts of the run fit the buyers and the lists | 1 |
| The 22 inputs are complete, the result table shows what the job wrote, and each share is its figure divided by the total of all inputs | 1 |
| The weekly table, counted again by the day, and its rows for the two simple lists set against the weekly table of step 4.1 | 1 |
| The table of the 12 weeks together and the table by own products set against the weekly table, the list to beat against the one that step 4.1 named, and the buyers with and without an own product against the buyers with and without a score of step 2.1 | 1 |
| The hits of every place of every list, counted again | 1 |
| The source of every product of a ranked list and the products of each source that were bought, counted again, and the three sources of a place set against the lists and against the hits of that place | 1 |

The ten longer checks are queries in `dbt/tests`. One limit is not counted again in SQL: that
a customer gets at most 24 products from "Bought together". The tests of the job count it.

**The same tables, worked out twice.** `tests/test_ranked_lists.py` runs the job on the test
bench, on made-up customers who buy on days and in numbers that sit on each side of every
limit: 24 and 25 own products, a pair of products seen on one shopping day and on two, a
product last sold 28 days before the week and one 29 days before. Each of them has their
candidates written next to them in the test. The whole job is worked out once more in plain
Python, row by row and day by day: every candidate, each of its 22 inputs, what the model
learns from, a second model, and every list. So are the seven result tables, with the rule on
small groups switched off and switched on. The job is made to look a week ahead on purpose,
and the tests and two checks have to notice. And a test makes sure that the log of the job
names no result. The made-up rows feed no result.

## The tables of the judgement

Step 4.3 is the judgement of stage 4. The three lists of steps 4.1 and 4.2 are made for the
customers who bought in each of the 12 live weeks, 1 Jul 2020 to 22 Sep 2020, by their
unchanged rules, and set against what those customers bought in the week. No list of products
had been tried on these weeks before. Ten tables in `reporting` hold the result: eight with
totals, and two that show six example customers. The page on
[the judgement](judged_lists.md) is written from them.

| Table | One row is | Rows |
| --- | --- | ---: |
| `judged_lists` | one of the three lists, over the 12 live weeks together: the buyers, the buyers with a hit, the bought products and how many of them stood on the list, the measure of the competition, whether it is the list to beat, and in how many weeks it was ahead of the list to beat | 3 |
| `judged_lists_weekly` | one live week and one list: the same read-outs for the buyers of that week | 36 |
| `judged_lists_by_own_products` | one list and one number of own products on a buyer's "Buy again" list, from none to twelve: the buyers with that number, and the read-outs for them | 39 |
| `judged_lists_by_group` | one list and one of the eight customer groups of step 2B.1, as of 1 Jul 2020: the buyers of that group, and the read-outs for them | 24 |
| `judged_lists_by_place` | one list and one place of the list, from 1 to 12: how many buyers bought the product at that place | 36 |
| `judged_lists_by_source` | one source and one place of the ranked list: on how many ranked lists the product at that place comes from the source, and how many of those products were bought | 36 |
| `judged_lists_inputs` | one of the 22 things that the model is told about a product: its group, how often the model split by it and how much that helped, each as a count and as a share | 22 |
| `judged_lists_model` | the model and its run: the weeks it learned from, the buyers and the candidates of those weeks, how many candidates were bought, how many it learned from, the weeks and the candidates of the lists, a short code of all lists, and the versions of the libraries | 1 |
| `customer_examples` | one example customer, under a neutral label: the customer group, the week of the list, in how many of the 52 weeks before it the customer bought, how many different products they bought in those weeks and in the week of the list, and how many of those stood on each of the three lists | 6 |
| `customer_example_lists` | one example customer and one place of their ranked list: the name of the product, its type and its colour group, the source it comes from, and whether the customer bought it in the week | 72 |

Built from the full data by
[this run](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52227527376),
which was started late on 27 Dec 2026 and ended on 28 Dec 2026. The weeks, what the model
learns from, the list to beat, what the page reads out, the check and the draw of the
examples were pushed before that run started: [decisions.md](decisions.md#during-stage-4) has
the rules under "Step 4.3".

**A fourth job stands between the purchases and these tables.** The job of the live lists
(`python -m retail.replay.live_lists`) calls the program of step 4.2 with other weeks and
changes none of its files. Its model learns from the 40 weeks before the live weeks, which
the owner chose before the rules were pushed, and it keeps the twelve candidates with the
highest score for each buyer of each live week. It writes three tables into the dataset `ml`:

| Table in `ml` | One row is | Rows |
| --- | --- | ---: |
| `replay_recommendations` | one buyer of one of the 12 live weeks: the twelve products of their ranked list, in order | 917,354 |
| `replay_recommendation_inputs` | one thing that the model is told: how often the model split by it and how much that helped | 22 |
| `replay_recommendation_run` | the run: what the model learned from, how many candidates and lists there were, a short code of all the lists, and the libraries | 1 |

dbt knows these three as a source, next to the eleven of the three older jobs. It checks them
and builds the ten result tables from them and from the clean tables. So a build has six
parts since step 4.3: dbt for everything that needs no table of a model job, then the
comparison of the models, then the replay, then the what-to-show job, then the job of the
live lists, then dbt for everything that needs their tables.

**A list first, then what was bought.** The job reads the purchases from before the first day
of the last live week, and for each live week who bought in it. It never reads what was
bought in the week of a list, and it counts no hit. A list of a live week uses the purchases
of the live weeks before it: on the morning of that week they are the past. dbt makes the two
simple lists of the live weeks by the queries of step 4.1, written once more for these
weeks, and compares all three lists with the purchases afterwards, in ten shared steps in
`dbt/models/intermediate` whose names start with `int_judged`. They are not stored, and
neither is a table of hits: the log of a build shows the number of rows of every stored
table, and the number of hits is a result. One small table is stored in `marts`:
`fct_judged_best_sellers` holds the twelve best-sellers of each live week, 144 rows. A test
changes what is bought from the first day of a live week on, and no list of that week or of
an earlier one may change.

**The lists stay in BigQuery.** `ml.replay_recommendations` has a row for a customer in a
week, so it is never printed, and nothing public reads it. Its number of rows is the buyers of
the 12 live weeks added up, which the weekly table of the replay of step 2.3 already shows.

**The read-out by customer group is new.** Every buyer of a live week is counted under the
group that step 2B.1 gave them on 1 Jul 2020, the first day of the first live week. That day
is a cut-off date for all 12 weeks: no group knows what its customers did in a live week. A
buyer of a later live week keeps that group, so by the last live week it is eleven weeks old.

**Two tables show single customers, and they are the only ones.** Every other result table
of the project holds totals. `customer_examples` and `customer_example_lists` show six
customers, one from each of six customer groups, picked among the buyers of the first live
week by a fixed draw that looks at nothing they bought: the lowest MD5 code of the words
"example customer" and the customer number. A shared step that is not stored,
`int_example_customers`, does the draw. It holds the customer number, so nothing public reads
it. The two result tables carry the label "Customer A" to "Customer F" in its place. They
show no id, nothing from the customer file, no product number, no price and no date.
[decisions.md](decisions.md#during-stage-4) says why the design asks for them and what
protects the customer. The rule on small groups cannot apply to a table about one customer,
and it stays as it is for every table of totals.

**Products are named in one table only.** `customer_example_lists` names the products of the
six ranked lists by name, type and colour group. The job that prints the tables lets a column
with words of the products table through only in a table that the list of the result tables
marks as a table of examples. It still refuses such a column everywhere else, and it refuses
the number of a product everywhere. Two rows of an example's list can show the same three
words: they are two different products, which the products table tells apart by more than
these three things. A check makes sure that no list holds a product twice.

**What the tables count.** Buyers, as in steps 4.1 and 4.2: a customer who bought in a week
is a buyer of that week, and over several weeks a customer who bought in three of them counts
three times. The rule about small groups applies to every count of buyers in the eight tables
of totals: a count of 1 to 9 is left empty, together with the figures that rest on it. No
count is left empty. One cell is empty on purpose: the list to beat has no number of weeks in
which it was ahead of itself. Every count of buyers in the eight tables is at least 779. And
no count of 1 to 9 buyers can be worked out by taking one count from another: a test tries
every such pair. The measure of the competition and the two figures about each input are
added up in whole numbers and divided only at the end, so they come out the same on every
build.

**The job does nothing when nothing has changed.** It keeps a short code of its own program
and of the program of step 4.2 with the versions of its libraries, and one of the weeks, the
products, the purchases and the buyers that it reads. If both are those of the last run, the
stored tables are kept. What was bought in the last live week is no part of that code: the
job does not read it.

**116 new checks**, 541 in all. They pass on the full data and on the sample.

| What is checked | Checks |
| --- | ---: |
| The columns of the three tables that the job writes are filled, every input and every group of inputs is one that exists, and every customer with a list is in `dim_customers` | 28 |
| The columns of `fct_judged_best_sellers` are filled, every place is one that exists, and every product is in `dim_articles` | 6 |
| The keys of the eight tables of totals are filled, a list stands once in the table that has one row per list, and every list, every source, every customer group, every number of own products and every place is one that exists | 42 |
| The columns of the two tables of the examples are filled, every label, group and source is one that exists, and an example and a place of its list stand there once | 25 |
| The best-sellers of each live week, counted again by the day | 1 |
| Every hit of every list, worked out a second time without building a list | 1 |
| Every buyer of a live week has exactly one ranked list, and nobody else has one | 1 |
| A list holds different, known products without a gap, and a list of fewer than twelve holds every best-seller of the week | 1 |
| Every product of a list sold a piece in the 28 days before the week, counted by the day | 1 |
| Every product of a list comes from one of the three sources, which SQL works out a second time from purchases before the week | 1 |
| The model learned from weeks before the live weeks only, and from the weeks that the setting names, the lists are made for exactly the 12 live weeks, and the counts of the run fit the buyers and the lists | 1 |
| The 22 inputs are complete and are those of the model of step 4.2, the result table shows what the job wrote, and each share is its figure divided by the total of all inputs | 1 |
| The weekly table, counted again by the day | 1 |
| The table of the 12 live weeks together and the table by own products set against the weekly table, the list to beat against the one that step 4.1 named, and the buyers with and without an own product against the buyers with and without a score that the replay of step 2.3 counted | 1 |
| The hits of every place of every list, counted again | 1 |
| The source of every product of a ranked list and the products of each source that were bought, counted again, and the three sources of a place set against the lists and against the hits of that place | 1 |
| The table by customer group, counted again, and the day of the groups set against the first day of the first live week | 1 |
| The draw of the examples, done a second time in another way, and every figure, name, source and mark of the two tables of the examples compared | 1 |
| Every product has a name, a type and a colour group that the job that prints the tables lets through | 1 |

The fifteen longer checks are queries in `dbt/tests`.

**The same tables, worked out twice.** `tests/test_judged_lists.py` runs the job on the test
bench. The made-up customers of step 4.2, who buy on each side of every limit of the three
sources and of the filter, buy once more around two live weeks, and two made-up customers of
each of the eight groups buy in the first live week. The second calculation of step 4.2 works
the whole job out once more in plain Python, with the weeks of this step, and so are the ten
result tables, with the rule on small groups switched off and switched on. The draw of the
examples is done a second time with Python's own MD5. The job is made to look a week ahead on
purpose, and the tests and two checks have to notice. A test makes sure that the log of the
job names no result, and another that the tables of the examples show a label and never the
customer. The made-up rows feed no result.

## The tables of the voucher test

Step 3.1 is the first step of stage 3, the discount question. It reads out a real test. The
online shop Lazada once gave vouchers to some of its customers by chance and published what
happened, with the research paper DESCN (KDD 2022,
[arxiv.org/abs/2207.09920](https://arxiv.org/abs/2207.09920)). The test is another company's
data and not H&M's. [data_card.md](data_card.md#2-the-voucher-test-lazada) describes it, and
[raw_data.md](raw_data.md#the-voucher-test) says how it was loaded and counted. The project
only reads those published results. It sends nothing to anybody.

The test has two parts. In the random part chance decided who got a voucher. In the targeted
part the shop chose. Three tables in `reporting` hold the read-out, and the page of the step,
[voucher_test.md](voucher_test.md), is written from them.

| Table | One row is | Rows |
| --- | --- | ---: |
| `discount_readout` | one part of the test and one of its two groups, with a voucher and without: the customers, how many of them responded, that share, and the two ends of the range in which the true share lies with 95 percent confidence | 4 |
| `discount_effect` | one part of the test: its customers, the share of them with a voucher, the share who responded in each group, the difference of the two shares, and the two ends of the 95 percent range of the difference | 2 |
| `discount_balance` | one of the 83 facts about a customer, in the random part: how many different values the fact takes, how far the two groups differ in it on a scale without units, and the same difference counted in standard errors | 83 |

The three tables were built from the files of the test on 28 Dec 2026, by the job "Build the
discount tables", in
[this run](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52360269532),
and all 40 checks of the voucher test passed. No count is left empty. Every count of customers
in the two tables is at least 2,893. And every count of customers that is shown is one that
the authors of the test publish themselves. The table of the balance holds no count of
customers.

**No job stands behind them.** dbt builds them from two views in `staging`,
`stg_voucher_random` and `stg_voucher_targeted`, which give the columns of the two raw tables
their proper types. The views are about single customers of the test, so nothing public reads
them. No table has both the voucher test and an H&M table behind it, and a test reads dbt's
own list of what is built from what to make sure.

**The rules came first.** [decisions.md](decisions.md#during-stage-3), "Step 3.1", has what
is read out, the two ways of working out a range, the line of the balance and the check of the
step. They were written down before the project worked out a number of its own from the files
of the test.

**The two ranges.** A share from a test is never exact: another draw of customers would have
given a slightly different one. The range of a share is the Wilson score interval, and the
range of the difference of two shares is Newcombe's, which is built from the two Wilson
ranges. Both formulas are in the SQL files of the tables, and the comments there explain
them.

**The balance.** For each fact, `standardised_difference` is the average of the fact among
the customers with a voucher, minus the average among those without, divided by how far the
values of the fact spread. `difference_in_standard_errors` divides the same difference by
what chance alone would make of it at these group sizes. The first is rounded to six places
and the second to four, because averages of decimal numbers can differ in their last digits
from build to build. Nothing is sorted, ranked or cut by them.

**The rule on small groups.** A row of `discount_readout` says nothing if its group has 1 to
9 customers, if 1 to 9 of them responded, or if 1 to 9 of them did not respond: that last
number is the customers minus those who responded, so it could be worked out. A figure of
`discount_effect` that needs such a row is left empty too. `discount_balance` says nothing
about any fact if one of the two groups of the random part has 1 to 9 customers.

**A small build of their own.** The job "Build the discount tables" builds only what reads
the voucher test: the two views, the three tables and their checks. The tables read none of
H&M's tables, so building them alone gives the same tables as a full build would, and it
leaves the tables of the other steps as they are. "Build the tables" builds them as well, in
its first part.

**The voucher test has no tenth of its own.** The checks that GitHub runs on every change
build these three tables from all of the test, into the datasets of the sample. So those
trial tables hold the same figures as the real ones. Nothing prints them: the check of the
result tables prints no number. A result comes only from `reporting`.

**40 new checks**, 581 in all.

| What is checked | Checks |
| --- | ---: |
| Every row of the two raw tables has a number of its own, and the two columns that say who got a voucher and who responded hold a 0 or a 1 and are never empty | 12 |
| The same two columns of the two views are filled and hold a 0 or a 1 | 8 |
| The keys of the three result tables are filled, a part and a fact stand in their tables once, and every part and every group is one that exists | 15 |
| The customers of every group and those who responded, counted a second time straight from the raw tables, where every value is still the text of the file | 1 |
| A share is its count divided by the customers of its group, and each end of its range fits the equation that defines the Wilson range | 1 |
| Every figure of the difference, worked out a second time from the four rows of the read-out, and the range of the difference set against the two ranges of the shares | 1 |
| Each of the 83 facts stands in the table of the balance once, under its name, and the two figures of a fact fit together | 1 |
| The balance, worked out a second time in another way: the table lays the facts below each other, and the check reads them side by side | 1 |

The five longer checks are queries in `dbt/tests`.

**The same tables, worked out twice.** `tests/test_voucher_readout.py` builds made-up voucher
tests on the test bench, with the 86 columns of the real files: one with groups on each side
of the rule on small groups, one with a small group in the random part, and one with a group
that nobody is in. Their facts sit on each side of every rule: a fact that is the same for
everybody, a fact that tells the two groups apart, a fact that is flat in one group only, and
decimals that a computer cannot add up exactly. All three tables are worked out a second time
in plain Python, in fractions, with the rule on small groups switched off and switched on.
The two ranges are tried on the examples of the papers that introduced them, and the range of
a share against a second program. The made-up rows feed no result.

## The tables of the discount score

Step 3.3 gives H&M's own customers a yes or a no on the discount question, from H&M's own
data. Every customer who has a score of the purchase model for one of the 12 live weeks gets
a discount score for that week, built from two parts. Part 1 says how unlikely the customer
is to buy in the week on their own, by the order of the purchase model. Part 2 says how much
of what the customer bought in the 52 weeks before was bought at a reduced price. The score
is part 1 times part 2, divided by 100, and the answer is yes, "give a discount", from a
score of 50 on. The owner approved this design on 28 Dec 2026.

Six tables in `reporting` hold the test of the score and its read-outs.

| Table | One row is | Rows |
| --- | --- | ---: |
| `discount_score_lines` | one of the two pass lines of the test: in how many of the 12 weeks it holds, in how many it cannot be judged, and whether it holds in the 10 weeks that it needs | 2 |
| `discount_score` | one group of customers over all live weeks together: all scored customers, those with a yes, those with a no, and those that the simple rule "part 2 alone" would pick. How many there are, how many bought in their week, and what share of their pieces was reduced | 4 |
| `discount_score_weekly` | one live week: the scored customers and those with a yes, how many of each bought, what share of the pieces of the yes and of the no customers was reduced, whether each pass line holds, the same two measures for the simple rule, and where the yes customers stand four weeks later | 12 |
| `discount_score_by_band` | a band of ten points of the score, "0 to 9" up to "90 to 100": the scored customers of all live weeks in it, and the share that bought in their week | 10 |
| `discount_score_by_group` | a customer group of step 2B.1, in the week from 1 Jul 2020: its scored customers, and how many of them have a yes | 8 |
| `discount_score_by_note` | one live week and one of the four notes: how many scored customers get that note | 48 |

**The rules came first.** [decisions.md](decisions.md#during-stage-3), "Step 3.3", has every
rule of the score, its test with the two pass lines, and what the score is not. They were
pushed on 28 Dec 2026, before a discount score was worked out for any customer of the real
data. The first pass line was foreseeable, and the rules say so.

**Built once from the full data.** The job "Build the discount score" built the two stored
tables and the six result tables on 28 Dec 2026, on the commit with the rules, in
[this run](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52405535478).
All 63 lines of that build passed. [discount_score.md](discount_score.md) is the page of the
step: code writes it from the printed tables.

**The discount score does not pass its test.** It passed one of its two pass lines and missed
the other. `discount_score_lines` says that "Bought anyway" holds in 12 of the 12 weeks and
"Reduced share later" in 8, where each needs at least 10. Every place that shows the score, its
yes or no or a note has to say so.

**No job stands behind them, and no model learns.** dbt builds them from two stored tables
in `marts`. `fct_discount_scores` has one row for each scored customer and live week, with
the two parts and the pieces behind the second part. `fct_discount_outcomes` has one row for
each customer who bought in a live week, with what they paid. Both are about single
customers, so nothing public reads them. The first reads the scores that the replay of
step 2.3 wrote (`ml.replay_scores`), so it and the six result tables are built in the last
part of a build. The second is built in the first part.

**Two steps are not stored.** `int_regular_prices_before` finds the regular price of every
product as it was known on the first morning of each live week, from the pieces sold before
that week. `int_discount_customer_weeks` lists every scored customer of every live week with
their score, their answer, their note and what happened in the week. dbt pastes each into
the tables that use it. The score, the answer and the note follow from the two parts by a
few lines of SQL that every table shares (`dbt/macros/discount_score.sql`).

**A score first, then what happened.** The first day of a week is its cut-off date. The
order of the model was written down before the week was read, the pieces behind part 2 are
those of earlier weeks, and the regular price is found from earlier prices. Three guards
keep it so: a check in dbt that counts the pieces a second time, day by day, and goes
through what a regular price is by its rule, a test that removes every purchase from the
first day of a week on and expects the same scores, and a second calculation in Python. A
fourth test makes the SQL look ahead on purpose, in three ways, to see the guards fail.

**"Reduced" is a guess.** A piece counts as reduced if it cost 95 percent of its product's
regular price or less. The [markdown check](markdown_check.md) of step 1.3 asked whether a
reduced price can be read from the prices in that way, and its answer was no. The owner
allowed the label for this score as an exception. Every place that shows the score says so,
and says that the score is not the chance that a discount works.

**The notes have short names.** A result table may hold only short, plain labels, so
`discount_score_by_note` has the number of a note and a short name, such as "Show their 12
products as a combo". The sentences that a person reads are in
`src/retail/reports/discount_score.py`.

**What the tables count.** Customers in a week, and pieces. Where a table adds weeks up, a
customer who has a score in three weeks counts three times, and the column says
`customer_weeks`. The rule on small groups applies to every count of customers: a count of 1
to 9 is left empty, together with every figure of its row that rests on it. That holds for a
count that is a difference as well: what the no customers paid is shown only if the number
of no customers who bought may be shown. A week in which a count that a pass line needs is
left empty cannot be judged, and it does not count as a week in which the line holds.

**Three counts are left empty by the rule on small groups**, each with the shares that rest on
it: the Regular customers with a yes in the week from 1 Jul 2020, in `discount_score_by_group`,
and the customers of the bands "80 to 89" and "90 to 100" who bought in their week, in
`discount_score_by_band`. Every other count of customers in the six tables is nobody or at
least 75, whether it counts the customers of one week or of all weeks together. Some cells are
empty because there is nothing to count. The last four live weeks have no week four weeks later
in the data, so their four columns on "steady" are empty. And the groups Gone and "No purchase
yet" have no scored customer, so they have no share with a yes.

**What the rule on small groups does not do here.** As in steps 2B.1 and 2B.2, it looks at each
count by itself. Two numbers that the tables leave empty can be worked out from the rows around
them. The Regular customers with a yes follow from the customers with a yes of that week, which
the weekly table shows, and the other seven groups. And the buyers of the two highest bands
together, though neither band alone, follow from the buyers with a yes over all weeks and the
three other bands of a yes. No page writes either number. The stricter rule that would close
the gap is in [improvements.md](improvements.md) and waits for the owner.

**A small build of their own.** The job "Build the discount score" builds only the two
stored tables, the six result tables and their checks. What they read, the purchases, the
scores of the replay and the customer groups, is stored already, so building them alone
gives the same tables as a full build would. "Build the tables" builds them as well.

**54 new checks**, 635 in all.

| What is checked | Checks |
| --- | ---: |
| Every column of the two stored tables is filled, and every customer in them is one of the customer file | 13 |
| The keys and the names of the six result tables are filled, stand in their tables once, and are ones that exist | 34 |
| Both parts of the score, worked out a second time without dividing and without ranking, for exactly the customers who have a score of the model | 1 |
| The pieces behind part 2, counted again day by day, and every regular price by its rule: nothing from the first day of a week or later is used | 1 |
| What the buyers of each live week paid, counted again from the single purchases | 1 |
| The score is given to exactly the scored customers of the replay, and its test reads exactly the buyers that the replay read | 1 |
| Every figure of the weekly table, counted a second time from the two stored tables, with the simple rule and the look four weeks ahead each found in another way | 1 |
| The four tables that count customers in groups, counted a second time: all, yes and no, the bands, the customer groups and the notes | 1 |
| The six tables fit together: the lines count the weeks of the weekly table, the weeks add up to the totals, and the bands, the groups and the notes add up to the customers they split | 1 |

The seven longer checks are queries in `dbt/tests`.

**The same tables, worked out twice.** `tests/test_discount_score.py` builds the tables on
the test bench from 21 made-up customers who stand on each side of every limit: a piece at
94.5 and at 95.5 percent of the regular price, a purchase on the first and on the last day
that the 52 weeks reach back to, two customers with the same score of the model, parts that
multiply to 4,950, to 5,000 and to 5,005. Each has their parts, score, answer and note
written next to them. The regular price of one made-up product rises in the first live week,
and another product is first sold in it. Both stored tables and all six result tables are
worked out a second time in plain Python, day by day and in whole numbers, with the rule on
small groups switched off and switched on, on that world and on the world that all tests
share. The made-up rows feed no result.

## The tables of the final list

Step 5.1 puts the three answers of the project into one list, for the week from 23 Sep 2020,
the first week after the data ends: every customer who bought in the 52 weeks before, where
they stand in the order of the purchase model, their discount score with its yes or no and a
note, and twelve products. The list itself has a row for each customer, so it is no result
table: it stays in BigQuery, and nobody prints it. Six tables in `reporting` hold its totals.

| Table | One row is | Rows |
| --- | --- | ---: |
| `final_list_totals` | the whole list in a few numbers: its customers, how many stand in the top tenth of the model's order, how many have a high chance of buying, how many have a yes, how many the two look-up views hold, how many products the lists hold together, and how many different products | 1 |
| `final_list_by_group` | a customer group, as of 23 Sep 2020 by the rules of step 2B.1: its customers on the list, and how many of them have a yes | 8 |
| `final_list_by_note` | one of the four notes: how many customers of the list get it | 4 |
| `final_list_by_knowledge` | a level of "how much we know", high, medium or low: its customers, and how many of them have a yes | 3 |
| `final_list_by_source` | one of the three sources of products and one place of a list: on how many lists the product at that place comes from that source | 36 |
| `final_list_models` | the two models behind the list: the weeks and the rows that each learned from, how many customers got a score and how many a list | 1 |

**The step has no test and no verdict.** The data ends on the day before the week of the
list, so nobody can ever read who bought in it or what. What speaks for the list is what the
earlier steps found on weeks that could be checked: the replay of step 2.3 for the order of
the purchase model, the judgement of step 4.3 for the twelve products, and the test of
step 3.3 for the discount score. **That score passed one of its two pass lines and missed
the other**, and every place that shows the score, its yes or no or a note has to say so.

**The rules came first.** [decisions.md](decisions.md#during-stage-5), "Step 5.1", has every
rule of the list, what the list is not, and what the owner can change. They were written
down before a list was made for any customer of the real data.

**Two more jobs stand behind them, and neither has a rule of its own.** The first,
`python -m retail.final_list.order_customers`, takes the model that the comparison of
step 2.2 named, lets it learn once more from the 40 weeks before the week of the list, and
gives a score to every customer of the list. It calls the program of the comparison as it
is. The second, `python -m retail.final_list.list_products`, runs the program of the
what-to-show job of step 4.2 for that one week: its model learns once, from the buyers of
the same 40 weeks, and then it makes a list for every customer of the list, 100,000 at a
time. One thing is new in that: steps 4.2 and 4.3 made lists only for the customers who
bought in a week, and nobody can know who buys in the week after the data. The two jobs
write four tables into `ml`: `final_scores`, `final_recommendations` and one row about each
run. Their logs show counts and times. They never name the model, and they say nothing
about how good a list is.

**What is stored holds facts only.** dbt puts the scores, the purchases and the products
together into `fct_final_list` in `marts`: one row for each customer, with the customer
group, four counts of what the customer bought in the 52 weeks before, the place in the
order of the model and whether it lies in the top tenth, the two parts of the discount
score, and where the products of the list come from. What follows from these facts is not
stored. The view `final_list` works it out when it is read: the discount score, the yes or
no with its words, the note, a word for the chance of buying, and how much is known. So if
the owner chooses another way for the discount score, a few lines of that view change, and
no list is made again. Three more views read the list: `final_list_products` has one row
for each product of a list, with its name, and `look_up_customers` and `look_up_products`
hold the customers who stand in the top tenth or have a yes, with their products.

**Nothing public reads the list or its views.** They are about single customers. The six
tables of totals count customers and name a group, a note, a level or a source, never a
customer and never a product: the job that prints them refuses a column with the name of a
product in any of them.

**Everything comes from purchases before the week, and from nothing after.** The first day
of the week is the cut-off date of the list. The data ends the day before, so on this data
the list could not look ahead if it tried. The guards are there all the same, because the
rule has to hold for the queries and not only for this data: a check in dbt that counts the
pieces a second time, day by day, and goes through what a regular price is by its rule, a
test that adds purchases from the first day of the week on and expects the same list, and
a second calculation in Python. Further tests make the SQL, the features and a job look
ahead on purpose to see the guards fail.

**The features of the week of the list are counted by a copy.** The view
`features_customer_week` has rows for the 52 weeks of year 2 only, and its query is part of
the program of the comparison of step 2.2, which is not changed any more. So the features
of the week of the list come from a view of their own, `features_final_week`, whose query
is a copy. A check runs that copy on a week that the original holds as well and compares
all 30 features of every customer, and a test compares the two texts.

**What the tables count.** Customers of the list, and products on their lists. The rule on
small groups applies to every count of customers: a count of 1 to 9 is left empty, together
with every figure of its row that rests on it. A group with nobody in it is shown as
nobody. The row about the two models counts the customer-weeks and the candidates of whole
weeks and names no group, so the rule has nothing to hide there.

**What the rule on small groups does not do here.** As in steps 2B.1, 2B.2 and 3.3, it
looks at each count by itself. If one count of a table is left empty, it can sometimes be
worked out from the rows around it: the customers with a yes of one group, for example,
from the customers with a yes of the whole list and the other groups. Such a number is
never written on a page. The stricter rule that would close the gap is in
[improvements.md](improvements.md) and waits for the owner.

**A small build of their own.** The job "Build the final list" builds only what this step
added: the features and the best-sellers of the week of the list, then the two jobs, then
the stored list, its views, the six result tables and their checks. What it reads, the
purchases, the customer groups and the tables of the comparison, is stored already, so
building the list alone gives the same tables as a full build would. "Build the tables"
builds it as well: a build has eight parts since this step.

**102 new checks**, 737 in all.

| What is checked | Checks |
| --- | ---: |
| The columns of the four tables that the two jobs write are filled, no customer has two scores, and every customer in them is in `dim_customers` | 37 |
| The columns of the stored list and of the best-sellers of its week are filled, and so are the keys of the features of that week. No customer and no place is there twice, every customer, product, group and place is one that exists, and so are the words of the view for the chance of buying and for the answer | 30 |
| The keys and the names of the six result tables are filled, stand in their tables once, and are ones that exist | 22 |
| The features of the week of the list are counted exactly like the features of every other week | 1 |
| The best-sellers of the week before, counted again from the purchases | 1 |
| Every customer who bought in the 52 weeks before the week has exactly one list of products, and nobody else has one | 1 |
| A list holds different products without a gap | 1 |
| Each product of a list was sold in the four weeks before the week | 1 |
| Each product of a list comes from one of the three sources, worked out a second time in SQL | 1 |
| Both models learned from the 40 weeks before the week and from nothing later, the purchase model is the one that the comparison named, and the counts of the two runs fit the tables | 1 |
| The order, the places, the top tenth and part 1, worked out a second time from the scores, for exactly the customers of the list | 1 |
| What the list says a customer bought, counted again day by day, and every regular price by its rule: nothing from the first day of the week or later is used | 1 |
| Part 2, worked out a second time without dividing, and the customer group, which is the one that the table of the moves gives | 1 |
| Where each product of a list comes from, worked out a second time from the purchases before the week | 1 |
| What the view adds follows from the facts by its rule, and the two look-up views hold exactly the customers and the products that they should | 1 |
| The six tables of totals, counted a second time from the stored list, with every count that may not be said left empty | 1 |

The thirteen longer checks are queries in `dbt/tests`.

**The same tables, worked out twice.** `tests/test_final_list.py` builds the list on the
test bench on three made-up worlds: one that is rich enough for both jobs, one with the 21
made-up customers of step 3.3, who stand on each side of every limit of the discount score,
and the world that all tests share. The scores of the purchase model are found a second
time by another route, and the lists by the second calculation of step 4.2. The stored
list, the four views and all six result tables are worked out a second time in plain
Python, with the rule on small groups switched off and switched on. The made-up rows feed
no result.

**What the six tables hold.** The list was built once from the full data, late on
28 Dec 2026, in
[this run](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52441501931).
It has 992,532 customers. 99,260 of them stand in the top tenth of the model's order, and
37,400 have the answer "give a discount", which is 3.8%. The lists hold 11,910,384
products, twelve for each customer. [The page of the step](final_list.md) has the figures,
each next to the same figure of the weeks that were tested, and it draws no conclusion from
a difference. The number of customers and the size of each group were known before the
build, from saved tables of earlier steps.

**One count is left empty.** The rule on small groups hides one count of the six tables,
with the share that rests on it: the Regular customers with a yes, in
`final_list_by_group`. It can be worked out from the rows around it, as the part above
says, and it is written on no page. Every other count of customers in the six tables is
nobody or at least 137.

## The table of the tests

Step 5.2 built no result table. It set the verdicts of the earlier steps side by side, for the
page of the dashboard that says what the project tested and what came out. By then the project
had put ten questions to a test, each with a rule that was written down before its result.
Until that step each verdict stood only on the page of its step. Two small tables in
`reporting` hold them now. Two more tests got their rows afterwards, as the rules of the table
had foreseen for a later step that brings a test: the yes or no rule for vouchers of step 3.2
and the ask-the-data assistant of step 6.3. So the two tables hold twelve tests.

| Table | One row is | Rows |
| --- | --- | ---: |
| `project_tests` | a test on H&M's data: its place and its step, the part of the project, what was tested and on which weeks, what had to hold, what came out, how many conditions there are and how many of them hold, the outcome, the verdict in the words of the page of the step, and that page. Nine rows are such tests. The tenth is the test of the ask-the-data assistant, which is on no shop's data: it counts right answers to questions about the result tables | 10 |
| `project_tests_voucher` | a test on the data of another shop, with the same columns: the voucher test of step 3.1, with the caution that goes with its verdict, and the yes or no rule of step 3.2, which was made from that test | 2 |

**They are no result tables.** A result table is worked out by dbt from the data, printed by a
job and saved in `reports`. These two go the other way. Every step has a check in its code
that reads the saved result tables of the step and gives the verdict.
`src/retail/reports/project_tests.py` asks each of the twelve checks for its verdict and writes
one row for each test into two files, `dbt/seeds/project_tests.csv` and
`dbt/seeds/project_tests_voucher.csv`. The check of the assistant is the one that reads no
result table: its row is written from the saved outcome of the test of the models,
`reports/model_test/result.json`. dbt loads a file of that folder into the warehouse as
it is. So the two tables decide nothing, no job prints them, and the result tables stay 72,
as step 5.2 found them. The two rows that were added later changed no result table either.
On a build from a tenth of the customers they hold the same rows as on a full build: the
verdicts of the full data.

**They are two tables because the voucher test is another company's data**, which the project
keeps apart from H&M's data everywhere. Both have the same columns, and the numbers of the
tests run through both, from 1 to 12, so a page of the dashboard can set the rows of the two
below each other. No table and no check reads both. The test of the assistant stands in the
first table: its row holds numbers of answers of a model and nothing of either shop's data,
though two of its 36 judging questions ask about result tables of the voucher shop.
[decisions.md](decisions.md#during-stage-6) says why the row stands there, and the owner can
change it.

**The rules could not come first this time.** Every verdict in the two tables was known
before, from the page of its step. [decisions.md](decisions.md#during-stage-5), "Step 5.2",
says what counts as a test, what the three outcomes mean, what a row holds and what the owner
can change.

**What the two tables hold.** Eight tests passed, one passed with a caution and three failed.
The three that failed are the markdown check of step 1.3, where two of the four pass lines
hold, the yes or no rule for vouchers of step 3.2, which the test cannot tell from a random
choice, and the discount score of step 3.3, which passed one of its two pass lines and missed
the other. The one with a caution is the voucher test of another shop. When step 5.2 built
the tables, they held ten of these tests: seven had passed, one had passed with a caution and
two had failed. The sentences of a row hold shares, numbers of weeks and numbers of answers
of a model, never a count of customers.
[The page of the step](project_tests.md) sets the twelve tests side by side, and code writes it
from the same rows.

**Checks in dbt.** 36 checks, which makes 773 in all. That was the count when step 5.2 built
the tables, and the two rows that were added later brought no new check: one more part of the
project became a word that the tables know, and the two longer checks ask for two places in
the table of the voucher shop where they had asked for one.

| What is checked | Checks |
| --- | ---: |
| Every cell but a caution is filled, in both tables | 24 |
| No place, step or page stands twice in a table | 6 |
| The part of the project and the outcome are words that the tables know | 4 |
| Each table has exactly one row for each of its places, a test has at least one condition and no more conditions hold than there are, the outcome is "failed" if and only if a condition does not hold, and a caution stands next to the outcome "passed with a caution" and next to no other | 2 |

The two longer checks are queries in `dbt/tests`, and both use one set of rules,
`dbt/macros/tests_that_do_not_fit.sql`. The 34 short ones are written next to their column in
`dbt/seeds/seeds.yml`.

**Tests.** `tests/test_project_tests.py` makes sure that the two files and the page are
exactly what the code writes from the saved tables, and that each row repeats the verdict of
the page of its step. For every test it changes a result on purpose, in a copy of the saved
tables, and the row has to follow the check of its step. It lets dbt load the two files on the
test bench and breaks each rule of the two longer checks by itself. The copies with a changed
result feed no page and no table.

**How the two tables get into BigQuery.** The job "Load the table of tests" loads the two
files and runs their checks, and nothing else. Every build loads them as well, in its first
part. After a new print with another verdict, write the two files and the page again
([the steps](#working-out-the-answers-again) are further down) and start that job.

## The tables of the yes or no rule for vouchers

Step 3.2 goes on where step 3.1 stopped. The voucher of the test raised the response a
little, for all customers taken together, and most customers who responded with a voucher
would have responded without one. So the next question is whether a rule can tell in advance
for which customers a voucher does more. The step tries such a rule on the same test: the
voucher test that the online shop Lazada published with the research paper DESCN (KDD 2022,
[arxiv.org/abs/2207.09920](https://arxiv.org/abs/2207.09920)). It is another company's data
and not H&M's, and [data_card.md](data_card.md#2-the-voucher-test-lazada) describes it. The
project only reads those published results. It sends nothing to anybody.

Six tables in `reporting` hold the totals. Their names start with `voucher_`.

| Table | One row is | Rows |
| --- | --- | ---: |
| `voucher_rule` | one of the three orders of the customers with one of the two answers, "Give a discount" and "No discount needed": the customers with that answer, how many of them got a voucher and how many did not, how many of each responded, the two shares, their difference, and the 95 percent range of each of the three | 6 |
| `voucher_rule_check` | one order: the figures of the two steps of the check, and what the rule saves and keeps | 3 |
| `voucher_rule_by_tenth` | one order and one tenth of the customers, the highest scores first: the same counts, the two shares and their difference | 30 |
| `voucher_rule_model` | the random part of the test: the day of the run, the customers, the quarters, the facts that a model may read, the smallest and the largest quarter, and the trees and leaves of a model | 1 |
| `voucher_same_facts` | the random part: how many different sets of 83 facts it holds, how many of them stand in two or more rows, and how many customers share their facts with another | 1 |
| `voucher_effect_within_facts` | the random part: the effect of the voucher worked out a second time, among customers who are alike in three facts, with its range | 1 |

The six tables were built from the real test on 29 Dec 2026, by the job "Build the discount
tables", in
[this run](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52626438178),
and all 138 lines of its two runs of dbt passed. The page of the step,
[voucher_rule.md](voucher_rule.md), is written from them.

**The test cannot tell the rule from a random choice**, by the check that was set in advance,
and a caution goes with it. Step one holds by its line: the share of customers with a yes is
49.22% among the customers with a voucher and 50.84% among those without. But the two differ by
6.90 standard errors, which is more than chance gives. Step two: a voucher did 0.42 percentage
points for the customers with a yes and 0.35 for those with a no. The figure of the check is
the first minus the second, 0.07 percentage points, and its range runs from −0.27 to 0.41, so
it holds zero. **The simple order came out ahead of the rule of the step.** For "Likely to
respond" the figure of the check is 0.36 percentage points, with a range from 0.02 to 0.70 that
lies above zero. The verdict stays the one of "Two models", which was named as the rule of the
step before any result. No count is left empty. Apart from one count of nobody, every count of
customers in the six tables is at least 36.

**A job stands behind four of them.** The job of the step is
`python -m retail.discount.learn_voucher_rule --target ...`. It reads one view,
`marts.voucher_model_inputs`: for every customer of the random part the quarter of the test
they belong to, whether they got a voucher, whether they responded, and the 57 facts that a
model may read. The test is cut into four quarters, and each quarter is scored by models that
learned from the other three, so no score comes from a model that had seen the customer. The
job writes two tables into `ml`: `voucher_scores`, with three scores for each customer, and
`voucher_run`, one row about the run. It turns no score into an answer and counts no
response among the customers it scored: dbt does that. Its log shows counts and times, and
nothing about how good an order is. The first four tables above are built from the scores.
The last two need no job.

**The three orders.** "Two models" is the rule of the step. One model learns who responds
among the customers with a voucher and one among those without, and the score is the first
chance minus the second: what a voucher adds, as far as the two models can tell. "X-learner"
is a second way to learn the same thing, which the design names. "Likely to respond" is the
simple thing to set them against: one model of who responds at all. The verdict of the step
comes from "Two models" alone.

**The answer.** Inside each quarter the customers stand in the order of their score, the
highest first, and are cut into ten tenths by place. The answer is yes, "Give a discount", in
the first five tenths and no, "No discount needed", in the other five. The answer is never a
percentage and never an amount, and a score is an order and no chance.

**The rules came first.** [decisions.md](decisions.md#during-stage-3), "Step 3.2", has the
quarters, the facts that a model may read, the three orders, the line at the half, the two
steps of the check and what the other figures show. They were written down before a model had
learned from the test and before any customer of the test had a score.

**The two steps of the check, in `voucher_rule_check`.** Step one asks whether the answer
hangs together with who got a voucher. It should not: chance decided who got a voucher, and
the answer comes from facts about the customer alone. `share_with_a_yes_with_voucher` and
`share_with_a_yes_without_voucher` are the two shares, `standardised_difference` is their
difference on the scale of step 3.1, whose line of 0.1 holds here too, and
`difference_in_standard_errors` divides the same difference by what chance alone would make
of it. Step two asks whether a voucher did more for the customers with a yes.
`difference_with_a_yes` and `difference_with_a_no` are what the voucher did in each group,
and `difference_of_differences` is the first minus the second, with the two ends of its 95
percent range. The rule finds the customers for whom a voucher does more only if that whole
range lies above zero.

**What the rule saves and keeps, in the same table.** Three ways of handing out vouchers are
set next to each other, each as the share of all customers who respond: a voucher for
everybody, a voucher only for the customers with a yes, and no vouchers.
`share_of_vouchers_saved` is the customers with a no as a share of all, and
`share_of_responses_kept` is the second of the three shares divided by the first.

**The ranges.** The range of a share is the Wilson score interval and the range of a
difference of two shares is Newcombe's, as in step 3.1. The range of the difference of two
differences puts the two ranges together by squaring and adding. The formulas are in the SQL
files of the tables and in `dbt/macros/voucher_rule.sql`, and the comments there explain
them.

**The two second looks.** Step 3.1 ended with a caution: a few facts differ between the
customers with a voucher and those without by more than chance explains. This step takes two
looks at that, and neither decides anything. `voucher_effect_within_facts` works the effect
of the voucher out among customers who are alike in the three facts that lay furthest out.
`voucher_same_facts` counts the customers who are written alike in all 83 facts, which says
something about whether one customer of the shop can stand in several rows. The three figures
of the first are rounded to eight places, because a sum of decimal numbers can differ in its
last digits from build to build. Nothing is sorted, ranked or cut by them.

**The rule on small groups.** A row of `voucher_rule` or of `voucher_rule_by_tenth` says
nothing if one of six counts is 1 to 9 customers: the customers with a voucher, those of them
who responded, those of them who did not, and the same three for the customers without a
voucher. A figure of `voucher_rule_check` that needs such a row is left empty too.
`voucher_same_facts` leaves everything about the customers who share their facts empty if 1
to 9 customers share them, or if all but 1 to 9 do. A count of nobody is shown.

**A small build of their own.** The job "Build the discount tables" builds only what reads
the voucher test: the tables of step 3.1 and of this step, with their checks. It has three
parts since this step: dbt, then the job, then dbt again for the four tables that need the
scores. The tables read none of H&M's tables, so building them alone gives the same tables as
a full build would. "Build the tables" builds them as well: the job of this step is the
eighth of its nine parts.

**The voucher test has no tenth of its own.** The checks that GitHub runs on every change let
the job learn from all of the test and build these six tables from all of it, into the
datasets of the sample. Nothing prints them: the log of the job shows counts and times, and
the check of the result tables prints no number. A result comes only from `reporting`.

**82 new checks**, 855 in all.

| What is checked | Checks |
| --- | ---: |
| The view of the facts as the file writes them: every customer stands in it once, with both codes | 5 |
| The table of the customers of the test: every customer stands in it once, every column is filled, the voucher and the response are a 0 or a 1, and the quarter is one of the four | 12 |
| The view that the job reads holds every customer of that table once, and nobody else | 3 |
| The table of the scores: every customer of the test has three scores and a quarter, and nobody else has | 8 |
| The row about the run is filled, and it names four quarters | 14 |
| The keys of the six result tables are filled, an order, an answer and a tenth stand in their tables as often as they should, and each is one that exists | 35 |
| The table of the customers, gone through by its rule: the voucher and the response of the file, the two codes, the quarter by a second route, how many customers are written alike, and the view that the job reads | 1 |
| The scores fit the customers: nobody is missing, nobody is added, and the scores name the quarter that the customer is in | 1 |
| The answers and the tenths, counted a second time straight from the scores and without dividing, and the rule on small groups | 1 |
| Every share, range and difference, worked out a second time from the counts, and the figures of the check from the rows of the answers | 1 |
| The two second looks, counted again by another route | 1 |

The five longer checks are queries in `dbt/tests`. 32 of the 82 run in the first part of a
build and 50 in the last, after the job.

**The same tables, worked out twice.** `tests/test_voucher_rule.py` builds seven made-up
voucher tests on the test bench, with the 86 columns of the real files, and two of them a
second time with the rule on small groups switched on. The largest has 2,459 made-up
customers, of whom some are written alike in pairs, in threes and in a set of twelve. The
smallest has nobody. The job runs on each. Every score is worked out a second time in plain
Python with a second set of models, and all six tables are worked out a second time from the
made-up rows. One test turns round the voucher and the answer of every customer of one
quarter, and not one score of that quarter may change. The check of the step is tried on
made-up tables for every verdict. The made-up rows feed no result.

## How the tables are checked

A result table is easy to get wrong without anyone noticing. A join that loses a few customers
still gives a number, and the number looks fine. So every table has to add up to the clean
tables it is built from, and it is worked out twice.

### Checks in dbt

Step 1.2 added 36 checks. With the 50 of step 1.1 that makes 86. All of them pass on the full
data and on the sample.

| What is checked | Checks |
| --- | ---: |
| The key of each table is filled and appears once, so no week, group or part is there twice | 24 |
| The weekly figures equal the purchases. Every figure of every week, in total and by channel, is counted a second time, straight from the clean purchases | 1 |
| The two years add up: four quarters make the year, and the year equals its 52 weeks | 1 |
| Every customer is in exactly one group, with all pieces and all spend: by channel use, by hundredth of spend, by age group, and as kept, lost or new | 4 |
| The return rates fit together. Nobody comes back within a short time who has not come back within a longer one | 1 |
| The shopping days add up to the customer-weeks, and the three tables about them agree | 2 |
| The parts of the range hold every product and every piece sold, and the three tables about them agree | 2 |
| The figures about new products fit together, and the weeks are exactly the weeks of year 2 | 1 |

The 12 longer checks are queries in `dbt/tests`. Each returns what breaks a rule, so it passes
when it returns nothing. The other 24 are written next to their column in `reporting.yml`.

### A second, independent calculation

`tests/test_result_tables.py` builds all tables from a small set of made-up rows in a local
database. Then it works out every result table once more in plain Python, straight from the
made-up raw rows and without any of the SQL, and compares the two, number by number.

The made-up rows are chosen to sit on every edge of the rules: a customer who buys exactly at
the end of a time limit, a shopping day of exactly 9 and one of exactly 10 pieces, an age on
each side of every age group, a product that is never sold. A test of its own makes sure that
these cases stay in the rows. The made-up rows feed no result.

While the SQL was written, 35 faults were put into it on purpose, one at a time, such as a
limit moved by one or a join turned around. One fault was missed at first: "up to 9 pieces"
had become "up to 10", and no made-up shopping day had exactly 10 pieces. So the made-up rows
got a case on each side of every limit. After that the tests noticed all 35. This was done once
by hand. It is not part of the automatic tests.

### Checks that can fail

A check that cannot fail proves nothing. `tests/test_clean_tables.py` breaks 126 rules on
purpose in a copy of the made-up tables and makes sure that the check for each rule fails. That
covers all 123 longer checks of the project: the 12 of step 1.2, the six of step 1.3, the eight
of step 2.1, the seven of step 2.2, the four of step 2.3, the six of step 2B.1, the four of
step 2B.2, the five of step 4.1, the ten of step 4.2, the fifteen of step 4.3, the five of
step 3.1, the seven of step 3.3, the thirteen of step 5.1, the two of step 5.2 and the five of
step 3.2 among them.

## From BigQuery to the pages

The repository and the logs of its jobs are public, and H&M's rules do not allow passing the
data on. So a number takes a guarded way onto the page.

1. **Build.** The job "Build the tables" builds the result tables from the full data and runs
   all checks. Since step 2.2 the likely-buyer job runs in the middle of it, between two runs
   of dbt, since step 2.3 the replay runs right after that job, since step 4.2 the
   what-to-show job runs after the replay, since step 4.3 the job of the live lists runs
   after the what-to-show job, since step 5.1 the two jobs of the final list run after
   that one, and since step 3.2 the job of the yes or no rule for vouchers runs after those
   two. The job "Build the discount tables" builds only the tables of the voucher test, those
   of step 3.1 and of step 3.2, which read none of H&M's tables. The job "Build the discount
   score" builds only the tables of the discount score of step 3.3, and the job "Build the
   final list" only the final list of step 5.1.
2. **Print.** The job "Print the answers" reads all 78 result tables and prints them into its
   log and onto the page of the run. Before it prints, every table has to pass the rules below.
   If one table fails, nothing at all is printed.
3. **Save.** `collect_answers.py` reads the tables out of a saved copy of that log and writes
   them into `reports/business_questions`, `reports/markdown_check`,
   `reports/target_and_features`, `reports/model_comparison`, `reports/replay`,
   `reports/customer_groups`, `reports/customer_moves`, `reports/simple_lists`,
   `reports/ranked_lists`, `reports/judged_lists`, `reports/voucher_test`,
   `reports/discount_score`, `reports/final_list` and `reports/voucher_rule`, one CSV file
   per table.
   Each table is printed with a fingerprint, a short code worked out from its text. The
   fingerprint has to fit, so a table that was cut or changed on the way is refused. The file
   `source.json` in each folder keeps the number of the run and all fingerprints.
4. **Compare.** Before it saves, `collect_answers.py` says how each table differs from the copy
   that was saved before: not at all, only in the last digits of decimal numbers, or really.
   [The part below](#the-same-on-every-build) says why that list has to be read.
5. **Write.** `findings.py` draws the charts and writes [findings.md](findings.md) from the
   saved files. `markdown_page.py` does the same for
   [markdown_check.md](markdown_check.md), `target_page.py` for
   [target_and_features.md](target_and_features.md), `model_page.py` for
   [model_comparison.md](model_comparison.md), `replay_page.py` for
   [replay.md](replay.md), `groups_page.py` for
   [customer_groups.md](customer_groups.md), `moves_page.py` for
   [customer_moves.md](customer_moves.md), `lists_page.py` for
   [simple_lists.md](simple_lists.md), `ranked_page.py` for
   [ranked_lists.md](ranked_lists.md), `judged_page.py` for
   [judged_lists.md](judged_lists.md), `voucher_page.py` for `voucher_test.md`,
   `score_page.py` for [discount_score.md](discount_score.md), `final_page.py` for
   [final_list.md](final_list.md), and `voucher_rule_page.py` for
   [voucher_rule.md](voucher_rule.md). No result is typed by hand. A claim in words, such as
   "fewer" or "in both years", is tested against the tables first, and the page is not
   written if one fails.
6. **Set the tests side by side.** `project_tests.py` asks the check of every step for its
   verdict, on the saved files, and writes the two files of
   [the table of the tests](#the-table-of-the-tests). `project_tests_page.py` writes
   [project_tests.md](project_tests.md) from the same rows.
7. **Write the design of a test.** `retailer_test_page.py` reads the saved totals of four
   steps and writes [retailer_test.md](retailer_test.md), the one-page design of the test a
   retailer should run. It builds no table and draws no chart: its figures are totals that
   other pages show, and arithmetic on them.

**One command for steps 5 to 7.** `uv run python -m retail.reports.every_page` runs the
seventeen commands of these three steps one after the other, in this order, and stops at the
first that reports a problem. Since stage 6 it runs two more at the end, nineteen in all:
`assistant_page.py` writes [ask_the_data.md](ask_the_data.md) from the saved records of the
test of the models, and `brief_page.py` writes [weekly_brief.md](weekly_brief.md) from the
saved records of the trial of the brief. Neither of the two works a figure out from a result
table. It reads nothing in BigQuery and needs no account and no key, so
a fresh copy of the repository can run it. If the saved files are the ones that the pages were
written from, no page changes. It was added in stage 7.

Tests compare each page in the repository with the page that the code writes, and the saved
files with their fingerprints. So a number that someone changes by hand is noticed.

**The rules for printing a table:**

- It has at most 120 rows. More would be a list of data, not a table of totals.
- No column names a single customer, product or home: no id, no key, no code, no age and no
  postal code.
- Every text in it is a plain label, such as "Both channels". Nothing looks like an id.
- No count of customers, shopping days or customer-weeks lies between 1 and 9. A count of
  nobody is fine.
- Every row has its own key.

Two tables are printed by rules of their own, because they show example customers: the list of
the result tables marks them as tables of examples. Such a table may hold at most six labels,
"Customer A" to "Customer F", and at most 72 rows. Only in such a table may a column hold
words of the products table, and each such column is named in that list. A word of a product
has to be 1 to 80 characters long, without a line break, a tab or blanks at its ends, and it
may not look like an id. A column that ends in `_id`, `_key` or `_code` is refused there too,
and so are an age and a postal code. In every table of totals a column with the name of a
product is refused, as before.

The fourth rule is why one week of `kpi_weekly` has no split by sales channel. In the week from
29 Apr 2020 one channel had fewer than ten customers. The SQL leaves the split of such a week
empty, a check in dbt makes sure that it does, and the job would refuse to print if it did not.

The checks that GitHub runs on every change apply the same rules to the tables of the sample,
without printing a number. A number from the sample is not a result.

### Working out the answers again

1. Open the **Actions** tab of the repository, choose **Build the tables** and click
   **Run workflow**. When it has passed, do the same with **Print the answers**. The models
   learn again only if the program of the likely-buyer job, one of its libraries or the data
   has changed. Otherwise the job keeps its stored tables. The replay, the what-to-show job
   and the job of the live lists do the same, and so do the two jobs of the final list and
   the job of the yes or no rule for vouchers. If only the tables of the voucher test are to
   be built anew, with that rule, **Build the discount tables** does that and reads far less
   data. **Build the discount score** does the same for the tables of the discount score, and
   **Build the final list** for the final list.
2. Save the log of the job as a text file. With GitHub's command-line tool, where `JOB` is
   the number at the end of the address of the job's page:

       gh api repos/msaiabhinav/Shopper-Recommendation/actions/jobs/JOB/logs > the_log.txt

3. Save the tables, with the number of the run from the address of its page:

       uv run python -m retail.reports.collect_answers --log the_log.txt --run 1234567890

   It prints how each table differs from the copy saved before. Read that list. A table that
   is marked as changed, although neither the data nor its SQL changed, is a fault to look
   into.

4. Draw the charts and write the fourteen pages:

       uv run python -m retail.reports.findings
       uv run python -m retail.reports.markdown_page
       uv run python -m retail.reports.target_page
       uv run python -m retail.reports.model_page
       uv run python -m retail.reports.replay_page
       uv run python -m retail.reports.groups_page
       uv run python -m retail.reports.moves_page
       uv run python -m retail.reports.lists_page
       uv run python -m retail.reports.ranked_page
       uv run python -m retail.reports.judged_page
       uv run python -m retail.reports.voucher_page
       uv run python -m retail.reports.score_page
       uv run python -m retail.reports.final_page
       uv run python -m retail.reports.voucher_rule_page

5. Write the two files of the table of the tests, and its page:

       uv run python -m retail.reports.project_tests
       uv run python -m retail.reports.project_tests_page

   If a verdict has changed, the two files differ from before. Then start **Load the table of
   tests** after the push, so that the two tables in BigQuery follow.

6. Write the page of the test design:

       uv run python -m retail.reports.retailer_test_page

   [retailer_test.md](retailer_test.md) names no run, so it changes only if a figure that it
   reads has changed. It stops if a verdict that one of its sentences leans on is no longer
   the verdict of the saved tables.

7. Run the checks and commit what changed in `reports`, `docs` and `dbt/seeds`.

If the numbers have changed so much that a sentence of a page is no longer true, step 4 stops
and names the sentence. Then the sentence has to be written anew, in `findings.py`, in
`markdown_page.py`, in `target_page.py`, in `model_page.py`, in `replay_page.py`, in
`groups_page.py`, in `moves_page.py`, in `lists_page.py`, in `ranked_page.py`, in
`judged_page.py`, in `voucher_page.py`, in `score_page.py`, in `final_page.py` or in
`voucher_rule_page.py`.

### The same on every build

The data does not change, so every build should give the same tables. Step 1.3 found one
table that did not. `spend_by_customer_percentile` puts the customers in a line by what they
spent and cuts the line into hundredths. Spend is a sum of decimal numbers. BigQuery does not
add such numbers in the same order on every build, so the last digits of a sum differ from one
build to the next. Customers who spent exactly the same then stood in another order each time,
and some changed sides at a cut. Between two builds 74 of the 100 rows had other counts of
pieces, by 41 pieces at most, in rows of 13,630 pieces and more. No figure on the findings page
changed.

The table now sorts by the spend as a whole number, in billionths of the data's price unit,
and customers who are level stand in the order of their customer number
([decisions.md](decisions.md) has the decision). A whole number adds up the same in any order.

After the fix the full tables were built twice on 25 Dec 2026 and printed twice (print runs
[51864362312](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/51864362312)
and
[51864785766](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/51864785766)).
The two prints were compared:

- Every count is the same in all 21 tables.
- Nine tables are the same in every digit: the seven tables of the markdown check,
  `return_rates` and `range_newness_weekly`. They hold counts and shares of counts only.
- The other twelve differ only in the last digits of decimal numbers such as spend. The
  comparison counts two decimal numbers as the same if they differ by less than a billionth of
  their size, and the pages round long before that.

The rule that follows is in `CLAUDE.md`: never sort, rank or cut by a sum of decimal numbers.

Step 2.1 built the full tables once more on 25 Dec 2026 (print run
[51875955009](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/51875955009)),
and the 21 tables of stage 1 were compared with their saved copies in the same way. The result
was the same again: every count the same, the same nine tables the same in every digit, and
the other twelve different only in the last digits of decimal numbers. The two new tables
hold counts and shares of counts only.

Step 2.2 built the full tables once more on 26 Dec 2026 (print run
[51986353697](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/51986353697)),
and the 23 older tables were compared with their saved copies in the same way. Every count was
the same again. Eleven tables were the same in every digit: the nine named above and the two
of step 2.1. The other twelve differed only in the last digits of decimal numbers. The five
tables of the model comparison were saved for the first time, so there was nothing to compare
them with. On the full data the models learned once, and the job does not run again while
nothing changes. That a second run writes the same tables is tested on made-up rows.

Step 2.3 built the full tables once more on 26 Dec 2026 (print run
[52006284099](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52006284099)),
and the 28 older tables were compared with their saved copies in the same way. Every count was
the same again. Sixteen tables were the same in every digit: the eleven named above and the
five of the model comparison. The job that compares the models found nothing changed in that
build and kept its tables, so dbt built the five result tables from the same scores as
before. The other twelve differed only in the last digits of decimal numbers. The two tables
of the replay were saved for the first time, so there was nothing to compare them with. On
the full data the replay ran once, and its job does not run again while nothing changes. That
a second run writes the same tables is tested on made-up rows.

Step 2B.1 built the full tables once more on 26 Dec 2026 (print run
[52036393826](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52036393826)),
and the 30 older tables were compared with their saved copies in the same way. Every count was
the same again. Eighteen tables were the same in every digit: the sixteen named above and the
two of the replay. Both model jobs found nothing changed in that build and kept their tables,
so dbt built the result tables of the comparison and of the replay from the same scores as
before. The other twelve differed only in the last digits of decimal numbers. The four tables
of the customer groups were saved for the first time, so there was nothing to compare them
with. They hold counts and shares of counts. What a group spent is added up as a whole
number of billionths of a price unit and divided only at the end, so it comes out the same
on every build.

Step 2B.2 built the full tables once more on 27 Dec 2026 (print run
[52134878250](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52134878250)),
and the 34 older tables were compared with their saved copies in the same way. Every count was
the same again. Twenty-two tables were the same in every digit: the eighteen named above and
the four of the customer groups. Both model jobs found nothing changed in that build and kept
their tables. The other twelve differed only in the last digits of decimal numbers. The two
tables of the moves were saved for the first time, so there was nothing to compare them with.
They hold counts and shares of counts. What a group spent in a year is added up as a whole
number of billionths of a price unit and divided only at the end, so it comes out the same on
every build.

Step 4.1 built the full tables once more on 27 Dec 2026 (print run
[52177193909](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52177193909)),
and the 36 older tables were compared with their saved copies in the same way. Every count was
the same again. Twenty-four tables were the same in every digit: the twenty-two named above
and the two of the moves. Both model jobs found nothing changed in that build and kept their
tables. The other twelve differed only in the last digits of decimal numbers. The four tables
of the two simple lists were saved for the first time, so there was nothing to compare them
with. They hold counts and shares of counts. The measure of the competition is added up as a
whole number of parts and divided only at the end, so it comes out the same on every build.

Step 4.2 built the full tables once more on 27 Dec 2026 (print run
[52208773467](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52208773467)),
and the 40 older tables were compared with their saved copies in the same way. Every count was
the same again. Twenty-eight tables were the same in every digit: the twenty-four named above
and the four of the two simple lists. Both older model jobs found nothing changed in that
build and kept their tables. The other twelve differed only in the last digits of decimal
numbers. The seven tables of the ranked list were saved for the first time, so there was
nothing to compare them with. They hold counts and shares of counts. On the full data the
what-to-show job ran once, and it does not run again while nothing changes. Its model has a
fixed seed and reads whole numbers only, and its score is rounded to a whole number of
billionths before the lists are cut. That a second run writes the same lists is tested on
made-up rows.

Step 4.3 built the full tables once more, in a run that was started late on 27 Dec 2026, and
they were printed on 28 Dec 2026 (print run
[52233458174](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52233458174)).
The 47 older tables were compared with their saved copies in the same way. Every count was
the same again. Thirty-five tables were the same in every digit: the twenty-eight named above
and the seven of the ranked list. All three older model jobs found nothing changed in that
build and kept their tables, so the lists of the first look are the lists of step 4.2. The
other twelve differed only in the last digits of decimal numbers. The ten tables of the
judgement were saved for the first time, so there was nothing to compare them with. The eight
tables of totals hold counts and shares of counts, and the two tables of the examples hold
labels, counts and names. On the full data the job of the live lists ran once, and it does
not run again while nothing changes. It uses the program of step 4.2, so its lists come out
the same on every run for the same reasons. That a second run writes the same lists is
tested on made-up rows.

Step 3.1 built only the three tables of the voucher test, on 28 Dec 2026, and then all 60
tables were printed (print run
[52360612711](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52360612711)).
The 57 older tables were compared with their saved copies in the same way, and all 57 were
the same in every digit. No full build had run: the tables of the earlier steps stood as the
build of 27 Dec 2026 had left them, so even the twelve tables with sums of decimal numbers
could not differ. The three tables of the voucher test were saved for the first time, so
there was nothing to compare them with. They hold counts, shares of counts with their
ranges, and the two figures of each fact. Those two figures are worked out from averages of
decimal numbers, which can differ in their last digits from build to build. So the table
rounds them, to six and to four places, and nothing is sorted, ranked or cut by them. In
`reporting` the three tables were built once.

Step 3.3 built only the tables of the discount score, on 28 Dec 2026, and then all 66 tables
were printed (print run
[52408924653](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52408924653)).
The 60 older tables were compared with their saved copies in the same way, and all 60 were the
same in every digit. No full build had run, so even the twelve tables with sums of decimal
numbers could not differ. The six tables of the discount score were saved for the first time,
so there was nothing to compare them with. They hold counts and shares of counts. Both parts of
the score are worked out in whole numbers, and so are the score and the answer, so nothing in
them depends on the order in which BigQuery adds numbers up. From the full data the tables were
built once.

Step 5.1 built only the final list, late on 28 Dec 2026, and then all 72 tables were printed
on 29 Dec 2026 (print run
[52549811499](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52549811499)).
The 66 older tables were compared with their saved copies in the same way, and all 66 were the
same in every digit. No full build had run, so even the twelve tables with sums of decimal
numbers could not differ. The six tables of the final list were saved for the first time, so
there was nothing to compare them with. They hold counts and shares of counts. The order of
the customers comes from the scores of the purchase model, which the job writes once and
keeps: it does not run again while neither its program nor what it reads changes. The lists
of products come from the program of step 4.2, whose scores are whole numbers. Both parts of
the discount score are worked out in whole numbers. So nothing in the six tables depends on
the order in which BigQuery adds numbers up. From the full data the list was built once.

Step 3.2 built only the tables of the voucher test, on 29 Dec 2026, and then all 78 tables were
printed (print run
[52632588940](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52632588940)).
The 72 older tables were compared with their saved copies in the same way, and all 72 were the
same in every digit. No full build had run, so even the twelve tables with sums of decimal
numbers could not differ. The three tables of step 3.1 were built a second time in that run,
because the job builds everything that reads the voucher test. They came out the same in every
digit, with their rounded figures. The six tables of the yes or no rule for vouchers were saved
for the first time, so there was nothing to compare them with. They hold counts, shares of
counts with their ranges, and differences of such shares. The scores behind them come from a
job that writes them once and keeps them: it does not run again while neither its program nor
what it reads changes. Its models have a fixed seed, and a score is rounded to a whole number
of billionths before the customers are put in order. The three figures of the second look at
the effect are worked out from sums of decimal numbers, so the table rounds them to eight
places, and nothing is sorted, ranked or cut by them. From the real test the six tables were
built once.

## What this costs

Nothing so far. [setup.md](setup.md) explains the limits.

- **Storage.** The 78 result tables are too small to show in BigQuery's figures. So are the two
  tables of the tests of step 5.2, with twelve rows together. Everything
  together takes 8.63 GiB, which is 86% of the 10 GiB that BigQuery stores for free. It was
  8.57 GiB before step 3.2: the table of the customers of the voucher test takes 19.5 MiB and
  the table of their scores 7.7 MiB, and the datasets of the sample hold both once more, at
  the same size, because the voucher test has no tenth of its own. The two views of the step
  store nothing. It was
  8.33 GiB before step 5.1: the stored list takes 97.5 MiB, the table of its products
  106.0 MiB and the table of its scores 22.7 MiB, and those of the sample take 9.9 MiB,
  10.8 MiB and 2.3 MiB. The five views of the step store nothing. It was
  7.71 GiB before step 3.3: the table of the discount scores takes 541.6 MiB and the table of
  what the buyers paid 35.0 MiB, and those of the sample take 55.1 MiB and 3.6 MiB. It was 7.59
  GiB before step 3.1: the two raw tables of the voucher test take 125.7 MiB, and its two views
  store nothing. It was
  7.48 GiB before step 4.3: the ranked lists of the live weeks take 98.0 MiB, and those of the
  sample 10.0 MiB. The table of the best-sellers of the live weeks is too small to show. The
  lists "Buy again" of the live weeks, the candidates and the hits are not stored at all. It was
  7.37 GiB before step 4.2: the ranked lists take 101.1 MiB, and those of the sample 10.3 MiB.
  The candidates and the hits of the ranked list are not stored at all. It was
  7.35 GiB before step 4.1: the table of the hits of the two lists takes 18.9 MiB, and the one
  of the sample 1.9 MiB. The table of the best-sellers is too small to show. The lists "Buy
  again" are not stored at all. It was
  7.19 GiB before step 2B.2: the table of the moves takes 148.0 MiB, and the one of the
  sample 15.1 MiB. It was
  7.07 GiB before step 2B.1: the table of the customer groups takes 113.3 MiB, and the one of
  the sample 11.5 MiB. It was
  6.78 GiB before step 2.3: the scores of the 12 live weeks take 270.8 MiB, and the scores of
  the sample 27.5 MiB. It was 6.49 GiB before step 2.2: the scores of the 12 judging weeks
  take 269.8 MiB, and the scores of the sample 27.4 MiB. Before step 2.1, which gave
  `fct_customer_week` two more columns, it was 6.36 GiB. The three shared steps of the
  markdown check and the two views of stage 2 are not stored at all.
- **Reading.** No full build has run since step 4.3. With the 855 checks of step 3.2 one would
  read about 113.3 GiB: the 111.8 GiB that the next sentence adds up, and 1.49 GiB for the job,
  the tables and the checks of the yes or no rule for vouchers. That is what the job "Build the
  discount tables" reads more since this step: 2.14 GiB in all
  ([this run](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52626438178)),
  where it had read 0.65 GiB before. Of the 2.14 GiB, 1.36 GiB are its first run of dbt, 0.16
  GiB the job in which the models learn, and 0.62 GiB its second run of dbt. With the 773
  checks of step 5.2 one
  would read about 111.8 GiB: the 111.4 GiB that the next sentence adds up, and 0.35 GiB for
  the 36 checks of the two tables of the tests. That is what the job "Load the table of
  tests" read when it loaded the two tables alone
  ([this run](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52580122273)).
  Loading a file is free, and the two tables held ten rows together then. Since 31 Dec 2026 they
  hold twelve. But BigQuery counts at least 10 MB for every query that reads a table, however small
  the table is, and the 36 checks are 36 queries. With the 737 checks of step 5.1 one
  would read
  about 111.4 GiB: the 86.81 GiB of the last full build, 0.65 GiB for the tables and checks of
  the voucher test, 10.11 GiB for those of the discount score, and 13.85 GiB for the final
  list. That is what the jobs "Build the discount tables", "Build the discount score" and
  "Build the final list" read when each built its tables alone
  ([this run](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52360269532),
  [this run](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52405535478)
  and [this run](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52441501931)).
  The build of the final list read 1.94 GiB for the features and the best-sellers of its week,
  2.55 GiB for the job that puts the customers in order, in which the purchase model learned,
  1.56 GiB for the job that makes the lists of products, and 7.80 GiB for the list, its views,
  its six result tables and their checks.
  A build of the full tables with all 541 checks read 86.81 GiB in the run that
  was started late on 27 Dec 2026
  ([this run](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52227527376)):
  50.55 GiB for dbt up to the features, the tables of the customer groups and of the moves,
  the two simple lists and the best-sellers of the live weeks, 0.67 GiB for the job that
  compares the models, 0.69 GiB for the replay and 0.85 GiB for the what-to-show job, which
  all three found nothing changed, 1.68 GiB for the job of the live lists, which made the
  lists, and 32.37 GiB for the tables and checks that need the scores or the lists. Step 4.3
  reads 19.65 GiB more than the step before it, and nearly all of that is in the last part.
  Its ten shared steps are not stored, so each table and each check that needs one of them
  works it out anew: the lists "Buy again" of the live weeks, the hits of three lists and the
  sources of every product of a ranked list. Its longer checks count a second time, by the
  day. With the 425 checks of step 4.2 it was 67.16 GiB
  ([this run](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52203931645)):
  49.52 GiB for dbt up to the features, the tables of the customer groups and of the moves,
  and the two simple lists, 0.67 GiB for the job that compares the models and 0.69 GiB for
  the replay, which both found nothing changed, 1.68 GiB for the what-to-show job, which
  made the lists, and 14.60 GiB for the tables and checks that need the scores or the lists.
  Step 4.2 reads 11.96 GiB more than the step before it. Its job reads the purchases twice,
  once to see whether anything has changed and once to work with them. Its shared steps are
  not stored, so each table and each check that needs one of them works it out anew from the
  lists and the purchases, and its longer checks count a second time, by the day. With the
  351 checks of step 4.1 it was 55.20 GiB
  ([this run](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52173689840)):
  49.52 GiB for dbt up to the features, the tables of the customer groups and of the moves,
  and the two simple lists, 0.67 GiB for the job that compares the models and 0.69 GiB for
  the replay, which both found nothing changed, and 4.32 GiB for the tables and checks that
  need the scores. Step 4.1 read 7.75 GiB more than the step before it. Its shared steps are
  not stored, so each table that needs one of them works it out anew from the purchases, and
  each of its five longer checks counts a second time, by the day. With the 308 checks of
  step 2B.2 it was 47.45 GiB
  ([this run](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52130591000)):
  41.77 GiB for dbt up to the features, the table of the customer groups and the table of the
  moves, 0.67 GiB for the job that compares the models and 0.69 GiB for the replay, which
  both found nothing changed, and 4.32 GiB for the tables and checks that need the scores.
  With the 274 checks of step 2B.1 it was 45.30 GiB
  ([this run](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52032611694)):
  39.62 GiB for dbt up to the features and the table of the customer groups, 0.67 GiB for the
  job that compares the models and 0.69 GiB for the replay, which both found nothing changed,
  and 4.32 GiB for the tables and checks that need the scores. With the 234 checks of
  step 2.3 it was 43.16 GiB
  ([this run](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52002484830)):
  36.40 GiB for dbt up to the features, 0.67 GiB for the job that compares the models, which
  found nothing changed, 2.19 GiB for the replay, and 3.90 GiB for the tables and checks that
  need the scores. With the 197 checks of step 2.2 it was 41.13 GiB
  ([this run](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/51977540086)):
  36.40 GiB for dbt up to the features, 1.99 GiB for the job that compares the models, in
  which they learned, and 2.74 GiB for the tables and checks that need the scores. With the
  126 checks of step 2.1 it was 36.28 GiB
  ([this run](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/51875589164)).
  With the 108 checks of step 1.3 it was 31.70 GiB, with the 86 checks of step 1.2 about
  22.5 GiB, and in step 1.1 it was 15.62 GiB. Each of the seven tables of the markdown check
  reads 1.2 GiB, because each works out the three shared steps anew. The two tables of step 2.1
  read 123.2 MiB and 184.9 MiB, and a check on one of the two views reads about as little: a
  view is worked out from `fct_customer_week`, which is small. The checks on every change read
  18.51 GiB since step 3.2
  ([these checks](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52620971379)):
  9.52 GiB in the first part, 0.82 GiB in the seven model jobs, of which only the new one had
  work to do, and 8.17 GiB in the last part. About 1.5 GiB of that are the job, the tables
  and the checks of the yes or no rule for vouchers, which learns from the whole voucher test
  in a trial too. In step 5.2 they read
  17.03 GiB
  ([these checks](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52579713731)):
  8.82 GiB in the first part, 0.66 GiB in the six model jobs, which all found nothing
  changed, and 7.55 GiB in the last part. 0.35 GiB of the first part are the 36 checks of
  the two tables of the tests: before the step that part had read 8.47 GiB. The whole run
  read less than the one before it all the same. In that one the two jobs of the final list
  made the order and the products on the sample for the first time, so the six jobs read
  0.86 GiB, and the last part read 7.89 GiB. In step 5.1 they read
  17.22 GiB
  ([these checks](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52437583855)):
  about 2.5 GiB of that are the two jobs, the tables and the checks of the final list. Since
  28 Dec 2026 a change that touches only pages, saved tables, tests or the code that writes a
  page skips the checks in BigQuery and reads nothing. In step 3.3 they read 14.73 GiB
  ([these checks](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52402627360)):
  about 1.4 GiB of that are the tables and checks of the discount score. In step 3.1 they read
  13.34 GiB
  ([these checks](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52354938488)):
  0.65 GiB of that are the tables and checks of the voucher test, which has no tenth of its
  own. Before that they read
  12.69 GiB on the sample since step 4.3, when no model job has to run again
  ([these checks](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52233450403)),
  and 13.03 GiB in the run in which the lists of the live weeks were made on the sample for
  the first time
  ([these checks](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52225082456)).
  In step 4.2 it was 9.86 GiB
  ([these checks](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52208753968)),
  and 10.20 GiB in the run in which the lists were made on the sample for the first time
  ([these checks](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52201931089)).
  In step 4.1 it was 8.28 GiB
  ([these checks](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52172263138)).
  In step 2B.2 it was 7.12 GiB
  ([these checks](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52129348327)).
  In step 2B.1 it was 6.53 GiB. In
  step 2.3 it was 5.69 GiB, and 6.12 GiB in the run in
  which the replay ran on the sample for the first time. In step 2.2 it was 5.30 GiB, and
  5.92 GiB in the run in which the models learned on the sample for the first time. It was
  4.72 GiB in step 2.1, 4.13 GiB and 4.16 GiB in step 1.3 and about 2.9 GiB in step 1.2. These
  figures move a little with what BigQuery still remembers from the last 24 hours:
  [clean_tables.md](clean_tables.md#what-this-costs) explains that. BigQuery reads the first
  1,024 GiB of a month for free. A month with 100 changes to the SQL and 10 full builds would
  read about 2,840 GiB, which is nearly three times that. So changes are pushed together, and
  a full build is started only when a result needs it.
- **Printing.** The job "Print the answers" reads each small table as a whole and sends no
  query. BigQuery counts no data for that: Google lists this way of reading a table among the
  ones that cost nothing
  ([Estimate and control costs](https://docs.cloud.google.com/bigquery/docs/best-practices-costs#preview-data),
  read on 25 Dec 2026).

## What these tables cannot tell

They count what was sold, to whom and when. They cannot say why. The data holds no browsing, no
discounts, no returns, no currency and no order number. [data_card.md](data_card.md) lists
these gaps and says what follows from each, and the findings page repeats the ones that matter
for an answer.
