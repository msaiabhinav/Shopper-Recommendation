# The final list: one row for each customer, for the week after the data ends

<!-- This page is written by src/retail/reports/final_page.py from the saved
     result tables. Change that file and run it again. Do not change this page by hand. -->

For a fashion retailer, this project asks three questions: who is likely to buy, what to show them,
and who really needs a discount. Stages 2, 4 and 3 answered them one by one, each on weeks that
could be checked. This page is step 5.1. It puts the three answers into one table, the final list,
for the week from 23 Sep 2020 to 29 Sep 2020, the first week after the data ends. The list has one
row for each customer who bought in the 52 weeks before: where the customer stands in the order of
the purchase model, their discount score with its yes or no and a note, and 12 products to show
them. It is the table that a person of the retailer's marketing team would read.

**The list has no test and no verdict.** The data ends on the day before its week, so nothing on it
can ever be set against what customers did. What speaks for the list is what the earlier steps found
on weeks that could be checked, and this page says how far that reaches.

The list is about single customers, so it is not public. This page shows totals only. It is a
personal project on the data that H&M published for a competition on Kaggle, and H&M has no part in
it. The project sends nothing to anybody: the list is a table for a person to read, and a note on it
is a suggestion to that person.

## In short

- **The list has no test and no verdict.** The data ends on 22 Sep 2020, the day before the week of
  the list. So nothing on the list can be set against what customers did, and this page does not say
  how good the list is. It says what the list holds, and what three earlier steps found on weeks
  that could be checked.
- **992,532 customers are on the list**: everybody who bought at least one piece in the 52 weeks
  before 23 Sep 2020. The largest customer group among them is "Regular", with 29.2%. Their number
  and the size of each group were known before the list was built, from the tables of earlier steps.
- **What speaks for the list is three tests on the 12 weeks before it.** On the order of the
  customers, [step 2.3](replay.md) said: "The model holds up in the replay". On the 12 products,
  [step 4.3](judged_lists.md) said: "The ranked list holds up on the live weeks", judged on buyers
  only. On the discount score, [step 3.3](discount_score.md) said: "The discount score does not pass
  its test". The two models of the list learned once more from newer weeks, so neither of them was
  itself judged.
- **The order.** The purchase model puts the customers of the list in a line, the likeliest buyer
  first, and the list shows the place of each customer. 99,260 customers stand in the top tenth of
  the line, which is a tenth by the rule. The chance of buying is a word and never a percentage:
  "high" for the upper half of the line, and "low" for the rest.
- **37,400 customers have the answer "give a discount"**, 3.8% of the list. **The discount score
  passed one of its two pass lines and missed the other.** A yes says reliably that a customer
  seldom buys on their own. It does not say reliably that the customer buys at reduced prices when
  they buy. So a yes is a hint for a person of the marketing team to look at a customer, and no
  finding that a discount is needed. Nothing in H&M's data can show that a discount works.
- **Next to the weeks that were tested.** On the list, 3.8% of the customers have a yes. In the 12
  live weeks of the test it was 4.5% of the scored customers over all weeks together, and from 3.6%
  to 5.5% in a single week. So the share of the list lies within what the single weeks of the test
  showed. No cause is named for a difference, and none is looked for: the week of the list is
  another week, the model behind its order learned from other weeks, and the customer groups are
  those of another day.
- **How much is known.** The second part of the discount score is a share of the pieces that a
  customer bought, and a share of few pieces says little. A customer with a yes has the level "low"
  more often than a customer of the list in general: 37.7% against 28.2%.
- **Every customer of the list has up to 12 products.** Every list is full: the lists hold
  11,910,384 products, 12 for each customer, and 23,294 different products stand on at least one
  list.
- **What the list is not.** It is no forecast that was checked, no chance of anything and no advice
  for today: the data ends in September 2020, after a year that was no ordinary one. And nothing is
  sent to anybody. The list is a table for a person to read, and a note on it is a suggestion to
  that person.

## The rules were written first

Who is on the list, what a row of it holds and what the tables of totals show was written down
before a list was made for any customer of the real data: on [the decisions
page](decisions.md#during-stage-5), under "Step 5.1", and in the code of [this
commit](https://github.com/msaiabhinav/Shopper-Recommendation/commit/e943900e2922e4ede511c87aad6e9ab6a84052f8).
After that commit the two jobs and the tables were first tried on a tenth of the customers, in
[these checks](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52437583855).
Their log shows counts only, and nobody looked at the tables of that trial. Then the list was built
once from the full data, in [this
run](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52441501931). No rule,
limit, word or note was changed because of a total.

**Much of the list was known before it was built, and the rules said so.** The number of customers
on the list and the size of each customer group follow from the table of [step
2B.2](customer_moves.md), which gave every customer a group on 23 Sep 2020. The top tenth is a tenth
by its rule. So these numbers are no results. What nobody knew before the build: how many customers
have a yes, which notes the customers get, how much is known about the customers with a yes, and
what the lists of products are made of.

The code that writes this page was pushed before any total of the list was printed, in [this
commit](https://github.com/msaiabhinav/Shopper-Recommendation/commit/06ba2a0d56e641889dff2b37d5852f68777b3966).
It has a sentence for every outcome, and tests write the page from made-up tables for each of them.
This paragraph was added afterwards, because a commit cannot name itself. Whatever else was changed
on this page after the totals were known is listed on [the decisions page](decisions.md), under
"What happened when the final list was built".

## What a row of the list holds

The list has one row for each customer. A row is made of what was known on the morning of 23 Sep
2020, and of nothing later. The list is about single customers, so it is not public, and neither is
any row of it. This is what a row holds:

|  | What it says | Where it comes from |
| --- | --- | --- |
| Customer group | One of the groups of the project, such as Frequent or Slipping away | The rules of [step 2B.1](customer_groups.md), for 23 Sep 2020, as [step 2B.2](customer_moves.md) worked them out for its later day |
| What they bought in the 52 weeks before | Four counts: the weeks with a purchase, the different products, the pieces, and the pieces at a reduced price | The purchases before 23 Sep 2020 |
| Place | The customer's number in the line of the purchase model, from 1 for the likeliest buyer | The best model of [step 2.2](model_comparison.md), which learned once more from the 40 weeks before the week of the list |
| Top tenth | Whether the customer stands in the first 10 of 100 equal parts of that line | The line and the tenth of steps 2.2 and 2.3 |
| Chance of buying | "high" or "low", and never a percentage | "high" for a part 1 below 50, which is the upper half of the line |
| Part 1 and part 2 | Two whole numbers from 0 to 100: how unlikely the customer is to buy in the week on their own, and how much of what they bought was bought at a reduced price | The unchanged rules of [step 3.3](discount_score.md). A piece counts as reduced if it cost 95 percent of its product's regular price or less |
| Discount score | Part 1 times part 2, divided by 100: a number from 0 to 100, and no percentage of anything | The same rules |
| Discount answer | "give a discount" from a score of 50 on, and "no discount needed" below it. Never an amount: how large a discount is stays the decision of a person | The same rules |
| Note | One of four hints for the marketing team, in words | The table below |
| How much we know | "high", "medium" or "low": on how many pieces part 2 rests | "high" from 10 pieces in the 52 weeks, "medium" from 4 to 9, and "low" from 1 to 3 |
| Up to 12 products | Each by its name, its type and its colour group, with the source it comes from | The unchanged rules of the ranked list of [step 4.2](ranked_lists.md), made for everybody on the list |

**The notes.** Every customer of the list has exactly one note, by the first rule that fits. "Their
12 products" are the products of the same row. A note is a hint in words for a person. No note was
ever tested: the data holds nobody who was shown a combo or something new, so nothing in it can say
what either would do.

|  | The note | Who gets it |
| --- | --- | --- |
| 1 | Give the discount together with their 12 products. | The answer is yes. |
| 2 | Show their 12 products as a combo. Idea to test: a combo price. | The answer is no, and part 2 is 50 or more: the customer bought much at reduced prices, and is too likely to buy for a yes. |
| 3 | Show their 12 products. | The answer is no, and both parts are below 50: the customer is among the likelier buyers, and bought little at reduced prices. |
| 4 | Show something new. Price may not be the reason. | The answer is no, part 2 is below 50 and part 1 is 50 or more: the customer is among the less likely buyers, and bought little at reduced prices. |

## What speaks for the list: three tests on earlier weeks

Each part of the list was tested before, on the last 12 weeks of the data, 1 Jul 2020 to 22
Sep 2020. The project calls them the live weeks. The table gives the verdict of each test in the
words of its page, and the three paragraphs below it give the figures behind each verdict. All of
them are worked out once more from the saved tables of those steps.

| Part of the list | Tested in | On whom | What the test said |
| --- | --- | --- | --- |
| The order of the customers | [Step 2.3](replay.md) | Every customer with a score, in each of the 12 live weeks | **The model holds up in the replay** |
| The 12 products | [Step 4.3](judged_lists.md) | The customers who bought in one of the 12 live weeks, and nobody else | **The ranked list holds up on the live weeks** |
| The discount score and its yes or no | [Step 3.3](discount_score.md) | Every customer with a score, in each of the 12 live weeks. The second pass line rests on those of them who bought | **The discount score does not pass its test** |

**The model holds up in the replay.** Both conditions that were set in advance hold. Over the 12
live weeks together the model found 31.9% of all buyers in its top tenth of the customers, and the
rule "Bought most often" found 31.1%: 7,500 more of 917,354 buyers. Counted among the buyers with a
score, which is the measure of step 2.2, that is 35.4% for the model and 34.5% for the rule. The
model found more than the rule in 12 of the 12 weeks, and at least 10 were asked for.

**The ranked list holds up on the live weeks**, by the check that was written down in advance. Over
the 12 live weeks together, 11.8% of the buyers bought at least one product of their ranked list,
and 8.4% bought one of their "Buy again" list. The ranked list had more buyers with a hit in 12 of
the 12 live weeks.

**The discount score does not pass its test.** The second pass line, "Reduced share later", does not
hold in enough weeks. The first one does. "Bought anyway": in 12 of the 12 weeks a smaller share of
the customers with a yes bought in the week than of all scored customers, and at least 10 were asked
for. Over all weeks together, 1.3% of the customers with a yes bought in their week, and 7.0% of all
scored customers. "Reduced share later": in 8 of the 12 weeks the customers with a yes who bought
paid a reduced price for a larger share of their pieces than the customers with a no who bought, and
at least 10 were asked for. Over all weeks together, 42.6% of the pieces that customers with a yes
bought in their week were reduced, and 38.5% of the pieces of the customers with a no.

**Neither model of the list was itself judged.** Both models learned once more before the list was
made, from the 40 weeks before its week, 18 Dec 2019 to 22 Sep 2020, with the settings of steps 2.2
and 4.2. The models that were judged had learned from the 40 weeks before the live weeks, so they
knew nothing of the summer of 2020. A list for the week after that summer should know the newest
purchases and the newest products. The price of it: each model of the list is made by a recipe that
was judged on other weeks, and nobody can judge what the recipe gave this time.

How far the three tests reach for the list:

- **The order is an order, and no chance.** Step 2.3 judged the scores of the purchase model as an
  order of the customers, and found them less sure as chances. So the list shows a place and a word,
  and never a percentage.
- **The products were judged on buyers only.** In the live weeks a list was made for the customers
  who bought in a week, because only for them can a list be set against what was bought. On the
  final list everybody has their products, also the many customers who will not buy in the week. For
  them a list was never judged, and cannot be. And a product of a list that was bought was never an
  effect of the list: nobody was shown one.
- **The discount score passed one of its two pass lines and missed the other.** A yes says reliably
  that a customer seldom buys on their own. It does not say reliably that the customer buys at
  reduced prices when they buy. So a yes is a hint for a person of the marketing team to look at a
  customer, and no finding that a discount is needed. Nothing in H&M's data can show that a discount
  works.

The numbers: [replay_weekly.csv](../reports/replay/replay_weekly.csv),
[judged_lists.csv](../reports/judged_lists/judged_lists.csv),
[discount_score_weekly.csv](../reports/discount_score/discount_score_weekly.csv) and
[discount_score.csv](../reports/discount_score/discount_score.csv). The SQL:
[replay_weekly.sql](../dbt/models/reporting/replay_weekly.sql),
[judged_lists.sql](../dbt/models/reporting/judged_lists.sql),
[discount_score_weekly.sql](../dbt/models/reporting/discount_score_weekly.sql) and
[discount_score.sql](../dbt/models/reporting/discount_score.sql).

## Who is on the list

On the list is every customer who bought at least one piece in the 52 weeks before 23 Sep 2020. That
is the rule of [step 2.1](target_and_features.md) for who gets a score of the purchase model: the
model knows a customer only by their purchases of those weeks. The group of a customer is the one
that the rules of [step 2B.1](customer_groups.md) give on that day.

"Gone" and "No purchase yet" have nobody on the list. That follows from the rules and is no finding:
a customer of these groups has not bought in the 52 weeks before the week.

The other 379,448 customers of the customer file are not on the list. On 23 Sep 2020, 369,749 of
them are in the group "Gone": their last purchase lies more than 52 weeks back. The other 9,699 are
in the group "No purchase yet": the data holds no purchase of theirs.

![One bar for each of the eight customer groups: the share of the customers of the final list who are in the group on 23 Sep 2020.](../reports/final_list/charts/who_is_on_the_list.png)

| Customer group | Customers of the list | Share of the list |
| --- | ---: | ---: |
| Frequent | 58,354 | 5.9% |
| Regular | 289,444 | 29.2% |
| Occasional | 282,880 | 28.5% |
| New | 72,726 | 7.3% |
| Back | 40,630 | 4.1% |
| Slipping away | 248,498 | 25.0% |
| Gone | 0 | 0.0% |
| No purchase yet | 0 | 0.0% |
| **All groups** | 992,532 | 100.0% |

These sizes are no results of this step: the table of step 2B.2 shows them for its later day, which
is the first day of the week of the list. Before the page is written, the two are compared.

The numbers: [final_list_by_group.csv](../reports/final_list/final_list_by_group.csv) and
[customer_moves.csv](../reports/customer_moves/customer_moves.csv). The SQL:
[final_list_by_group.sql](../dbt/models/reporting/final_list_by_group.sql) and
[customer_moves.sql](../dbt/models/reporting/customer_moves.sql).

## The order of the purchase model

The purchase model gave every customer of the list a score for the week. The customers stand in a
line, the highest score first. The list shows the place of a customer in that line and never the
score itself: [step 2.3](replay.md) judged the scores as an order of the customers, and found them
less sure as chances.

**The top tenth: 99,260 customers.** It is the first 10 of 100 equal parts of the line, as in steps
2.2 and 2.3. The number follows from the rule, so it says nothing about the customers.

**The word "high": 496,267 customers, 50.0% of the list.** A customer has "high" if their part 1 is
below 50, and "low" otherwise. That is the upper half of the line, so this number follows from the
rule as well: it is more than half of the list, because customers with the same score of the model
share a part 1, and some of them stand at the middle of the line. A word for a half is coarse on
purpose: the order is what was judged, and nothing finer than an order is claimed.

**The customers to look up: 136,660.** Two views hold the customers that a person would look at
first: those in the top tenth, and those with a yes. Nobody is in both: a yes needs a part 1 of 50
or more, which is the lower half of the line. The two views are about single customers, so they are
not public.

The numbers: [final_list_totals.csv](../reports/final_list/final_list_totals.csv). The SQL:
[final_list_totals.sql](../dbt/models/reporting/final_list_totals.sql).

## The discount answer

**37,400 customers have the answer "give a discount"**, 3.8% of the list. **The discount score
passed one of its two pass lines and missed the other.** A yes says reliably that a customer seldom
buys on their own. It does not say reliably that the customer buys at reduced prices when they buy.
So a yes is a hint for a person of the marketing team to look at a customer, and no finding that a
discount is needed. Nothing in H&M's data can show that a discount works.

The score on the list is the score that was tested in [step 3.3](discount_score.md): both parts, the
line of 50 and the notes follow its unchanged rules, with the prices as they were known on the
morning of 23 Sep 2020. The answer is never a percentage and never an amount.

Step 3.3 ended with a question to the owner of the project: how to go on with a score that did not
pass its test. Until the owner chooses another way, the score, the answer and the notes stay as they
were tested, and every place that shows them says what the test found. [The decisions
page](decisions.md) records this under "What happened when the discount score was built".

**Next to the weeks that were tested.** On the list, 3.8% of the customers have a yes. In the 12
live weeks of the test it was 4.5% of the scored customers over all weeks together, and from 3.6% to
5.5% in a single week. So the share of the list lies within what the single weeks of the test
showed. No cause is named for a difference, and none is looked for: the week of the list is another
week, the model behind its order learned from other weeks, and the customer groups are those of
another day.

**By customer group.** Step 3.3 counted the answers by customer group for one week, the week from 1
Jul 2020, with the groups of that day. The table and the chart set the list next to that week. The
two are not the same groups of the same people: a customer can stand in another group twelve weeks
later.

Of the customers of the list with a yes, 89.8% are in the group "Slipping away". In the week from 1
Jul 2020 of the test, 88.3% of the customers with a yes were in the group "Slipping away". On the
list, the share with a yes is highest in the group "Slipping away": 13.5% of its customers, among
the groups whose share is shown. No customer of the group "Frequent" has a yes on the list.

![Two panels of bars with one row for each of the eight customer groups: the share of the group's customers whose answer is yes, on the final list and in the week from 1 Jul 2020 of the test of step 3.3.](../reports/final_list/charts/yes_on_the_list_by_group.png)

| Customer group | On the list | With a yes | Share of the group | Week from 1 Jul 2020: scored customers | With a yes | Share of the group |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Frequent | 58,354 | 0 | 0.0% | 58,242 | 0 | 0.0% |
| Regular | 289,444 | not shown | not shown | 285,527 | not shown | not shown |
| Occasional | 282,880 | 3,047 | 1.1% | 243,259 | 5,195 | 2.1% |
| New | 72,726 | 628 | 0.9% | 102,892 | 869 | 0.8% |
| Back | 40,630 | 137 | 0.3% | 40,388 | 256 | 0.6% |
| Slipping away | 248,498 | 33,587 | 13.5% | 257,644 | 47,607 | 18.5% |
| Gone | 0 | 0 |  | 0 | 0 |  |
| No purchase yet | 0 | 0 |  | 0 | 0 |  |

A figure that is "not shown" rests on a count of 1 to 9 customers. No page of this project shows a
count that small, and a figure that is worked out from it is left out with it.

The numbers: [final_list_totals.csv](../reports/final_list/final_list_totals.csv),
[final_list_by_group.csv](../reports/final_list/final_list_by_group.csv),
[discount_score_by_group.csv](../reports/discount_score/discount_score_by_group.csv) and
[discount_score_weekly.csv](../reports/discount_score/discount_score_weekly.csv). The SQL:
[final_list_totals.sql](../dbt/models/reporting/final_list_totals.sql),
[final_list_by_group.sql](../dbt/models/reporting/final_list_by_group.sql),
[discount_score_by_group.sql](../dbt/models/reporting/discount_score_by_group.sql) and
[discount_score_weekly.sql](../dbt/models/reporting/discount_score_weekly.sql).

## The four notes

Every customer of the list has exactly one note. The first note is the note of a yes, so it counts
the customers with a yes once more. The table sets the list next to the 12 live weeks of step 3.3:
the share of each note over all those weeks together, where a customer with a score in three weeks
counts three times, and the lowest and the highest share of a single week.

The share of the note "Show their 12 products" on the list lies above that of every single live week
of the test. The share of the note "Show their 12 products as a combo" on the list lies below that
of every single live week of the test. For the notes "Give the discount with their 12 products" and
"Show something new" it lies within what the single live weeks showed. No cause is named for a
difference, and none is looked for: the week of the list is another week, the model behind its order
learned from other weeks, and the customer groups are those of another day.

![Two panels of bars with one row for each of the four notes: the share of the customers who get the note, on the final list and over the 12 live weeks of step 3.3 together.](../reports/final_list/charts/notes_of_the_list.png)

|  | The note | Customers of the list | Share of the list | The 12 live weeks: share of all | Lowest share of a week | Highest share of a week |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 1 | Give the discount together with their 12 products. | 37,400 | 3.8% | 4.5% | 3.6% | 5.5% |
| 2 | Show their 12 products as a combo. Idea to test: a combo price. | 332,117 | 33.5% | 34.4% | 33.6% | 35.1% |
| 3 | Show their 12 products. | 308,558 | 31.1% | 29.7% | 28.6% | 30.9% |
| 4 | Show something new. Price may not be the reason. | 314,457 | 31.7% | 31.4% | 30.8% | 31.9% |

The notes say what a person of the marketing team might try, in words. They are not results: this
project shows nobody anything and sends nothing to anybody, so no note has been tried on a customer.
And the notes follow from the discount score. **The discount score passed one of its two pass lines
and missed the other.** A yes says reliably that a customer seldom buys on their own. It does not
say reliably that the customer buys at reduced prices when they buy.

The numbers: [final_list_by_note.csv](../reports/final_list/final_list_by_note.csv) and
[discount_score_by_note.csv](../reports/discount_score/discount_score_by_note.csv). The SQL:
[final_list_by_note.sql](../dbt/models/reporting/final_list_by_note.sql) and
[discount_score_by_note.sql](../dbt/models/reporting/discount_score_by_note.sql).

## How much is known about a customer

Part 2 of the discount score is a share of the pieces that a customer bought in the 52 weeks before
the week, pulled towards the average of all customers of the list. A share of two pieces says little
about a customer. So the list tells its reader on how many pieces part 2 rests, in three levels.

Of all customers of the list, 43.3% have the level "high", 28.6% the level "medium" and 28.2% the
level "low". Of the customers with a yes, 15.9% have the level "high", 46.4% the level "medium" and
37.7% the level "low". So the level "medium" is the most common one among the customers with a yes,
and it holds no more than half of them. A customer with a yes has the level "low" more often than a
customer of the list in general: 37.7% against 28.2%.

![Two panels of bars with one row for each of the three levels of how much is known about a customer: the share of all customers of the final list at the level, and the share of the customers with a yes at the level.](../reports/final_list/charts/how_much_is_known.png)

| How much we know | Customers of the list | Share of the list | With a yes | Share of the level with a yes | Share of all customers with a yes |
| --- | ---: | ---: | ---: | ---: | ---: |
| **high**: 10 pieces or more | 429,570 | 43.3% | 5,932 | 1.4% | 15.9% |
| **medium**: 4 to 9 pieces | 283,463 | 28.6% | 17,366 | 6.1% | 46.4% |
| **low**: 1 to 3 pieces | 279,499 | 28.2% | 14,102 | 5.0% | 37.7% |

This table is a new look, and it was written down on the decisions page before it was taken. It has
no pass line and tests nothing. Step 3.3 had left one thing unlooked at when its second pass line
was missed: on how many pieces the part 2 of the customers with a yes rests. The table shows that
for the week of the list. It cannot show why the second pass line was missed: it is about another
week, and it says nothing about what these customers paid later.

The numbers: [final_list_by_knowledge.csv](../reports/final_list/final_list_by_knowledge.csv) and
[final_list_totals.csv](../reports/final_list/final_list_totals.csv). The SQL:
[final_list_by_knowledge.sql](../dbt/models/reporting/final_list_by_knowledge.sql) and
[final_list_totals.sql](../dbt/models/reporting/final_list_totals.sql).

## The 12 products

Every customer of the list has up to 12 products, in the order in which the product model puts them.
They are made by the unchanged rules of the ranked list of [step 4.2](ranked_lists.md), for the week
from 23 Sep 2020. Every list is full: the lists hold 11,910,384 products, 12 for each customer, and
23,294 different products stand on at least one list.

**One thing is new.** In steps 4.2 and 4.3 a list was made only for the customers who bought in a
week, because only for them can a list be set against what was bought. Nobody knows who buys in the
week of the list, so here everybody has one. The verdict of step 4.3, "The ranked list holds up on
the live weeks", is a verdict on the lists of buyers.

**Where the products come from.** A product of a list comes from one of three sources, by the one
rule of steps 4.2 and 4.3. "Bought before": the customer bought the product in the 52 weeks before
the week. "Best-sellers": they did not, and it is one of the 12 best-sellers of the week before.
"Bought together": neither of the two, so other customers bought it on the same day as a product of
this customer.

Of all products on the lists, 16.6% are products that the customer had bought in the 52 weeks
before, 33.4% come from "Bought together" and 50.0% are best-sellers that the customer had not
bought. On the lists of the live weeks it was 33.8%, 38.4% and 27.8%. The first place of a list
holds a product bought before on 50.2% of the lists, and the last place on 7.4%. On the lists of the
live weeks it was 68.1% and 19.4%.

The two kinds of lists are not alike, so no conclusion is drawn from a difference between them: the
lists of the live weeks belong to the buyers of a week, and the lists of the final list to everybody
who bought in the 52 weeks before.

![Three small charts, one for each source of a product, with two lines over the places 1 to 12 of a list: the share of the lists whose product at the place comes from the source, for the final list and for the lists of the 12 live weeks of step 4.3.](../reports/final_list/charts/sources_of_the_lists.png)

| Place | The list: Bought before | The list: Bought together | The list: Best-sellers | Live weeks: Bought before | Live weeks: Bought together | Live weeks: Best-sellers |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 50.2% | 19.3% | 30.5% | 68.1% | 13.7% | 18.2% |
| 2 | 30.6% | 31.9% | 37.5% | 53.9% | 24.8% | 21.3% |
| 3 | 22.1% | 35.3% | 42.6% | 44.7% | 32.2% | 23.1% |
| 4 | 17.3% | 36.1% | 46.6% | 38.3% | 37.0% | 24.7% |
| 5 | 14.3% | 36.9% | 48.9% | 33.6% | 40.2% | 26.2% |
| 6 | 12.1% | 36.6% | 51.3% | 30.0% | 42.2% | 27.7% |
| 7 | 10.6% | 35.5% | 53.9% | 27.2% | 43.8% | 29.0% |
| 8 | 9.7% | 34.8% | 55.5% | 25.0% | 44.7% | 30.3% |
| 9 | 8.9% | 34.3% | 56.8% | 23.2% | 45.3% | 31.5% |
| 10 | 8.5% | 34.0% | 57.5% | 21.7% | 45.5% | 32.8% |
| 11 | 7.9% | 33.2% | 58.9% | 20.5% | 45.7% | 33.8% |
| 12 | 7.4% | 32.6% | 60.0% | 19.4% | 45.8% | 34.8% |

No product is named on this page. The names stand on the list itself, which is not public.

The numbers: [final_list_totals.csv](../reports/final_list/final_list_totals.csv),
[final_list_by_source.csv](../reports/final_list/final_list_by_source.csv) and
[judged_lists_by_source.csv](../reports/judged_lists/judged_lists_by_source.csv). The SQL:
[final_list_totals.sql](../dbt/models/reporting/final_list_totals.sql),
[final_list_by_source.sql](../dbt/models/reporting/final_list_by_source.sql) and
[judged_lists_by_source.sql](../dbt/models/reporting/judged_lists_by_source.sql).

## The two models behind the list

Two models stand behind the list. The purchase model puts the customers in order: it is the model
that the comparison of [step 2.2](model_comparison.md) named, and the job reads its name and
compares nothing. The product model puts the candidates of a customer in order: it is the model of
the ranked list of [step 4.2](ranked_lists.md). Both learned once more for the list, each once, with
the settings of its step, and neither was tuned, compared or changed.

**Neither model of the list was itself judged.** Both models learned once more before the list was
made, from the 40 weeks before its week, 18 Dec 2019 to 22 Sep 2020, with the settings of steps 2.2
and 4.2. The models that were judged had learned from the 40 weeks before the live weeks, so they
knew nothing of the summer of 2020. A list for the week after that summer should know the newest
purchases and the newest products. The price of it: each model of the list is made by a recipe that
was judged on other weeks, and nobody can judge what the recipe gave this time.

|  | The model of the list | The model that was judged |
| --- | --- | --- |
| **The purchase model** | Neural network, 3 layers | Neural network, 3 layers |
| The weeks it learned from | 18 Dec 2019 to 22 Sep 2020 | 25 Sep 2019 to 30 Jun 2020 |
| Scored customers of those weeks, counted once for each week | 39,129,539 | 39,135,636 |
| Of them bought in their week | 2,618,395 (6.7%) | 2,629,819 (6.7%) |
| Scores it gave | 992,532, one for each customer of the list | 11,832,242, over 12 weeks |
| **The product model** | LightGBM | LightGBM |
| The weeks it learned from | 18 Dec 2019 to 22 Sep 2020 | 25 Sep 2019 to 30 Jun 2020 |
| Buyers of those weeks, counted once for each week | 2,944,750 | 2,966,969 |
| Their candidates | 130,454,641 | 130,808,732 |
| Of them bought in the week | 724,683 (0.6%) | 725,778 (0.6%) |
| Candidates it learned from | 13,697,319 | 13,738,965 |
| Lists it made | 992,532, one for each customer of the list | 917,354, one for each buyer of each of 12 weeks |
| Candidates those lists were picked from | 39,404,775 | 41,668,947 |

The table sets each model of the list next to the model of the same kind that was judged on the live
weeks. The two columns count other weeks, so their figures differ, and nothing is read from a
difference.

The numbers: [final_list_models.csv](../reports/final_list/final_list_models.csv),
[replay_model.csv](../reports/replay/replay_model.csv) and
[judged_lists_model.csv](../reports/judged_lists/judged_lists_model.csv). The SQL:
[final_list_models.sql](../dbt/models/reporting/final_list_models.sql),
[replay_model.sql](../dbt/models/reporting/replay_model.sql) and
[judged_lists_model.sql](../dbt/models/reporting/judged_lists_model.sql).

## What this page cannot say

- **How good the list is.** Nothing about its week can be checked: the data ends on 22 Sep 2020.
  Whoever reads the list reads what a method gives, and the method was tested on other weeks.
- **How good its two models are.** Neither model of the list was itself judged. Each is made by a
  recipe that was judged on the live weeks, with the same settings and as many weeks to learn from.
- **A chance of buying.** The order is an order and no chance. In the live weeks the top tenth of
  the order held 31.9% of all buyers, and the top tenth of the simple rule "Bought most often"
  31.1%: the model is ahead, and a rule without a model gets most of the way.
- **What a list of products does.** The ranked list was judged on buyers only, and a product of a
  list that was bought was never an effect of the list, because nobody was shown one.
- **Whether a discount works.** **The discount score passed one of its two pass lines and missed the
  other.** A yes says reliably that a customer seldom buys on their own. It does not say reliably
  that the customer buys at reduced prices when they buy. H&M's data holds purchases only and never
  says who was offered a discount, so nothing in it can show what a discount changes. And "reduced"
  is a guess: the [markdown check](markdown_check.md) of step 1.3 asked whether a reduced price can
  be read from the prices, and its answer was "no".
- **Whether the notes help.** No note is tested. The data holds nobody who was shown a combo or
  something new.
- **Anything for today.** The data ends in September 2020, after a year that was no ordinary one.
  Nothing was sold through sales channel 1 from 25 Mar 2020 to 28 Apr 2020, and five of the 40 weeks
  that the two models learned from lie in that time. The list shows a method and is no advice for
  today.
- **Anything about customers who are not on it.** A customer without a purchase in the 52 weeks
  before the week is not on the list, and neither is somebody who buys for the first time in the
  week. In the live weeks 9.8% of the buyers had no score, so they would not have stood on a list of
  their week.
- **Anything about a single customer.** Every figure of this page is a total. The list itself, its
  views and the tables of the two jobs are not public.

## What the owner of the project can change

These are choices that a reader may reasonably make otherwise. Each change is a new build with new
figures, and it is written down on [the decisions page](decisions.md) before its totals are looked
at.

- The week of the list.
- Who is on it: today everybody who bought in the 52 weeks before.
- What the two models learn from, and whether they learn once more at all. The other way is to keep
  the two models of the live weeks, which were judged and know nothing of the summer of 2020.
- Which customers the two look-up views hold.
- The two limits of "how much we know", 10 and 4 pieces, and the words of the list.
- What the tables of totals show.
- The discount score itself: keep it and say what its test found, change it and test it again on
  other weeks, or leave out the yes or no. The list is stored as facts, and the score, the answer
  and the note follow from them in a view, so another way changes that view and no list is made
  again.

## What comes next

Step 5.2: the small tables of totals that the dashboard still lacks. The dashboard itself reads only
tables of totals, never the list. The owner of the project starts each step.

## How this page is made

- Two jobs run before dbt builds the list. The first lets the purchase model learn from the 40 weeks
  before the week of the list and writes one score for each customer of the list. The second makes
  the products of each customer by the program of step 4.2. Their logs show counts and times, never
  the name of a model and nothing about how good a list is.
- dbt stores the list in `marts.fct_final_list`, one row for each customer, with facts only: the
  group, what the customer bought, the place, the two parts of the discount score and the sources of
  the products. The view `marts.final_list` adds what follows from the facts: the score, the answer,
  the note, the word for the chance of buying and how much is known. All of these are about single
  customers, so nothing public reads them.
- dbt then builds six small result tables in the dataset `reporting`, which hold totals only. The
  SQL is in [dbt/models/reporting](../dbt/models/reporting), in the files whose names start with
  `final_list`.
- Thirteen checks run at every build. They count the list a second time, from the purchases
  themselves or from the tables of the two jobs: who is on it, what each customer bought before the
  week, the regular prices, the order, the top tenth, both parts, the group, the source of every
  product, the answers that follow in the view, the look-up views, the six tables of totals and what
  the two models learned from. A build fails if anything on the list uses a purchase or a price from
  the first day of its week or later.
- Tests on made-up customers who stand on each side of every limit work the whole list and all six
  result tables out a second time in plain Python, add purchases from the first day of the week on
  and expect the same list, and make the SQL and the jobs look ahead on purpose to see the guards
  fail ([tests/test_final_list.py](../tests/test_final_list.py)).
- The job "Build the final list" builds the list from the full data. The job "Print the answers"
  then prints the result tables: [this
  run](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52549811499). Only totals
  are printed, and no count of 1 to 9 customers.
- The printed tables are saved in [reports/final_list](../reports/final_list), each with a
  fingerprint, so a number changed by hand is noticed.
- `uv run python -m retail.reports.final_page` draws the charts and writes this page from the saved
  tables. Before it writes, it compares the six tables with each other, with the customer groups of
  step 2B.2 and with the models that were judged in steps 2.3 and 4.3. A test writes the page once
  more and compares, so the page and the tables cannot drift apart.
