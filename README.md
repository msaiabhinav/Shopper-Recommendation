# Shopper Recommendation with Discount Targeting

[![Checks](https://github.com/msaiabhinav/Shopper-Recommendation/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/msaiabhinav/Shopper-Recommendation/actions/workflows/ci.yml)
![Python 3.12](https://img.shields.io/badge/python-3.12-3776AB?logo=python&logoColor=white)
![dbt](https://img.shields.io/badge/dbt-1.12-FF694B?logo=dbt&logoColor=white)
![BigQuery](https://img.shields.io/badge/warehouse-BigQuery-4285F4?logo=googlebigquery&logoColor=white)

A decision tool for a fashion retailer's marketing team, built on 31.8 million real purchases.
It is designed to answer three questions about every customer:

1. **Who is likely to buy more?** A score for the coming week.
2. **What should we show them?** Twelve products for each customer.
3. **Who really needs a discount?** Yes or no for each customer, never a percentage.

The aim is more sales without wasted discounts.

> **Project status: in progress.** The data warehouse, the business analysis, the customer
> features, the comparison of purchase models and a week-by-week replay of the best model are
> finished. So is a picture of who the customers are: eight groups by plain rules, and how
> customers move between those groups over a year. The product picks are finished as well: twelve
> products for each customer. A list built with more effort was judged against two simple lists on
> 12 later weeks and found more buyers than either of them, and six example customers show what
> such a list looks like. The discount question has its first answer: the published results of a
> real voucher test of another shop were read out, with one caution. A yes or no rule for vouchers
> was then made from that test and judged on customers that its models had not seen: the test
> cannot tell the rule from a random choice, and a simple order of the customers came out ahead of
> it. H&M's own customers now have a discount score with a yes or a no, worked out from their own
> purchases. Its test had two pass lines that were written down in advance. The score passed one
> and missed the other, and every place that shows the score says so. The discount part ends with
> the design of the test that a retailer would have to run, on one page: only a test in which
> chance decides who is offered a discount can show what a discount changes. The project itself
> runs no test and sends nothing to anybody. The final list is built as well: one row for each
> customer who bought in the last year of the data, for the first week after the data ends, with
> a place in the order of likely buyers, the discount score with its yes or no, and twelve
> products. Nothing about that week can be checked, and the page of the list says so. One page now
> sets every test of the project side by side: eight passed, one passed with a caution and three
> failed. The test of the rule for vouchers is one of the three that failed.
> An assistant that answers questions about the results in plain words is built as well: a small
> open AI model writes a query, code checks it, and only then BigQuery answers. It passed its test
> on questions with known answers. That is the twelfth test of the page.
> The weekly brief is built as well: code writes every figure of it, and the same small model adds
> one opening paragraph, which code checks before it is shown. In a trial the model wrote for all
> 13 weeks of the replay, and all 13 paragraphs passed the checks at the first try. A brief is a
> page to read, and nothing is sent to anybody. The dashboard is still to come. The case study
> is written: [the case in short](#the-case-in-short) tells the whole story on two screens. The
> code of the assistant and of the weekly brief came to the main branch on 31 Dec 2026, and the
> weekly run has been on its schedule since then. The [last
> walkthrough](docs/walkthroughs/stage_7.md#what-is-still-open) lists what is still open.
> The [roadmap](#roadmap) shows each stage.

*This is a personal learning project on data that H&M published for a Kaggle competition. H&M has
no part in it.*

**Contents:** [The case in short](#the-case-in-short) · [Findings](#findings-so-far) ·
[How it works](#how-it-works) · [Data](#data) · [Quality](#how-the-results-are-kept-honest) ·
[Run it](#run-it-yourself) · [Repository](#repository-layout) · [Roadmap](#roadmap) ·
[Documentation](#documentation)

## The case in short

**The problem.** A fashion retailer wants more sales without wasted discounts. Every week its
marketing team has to decide whom to address, what to show them and who gets a discount. A discount
for everybody is the easy answer and the costly one: most of it goes to customers who would have
bought anyway.

**The data.** 31.8 million purchases of 1.37 million customers over two years, which H&M published
for a competition on Kaggle. Purchases cannot say what a discount changes. For that one question the
project reads the published results of a real voucher test of another shop, Lazada (the paper DESCN,
KDD 2022), and keeps them apart from H&M's data.

**What was built.** A warehouse in BigQuery with 855 automatic checks. A score of who is likely to
buy in a week. Twelve products for each customer. A discount score with a yes or a no. One final
list that sets the three side by side for 992,532 customers. And on top of the results, an assistant
that answers questions in plain words and a weekly brief.

**What came out.** Each question in this table had its rule written down before its result was
looked at. The step is the number of the build step, and the link leads to the page with the
figures.

| Step | Question | What came out | Verdict |
| --- | --- | --- | --- |
| 1.3 | Can a reduced price be read from the prices? ([page](docs/markdown_check.md#the-answer-in-short)) | 2 of the 4 pass lines hold | **Failed** |
| 2.2 | Does the best of 13 models find more buyers than a simple rule? ([page](docs/model_comparison.md#in-short)) | The model's top tenth of the customers held 34.2% of the buyers with a score, and the rule's 33.0%. The model was ahead in 12 of the 12 weeks | **Passed**, by a small lead |
| 2.3 | Does that hold on later weeks that had no part in building the model? ([page](docs/replay.md#in-short)) | 31.9% of all buyers against 31.1%, ahead in 12 of the 12 weeks | **Passed** |
| 2B.1 | Do eight groups by plain rules tell the customers apart? ([page](docs/customer_groups.md#in-short)) | Bought again afterwards: 92.9% of the Frequent customers and 6.5% of the Gone ones | **Passed** |
| 2B.2 | Does the order of the groups last a year? ([page](docs/customer_moves.md#in-short)) | Gone a year later: 67.8% of the Slipping away customers and 1.1% of the Frequent ones | **Passed** |
| 4.1 | Does a list of what a customer bought before find more buyers than the best-sellers? ([page](docs/simple_lists.md#in-short)) | 9.0% of the buyers bought a product of their list, against 4.8%. Ahead in 40 of the 40 weeks | **Passed** |
| 4.2 | Does a ranked list find more buyers than that list? A first look ([page](docs/ranked_lists.md#in-short)) | 13.5% against 10.1%, ahead in 12 of the 12 weeks | **Passed** |
| 4.3 | Does that hold on later weeks on which no list had been tried? ([page](docs/judged_lists.md#in-short)) | 11.8% against 8.4%, ahead in 12 of the 12 weeks | **Passed** |
| 3.1 | Did a voucher raise the response in the other shop's test? ([page](docs/voucher_test.md#in-short)) | 3.70% responded with a voucher and 3.33% without one. The difference is 0.37 percentage points, with a 95 percent range from 0.20 to 0.54 | **Passed with a caution** |
| 3.2 | Can a rule pick the customers for whom a voucher does more? ([page](docs/voucher_rule.md#in-short)) | A voucher did 0.07 percentage points more for the customers with a yes than for those with a no, with a 95 percent range from −0.27 to 0.41 that holds zero | **Failed**: the test cannot tell the rule from a random choice |
| 3.3 | Does a discount score from H&M's own purchases pass its two pass lines? ([page](docs/discount_score.md#in-short)) | The first holds in 12 of the 12 weeks and the second in 8 of the 12 weeks, where at least 10 were asked for | **Failed**: it passed one pass line and missed the other |
| 6.3 | Can a small AI model answer questions about the results? ([page](docs/ask_the_data.md#in-short)) | 75 right answers of 108, against 6 for a look-up without a model | **Passed**. BigQuery had the last word on 31 Dec 2026: 12 of the 1,080 outcomes changed, and the model and the verdict stayed |

Of these twelve tests, eight passed, one passed with a caution and three failed. That count is no
score: the tests ask different things, and a pass is the pass of a rule that was set in advance, not
a proof that something works in a shop. The final list has no row, because nothing about its week
can be checked, and neither has the weekly brief, whose trial had no pass line.

**What did not work, and what was done about it.**

- **A reduced price cannot be read from H&M's prices.** The price column mixes price cuts for
  everybody with lower prices that only some buyers got. So "bought at a reduced price" is a guess,
  and it is treated as one wherever the discount score uses it.
- **The discount score missed one of its two pass lines.** A yes says reliably that a customer
  seldom buys on their own. It does not say reliably that the customer buys at reduced prices when
  they buy. The score was not changed afterwards to make it pass. A yes is shown as a hint for a
  person to look at a customer, never as a finding that a discount is needed.
- **The rule for vouchers could not be told from a random choice,** and a simple order of the
  customers by who responds at all came out ahead of it. Both are said wherever the rule is shown.
- **Where a model won, something simpler got most of the way.** In its top tenth of the customers
  the purchase model found 34.2% of the buyers with a score, and a rule without a model found
  33.0%. The ranked list found more buyers than the simple list on the later weeks, and still
  88.2% of the buyers bought nothing that their list named.

**What the project cannot say.** Nobody was shown a list and nobody was offered a discount. So a
hit is not an effect, and nothing in H&M's data can show that a discount works. Only a test in which
chance decides who is offered a discount can show that, and its design is
[one page](docs/retailer_test.md#the-design). The project itself runs no test and sends nothing to
anybody. The data ends in September 2020, after a year that was no ordinary one. And the voucher
test is about another shop's customers: it proves a method and says nothing about H&M's.

**How it was built.** The owner of this repository set the goal, chose the data and the tools, and
decided each change of the frozen design up to stage 5. An AI coding assistant, Claude, wrote the
code, the SQL and the pages under written rules ([CLAUDE.md](CLAUDE.md)). It also made the smaller
choices on the way, and the choices of stages 6 and 7, after the owner had asked for the rest to be
finished without waiting. Each of those is recorded as Claude's, with the note that the owner can
change it, and [decisions.md](docs/decisions.md) says who decided what. The rules carried the work:
a rule is written down before its result, every model has something simple to beat, code writes the
result pages and tests compare them, and what did not work is said as plainly as what did. The jobs
of this repository stayed inside the free limits of BigQuery and of GitHub Actions.

**Where to read on.** [Findings so far](#findings-so-far) has each result with its chart and with
what it means for marketing. The walkthroughs tell the story stage by stage in plain words, and
[the last one](docs/walkthroughs/stage_7.md) looks back at the whole project.

## Findings so far

| What the data shows | What it means for marketing |
| --- | --- |
| The best tenth of the customers brings **51.1%** of the spend. | Being right about a small group of customers matters most. |
| **46.1%** of a week's customers buy again within 4 weeks, and 73.5% within 13 weeks. | A coupon for every recent buyer would often go to somebody who was coming back anyway. |
| Year 2 took **9.0%** less spend, because the customers who stayed bought less. New customers made up for the lost ones. | Customers who still buy, but less than before, deserve the closest look. |
| **46.5%** of year 2's pieces came from products on sale for under 13 weeks. | Recommendations have to cope with new products that have little history. |
| On average, **6.7%** of the scored customers buy in a given week. | A model has to be judged by the buyers it finds, not by its share of right answers. |
| The best of 13 models finds **34.2%** of the buyers among the tenth of the customers it puts first. A simple rule finds 33.0%. | The model earns its place, but a rule that needs no model gets most of the way. |
| Replayed on 12 later weeks that had no part in building the model, its top tenth of the customers holds **31.9%** of all buyers. The simple rule's holds 31.1%. | The result holds on new weeks, and the lead over the rule stays small. |
| Sorted into eight groups by plain rules, **92.9%** of the Frequent customers bought again in the next 12 weeks, and 6.5% of the Gone customers. | Rules that anyone can read already separate the customers who come back anyway from those who would have to be won back. |
| A year later, **67.8%** of the Slipping away customers had not bought again, against 1.1% of the Frequent customers. | A group says something about the year ahead, not only about the day it was drawn. But it is no fixed box: of the Frequent customers, 47.3% are Frequent again a year later and 44.0% are Regular. |
| A list of the products a customer bought before named something that they bought in the week for **9.0%** of the buyers. A list of the week's best-sellers did so for 4.8%. | Knowing what a customer bought before helps to pick products for them, so this simple list is the one that every later list has to beat. The bar is low: most buyers bought nothing that their list named. |
| A list built with more effort named something that the customer bought in the week for **13.5%** of the buyers of 12 weeks. For the same buyers, the list of the products bought before did so for 10.1%. | Looking at what other customers buy together, and letting a model put the products in order, finds a third more buyers. It was a first look: the 12 weeks were not kept unseen. The next row is the judgement on later weeks. |
| Judged on 12 later weeks on which no list of products had been tried, the list built with more effort named something that the customer bought in the week for **11.8%** of the buyers. The list of the products bought before did so for 8.4%. | The gain holds on new weeks: the effort finds two fifths more buyers than the simple list. Most buyers still bought nothing that their list named, and nobody was shown a list. So this says how well a list guesses, not what showing it would do. |
| In a real test that another shop published, **3.70%** of the customers who got a voucher by chance responded, and 3.33% of those who got none. | A voucher brings extra responses, but few: about 90 of 100 customers who responded with a voucher would have responded without one. A voucher for everybody mostly reaches customers for whom it changes nothing, so the next step looks for the customers for whom it makes the difference. One caution about the two groups of the test goes with these figures, and it is told below. The test is another company's: it proves the method and says nothing about H&M's customers. |
| A yes or no rule for vouchers, learned from that test and judged on customers that its models had not seen, gives a yes to half of the customers. A voucher did 0.42 percentage points for the customers with a yes and 0.35 for those with a no. The gap is **0.07** points, with a range from −0.27 to 0.41 that holds zero. | The test cannot tell the rule from a random choice, which the rules had called the likely outcome: the test is small for this question. A simple order of the customers, by who responds at all, came out ahead of the rule. So the step proves a way of making such a rule and of judging it fairly, not that this rule works. One caution goes with the figures, and it is told below. The test is another company's and says nothing about H&M's customers. |
| Over 12 later weeks, a discount score built from H&M's own purchases gives a yes to **4.5%** of the scored customers. Of them 1.3% bought in their week anyway, against 7.0% of all scored customers. But the second of its two tests held in 8 of 12 weeks, and 10 were asked for. | The score passed one of its two tests and missed the other. A yes says reliably that a customer seldom buys on their own. It does not say reliably that the customer buys at reduced prices. So a yes is a hint for a person to look at a customer, and no finding that a discount is needed. Nobody was offered a discount, so nothing here shows what a discount does. |
| The final list holds **992,532** customers for the first week after the data ends: everybody who bought in the year before. Each has a place in the order of likely buyers, a discount score with a yes or a no, and twelve products. 37,400 of them, 3.8%, have a yes. | The three answers now stand side by side in one table that a person of the marketing team could read. Nothing about its week can be checked, because the data ends the day before. So the list has no verdict of its own: what speaks for it is what the three methods showed on earlier weeks. The discount score on it passed one of its two tests and missed the other, so a yes is a hint for a person to look at a customer, and no finding that a discount is needed. |
| Asked 36 test questions about the results three times each, a small open AI model that runs inside a GitHub job was right **75** times of 108: it wrote a query that gave the known answer, or it declined where no answer may be given. A look-up without a model was right 6 times. | Asking the data in plain words works within limits. Of the answers that the model showed, about one in five was wrong. So code decides whether a query may run at all, and every answer shows the query behind it. |

[![Curve of the share of all spend that comes from the best customers. The best 10% bring 51%, the best 20% bring 70% and the best 50% bring 92%.](reports/business_questions/charts/spend_by_best_customers.png)](docs/findings.md#5-how-much-of-the-sales-comes-from-the-best-customers)

**Past behaviour already says a lot, before any model.** Of the customers who bought in 27 or more
of the last 52 weeks, 51.4% bought in the following week. Of those who bought in only one, 1.8% did.
A model has to beat simple rules of this kind to be worth using.

[![Bar chart of the share of customers who bought in the following week, by the number of weeks with a purchase in the last 52 weeks. It rises from 1.8% for one week to 51.4% for 27 to 52 weeks.](reports/target_and_features/charts/bought_by_weeks_with_purchase.png)](docs/target_and_features.md)

**The best model beats the simple rule, by a small margin.** Thirteen models were compared, from
logistic regression to boosted trees and a neural network, together with three blends of them. The
best one, a neural network with three layers, was then tried once on 12 later weeks that no model
had seen. Over those weeks it found 34.2% of the buyers in its top tenth of the customers. The rule
"bought most often" found 33.0%, and customers picked by chance would give 10%. The model was ahead
in 12 of the 12 weeks, which passes the test that was written down before any model was trained.
It finds 3.7% more buyers than the rule does. A customer gets a score if they bought in the year
before, and only buyers with a score are counted.

[![Two lines over 12 weeks from April to June 2020: the share of each week's buyers that the best model found in its top tenth of the customers, and the share that the simple rule found. The model's line lies above the rule's line in every week.](reports/model_comparison/charts/buyers_found_by_week.png)](docs/model_comparison.md#the-best-model-against-the-simple-rule-on-the-judging-weeks)

**The model holds up in the replay.** The last 12 weeks of the data, from July to September 2020,
had no part in building the model. It scored the customers for each of these weeks from what was
known before the week began, and only then was it counted who bought. Over the 12 weeks the model's
top tenth of the customers held 31.9% of all buyers, and the top tenth of the rule "Bought most
often" held 31.1%. Counted among the buyers with a score, as in the comparison above, that is 35.4%
against 34.5%. The model was ahead in 12 of the 12 weeks, and at least 10 had been asked for in
advance. The lead is small again: 2.6% more buyers than the rule. Of the customers in the model's
top tenth, 24.8% bought in their week, against 7.0% of all customers with a score. And 9.8% of the
buyers had no score, because they were new or back after more than a year. No list made from past
purchases can hold them.

[![Two lines over the 12 weeks from July to September 2020: the share of all buyers of each week that the model found in its top tenth of the customers, and the share that the simple rule found. The model's line lies above the rule's line in every week.](reports/replay/charts/live_buyers_found_by_week.png)](docs/replay.md#the-read-out-next-weeks-buyers-found-in-the-top-tenth)

**The groups tell the customers apart.** After the model, the project asked a plainer question: who
are the customers? Every customer of the customer file was sorted into one of eight groups by rules
that anyone can read, as the retailer would have seen them on 1 Jul 2020: Frequent, Regular,
Occasional, New, Back, Slipping away, Gone and No purchase yet. The rules and a check on them were
written down before any group was counted. The check asks whether the share of customers who buy in
the following 12 weeks falls from group to group, and it does: Frequent 92.9%, Regular 66.7%,
Occasional 31.0%, Slipping away 18.7%, Gone 6.5%. The Frequent customers are 4.2% of all customers
and stand for 27.2% of all that was spent in the year before. And 28.0% of the customers of the file
did not buy in that year. The groups and the purchase model agree on who buys most: 93.5% of the
Frequent customers stand in the model's top tenth for the week from 1 Jul 2020.

[![Bars for the eight customer groups: the share of each group that bought in the 12 weeks from 1 Jul 2020. Among the five groups of the check it falls from 92.9% for the Frequent customers to 6.5% for the Gone customers.](reports/customer_groups/charts/bought_afterwards_by_group.png)](docs/customer_groups.md#what-each-group-did-next-and-the-check)

**The order of the groups lasts a year.** A group is a picture of one morning, so the next step
asked how long the picture lasts. Every customer was sorted twice by the same rules, on 25 Sep 2019
and on 23 Sep 2020, and it was counted how many went from each group to each group. Again the check
was written down first, and both of its parts hold. The share of customers who are Gone a year
later, which means that they did not buy once in the year between, rises from group to group:
Frequent 1.1%, Regular 8.4%, Occasional 39.8%, Slipping away 67.8%. And the share who are Frequent a
year later falls: Frequent 47.3%, Regular 6.7%, Occasional 0.6%. The groups are no fixed boxes,
though. Of the Frequent customers, 44.0% are Regular a year later. Of all customers who bought in
the first of the two years, 36.3% did not buy in the second, and customers who had not bought in the
first year brought 16.1% of the pieces of the second. The data holds one pair of years, and the
second was no ordinary one: nothing was sold through one of the two sales channels from 25 Mar 2020
to 28 Apr 2020, and it sold 11.2% fewer pieces than the first. So a move to a group that buys less
can come from that year and need not be a habit of the customers.

[![A grid with a row for each of the six groups of 25 Sep 2019 and a column for each of the eight groups of 23 Sep 2020. Each cell holds the share of the row's customers who are in the column's group a year later. Of the Frequent customers 47.3% are Frequent again and 44.0% are Regular. Of the Slipping away customers 67.8% are Gone.](reports/customer_moves/charts/where_the_customers_went.png)](docs/customer_moves.md#where-the-customers-of-each-group-went)

**Buy again finds more buyers than the best-sellers.** The second question of the project is what
to show each customer: twelve products for a customer and a week. Before anything clever is built,
the project made the two simplest lists and counted how often a customer bought a product that
stood on their list. One list holds the twelve best-sellers of the week before, the same for
everybody. The other, "Buy again", holds the products that the customer bought in the year before,
the most recent first, and best-sellers fill the places that are left. Both were tried on the
customers who bought in each of 40 weeks, and the check was written down first. Over the 40 weeks
together, 9.0% of the buyers bought at least one product of their "Buy again" list and 4.8% bought
one of the best-seller list, and "Buy again" was ahead in 40 of the 40 weeks. So "Buy again" is the
list that every later list has to beat. The bar is not high: 91.0% of the buyers bought nothing
that their "Buy again" list named, and of all the products that the buyers bought, 3.2% stood on
it. For 11.4% of the buyers the two lists are one and the same, because they had not bought in the
year before and nothing is known of them. A hit says that a list named a product that the customer
bought. It does not say that showing the list would have made them buy it: nobody was shown a list.

[![Two lines over 40 weeks from September 2019 to June 2020: the share of each week's buyers who bought at least one product of their list. The line of the list "Buy again" lies above the line of the best-seller list in every week.](reports/simple_lists/charts/hits_by_week.png)](docs/simple_lists.md#the-check-does-buy-again-find-more-buyers-than-the-best-sellers)

**The ranked list finds more buyers than Buy again.** "Buy again" can only show a customer what
they bought before, or what everybody buys. So the project built a third list with more effort, in
six stages. Products come from three sources: what the customer bought before, what other customers
bought on the same day as those products, and the best-sellers of the week. A LightGBM model, with
settings that were fixed in advance, puts them in order, and the first twelve are the list. It was
tried on the customers who bought in each of 12 weeks that the model had not learned from, next to
the two simple lists, and the check was written down first. Over the 12 weeks together, 13.5% of
the buyers bought at least one product of their ranked list, 10.1% one of their "Buy again" list
and 4.8% one of the best-seller list, and the ranked list was ahead of "Buy again" in 12 of the 12
weeks. That is 33.4% more buyers than the list to beat, "Buy again". Of the products on the ranked
lists, 40.1% came from "Bought together": products that neither simple list could have shown. They
brought 27.1% of the hits. The model leans most on how the customer bought the very product before:
the days since the customer last bought it stand for 43.4% of what the model gained. Three limits
belong to the result. The 12 weeks were not kept unseen, because the two simple lists had been
tried on them, so this was a first look, and the judgement on later weeks follows below. For
12.4% of the buyers all three lists hold the same products, because they had not bought in the
year before and nothing is known of them. And a hit is not an effect: nobody was shown a list.

[![Three lines over 12 weeks from April to June 2020: the share of each week's buyers who bought at least one product of their list. The line of the ranked list lies above the line of the list "Buy again" in every week, and the line of the best-seller list lies below both.](reports/ranked_lists/charts/three_lists_by_week.png)](docs/ranked_lists.md#the-check-does-the-ranked-list-find-more-buyers-than-buy-again)

**The ranked list holds up on the live weeks.** The judgement of the three lists was made on the
last 12 weeks of the data, July to September 2020, on which no list of products had been tried. Its
rules were written down first, and none of the rules of the lists was changed. The model of the
ranked list learned once more, from all 40 weeks before those 12, which the owner of the project
had chosen in advance. Over the 12 weeks together, 11.8% of the buyers bought at least one product
of their ranked list, 8.4% one of their "Buy again" list and 4.4% one of the best-seller list, and
the ranked list was ahead of the list to beat, "Buy again", in 12 of the 12 weeks. It found 39.8%
more buyers than "Buy again", where the first look had shown 33.4% more. It was also ahead in each
of the eight customer groups. Its lead is smallest for the customers of whom the least is known:
those who had not bought in the year before. Six example customers, picked by a fixed draw and
shown under neutral labels, show what a ranked list looks like, with the products by name. None of
the six bought a product of their list in that week, and that is the ordinary case: 88.2% of the
buyers had no hit on their ranked list. Four limits belong to the result. The 12 weeks are one
summer of a year that was no ordinary one. Who bought in them was known before, though no list had
been tried on them. For 9.8% of the buyers all three lists hold the same products. And a hit is
not an effect: nobody was shown a list.

[![Three lines over the 12 weeks from July to September 2020: the share of each week's buyers who bought at least one product of their list. The line of the ranked list lies above the line of the list "Buy again" in every week, and the line of the best-seller list lies below both.](reports/judged_lists/charts/judged_lists_by_week.png)](docs/judged_lists.md#the-check-does-the-ranked-list-still-find-more-buyers-than-buy-again)

**The voucher raised the response.** The third question of the project is who really needs a
discount. No list of purchases can answer it: a customer who bought with a voucher might have bought
without one. It takes a test in which chance decides who gets a voucher, and H&M's data holds none.
So the project reads the published results of one that another shop ran: Lazada, an online shop in
Southeast Asia, published them in 2022 with the research paper DESCN. The project sends nothing to
anybody. The rules of the read-out were written down first, and its check has two steps. Step one
asks whether the two groups of the test are alike in the 83 facts that the files hold about a
customer. By the line that was set in advance they are: no fact differs by more than a tenth of its
spread. Step two asks whether the voucher changed the response. Of the 94,682 customers with a
voucher 3.70% responded, and of the 86,987 customers without one 3.33%. The difference is 0.37
percentage points, and with 95 percent confidence the true difference lies between 0.20 and 0.54
points, so the whole range lies above zero. In customers, that is one extra response for about 270
vouchers, and about 90 of 100 customers who responded with a voucher would have responded without
one, if a voucher keeps nobody from responding. That is the case against a voucher for everybody,
and the reason for the next step: to find the customers for whom the voucher makes the difference.
One caution belongs to the result, and the page marks it as added after the result was known. Three
of the 82 compared facts differ between the two groups by more than chance explains if every row of
the files is a customer of its own, the furthest by 11.01 standard errors. The differences are
small, at most 0.052 of the spread of a fact, so the check stands as it was set. But they leave
three readings that the files cannot tell apart: such a fact was measured after the vouchers went
out, or the two groups are not what chance alone gives, or one customer stands in many rows. In the
second case a part of the 0.37 points is not the work of the voucher, and in the third the range of
the difference is too narrow. The same files hold a second part, in which the shop chose who got a
voucher. There the two groups lie 4.72 percentage points apart, about 13 times as far, and that gap
is not the work of the voucher alone. The test is about another company's customers: it proves the
method and says nothing about H&M's.

[![Two rows on one scale, one for each part of the files of the voucher test. Where chance decided who got a voucher, the customers with and without a voucher lie 0.37 percentage points apart. Where the shop chose, they lie 4.72 points apart.](reports/voucher_test/charts/the_two_parts.png)](docs/voucher_test.md#the-targeted-part-next-to-the-test)

**The test cannot tell the rule from a random choice.** The read-out gave one average over all
customers of the voucher test. The next question is whether a rule can say in advance for which
customers a voucher does more, so that the others need none. The rules of the step were written down
before a model had learned anything. A fixed draw cut the test into four quarters, and each quarter
was scored by models that had learned from the other three, so that no customer is judged by a model
that had seen them. The rule of the step is called "Two models": one model learns who responds among
the customers with a voucher, a second one among those without, and the score of a customer is the
first chance minus the second. The upper half of each quarter gets a yes, "give a discount", and the
lower half a no. The check has two steps. Step one asks whether the answer hangs together with who
got a voucher, which chance alone had decided. The line that was set in advance is not crossed, so
step one holds. A caution goes with it: the share of customers with a yes is 49.22% among the
customers with a voucher and 50.84% among those without, and the two differ by 6.90 standard errors,
which is more than chance gives. So the figures of step two are less sure. Step two asks whether a
voucher did more for the customers with a yes. Among the 90,835 customers with a yes, 4.12%
responded with a voucher and 3.69% without one: a difference of 0.42 percentage points. Among the
90,834 customers with a no it was 3.29% and 2.94%: 0.35 points. The first difference minus the
second is 0.07 percentage points, and with 95 percent confidence the true figure lies between −0.27
and 0.41. That range holds zero, so the test cannot tell the two halves apart. That is not the same
as "the rule does not work": the rules had said before any result that the test is small for this
question, and that this was the likely outcome. The rule saves 50.0% of the vouchers and keeps 95.3%
of the responses. That figure flatters every rule, because 89.6% of the responses come without any
voucher. Of the extra responses that vouchers bring, the rule keeps 54.7%, where customers picked by
chance would keep 50.0% on average. **A simpler order came out ahead of the rule, and the project
says so.** Next to the rule, and deciding nothing, stands the order that a shop without a test would
go by: who responds at all. For that order the figure of the check is 0.36 percentage points, with a
range from 0.02 to 0.70 that lies above zero, and it keeps 75.3% of the extra responses. The verdict
stays the one of "Two models", which was named as the rule of the step before any result: an order
that is picked afterwards because it looks best was chosen on the result. Three orders were looked
at, and the step has no range for the gap between two of them, so nothing here says whether that gap
is more than chance. What the step proves is a method, on another shop's customers: how a yes or no
rule is made from a real test and judged on customers that its models had not seen. It does not
prove that the rule works, and it says nothing about H&M's customers. The project sends nothing to
anybody.

[![Three rows on a scale of percentage points that holds zero, one for each order of the customers: what a voucher did with a yes minus what it did with a no. Each is a dot on a line, which is its range. A dashed line stands at zero, where a voucher does the same with a yes and with a no.](reports/voucher_rule/charts/yes_against_no.png)](docs/voucher_rule.md#step-two-of-the-check-does-a-voucher-do-more-for-the-customers-with-a-yes)

**One idea did not hold up, and the project says so.** The plan was to read each customer's taste
for marked-down products from the prices they paid. The pass rules were written down first, and the
answer was no: two of the four failed. The data cannot separate a sale for everybody from a lower
price that only some buyers got.

**The discount score does not pass its test.** H&M's data never says who was offered a discount, so
it cannot show for whom a discount works. What it can give is a score that a person can read. For
each of the last 12 weeks of the data, every customer with a score of the purchase model got a
discount score from 0 to 100, made of two parts: how unlikely the customer is to buy on their own,
by the order of the purchase model, and how much of what they bought in the year before was bought
at a reduced price. The price labels are the guess of the check that did not hold up, used here as
an exception that the owner of the project allowed. From a score of 50 on the answer is yes, "give a
discount", and below it "no discount needed". Over the 12 weeks, 4.5% of the scored customers have a
yes. The score is no percentage of anything, and the amount of a discount stays a person's decision.
The test had two pass lines, written down before any score was worked out, and each had to hold in
at least 10 of the 12 weeks. The first asks whether fewer of the customers with a yes buy anyway. It
holds in 12 of the 12 weeks: over all weeks, 1.3% of the customers with a yes bought in their week,
against 7.0% of all scored customers. That was to be expected, because a yes needs an unlikely
buyer. The second asks whether the customers with a yes, when they do buy, pay a reduced price for a
larger share of their pieces than the customers with a no. It holds in 8 of the 12 weeks, so the
score misses it. Over all weeks the two shares are 42.6% and 38.5%, but in four of the weeks the
customers with a no were ahead, and few customers with a yes buy at all. So the score passed one of
its two pass lines and missed the other. A yes says reliably that a customer seldom buys on their
own. It does not say reliably that the customer buys at reduced prices when they buy. That makes a
yes a hint for a person of the marketing team to look at a customer, and no finding that a discount
is needed. A simple rule that picks equally many customers by their reduced prices alone does find
customers who go on buying at reduced prices: they paid a reduced price for 72.6% of their pieces.
But 13.9% of them bought in their week, so it picks customers who buy anyway. Of the customers with
a yes in one of the first 8 of the weeks, 70.5% still had a yes four weeks later. The score, the yes
or no and the notes stay as they were built for now, and every place that shows them says that the
score passed one pass line and missed the other. To change the score now would fit it to weeks whose
results are known, so that is for the owner of the project to decide. Three limits belong to the
result. The score is never the chance that a discount works: the project sends nothing to anybody,
nobody was offered a discount, and so nothing here shows what a discount does. "Reduced" is a guess.
And the 12 weeks are one summer of a year that was no ordinary one, and they had been looked at
before.

[![Two lines over the 12 live weeks: the share of the pieces bought in the week that were reduced, for the customers with a yes and for the customers with a no. The pass line "Reduced share later" holds in 8 of the 12 weeks.](reports/discount_score/charts/reduced_share_by_week.png)](docs/discount_score.md#the-test-week-by-week)

**The final list puts the three answers into one table.** It is made for the week from 23 Sep 2020,
the first week after the data ends, and it has one row for each customer who bought at least one
piece in the 52 weeks before: 992,532 customers. A row says where the customer stands in the order
of the purchase model, gives the discount score with its yes or no and a note, and names twelve
products to show. It is the table that a person of the retailer's marketing team would read. **The
list has no test and no verdict.** The data ends on the day before its week, so nothing on the list
can ever be set against what customers did. What speaks for it is what the three methods showed on
the 12 weeks before: the order of the purchase model held up there, the ranked list of products held
up there, judged on buyers only, and the discount score passed one of its two pass lines and missed
the other. For the list, both models learned once more from the newest 40 weeks, with unchanged
settings, so that the list knows the newest purchases and products. The price of that: neither model
of the list was itself judged. 99,260 customers stand in the top tenth of the order. 37,400
customers, 3.8% of the list, have the answer "give a discount", and 89.8% of them are in the group
Slipping away. In the 12 weeks of the test, 4.5% of the scored customers had a yes, and between 3.6%
and 5.5% in a single week. A yes says reliably that a customer seldom buys on their own. It does not
say reliably that the customer buys at reduced prices when they buy. So a yes is a hint for a person
of the marketing team to look at a customer, and no finding that a discount is needed. Nothing in
H&M's data can show that a discount works. The list also says how much is known behind a score.
The level is "low" where the score rests on one to three pieces: 37.7% of the customers with a yes
have that level, against 28.2% of all customers of the list. Every customer has twelve products,
and 50.0% of all products on the lists are best-sellers that the customer had not bought. On the
lists of the weeks that were judged it was 27.8%, and no conclusion is drawn from the difference:
those lists belonged to the buyers of a week, and these belong to everybody who bought in the year
before. The list is about single customers, so it is not public, and this project shows its totals
only. Nothing is sent to anybody: the list is a table for a person to read. And it is no advice for
today: the data ends in September 2020, after a year that was no ordinary one.

[![Two panels of bars with one row for each of the eight customer groups: the share of the group's customers whose answer is yes, on the final list and in the week from 1 Jul 2020 of the test of step 3.3.](reports/final_list/charts/yes_on_the_list_by_group.png)](docs/final_list.md#the-discount-answer)

**Only a test can say what a discount changes, and its design is one page.** H&M's data never says
who was offered a discount, the discount score passed one of its two pass lines and missed the
other, and the voucher test of another shop says nothing about H&M's customers. So the discount part
ends with [the design of the test](docs/retailer_test.md) that a retailer with customers of its own
would have to run. The project runs no test: it has no customers, offers no discount and sends
nothing to anybody. In the design, the list of a week and each yes or no are fixed first. Then
chance alone decides, inside each answer: one in two of the customers with a yes is offered a
discount, and one in ten of those with a no. The others are held back and get no offer, and what is
counted is who buys in the week. Two questions are written down in advance. Does the offer bring in
customers with a yes? And is a discount better spent on a yes than on a no? The second is asked in
proportion, because customers with a no buy 5.7 times as often on their own. The page also works out
how small an effect such a test could find, with the customers of the final list standing in for a
retailer's own. 18,700 customers with a yes would be offered the discount and 18,700 held back. Over
the 12 weeks of the score's test, 1.3% of the customers with a yes bought in their week. With so few
buyers, one week would find a rise of 0.35 points, which is 27% more buyers, in four of five such
tests, and a smaller rise would mostly go unseen. Among the customers with a no it would find 3.5%
more buyers. So the side with a yes is the weak one, and a retailer would need more customers with a
yes or a longer test. It is the lesson of the voucher test again, where 181,669 customers were not
enough to judge a rule. The page names no size of a discount, which stays a person's decision. And
it says that a rise in buyers is no gain by itself: whether an offer pays is counted in a retailer's
own money.

**A small AI model can turn a question into a query, and code decides whether the query may run.**
The [ask-the-data assistant](docs/ask_the_data.md) takes a question about the results of the project
in plain words. A small open model writes one query for it, on a machine that holds no key. Code
reads the query word by word, and only a query that passes is handed on to a second machine, where
no model runs and BigQuery answers. The answer comes with the query behind it and with the cautions
of the tables that it read. The model sees the names and the descriptions of the tables and never a
figure, and no model writes a sentence about an answer. The model was chosen and judged by a test on
72 questions with known answers, and the rules of that test were written down first. Four open
models that run inside a GitHub job, without a graphics card and without a key, answered every
question three times. One half of the questions named the model: Nemotron 3.5 Bolt E4B of NVIDIA.
On the other half, 75 of its 108 answers were right, which is 69.4%. A look-up without a model, the
simple thing to beat, was right 6 times of 108. **The assistant passes its test.** It is no oracle:
15 of its answers were wrong and 18 times it gave no answer, so about one in five of the answers
that it showed was wrong. That is why every answer shows its query. It declined all 18 times that it
had to: a question about a single customer, about the size of a discount or about money gets no
answer. The scores were first worked out on saved copies of the result tables. On 31 Dec 2026
BigQuery had the last word: a job ran every query of the test there as well, and 12 of the 1,080
outcomes changed. Where an outcome differed, BigQuery's counts. The model and the verdict stayed the
same. The figures here are BigQuery's. The questions were written by the builder of the assistant,
and a larger hosted model was not tried.

**A weekly brief is a page of figures, and the same small model may add one paragraph to it.** A
brief tells the marketing team what is known on the first morning of a week and how the week before
turned out. The project plays the last 12 weeks of its data again, and the first week after the data
ends: 13 weeks, one in each real week, with one brief for each. Code writes every figure, table and
caution of a brief from the result tables. The model of the assistant is handed the figures in plain
sentences and writes two or three sentences for the top of the page. Code shows them only if they
pass six checks, and after a second failure the brief appears with its figures only. That brief is
the simple thing to compare with: it is complete and right, and the paragraph adds no figure to it.
In a trial the model wrote for all 13 weeks once. All 13 paragraphs passed the checks at the first
try, also in the 10 weeks on which the words for the model had never been tried. Read by hand
against the figures of their briefs, all 13 say what the figures say. **The trial has no pass line
and no verdict**, and it also showed what the checks cannot see. Once their numbers are taken out,
the 13 paragraphs are 3 different texts, and one of them stands in 11 briefs: the model kept to the
pattern that it was shown. And in 4 of the 13 briefs the paragraph gives the share of reduced pieces
of the buyers with a yes and leaves out the higher share of the buyers with a no. Read alone, such a
paragraph does not show that the second pass line of the discount score did not hold in the week
before. The figures below it do, which is why a brief says that its figures are the brief. The
weekly run that moves the replay was tried once from end to end: it found the result tables in
BigQuery the same as their saved copies, moved the replay to its first week and saved the first
brief. No model learns in it, and nothing is sent to anybody: a brief is a page to read. The code,
[the briefs](briefs/README.md) and [the page of the step](docs/weekly_brief.md) came to the main
branch on 31 Dec 2026, and since then the run is scheduled for every Wednesday.

Read more: [ten business questions](docs/findings.md) ·
[the markdown check](docs/markdown_check.md) ·
[who buys next week](docs/target_and_features.md) ·
[the model comparison](docs/model_comparison.md) ·
[the replay](docs/replay.md) ·
[the customer groups](docs/customer_groups.md) ·
[the moves between the groups](docs/customer_moves.md) ·
[two simple lists of products](docs/simple_lists.md) ·
[a ranked list of products](docs/ranked_lists.md) ·
[the judgement of the three lists](docs/judged_lists.md) ·
[the voucher test](docs/voucher_test.md) ·
[a yes or no rule for vouchers](docs/voucher_rule.md) ·
[the discount score](docs/discount_score.md) ·
[the final list](docs/final_list.md) ·
[the test a retailer should run](docs/retailer_test.md) ·
[every test and its outcome](docs/project_tests.md) ·
[asking the data](docs/ask_the_data.md) ·
[the weekly brief](docs/weekly_brief.md)

## How it works

```mermaid
flowchart LR
    K[Kaggle<br/>H&M files] --> L[Load job<br/>Python]
    L --> R[(raw)]
    subgraph BQ [Google BigQuery]
        R --> S[(staging)] --> M[(marts<br/>clean tables, features)]
        M --> ML[(ml<br/>scores and lists)]
        M --> RP[(reporting<br/>result tables)]
        ML --> RP
    end
    RP --> P[Result pages<br/>and charts]
    RP -.-> A[Power BI dashboard]
    ML -.-> A
    RP --> B[Weekly brief]
    classDef planned stroke-dasharray: 5 5
    class A planned
```

The dashed part is not built in this repository: the dashboard is still to come. GitHub Actions runs
every job: loading, building, modelling, checking, the weekly run and the assistant.

| Layer | Tools |
| --- | --- |
| Warehouse | Google BigQuery |
| Transformation and data checks | dbt, SQL |
| Modelling | LightGBM, XGBoost, scikit-learn, and a neural network written in NumPy |
| Charts | Matplotlib |
| Automation | GitHub Actions |
| Local testing | pytest, DuckDB, Ruff, uv |
| AI | A small open model that runs inside a GitHub job with llama.cpp, without a key |
| Planned | Power BI dashboard on BigQuery |

The purchase model starts from 30 features per customer and week, all worked out in SQL from
purchases before the week it predicts. Thirteen models learned from them, from logistic regression
to boosted trees and a neural network. The one that found the most buyers on later weeks was then
tried against a simple rule, on weeks later still. Last, it scored the final 12 weeks of the data
one by one, and only then was it counted who bought.

The customer groups need no model. SQL sorts every customer into one of eight groups from their
purchases before one day, by four limits that were set in advance, and counts what each group
bought before that day and did after it. For the moves between the groups it sorts every customer
on two days that lie a year apart and counts the customers of every pair of groups.

The two simple lists of products need no model either. SQL makes the twelve best-sellers of each
week and every buyer's list "Buy again" from purchases before the week, and counts the products of
a list that the customer bought in the week.

The ranked list is made by a job in six stages. Three sources gather up to 60 products for a
customer and a week. 22 whole numbers describe each of them, all worked out from purchases before
the week. A filter drops a product that is no longer sold. A LightGBM model gives each product that
is left a score, and the twelve with the highest score are the list. The job writes the lists to
the warehouse and never reads what was bought in the week of a list: SQL counts the hits
afterwards.

For the judgement a second, small job makes the ranked lists of the last 12 weeks. It calls the
first job with other weeks and changes none of its code. SQL makes the two simple lists of those
weeks, counts the hits of all three, and sorts the buyers by their customer group. SQL also picks
the six example customers, by a fixed draw that looks at nothing they bought.

The read-out of the voucher test needs no model. A job fetches the published results, compares
them with their authors' counts and loads them into a dataset of their own, apart from H&M's data.
SQL counts the two groups, works out the range of each share and of their difference, and compares
the groups in each of the 83 facts.

The yes or no rule for vouchers is learned by a small job. A fixed draw cuts the customers of the
voucher test into four quarters, and each quarter is scored by LightGBM models that learned from the
other three, so that no customer is scored by a model that had seen them. A model may read 57 of the
83 facts. It may not read a fact that differs between the two groups of the test by more than chance
gives, because such a fact may have been measured after the vouchers went out. The job writes a
score for every customer and counts nothing itself. SQL turns the scores into a yes for the upper
half and a no for the lower half, and counts for each answer what a voucher did.

The discount score needs no new model. For every customer and week that the purchase model scored,
SQL works out two whole numbers from 0 to 100. The first says how many of the other scored customers
of the week the purchase model puts ahead of this one. The second is the share of the customer's
pieces of the year before that were reduced, pulled towards the average of all customers while
little is known of this one. The score is the first times the second, divided by 100, and the answer
is yes from 50 on. SQL then counts, week by week, what the two pass lines of the test ask for.

The final list brings the three answers together for one week, the first week after the data ends.
It needs no new method. Two small jobs call the code of the purchase model and of the ranked list
with other weeks and change none of it: each model learns once more, from the 40 weeks before, and
then every customer who bought in the year before gets a place in the order of the purchase model
and twelve products. SQL adds the discount score by its unchanged rules and stores one row for each
customer. Nobody can ever read who bought in that week, so the list has no test of its own: what
speaks for it is what the three methods showed on the earlier weeks.

## Data

The project uses real data only.

**[H&M Personalized Fashion Recommendations](https://www.kaggle.com/competitions/h-and-m-personalized-fashion-recommendations/data)**
answers who buys and what to show them.

| Purchases | Customers in the file | Products | Period |
| ---: | ---: | ---: | --- |
| 31,788,324 | 1,371,980 | 105,542 | 20 Sep 2018 to 22 Sep 2020 |

It holds purchases only: no browsing, discounts, returns or stock. Prices are scaled numbers without
a currency, so spend appears as a share or an index, never as money. The
[data card](docs/data_card.md) lists every known gap.

**The discount question needs a second data set,** from a real random test. It is the voucher test
of Lazada, an online shop in Southeast Asia: chance decided which customers got a voucher, and the
results were published in 2022 with the research paper [DESCN](https://arxiv.org/abs/2207.09920).
The project only reads those published results. They come from another company, so they can show
that the method works. They say nothing about H&M's customers. The owner chose this test on 28 Dec
2026, and [its read-out](docs/voucher_test.md) is the first step of the discount question. [A yes or
no rule](docs/voucher_rule.md) that was made from it and judged on it is the second. The test that
was planned first, [MT-LIFT](https://github.com/MTDJDSP/MT-LIFT), cannot be used, because its
authors withdrew public access in November 2026.

**Privacy and licence of the data.** H&M allows non-commercial use and forbids passing the data on.
This repository holds no raw data, no customer ids and no keys. Everything public is a chart, a
score or a table of totals. There is one narrow exception, which the design asked for: six example
customers under neutral labels, each with the twelve products of their list by name. The voucher
test comes with an open licence, and it is handled with the same care: only results built from it
are shown.

## How the results are kept honest

- **Rules before results.** What counts as success is written down and pushed before the full data
  is looked at. [decisions.md](docs/decisions.md) records each rule with its reason.
- **No looking ahead.** A check at every build counts every feature a second time, using only
  purchases from before the predicted week.
- **Judged on later weeks.** Models are compared on weeks they never saw. The last 12 weeks of the
  data were kept back until the model was chosen: no model learned from them, and nobody looked at
  who bought in them. Then they were replayed week by week, and every score was fixed before the
  job read who bought.
- **A simple rule to beat.** Every model is compared with a simple baseline, and a model that does
  not win is reported as such.
- **Checked against the source.** dbt checks prove that the clean purchases are exactly the raw
  purchases. The tests break these rules on purpose to make sure that the checks notice.
- **No typed results.** Code writes the result pages from saved tables, and tests fail if a page and
  its tables disagree.
- **A check that passes is not the last word.** The voucher test passed its check of balance by the
  line that was set in advance. Its page still names three facts in which the two groups differ by
  more than chance explains, says what that can mean, and marks the caution as added after the
  result was known.
- **A missed pass line is reported as missed.** The discount score passed one of the two pass lines
  of its test and missed the other. Its page opens its summary with that verdict, the score was not
  changed afterwards to make it pass, and every place that shows the score says what the test found.
- **A rule that the test cannot tell from chance is reported as that.** The yes or no rule for
  vouchers was named before any result, with its settings. The test cannot tell it from a random
  choice, and a simple order of the customers came out ahead of it. Its page says both, and the
  verdict was not moved afterwards to the order that looked best.
- **Every test in one place, also the ones that failed.** The project put twelve questions to a
  test whose rule was written down before its result. [One page](docs/project_tests.md) sets them
  side by side: eight passed, one passed with a caution and three failed. Code copies each verdict
  from the check of its step, so none is typed by hand, and a test that failed is shown like one
  that passed.
  The number of tests that passed is no score: the tests ask different things, and a pass is the
  pass of a rule, not a proof that something works in a shop. The page held ten tests when it was
  built. The test of the yes or no rule for vouchers and the test of the ask-the-data assistant
  got their rows afterwards. The test cannot tell the rule for vouchers from a random choice. By
  the rule that was set in advance it counts as failed.
- **The AI part was tested like the models.** The model of the ask-the-data assistant was chosen on
  one half of 72 questions with known answers and judged on the other half. The questions, the
  code that scores an answer and the rule of the verdict were fixed before any model saw a
  question, and a look-up without a model was the thing to beat. The logs of the test are public,
  so anybody can score it again. And a model never runs on a machine that holds a key: what it
  writes is checked as text from outside before BigQuery is asked.

## Run it yourself

The tests need no account and no key. With [uv](https://docs.astral.sh/uv/) installed:

```bash
git clone https://github.com/msaiabhinav/Shopper-Recommendation.git
cd Shopper-Recommendation
uv sync
uv run pytest
```

The tests build the whole dbt project in a small local DuckDB database, from made-up rows. Those
rows feed no result. They also write every result page once more from the saved result tables
and compare it with the page in this repository. To write the pages and their charts yourself,
again without an account or a key:

```bash
uv run python -m retail.reports.every_page
```

Afterwards `git diff --stat docs` shows no change, because the pages here are the ones that this
code writes. GitHub runs three more checks on every change:

```bash
uv run ruff check .
uv run ruff format --check .
uv run dbt parse --project-dir dbt --profiles-dir dbt
```

It then builds and checks the tables in BigQuery on a sample of about one customer in ten.

**To rebuild the real results** you need your own Kaggle account, with the competition rules
accepted, and a Google Cloud project with billing switched on. [setup.md](docs/setup.md) explains
both. Then start these jobs by hand from the Actions tab:

1. **Load raw data** brings the files from Kaggle into BigQuery and counts them.
2. **Load the voucher test** fetches the published results of the voucher test, compares them
   with their authors' counts and loads them into a dataset of their own. It needs no key of
   Kaggle.
3. **Build the tables** builds and checks everything on the full data. **Build the discount tables**
   builds only the tables of the voucher test and lets the yes or no rule for vouchers learn.
   **Build the discount score** builds only the tables of the discount score for H&M's customers,
   and **Build the final list** only the final list.
4. **Print the answers** prints the result tables.
5. **Load the table of tests** loads the table with every test of the project and its outcome. It
   reads two small files of this repository, which code writes from the saved result tables.

Two more jobs are no part of a rebuild. **Ask the data** is started by hand with a question: a small
AI model writes a query, code checks it, BigQuery answers, and the answer appears on the page of
that run with the query behind it. **Weekly run** is scheduled for every Wednesday: it moves the
replay one week on and saves the brief of that week in [`briefs/`](briefs). Three jobs each had one
run and are not started again: **Test the models**, **Try the weekly brief** and **Let BigQuery have
the last word**.

[result_tables.md](docs/result_tables.md#from-bigquery-to-the-pages) shows how those tables become
pages and charts.

## Repository layout

| Folder | What it holds |
| --- | --- |
| [`dbt/`](dbt) | SQL models, data checks, and two small files that are loaded as they are |
| [`src/retail/`](src/retail) | Python jobs: loading, modelling, result pages and charts, the assistant and the weekly brief |
| [`tests/`](tests) | Automatic tests |
| [`reports/`](reports) | Saved result tables and charts |
| [`docs/`](docs) | Design, decisions, data card, results and walkthroughs |
| [`.github/workflows/`](.github/workflows) | The jobs that GitHub runs |
| [`briefs/`](briefs) | The weekly briefs, which code writes: one page for each week of the replay, and the 13 briefs of the trial |
| [`app/`](app) | Empty for now: the dashboard is built outside this repository |
| [`.claude/skills/`](.claude/skills) | Two third-party guides for building recommenders, with their licences |

## Roadmap

| Stage | What it delivers | Status |
| --- | --- | --- |
| 0. Setup | Accounts, raw data in BigQuery, frozen design | Done |
| 1. First findings | Clean tables, ten business questions, markdown check | Done |
| 2. Who is likely to buy | Features, model comparison, week-by-week replay | Done |
| 2B. Who the customers are | Customer groups by plain rules, a profile of each group, how customers move between the groups | Done: the groups, their profiles and the moves. Groups found by a model are an optional extra that can still be added |
| 3. Who needs a discount | Test read-out, a yes or no targeting rule and the design of a test | Done on 30 Dec 2026. Done: the read-out of a real voucher test that another shop published. The voucher raised the response by 0.37 percentage points, with one caution about how alike the two groups of the test are. Done as well: a discount score for each of H&M's own customers, with a yes or a no, from their own purchases. Its rules and its test were written down before any result. It passed one of its two pass lines and missed the other, and [its page](docs/discount_score.md) says so. Done as well: a yes or no rule for vouchers, made from the voucher test and judged on its customers. The test cannot tell the rule from a random choice, a simple order of the customers came out ahead of it, and [its page](docs/voucher_rule.md) says so. Done as well: [the design of the test](docs/retailer_test.md) that a retailer would have to run, on one page. The project itself runs no test and sends nothing to anybody |
| 4. What to show | Twelve products for each customer | Done: two simple lists set the bar, a ranked list built with more effort found more buyers than both, and it held up when all three were judged on 12 later weeks, with six example customers |
| 5. Final list and dashboard | A final list with one row for each customer, a dashboard in Power BI on BigQuery, and a customer look-up | In progress. Done: the final list for the first week after the data ends, with 992,532 customers. Its rules were written down before it was built. It has no test of its own, because the data ends the day before its week, and [its page](docs/final_list.md) says so. Done as well: one table with every test of the project and its outcome, which the dashboard still lacked, and [a page](docs/project_tests.md) that sets the tests side by side, twelve by now. Next: the dashboard in Power BI. It is built outside this repository, and the owner set it aside on 30 Dec 2026: [the walkthrough of the stage](docs/walkthroughs/stage_5.md) says where it stands |
| 6. Automation and AI | Weekly job, weekly brief, ask-the-data assistant | Done. Built on 30 Dec 2026 on a side branch, and on the main branch since 31 Dec 2026. The ask-the-data assistant and the test of its model: a small open model writes a query, code checks it, and BigQuery answers. The assistant passed its test on questions with known answers, and [its page](docs/ask_the_data.md) says what it got wrong. BigQuery had the last word on the scores on 31 Dec 2026: 12 of the 1,080 outcomes changed, and the model and the verdict stayed. The weekly brief and the weekly job: their rules were written down first ([decisions](docs/decisions.md), "Step 6.2" and "Step 6.1"): code writes every figure of a brief, the model writes one opening paragraph, and a paragraph that fails the checks is left out. In a trial the model wrote for all 13 weeks of the replay, and all 13 paragraphs passed the checks at the first try. The trial has no pass line and no verdict. The weekly job was tried once from end to end and saved its first brief, and it is scheduled for every Wednesday since 31 Dec 2026. No model learns in it, and a brief is a page to read: nothing is sent to anybody. [The walkthrough of the stage](docs/walkthroughs/stage_6.md) tells it in plain words |
| 7. Case study | The full story with final results | Done on 30 Dec 2026: [the case in short](#the-case-in-short) at the top of this page, with a test that compares it with the saved results, and [a walkthrough](docs/walkthroughs/stage_7.md) that looks back at the whole project and says what is still open. The material for presenting the project is kept outside this repository |

## Documentation

| Topic | Pages |
| --- | --- |
| Results | [Ten business questions](docs/findings.md) · [Markdown check](docs/markdown_check.md) · [Target and features](docs/target_and_features.md) · [Model comparison](docs/model_comparison.md) · [Replay](docs/replay.md) · [Customer groups](docs/customer_groups.md) · [Moves between the groups](docs/customer_moves.md) · [Two simple lists of products](docs/simple_lists.md) · [A ranked list of products](docs/ranked_lists.md) · [The judgement of the three lists](docs/judged_lists.md) · [The voucher test](docs/voucher_test.md) · [A yes or no rule for vouchers](docs/voucher_rule.md) · [The discount score](docs/discount_score.md) · [The final list](docs/final_list.md) · [The test a retailer should run](docs/retailer_test.md) · [Every test and its outcome](docs/project_tests.md) · [Asking the data](docs/ask_the_data.md) · [The weekly brief](docs/weekly_brief.md) |
| Design | [Design and build steps](docs/design.md) · [Decisions and reasons](docs/decisions.md) · [Ideas for later](docs/improvements.md) |
| Data | [Data card](docs/data_card.md) · [Raw data](docs/raw_data.md) · [Clean tables](docs/clean_tables.md) · [Table diagram (ERD)](docs/erd.md) · [Result tables](docs/result_tables.md) |
| Guides | [Setup](docs/setup.md) · [Walkthrough of stage 0](docs/walkthroughs/stage_0.md) · [Walkthrough of stage 1](docs/walkthroughs/stage_1.md) · [Walkthrough of stage 2](docs/walkthroughs/stage_2.md) · [Walkthrough of stage 2B](docs/walkthroughs/stage_2b.md) · [Walkthrough of stage 3](docs/walkthroughs/stage_3.md) · [Walkthrough of stage 4](docs/walkthroughs/stage_4.md) · [Walkthrough of stage 5](docs/walkthroughs/stage_5.md) · [Walkthrough of stage 6](docs/walkthroughs/stage_6.md) · [Walkthrough of stage 7](docs/walkthroughs/stage_7.md) |

## Sources

- H&M Hennes & Mauritz GBC AB, "H&M Personalized Fashion Recommendations", a competition on
  Kaggle. The data is used under the competition's rules.
- Zhong, Xiao, Ren, Liang, Yao, Yang and Cen, "DESCN: Deep Entire Space Cross Networks for
  Individual Treatment Effect Estimation", KDD 2022,
  [arxiv.org/abs/2207.09920](https://arxiv.org/abs/2207.09920). The paper behind the voucher test.
