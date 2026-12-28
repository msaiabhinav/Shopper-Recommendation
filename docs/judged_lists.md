# The judgement: three lists of products on the live weeks, with example customers

<!-- This page is written by src/retail/reports/judged_page.py from the saved
     result tables. Change that file and run it again. Do not change this page by hand. -->

Stage 4 of the project asks what to show each customer: 12 products for a customer and a week. [Step
4.1](simple_lists.md) made two lists by one rule each, the best-sellers and "Buy again". [Step
4.2](ranked_lists.md) built a third list with more effort, the ranked list, and took a first look at
it on weeks that the two simple lists had been tried on before. This page is step 4.3, the
judgement. All three lists are made for the customers who bought in the 12 live weeks, the last
weeks of the data, on which no list of products had been tried.

The page asks whether the ranked list holds up there: does it still find more buyers than "Buy
again", the simple list that step 4.1 named as the list to beat? If it does not, the page says so.
The page also shows what a ranked list looks like, for a few example customers under neutral labels.

This is a personal project on the data that H&M published for a competition on Kaggle. H&M has no
part in it.

## In short

- **The ranked list holds up on the live weeks**, by the check that was written down in advance.
  Over the 12 live weeks together, 11.8% of the buyers bought at least one product of their ranked
  list, and 8.4% bought one of their "Buy again" list. The ranked list had more buyers with a hit in
  12 of the 12 live weeks.
- The ranked list found 30,708 more buyers than "Buy again", which is 39.8% more. In the first look
  of step 4.2 the ranked list had found 33.4% more buyers than "Buy again".
- **Buy again finds more buyers than the best-sellers on the live weeks too.** 8.4% of the buyers
  had a hit on "Buy again" and 4.4% on the best-seller list. "Buy again" had more buyers with a hit
  in 12 of the 12 live weeks.
- Of all the products that the buyers bought, 4.4% stood on their ranked list, 3.0% on their "Buy
  again" list and 1.4% on the best-seller list.
- Of all the products on the ranked lists, 33.8% were products that the customer had bought in the
  52 weeks before, 38.4% came from "Bought together" and 27.8% were best-sellers that the customer
  had not bought.
- Of the hits of the ranked list, 59.8% were on products that the customer had bought before, 27.7%
  on products from "Bought together" and 12.5% on best-sellers that the customer had not bought.
- The model leans most on the inputs of the group "The customer and this product": 53.8% of what it
  gained came from them. The single input with the largest share is "Days since the customer last
  bought this product", with 45.6%.
- By the customer group of 1 Jul 2020, the ranked list had its largest share of buyers with a hit in
  the group "Frequent" (13.9%) and its smallest in the group "No purchase yet" (7.7%).
- For 9.8% of the buyers all three lists hold the same products: the best-sellers of the week. They
  had not bought in the 52 weeks before, so no source knows anything of them. The ranked list can
  only put the best-sellers in another order for them.
- 60.8% of the buyers had 12 or more products of their own. Of them 13.4% had a hit on the ranked
  list, 9.4% on "Buy again" and 4.6% on the best-seller list.
- The first place of the ranked list was bought more often than the last one: by 3.1% of the buyers
  against 0.6%.
- Six example customers show what a ranked list looks like, under neutral labels and with the
  products by name. They were picked by a fixed draw and not for what their lists found, so they are
  no evidence of how good the lists are.
- The live weeks are 12 weeks of one summer, in a year that was no ordinary one. Who bought in them
  had been looked at before this step, though no list of products had been made for them or tried on
  them.
- A hit says that a list named a product that the customer bought. It does not say that showing the
  list would have made them buy it: nobody was shown a list.

## The rules were written first

The weeks, what the model learns from, the list to beat, what the page reads out, the check and how
the example customers are picked were written down before any list was made for a live week from the
real data: on [the decisions page](decisions.md), under "Step 4.3", and in the code of [this
commit](https://github.com/msaiabhinav/Shopper-Recommendation/commit/4479813c9ce0de76ec56ad5a56b9171fdb6d60f3).
One thing had been the choice of the owner of the project before that: whether the model learns once
more before the judgement. After that commit the lists were first made for a tenth of the customers,
in [these checks](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52225082456).
Their log shows counts only, and nobody looked at the tables of that trial. Then the lists were made
once from the full data, in [this
run](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52227527376). No rule,
read-out or check was changed because of a result, and neither was the draw of the examples or what
is shown of them.

The code that writes this page was pushed before any result was printed, in [this
commit](https://github.com/msaiabhinav/Shopper-Recommendation/commit/dfed1f1c3852c5799e78de0646e38102164bb3d0).
The job that prints the tables had not been started by then. The code has a sentence for either
outcome of the check, and tests write the page from made-up tables for each of them. This paragraph
was written in that commit and could appear only afterwards, because a commit cannot name itself.
Whatever else was changed on this page after the result was known is listed on [the decisions
page](decisions.md), under "What happened when the lists were judged".

## How the judgement was made

A list is 12 products for one customer and one week. A product is one row of the products table of
the data: one design in one colour or pattern. A week runs from Wednesday to Tuesday. Its first day
is the cut-off date of the list: a list is made from purchases before that day and from nothing
after. [The page of step 4.1](simple_lists.md) says how the two simple lists are made, and [the page
of step 4.2](ranked_lists.md) how the ranked list is made, in six stages. This step changes none of
those rules. It only makes the lists for other weeks.

- **The weeks.** The 12 live weeks, 1 Jul to 22 Sep 2020: the last weeks of the data. No list of
  products was made for them or tried on them before this step. A list of a live week uses purchases
  before the first day of that week, also those of the live weeks before it: on the morning of that
  week they are the past.
- **The lists.** The three lists of steps 4.1 and 4.2, by their unchanged rules: the best-sellers of
  the seven days before the week, "Buy again" from the customer's own products of the 52 weeks
  before the week, and the ranked list from its three sources, its filter and its model. A list is
  made for every customer who bought in the week, and for nobody else.
- **The list to beat.** The simple list that step 4.1 named from its 40 weeks, "Buy again". It is
  not chosen anew on the live weeks.
- **The read-outs.** Those of steps 4.1 and 4.2, for all three lists on the same buyers: the share
  of a week's buyers who bought at least one product of their list, which is the main one, the share
  of the bought products that stood on the list, and the measure of the Kaggle competition. They are
  counted over all weeks together, week by week, by how many own products stand on a buyer's list,
  by the place on the list, and, new in this step, by the customer group of step 2B.1.
- **The example customers.** One customer from each of six groups of step 2B.1, picked among the
  buyers of the first live week by a fixed draw that looks at nothing they bought. Each is shown
  under a neutral label, with the twelve products of their ranked list by name. They are not picked
  for what their lists found.

Who gets a list: every customer who bought in one of the 12 weeks from 1 Jul 2020 to 22 Sep 2020,
and nobody else. A customer who bought in three of those weeks gets three lists, each made from what
was known before its week. This page calls a customer who bought in a week a buyer of that week.
Over several weeks together, a customer who bought in three of them counts as three buyers.

A list can only be tried on a customer who buys something in the week: where nothing is bought, no
list can be right or wrong. So each list is set against what the customer bought in the seven days
of the week. A product that stood on the list and was bought is a hit. It counts once, however many
pieces were bought. That is no look ahead: the job that makes the lists knows who bought in a week,
and never what they bought in it. The hits are counted afterwards, in SQL.

What the model had learned from. The model of the ranked list is the one of step 4.2: the same kind,
the same inputs, the same settings. For the first look it had learned from 28 weeks. Before the
judgement it learned once more, from the buyers of all 40 weeks before the live weeks: from 25 Sep
2019 to 30 Jun 2020. The owner of the project chose that, before any list was made. The other way
would have been to keep the model of the first look as it was. The model learned once and was not
trained again as the live weeks went by. So a list of a later live week can use what a customer
bought in an earlier live week, but the model behind it has learned from no live week.

What was known of the live weeks before. Who bought in them had been looked at: on [the page of the
replay](replay.md), on [the page on the customer groups](customer_groups.md) and on [the page on how
customers move between the groups](customer_moves.md). What they bought had been counted in totals
on [the findings page](findings.md). Before this step, no list of products had been made for a live
week or tried on one, in the full data or in the tenth of the customers that the code is tried on.

## What the three lists found

| List | Buyers | Buyers with a hit | Share of the buyers | Bought products | On the list | Share of the bought products |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Best-sellers | 917,354 | 40,381 | 4.4% | 3,048,591 | 43,280 | 1.4% |
| Buy again | 917,354 | 77,195 | 8.4% | 3,048,591 | 92,624 | 3.0% |
| Ranked list | 917,354 | 107,903 | 11.8% | 3,048,591 | 133,757 | 4.4% |

The numbers: [judged_lists.csv](../reports/judged_lists/judged_lists.csv). The SQL:
[judged_lists.sql](../dbt/models/reporting/judged_lists.sql).

The 12 live weeks had 917,354 buyers. All three lists are tried on the same buyers, so the first
column is the same for all. Together the buyers bought 3,048,591 products. A product counts once for
each buyer who bought it in a week, however many pieces they bought.

"Buyers with a hit" is the main read-out: the buyers who bought at least one of the 12 products of
their list. The list to beat is "Buy again", as step 4.1 named it from its 40 weeks. It was not
chosen anew on the live weeks. The ranked list found 30,708 more buyers than "Buy again", which is
39.8% more.

"On the list" asks how much of what was bought the lists name. Of all the products that the buyers
bought, 4.4% stood on their ranked list, 3.0% on their "Buy again" list and 1.4% on the best-seller
list. A list has 12 places, and the buyers choose from the whole range of products.

## The check: does the ranked list still find more buyers than "Buy again"?

The question behind the check: does the ranked list hold up on weeks that no list of products had
been tried on? It does if it finds more buyers than "Buy again", the simple list that step 4.1 named
as the list to beat. Two things have to hold, and both were fixed before any list was made for a
live week. They are the two parts of the check of step 4.2.

- Over the 12 live weeks together, more buyers bought at least one product of their ranked list than
  of their "Buy again" list.
- The same is true in at least 10 of the 12 single weeks. This keeps a few strong weeks from
  deciding the answer alone.

Part one: over the 12 live weeks together, the ranked list found 107,903 buyers and "Buy again"
77,195. That is more than "Buy again", so part one holds. Part two: the ranked list had more buyers
with a hit in 12 of the 12 live weeks, and the check asks for at least 10. So part two holds.

**The ranked list holds up on the live weeks.** So on weeks that no list of products had been tried
on, the effort of the ranked list still finds more buyers than a list that is made by one rule. The
first look of step 4.2 had passed the same check, on the 12 weeks before the live weeks.

![Line chart: for each of the live weeks, the share of the buyers who bought at least one product of their list, with one line for the best-seller list, one for the list "Buy again" and one for the ranked list](../reports/judged_lists/charts/judged_lists_by_week.png)

| Week from | Buyers | Best-sellers: buyers with a hit | Buy again: buyers with a hit | Ranked list: buyers with a hit |
| --- | ---: | ---: | ---: | ---: |
| 1 Jul 2020 | 85,648 | 3.1% | 9.5% | 12.5% |
| 8 Jul 2020 | 75,996 | 3.3% | 8.6% | 11.7% |
| 15 Jul 2020 | 77,277 | 3.4% | 8.4% | 11.4% |
| 22 Jul 2020 | 80,591 | 4.1% | 8.4% | 11.5% |
| 29 Jul 2020 | 82,802 | 4.4% | 8.0% | 11.0% |
| 5 Aug 2020 | 74,833 | 2.2% | 7.7% | 10.5% |
| 12 Aug 2020 | 71,094 | 2.7% | 8.4% | 11.4% |
| 19 Aug 2020 | 72,035 | 5.6% | 8.3% | 12.0% |
| 26 Aug 2020 | 80,253 | 5.8% | 7.7% | 11.4% |
| 2 Sep 2020 | 75,822 | 6.4% | 8.4% | 12.4% |
| 9 Sep 2020 | 72,019 | 5.7% | 8.8% | 12.5% |
| 16 Sep 2020 | 68,984 | 6.4% | 8.9% | 12.9% |

The numbers: [judged_lists_weekly.csv](../reports/judged_lists/judged_lists_weekly.csv). The SQL:
[judged_lists_weekly.sql](../dbt/models/reporting/judged_lists_weekly.sql).

The ranked list had more buyers with a hit than "Buy again" in 12 of the 12 weeks. For the ranked
list the share of buyers with a hit was highest in the week from 16 Sep 2020 (12.9%) and lowest in
the week from 5 Aug 2020 (10.5%). For "Buy again" the share of buyers with a hit was highest in the
week from 1 Jul 2020 (9.5%) and lowest in the week from 26 Aug 2020 (7.7%).

A second question was written down with the rules, and it is no part of the check. Step 4.1 found on
its 40 weeks that "Buy again" finds more buyers than the best-seller list. Is that so on the live
weeks as well? **Buy again finds more buyers than the best-sellers on the live weeks too.** 8.4% of
the buyers had a hit on "Buy again" and 4.4% on the best-seller list. "Buy again" had more buyers
with a hit in 12 of the 12 live weeks.

## The live weeks next to the first look

[Step 4.2](ranked_lists.md) took a first look at the three lists on the 12 weeks from 8 Apr 2020 to
30 Jun 2020, the weeks right before the live weeks. This part sets the two next to each other.

| List | First look: buyers | First look: with a hit | Live weeks: buyers | Live weeks: with a hit |
| --- | ---: | ---: | ---: | ---: |
| Best-sellers | 946,645 | 4.8% | 917,354 | 4.4% |
| Buy again | 946,645 | 10.1% | 917,354 | 8.4% |
| Ranked list | 946,645 | 13.5% | 917,354 | 11.8% |

The numbers: [ranked_lists.csv](../reports/ranked_lists/ranked_lists.csv) and
[judged_lists.csv](../reports/judged_lists/judged_lists.csv). The SQL:
[ranked_lists.sql](../dbt/models/reporting/ranked_lists.sql) and
[judged_lists.sql](../dbt/models/reporting/judged_lists.sql).

For all three lists the share of buyers with a hit was lower on the live weeks than in the first
look. In the first look the ranked list found 33.4% more buyers than "Buy again", and on the live
weeks 39.8% more.

The two columns differ in more than one thing. They are other weeks with other buyers. And the model
behind the ranked lists of the live weeks had learned from 40 weeks, where the model of the first
look had learned from 28. So a difference between the two columns cannot be put down to one cause.

## Where the products of the ranked list come from

Three sources bring the candidates of a ranked list, and the model decides which of them stand on
it. This part asks where the product at each place of a ranked list of the live weeks comes from. A
product can come from several sources at once, so one rule gives it one, as on the page of step 4.2.
"Bought before": the customer bought it in the 52 weeks before the week. If not, "Best-sellers": it
is one of the 12 best-sellers of the week. If neither, "Bought together": other customers bought it
in the 13 weeks before, on the same day as a product that this customer bought.

![Three small line charts side by side, one for each source of the ranked list: for each place of the list from 1 to 12, the share of the ranked lists of the live weeks whose product at that place comes from the source](../reports/judged_lists/charts/judged_sources_by_place.png)

The same figures as a table: for each place, the share of the ranked lists whose product at that
place comes from each source.

| Place | Bought before | Bought together | Best-sellers |
| --- | ---: | ---: | ---: |
| 1 | 68.1% | 13.7% | 18.2% |
| 2 | 53.9% | 24.8% | 21.3% |
| 3 | 44.7% | 32.2% | 23.1% |
| 4 | 38.3% | 37.0% | 24.7% |
| 5 | 33.6% | 40.2% | 26.2% |
| 6 | 30.0% | 42.2% | 27.7% |
| 7 | 27.2% | 43.8% | 29.0% |
| 8 | 25.0% | 44.7% | 30.3% |
| 9 | 23.2% | 45.3% | 31.5% |
| 10 | 21.7% | 45.5% | 32.8% |
| 11 | 20.5% | 45.7% | 33.8% |
| 12 | 19.4% | 45.8% | 34.8% |

The numbers: [judged_lists_by_source.csv](../reports/judged_lists/judged_lists_by_source.csv). The
SQL: [judged_lists_by_source.sql](../dbt/models/reporting/judged_lists_by_source.sql).

Every ranked list of the live weeks holds 12 products, so the three shares of a place add up to
100%, apart from rounding. Of all the products on the ranked lists, 33.8% were products that the
customer had bought in the 52 weeks before, 38.4% came from "Bought together" and 27.8% were
best-sellers that the customer had not bought.

![Three small line charts side by side, one for each source of the ranked list: for each place of the list from 1 to 12, the share of the products of that source at that place that the customer bought in the week](../reports/judged_lists/charts/judged_bought_by_source.png)

This chart and the table under it look only at the products that a source put at a place, and ask
how many of them the customer bought in the week.

| Place | Bought before | Bought together | Best-sellers |
| --- | ---: | ---: | ---: |
| 1 | 4.1% | 1.4% | 0.7% |
| 2 | 3.1% | 1.3% | 0.8% |
| 3 | 2.4% | 1.2% | 0.7% |
| 4 | 2.0% | 1.1% | 0.6% |
| 5 | 1.7% | 1.0% | 0.6% |
| 6 | 1.4% | 0.9% | 0.6% |
| 7 | 1.3% | 0.9% | 0.5% |
| 8 | 1.1% | 0.8% | 0.5% |
| 9 | 1.0% | 0.7% | 0.5% |
| 10 | 0.9% | 0.7% | 0.5% |
| 11 | 0.9% | 0.7% | 0.4% |
| 12 | 0.8% | 0.6% | 0.4% |

Of the hits of the ranked list, 59.8% were on products that the customer had bought before, 27.7% on
products from "Bought together" and 12.5% on best-sellers that the customer had not bought. Of the
products on the ranked lists that the customer had bought before, 2.1% were bought in the week. Of
those from "Bought together" it was 0.9%, and of the best-sellers that the customer had not bought
0.5%.

"Bought together" holds exactly the products that neither simple list could have shown: the customer
had not bought them, and they were no best-sellers. They are 38.4% of the products on the ranked
lists and 27.7% of its hits.

## What the model leans on

The model is told 22 things about a candidate, all of them whole numbers that are worked out from
purchases before the week. They are the inputs of step 4.2, in five groups, and [the page of step
4.2](ranked_lists.md) lists every one. The model that made the lists of the live weeks had learned
from more weeks than the model of the first look, so what it leans on is read out anew here.
"Splits" counts the questions of its trees that ask for an input. "Gain" adds up how much better the
model fitted what it learned from after each of those questions.

| Group of inputs | Inputs | Share of the splits | Share of the gain |
| --- | ---: | ---: | ---: |
| The customer and this product | 4 | 13.5% | 53.8% |
| Bought together | 3 | 6.5% | 3.7% |
| How the product sells | 8 | 54.7% | 29.8% |
| How much the customer buys | 4 | 18.4% | 6.2% |
| The customer and this kind of product | 3 | 6.9% | 6.6% |

![Bar chart: for each of the 22 inputs of the model behind the lists of the live weeks, its share of the gain, the input with the largest share first](../reports/judged_lists/charts/what_the_judged_model_leans_on.png)

The numbers: [judged_lists_inputs.csv](../reports/judged_lists/judged_lists_inputs.csv). The SQL:
[judged_lists_inputs.sql](../dbt/models/reporting/judged_lists_inputs.sql).

The model leans most on the inputs of the group "The customer and this product": 53.8% of what it
gained came from them. The single input with the largest share is "Days since the customer last
bought this product", with 45.6%. The model of the first look leaned most on the same group of
inputs and on the same single input. A large share does not make an input a cause. It says that the
model used the input much, not why customers buy.

## For whom the lists work

The more products of their own a buyer has, the more a list can know of them. This part sorts the
buyers of the live weeks as the pages of steps 4.1 and 4.2 did: by how many places of their "Buy
again" list hold a product of their own, from none to 12. A buyer with more own products than that
counts as 12.

![Line chart: the share of the buyers of the live weeks with a hit for each number of own products on their list, with one line for the best-seller list, one for the list "Buy again" and one for the ranked list](../reports/judged_lists/charts/judged_lists_by_own_products.png)

| Own products on the list | Share of the buyers | Best-sellers: buyers with a hit | Buy again: buyers with a hit | Ranked list: buyers with a hit |
| --- | ---: | ---: | ---: | ---: |
| None | 9.80% | 4.4% | 4.4% | 4.4% |
| 1 | 2.28% | 3.7% | 6.7% | 9.2% |
| 2 | 2.86% | 3.9% | 7.6% | 10.2% |
| 3 | 2.82% | 3.9% | 7.7% | 10.7% |
| 4 | 2.88% | 4.0% | 8.3% | 11.1% |
| 5 | 2.83% | 4.0% | 8.2% | 11.3% |
| 6 | 2.79% | 4.1% | 7.9% | 11.1% |
| 7 | 2.72% | 4.0% | 7.7% | 11.2% |
| 8 | 2.65% | 4.1% | 7.5% | 11.1% |
| 9 | 2.57% | 4.1% | 7.0% | 11.2% |
| 10 | 2.52% | 4.0% | 7.3% | 11.3% |
| 11 | 2.43% | 3.9% | 7.6% | 11.7% |
| 12 or more | 60.84% | 4.6% | 9.4% | 13.4% |

The numbers:
[judged_lists_by_own_products.csv](../reports/judged_lists/judged_lists_by_own_products.csv). The
SQL: [judged_lists_by_own_products.sql](../dbt/models/reporting/judged_lists_by_own_products.sql).

For 9.8% of the buyers all three lists hold the same products: the best-sellers of the week. They
had not bought in the 52 weeks before, so no source knows anything of them. The ranked list can only
put the best-sellers in another order for them. So in the first row of the table the three lists
have the same share of buyers with a hit. Among the buyers with at least one product of their own,
12.6% had a hit on the ranked list, 8.9% on "Buy again" and 4.4% on the best-seller list. 60.8% of
the buyers had 12 or more products of their own. Of them 13.4% had a hit on the ranked list, 9.4% on
"Buy again" and 4.6% on the best-seller list.

Read the table along a row: there the three lists are tried on the same buyers. Leaving out the
first row, the ranked list has a higher share of buyers with a hit than "Buy again" in 12 of the 12
rows whose figures are shown, and a lower one in 0.

## The lists by customer group

This read-out is new in this step. [Step 2B.1](customer_groups.md) sorted every customer into one of
eight groups, by plain rules, as the retailer would have seen them on 1 Jul 2020: the first day of
the first live week. That day is the cut-off date of the groups, so a group says nothing about what
a customer did in a live week. This part sorts the buyers of the live weeks by that group and asks
what each list found for them.

![Dot chart with one row for each of the eight customer groups: the share of the buyers of the live weeks with a hit, with one dot for the best-seller list, one for the list "Buy again" and one for the ranked list](../reports/judged_lists/charts/judged_lists_by_group.png)

| Group on 1 Jul 2020 | Buyers | Share of the buyers | Best-sellers: buyers with a hit | Buy again: buyers with a hit | Ranked list: buyers with a hit |
| --- | ---: | ---: | ---: | ---: | ---: |
| Frequent | 194,866 | 21.2% | 4.4% | 10.4% | 13.9% |
| Regular | 379,544 | 41.4% | 4.5% | 8.0% | 12.0% |
| Occasional | 112,317 | 12.2% | 4.4% | 7.9% | 11.4% |
| New | 38,524 | 4.2% | 4.1% | 9.2% | 12.7% |
| Back | 20,375 | 2.2% | 4.2% | 9.5% | 12.8% |
| Slipping away | 67,631 | 7.4% | 4.4% | 7.2% | 9.9% |
| Gone | 25,685 | 2.8% | 4.6% | 7.4% | 8.2% |
| No purchase yet | 78,412 | 8.5% | 4.3% | 6.8% | 7.7% |

The numbers: [judged_lists_by_group.csv](../reports/judged_lists/judged_lists_by_group.csv). The
SQL: [judged_lists_by_group.sql](../dbt/models/reporting/judged_lists_by_group.sql).

By the customer group of 1 Jul 2020, the ranked list had its largest share of buyers with a hit in
the group "Frequent" (13.9%) and its smallest in the group "No purchase yet" (7.7%). The ranked list
found more buyers than "Buy again" in 8 of the 8 customer groups whose figures are shown, and fewer
in 0.

How to read the table. The group is the one of 1 Jul 2020 for all 12 weeks, so by the last live week
it is 11 weeks old. A buyer counts once for each live week in which they bought, under the same
group each time. A customer who was "Gone" or in "No purchase yet" on 1 Jul 2020 had bought nothing
in the 52 weeks before that day. In their first week as a buyer all three lists hold the
best-sellers of the week for them. The lists can differ for them only in a later live week, once
they have bought. The groups differ in more than their name: a group whose customers buy more
products in a week has more chances of a hit. So a share of one group is set against the other lists
in the same row first, and against another group with care.

## Which places of a list are right

The first place of a list is meant to be the best guess. This part asks, for each place of each
list, how many of the buyers of the live weeks bought the product that stood there. If the order of
the model is worth anything, the first place of the ranked list is bought more often than the last.

![Line chart: for each place of a list from 1 to 12, the share of the buyers of the live weeks who bought the product at that place, with one line for the best-seller list, one for the list "Buy again" and one for the ranked list](../reports/judged_lists/charts/judged_lists_by_place.png)

| Place | Best-sellers: buyers who bought it | Buy again: buyers who bought it | Ranked list: buyers who bought it |
| --- | ---: | ---: | ---: |
| 1 | 0.52% | 2.33% | 3.13% |
| 2 | 0.32% | 1.64% | 2.14% |
| 3 | 0.41% | 1.21% | 1.63% |
| 4 | 0.51% | 0.97% | 1.33% |
| 5 | 0.42% | 0.77% | 1.12% |
| 6 | 0.46% | 0.64% | 0.99% |
| 7 | 0.37% | 0.55% | 0.87% |
| 8 | 0.39% | 0.48% | 0.78% |
| 9 | 0.36% | 0.44% | 0.71% |
| 10 | 0.33% | 0.39% | 0.67% |
| 11 | 0.30% | 0.36% | 0.63% |
| 12 | 0.32% | 0.34% | 0.58% |

The numbers: [judged_lists_by_place.csv](../reports/judged_lists/judged_lists_by_place.csv). The
SQL: [judged_lists_by_place.sql](../dbt/models/reporting/judged_lists_by_place.sql).

The first place of the ranked list was bought more often than the last one: by 3.1% of the buyers
against 0.6%. The product of the ranked list was bought by more buyers than the product at the same
place of "Buy again" at 12 of the 12 places whose figures are shown, and by fewer at 0.

## The measure of the competition

H&M published the data for a competition on Kaggle, which judged lists of 12 products by a measure
called "mean average precision at 12". The measure also asks where on the list a hit stands: a list
with its hit at the top scores higher than a list with the same hit at the bottom. [The page of step
4.1](simple_lists.md) says how it is worked out. It lies between 0 and 1.

Over the 12 live weeks together the measure is 0.0281 for the ranked list, 0.0214 for "Buy again"
and 0.0048 for the best-seller list. The value of the ranked list is higher than that of "Buy
again".

These values cannot be set next to the leaderboard of the competition. The competition judged lists
for one week that the published data does not hold: the seven days after its last day. The live
weeks are the last 12 weeks that the data does hold, so they are as close to that week as this data
comes, and still they are other weeks. The measure is shown because it is the one that people who
know the competition will ask for. The check of this page does not use it.

The numbers: [judged_lists.csv](../reports/judged_lists/judged_lists.csv) and
[judged_lists_weekly.csv](../reports/judged_lists/judged_lists_weekly.csv). The SQL:
[judged_lists.sql](../dbt/models/reporting/judged_lists.sql) and
[judged_lists_weekly.sql](../dbt/models/reporting/judged_lists_weekly.sql).

## What the model had learned from

The model is LightGBM, with 300 trees. Before the judgement it learned from the buyers of the 40
weeks from 25 Sep 2019 to 30 Jun 2020: 2,966,969 buyers. For them the three sources brought
130,808,732 candidates that passed the filter, 44.1 for a buyer on average. 725,778 of the
candidates were bought in their week, which is 0.6% of them. The model learned from 13,738,965
candidates: every one that was bought, and one in 10 of the others, drawn in a fixed way.

The buyers of those 40 weeks bought 10,156,562 products in all, as [the page of step
4.1](simple_lists.md) counted them. 7.1% of them were among the candidates. No list can show a
product that is not a candidate. So however long a list was, it could not have found more than that
share of the bought products in those weeks. The sources set that ceiling, and the model cannot lift
it.

For the 12 live weeks the sources brought 41,668,947 candidates that passed the filter, for 917,354
buyers: 45.4 for a buyer on average. The job kept up to 12 of them for each buyer. It did not read
what was bought in those weeks, so it could not count how many of these candidates were bought.

The numbers: [judged_lists_model.csv](../reports/judged_lists/judged_lists_model.csv). The SQL:
[judged_lists_model.sql](../dbt/models/reporting/judged_lists_model.sql).

## The example customers

The design of the project asks for a few example customers, so that a reader can see what a ranked
list looks like. A share of buyers with a hit cannot show that. This part shows six customers, each
under a neutral label, with the products of their ranked list for the week from 1 Jul 2020, the
first live week.

**How they were picked.** One customer from each of six customer groups of [step
2B.1](customer_groups.md): Frequent, Regular, Occasional, New, Slipping away and Gone. Among the
buyers of that week, every customer gets a code that is worked out from their customer number and
from nothing else. The customer with the lowest code of a group is its example. The draw looks at
nothing that a customer bought and at nothing that a list found. So no example was picked because
its list looks good. Over the 12 live weeks together, 88.2% of the buyers had no hit on their ranked
list. So an example without a hit is the ordinary case.

**What is shown, and what is not.** A label says nothing about the customer. Shown are the
customer's group, three counts of what they bought, how many hits each list had, and the products of
their ranked list by name, type and colour group, with where each product comes from and whether the
customer bought it in that week. Not shown: a customer number or an id, anything from the customer
file such as an age or a postal code, a product number, a picture, a price, a date of a purchase or
a row of the purchases. These are the only public tables of the project about single customers, and
the only ones that name a product. [The decisions page](decisions.md) says why they are there.

**What an example is not.** It is one customer in one week. It shows what a list looks like. It is
no evidence of how good the lists are: the parts above hold that, for all buyers.

| Example | Group on 1 Jul 2020 | Weeks with a purchase in the 52 weeks before | Different products bought in those weeks | Products bought in the week of the list | Of them on the best-seller list | On their "Buy again" list | On their ranked list |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Customer A | Frequent | 23 | 116 | 11 | 0 | 0 | 0 |
| Customer B | Regular | 4 | 11 | 3 | 0 | 0 | 0 |
| Customer C | Occasional | 2 | 15 | 2 | 0 | 0 | 0 |
| Customer D | New | 1 | 5 | 2 | 0 | 0 | 0 |
| Customer E | Slipping away | 3 | 18 | 5 | 0 | 0 | 0 |
| Customer F | Gone | 0 | 0 | 9 | 0 | 0 | 0 |

The numbers: [customer_examples.csv](../reports/judged_lists/customer_examples.csv). The SQL:
[customer_examples.sql](../dbt/models/reporting/customer_examples.sql).

The lists follow, one for each example. "Where it comes from" is the source of the product, by the
rule of the part on the sources above: "Bought before" says that the customer bought the product at
some time in the 52 weeks before the week. "Bought in the week" marks a hit.

Some rows of a list look the same: they show the same name, type and colour group. That is so on the
lists of Customer B, Customer C and Customer E. They are different products all the same. A product
is one row of the products table, and that table holds more of a product than these three things,
such as the pattern of the fabric. So two of its rows can agree in all three. A check at every build
makes sure that no ranked list holds a product twice.

### Customer A

Customer A was in the group "Frequent" on 1 Jul 2020. In the 52 weeks before, they had bought 116
different products, in 23 weeks. In the week of the list they bought 11 products. None of them stood
on their ranked list.

| Place | Product | Type | Colour | Where it comes from | Bought in the week |
| ---: | :--- | :--- | :--- | :--- | :--- |
| 1 | GREG SOLID | Swimwear bottom | Other Red | Bought before |  |
| 2 | Lucas linen shirt | Shirt | White | Bought before |  |
| 3 | GREG SOLID | Swimwear bottom | Dark Green | Bought before |  |
| 4 | ISAAC RXD RN T-SHIRT | T-shirt | White | Bought before |  |
| 5 | BRAD FANCY | Swimwear bottom | Pink | Bought before |  |
| 6 | GREG SOLID | Swimwear bottom | Dark Turquoise | Bought before |  |
| 7 | Nat ls linnen stripe | Shirt | Greenish Khaki | Bought before |  |
| 8 | Tiger Bandeau | Bikini top | Light Blue | Bought together |  |
| 9 | Charlotte Brazilian Aza.Low 2p | Underwear bottom | Orange | Bought before |  |
| 10 | Charlotte bralette laguna opt2 | Bra | Orange | Bought before |  |
| 11 | ISAAC TEE | T-shirt | Beige | Bought before |  |
| 12 | ISAAC RXD RN T-SHIRT | T-shirt | Black | Bought before |  |

### Customer B

Customer B was in the group "Regular" on 1 Jul 2020. In the 52 weeks before, they had bought 11
different products, in 4 weeks. In the week of the list they bought 3 products. None of them stood
on their ranked list.

| Place | Product | Type | Colour | Where it comes from | Bought in the week |
| ---: | :--- | :--- | :--- | :--- | :--- |
| 1 | Elsa chiffon | Dress | Light Yellow | Bought before |  |
| 2 | Fragola Dress. | Dress | Light Beige | Bought before |  |
| 3 | Melrose | Dress | Off White | Bought before |  |
| 4 | Kiwi | Dress | Dark Grey | Bought before |  |
| 5 | Oregano dress | Dress | Yellow | Bought before |  |
| 6 | Frida Espadrille | Sandals | Black | Bought before |  |
| 7 | Fragola Dress. | Dress | Black | Bought together |  |
| 8 | Oregano dress | Dress | Black | Bought together |  |
| 9 | Oregano dress | Dress | White | Bought together |  |
| 10 | Oregano dress | Dress | Dark Blue | Bought together |  |
| 11 | Melrose | Dress | White | Bought together |  |
| 12 | Melrose | Dress | Off White | Bought together |  |

### Customer C

Customer C was in the group "Occasional" on 1 Jul 2020. In the 52 weeks before, they had bought 15
different products, in 2 weeks. In the week of the list they bought 2 products. None of them stood
on their ranked list.

| Place | Product | Type | Colour | Where it comes from | Bought in the week |
| ---: | :--- | :--- | :--- | :--- | :--- |
| 1 | Timeless Midrise Brief | Swimwear bottom | Red | Bought before |  |
| 2 | Wowcha Top | Bikini top | Yellow | Bought before |  |
| 3 | Knot Bitter Top | Bikini top | Black | Bought before |  |
| 4 | Timeless Midrise Brief | Swimwear bottom | Black | Bought together |  |
| 5 | Desert Top | Bikini top | Red | Bought before |  |
| 6 | Knot Bitter Top | Bikini top | Black | Bought together |  |
| 7 | Shake it in Balconette | Bikini top | Red | Bought together |  |
| 8 | Wowcha HR Brief | Swimwear bottom | Yellow | Bought before |  |
| 9 | Wowcha Top | Bikini top | Dark Orange | Bought together |  |
| 10 | Knot Bitter Det Brief | Swimwear bottom | Black | Bought together |  |
| 11 | Knot Bitter Det Brief | Swimwear bottom | Black | Bought before |  |
| 12 | Wowcha HR Brief | Swimwear bottom | Dark Orange | Bought together |  |

### Customer D

Customer D was in the group "New" on 1 Jul 2020. In the 52 weeks before, they had bought 5 different
products, in 1 week. In the week of the list they bought 2 products. None of them stood on their
ranked list.

| Place | Product | Type | Colour | Where it comes from | Bought in the week |
| ---: | :--- | :--- | :--- | :--- | :--- |
| 1 | Shake it in Balconette | Bikini top | Dark Green | Bought before |  |
| 2 | Timeless Midrise Brief | Swimwear bottom | Dark Green | Bought before |  |
| 3 | Fiori | Top | White | Bought before |  |
| 4 | Duo 2-pack | Top | Black | Bought before |  |
| 5 | Titan Playsuit. | Trousers | White | Bought before |  |
| 6 | Shake it in Balconette | Bikini top | Red | Bought together |  |
| 7 | Timeless Midrise Brief | Swimwear bottom | Red | Bought together |  |
| 8 | Timeless Midrise Brief | Swimwear bottom | Black | Bought together |  |
| 9 | Shake it in Balconette | Bikini top | Yellow | Bought together |  |
| 10 | Titan Playsuit. | Trousers | Black | Bought together |  |
| 11 | Ariel cheeky brief | Swimwear bottom | Dark Green | Bought together |  |
| 12 | Simple as That Triangle Top | Bikini top | Dark Green | Bought together |  |

### Customer E

Customer E was in the group "Slipping away" on 1 Jul 2020. In the 52 weeks before, they had bought
18 different products, in 3 weeks. In the week of the list they bought 5 products. None of them
stood on their ranked list.

| Place | Product | Type | Colour | Where it comes from | Bought in the week |
| ---: | :--- | :--- | :--- | :--- | :--- |
| 1 | Shorts Slim Midas Zip Fly | Shorts | Black | Bought together |  |
| 2 | Pamela Shorts HW | Shorts | Blue | Bought together |  |
| 3 | Shorts Slim Midas Zip Fly | Shorts | Black | Bought before |  |
| 4 | Ozzy  HW Denim Shorts | Shorts | Dark Blue | Bought together |  |
| 5 | Slim Midprice Shorts | Shorts | Blue | Bought together |  |
| 6 | Rihanna | Dress | Black | Bought before |  |
| 7 | Kelso | Shorts | Light Beige | Best-sellers |  |
| 8 | Kelso HW fancy | Shorts | Black | Bought together |  |
| 9 | Perrie Slim HW Denim Shorts | Shorts | Blue | Bought together |  |
| 10 | Shorts Slim Midas Zip Fly | Shorts | Light Blue | Bought together |  |
| 11 | Tequila shorts (1) | Shorts | Black | Bought together |  |
| 12 | Shorts Super Soft Slim | Unknown | Light Grey | Bought together |  |

### Customer F

Customer F was in the group "Gone" on 1 Jul 2020. They had bought nothing in the 52 weeks before, so
no source knew anything of them, and their ranked list holds best-sellers of the week only. In the
week of the list they bought 9 products. None of them stood on their ranked list.

| Place | Product | Type | Colour | Where it comes from | Bought in the week |
| ---: | :--- | :--- | :--- | :--- | :--- |
| 1 | Cissi tube top | Top | Black | Best-sellers |  |
| 2 | Nirvana | Dress | Black | Best-sellers |  |
| 3 | Ginger Top | Bikini top | Blue | Best-sellers |  |
| 4 | Kelso | Shorts | Light Beige | Best-sellers |  |
| 5 | Olivia HW Pull-On Shorts | Shorts | Black | Best-sellers |  |
| 6 | Push it Push Bra | Bikini top | Black | Best-sellers |  |
| 7 | AVRIL DRESS | Dress | Black | Best-sellers |  |
| 8 | Push it Push Bra | Bikini top | White | Best-sellers |  |
| 9 | Gigi HW | Shorts | White | Best-sellers |  |
| 10 | Basic 7p Shaftless | Socks | Light Blue | Best-sellers |  |
| 11 | Fairy seamless bikers | Leggings/Tights | Black | Best-sellers |  |
| 12 | Vintage Shorts HW Skyler | Shorts | Blue | Best-sellers |  |

The numbers: [customer_example_lists.csv](../reports/judged_lists/customer_example_lists.csv). The
SQL: [customer_example_lists.sql](../dbt/models/reporting/customer_example_lists.sql).

## What the judgement cannot say

- **Whether a list makes anybody buy.** A hit is not an effect. Nobody was shown a list, so a hit
  says that the list named a product that the customer bought, not that showing it would have made
  them buy. That needs a test in which some customers see a list and others do not.
- **Anything about customers who did not buy.** Only buyers get a list here and only buyers are
  judged, and the model learned from buyers only. So no share on this page is a share of all
  customers.
- **How the lists do in an ordinary year.** The live weeks are 12 weeks of one summer. Nothing was
  sold through sales channel 1 from 25 Mar 2020 to 28 Apr 2020. Five of the 40 weeks that the model
  learned from lie in that time. The pairs of "Bought together" are counted over the 13 weeks before
  a week, and for the first four of the 12 live weeks a part of those 13 weeks falls into that time.
  [The findings page](findings.md) shows how unusual that year was.
- **How the lists do on weeks that nothing was known of.** No list of products had been tried on the
  live weeks, but who bought in them had been looked at in earlier steps, and this step was designed
  by somebody who knew that. The rules were fixed before any list was made, and that is the guard
  there is.
- **How a list would do that is kept up to date.** The model learned once, before the live weeks. By
  the last live week it had learned nothing from the 11 weeks before, and the customer group of a
  buyer was 11 weeks old.
- **How likely a customer is to buy a product.** The number of the model is an order of a customer's
  candidates and not a chance.
- **That two products were bought in one basket.** The data has no order number. "Bought together"
  means bought by the same customer on the same day.
- **Whether a product could still be bought, or was sent back.** The data holds no stock and no
  returns. It holds purchases only, never what a customer looked at.
- **Anything about customers from the examples.** An example is one customer in one week, picked by
  a draw. Every other figure of the page is a total over many buyers.

## What the owner of the project can change

- **What the model learns from before the judgement.** The owner chose all 40 weeks before the live
  weeks. The other way was the model of the first look as it was.
- **Who gets a list.** Every customer who bought in the week. It could be every customer.
- **Which read-out is the main one.** The share of the buyers with a hit. It could be the share of
  the bought products that stood on the list.
- **The customer groups of the new read-out.** They are the groups of step 2B.1, as of 1 Jul 2020.
- **Everything about the example customers.** How many there are, which groups they come from, how
  they are drawn and what is shown of them. Less can be shown at any time.
- **The rules of the lists themselves.** They are those of steps 4.1 and 4.2, and the pages of those
  steps say what the owner can change there.

Each change is a new run with new figures. It is written down on [the decisions page](decisions.md)
before its result is looked at.

## What comes next

Stage 4 ends with this step. [The walkthrough of stage 4](walkthroughs/stage_4.md) sums up its three
steps. Stage 3, the question of who really needs a discount, is on hold: the owner of the project
decided that the product suggestions come first and the discount part later. What is built next is
the owner's choice.

## How this page is made

- A job in Python makes the ranked lists of the live weeks: `python -m retail.replay.live_lists`.
  Its whole program is [live_lists.py](../src/retail/replay/live_lists.py). It calls the program of
  step 4.2 with other weeks and changes none of its files. The job writes three tables into the
  dataset `ml`. `replay_recommendations` holds the 12 products of each buyer of each live week. That
  table is about single customers, so nothing public reads it.
- The job ran with lightgbm 4.7.0 and numpy 2.5.5. Its seed is fixed and its inputs are whole
  numbers, so the same purchases give the same lists on every run. A short code is worked out from
  all lists together: `lists-4352a2a8201f6a27`. A later run that gives another code has made other
  lists.
- The job never reads what was bought in the week of a list, and it counts no hit. dbt makes the two
  simple lists of the live weeks and compares all three with the purchases afterwards, inside its
  queries (the files of [dbt/models/intermediate](../dbt/models/intermediate) whose names start with
  `int_judged`). No table of hits is stored.
- dbt then builds ten small result tables in the dataset `reporting`. Eight hold totals only: the
  SQL is in [dbt/models/reporting](../dbt/models/reporting), in the files whose names start with
  `judged_lists`. Two show the example customers: `customer_examples` and `customer_example_lists`.
- Fifteen checks run at every build. Twelve do for the live weeks what the checks of steps 4.1 and
  4.2 do for their weeks: every buyer has exactly one list of each kind, a list holds different
  products that were on sale and come from the three sources, the hits are counted again by the day,
  and the model has learned from earlier weeks only. One counts the table by customer group a second
  time. One does the draw of the examples a second time. And one makes sure that every product has a
  name that can be shown.
- Tests on made-up customers work the whole job out a second time in plain Python, and make sure
  that no list changes when the purchases from the first day of its week on are changed
  ([tests/test_judged_lists.py](../tests/test_judged_lists.py)).
- The job "Build the tables" runs all of this on the full data. The job "Print the answers" then
  prints the result tables: [this
  run](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52360612711). It prints
  totals, with no count of 1 to 9 customers, and the two tables of the examples. It lets a product
  be named in a table of examples only, and such a table needs a neutral label in every row.
- The printed tables are saved in [reports/judged_lists](../reports/judged_lists), each with a
  fingerprint, so a number changed by hand is noticed.
- `uv run python -m retail.reports.judged_page` draws the charts and writes this page from the saved
  tables. A test writes the page once more and compares, so the page and the tables cannot drift
  apart.
