# Who is likely to buy: many models compared, and the best one against a simple rule

<!-- This page is written by src/retail/reports/model_page.py from the saved
     result tables. Change that file and run it again. Do not change this page by hand. -->

Stage 2 of the project asks who is likely to buy. [Step 2.1](target_and_features.md) settled what is
predicted and from which facts. This page is step 2.2. It compares 13 models of many kinds and 3
blends of them, names the best one, and then tries that one against a simple rule that needs no
model. The models learned from 19,629,869 rows, one for each customer who gets a score in each of 20
weeks. They were compared on 7,717,312 rows of 8 later weeks, and the best one was judged on
11,788,455 rows of the 12 weeks after those.

This is a personal project on the data that H&M published for a competition on Kaggle. H&M has no
part in it.

## In short

- **The best model beats the simple rule.** Both conditions that were set in advance hold. Over the
  12 judging weeks together the model found 34.2% of the buyers in its top tenth of the customers,
  and the rule "Bought most often" found 33.0%: +1.2 points, or 10,173 more of 829,303 buyers. It
  found more than the rule in 12 of the 12 weeks, and at least 10 were asked for.
- A tenth of the customers picked by chance would hold 10% of the buyers. The rule finds 3.3 times
  as many as chance, and the model 3.4 times. The model found 283,509 buyers where the rule found
  273,336: 3.7% more.
- **The best of 13 models and 3 blends is "Neural network, 3 layers"** (256, 128 and 64 units,
  dropout 0.3). In the selection weeks it found 159,262 of the 446,991 buyers in its top tenth of
  the customers: 35.6%.
- **The 13 models lie within 0.9 points of each other** on the selection weeks: from 34.7% for
  "Decision tree, 6 levels" to 35.6% for "Neural network, 3 layers". The better simple rule, "Bought
  most often", found 34.5% there.
- **The new features helped.** With the same settings, LightGBM found 158,077 of the 446,991 buyers
  of the selection weeks from the 16 features of step 2.1 and 158,816 from all 55 inputs: 739 more,
  35.5% instead of 35.4%.
- **The best model leans most on the group of inputs "How often"**: shuffle that group among the
  customers of a week, and 18.1% of the buyers it found are no longer found.
- Three of the 12 judging weeks are weeks in which nothing was sold through sales channel 1. Without
  them the model found 34.2% and the rule 33.1%. The live weeks of step 2.3 are the next test.

## The rules were written first

What is compared, how the best model is named and what counts as beating the simple rule was written
down before any model learned from real data: on [the decisions page](decisions.md), under "Step
2.2", and in the code of [this
commit](https://github.com/msaiabhinav/Shopper-Recommendation/commit/1053e67876d41a7fe8102e21ffe94d86f06a4d89).
After that commit the job was first tried on a tenth of the customers, in [these
checks](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/51974164235), whose log
shows counts and times only. Then the models learned from the full data, in [this
run](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/51977540086). No week,
feature, model, setting or rule was changed because of a result.

The design of the project asked for one model, LightGBM, against a simple rule. On 26 Dec 2026 the
owner of the project asked for more: engineer more features first, then try many kinds of models and
find the best one. The model of the first design is one of the candidates here, exactly as it was
designed, so the page can show what the wider comparison added.

## Three sets of weeks

A model can look good in two ways: because it has learned something, or because it was lucky in the
weeks it was measured on. With many models to choose from, the one that comes out on top is partly
the best and partly the luckiest. So the weeks are split in three, in the order of time. The weeks
that pick the best model are not the weeks that judge it.

A row of the data is a "customer-week": one customer who gets a score in one week. A customer gets a
score if they bought in the 52 weeks before the week, as [step 2.1](target_and_features.md) set it.

| Part | What it is for | Weeks | From | To | Customer-weeks | Of them with a purchase in the week |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Training weeks | Every model learns from them | 20 | 25 Sep 2019 | 11 Feb 2020 | 19,629,869 | 1,353,525 (6.9%) |
| Selection weeks | They pick the best model | 8 | 12 Feb 2020 | 7 Apr 2020 | 7,717,312 | 446,991 (5.8%) |
| Judging weeks | The best model against the rule, once | 12 | 8 Apr 2020 | 30 Jun 2020 | 11,788,455 | 829,303 (7.0%) |
| Live weeks | The replay of step 2.3 | 12 | 1 Jul 2020 | 22 Sep 2020 | 11,832,242 | not looked at |

![A line of the share of the scored customers who bought in each week, over the weeks from 25 Sep 2019 to 30 Jun 2020. Above it the three parts: 20 training weeks, 8 selection weeks and 12 judging weeks. The live weeks after them are a grey band without a line. A short bar at the bottom marks the weeks in which nothing was sold through sales channel 1.](../reports/model_comparison/charts/weeks_of_the_plan.png)

Both later parts hold unusual weeks. Nothing was sold through sales channel 1 in two of the 8
selection weeks and in three of the 12 judging weeks. The weeks were taken as they come, in the
order of time.

The numbers: [propensity_model.csv](../reports/model_comparison/propensity_model.csv),
[propensity_contest.csv](../reports/model_comparison/propensity_contest.csv) and
[propensity_lift_weekly.csv](../reports/model_comparison/propensity_lift_weekly.csv). The SQL:
[propensity_model.sql](../dbt/models/reporting/propensity_model.sql),
[propensity_contest.sql](../dbt/models/reporting/propensity_contest.sql) and
[propensity_lift_weekly.sql](../dbt/models/reporting/propensity_lift_weekly.sql).

## The inputs: what a model is given

The owner asked for feature engineering before the models. Step 2.1 had 16 features, counted in SQL
from the purchases before the cut-off date. Step 2.2 added 14 more in SQL, so 30 in all: the same
counts for the last 26 weeks, more about the two sales channels, how many different products were
bought, the largest week, the last week with a purchase, and which of the 52 weeks had a purchase.

29 of the features go to a model as they are. The last one, the list of the weeks with a purchase,
is not a number to learn from by itself. From the features the job works out 26 more numbers:
ratios, such as the pieces per shopping day, and the customer's rhythm, such as the usual wait
between two weeks with a purchase and whether the customer is "due". So a model is given 55 numbers
about a customer in a week. They are called its inputs, and they fall into eight groups.

| Group of inputs | For example | Inputs |
| --- | --- | ---: |
| How recently | Days since the last purchase; Pieces in the last week with a purchase | 5 |
| How often | Weeks since the first purchase of the 52 weeks; Weeks with a purchase, last 4 weeks | 12 |
| How much | Pieces, last 4 weeks; Spend, last 4 weeks | 9 |
| The rhythm | Weeks between the last two weeks with a purchase; Longest break between two weeks with a purchase, in weeks | 5 |
| More or less than before | Share of the weeks with a purchase that lie in the last 4 weeks; Share of the weeks with a purchase that lie in the last 13 weeks | 4 |
| The basket | Different products, counted week by week; Pieces per shopping day | 8 |
| The sales channel | Pieces through sales channel 2, last 52 weeks; Pieces through sales channel 2, last 4 weeks | 9 |
| This time a year ago | Weeks with a purchase among the 4 weeks that began a year ago; 1 if the customer bought in the same week a year ago | 3 |

A model made of decision trees asks about one number at a time. It cannot easily ask "more than 2
pieces per shopping day?". Given that ratio as a number of its own, it can. Every input is worked
out from purchases before the cut-off date only. The new features are added up from the same weeks
of purchases as the first ones, so the three guards of step 2.1 watch over them too.

Still left out, as in step 2.1: a label for reduced prices, everything from the customer file such
as the age, the time of the year of the week that is predicted, and which products were bought. [The
decisions page](decisions.md) has the reasons.

## The models that were compared

The owner asked for many kinds of models. A model is a way to work out a score for each customer
from the inputs: how likely the customer is to buy in the week.

- A **logistic regression** adds up the inputs, each multiplied by a weight, and turns the sum into
  a chance between 0 and 1.
- A **polynomial regression** does the same and is also given squares of features and products of
  two features, so that it can learn that two things matter together, such as "bought recently and
  often". The answer here is yes or no, so it is built as a logistic regression with those extra
  terms.
- A **decision tree** asks one question after the other, such as "was the last purchase less than 20
  days ago?", and ends in a group of customers. Its answer is the share of that group that bought.
- A **random forest** is many decision trees, each grown on other rows, whose answers are averaged.
- **Gradient boosting** builds many small trees, one after the other. Each new tree corrects what
  the trees before it got wrong. LightGBM and XGBoost are two libraries for it, and scikit-learn has
  a third version.
- A **neural network** passes the inputs through layers of simple units. **ReLU** is the rule by
  which a unit passes its sum on: as it is if it is above zero, and as zero otherwise. **Dropout**
  switches a share of the units off by chance while the network learns, so that it learns less by
  heart.
- An **ensemble** is several models that answer together. A random forest and gradient boosting are
  ensembles of trees. A **blend** is the plain average of the chances that two or three models of
  different kinds give.

|  | Candidate | Settings | Inputs | Customer-weeks it learned from |
| --- | --- | --- | ---: | ---: |
| 1 | Logistic regression | 55 inputs on one scale | 55 | 2,000,000 |
| 2 | Polynomial regression | 55 inputs, 136 squares and products | 55 | 2,000,000 |
| 3 | Decision tree, 6 levels | Up to 6 questions in a row | 55 | 2,000,000 |
| 4 | Decision tree, 12 levels | Up to 12 questions in a row | 55 | 2,000,000 |
| 5 | Random forest | 200 trees, each on a tenth of the rows | 55 | 2,000,000 |
| 6 | Gradient boosting, scikit-learn | 200 trees of 31 leaves, learning rate 0.1 | 55 | 2,000,000 |
| 7 | LightGBM, first 16 features | 100 trees of 31 leaves, learning rate 0.1 | 16 | 19,629,869 |
| 8 | LightGBM, 100 trees | 100 trees of 31 leaves, learning rate 0.1 | 55 | 19,629,869 |
| 9 | LightGBM, 500 trees | 500 trees of 63 leaves, learning rate 0.05 | 55 | 19,629,869 |
| 10 | XGBoost, 100 trees | 100 trees of 6 levels, learning rate 0.3 | 55 | 19,629,869 |
| 11 | XGBoost, 500 trees | 500 trees of 6 levels, learning rate 0.05 | 55 | 19,629,869 |
| 12 | Neural network, 2 layers | 64 and 32 units, dropout 0.1 | 55 | 19,629,869 |
| 13 | Neural network, 3 layers | 256, 128 and 64 units, dropout 0.3 | 55 | 19,629,869 |
| 14 | Blend: boosting and network | The average of "XGBoost, 500 trees" and "Neural network, 3 layers" | 55 | averages, learns nothing |
| 15 | Blend: three kinds of boosting | The average of "Gradient boosting, scikit-learn", "LightGBM, 500 trees" and "XGBoost, 500 trees" | 55 | averages, learns nothing |
| 16 | Blend: boosting, network, forest | The average of "XGBoost, 500 trees", "Neural network, 3 layers" and "Random forest" | 55 | averages, learns nothing |

Every setting was fixed in advance, and none was tuned. 7 of the 13 models learned from all
19,629,869 customer-weeks of the training weeks: the ones of the kinds LightGBM, XGBoost and Neural
network. The other six are built with scikit-learn, which holds all its rows in memory at once. They
learned from 2,000,000 customer-weeks drawn by chance, the same ones for each of them. The members
of a blend are the candidates of their kind that found the most buyers in the selection weeks. [The
decisions page](decisions.md) has every setting in full.

Two **simple rules** need no model. "Bought most often" puts the customer with the most weeks with a
purchase in the last 52 weeks first. "Bought most recently" puts the customer with the fewest days
since the last purchase first. A marketing team can make both lists from two numbers it already has.

## The measure: buyers found in the top tenth

Every candidate is measured in the same way. In each week the scored customers stand in a line, the
one with the highest score first, and the line is cut into 100 parts of equal size. The top tenth
are the first ten parts. The measure is the share of the week's buyers who stand in the top tenth.
It answers what a marketing team asks: if we can reach a tenth of our customers, how many of next
week's buyers are among them? A tenth picked by chance would hold 10% of the buyers. Only buyers
with a score are counted here.

## The comparison, on the selection weeks

Every model learned from the training weeks and then put the scored customers of each selection week
in a line. Those weeks hold 7,717,312 customer-weeks, and in 446,991 of them the customer bought:
5.8%. The top tenth of all weeks together are 771,760 customer-weeks.

![Bars for 13 models, 3 blends and 2 simple rules, from the one that found the most buyers in its top tenth down. The longest bar is "Blend: boosting and network" with 35.6%, the shortest "Bought most recently" with 25.5%. A dashed line marks the 10% that chance would find.](../reports/model_comparison/charts/buyers_found_by_candidate.png)

| Candidate | Kind | Buyers found in the top tenth | Share of the buyers | Lowest week | Highest week | Area under the curve | Log loss |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Blend: boosting and network | A blend of models | 159,341 | 35.6% | 34.2% | 39.8% | 0.764 | 0.1951 |
| **Neural network, 3 layers** | A single model | 159,262 | 35.6% | 34.0% | 39.9% | 0.763 | 0.1958 |
| XGBoost, 500 trees | A single model | 159,033 | 35.6% | 34.2% | 39.6% | 0.764 | 0.1949 |
| Blend: three kinds of boosting | A blend of models | 158,989 | 35.6% | 34.1% | 39.7% | 0.764 | 0.1949 |
| Blend: boosting, network, forest | A blend of models | 158,971 | 35.6% | 34.1% | 39.7% | 0.763 | 0.1951 |
| LightGBM, 500 trees | A single model | 158,965 | 35.6% | 34.2% | 39.7% | 0.764 | 0.1949 |
| Neural network, 2 layers | A single model | 158,933 | 35.6% | 34.1% | 39.7% | 0.763 | 0.1948 |
| LightGBM, 100 trees | A single model | 158,816 | 35.5% | 34.1% | 39.6% | 0.763 | 0.1950 |
| XGBoost, 100 trees | A single model | 158,594 | 35.5% | 34.0% | 39.5% | 0.763 | 0.1950 |
| Gradient boosting, scikit-learn | A single model | 158,247 | 35.4% | 33.9% | 39.5% | 0.763 | 0.1951 |
| LightGBM, first 16 features | A single model | 158,077 | 35.4% | 33.9% | 39.3% | 0.763 | 0.1952 |
| Polynomial regression | A single model | 157,919 | 35.3% | 33.8% | 39.3% | 0.763 | 0.1951 |
| Random forest | A single model | 157,859 | 35.3% | 33.8% | 39.4% | 0.762 | 0.1953 |
| Logistic regression | A single model | 157,269 | 35.2% | 33.6% | 39.1% | 0.762 | 0.1953 |
| Decision tree, 12 levels | A single model | 155,369 | 34.8% | 33.1% | 38.8% | 0.756 | 0.1970 |
| Decision tree, 6 levels | A single model | 155,233 | 34.7% | 32.9% | 38.7% | 0.760 | 0.1959 |
| Bought most often | A simple rule | 154,138 | 34.5% | 32.7% | 38.4% | 0.756 |  |
| Bought most recently | A simple rule | 113,945 | 25.5% | 23.9% | 27.3% | 0.708 |  |

- **Which one is the best.** The best single model is "Neural network, 3 layers": it found 159,262
  of the 446,991 buyers. The best blend, "Blend: boosting and network", found 159,341: 79 more,
  which is 0.2 more for every 1,000 buyers. A blend has to add at least one for every 1,000, because
  it costs the work of all its members. It does not, so **the best model is the single model**.
- **Against the simple rules.** On the selection weeks the rules found: "Bought most often" 34.5%
  and "Bought most recently" 25.5%. Every model and every blend found more buyers than the better
  rule.
- **What the feature engineering added.** "LightGBM, first 16 features" is the model as it was first
  designed: LightGBM with the 16 features of step 2.1. "LightGBM, 100 trees" has the same settings
  and all 55 inputs. The first found 158,077 of the 446,991 buyers (35.4%) and the second 158,816
  (35.5%): 739 more.
- **Does a larger setting help?** Set against the plain setting of its kind, the larger one found
  149 more buyers for LightGBM, 439 more buyers for XGBoost and 329 more buyers for the neural
  network. So it found more buyers for three of the three kinds.
- **Two more figures, which decide nothing.** The area under the curve is the chance that a buyer
  picked at random has a higher score than a customer picked at random who did not buy. One half is
  what chance gives. The log loss says how far the chances that a model gives are from what
  happened, and smaller is better. A simple rule gives an order and no chance, so it has no log
  loss. By the area under the curve the first of the models and blends is "LightGBM, 500 trees" with
  0.764.

Several candidates show the same share, because a share is rounded to a tenth of a percent. The
column with the buyers found gives their order. "Lowest week" and "highest week" are the smallest
and the largest share that a candidate found in a single selection week. They show how much the
measure moves from week to week, next to the differences between the candidates.

The numbers: [propensity_contest.csv](../reports/model_comparison/propensity_contest.csv). The SQL:
[propensity_contest.sql](../dbt/models/reporting/propensity_contest.sql).

## The best model against the simple rule, on the judging weeks

The best model, "Neural network, 3 layers", then learned once more, with the same settings, from the
training and the selection weeks together: 27,347,181 customer-weeks from 25 Sep 2019 on. It learned
from every one of them. Then it gave a score to every scored customer of the 12 judging weeks,
11,788,455 scores in all. The job that did this never read what happened in a judging week. That was
counted afterwards, in SQL, for the model and for the two simple rules in the same way.

**The best model beats the simple rule.** Both conditions that were set in advance hold. Over the 12
judging weeks together the model found 34.2% of the buyers in its top tenth of the customers, and
the rule "Bought most often" found 33.0%: +1.2 points, or 10,173 more of 829,303 buyers. It found
more than the rule in 12 of the 12 weeks, and at least 10 were asked for.

The rule to beat is the better of the two simple rules over the judging weeks. That is "Bought most
often" with 33.0%. The other one, "Bought most recently", found 25.7%. A tenth of the customers
picked by chance would hold 10% of the buyers, so the rule finds 3.3 times as many as chance and the
model 3.4 times. The model found 283,509 buyers where the rule found 273,336: 3.7% more.

What that means for a marketing team: of all scored customers of these weeks, 7.0% bought in their
week. Of the customers in the model's top tenth, 24.0% did, and of those in the rule's top tenth,
23.2%.

![Two lines over the 12 judging weeks from 8 Apr 2020 to 30 Jun 2020: the share of each week's buyers that the best model found in its top tenth, and the share that the simple rule "Bought most often" found. Over all weeks together the model found 34.2% and the rule 33.0%. A grey band marks the weeks in which nothing was sold through sales channel 1.](../reports/model_comparison/charts/buyers_found_by_week.png)

| Week from | Scored customers | Of them bought | Best model | Bought most often | Bought most recently | Model minus the rule to beat, in points |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 8 Apr 2020 * | 970,074 | 64,094 | 34.1% | 32.7% | 24.1% | +1.5 |
| 15 Apr 2020 * | 976,315 | 43,313 | 33.9% | 32.0% | 26.7% | +1.9 |
| 22 Apr 2020 * | 978,694 | 55,036 | 34.8% | 32.8% | 26.4% | +2.1 |
| 29 Apr 2020 | 981,436 | 43,184 | 36.2% | 33.7% | 30.3% | +2.5 |
| 6 May 2020 | 981,274 | 55,670 | 35.8% | 34.5% | 26.1% | +1.3 |
| 13 May 2020 | 982,501 | 62,519 | 35.5% | 34.3% | 27.1% | +1.2 |
| 20 May 2020 | 983,271 | 77,020 | 34.1% | 33.2% | 25.5% | +0.9 |
| 27 May 2020 | 985,159 | 76,769 | 33.6% | 32.7% | 26.0% | +0.9 |
| 3 Jun 2020 | 986,672 | 69,996 | 35.0% | 33.9% | 26.7% | +1.2 |
| 10 Jun 2020 | 987,784 | 69,624 | 34.6% | 33.7% | 26.2% | +0.9 |
| 17 Jun 2020 | 987,928 | 108,032 | 32.8% | 31.9% | 23.6% | +0.9 |
| 24 Jun 2020 | 987,347 | 104,046 | 32.5% | 31.6% | 23.8% | +0.9 |
| **All 12 weeks** | 11,788,455 | 829,303 | **34.2%** | 33.0% | 25.7% | +1.2 |

A difference in the last column is worked out before the shares are rounded, so it can be 0.1 away
from the difference of the two rounded shares next to it.

\* Nothing was sold through sales channel 1 in this week. Without these three weeks, over the other
9, the model found 34.2% and the rule 33.1%: +1.1 points. In the three weeks themselves the model
found 34.3% and the rule 32.5%.

The numbers: [propensity_lift_weekly.csv](../reports/model_comparison/propensity_lift_weekly.csv)
and [propensity_model.csv](../reports/model_comparison/propensity_model.csv). The SQL:
[propensity_lift_weekly.sql](../dbt/models/reporting/propensity_lift_weekly.sql) and
[propensity_model.sql](../dbt/models/reporting/propensity_model.sql).

## Fewer customers or more: other cuts of the line

The top tenth is one cut of the line. A marketing team may reach fewer customers or more. The line
of each week was cut at 13 places, and the chart shows for each of them how many of the buyers stand
before it, with straight lines from one cut to the next. The further a line runs above the dashed
one, the better the order.

![Two curves that rise from the lower left to the upper right, above a dashed straight line for customers picked by chance: the buyers found by the best model and by the simple rule "Bought most often" when the first 1 to 100 percent of the customers are reached. At 10 percent the model finds 34.2% and the rule 33.0%.](../reports/model_comparison/charts/buyers_found_by_cut.png)

| The first … of the customers | Customer-weeks | Best model | Bought most often | Bought most recently | By chance |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1% | 117,890 | 6.6% | 6.2% | 3.6% | 1% |
| 2% | 235,779 | 11.1% | 10.5% | 6.4% | 2% |
| 3% | 353,668 | 14.9% | 14.3% | 9.3% | 3% |
| 4% | 471,557 | 18.3% | 17.6% | 11.9% | 4% |
| 5% | 589,446 | 21.4% | 20.5% | 14.5% | 5% |
| 10% | 1,178,891 | 34.2% | 33.0% | 25.7% | 10% |
| 15% | 1,768,336 | 44.1% | 42.6% | 34.9% | 15% |
| 20% | 2,357,776 | 52.3% | 50.9% | 43.1% | 20% |
| 25% | 2,947,216 | 59.3% | 57.8% | 50.5% | 25% |
| 30% | 3,536,654 | 65.4% | 63.7% | 56.8% | 30% |
| 40% | 4,715,520 | 75.4% | 74.0% | 67.6% | 40% |
| 50% | 5,894,377 | 82.9% | 81.7% | 76.5% | 50% |
| 100% | 11,788,455 | 100.0% | 100.0% | 100.0% | 100% |

The first 1 percent of the model's line hold 6.6% of the buyers, which is 6.6 times what chance
would find. For the rule it is 6.2%. For the model and for the rule alike, the first cut of the
table that holds at least half of the buyers is the one at 20 percent.

The numbers: [propensity_lift.csv](../reports/model_comparison/propensity_lift.csv). The SQL:
[propensity_lift.sql](../dbt/models/reporting/propensity_lift.sql).

## What the best model leans on

Which inputs does the best model need? One way to find out works for every kind of model: shuffle
the values of one input among the customers of a week, so that each customer gets somebody else's
value, and count the buyers that the model no longer finds in its top tenth. If nothing changes, the
model does not lean on that input. Several inputs say similar things, such as the pieces and the
spend, so one of them can be shuffled with little loss. That is why each group of inputs is also
shuffled as a whole.

This was measured with "Neural network, 3 layers" as it stood in the comparison, on one customer in
eight of the selection weeks, picked by customer number: 964,204 customer-weeks. There it found
19,735 of 55,637 buyers in its top tenth. The judging weeks were not used for this.

![Bars for the eight groups of inputs: the share of the found buyers that is lost when a group is shuffled. The longest bar is "How often" with 18.1%.](../reports/model_comparison/charts/leans_on_groups.png)

| Group of inputs | Inputs in it | Found buyers lost when it is shuffled |
| --- | ---: | ---: |
| How often | 12 | 18.1% |
| How recently | 5 | 3.2% |
| How much | 9 | 2.3% |
| The rhythm | 5 | 1.4% |
| The sales channel | 9 | 1.2% |
| More or less than before | 4 | 0.8% |
| The basket | 8 | 0.7% |
| This time a year ago | 3 | 0.3% |

The model leans most on the group "How often": with that group shuffled, 18.1% of the buyers it
found are no longer found. Then comes "How recently" with 3.2%. The group that matters least is
"This time a year ago" with 0.3%.

![Bars for the 12 single inputs that matter most, on the same scale. The longest bar is "Days since last purchase" with 2.4%.](../reports/model_comparison/charts/leans_on_inputs.png)

| Input | What it says | Group | Found buyers lost when it is shuffled |
| --- | --- | --- | ---: |
| `days_since_last_purchase` | Days since the last purchase | How recently | 2.4% |
| `weeks_with_channel_2_last_52` | Weeks with a purchase through channel 2 | The sales channel | 1.9% |
| `shopping_days_last_52` | Shopping days, last 52 weeks | How often | 1.1% |
| `shopping_days_last_13` | Shopping days, last 13 weeks | How often | 0.7% |
| `longest_break_in_weeks` | Longest break between two weeks with a purchase, in weeks | The rhythm | 0.7% |
| `weeks_since_first_purchase` | Weeks since the first purchase of the 52 weeks | How often | 0.6% |
| `different_articles_by_week_last_52` | Different products, counted week by week | The basket | 0.6% |
| `pieces_last_4` | Pieces, last 4 weeks | How much | 0.5% |
| `share_of_pieces_in_largest_week` | Share of the pieces in the largest week | The basket | 0.5% |
| `shopping_days_last_4` | Shopping days, last 4 weeks | How often | 0.5% |
| `weeks_with_purchase_last_52` | Weeks with a purchase, last 52 weeks | How often | 0.5% |
| `weeks_with_purchase_last_26` | Weeks with a purchase, last 26 weeks | How often | 0.5% |

Shuffled alone, the input that matters most is `days_since_last_purchase`: 2.4% of the found buyers
are lost. 12 of the 55 inputs lose less than 0.1% when they are shuffled alone. That does not make
them useless: the model has other inputs that say much the same, and it falls back on those.

The numbers:
[propensity_feature_importance.csv](../reports/model_comparison/propensity_feature_importance.csv).
The SQL:
[propensity_feature_importance.sql](../dbt/models/reporting/propensity_feature_importance.sql).

## What this page cannot say

- **How the model does in other weeks.** It was judged on 12 weeks, from 8 Apr 2020 to 30 Jun 2020,
  and in three of them nothing was sold through sales channel 1. Other times of the year may look
  different. The replay of the live weeks in step 2.3 is the next test, on weeks that nothing has
  looked at.
- **Anything about buyers without a score.** A customer who has not bought for a year, or never,
  gets no score and stands in no line. Over the weeks to learn from, 11.4% of a week's buyers were
  such customers, as [step 2.1](target_and_features.md) found. Counting them would lower the shares
  of the model and of the rule alike, so it would not change which of the two finds more.
- **Whether the chances themselves are right.** The measure looks only at the order of the
  customers. Whether 20 of 100 customers with a chance of 20 percent really buy was not checked.
- **What a tuned model could do.** Every setting was fixed in advance, and six of the models learned
  from a part of the rows. A search for better settings might find more buyers. It would need weeks
  of its own to search on.
- **Which differences are more than chance.** The page gives no margin of error. The lowest and the
  highest week of each candidate show how much the measure moves from week to week, and a difference
  smaller than that should be read with care.
- **Whether reaching these customers changes anything.** A customer at the top of the line is likely
  to buy. Whether they buy because of a message, or would have bought anyway, this data cannot say.
  Who buys because of an offer is the question of stage 3.

## What the owner of the project can change

- **The split of the weeks.** 20 weeks to learn from, 8 to pick the best model and 12 to judge it.
  More weeks to judge would leave fewer to learn from.
- **The models and their settings.** Any candidate can be taken out, changed or added, and settings
  can be searched for. That is a new comparison with a new result.
- **How the best model is named.** By the buyers in the top tenth, with a blend only if it adds one
  buyer in 1,000. Another cut than the top tenth would suit a team that reaches fewer customers or
  more.
- **What counts as beating the rule.** More buyers over all judging weeks together and in at least
  10 of the 12 weeks.
- **What is left out of the inputs.** The age and the club status from the customer file, the time
  of the year, and which kinds of products were bought.
- **Who gets a score.** Only customers who bought in the 52 weeks before.

## What comes next

Step 2.3 replays the 12 live weeks one after the other, as if each were the coming week: the best
model scores the customers, and only then is it counted who bought. The read-out is written in
business terms. Before that step the owner of the project decided how "buyers found" is counted
there: as a share of all buyers of a week first, and as a share of the buyers with a score next to
it. [The page of the replay](replay.md) has what came out.

## How this page is made

- dbt builds the features and the answers as two views in the dataset `marts`. The SQL is in
  [dbt/models/marts](../dbt/models/marts).
- The likely-buyer job compares the models, names the best one and stores its scores in the dataset
  `ml`: [src/retail/propensity](../src/retail/propensity). It never reads what happened in a judging
  week, and it never reads a live week. Its log shows counts and times, and nothing about how good a
  model is.
- The models of this page were trained on 26 Dec 2026, with numpy 2.5.5, scipy 1.18.1, scikit-learn
  1.10.0, lightgbm 4.7.0 and xgboost-cpu 3.5.0. Everything that is drawn by chance starts from one
  fixed number, and a test makes sure on made-up rows that two runs write the same tables.
- dbt then checks the tables of the job and builds five small result tables in the dataset
  `reporting`. Their names start with `propensity_`, and the SQL is in
  [dbt/models/reporting](../dbt/models/reporting). How the best model and the simple rules did in
  the judging weeks is counted there.
- Checks make sure that every scored customer of a judging week has exactly one score, that the best
  model had learned only from earlier weeks, that the job and the SQL count the same buyers for the
  simple rules, and that the best model is the one that the written rule names.
- The job "Build the tables" runs all of this on the full data. The job "Print the answers" then
  prints the result tables: [this
  run](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52006284099). Only totals
  are printed, and no count of 1 to 9 customers.
- The printed tables are saved in [reports/model_comparison](../reports/model_comparison), each with
  a fingerprint, so a number changed by hand is noticed.
- `uv run python -m retail.reports.model_page` draws the charts and writes this page from the saved
  tables. A test writes the page once more and compares, so the page and the tables cannot drift
  apart.
