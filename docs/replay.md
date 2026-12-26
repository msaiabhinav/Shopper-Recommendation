# The replay: does the model hold up in weeks it had never seen?

<!-- This page is written by src/retail/reports/replay_page.py from the saved
     result tables. Change that file and run it again. Do not change this page by hand. -->

Stage 2 of the project asks who is likely to buy. [Step 2.1](target_and_features.md) settled what is
predicted and from which facts. [Step 2.2](model_comparison.md) compared many models, named the best
one and found that it beats a simple rule on the weeks it was judged on. This page is step 2.3, the
last step of the stage. It replays the last 12 weeks of the data, from 1 Jul 2020 to 22 Sep 2020, as
if each of them were the coming week: the model gave every customer a score for the week first, and
only then was it read who bought.

Until this step the project had looked at two things about these weeks: how much was sold in each of
them, which step 1.2 showed for every week of the data, and how many customers get a score. Who of
the scored customers bought had not been looked at, and no model had learned from these weeks.

This is a personal project on the data that H&M published for a competition on Kaggle. H&M has no
part in it.

## In short

- **The model holds up in the replay.** Both conditions that were set in advance hold. Over the 12
  live weeks together the model found 31.9% of all buyers in its top tenth of the customers, and the
  rule "Bought most often" found 31.1%: 7,500 more of 917,354 buyers. Counted among the buyers with
  a score, which is the measure of step 2.2, that is 35.4% for the model and 34.5% for the rule. The
  model found more than the rule in 12 of the 12 weeks, and at least 10 were asked for.
- A tenth of the scored customers picked by chance would hold 10% of the buyers with a score, which
  is 9.0% of all buyers of these weeks. The rule finds 3.4 times as many as chance, and the model
  3.5 times. The model found 292,876 buyers where the rule found 285,376: 2.6% more.
- **Step 2.2 next to the replay, by the measure of step 2.2.** In the 12 judging weeks the model
  found 34.2% of the buyers with a score and the rule "Bought most often" 33.0%, a difference of
  +1.2 points. In the 12 live weeks the model found 35.4% and the rule "Bought most often" 34.5%, a
  difference of +0.9 points.
- **What the top tenth is worth.** Of all scored customers of the live weeks, 7.0% bought in their
  week. Of the customers in the model's top tenth, 24.8% did: 3.5 times as many. These customers
  bought 33.5% of all pieces sold in the live weeks, and 34.7% of everything spent in them was
  theirs.
- **The model expected fewer buyers than there were.** The scores of a week, added up, are the
  number of buyers that the model expects among the scored customers. Over the 12 live weeks that
  was 817,548, and 827,494 bought: the forecast was 1.2% too low.
- **9.8% of the buyers of the live weeks had no score.** They are new customers, or customers back
  after more than a year. They stand in no line, so no list that is made from past purchases can
  hold them. That is why the share of all buyers is lower than the share of the buyers with a score.

## The rules were written first

What is replayed, with which model, and what counts as holding up was written down before the replay
ran on real data: on [the decisions page](decisions.md), under "Step 2.3", and in the code of [this
commit](https://github.com/msaiabhinav/Shopper-Recommendation/commit/101cc8c6b871d689d34647ae8b23b748a5a0a809).
After that commit the job was first tried on a tenth of the customers, in [these
checks](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52001105199). Their log
shows counts and times only, and nobody looked at the tables of that trial. Then the replay ran once
on the full data, in [this
run](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52002484830). No week,
feature, model, setting or rule was changed because of a result.

The code that writes this page was pushed before any result was printed as well, in [this
commit](https://github.com/msaiabhinav/Shopper-Recommendation/commit/168e84f432b039ac0833d3731d7b331d17c0e206),
while the replay was still running on the full data. It has a sentence for either outcome, and tests
write the page from made-up tables for each of them. This paragraph was added afterwards, because a
commit cannot name itself. Whatever else was changed on this page after the result was known is
listed on [the decisions page](decisions.md), under "What happened in the replay".

## What was replayed

A replay treats past weeks as if they were still to come. For each of the last 12 weeks of the data,
the model was given only what was known before the week began, and it gave every customer a score:
the chance that the customer buys in that week. Then, and only then, it was read who bought.

|  | Weeks | From | To | Customer-weeks | Of them with a purchase in the week |
| --- | ---: | ---: | ---: | ---: | ---: |
| The weeks the model learned from | 40 | 25 Sep 2019 | 30 Jun 2020 | 39,135,636 | 2,629,819 (6.7%) |
| The live weeks, which it scored | 12 | 1 Jul 2020 | 22 Sep 2020 | 11,832,242 | 827,494 (7.0%) |

A row of the data is a "customer-week": one customer who gets a score in one week. A customer gets a
score if they bought in the 52 weeks before the week, as [step 2.1](target_and_features.md) set it.

**The model** is the best model of [step 2.2](model_comparison.md), "Neural network, 3 layers", with
the same settings. The replay job reads its name from the tables of the comparison. It compares no
models and tunes nothing. The model learned once more, from all 40 weeks before the live weeks: the
training, selection and judging weeks of step 2.2 together, 39,135,636 customer-weeks. It learned
from every one of them. Then it gave a score to every scored customer of all 12 live weeks,
11,832,242 scores in all.

**It was not trained again as the weeks went by.** In the last live week, the newest week it had
learned from was 12 weeks old. The features are fresh in every week: they are counted from the
purchases up to the day before the week begins.

**A score first, then what happened.** The job reads the features of the live weeks without the
answers. It gives all the scores and works out a short code from them, `scores-86fbcb4eeb35f6e9`.
Only then does it read who bought. Tests on made-up rows take the answers of the live weeks away,
and then turn them round, and the scores come out the same to the last digit.

The numbers: [replay_model.csv](../reports/replay/replay_model.csv) and
[replay_weekly.csv](../reports/replay/replay_weekly.csv). The SQL:
[replay_model.sql](../dbt/models/reporting/replay_model.sql) and
[replay_weekly.sql](../dbt/models/reporting/replay_weekly.sql).

## The read-out: next week's buyers found in the top tenth

In each live week the scored customers stand in a line, the one with the highest score first, and
the line is cut into 100 parts of equal size. The top tenth are the first ten parts, as in step 2.2.
The read-out answers what a marketing team asks: if we can reach only this tenth of our customers,
how many of next week's buyers are among them?

The owner of the project decided that the answer is given in two ways. First as a share of **all**
customers who bought in the week. That is what a marketing team sees in its sales. Next to it as a
share of the **buyers with a score**, which is the measure of step 2.2. The two differ by the buyers
without a score: new customers, and customers back after more than a year.

**The model holds up in the replay.** Both conditions that were set in advance hold. Over the 12
live weeks together the model found 31.9% of all buyers in its top tenth of the customers, and the
rule "Bought most often" found 31.1%: 7,500 more of 917,354 buyers. Counted among the buyers with a
score, which is the measure of step 2.2, that is 35.4% for the model and 34.5% for the rule. The
model found more than the rule in 12 of the 12 weeks, and at least 10 were asked for.

The rule to beat is the better of the two simple rules over the live weeks. That is "Bought most
often" with 31.1% of all buyers. It was the rule to beat in the judging weeks of step 2.2 as well.
The other rule, "Bought most recently", found 23.5%. A tenth of the scored customers picked by
chance would hold 10% of the buyers with a score, which is 9.0% of all buyers of these weeks. So the
rule finds 3.4 times as many as chance and the model 3.5 times. The model found 292,876 buyers where
the rule found 285,376: 2.6% more.

![Two lines over the 12 live weeks from 1 Jul 2020 to 22 Sep 2020: the share of all buyers of each week that the model found in its top tenth, and the share that the simple rule "Bought most often" found. Over all weeks together the model found 31.9% and the rule 31.1%.](../reports/replay/charts/live_buyers_found_by_week.png)

| Week from | All buyers | Of them with a score | The model: of all buyers | The model: of the buyers with a score | The rule: of all buyers | The rule: of the buyers with a score | Model minus rule, in points of all buyers |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 Jul 2020 | 85,648 | 77,462 | 30.6% | 33.9% | 29.5% | 32.6% | +1.2 |
| 8 Jul 2020 | 75,996 | 69,016 | 31.5% | 34.7% | 30.6% | 33.7% | +1.0 |
| 15 Jul 2020 | 77,277 | 70,225 | 31.4% | 34.6% | 30.4% | 33.5% | +1.0 |
| 22 Jul 2020 | 80,591 | 72,984 | 31.3% | 34.5% | 30.5% | 33.7% | +0.8 |
| 29 Jul 2020 | 82,802 | 74,785 | 31.6% | 35.0% | 30.8% | 34.1% | +0.8 |
| 5 Aug 2020 | 74,833 | 67,340 | 31.8% | 35.4% | 31.0% | 34.4% | +0.8 |
| 12 Aug 2020 | 71,094 | 64,721 | 33.4% | 36.7% | 32.5% | 35.7% | +0.9 |
| 19 Aug 2020 | 72,035 | 65,129 | 32.7% | 36.1% | 31.9% | 35.3% | +0.7 |
| 26 Aug 2020 | 80,253 | 72,044 | 31.7% | 35.3% | 31.2% | 34.8% | +0.5 |
| 2 Sep 2020 | 75,822 | 67,945 | 32.0% | 35.7% | 31.5% | 35.1% | +0.5 |
| 9 Sep 2020 | 72,019 | 64,547 | 33.0% | 36.8% | 32.2% | 35.9% | +0.9 |
| 16 Sep 2020 | 68,984 | 61,296 | 32.6% | 36.7% | 31.8% | 35.8% | +0.8 |
| **All 12 weeks** | 917,354 | 827,494 | **31.9%** | 35.4% | **31.1%** | 34.5% | +0.8 |

"The rule" in this table is the rule to beat, "Bought most often". A difference in the last column
is worked out before the shares are rounded, so it can be 0.1 away from the difference of the two
rounded shares.

The numbers: [replay_weekly.csv](../reports/replay/replay_weekly.csv). The SQL:
[replay_weekly.sql](../dbt/models/reporting/replay_weekly.sql).

## What the top tenth is worth to a marketing team

The top tenth of a live week holds between 98,220 and 99,060 customers. Two more read-outs say what
reaching them is worth. Neither is part of the verdict.

**How many of them buy.** Of all scored customers of the live weeks, 7.0% bought in their week. Of
the customers in the model's top tenth, 24.8% did, and of those in the rule's top tenth, 24.1%. So a
customer in the model's top tenth was 3.5 times as likely to buy as a scored customer picked by
chance.

**How much of the week's sales they stand for.** The customers of the model's top tenth bought 33.5%
of all pieces sold in the live weeks, and 34.7% of everything spent in them was theirs. For the top
tenth of the rule "Bought most often" it is 32.9% of the pieces and 34.1% of the spend. By pieces
and by spend alike, the model's top tenth stands for more than the rule's. "All" means every
customer, with or without a score. Sales are given as shares, because the prices in the data are
scaled numbers and no currency.

![Three pairs of bars for the 12 live weeks together. The top tenth of the model holds 31.9% of all buyers, 33.5% of all pieces sold and 34.7% of all that was spent. The top tenth of the simple rule "Bought most often" holds 31.1%, 32.9% and 34.1%.](../reports/replay/charts/what_the_top_tenth_stands_for.png)

The numbers: [replay_weekly.csv](../reports/replay/replay_weekly.csv). The SQL:
[replay_weekly.sql](../dbt/models/reporting/replay_weekly.sql).

## The forecast: how many buyers the model expected

A score is the chance that a customer buys in the week. Add up the scores of all scored customers of
a week, and the sum is the number of buyers that the model expects among them. The page of step 2.2
could not say whether these chances are right, because its measure looks only at the order of the
customers. The replay can set them against what happened.

Over the 12 live weeks the model expected 817,548 buyers among the scored customers, and 827,494
bought: the forecast was 1.2% too low. Of the 12 weeks, it was too high in 6 and too low in 6. It
was furthest off in the week from 16 Sep 2020, with 67,466 buyers expected and 61,296 who bought.

As shares of the scored customers: the model expected 6.9% of them to buy in their week, and 7.0%
did. In the 40 weeks that the model had learned from, 6.7% of the scored customers had bought in
their week. The model is given nothing about the time of the year.

In the top tenth of the model's line the forecast was 241,120 buyers, and 292,876 of these customers
bought: 17.7% too low.

The order of the customers and the size of the forecast are two different things. A list can put the
right customers first while the number of buyers it promises is off, and the other way round. A team
that only chooses whom to reach needs the order. A team that plans how many orders to expect needs
the forecast as well.

![Two lines over the 12 live weeks: the number of buyers that the model expected among the scored customers of each week, and the number of scored customers who bought. Over all weeks together 817,548 were expected and 827,494 bought.](../reports/replay/charts/expected_and_real_buyers.png)

| Week from | Scored customers | Expected to buy | Bought | Expected against bought | Top tenth: expected to buy | Top tenth: bought |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 Jul 2020 | 987,952 | 70,191 | 77,462 | −9.4% | 20,873 | 26,238 |
| 8 Jul 2020 | 987,146 | 69,242 | 69,016 | +0.3% | 20,468 | 23,963 |
| 15 Jul 2020 | 985,974 | 68,558 | 70,225 | −2.4% | 20,211 | 24,264 |
| 22 Jul 2020 | 984,078 | 68,336 | 72,984 | −6.4% | 20,134 | 25,206 |
| 29 Jul 2020 | 982,160 | 68,002 | 74,785 | −9.1% | 19,985 | 26,166 |
| 5 Aug 2020 | 983,441 | 68,176 | 67,340 | +1.2% | 20,102 | 23,811 |
| 12 Aug 2020 | 984,537 | 67,847 | 64,721 | +4.8% | 19,985 | 23,779 |
| 19 Aug 2020 | 984,293 | 67,325 | 65,129 | +3.4% | 19,832 | 23,523 |
| 26 Aug 2020 | 985,226 | 67,180 | 72,044 | −6.8% | 19,788 | 25,427 |
| 2 Sep 2020 | 987,669 | 67,625 | 67,945 | −0.5% | 19,924 | 24,226 |
| 9 Sep 2020 | 989,183 | 67,600 | 64,547 | +4.7% | 19,915 | 23,784 |
| 16 Sep 2020 | 990,583 | 67,466 | 61,296 | +10.1% | 19,903 | 22,489 |
| **All 12 weeks** | 11,832,242 | **817,548** | **827,494** | −1.2% | 241,120 | 292,876 |

The numbers: [replay_weekly.csv](../reports/replay/replay_weekly.csv) and
[replay_model.csv](../reports/replay/replay_model.csv). The SQL:
[replay_weekly.sql](../dbt/models/reporting/replay_weekly.sql) and
[replay_model.sql](../dbt/models/reporting/replay_model.sql).

## Buyers without a score

89,860 of the 917,354 buyers of the live weeks had no score: 9.8%. They had not bought in the 52
weeks before their week. They are new customers, or customers who came back after more than a year.
By week the share lay between 9.0% and 11.1%. Over the weeks to learn from it was 11.4%, as [step
2.1](target_and_features.md) found.

These buyers stand in no line, so no list that is made from past purchases can hold them, whether a
model makes it or a simple rule. That is the whole difference between the two shares of the
read-out: the model found 35.4% of the buyers with a score, which is 31.9% of all buyers.

The numbers: [replay_weekly.csv](../reports/replay/replay_weekly.csv). The SQL:
[replay_weekly.sql](../dbt/models/reporting/replay_weekly.sql).

## The judging weeks of step 2.2 next to the live weeks

Step 2.2 judged the model on the 12 weeks before the live weeks. The two results can be set side by
side by the measure of step 2.2, the share of the buyers with a score. The live weeks tell whether
what the judging weeks said is true of later weeks as well, weeks that had no part in building the
model.

|  | Judging weeks, step 2.2 | Live weeks, the replay |
| --- | --- | --- |
| Weeks | 8 Apr 2020 to 30 Jun 2020 | 1 Jul 2020 to 22 Sep 2020 |
| The model had learned from | 28 weeks, 27,347,181 customer-weeks | 40 weeks, 39,135,636 customer-weeks |
| Scored customers | 11,788,455 | 11,832,242 |
| Of them bought in their week | 829,303 (7.0%) | 827,494 (7.0%) |
| The model: buyers with a score found in the top tenth | 34.2% | 35.4% |
| The rule to beat | 33.0% ("Bought most often") | 34.5% ("Bought most often") |
| Model minus rule, in points | +1.2 | +0.9 |
| Weeks in which the model found more than the rule | 12 of 12 | 12 of 12 |

The model found a larger share of the buyers with a score in the live weeks than in the judging
weeks: 35.4% against 34.2%. The rule found a larger share than before: 34.5% against 33.0%. The
difference between the two shrank from +1.2 to +0.9 points.

The two parts are not one test done twice. For the judging weeks the model had learned from 28
weeks, and for the live weeks from 40. Three of the judging weeks were weeks in which nothing was
sold through sales channel 1, and none of the live weeks was. The rule to beat is picked anew on
each part, on the weeks themselves.

![Two lines over 12 judging weeks and 12 live weeks, from 8 Apr 2020 to 22 Sep 2020: the share of each week's buyers with a score that the model found in its top tenth, and the share that the simple rule to beat found. A thin line parts the judging weeks from the live weeks, and the lines are not joined across it. In the judging weeks the model found 34.2% and the rule 33.0%, in the live weeks 35.4% and 34.5%. A short bar at the bottom marks the weeks in which nothing was sold through sales channel 1.](../reports/replay/charts/judging_and_live_weeks.png)

The numbers: [propensity_lift_weekly.csv](../reports/model_comparison/propensity_lift_weekly.csv),
[propensity_model.csv](../reports/model_comparison/propensity_model.csv),
[replay_weekly.csv](../reports/replay/replay_weekly.csv) and
[replay_model.csv](../reports/replay/replay_model.csv). The SQL:
[propensity_lift_weekly.sql](../dbt/models/reporting/propensity_lift_weekly.sql),
[propensity_model.sql](../dbt/models/reporting/propensity_model.sql),
[replay_weekly.sql](../dbt/models/reporting/replay_weekly.sql) and
[replay_model.sql](../dbt/models/reporting/replay_model.sql).

## What this page cannot say

- **Whether reaching these customers changes anything.** A customer at the top of the line is likely
  to buy. Whether they buy because of a message, or would have bought anyway, this data cannot say.
  Who buys because of an offer is the question of stage 3.
- **How the model does at another time of the year.** The live weeks are 12 weeks of one summer,
  from 1 Jul 2020 to 22 Sep 2020. The weeks around Black Friday, which sell the most, are not among
  them.
- **Whether training again every week would find more buyers.** The model learned once, from the 40
  weeks before the live weeks, and then scored all 12 of them. A retailer could let it learn again
  each week. That was not tried.
- **Which differences are more than chance.** The page gives no margin of error. The table by week
  shows how much the shares move from week to week, and a difference smaller than that should be
  read with care.
- **Whether the chances are right for every group of customers.** The forecast was set against what
  happened for all scored customers and for the top tenth. Other parts of the line were not looked
  at.
- **How to reach the buyers without a score.** They are new, or back after more than a year, and
  nothing in their purchases tells them apart before they buy.
- **What a real week would add.** The replay uses weeks of the past. It leaves out everything that
  happens between a score and a purchase in real life: a message that is sent late, a product that
  is sold out, a customer who has moved.

## What the owner of the project can change

- **Which share comes first.** The owner chose the share of all buyers, with the share of the buyers
  with a score next to it. The verdict counts buyers, so it is the same either way.
- **How often the model learns again.** Once, before the live weeks. Learning again every week is
  closer to what a retailer would do, and it means twelve trainings in place of one.
- **What counts as holding up.** More buyers than the better simple rule over all live weeks
  together, and in at least 10 of the 12 weeks.
- **The cut.** The top tenth of the scored customers. A team that reaches fewer customers or more
  would read another cut, as the page of step 2.2 shows for the judging weeks.
- **Which weeks are live.** The last 12 weeks of the data. They can be seen for the first time only
  once, so other live weeks would need data that this project has not looked at.

## What comes next

Stage 2 ends with this page, and [the walkthrough of stage 2](walkthroughs/stage_2.md) tells the
whole stage in plain words. Stage 3 asks another question: who really needs a discount. A model of
this stage says who is likely to buy. It does not say whose buying an offer changes. That takes a
test in which offers were given at random, and which test the project can use is an open point on
[the decisions page](decisions.md).

## How this page is made

- dbt builds the features and the answers as two views in the dataset `marts`. The SQL is in
  [dbt/models/marts](../dbt/models/marts).
- The replay job lets the best model of the comparison learn from the weeks before the live weeks,
  scores the live weeks and stores the scores in the dataset `ml`:
  [src/retail/replay](../src/retail/replay). It reads what happened in a live week only after all
  scores are fixed. Its log shows counts and times, and nothing about how good the model is.
- The replay of this page ran on 26 Dec 2026, with numpy 2.5.5, scipy 1.18.1, scikit-learn 1.10.0,
  lightgbm 4.7.0 and xgboost-cpu 3.5.0. Everything that is drawn by chance starts from one fixed
  number, and a test makes sure on made-up rows that two runs write the same tables.
- dbt then checks the tables of the job and builds two small result tables in the dataset
  `reporting`, `replay_weekly` and `replay_model`. The SQL is in
  [dbt/models/reporting](../dbt/models/reporting). Every figure of this page is counted there, in
  SQL, a second time: the job counts the buyers in Python, and a check makes sure that the two agree
  for each of the three lines in every live week.
- More checks make sure that every scored customer of a live week has exactly one score, that the
  model learned from the weeks before the live weeks and from no other, and that the result tables
  add up to the weekly sales of step 1.2.
- The job "Build the tables" runs all of this on the full data. The job "Print the answers" then
  prints the result tables: [this
  run](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52006284099). Only totals
  are printed, and no count of 1 to 9 customers.
- The printed tables are saved in [reports/replay](../reports/replay), each with a fingerprint, so a
  number changed by hand is noticed.
- `uv run python -m retail.reports.replay_page` draws the charts and writes this page from the saved
  tables. A test writes the page once more and compares, so the page and the tables cannot drift
  apart.
