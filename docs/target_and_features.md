# Who buys next week: the target and the features

<!-- This page is written by src/retail/reports/target_page.py from the saved
     result tables. Change that file and run it again. Do not change this page by hand. -->

Stage 2 of the project asks who is likely to buy. A model will give every customer a score for the
coming week. Before a model is built, two things have to be settled: what exactly it predicts, and
what it may know about a customer. This page settles both. Then it takes a first look at the full
data: 39,135,636 rows, one for each customer who gets a score in each of 40 weeks, and 2,629,819 of
them with a purchase in that week.

This is a personal project on the data that H&M published for a competition on Kaggle. H&M has no
part in it.

## In short

- **What is predicted.** Whether a customer buys at least one piece in a week. A week runs from
  Wednesday to Tuesday, and the answer is yes or no.
- **What a model may know.** How recently, how often and how much the customer bought in the 52
  weeks before that week: 16 numbers, called features. Nothing from the first day of the week on is
  used.
- **Who gets a score.** Every customer who bought in the 52 weeks before the week. That is between
  961,466 and 1,002,318 customers a week.
- **"Yes" is rare.** Over the 40 weeks to learn from, 6.7% of the scored customers bought in their
  week. It was 4.4% in the lowest week and 11.8% in the highest, the week with Black Friday.
- **Some buyers cannot be found.** 11.4% of a week's buyers had no score, because they had not
  bought in the 52 weeks before. No model that is built on purchases can find them.
- **The features say a lot before any model.** Of the customers whose last purchase was 1 to 7 days
  ago, 17.8% bought in the following week. Of those whose last purchase was 183 to 364 days ago,
  1.8% did.
- **No feature looks ahead.** Three guards make sure of it. One of them counts every row a second
  time at every build, straight from the purchases before the cut-off date.
- **The last 12 weeks stay unseen.** They are kept for judging the model. About them this page says
  only how many customers get a score.

## The rules were written first

What is predicted, for whom and from which features was written down before the two tables of this
page were built from the full data. [This
commit](https://github.com/msaiabhinav/Shopper-Recommendation/commit/943ea2b9ab50214b7da726960977c75f55511708)
holds the rules, and [this
run](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/51875589164) built the
tables from the full data for the first time, after it. One more
[commit](https://github.com/msaiabhinav/Shopper-Recommendation/commit/bcb60ca7dfb13d85e0203633f04c3571f407c848)
lies between the two. It gave a step of one check another name, because BigQuery could not read the
first one, and it changed no rule. The order matters. Somebody who sees the numbers first can choose
the target and the features that make a model look good. No rule was changed after the first numbers
were seen. [decisions.md](decisions.md#during-stage-2) has every rule with its reason.

## What is predicted

For one customer and one week: does the customer buy at least one piece in that week? The answer is
yes or no. This is the **target**: what the model has to predict. The weeks are the ones of every
other table of the project. They run from Wednesday to Tuesday and are named by their first day.

The first day of the week is its **cut-off date**. A **feature** is a fact about a customer that the
model is given. A feature may use every purchase up to the day before the cut-off date, and nothing
from the cut-off date on. That is what the retailer knows on the morning of that day: what was
bought until the evening before.

| For the week from 25 Sep 2019 | From | To |
| --- | --- | --- |
| The purchases that the features may use | 26 Sep 2018 | 24 Sep 2019 |
| The cut-off date | 25 Sep 2019 |  |
| The week that is predicted | 25 Sep 2019 | 1 Oct 2019 |

### The weeks

- **52 weeks are predicted:** the weeks of year 2, from 25 Sep 2019 to 22 Sep 2020. Each of them has
  52 full weeks of data before it. So every customer is described from a stretch of the same length,
  whichever week is predicted.
- **The first 40 are the weeks to learn from,** from 25 Sep 2019 to 30 Jun 2020. Every figure on
  this page about buying comes from them.
- **The last 12 are the live weeks,** from 1 Jul 2020 to 22 Sep 2020. In step 2.3 the model is
  judged on them one by one, as if they were happening now. A week that was looked at while the
  model was built is no fair test any more. So the result tables leave empty what happened in a live
  week. This page and its table only say how many customers get a score in them, which is known on
  the cut-off date of each week. For a later live week that number counts purchases of the live
  weeks before it too. So it shows whether the number of customers with a purchase in the last year
  went up or down, and nothing about how many of the scored customers bought.
- **A piece that was returned later counts as bought.** The data holds no returns.

## Who gets a score

A customer has a row for a week if they bought at least one piece in the 52 weeks before its cut-off
date. Everybody else has no row for that week and gets no score. Purchases are all that is known
about a customer on a given day. The customer file has no dates, so it cannot say whether somebody
who first buys later was already a customer on the cut-off date.

- The number of scored customers lies between 961,466, in the week from 26 Feb 2020, and 1,002,318,
  in the week from 25 Sep 2019. The data holds 1,362,281 customers who bought at least once.
- In the first week these are exactly the customers who bought in year 1: the kept and the lost
  customers of [question
  6](findings.md#6-how-many-of-the-first-years-customers-were-kept-in-the-second-year) on the
  findings page, added up.
- Over all 52 weeks that makes 50,967,878 rows, one for each scored customer in each week. This page
  calls such a row a **customer-week**. 39,135,636 of them are in the 40 weeks to learn from.

### Some buyers have no score

![Line chart of the share of a week's buyers who had no score, for the 40 weeks to learn from. In most weeks it is near 10 percent. It rises to 18% in April 2020, in the weeks without sales through channel 1, and falls back. The live weeks are a grey band without a line.](../reports/target_and_features/charts/buyers_without_a_score_by_week.png)

A customer who buys in a week without having bought in the 52 weeks before has no row for that week.
They are new, or they are back after more than a year. Counted week by week, the 40 weeks to learn
from have 2,966,969 buyers, and 337,150 of them had no score: 11.4%. A customer who buys in several
weeks is counted in each of them.

- The share was lowest in the week from 18 Dec 2019 with 8.7%, and highest in the week from 15 Apr
  2020 with 17.7%.
- The five highest weeks are the five weeks of spring 2020 in which nothing was sold through channel
  1, from 25 Mar 2020 to 28 Apr 2020. In them between 16.5% and 17.7% of the buyers had no score.
- Before March 2020 the highest week was the week with Black Friday, with 14.2%.

**What it means.**

- No model that is built on purchases can find these buyers, however good it is. Over the 40 weeks
  it can find 88.6% of the buyers at best.
- The design reads a model out as the share of next week's buyers that are among the tenth of the
  customers it puts first. That share can count all buyers of the week, or only the buyers with a
  score, and the two differ. Step 2.3 has to say which one it shows.

The numbers: [target_weekly.csv](../reports/target_and_features/target_weekly.csv). The SQL:
[target_weekly.sql](../dbt/models/reporting/target_weekly.sql).

## How often the answer is yes

![Line chart of the share of the scored customers who bought in the week, for the 40 weeks to learn from. Most weeks lie between 5 and 8 percent. The highest point is 12% in the week with Black Friday, and the last two weeks of June 2020 reach 11%. The live weeks are a grey band without a line.](../reports/target_and_features/charts/share_who_bought_by_week.png)

The 40 weeks to learn from hold 39,135,636 customer-weeks, and 2,629,819 of them are a yes: 6.7%. So
in a week about one scored customer in 15 buys.

- **The share follows the calendar.** The highest week is the week with Black Friday, with 11.8%.
  Then come the last two weeks of June 2020, with 10.9% and 10.5%, and the week before Christmas,
  with 9.6%. The first three are also the three of these 40 weeks in which the most pieces were
  sold. The [findings page](findings.md#1-how-do-sales-move-from-week-to-week-through-the-year)
  follows the sales through the year.
- **The lowest week is the week from 18 Mar 2020,** with 4.4%. It is the week before the five weeks
  in which nothing was sold through channel 1. In those weeks the share was between 4.4% and 6.6%.
- **The highest week has 2.7 times the share of the lowest.**

**What it means.**

- **Counting right answers is no way to judge a model.** A model that says no for everybody is right
  for 93.3% of the customer-weeks and finds not one buyer. So a model is judged by how many of a
  week's buyers are among the customers it puts first.
- **A model is compared week by week.** The share of buyers changes a lot from week to week, so a
  number of buyers found says little without its week. The model and the simple rule it has to beat
  are therefore compared in the same week, on the same customers.
- **The weeks to learn from hold an unusual spring.** Five of the 40 weeks are the weeks without
  sales through channel 1. A model learns from them as from any other week, and a result that rests
  on them says so.

The numbers: [target_weekly.csv](../reports/target_and_features/target_weekly.csv). The SQL:
[target_weekly.sql](../dbt/models/reporting/target_weekly.sql).

## The features

Every feature is counted from the customer's own purchases in the 52 weeks before the cut-off date,
and from nothing else. A feature that looked back to the start of the data would see one year of
purchases in September 2019 and two years in September 2020. The same number would then mean
different things in different weeks.

| Feature | What it says about the customer | Values |
| --- | --- | --- |
| `days_since_last_purchase` | Days from the last day with a purchase to the cut-off date | 1 to 364 |
| `weeks_since_first_purchase` | Weeks from the first purchase of the 52 weeks to the cut-off date | 1 to 52 |
| `weeks_with_purchase_last_4`, `_last_13`, `_last_52` | In how many of the last 4, 13 and 52 weeks the customer bought | 0 to 4, 0 to 13, 1 to 52 |
| `shopping_days_last_4`, `_last_13`, `_last_52` | On how many days of those weeks | 0 to 28, 0 to 91, 1 to 364 |
| `pieces_last_4`, `_last_13`, `_last_52` | How many pieces in those weeks | 0 or more, and at least 1 in the 52 weeks |
| `spend_in_billionths_last_4`, `_last_13`, `_last_52` | What the pieces cost together, in billionths of a price unit | 0 or more, and more than 0 in the 52 weeks |
| `pieces_channel_2_last_52` | How many of the pieces of the 52 weeks came through sales channel 2 | 0 to all of them |
| `weeks_with_purchase_a_year_ago` | In how many of four weeks a year ago the customer bought: the week a year before the week that is predicted, and the three after it | 0 to 4 |

That makes 16 features. The names with `_last_4`, `_last_13` and `_last_52` at the end are three
columns each.

**Added on 26 Dec 2026.** The owner of the project asked for more features before the models of step
2.2 are compared. The view now holds 14 more columns behind these, so 30 features in all.
[decisions.md](decisions.md#during-stage-2) lists the new ones and gives the reasons. They follow
the rules of this page: whole numbers, counted from the 52 weeks before the cut-off date, behind the
same three guards. The numbers and the charts of this page stay as they are: its first look uses
three of the 16 features above.

- **How recently, how often, how much.** These are the plainest things a retailer knows about a
  customer.
- **Three stretches of time side by side.** The last 4, 13 and 52 weeks together show whether a
  customer buys more or less than before.
- **A year ago.** Step 1.2 found that sales follow the time of the year. So one feature asks whether
  the customer bought at this time a year ago.
- **Whole numbers only.** Spend is added up as whole billionths of a price unit. A sum of decimal
  numbers changes in its last digits from one build to the next, as step 1.3 found. A model sorts
  and cuts customers by their features, so the same customer could fall on another side of a cut.
  Whole numbers come out the same every time.
- **Two views.** `features_customer_week` holds the features and `labels_customer_week` the answer,
  one row per customer and week each. They are views: BigQuery stores nothing for them and works the
  rows out from `fct_customer_week` when they are read.
  [erd.md](erd.md#the-features-and-the-labels-of-stage-2) shows how they connect.

### What is not used

- **No label for reduced prices.** The [markdown check](markdown_check.md) found that a markdown
  cannot be read from the prices. The owner of the project decided that no such label goes into a
  model of stage 2.
- **Nothing from the customer file:** not the age, the club status, the newsletter or the two flags.
  The file is one list without a date. A value in it may describe the customer at the end of the
  data, which is after every cut-off date, and no check could prove otherwise.
- **Not the time of the year of the week that is predicted.** Each week of the year occurs only once
  in the weeks to learn from, so a model could only learn that one week by heart.
- **Not which products were bought.** What a customer buys is the question of stage 4.

## Three guards against looking ahead

A feature that uses a purchase from the week it predicts, or from a later week, has seen the future.
A model that is built on it looks better than it is, and the mistake is easy to make and hard to
see. The design asks for a test that fails the build if it happens. There are three guards, and a
test of the guards.

- **A check on the real data, at every build.** For every customer-week it counts the pieces, the
  shopping days, the spend and the last purchase a second time: day by day, straight from the
  purchases of the 364 days before the cut-off date. Then it compares them with the features. [The
  check](../dbt/tests/features_use_only_purchases_from_before_the_cut_off.sql) went through all
  50,967,878 customer-weeks in the [first build from the full
  data](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/51875589164) and found no
  difference.
- **A test that takes the future away.** On made-up rows, every purchase from a cut-off date on is
  removed. No feature up to that week may change.
- **A second calculation.** Every feature and every label is worked out once more in plain Python,
  day by day, and compared with what the SQL gives.
- **A test of the guards.** A copy of the features is made to look ahead on purpose, in two ways.
  The first two guards have to notice both.

The made-up rows are in [tests/test_target_and_features.py](../tests/test_target_and_features.py).
They test the SQL and feed no result on this page.

## A first look: do the features say anything?

Before any model: three features, each cut into a few groups, and for every group the share of its
customers who bought in the week that followed. If a feature says something about buying, the share
differs from group to group. The groups are round steps that were fixed before any figure was looked
at. Counted is every customer-week of the 40 weeks to learn from: 39,135,636. A customer who is
scored in all 40 weeks is counted 40 times, and can be in another group each time. The three charts
share one scale.

### By the days since the last purchase

![Bar chart of the share of customers who bought in the following week, in seven groups by the days since their last purchase. The bars get shorter from 17.8% for 1 to 7 days to 1.8% for 183 to 364 days.](../reports/target_and_features/charts/bought_by_days_since_last_purchase.png)

| Last purchase before the cut-off date | Customer-weeks | Of all customer-weeks | Bought in the following week | Of all that bought |
| --- | ---: | ---: | ---: | ---: |
| 1 to 7 days | 2,916,250 | 7.5% | 17.8% | 19.7% |
| 8 to 14 days | 2,362,067 | 6.0% | 13.4% | 12.0% |
| 15 to 28 days | 3,858,035 | 9.9% | 11.3% | 16.6% |
| 29 to 56 days | 5,623,442 | 14.4% | 8.6% | 18.4% |
| 57 to 91 days | 5,119,525 | 13.1% | 6.4% | 12.5% |
| 92 to 182 days | 8,818,019 | 22.5% | 4.1% | 13.7% |
| 183 to 364 days | 10,438,298 | 26.7% | 1.8% | 7.1% |

Read the first line like this. 7.5% of the customer-weeks belong to customers who bought in the 7
days before the cut-off date. 17.8% of them bought in the following week. That is 19.7% of all
customer-weeks that bought.

- **The longer ago the last purchase, the fewer customers buy.** The share falls from group to
  group, from 17.8% to 1.8%.
- Customers who bought in the last four weeks are 23.3% of the customer-weeks and 48.4% of those
  that bought.
- More than a quarter of the customer-weeks, 26.7%, belong to customers whose last purchase is more
  than half a year old. They bring 7.1% of the customer-weeks that bought.
- The first group are the customers who bought in the week before. The findings page counted the
  same for the weeks of year 1: 19.1% of the customers of a week bought again in the very next week
  ([question 4](findings.md#4-how-many-customers-come-back-after-a-purchase-and-how-soon)). In these
  weeks of year 2 it was 17.8%.

### By the weeks with a purchase in the last 52 weeks

![Bar chart of the share of customers who bought in the following week, in seven groups by the number of weeks with a purchase in the last 52 weeks. The bars get longer from 1.8% for 1 week to 51.4% for 27 to 52 weeks.](../reports/target_and_features/charts/bought_by_weeks_with_purchase.png)

| Weeks with a purchase | Customer-weeks | Of all customer-weeks | Bought in the following week | Of all that bought |
| --- | ---: | ---: | ---: | ---: |
| 1 week | 13,869,819 | 35.4% | 1.8% | 9.5% |
| 2 weeks | 6,181,176 | 15.8% | 3.7% | 8.6% |
| 3 to 4 weeks | 7,073,923 | 18.1% | 5.9% | 15.9% |
| 5 to 8 weeks | 6,959,508 | 17.8% | 9.9% | 26.3% |
| 9 to 13 weeks | 3,301,897 | 8.4% | 16.3% | 20.4% |
| 14 to 26 weeks | 1,614,414 | 4.1% | 27.2% | 16.7% |
| 27 to 52 weeks | 134,899 | 0.3% | 51.4% | 2.6% |

- **The more weeks with a purchase, the likelier the next one.** The share rises from group to
  group, from 1.8% to 51.4%.
- The largest group are the customers who bought in one week only: 35.4% of the customer-weeks.
- Customers who bought in more than half of the weeks are a small group, 0.3% of the customer-weeks.
  About one in two of them buys in the following week.
- Customers with 9 or more weeks with a purchase are 12.9% of the customer-weeks and 39.7% of those
  that bought.

### By the weeks with a purchase a year ago

![Bar chart of the share of customers who bought in the following week, in five groups by the number of weeks with a purchase among four weeks a year ago. The bars get longer from 5.1% for none of the four weeks to 36.6% for all four.](../reports/target_and_features/charts/bought_by_weeks_a_year_ago.png)

| Weeks with a purchase a year ago | Customer-weeks | Of all customer-weeks | Bought in the following week | Of all that bought |
| --- | ---: | ---: | ---: | ---: |
| None of the 4 weeks | 29,124,245 | 74.4% | 5.1% | 56.8% |
| 1 of the 4 weeks | 7,685,142 | 19.6% | 9.3% | 27.2% |
| 2 of the 4 weeks | 1,855,347 | 4.7% | 16.1% | 11.4% |
| 3 of the 4 weeks | 400,762 | 1.0% | 24.5% | 3.7% |
| All 4 weeks | 70,140 | 0.2% | 36.6% | 1.0% |

- 74.4% of the customer-weeks belong to customers who bought in none of the four weeks a year ago.
  5.1% of them bought in the following week.
- **With every week more, the share rises,** up to 36.6% for the customers who bought in all four
  weeks.
- **This does not show that the time of the year matters.** A customer who bought in all four weeks
  a year ago may simply be a customer who buys often at any time of the year. The three features
  overlap. One feature at a time cannot say what each adds to the others. That is the work of a
  model.

**What the first look says.**

- **Each of the three features orders the customers.** The share that bought rises or falls from one
  group to the next, without an exception.
- **A simple rule will already find many buyers.** A rule such as "customers who bought most often
  come first" needs no model. Step 2.2 builds a rule of this kind as the baseline, and the model has
  to beat it on later weeks. If it does not, the page of step 2.2 says so plainly.
- **It is no model yet.** These are single features in a few groups, on the weeks to learn from. How
  well a model finds the buyers of a week is measured on later weeks only.

The numbers:
[target_by_feature_band.csv](../reports/target_and_features/target_by_feature_band.csv). The SQL:
[target_by_feature_band.sql](../dbt/models/reporting/target_by_feature_band.sql).

## What this page cannot say

- **What happened in the live weeks.** Not how many of the scored customers bought in them, and not
  how any feature goes together with buying. That is looked at in the replay of step 2.3 and not
  before.
- **How good a model will be.** The first look takes one feature at a time. It shows that the
  features carry something, and no more.
- **Why a customer buys.** The data holds purchases only: no browsing, no discounts and no returns.
- **Anything about a customer without a purchase in the last 52 weeks.** Such a customer gets no
  score in that week. A page that shows scores has to say so.
- **A whole year.** The weeks to learn from run from late September to the end of June. The live
  weeks are July to September, a time of the year that a model has not learned from.
- **Money.** Spend is counted in the data's price units, which are not a currency.

## What the owner of the project can change

The design fixes the target, the cut-off date and the live weeks. Four other choices on this page
were made inside this step, and [decisions.md](decisions.md#during-stage-2) marks them as open to
the owner of the project:

- **Who gets a score:** every customer who bought in the last 52 weeks.
- **How far a feature looks back:** 52 weeks.
- **Which features there are:** the 16 of the table above. The owner changed this one on 26 Dec
  2026: step 2.2 added 14 more.
- **What is left out:** the customer file, the time of the year of the week that is predicted, and
  the products.

Each of them can be changed in one SQL file. Another choice gives other numbers in every later step.
So a change is written down in decisions.md first, then the tables are built again, and this page is
written again from them.

## What comes next

- **Step 2.2** adds more features, compares many kinds of models, and tries the best of them against
  a simple rule on later weeks that no model has seen. The design had one LightGBM model here. The
  owner asked for the wider comparison on 26 Dec 2026. [The model comparison](model_comparison.md)
  is its page.
- **Step 2.3** replays the live weeks one by one and reads the result out in business terms, such as
  the share of next week's buyers found among the tenth of the customers that the model puts first.
  [The replay](replay.md) is its page.

## How this page is made

- dbt builds the two views in the dataset `marts`, and two small result tables in the dataset
  `reporting`. Their names start with `target_`, and the SQL is in
  [dbt/models/marts](../dbt/models/marts) and [dbt/models/reporting](../dbt/models/reporting).
- Checks make sure that the views have one row for each customer and week, that no feature uses a
  purchase from its cut-off date on, and that the two result tables add up to the views and to the
  purchases.
- The job "Build the tables" builds the tables from the full data. The job "Print the answers" then
  prints the result tables: [this
  run](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52006284099). Only totals
  are printed, and no count of 1 to 9 customers.
- The printed tables are saved in [reports/target_and_features](../reports/target_and_features),
  each with a fingerprint, so a number changed by hand is noticed.
- `uv run python -m retail.reports.target_page` draws the charts and writes this page from the saved
  tables. A test writes the page once more and compares, so the page and the tables cannot drift
  apart.
