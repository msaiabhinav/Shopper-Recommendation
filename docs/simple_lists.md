# Two simple lists of products: best-sellers and "Buy again"

<!-- This page is written by src/retail/reports/lists_page.py from the saved
     result tables. Change that file and run it again. Do not change this page by hand. -->

Stage 4 of the project asks what to show each customer: 12 products for a customer and a week. This
page is step 4.1, the first step of that stage, and it builds no model. It makes the two simplest
lists that a retailer could show a customer, and counts how often a customer bought a product that
stood on their list.

The two lists are the yardstick of the stage. A list that a later step builds with more effort has
to find more buyers than the better of these two. If it does not, the effort was not worth it.

This is a personal project on the data that H&M published for a competition on Kaggle. H&M has no
part in it.

## In short

- **Buy again finds more buyers than the best-sellers**, by the check that was written down in
  advance. Over the 40 weeks together, 9.0% of the buyers bought at least one product of their "Buy
  again" list, and 4.8% bought one of the best-seller list. "Buy again" had more buyers with a hit
  in 40 of the 40 weeks.
- The list to beat is "Buy again": it found more buyers. A list that a later step builds has to find
  more buyers than this one, or the effort was not worth it.
- Most buyers bought nothing that their list named: 91.0% of them had no hit on "Buy again", the
  list to beat.
- Of all the products that the buyers bought, 3.2% stood on their "Buy again" list and 1.5% on the
  best-seller list.
- For 11.4% of the buyers the two lists are one and the same list. They had not bought in the 52
  weeks before, so nothing is known of them.
- 61.1% of the buyers had 12 or more products of their own, so their "Buy again" list held no
  best-seller. Of them 10.0% had a hit on "Buy again" and 5.0% on the best-seller list.
- The first place of a list was bought more often than the last one: by 2.6% of the buyers against
  0.4% for "Buy again", and by 0.6% against 0.3% for the best-seller list.
- At the first place of "Buy again" stands the product that the customer bought most recently. 2.9%
  of those products were bought again in the week.
- A hit says that a list named a product that the customer bought. It does not say that showing the
  list would have made them buy it: nobody was shown a list.

## The rules were written first

The two lists, the weeks, what the page reads out and the check were written down before any list
was tried on the real data: on [the decisions page](decisions.md), under "Step 4.1", and in the code
of [this
commit](https://github.com/msaiabhinav/Shopper-Recommendation/commit/3731d410e206df349d533ad0356f533610e43a10).
After that commit the tables were first built on a tenth of the customers, in [these
checks](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52172263138). Their log
shows counts only, and nobody looked at the tables of that trial. Then the tables were built once
from the full data, in [this
run](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52173689840). No rule,
limit, read-out or check was changed because of a result.

The code that writes this page was pushed before any result was printed, in [this
commit](https://github.com/msaiabhinav/Shopper-Recommendation/commit/5d056cd4d5fd12ad50ff8e94438af5d33429db17).
The job that prints the tables had not been started by then. The code has a sentence for either
outcome of the check, and tests write the page from made-up tables for each of them. This paragraph
was written in that commit and could appear only afterwards, because a commit cannot name itself.
Whatever else was changed on this page after the result was known is listed on [the decisions
page](decisions.md), under "What happened when the lists were tried".

## The two lists

A list is 12 products for one customer and one week. A product is one row of the products table of
the data: one design in one colour or pattern. A week runs from Wednesday to Tuesday, like every
week of the project. Its first day is the cut-off date of the list: a list is made from purchases
before that day and from nothing after.

- **Best-sellers.** The 12 products that sold the most pieces in the week before the week. Among
  products with equally many pieces, the lower product number comes first. Every customer gets the
  same list. The week before is the seven days that end on the day before the week of the list.
- **Buy again.** The products the customer bought in the 52 weeks before the week, the most recently
  bought first. Among products last bought on the same day, the one bought in more pieces comes
  first, then the lower product number. If the customer bought more than 12 different products, the
  list holds the first 12. If fewer, the best-sellers of the week that are not on the list yet fill
  the places that are left, in their order. A customer who did not buy in those 52 weeks has no
  products of their own, so their list is the best-seller list.

A list can only be tried on a customer who buys something in the week: where nothing is bought, no
list can be right or wrong. So each list is set against what the customer bought in the seven days
of the week. A product that stood on the list and was bought is a hit. It counts once, however many
pieces were bought. That is no look ahead: the list is made from purchases before the week, whether
or not the customer buys in it.

This page calls a customer who bought in a week a buyer of that week. Over several weeks together, a
customer who bought in three of them counts as three buyers.

The lists are tried on 40 weeks: from 25 Sep 2019 to 30 Jun 2020. These are the weeks before the
live weeks, which start on 1 Jul 2020. No list is tried on a live week here. Step 4.3 judges the
lists of this stage on later weeks, and the live weeks are the only weeks that are left for that.
Who bought in the live weeks has been looked at before, on [the page of the replay](replay.md) and
on [the page on the customer groups](customer_groups.md). No list of products has been tried on
them.

The two lists learn nothing. Each is made by a fixed rule, so trying them on these 40 weeks cannot
bend them towards a good result.

No product is named on this page. Its tables hold totals: how many buyers, how many hits. Products
appear by name in step 4.3, with example customers.

## What the two lists found

| List | Buyers | Buyers with a hit | Share of the buyers | Bought products | On the list | Share of the bought products |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Best-sellers | 2,966,969 | 143,477 | 4.8% | 10,156,562 | 157,406 | 1.5% |
| Buy again | 2,966,969 | 267,457 | 9.0% | 10,156,562 | 325,864 | 3.2% |

The numbers: [simple_lists.csv](../reports/simple_lists/simple_lists.csv). The SQL:
[simple_lists.sql](../dbt/models/reporting/simple_lists.sql).

The 40 weeks had 2,966,969 buyers. Both lists are tried on the same buyers, so the first column is
the same for both. Together the buyers bought 10,156,562 products. A product counts once for each
buyer who bought it in a week, however many pieces they bought.

"Buyers with a hit" is the main read-out of the step: the buyers who bought at least one of the 12
products of their list. "Buy again" found 123,980 more buyers than the best-seller list, which is
86.4% more.

"On the list" asks how much of what was bought the lists name. Of all the products that the buyers
bought, 3.2% stood on their "Buy again" list and 1.5% on the best-seller list. A list has 12 places,
and the buyers choose from the whole range of products.

## The check: does "Buy again" find more buyers than the best-sellers?

The question behind the check: does knowing what a customer bought before help to pick products for
them? It does if "Buy again", the list that knows the customer, finds more buyers than the
best-seller list, which is the same for everybody. Two things have to hold, and both were fixed
before any list was tried.

- Over the 40 weeks together, more buyers bought at least one product of their "Buy again" list than
  of the best-seller list.
- The same is true in at least 34 of the 40 single weeks. This keeps a few strong weeks from
  deciding the answer alone.

Part one: over the 40 weeks together, "Buy again" found 267,457 buyers and the best-seller list
143,477. That is more than the best-seller list, so part one holds. Part two: "Buy again" had more
buyers with a hit in 40 of the 40 weeks, and the check asks for at least 34. So part two holds.

**Buy again finds more buyers than the best-sellers.** The list to beat is "Buy again": it found
more buyers. A list that a later step builds has to find more buyers than this one, or the effort
was not worth it.

![Line chart: for each of the weeks, the share of the buyers who bought at least one product of their list, with one line for the best-seller list and one for the list "Buy again"](../reports/simple_lists/charts/hits_by_week.png)

The numbers: [simple_lists_weekly.csv](../reports/simple_lists/simple_lists_weekly.csv). The SQL:
[simple_lists_weekly.sql](../dbt/models/reporting/simple_lists_weekly.sql).

"Buy again" had more buyers with a hit than the best-seller list in 40 of the 40 weeks. For "Buy
again" the share of buyers with a hit was highest in the week from 29 Apr 2020 (14.9%) and lowest in
the week from 18 Dec 2019 (7.4%). For the best-seller list the share of buyers with a hit was
highest in the week from 22 Apr 2020 (8.1%) and lowest in the week from 4 Dec 2019 (2.7%). Nothing
was sold through sales channel 1 from 25 Mar 2020 to 28 Apr 2020: the grey band in the chart. Those
weeks were no ordinary weeks, and the lists are tried on them like on any other.

## For whom the lists work

"Buy again" puts a customer's own products on the list first, and a list has 12 places. So between
none and 12 places of a buyer's list hold products of their own, and best-sellers fill the rest.
This part sorts the buyers by that number. The more own products, the more the list knows of the
buyer.

![Bar chart: the share of the buyers for each number of own products on their list "Buy again", from none to 12 or more](../reports/simple_lists/charts/buyers_by_own_products.png)

| Own products on the list | Share of the buyers | Best-sellers: buyers with a hit | Best-sellers: bought products on the list | Buy again: buyers with a hit | Buy again: bought products on the list |
| --- | ---: | ---: | ---: | ---: | ---: |
| None | 11.36% | 5.0% | 1.7% | 5.0% | 1.7% |
| 1 | 2.45% | 4.1% | 1.8% | 8.0% | 3.4% |
| 2 | 2.84% | 4.3% | 1.8% | 8.8% | 3.7% |
| 3 | 2.73% | 4.4% | 1.7% | 8.8% | 3.7% |
| 4 | 2.70% | 4.4% | 1.7% | 9.2% | 3.8% |
| 5 | 2.60% | 4.3% | 1.7% | 8.8% | 3.6% |
| 6 | 2.54% | 4.4% | 1.7% | 8.7% | 3.6% |
| 7 | 2.46% | 4.4% | 1.7% | 8.8% | 3.6% |
| 8 | 2.40% | 4.4% | 1.6% | 8.4% | 3.5% |
| 9 | 2.33% | 4.4% | 1.6% | 8.3% | 3.4% |
| 10 | 2.27% | 4.6% | 1.7% | 8.2% | 3.3% |
| 11 | 2.20% | 4.6% | 1.7% | 8.1% | 3.2% |
| 12 or more | 61.12% | 5.0% | 1.5% | 10.0% | 3.3% |

The numbers:
[simple_lists_by_own_products.csv](../reports/simple_lists/simple_lists_by_own_products.csv). The
SQL: [simple_lists_by_own_products.sql](../dbt/models/reporting/simple_lists_by_own_products.sql).

![Line chart: the share of the buyers with a hit for each number of own products on their list, with one line for the best-seller list and one for the list "Buy again"](../reports/simple_lists/charts/hits_by_own_products.png)

For 11.4% of the buyers the two lists are one and the same list. They had not bought in the 52 weeks
before, so nothing is known of them. They are the buyers without a score of stage 2: [the page on
the target and the features](target_and_features.md) counted the same customers in another way. In
the first row of the table both lists are the best-seller list, so their figures are the same. Among
the buyers with at least one product of their own, 9.5% had a hit on "Buy again" and 4.8% on the
best-seller list. The share of buyers with a hit on "Buy again" is highest for the buyers with 12 or
more own products (10.0%) and lowest for the buyers with no product of their own (5.0%).

Read the table along a row: there both lists are tried on the same buyers. Down a column the buyers
differ in more than what a list knows of them. A buyer with 12 or more products of their own bought
3.7 different products in the week on average, and a buyer with one product of their own 2.5. A
buyer who buys more products in a week gives any list more chances of a hit.

## Which places of a list are right

The first place of a list is meant to be the best guess. This part asks, for each place of each
list, how many of the buyers bought the product that stood there. If the order of a list is worth
anything, the first place is bought more often than the last.

![Line chart: for each place of a list from 1 to 12, the share of the buyers who bought the product at that place, with one line for the best-seller list and one for the list "Buy again"](../reports/simple_lists/charts/hits_by_place.png)

| Place | Best-sellers: buyers who bought it | Buy again: buyers who bought it | Buy again: lists with an own product here | Buy again: own products bought again |
| --- | ---: | ---: | ---: | ---: |
| 1 | 0.59% | 2.60% | 88.6% | 2.86% |
| 2 | 0.56% | 1.81% | 86.2% | 2.02% |
| 3 | 0.53% | 1.32% | 83.3% | 1.48% |
| 4 | 0.47% | 1.02% | 80.6% | 1.16% |
| 5 | 0.41% | 0.84% | 77.9% | 0.94% |
| 6 | 0.38% | 0.68% | 75.3% | 0.78% |
| 7 | 0.44% | 0.59% | 72.8% | 0.64% |
| 8 | 0.41% | 0.50% | 70.3% | 0.55% |
| 9 | 0.43% | 0.46% | 67.9% | 0.48% |
| 10 | 0.37% | 0.42% | 65.6% | 0.43% |
| 11 | 0.39% | 0.38% | 63.3% | 0.38% |
| 12 | 0.34% | 0.36% | 61.1% | 0.34% |

The numbers: [simple_lists_by_place.csv](../reports/simple_lists/simple_lists_by_place.csv). The
SQL: [simple_lists_by_place.sql](../dbt/models/reporting/simple_lists_by_place.sql).

The first place of a list was bought more often than the last one: by 2.6% of the buyers against
0.4% for "Buy again", and by 0.6% against 0.3% for the best-seller list. On 88.6% of the lists "Buy
again" the first place held a product of the customer's own, and on 61.1% the last place did. On the
other lists a best-seller stood there. The rule of the list decides this: a place holds an own
product on every list with at least that many own products.

The last column looks only at the places that held an own product, and asks how many of those
products the customer bought again in the week. At the first place of "Buy again" stands the product
that the customer bought most recently. 2.9% of those products were bought again in the week.

![Bar chart: for each place of the list "Buy again", the share of the own products at that place that the customer bought again in the week](../reports/simple_lists/charts/own_products_bought_again.png)

## The measure of the competition

H&M published the data for a competition on Kaggle. It asked for 12 products for each customer and
judged the lists by a measure called "mean average precision at 12". The measure also asks where on
the list a hit stands. For one buyer it works like this. Go down the list. At every place where the
product was bought, write down which share of the places up to there were hits: a hit at place 1
gives 1 of 1, a second hit at place 3 gives 2 of 3. Add those shares up and divide by the number of
different products that the buyer bought, or by 12 if they bought more. A list with its hit at the
top scores higher than a list with the same hit at the bottom. The mean over all buyers is the
measure. It lies between 0 and 1.

Over the 40 weeks together the measure is 0.0242 for "Buy again" and 0.0051 for the best-seller
list. The value of "Buy again" is higher than that of the best-seller list.

These values cannot be set next to the leaderboard of the competition. The competition judged lists
for one week that the published data does not hold: the seven days after its last day. This page
judges lists for the buyers of 40 earlier weeks. The measure is shown because it is the one that
people who know the competition will ask for. The check of this page does not use it.

The numbers: [simple_lists.csv](../reports/simple_lists/simple_lists.csv) and
[simple_lists_weekly.csv](../reports/simple_lists/simple_lists_weekly.csv). The SQL:
[simple_lists.sql](../dbt/models/reporting/simple_lists.sql) and
[simple_lists_weekly.sql](../dbt/models/reporting/simple_lists_weekly.sql).

## What this page cannot say

- **Whether a list makes anybody buy.** A hit is not an effect. Nobody was shown a list, so a hit
  says that the list named a product that the customer bought, not that showing it would have made
  them buy. That needs a test in which some customers see a list and others do not.
- **Anything about customers who did not buy.** Only buyers are judged, so no share on this page is
  a share of all customers. In most weeks most customers buy nothing, and [the page on the target
  and the features](target_and_features.md) says how few do.
- **Why a product was bought again.** The data holds no returns. A customer who buys the same
  product again may be changing a size, and the data cannot tell that from wanting it twice.
- **Whether a product could still be bought.** The data holds no stock, so a list may name a product
  that was sold out. It holds purchases only, never what a customer looked at.
- **What a product in another colour would have counted.** A product is one design in one colour. A
  customer who buys a design again in another colour bought another product, and that is no hit.
- **How the lists do in an ordinary year.** Nothing was sold through sales channel 1 from 25 Mar
  2020 to 28 Apr 2020, inside the 40 weeks. [The findings page](findings.md) shows how unusual those
  weeks were.
- **How the lists do on weeks that nothing has looked at.** The 40 weeks are the weeks that stage 2
  learned from. The two lists learn nothing, so that bends no figure here. The lists of the later
  steps do learn, and they are judged on the live weeks.
- **Anything about one customer.** Every figure is a total over many buyers.

## What the owner of the project can change

- **What counts as a product.** One design in one colour, as here, or one design in any colour.
- **The week of the best-sellers.** The seven days before the week. It could be two weeks or four.
- **How far "Buy again" looks back and how it orders the products.** 52 weeks, the most recently
  bought first.
- **Whether best-sellers fill the list "Buy again".** Without them a customer with few own products
  gets a short list.
- **Which read-out is the main one.** The share of the buyers with at least one hit. It could be the
  share of the bought products on the list, or the measure of the competition.
- **The weeks.** The 40 weeks before the live weeks.
- Each change is a new build with new figures. It is written down on [the decisions
  page](decisions.md) before its result is looked at.

## What comes next

Step 4.2 builds lists with more effort: products that are bought together, and a ranker that puts
the candidates in order, 12 products for each customer. Step 4.3 then judges those lists on the live
weeks, against the list to beat of this page: "Buy again". Each step starts when the owner of the
project asks for it. Stage 3, the question of who really needs a discount, comes after stage 4: the
owner decided that order.

## How this page is made

- dbt makes the best-seller list of each week. `fct_best_sellers` in the dataset `marts` holds the
  12 products of each of the 40 weeks. The SQL, with the rule, is in
  [fct_best_sellers.sql](../dbt/models/marts/fct_best_sellers.sql).
- The lists "Buy again" are not stored: 12 rows for every buyer of every week would take more room
  than the project has left in BigQuery. dbt works them out inside its queries
  ([int_buy_again_lists.sql](../dbt/models/intermediate/int_buy_again_lists.sql)) and keeps only the
  hits. `fct_list_hits` in `marts` holds every product that a customer bought in a week and that
  stood on one of their two lists. That table is about single customers, so nothing public reads it.
- dbt then builds four small result tables in the dataset `reporting`, which hold totals only. The
  SQL is in [dbt/models/reporting](../dbt/models/reporting), in the files whose names start with
  `simple_lists`.
- Five checks run at every build. One counts the pieces of every best-seller a second time, by the
  day where the table counts by the week. One works every hit out a second time without building a
  list. One sets the weekly table against the purchases and against the buyers that [the findings
  page](findings.md) counted. One sets the other tables against the hits and against the buyers with
  a score of stage 2. One counts the hits of every place again.
- Tests on made-up customers, who buy on days and in numbers that sit on each side of every limit,
  make sure that the rules do what the words say, and that no list changes when the purchases from
  the first day of its week on are changed
  ([tests/test_simple_lists.py](../tests/test_simple_lists.py)).
- The job "Build the tables" runs all of this on the full data. The job "Print the answers" then
  prints the result tables: [this
  run](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52177193909). Only totals
  are printed, and no count of 1 to 9 customers.
- The printed tables are saved in [reports/simple_lists](../reports/simple_lists), each with a
  fingerprint, so a number changed by hand is noticed.
- `uv run python -m retail.reports.lists_page` draws the charts and writes this page from the saved
  tables. A test writes the page once more and compares, so the page and the tables cannot drift
  apart.
