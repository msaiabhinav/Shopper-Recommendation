# The discount score: who gets a yes, and does the score pass its test?

<!-- This page is written by src/retail/reports/score_page.py from the saved
     result tables. Change that file and run it again. Do not change this page by hand. -->

The third question of the project is who really needs a discount. [Step 3.1](voucher_test.md) read
out a real test of another shop, which was published together with the research paper [DESCN (Zhong
and others, KDD 2022)](https://arxiv.org/abs/2207.09920). That test is about the customers of that
shop, and it says nothing about a single customer of H&M. This page is the first half of step 3.3.
It gives each of H&M's own customers a yes or a no, "give a discount" or "no discount needed", from
H&M's own data, with a score from 0 to 100 next to it. And it tests that score on the last 12 weeks
of the data, from 1 Jul 2020 to 22 Sep 2020, by two pass lines that were written down before any
result.

The score takes the place of a step that the design had planned and that could not be built: a yes
or a no from how often a customer bought at a reduced price. The owner of the project asked for the
score on 28 Dec 2026 and approved its design. How large a discount is, is never worked out here: a
person decides that.

This is a personal project on the data that H&M published for a competition on Kaggle. H&M has no
part in it. The project sends nothing to anybody: no customer was offered a discount, and every
figure of this page is read from past purchases.

## In short

- **The discount score does not pass its test.** The second pass line, "Reduced share later", does
  not hold in enough weeks. The first one does. "Bought anyway": in 12 of the 12 weeks a smaller
  share of the customers with a yes bought in the week than of all scored customers, and at least 10
  were asked for. Over all weeks together, 1.3% of the customers with a yes bought in their week,
  and 7.0% of all scored customers. "Reduced share later": in 8 of the 12 weeks the customers with a
  yes who bought paid a reduced price for a larger share of their pieces than the customers with a
  no who bought, and at least 10 were asked for. Over all weeks together, 42.6% of the pieces that
  customers with a yes bought in their week were reduced, and 38.5% of the pieces of the customers
  with a no.
- **The first pass line was foreseeable, and the rules said so before the result.** A yes needs a
  score of 50, so a customer with a yes stands in the lower half of the order of the purchase model,
  and [step 2.3](replay.md) had shown that this order holds on these very weeks. So the first line
  makes sure that the score was put together as designed, and the second line is the one that could
  go either way. The first line holds, and that is no new finding.
- **4.5% of the scored customers have a yes.** Over the 12 live weeks a score was given 11,832,242
  times, where a customer who has a score in three weeks counts three times. 529,250 of those scores
  are 50 or more. In a single week between 35,562 and 54,241 customers have a yes.
- **Next to a simple rule.** The rule "part 2 alone" needs no model: in each week it picks as many
  customers as the score gives a yes, by their part 2 only. Fewer of the customers that the score
  picks bought in their week: 1.3%, against 13.9% of the customers of the simple rule. By the first
  measure the score is ahead: it picks fewer customers who buy anyway. When they bought, the
  customers of the simple rule paid a reduced price for a larger share of their pieces: 72.6%,
  against 42.6% for the customers of the score. By the second measure the simple rule is ahead, as a
  rule that picks by reduced prices alone can be expected to be.
- **How steady the answer is.** Of the customers with a yes in one of the first 8 live weeks, 70.5%
  still had a yes 4 weeks later. 14.9% had a no then, and 14.7% had no score any more, because they
  had not bought in the 52 weeks before the later week.
- **The score is not the chance that a discount works.** H&M's data holds purchases only and never
  says who was offered a discount, so nothing in it can show what a discount changes. The score
  sorts customers by two things that are known. And "reduced" is a guess: the [markdown
  check](markdown_check.md) of step 1.3 asked whether a reduced price can be read from the prices,
  and its answer was "no". The owner of the project allowed the label for this score as an
  exception.

## The rules were written first

How the score is put together, what its test asks and what counts as passing was written down before
a discount score was worked out for any customer of the real data: on [the decisions
page](decisions.md#during-stage-3), under "Step 3.3, first half", and in the code of [this
commit](https://github.com/msaiabhinav/Shopper-Recommendation/commit/bf9b1d3002d96a3e0534cdd1dd49b9fd2be365aa).
After that commit the tables were first built on a tenth of the customers, in [these
checks](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52402627360). Their log
shows counts only, and nobody looked at the tables of that trial. Then the tables were built once
from the full data, in [this
run](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52405535478). No rule,
limit, note or pass line was changed because of a result.

**The first pass line was foreseeable, and the rules said so before the result.** A yes needs a
score of 50, so a customer with a yes stands in the lower half of the order of the purchase model,
and [step 2.3](replay.md) had shown that this order holds on these very weeks. So the first line
makes sure that the score was put together as designed, and the second line is the one that could go
either way.

The code that writes this page was pushed before any result was printed as well, in [this
commit](https://github.com/msaiabhinav/Shopper-Recommendation/commit/3580736e797d068d9ddeab5be92236c98c6b63f9).
It has a sentence for every outcome, and tests write the page from made-up tables for each of them.
This paragraph was added afterwards, because a commit cannot name itself. Whatever else was changed
on this page after the result was known is listed on [the decisions page](decisions.md), under "What
happened when the discount score was built".

## How the score is put together

On the first morning of a week, H&M's data knows two things about a customer that bear on a
discount. The score is built from them, and from nothing else.

- **Part 1: how unlikely the customer is to buy in the week on their own.** A discount for a
  customer who buys anyway is money given away. Part 1 comes from the order of the purchase model of
  stage 2.
- **Part 2: how much of what the customer bought was bought at a reduced price.** A customer who has
  always paid the regular price shows no sign that a lower price moves them.

Each part is a whole number from 0 to 100. The score is part 1 times part 2, divided by 100, so it
is high only if both parts are high. The answer is yes, "give a discount", from a score of 50 on,
and no, "no discount needed", below it. Two parts of 71 each are just enough for a yes, and so is a
part 1 of 100 with a part 2 of 50. No customer with a part 1 below 50 can have a yes, whatever they
paid. The answer is never a percentage and never an amount: how large a discount is stays the
decision of a person.

|  | The rule |
| --- | --- |
| **Who gets a score** | Every customer who has a score of the purchase model for the week: a customer who bought in the 52 weeks before it. The scores of the model are those that the replay of step 2.3 wrote for the 12 live weeks, 1 Jul to 22 Sep 2020. No model is trained in this step. |
| **Part 1, unlikely to buy on their own** | A whole number from 0 to 100. The scored customers of the week stand in the order of the purchase model, the most likely buyer first. Part 1 is 100 times the number of customers who stand above this one, divided by the number of all other scored customers of the week, rounded down. The most likely buyer has 0. Customers with the same score of the model have the same part 1. |
| **The regular price, and what reduced means** | The regular price of a product for a week is found from the pieces of the product that were sold before the first day of the week, in the way that step 1.3 calls "top tenth": the highest price that at least 10 percent of those pieces reached. A piece is reduced if its price is 95 percent of that regular price or less, compared as a whole percentage, as in step 1.3. A product has no regular price for the week in which it is first sold. |
| **Part 2, buys at reduced prices** | A whole number from 0 to 100, from the pieces that the customer bought in the 52 weeks before the week: 100 times (reduced pieces + 10 times the average share), divided by (pieces + 10), rounded down. The average share is the reduced pieces of all scored customers of the week, divided by all their pieces. The 10 pulls a customer with few pieces towards the average: one reduced piece out of one says little. |
| **The score and the answer** | The discount score is part 1 times part 2, divided by 100 and rounded down: a whole number from 0 to 100. The answer is yes, "give a discount", from a score of 50 on, and no, "no discount needed", below it. It is never a percentage and never an amount. |
| **The notes** | Every scored customer gets one of four notes for the marketing team, by the first rule that fits: the answer is yes, or the answer is no and part 2 is 50 or more, or both parts are below 50, or part 2 is below 50 and part 1 is 50 or more. |
| **The weeks of the test** | The 12 live weeks, 1 Jul to 22 Sep 2020. Every scored customer gets their answer for a week from what was known before its first day. Only then is it read what happened in the week. |
| **What happened in a week** | Who bought in the week, and what the buyers paid: the pieces of products that had a regular price on the first day of the week, and how many of them were reduced by that same regular price. A piece of a product that is first sold in the week is left out. |
| **The first pass line, bought anyway** | A discount for a customer who buys anyway is given away. In a week the line holds if a smaller share of the yes customers bought in the week than of all scored customers. It has to hold in at least 10 of the 12 weeks. |
| **The second pass line, reduced share later** | When they buy, do the yes customers buy more at reduced prices? In a week the line holds if the yes customers bought a larger share of their pieces at a reduced price than the scored customers whose answer is no. It has to hold in at least 10 of the 12 weeks. |
| **Against a simple rule** | Shown without a pass line. "Part 2 alone" needs no model: in each week it takes as many customers as the score gives a yes, those with the highest part 2. Between customers with the same part 2, the one who bought more pieces in the 52 weeks comes first, and then the one with the lower customer number. Both measures of the test are shown for these customers as well. |
| **Steady** | Shown without a pass line. Of the yes customers of a week, how many are still a yes 4 weeks later, how many have a no then, and how many have no score any more. It is counted for the weeks whose later week is a live week as well. |

**The notes.** Next to the answer, every scored customer gets one of four notes for the marketing
team. "Their 12 products" are the [ranked list](judged_lists.md) of stage 4. A note is a hint in
words. No note is tested: the data holds nobody who was shown a combo or something new, so nothing
in it can say what either would do.

|  | The note | Who gets it |
| --- | --- | --- |
| 1 | Give the discount together with their 12 products. | The answer is yes. |
| 2 | Show their 12 products as a combo. Idea to test: a combo price. | The answer is no, and part 2 is 50 or more: the customer bought much at reduced prices, and is too likely to buy for a yes. |
| 3 | Show their 12 products. | The answer is no, and both parts are below 50: the customer is among the likelier buyers, and bought little at reduced prices. |
| 4 | Show something new. Price may not be the reason. | The answer is no, part 2 is below 50 and part 1 is 50 or more: the customer is among the less likely buyers, and bought little at reduced prices. |

## The test, week by week

The score was tested on the last 12 weeks of the data, from 1 Jul 2020 to 22 Sep 2020, one after the
other. For each week every scored customer got their two parts, their score and their answer from
what was known before the first day of the week. Only then was it read what happened in the week:
who bought, and what the buyers paid.

**The first pass line: bought anyway.** A discount for a customer who buys anyway is given away. In
a week the line holds if a smaller share of the yes customers bought in the week than of all scored
customers. It has to hold in at least 10 of the 12 weeks.

![Two lines over the 12 live weeks: the share of all scored customers who bought in the week, and the share of the customers with a yes who bought in the week. The pass line "Bought anyway" holds in 12 of the 12 weeks.](../reports/discount_score/charts/bought_by_week.png)

| Week from | Scored customers | With a yes | Share with a yes | Of all scored customers: bought in the week | Of the customers with a yes: bought in the week | "Bought anyway" |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 Jul 2020 | 987,952 | 53,928 | 5.5% | 7.8% | 1.5% | holds |
| 8 Jul 2020 | 987,146 | 54,241 | 5.5% | 7.0% | 1.3% | holds |
| 15 Jul 2020 | 985,974 | 53,444 | 5.4% | 7.1% | 1.3% | holds |
| 22 Jul 2020 | 984,078 | 52,413 | 5.3% | 7.4% | 1.4% | holds |
| 29 Jul 2020 | 982,160 | 44,095 | 4.5% | 7.6% | 1.5% | holds |
| 5 Aug 2020 | 983,441 | 43,442 | 4.4% | 6.8% | 1.4% | holds |
| 12 Aug 2020 | 984,537 | 42,066 | 4.3% | 6.6% | 1.1% | holds |
| 19 Aug 2020 | 984,293 | 41,450 | 4.2% | 6.6% | 1.0% | holds |
| 26 Aug 2020 | 985,226 | 36,538 | 3.7% | 7.3% | 1.3% | holds |
| 2 Sep 2020 | 987,669 | 35,562 | 3.6% | 6.9% | 1.1% | holds |
| 9 Sep 2020 | 989,183 | 35,701 | 3.6% | 6.5% | 1.1% | holds |
| 16 Sep 2020 | 990,583 | 36,370 | 3.7% | 6.2% | 1.0% | holds |
| **All 12 weeks** | 11,832,242 | 529,250 | 4.5% | 7.0% | 1.3% |  |

"Holds" means that a smaller share of the customers with a yes bought in the week than of all scored
customers. The two shares are compared as fractions of whole numbers, so no rounding decides a week.
The row of all weeks counts a customer once for each week in which they have a score.

**The second pass line: reduced share later.** When they buy, do the yes customers buy more at
reduced prices? In a week the line holds if the yes customers bought a larger share of their pieces
at a reduced price than the scored customers whose answer is no. It has to hold in at least 10 of
the 12 weeks. Who bought in the week, and what the buyers paid: the pieces of products that had a
regular price on the first day of the week, and how many of them were reduced by that same regular
price. A piece of a product that is first sold in the week is left out.

![Two lines over the 12 live weeks: the share of the pieces bought in the week that were reduced, for the customers with a yes and for the customers with a no. The pass line "Reduced share later" holds in 8 of the 12 weeks.](../reports/discount_score/charts/reduced_share_by_week.png)

| Week from | Customers with a yes who bought | Their pieces | Of them reduced | Customers with a no who bought | Their pieces | Of them reduced | "Reduced share later" |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 Jul 2020 | 786 | 3,689 | 53.3% | 76,676 | 294,770 | 49.0% | holds |
| 8 Jul 2020 | 701 | 3,257 | 48.2% | 68,315 | 250,723 | 48.9% | does not hold |
| 15 Jul 2020 | 718 | 3,100 | 47.4% | 69,507 | 252,950 | 47.3% | holds |
| 22 Jul 2020 | 725 | 3,088 | 42.9% | 72,259 | 261,892 | 42.8% | holds |
| 29 Jul 2020 | 652 | 3,192 | 53.2% | 74,133 | 278,466 | 48.3% | holds |
| 5 Aug 2020 | 590 | 2,709 | 42.5% | 66,750 | 251,876 | 44.2% | does not hold |
| 12 Aug 2020 | 482 | 2,141 | 45.5% | 64,239 | 232,949 | 47.3% | does not hold |
| 19 Aug 2020 | 423 | 1,715 | 37.5% | 64,706 | 221,075 | 31.8% | holds |
| 26 Aug 2020 | 488 | 1,959 | 28.4% | 71,556 | 247,023 | 25.9% | holds |
| 2 Sep 2020 | 402 | 1,728 | 35.6% | 67,543 | 223,460 | 25.2% | holds |
| 9 Sep 2020 | 404 | 1,705 | 28.7% | 64,143 | 215,471 | 21.7% | holds |
| 16 Sep 2020 | 359 | 1,456 | 15.3% | 60,937 | 204,750 | 19.1% | does not hold |
| **All 12 weeks** | 6,730 | 29,739 | 42.6% | 820,764 | 2,935,405 | 38.5% |  |

Only customers who bought in a week show what they paid. Over the 12 weeks that was 6,730 times a
customer with a yes, with 29,739 pieces that could be compared, and 820,764 times a customer with a
no, with 2,935,405 pieces. A yes needs a customer who is unlikely to buy, so the second line rests
on the smaller of the two groups.

**The discount score does not pass its test.** The second pass line, "Reduced share later", does not
hold in enough weeks. The first one does. "Bought anyway": in 12 of the 12 weeks a smaller share of
the customers with a yes bought in the week than of all scored customers, and at least 10 were asked
for. Over all weeks together, 1.3% of the customers with a yes bought in their week, and 7.0% of all
scored customers. "Reduced share later": in 8 of the 12 weeks the customers with a yes who bought
paid a reduced price for a larger share of their pieces than the customers with a no who bought, and
at least 10 were asked for. Over all weeks together, 42.6% of the pieces that customers with a yes
bought in their week were reduced, and 38.5% of the pieces of the customers with a no.

The numbers: [discount_score_lines.csv](../reports/discount_score/discount_score_lines.csv),
[discount_score_weekly.csv](../reports/discount_score/discount_score_weekly.csv) and
[discount_score.csv](../reports/discount_score/discount_score.csv). The SQL:
[discount_score_lines.sql](../dbt/models/reporting/discount_score_lines.sql),
[discount_score_weekly.sql](../dbt/models/reporting/discount_score_weekly.sql) and
[discount_score.sql](../dbt/models/reporting/discount_score.sql).

## Next to a simple rule: part 2 alone

Every model and every score of this project is set against something simple. Shown without a pass
line. "Part 2 alone" needs no model: in each week it takes as many customers as the score gives a
yes, those with the highest part 2. Between customers with the same part 2, the one who bought more
pieces in the 52 weeks comes first, and then the one with the lower customer number. Both measures
of the test are shown for these customers as well.

The simple rule has no pass line, because the two do not aim at the same thing. It picks by reduced
prices alone, so it can be expected to be ahead in what its customers pay. It knows nothing of who
is likely to buy, so it can be expected to pick more customers who buy in their week anyway. The
tables say what happened:

Fewer of the customers that the score picks bought in their week: 1.3%, against 13.9% of the
customers of the simple rule. By the first measure the score is ahead: it picks fewer customers who
buy anyway. When they bought, the customers of the simple rule paid a reduced price for a larger
share of their pieces: 72.6%, against 42.6% for the customers of the score. By the second measure
the simple rule is ahead, as a rule that picks by reduced prices alone can be expected to be.

![Two panels of bars for four groups of customers over all live weeks: all scored customers, those with a yes by the score, those with a no by the score, and those that the simple rule would pick. The left panel shows the share who bought in their week, the right panel the share of their pieces that were reduced.](../reports/discount_score/charts/score_and_simple_rule.png)

|  | Customer-weeks | Of them with a purchase in the week | Share | Pieces bought in the week | Of them reduced |
| --- | ---: | ---: | ---: | ---: | ---: |
| All scored customers | 11,832,242 | 827,494 | 7.0% | 2,965,144 | 38.6% |
| Yes by the score | 529,250 | 6,730 | 1.3% | 29,739 | 42.6% |
| No by the score | 11,302,992 | 820,764 | 7.3% | 2,935,405 | 38.5% |
| Yes by part 2 alone | 529,250 | 73,480 | 13.9% | 317,331 | 72.6% |

A "customer-week" is one customer with a score in one week. The pieces are those of products that
had a regular price on the first day of the week.

Week by week: in 12 of the 12 weeks, fewer customers of the score bought in the week than customers
of the simple rule. In 0 of the 12 weeks, the buyers among the customers of the score paid a reduced
price for a larger share of their pieces than the buyers among the customers of the simple rule.

| Week from | Customers picked by each | The score: bought in the week | Part 2 alone: bought in the week | The score: pieces reduced | Part 2 alone: pieces reduced |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 Jul 2020 | 53,928 | 1.5% | 15.8% | 53.3% | 78.0% |
| 8 Jul 2020 | 54,241 | 1.3% | 14.1% | 48.2% | 78.4% |
| 15 Jul 2020 | 53,444 | 1.3% | 13.9% | 47.4% | 75.7% |
| 22 Jul 2020 | 52,413 | 1.4% | 13.9% | 42.9% | 74.2% |
| 29 Jul 2020 | 44,095 | 1.5% | 16.4% | 53.2% | 79.8% |
| 5 Aug 2020 | 43,442 | 1.4% | 14.6% | 42.5% | 76.1% |
| 12 Aug 2020 | 42,066 | 1.1% | 14.7% | 45.5% | 79.3% |
| 19 Aug 2020 | 41,450 | 1.0% | 12.8% | 37.5% | 69.5% |
| 26 Aug 2020 | 36,538 | 1.3% | 13.6% | 28.4% | 61.3% |
| 2 Sep 2020 | 35,562 | 1.1% | 12.7% | 35.6% | 60.3% |
| 9 Sep 2020 | 35,701 | 1.1% | 11.8% | 28.7% | 53.5% |
| 16 Sep 2020 | 36,370 | 1.0% | 10.5% | 15.3% | 49.6% |

The numbers: [discount_score.csv](../reports/discount_score/discount_score.csv) and
[discount_score_weekly.csv](../reports/discount_score/discount_score_weekly.csv). The SQL:
[discount_score.sql](../dbt/models/reporting/discount_score.sql) and
[discount_score_weekly.sql](../dbt/models/reporting/discount_score_weekly.sql).

## How steady the answer is

A marketing team cannot work with an answer that changes from week to week. Shown without a pass
line. Of the yes customers of a week, how many are still a yes 4 weeks later, how many have a no
then, and how many have no score any more. It is counted for the weeks whose later week is a live
week as well. That leaves the first 8 of the 12 live weeks. Nobody can say in advance how steady is
steady enough, so this read-out has no pass line.

Of the customers with a yes in one of the first 8 live weeks, 70.5% still had a yes 4 weeks later.
14.9% had a no then, and 14.7% had no score any more, because they had not bought in the 52 weeks
before the later week.

| Week from | Looked up again in the week from | Customers with a yes | Still a yes | Share | A no then | No score then |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 1 Jul 2020 | 29 Jul 2020 | 53,928 | 36,299 | 67.3% | 8,136 | 9,493 |
| 8 Jul 2020 | 5 Aug 2020 | 54,241 | 36,706 | 67.7% | 7,967 | 9,568 |
| 15 Jul 2020 | 12 Aug 2020 | 53,444 | 36,305 | 67.9% | 8,011 | 9,128 |
| 22 Jul 2020 | 19 Aug 2020 | 52,413 | 36,144 | 69.0% | 7,731 | 8,538 |
| 29 Jul 2020 | 26 Aug 2020 | 44,095 | 32,237 | 73.1% | 5,701 | 6,157 |
| 5 Aug 2020 | 2 Sep 2020 | 43,442 | 31,157 | 71.7% | 6,834 | 5,451 |
| 12 Aug 2020 | 9 Sep 2020 | 42,066 | 30,926 | 73.5% | 6,565 | 4,575 |
| 19 Aug 2020 | 16 Sep 2020 | 41,450 | 31,594 | 76.2% | 6,252 | 3,604 |

An answer changes if one of the two parts moves far enough. Part 1 falls when the customer bought in
the meantime, because the model then sees a likelier buyer. Part 2 moves because the 52 weeks before
the later week hold other purchases.

The numbers: [discount_score_weekly.csv](../reports/discount_score/discount_score_weekly.csv). The
SQL: [discount_score_weekly.sql](../dbt/models/reporting/discount_score_weekly.sql).

## The score in bands of ten points

The table and the chart show the scores of all 12 live weeks in bands of 10 points. The last band
also holds a score of exactly 100. A customer with a score in several weeks counts once for each
week.

Most scores lie in the band "0 to 9": 26.1% of all. A score is low if either part is low: the
customer is likely to buy anyway, or has hardly bought at a reduced price, or both.

The share that bought in their week is highest in the band "0 to 9", 16.0%, and lowest in the band
"70 to 79", 0.8%, among the figures that are shown. That is what the way the score is built leads
one to expect: a high score needs a high part 1, and part 1 is high for the customers whom the model
expects to stay away.

![Two panels of bars for the bands of the discount score, from 0 to 9 up to 90 to 100. The left panel shows what share of all scored customers falls into each band, the right panel what share of the customers of a band bought in their week. The bands from 50 on, whose answer is yes, are blue.](../reports/discount_score/charts/score_bands.png)

| Score | Answer | Customer-weeks | Share of all | Of them with a purchase in the week | Share |
| --- | --- | ---: | ---: | ---: | ---: |
| 0 to 9 | no | 3,088,575 | 26.1% | 493,751 | 16.0% |
| 10 to 19 | no | 2,771,685 | 23.4% | 180,029 | 6.5% |
| 20 to 29 | no | 2,379,911 | 20.1% | 86,841 | 3.6% |
| 30 to 39 | no | 1,913,870 | 16.2% | 42,734 | 2.2% |
| 40 to 49 | no | 1,148,951 | 9.7% | 17,409 | 1.5% |
| 50 to 59 | yes | 450,230 | 3.8% | 5,869 | 1.3% |
| 60 to 69 | yes | 66,381 | 0.6% | 762 | 1.1% |
| 70 to 79 | yes | 11,273 | 0.1% | 93 | 0.8% |
| 80 to 89 | yes | 1,291 | 0.0% | not shown | not shown |
| 90 to 100 | yes | 75 | 0.0% | not shown | not shown |

A figure that is "not shown" rests on a count of 1 to 9 customers. No page of this project shows a
count that small, and a figure that is worked out from it is left out with it.

The numbers: [discount_score_by_band.csv](../reports/discount_score/discount_score_by_band.csv). The
SQL: [discount_score_by_band.sql](../dbt/models/reporting/discount_score_by_band.sql).

## The answers by customer group

[Step 2B.1](customer_groups.md) gave every customer one of eight groups on 1 Jul 2020, from their
purchases before that day. That day is the first day of the first live week, so the groups fit the
answers of that week and of no later one. The table and the chart show the answers for the week from
1 Jul 2020 only.

Gone and No purchase yet have no scored customer. That follows from the rules and is no finding: a
customer gets a score only if they bought in the 52 weeks before the week, and the customers of
these groups did not.

The share of scored customers with a yes is highest in the group "Slipping away", 18.5%, and lowest
in the group "Frequent", 0.0%, among the figures that are shown. A group that buys often is a group
of likely buyers, so its part 1 is low and few of its customers can have a yes.

![One bar for each of the eight customer groups of step 2B.1: the share of the group's scored customers whose answer is yes, for the week from 1 Jul 2020.](../reports/discount_score/charts/yes_by_group.png)

| Customer group | Scored customers | With a yes | Share of the group's scored customers | Share of all customers with a yes |
| --- | ---: | ---: | ---: | ---: |
| Frequent | 58,242 | 0 | 0.0% | 0.0% |
| Regular | 285,527 | not shown | not shown | not shown |
| Occasional | 243,259 | 5,195 | 2.1% | 9.6% |
| New | 102,892 | 869 | 0.8% | 1.6% |
| Back | 40,388 | 256 | 0.6% | 0.5% |
| Slipping away | 257,644 | 47,607 | 18.5% | 88.3% |
| Gone | 0 | 0 |  | 0.0% |
| No purchase yet | 0 | 0 |  | 0.0% |

A figure that is "not shown" rests on a count of 1 to 9 customers. No page of this project shows a
count that small, and a figure that is worked out from it is left out with it.

The numbers: [discount_score_by_group.csv](../reports/discount_score/discount_score_by_group.csv).
The SQL: [discount_score_by_group.sql](../dbt/models/reporting/discount_score_by_group.sql).

## The four notes

Every scored customer has exactly one note in every week. The table adds the 12 live weeks up and
shows how far the share of a note moves from week to week. The first note is the note of a yes, so
it counts the customers with a yes once more.

|  | The note | Customer-weeks | Share of all | Lowest share of a week | Highest share of a week |
| --- | --- | ---: | ---: | ---: | ---: |
| 1 | Give the discount together with their 12 products. | 529,250 | 4.5% | 3.6% | 5.5% |
| 2 | Show their 12 products as a combo. Idea to test: a combo price. | 4,067,565 | 34.4% | 33.6% | 35.1% |
| 3 | Show their 12 products. | 3,517,768 | 29.7% | 28.6% | 30.9% |
| 4 | Show something new. Price may not be the reason. | 3,717,659 | 31.4% | 30.8% | 31.9% |

The notes say what a person of the marketing team might try, in words. They are not results: this
project shows nobody anything and sends nothing to anybody, so no note has been tried on a customer.

The numbers: [discount_score_by_note.csv](../reports/discount_score/discount_score_by_note.csv). The
SQL: [discount_score_by_note.sql](../dbt/models/reporting/discount_score_by_note.sql).

## What this page cannot say

- **Whether a discount works.** H&M's data holds purchases only. It never says who was offered a
  discount, so nothing in it can show what a discount changes. That takes a test with two groups, as
  in the [read-out of the voucher test](voucher_test.md) of step 3.1, which is about the customers
  of another shop. The score sorts customers by two things that are known. It is no chance, and no
  percentage of anything.
- **What "reduced" really is.** A piece counts as reduced if it cost 95 percent of its product's
  regular price or less. The [markdown check](markdown_check.md) of step 1.3 said that a reduced
  price cannot be read from the prices in that way: two of its four conditions failed. A price below
  the regular one can be a price that only some buyers got. So a high part 2 may describe who gets
  lower prices, and not who waits for them.
- **Whether a customer with a very high score can be won at all.** A very high score needs a very
  high part 1, so these customers are among the least likely to buy. Some of them are lost, and a
  discount may not change that.
- **More than a habit.** The second pass line asks whether customers who bought at reduced prices
  before do so again. It cannot say that a discount would bring a customer to buy.
- **Much about the customers with a yes who do not buy.** Only customers who bought in a week show
  what they paid, and a yes needs a customer who is unlikely to buy. So the second line rests on the
  part of them that bought all the same.
- **Anything about another time of the year.** The 12 live weeks are one summer of a year that was
  no ordinary one. They were looked at before as well: step 2.3 read who bought in them, step 2B.1
  set the customer groups against them, and step 4.3 judged the lists of products on them. No
  discount score had been worked out for them.
- **Whether the notes help.** No note is tested. The data holds nobody who was shown a combo or
  something new.
- **Anything about a single customer.** Every figure of this page is a total. The two tables with a
  row for each customer are not public.

## What the owner of the project can change

These are choices that a reader may reasonably make otherwise. Each change is a new build with new
figures, and it is written down on [the decisions page](decisions.md) before its result is looked
at.

- The line of 50 from which the answer is yes.
- The 10 pieces that pull a customer towards the average.
- The two parts, and that they are multiplied.
- The 95 percent behind "reduced", and the top 10 percent of the prices behind the regular price.
- The four notes and who gets each.
- The two pass lines, and the 10 of 12 weeks that each needs.
- The simple rule that the score is set against.
- The 4 weeks of "steady".
- What the other read-outs show.

## What comes next

By the test that was set in advance, the score does not do what it was built to do. The answers are
shown on this page all the same. Before the final list is built from them, the owner of the project
is asked how to go on.

## How this page is made

- dbt works both parts out for every scored customer of every live week and stores them in
  `marts.fct_discount_scores`. A second table, `marts.fct_discount_outcomes`, holds what the buyers
  of each live week paid. Both are about single customers, so nothing public reads them. No model
  learns in this step: part 1 uses the scores that the replay of step 2.3 wrote.
- dbt then builds six small result tables in the dataset `reporting`, which hold totals only. The
  SQL is in [dbt/models/reporting](../dbt/models/reporting), in the files whose names start with
  `discount_score`.
- Seven checks run at every build. They work both parts out a second time without dividing and
  without ranking, count the pieces behind part 2 again day by day, go through what a regular price
  is by its rule, count again what the buyers of a week paid, and count every figure of the six
  tables a second time in another way. A build fails if a score uses a purchase or a price from the
  first day of its week or later.
- Tests on made-up customers who stand on each side of every limit work both stored tables and all
  six result tables out a second time in plain Python, remove every purchase from the first day of a
  week on and expect the same scores, and make the SQL look ahead on purpose to see the guards fail
  ([tests/test_discount_score.py](../tests/test_discount_score.py)).
- The job "Build the discount score" builds the tables from the full data. The job "Print the
  answers" then prints the result tables: [this
  run](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52632588940). Only totals
  are printed, and no count of 1 to 9 customers.
- The printed tables are saved in [reports/discount_score](../reports/discount_score), each with a
  fingerprint, so a number changed by hand is noticed.
- `uv run python -m retail.reports.score_page` draws the charts and writes this page from the saved
  tables. Before it writes, it compares the six tables with each other, with the weeks of the replay
  and with the customer groups. A test writes the page once more and compares, so the page and the
  tables cannot drift apart.
