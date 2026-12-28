# A ranked list of products: bought together, and a model that puts them in order

<!-- This page is written by src/retail/reports/ranked_page.py from the saved
     result tables. Change that file and run it again. Do not change this page by hand. -->

Stage 4 of the project asks what to show each customer: 12 products for a customer and a week. This
page is step 4.2. It builds the first list of the stage that takes effort. Products come from three
sources: what the customer bought before, what other customers bought together with those products,
and the best-sellers of the week. A model then decides which 12 of them to show.

[Step 4.1](simple_lists.md) made two lists by one rule each and named the better one as the list to
beat: "Buy again". This page asks whether the effort finds more buyers than that list. If it does
not, the effort was not worth it, and the page says so.

This is a personal project on the data that H&M published for a competition on Kaggle. H&M has no
part in it.

## In short

- **The ranked list finds more buyers than Buy again**, by the check that was written down in
  advance. Over the 12 weeks together, 13.5% of the buyers bought at least one product of their
  ranked list, and 10.1% bought one of their "Buy again" list. The ranked list had more buyers with
  a hit in 12 of the 12 weeks.
- The ranked list found 32,071 more buyers than "Buy again", which is 33.4% more.
- Of all the products that the buyers bought, 4.5% stood on their ranked list, 3.3% on their "Buy
  again" list and 1.4% on the best-seller list.
- Of all the products on the ranked lists, 29.7% were products that the customer had bought in the
  52 weeks before, 40.1% came from "Bought together" and 30.2% were best-sellers that the customer
  had not bought.
- Of the hits of the ranked list, 59.9% were on products that the customer had bought before, 27.1%
  on products from "Bought together" and 13.0% on best-sellers that the customer had not bought.
- The model leans most on the inputs of the group "The customer and this product": 52.8% of what it
  gained came from them. The single input with the largest share is "Days since the customer last
  bought this product", with 43.4%.
- For 12.4% of the buyers all three lists hold the same products: the best-sellers of the week. They
  had not bought in the 52 weeks before, so no source knows anything of them. The ranked list can
  only put the best-sellers in another order for them.
- 57.9% of the buyers had 12 or more products of their own. Of them 15.4% had a hit on the ranked
  list, 11.4% on "Buy again" and 4.7% on the best-seller list.
- The first place of the ranked list was bought more often than the last one: by 3.6% of the buyers
  against 0.7%.
- The 12 weeks are not unseen weeks. Step 4.1 tried its two lists on them, and this step was
  designed by somebody who knew those results. The model learned from earlier weeks only, and its
  settings were fixed in advance. Still, what this page shows is a first look. The judgement is step
  4.3, on the live weeks.
- A hit says that a list named a product that the customer bought. It does not say that showing the
  list would have made them buy it: nobody was shown a list.

## The rules were written first

The three sources, what the model is told, its settings, the weeks, what the page reads out and the
check were written down before any ranked list was made from the real data: on [the decisions
page](decisions.md), under "Step 4.2", and in the code of [this
commit](https://github.com/msaiabhinav/Shopper-Recommendation/commit/3b9b9ab97d7de0ceb33c3022a2fa4ccbf238034e).
After that commit the lists were first made for a tenth of the customers, in [these
checks](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52201931089). Their log
shows counts only, and nobody looked at the tables of that trial. Then the lists were made once from
the full data, in [this
run](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52203931645). No rule,
limit, setting, read-out or check was changed because of a result.

The code that writes this page was pushed before any result was printed, in [this
commit](https://github.com/msaiabhinav/Shopper-Recommendation/commit/8babc3001ecee69e2d929461c140cdcccc6a3731).
The job that prints the tables had not been started by then. The code has a sentence for either
outcome of the check, and tests write the page from made-up tables for each of them. This paragraph
was written in that commit and could appear only afterwards, because a commit cannot name itself.
Whatever else was changed on this page after the result was known is listed on [the decisions
page](decisions.md), under "What happened when the ranked lists were made".

## How the ranked list is made

A list is 12 products for one customer and one week, as on [the page of step 4.1](simple_lists.md).
A product is one row of the products table of the data: one design in one colour or pattern. A week
runs from Wednesday to Tuesday. Its first day is the cut-off date of the list: a list is made from
purchases before that day and from nothing after.

The two lists of step 4.1 are made by one rule each. The ranked list is made in six stages, each
with one job. A candidate is a product that might be shown to a customer in a week.

- **1. Sources.** Three places bring products for a customer. Bought before: the customer's own
  different products of the 52 weeks before the week, in the order of "Buy again", at most the
  first 24. Bought together: products that customers bought on the same day as one of those own
  products. Two different products are a pair on a shopping day, a customer and a day, that held
  both. The pairs are counted on the shopping days of all customers in the 13 weeks before the week.
  A pair counts if it was seen on at least 2 shopping days, and each product keeps its 12 strongest
  partners. A partner counts for a customer with the shopping days of every own product it was
  bought together with, added up, and the 24 strongest go on. Best-sellers: the 12 best-sellers of
  the week, for every customer. Wherever products are level, the lower product number comes first.
  So a customer has at most 60 candidates.
- **2. Hydrator.** Each candidate, a customer and a product, gets a row of whole numbers, all worked
  out from purchases before the week: how the customer bought this product, how it was bought
  together with the customer's products, how the product sells, how much the customer buys, and how
  the customer bought other products of the same kind. There are 22 such numbers. The part on what
  the model leans on lists them.
- **3. Filter.** A product that sold no piece in the 4 weeks before the week is dropped: as far as
  the data shows, it is no longer on sale. The data holds no stock, so this is the nearest thing to
  it.
- **4. Scorer.** A model gives each candidate the chance that the customer buys the product in the
  week. It is LightGBM, 300 boosted trees with 31 leaves each and a learning rate of 0.05, with
  settings that were fixed in advance and not tried out against each other. It learned from the
  candidates of the buyers of the weeks before the weeks of the lists: every candidate that was
  bought, and one in 10 of the others.
- **5. Selector.** The 12 candidates with the highest chance are the list, the highest first. Among
  candidates that are level, the lower product number comes first. A list is shorter than 12 only
  where a customer has fewer candidates.
- **6. Side effects.** The job writes the lists, what the model leans on and one row about the run
  to the warehouse. It counts no hit: dbt compares the lists with the purchases afterwards.

The six stages are a common way to lay out a system that picks a few things out of many. The layout
was popularized by xAI's open-sourced "For You" algorithm
([github.com/xai-org/x-algorithm](https://github.com/xai-org/x-algorithm), Apache 2.0). Only the
order of the stages is taken from there. This project copies no code.

A system of this kind has to make three choices, and they are made in the open here.

- **One score.** The model gives each candidate one number. It does not give several numbers that
  are mixed afterwards. The data holds purchases and nothing else, so there is one thing to predict.
- **Each product on its own.** The number of a candidate does not depend on which other products are
  candidates for the same customer. So a list can be explained by its products one at a time.
- **Worked out ahead.** The lists are made once for each week, and not at the moment a customer
  asks. The whole project moves in weeks.

Stages 4 and 5 speak of a chance, because a chance is what the model is asked for. This page uses
that number for one thing only: to put a customer's candidates in order. As a chance it would be too
high. The model learned from every candidate that was bought but from only one in 10 of the others.
So among the candidates it learned from, the bought ones are far more common than they really are.

Who gets a list: every customer who bought in one of the 12 weeks from 8 Apr 2020 to 30 Jun 2020,
and nobody else. A customer who bought in three of those weeks gets three lists, each made from what
was known before its week. This page calls a customer who bought in a week a buyer of that week.
Over several weeks together, a customer who bought in three of them counts as three buyers.

A list can only be tried on a customer who buys something in the week: where nothing is bought, no
list can be right or wrong. So each list is set against what the customer bought in the seven days
of the week. A product that stood on the list and was bought is a hit. It counts once, however many
pieces were bought. That is no look ahead: the job that makes the lists knows who bought in a week,
and never what they bought in it. The hits are counted afterwards, in SQL.

The model learned from the buyers of the 28 weeks before: from 25 Sep 2019 to 7 Apr 2020. So it is
tried on weeks that it has not learned from. The two simple lists are tried on the same buyers of
the same 12 weeks, by the same read-outs. Their figures are those of step 4.1 for these weeks.

No list is made or tried on a live week here. The live weeks start on 1 Jul 2020, and they are kept
for step 4.3. Who bought in them has been looked at before, on [the page of the replay](replay.md)
and on [the page on the customer groups](customer_groups.md). No list of products has been tried on
them.

No product is named on this page. Its tables hold totals: how many buyers, how many hits. Products
appear by name in step 4.3, with example customers.

## What the three lists found

| List | Buyers | Buyers with a hit | Share of the buyers | Bought products | On the list | Share of the bought products |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Best-sellers | 946,645 | 45,806 | 4.8% | 3,675,185 | 52,027 | 1.4% |
| Buy again | 946,645 | 95,944 | 10.1% | 3,675,185 | 120,038 | 3.3% |
| Ranked list | 946,645 | 128,015 | 13.5% | 3,675,185 | 165,342 | 4.5% |

The numbers: [ranked_lists.csv](../reports/ranked_lists/ranked_lists.csv). The SQL:
[ranked_lists.sql](../dbt/models/reporting/ranked_lists.sql).

The 12 weeks had 946,645 buyers. All three lists are tried on the same buyers, so the first column
is the same for all. Together the buyers bought 3,675,185 products. A product counts once for each
buyer who bought it in a week, however many pieces they bought.

"Buyers with a hit" is the main read-out of the step: the buyers who bought at least one of the 12
products of their list. The list to beat is "Buy again", as step 4.1 named it. The ranked list found
32,071 more buyers than "Buy again", which is 33.4% more.

"On the list" asks how much of what was bought the lists name. Of all the products that the buyers
bought, 4.5% stood on their ranked list, 3.3% on their "Buy again" list and 1.4% on the best-seller
list. A list has 12 places, and the buyers choose from the whole range of products.

## The check: does the ranked list find more buyers than "Buy again"?

The question behind the check: is the ranked list worth its effort? It is if it finds more buyers
than "Buy again", the simple list that step 4.1 named as the list to beat. Two things have to hold,
and both were fixed before any ranked list was made.

- Over the 12 weeks together, more buyers bought at least one product of their ranked list than of
  their "Buy again" list.
- The same is true in at least 10 of the 12 single weeks. This keeps a few strong weeks from
  deciding the answer alone.

Part one: over the 12 weeks together, the ranked list found 128,015 buyers and "Buy again" 95,944.
That is more than "Buy again", so part one holds. Part two: the ranked list had more buyers with a
hit in 12 of the 12 weeks, and the check asks for at least 10. So part two holds.

**The ranked list finds more buyers than Buy again.** So on these weeks the effort finds more buyers
than a list that is made by one rule. That is a first look and not the judgement: the judgement is
step 4.3, on the live weeks.

![Line chart: for each of the weeks, the share of the buyers who bought at least one product of their list, with one line for the best-seller list, one for the list "Buy again" and one for the ranked list](../reports/ranked_lists/charts/three_lists_by_week.png)

The numbers: [ranked_lists_weekly.csv](../reports/ranked_lists/ranked_lists_weekly.csv). The SQL:
[ranked_lists_weekly.sql](../dbt/models/reporting/ranked_lists_weekly.sql).

The ranked list had more buyers with a hit than "Buy again" in 12 of the 12 weeks. For the ranked
list the share of buyers with a hit was highest in the week from 29 Apr 2020 (18.9%) and lowest in
the week from 17 Jun 2020 (10.8%). For "Buy again" the share of buyers with a hit was highest in the
week from 29 Apr 2020 (14.9%) and lowest in the week from 17 Jun 2020 (8.1%). Nothing was sold
through sales channel 1 from 25 Mar 2020 to 28 Apr 2020. The first three of the 12 weeks lie in that
time: the grey band in the chart. The buyers of that time bought through the other channel only, and
the lists are tried on them as on all other buyers.

## Where the products of the ranked list come from

Three sources bring the candidates, and the model decides which of them stand on the list. This part
asks where the product at each place of a ranked list comes from. A product can come from several
sources at once, so one rule gives it one. "Bought before": the customer bought it in the 52 weeks
before the week. If not, "Best-sellers": it is one of the 12 best-sellers of the week. If neither,
"Bought together": other customers bought it in the 13 weeks before, on the same day as a product
that this customer bought.

![Three small line charts side by side, one for each source of the ranked list: for each place of the list from 1 to 12, the share of the ranked lists whose product at that place comes from the source](../reports/ranked_lists/charts/sources_by_place.png)

The same figures as a table: for each place, the share of the ranked lists whose product at that
place comes from each source.

| Place | Bought before | Bought together | Best-sellers |
| --- | ---: | ---: | ---: |
| 1 | 63.1% | 14.5% | 22.3% |
| 2 | 49.4% | 25.5% | 25.1% |
| 3 | 40.5% | 32.9% | 26.6% |
| 4 | 34.2% | 37.9% | 27.9% |
| 5 | 29.4% | 41.4% | 29.2% |
| 6 | 25.9% | 43.8% | 30.3% |
| 7 | 23.2% | 45.7% | 31.1% |
| 8 | 21.0% | 46.8% | 32.1% |
| 9 | 19.4% | 47.6% | 33.1% |
| 10 | 18.0% | 48.0% | 34.0% |
| 11 | 16.8% | 48.3% | 34.9% |
| 12 | 15.9% | 48.5% | 35.6% |

The numbers: [ranked_lists_by_source.csv](../reports/ranked_lists/ranked_lists_by_source.csv). The
SQL: [ranked_lists_by_source.sql](../dbt/models/reporting/ranked_lists_by_source.sql).

Every ranked list of these weeks holds 12 products, so the three shares of a place add up to 100%,
apart from rounding. Of all the products on the ranked lists, 29.7% were products that the customer
had bought in the 52 weeks before, 40.1% came from "Bought together" and 30.2% were best-sellers
that the customer had not bought.

![Three small line charts side by side, one for each source of the ranked list: for each place of the list from 1 to 12, the share of the products of that source at that place that the customer bought in the week](../reports/ranked_lists/charts/bought_by_source.png)

This chart and the table under it look only at the products that a source put at a place, and ask
how many of them the customer bought in the week.

| Place | Bought before | Bought together | Best-sellers |
| --- | ---: | ---: | ---: |
| 1 | 5.2% | 1.3% | 0.8% |
| 2 | 4.1% | 1.4% | 0.8% |
| 3 | 3.2% | 1.3% | 0.8% |
| 4 | 2.8% | 1.2% | 0.6% |
| 5 | 2.4% | 1.1% | 0.7% |
| 6 | 2.1% | 1.0% | 0.6% |
| 7 | 1.8% | 1.0% | 0.7% |
| 8 | 1.7% | 0.9% | 0.6% |
| 9 | 1.5% | 0.8% | 0.6% |
| 10 | 1.3% | 0.8% | 0.5% |
| 11 | 1.3% | 0.8% | 0.5% |
| 12 | 1.1% | 0.7% | 0.5% |

Of the hits of the ranked list, 59.9% were on products that the customer had bought before, 27.1% on
products from "Bought together" and 13.0% on best-sellers that the customer had not bought. Of the
products on the ranked lists that the customer had bought before, 2.9% were bought in the week. Of
those from "Bought together" it was 1.0%, and of the best-sellers that the customer had not bought
0.6%.

"Bought together" holds exactly the products that neither simple list could have shown: the customer
had not bought them, and they were no best-sellers. They are 40.1% of the products on the ranked
lists and 27.1% of its hits.

## What the model leans on

The model is told 22 things about a candidate, all of them whole numbers that are worked out from
purchases before the week. They come in five groups. The model is made of 300 small trees. Each tree
asks a few questions, such as whether the customer bought this product in the last 30 days, and
every question splits the candidates in two by one input. Two figures say how much the model uses an
input. "Splits" counts the questions that ask for it. "Gain" adds up how much better the model
fitted what it learned from after each of those questions. The tables give each input's share of all
splits and of all gain.

| Group of inputs | Inputs | Share of the splits | Share of the gain |
| --- | ---: | ---: | ---: |
| The customer and this product | 4 | 13.8% | 52.8% |
| Bought together | 3 | 6.7% | 3.4% |
| How the product sells | 8 | 52.1% | 31.5% |
| How much the customer buys | 4 | 20.0% | 5.9% |
| The customer and this kind of product | 3 | 7.5% | 6.4% |

![Bar chart: for each of the 22 inputs of the model, its share of the gain, the input with the largest share first](../reports/ranked_lists/charts/what_the_model_leans_on.png)

| What the model is told | Group | Share of the splits | Share of the gain |
| --- | --- | ---: | ---: |
| Pieces of this product that the customer bought | The customer and this product | 2.3% | 4.3% |
| Days on which the customer bought this product | The customer and this product | 1.4% | 1.7% |
| Days since the customer last bought this product | The customer and this product | 7.5% | 43.4% |
| Its place among the customer's own products | The customer and this product | 2.6% | 3.4% |
| Times it was bought together with the customer's products | Bought together | 2.5% | 0.7% |
| How many of the customer's products it was bought with | Bought together | 1.3% | 1.2% |
| Its place among the products bought together | Bought together | 2.8% | 1.5% |
| Pieces sold in the last week | How the product sells | 10.8% | 16.9% |
| Pieces sold in the last 4 weeks | How the product sells | 5.6% | 2.8% |
| Pieces sold in the last 13 weeks | How the product sells | 4.6% | 0.7% |
| Customers who bought it in the last 4 weeks | How the product sells | 3.9% | 1.4% |
| Customers who bought it in the last 13 weeks | How the product sells | 7.5% | 3.0% |
| Of 1,000 of its buyers, how many bought it on a second day | How the product sells | 6.4% | 3.1% |
| Its place on the best-seller list | How the product sells | 3.3% | 0.6% |
| Days since the product was first sold | How the product sells | 10.0% | 3.0% |
| Different products that the customer bought | How much the customer buys | 4.5% | 1.0% |
| Pieces that the customer bought | How much the customer buys | 4.2% | 0.5% |
| Days on which the customer bought | How much the customer buys | 5.5% | 2.9% |
| Days since the customer's last purchase | How much the customer buys | 5.7% | 1.5% |
| Pieces of the same design in another colour | The customer and this kind of product | 2.0% | 4.0% |
| Pieces of other products of the same type | The customer and this kind of product | 2.9% | 0.6% |
| Pieces of other products of the same department | The customer and this kind of product | 2.6% | 1.8% |

The numbers: [ranked_lists_inputs.csv](../reports/ranked_lists/ranked_lists_inputs.csv). The SQL:
[ranked_lists_inputs.sql](../dbt/models/reporting/ranked_lists_inputs.sql).

The model leans most on the inputs of the group "The customer and this product": 52.8% of what it
gained came from them. The single input with the largest share is "Days since the customer last
bought this product", with 43.4%. A large share does not make an input a cause. It says that the
model used the input much, not why customers buy. Inputs that say nearly the same thing share their
gain, so a single share can look smaller than what the input knows is worth. And the places on the
two simple lists are among the inputs, so the model can fall back on either list where it knows
nothing better.

## For whom the lists work

The more products of their own a buyer has, the more a list can know of them. This part sorts the
buyers as the page of step 4.1 did: by how many places of their "Buy again" list hold a product of
their own, from none to 12. A buyer with more own products than that counts as 12.

![Line chart: the share of the buyers with a hit for each number of own products on their list, with one line for the best-seller list, one for the list "Buy again" and one for the ranked list](../reports/ranked_lists/charts/three_lists_by_own_products.png)

| Own products on the list | Share of the buyers | Best-sellers: buyers with a hit | Buy again: buyers with a hit | Ranked list: buyers with a hit |
| --- | ---: | ---: | ---: | ---: |
| None | 12.40% | 5.9% | 5.9% | 5.9% |
| 1 | 2.64% | 4.5% | 8.1% | 10.6% |
| 2 | 3.16% | 4.6% | 9.4% | 12.9% |
| 3 | 3.02% | 4.6% | 9.6% | 12.9% |
| 4 | 2.98% | 4.7% | 10.3% | 13.5% |
| 5 | 2.83% | 4.5% | 9.9% | 13.2% |
| 6 | 2.77% | 4.5% | 9.7% | 13.5% |
| 7 | 2.63% | 4.6% | 9.8% | 13.8% |
| 8 | 2.54% | 4.6% | 9.5% | 13.2% |
| 9 | 2.46% | 4.5% | 9.4% | 13.5% |
| 10 | 2.37% | 4.6% | 9.4% | 13.5% |
| 11 | 2.29% | 4.7% | 9.2% | 13.6% |
| 12 or more | 57.90% | 4.7% | 11.4% | 15.4% |

The numbers:
[ranked_lists_by_own_products.csv](../reports/ranked_lists/ranked_lists_by_own_products.csv). The
SQL: [ranked_lists_by_own_products.sql](../dbt/models/reporting/ranked_lists_by_own_products.sql).

For 12.4% of the buyers all three lists hold the same products: the best-sellers of the week. They
had not bought in the 52 weeks before, so no source knows anything of them. The ranked list can only
put the best-sellers in another order for them. So in the first row of the table the three lists
have the same share of buyers with a hit. Among the buyers with at least one product of their own,
14.6% had a hit on the ranked list, 10.7% on "Buy again" and 4.7% on the best-seller list. 57.9% of
the buyers had 12 or more products of their own. Of them 15.4% had a hit on the ranked list, 11.4%
on "Buy again" and 4.7% on the best-seller list.

Read the table along a row: there the three lists are tried on the same buyers. Leaving out the
first row, the ranked list has a higher share of buyers with a hit than "Buy again" in 12 of the 12
rows whose figures are shown, and a lower one in 0.

## Which places of a list are right

The first place of a list is meant to be the best guess. This part asks, for each place of each
list, how many of the buyers bought the product that stood there. The model puts its candidates in
order, so if that order is worth anything, the first place of the ranked list is bought more often
than the last.

![Line chart: for each place of a list from 1 to 12, the share of the buyers who bought the product at that place, with one line for the best-seller list, one for the list "Buy again" and one for the ranked list](../reports/ranked_lists/charts/three_lists_by_place.png)

| Place | Best-sellers: buyers who bought it | Buy again: buyers who bought it | Ranked list: buyers who bought it |
| --- | ---: | ---: | ---: |
| 1 | 0.61% | 2.76% | 3.62% |
| 2 | 0.63% | 2.11% | 2.57% |
| 3 | 0.39% | 1.53% | 1.95% |
| 4 | 0.49% | 1.20% | 1.58% |
| 5 | 0.55% | 1.01% | 1.36% |
| 6 | 0.29% | 0.81% | 1.18% |
| 7 | 0.52% | 0.72% | 1.10% |
| 8 | 0.47% | 0.61% | 0.98% |
| 9 | 0.40% | 0.56% | 0.87% |
| 10 | 0.34% | 0.50% | 0.80% |
| 11 | 0.46% | 0.45% | 0.74% |
| 12 | 0.33% | 0.41% | 0.71% |

The numbers: [ranked_lists_by_place.csv](../reports/ranked_lists/ranked_lists_by_place.csv). The
SQL: [ranked_lists_by_place.sql](../dbt/models/reporting/ranked_lists_by_place.sql).

The first place of the ranked list was bought more often than the last one: by 3.6% of the buyers
against 0.7%. The product of the ranked list was bought by more buyers than the product at the same
place of "Buy again" at 12 of the 12 places whose figures are shown, and by fewer at 0.

## The measure of the competition

H&M published the data for a competition on Kaggle, which judged lists of 12 products by a measure
called "mean average precision at 12". The measure also asks where on the list a hit stands: a list
with its hit at the top scores higher than a list with the same hit at the bottom. [The page of step
4.1](simple_lists.md) says how it is worked out. It lies between 0 and 1.

Over the 12 weeks together the measure is 0.0320 for the ranked list, 0.0255 for "Buy again" and
0.0044 for the best-seller list. The value of the ranked list is higher than that of "Buy again".

These values cannot be set next to the leaderboard of the competition. The competition judged lists
for one week that the published data does not hold: the seven days after its last day. This page
judges lists for the buyers of 12 earlier weeks. The measure is shown because it is the one that
people who know the competition will ask for. The check of this page does not use it.

The numbers: [ranked_lists.csv](../reports/ranked_lists/ranked_lists.csv) and
[ranked_lists_weekly.csv](../reports/ranked_lists/ranked_lists_weekly.csv). The SQL:
[ranked_lists.sql](../dbt/models/reporting/ranked_lists.sql) and
[ranked_lists_weekly.sql](../dbt/models/reporting/ranked_lists_weekly.sql).

## What the model learned from

The model is LightGBM, with 300 trees. It learned from the buyers of the 28 weeks from 25 Sep 2019
to 7 Apr 2020: 2,020,324 buyers. For them the three sources brought 90,307,144 candidates that
passed the filter, 44.7 for a buyer on average. 463,917 of the candidates were bought in their week,
which is 0.5% of them. The model learned from 9,455,172 candidates: every one that was bought, and
one in 10 of the others, drawn in a fixed way.

The buyers of those 28 weeks bought 6,481,377 products in all, as [the page of step
4.1](simple_lists.md) counted them. 7.2% of them were among the candidates. No list can show a
product that is not a candidate. So however long a list was, it could not have found more than that
share of the bought products in those weeks. A list of 12 can find at most as much.

For the 12 weeks of the lists the sources brought 40,501,588 candidates that passed the filter, for
946,645 buyers: 42.8 for a buyer on average. The job kept up to 12 of them for each buyer. It did
not read what was bought in those weeks, so it could not count how many of these candidates were
bought.

The numbers: [ranked_lists_model.csv](../reports/ranked_lists/ranked_lists_model.csv). The SQL:
[ranked_lists_model.sql](../dbt/models/reporting/ranked_lists_model.sql).

## What this page cannot say

- **Whether a list makes anybody buy.** A hit is not an effect. Nobody was shown a list, so a hit
  says that the list named a product that the customer bought, not that showing it would have made
  them buy. That needs a test in which some customers see a list and others do not.
- **How the ranked list does on weeks that nothing has looked at.** The 12 weeks are not unseen:
  step 4.1 tried its two lists on them, and this step was designed with those results in mind. Step
  4.3 tries the lists on the live weeks, which no list of products has been tried on.
- **Anything about customers who did not buy.** Only buyers get a list here and only buyers are
  judged, and the model learned from buyers only. So no share on this page is a share of all
  customers.
- **How likely a customer is to buy a product.** The number of the model is an order of a customer's
  candidates and not a chance.
- **That two products were bought in one basket.** The data has no order number. "Bought together"
  means bought by the same customer on the same day, and the data cannot tell one basket from two on
  a day.
- **Why a product was bought again.** The data holds no returns. A customer who buys the same
  product again may be changing a size, and the data cannot tell that from wanting it twice.
- **Whether a product could still be bought.** The data holds no stock. The filter drops a product
  that sold nothing for four weeks, and that is all it can know. The data holds purchases only,
  never what a customer looked at.
- **Why customers buy.** What the model leans on says which inputs it used, not what makes a
  customer buy.
- **How the lists do in ordinary weeks.** Nothing was sold through sales channel 1 from 25 Mar 2020
  to 28 Apr 2020. The first three of the 12 weeks lie in that time, and so do the last two of the 28
  weeks that the model learned from. The buyers of that time bought through the other channel only.
  The pairs of "Bought together" are counted over the 13 weeks before a week, and for every one of
  the 12 weeks a part of those 13 weeks falls into that time. [The findings page](findings.md) shows
  how unusual those weeks were.
- **Anything about one customer.** Every figure is a total over many buyers.

## What the owner of the project can change

- **The three sources and their limits.** How far back a customer's own products and the pairs are
  counted, how often a pair has to be seen, and how many products each source may bring.
- **The filter.** Four weeks without a sale. It could be shorter or longer.
- **What the model is told.** No price, nothing from the customer file and no time of the year is
  among the inputs.
- **The kind of model and its settings.** One model with fixed settings. It could be tuned, or
  compared with others, on weeks kept apart for that.
- **Whether the list gets a rule on variety.** As it is, a list may hold the same design in two
  colours.
- **Who gets a list.** Every customer who bought in the week. It could be every customer.
- **The weeks, and which read-out is the main one.** The lists are tried on the 12 weeks before the
  live weeks, and the main read-out is the share of the buyers with a hit.

Each change is a new run with new figures. It is written down on [the decisions page](decisions.md)
before its result is looked at.

## What comes next

Step 4.3 judges the lists of this stage on the live weeks, against the simple lists, and shows
example customers under neutral labels. No list of products has been tried on those weeks, so they
can serve as the judgement. Its rules are written down before it starts, and it starts when the
owner of the project asks for it. Stage 3, the question of who really needs a discount, comes after
stage 4: the owner decided that order.

## How this page is made

- A job in Python makes the lists: `python -m retail.recommend.rank_products`. Every number of the
  rules is in [plan.py](../src/retail/recommend/plan.py), and the six stages are in
  [pipeline.py](../src/retail/recommend/pipeline.py). The job writes three tables into the dataset
  `ml`. `recommendations` holds the 12 products of each buyer of each week. That table is about
  single customers, so nothing public reads it.
- The job ran with lightgbm 4.7.0 and numpy 2.5.5. Its seed is fixed and its inputs are whole
  numbers, so the same purchases give the same lists on every run. A short code is worked out from
  all lists together: `lists-c86b3d5676a5641c`. A later run that gives another code has made other
  lists.
- The job never reads what was bought in a week of the lists, and it counts no hit. dbt compares the
  lists with the purchases afterwards, inside its queries
  ([int_ranked_list_hits.sql](../dbt/models/intermediate/int_ranked_list_hits.sql)). No table of
  hits is stored.
- dbt then builds seven small result tables in the dataset `reporting`, which hold totals only. The
  SQL is in [dbt/models/reporting](../dbt/models/reporting), in the files whose names start with
  `ranked_lists`.
- Ten checks run at every build. Every buyer of a week has exactly one list, and nobody else has
  one. A list holds different products without a gap. Every product of a list sold a piece in the
  four weeks before, and comes from one of the three sources, which SQL works out a second time. The
  hits of every week, every place and every source are counted again by the day. The rows of the two
  simple lists have to be those of step 4.1. The buyers with and without a product of their own have
  to be the buyers with and without a score that [the page on the target and the
  features](target_and_features.md) counted. And the model has to have learned from earlier weeks
  only.
- Tests on made-up customers, who buy on days and in numbers that sit on each side of every limit,
  work the whole job out a second time in plain Python, and make sure that no list changes when the
  purchases from the first day of its week on are changed
  ([tests/test_ranked_lists.py](../tests/test_ranked_lists.py)).
- The job "Build the tables" runs all of this on the full data. The job "Print the answers" then
  prints the result tables: [this
  run](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52208773467). Only totals
  are printed, and no count of 1 to 9 customers.
- The printed tables are saved in [reports/ranked_lists](../reports/ranked_lists), each with a
  fingerprint, so a number changed by hand is noticed.
- `uv run python -m retail.reports.ranked_page` draws the charts and writes this page from the saved
  tables. A test writes the page once more and compares, so the page and the tables cannot drift
  apart.
