# Walkthrough of stage 5: the final list, and where the dashboard stands

Stages 2, 4 and 3 answered the three questions of the project one by one: who is likely to
buy, what to show them, and who really needs a discount. Each answer was judged on weeks that
could be checked. Stage 5 is about things that people can open. The owner approved three of
them on 28 Dec 2026: a final list with one row for each customer, a dashboard in Power BI,
and a look-up page for single customers.

**Two steps of the stage are finished, and they are the two that live in this repository.**
The final list exists, for the first week after the data ends. And one table sets every test
of the project side by side. **The dashboard is not finished.** It is built in Power BI on
the owner's computer, outside this repository, and on 30 Dec 2026 the owner set it aside for
now. This page tells what was built, what it means, and where the dashboard and the look-up
page stand.

**Nothing is sent to anybody.** The final list is a table for a person of a marketing team
to read, and a note on it is a suggestion to that person.

## The five steps

| Step | What it was | Where it stands |
| --- | --- | --- |
| 5.1 | The final list: one row for each customer, for the week from 23 Sep 2020 | Finished on 29 Dec 2026 |
| 5.2 | One table with every test of the project and its outcome | Finished on 29 Dec 2026 |
| 5.3 | The dashboard in Power BI | Built outside this repository. Not finished. Set aside by the owner on 30 Dec 2026 |
| 5.4 | The customer look-up page | A page for the six example customers is built outside this repository. It is not published |
| 5.5 | Putting the dashboard where people can open it, and the check of the figures on screen | Not done. Nothing is published |

The frozen design had three steps for this stage: an overview dashboard, a customer look-up
page and the deployment, all in one small web app. The owner changed that twice. On
26 Dec 2026 the dashboard moved to Power BI. And on 28 Dec 2026, while the dashboard was
being designed, the owner said that the project needs at least a final list, and asked what
use it would be without one. So the list became step 5.1, and the small tables that the
dashboard still lacked became step 5.2.

## What exists now

**A final list in the warehouse.** One table has one row for each of 992,532 customers:
everybody who bought at least one piece in the 52 weeks before 23 Sep 2020. A row says where
the customer stands in the order of the purchase model, gives their discount score with its
yes or no and a note, and names 12 products to show them. The list is about single
customers, so it is never public. Public are six small tables of totals and the page that is
written from them.

**Two models that learned once more.** The purchase model of stage 2 and the product model
of stage 4 each learned again, from the 40 weeks before the week of the list, by the recipes
that the earlier stages had judged. Neither was tuned, compared or changed.

**Two look-up views.** One holds the customers of the top tenth of the order, and one the
customers with the answer "give a discount". They are for a look-up page that is not public.

**One table with every test of the project.** It holds, for each question that was put to a
test, what had to hold, what came out and whether the test passed. It is kept as two small
tables, because one of the tests is on the data of another shop.

**Six more result tables and 138 more checks.** The six tables are the tables of totals of
the list. With them the project had 72 result tables at the end of the stage, and dbt had
773 checks. All of them run on a tenth of the customers at every change to the SQL or to a
job, and each passed on the full tables when its tables were built.

**Two more pages that code writes**: [the final list](../final_list.md), with five charts,
and [every test of the project](../project_tests.md).

## See it yourself

- [The final list](../final_list.md): who is on it, what a row holds, the totals, and what
  the list is not.
- [Every test of the project, and what came out](../project_tests.md): the tests side by
  side, and each of them in a few lines.
- [The result tables](../result_tables.md): every table of totals, its checks and what it
  costs to build.
- [The decisions](../decisions.md#during-stage-5): every rule of the two steps, written down
  before its result, and what happened when the list and the table were built.
- On the page "Actions" of the repository: the jobs "Build the final list" and "Load the
  table of tests". Their logs are public. They show counts and times, and never a row.

The final list itself cannot be opened by the public, and neither can the dashboard: the
first is about single customers, and the second is not finished.

## How the work was checked

**The rules came first.** Who is on the list, what a row holds and what the tables of totals
show was written down before a list was made for any customer of the real data. The jobs and
the SQL were then tried on a tenth of the customers, and nobody looked at the tables of that
trial. Then the list was built once from the full data. The code that writes the page was
pushed after that build and before any total was printed, with a sentence for every outcome.

**The list has no verdict, so the checks ask something else: does the list follow its
rules?** Thirteen longer checks in the warehouse count the list a second time, at every
build. A test works the whole list out a second time in plain Python, on made-up customers
who stand on each side of every limit. The made-up customers feed no result.

**Nothing on the list may look ahead.** The first day of the week of the list is the cut-off
date of everything on it. A test adds purchases from that day on, and nothing on the list
may change. It also makes the SQL and one of the jobs look ahead on purpose, and the guards
have to notice each time.

**The features of the list are the features of stage 2.** The view of stage 2 could not be
changed, because a change would have let all models of stage 2 learn again. So the list
counts its features with a copy of that query. A check runs the copy on a week that the
original holds and compares every customer, and a test compares the two texts.

**The page was compared with the earlier steps before it was written.** The code of the page
sets the six tables of totals against each other and against the saved tables of the weekly
sales, of the customer groups, of the replay, of the judged lists and of the discount score.
It refuses to be written if a sentence is no longer supported.

**The table of the tests decides nothing.** Code asks the check of each step for its verdict,
on the saved result tables, and copies it. A test changes a result on purpose in a copy of
the saved tables, once for each test of the project, and the row has to follow.

**Nothing was changed after the totals were known**, apart from one paragraph of the page of
the list: the one that names the commit with the code of the page, because a commit cannot
name itself.

## Step 5.1: the final list

**What it is.** One row for each customer, for the week from 23 Sep 2020, which is the first
week after the data ends. The three answers of the project stand next to each other in a
row:

| Question | What the row holds | Where it comes from |
| --- | --- | --- |
| Who is likely to buy | The place of the customer in the order of the purchase model, whether that place is in the top tenth, and the chance of buying as a word, "high" or "low" | The model of stage 2 |
| What to show them | Up to 12 products, each with its source: bought before, bought together or a best-seller | The ranked list of stage 4 |
| Who needs a discount | A discount score from 0 to 100, the answer "give a discount" or "no discount needed", one of four notes, and how much is known about the customer | The discount score of stage 3 |

**The list has no test and no verdict.** The data ends on 22 Sep 2020, the day before the
week of the list. So nothing on the list can ever be set against what customers did. That is
the price of a list for a week that has not happened yet in the data, and it is also what a
real list would be like: a marketing team reads it before the week, not after.

**What speaks for the list is what three earlier tests found.** On the 12 weeks before the
week of the list, the order of the purchase model held up against a simple rule, the ranked
list of products held up against "Buy again", and the discount score passed one of its two
pass lines and missed the other. The two models of the list learned once more from newer
weeks, so neither of them was itself judged: each is made by a recipe that was judged on
other weeks.

**Who is on the list.** 992,532 customers. By the customer groups of 23 Sep 2020, 5.9% of
them are Frequent, 29.2% Regular, 28.5% Occasional, 7.3% New, 4.1% Back and 25.0% Slipping
away. Customers without a purchase in the 52 weeks before are not on the list: 369,749 who
are Gone, and 9,699 who have no purchase in the data. These numbers were known before the
list was built, from the tables of stage 2B.

**The order.** 99,260 customers stand in the top tenth of the order. The chance of buying is
a word and never a percentage: the scores of the model are good as an order and less sure as
chances, as stage 2 found.

**The yes.** 37,400 customers have the answer "give a discount", which is 3.8% of the list.
In the 12 weeks of the test of the score it was 4.5% over all weeks together, and from 3.6%
to 5.5% in a single week, so the list lies within what the single weeks showed. Of the
customers with a yes, 89.8% are in the group Slipping away. No Frequent customer has a yes.

**A yes is a hint, and no finding.** The discount score passed one of its two pass lines and
missed the other. A yes says reliably that a customer seldom buys on their own. It does not
say reliably that the customer buys at reduced prices when they buy. And nothing in H&M's
data can show that a discount works, because the data never says who was offered one.

**How much is known.** The second part of the score is a share of the pieces that a customer
bought, and a share of few pieces says little. So each row says how much is known: "high"
from 10 pieces in the 52 weeks, "medium" from 4 to 9 and "low" from 1 to 3. Of all customers
of the list, 43.3% have the level "high", 28.6% "medium" and 28.2% "low". Of the customers
with a yes it is 15.9%, 46.4% and 37.7%. So a yes rests on few pieces more often than a row
of the list in general, which is one more reason to read a yes as a hint.

**The products.** Every customer has 12 products, 11,910,384 in all, and 23,294 different
products stand on at least one list. 16.6% of the products on the lists are products that
the customer had bought in the 52 weeks before, 33.4% come from "Bought together" and 50.0%
are best-sellers that the customer had not bought. The lists that stage 4 judged held more
products bought before. The two kinds of lists are not alike: those belonged to the buyers
of a week, and these belong to everybody who bought in the 52 weeks before. So the page
draws no conclusion from the difference.

**One thing that the tables give away.** The rule of the project is that no public table
shows a count of 1 to 9 customers. One count of the six tables is left empty for that
reason. It can be worked out all the same, from the total of the list and the other groups.
The number is written on no page. A stricter rule is noted as an idea, and it is the owner's
to decide.

## Step 5.2: one table with every test

**What it is.** The project put questions to a test in almost every stage: a rule was
written down, and only then was the result looked at. Until this step, each verdict stood
only on the page of its own step, in a sentence. A dashboard reads tables and not sentences,
so its page on what was tested needed a table. The step built it, and a page that shows it:
[every test of the project](../project_tests.md).

**What came out.** When the step was built, the project had put ten questions to a test.
Seven tests passed, one passed with a caution and two failed. The two that failed are the
markdown check of stage 1, which asked whether a reduced price can be read from the prices,
and the discount score of stage 3. The one with a caution is the voucher test of another
shop.

**The step brings no result of its own.** Every row repeats the verdict of the page of its
step. The rules of this step could not be written before the results, because every verdict
was known. So the table was built in a way that leaves it nothing to decide: code asks the
check of each step and copies what it says.

**A test that failed is shown like one that passed.** The table holds every test that had a
rule set in advance, and leaves none out because of how it ended. A test that failed is a
result as well: the stages after it had to know that something does not hold.

**Two tables, because one test is another company's data.** The voucher test is on the
customers of another shop. The project keeps that data apart from H&M's data everywhere, and
so here: its row has a table of its own, and nothing reads the two tables together.

**What a pass is not.** A pass is the pass of a rule, and no proof that something works in a
shop. Nobody was shown a list and nobody was offered a discount. Three of the tests were
judged on the same 12 weeks, so they are three looks at one stretch of time. And the number
of tests that passed is no score of the project.

**Two more tests came after this step.** The yes or no rule for vouchers of stage 3 was
judged after the table was built, and so was the ask-the-data assistant of stage 6. Code
wrote their rows on 30 Dec 2026, so [the table](../project_tests.md) holds twelve tests since
then. The final list has no row, because it has no test.

## Where the dashboard and the look-up page stand

**The dashboard.** It is built in Power BI Desktop on the owner's computer, connected to
BigQuery. That work is done in another part of the owner's project and not in this
repository, so this page can only report where it stood on 30 Dec 2026. The dashboard had
six pages by then. Their figures had been compared with the saved result tables. Three of
the pages had not been looked at on screen in their newest form. On that day the owner set
the dashboard aside for now. It is not published, and this repository holds no picture of
it.

**What the dashboard may read.** Only small result tables. A dashboard file holds the data
that it has loaded, and whoever gets the file gets that data. So it never loads the
purchases, and it never loads the final list or the tables behind it. That rule was set
when the dashboard moved to Power BI, and it stands.

**The look-up page.** A page for the six example customers of stage 4, "Customer A" to
"Customer F", is built as well, outside this repository. It uses only what is already public
about them. It is not published. What a public look-up page may show of a single customer is
the owner's decision, and the owner has not decided it yet.

**What is not decided.** How the dashboard is shown in public, how it signs in to BigQuery
there, and how the figures on screen are checked once it is public. These wait until the
owner takes the dashboard up again.

**What the stage delivered without the dashboard.** A dashboard of this project shows
tables of totals, and those exist, with the pages of this repository that are written from
them: the findings of stage 1, the tests of the models, the customer groups, the lists of
products, the discount score, the totals of the final list and the table of the tests. The
dashboard is another way to look at them, and it brings no result of its own.

## What a marketing team can take from this

- **A list to read before the week.** It says who stands first in the order of likely
  buyers, what to show each customer, and for whom a discount might be worth a look.
- **A yes is a reason to look at a customer, and no instruction.** The score behind it
  missed one of its two pass lines. The size of a discount is a person's decision, and the
  list names none.
- **"How much is known" belongs next to every yes.** A yes that rests on three pieces is
  weaker than one that rests on thirty.
- **Nothing about the week of the list was checked.** What was checked are the 12 weeks
  before it, and one summer of a year that was no ordinary one.
- **The table of the tests is the page to read first.** It says in one place what the
  project could show and what it could not.

## Mistakes found on the way

**A sentence about cost was wrong.** The rules of step 5.2 said that loading the table of
the tests reads next to nothing in BigQuery. It reads 0.35 GiB at every build. Loading a
file is free, but each of the 36 checks is a query, and BigQuery counts at least 10 MB for
every query that reads a table, however small the table is. The decisions page says so
since the day it was noticed, and the comment in the job file was mended with the next
change to a job.

**The table of the tests was loaded before its trial on the sample had ended.** For a build
of the full tables the rule is to wait for that trial. This load was small and touched no
other table, and a page of the dashboard was waiting for it. The trial passed afterwards.
The decisions page tells it as it happened.

**A card to the owner was taken back.** The discount score had missed one of its two pass
lines, and the rules said that the owner is asked how to go on before the final list is
built. The owner was asked on a card, and the card was taken back a few minutes later,
because the first way on it was what the approved design does anyway and is easy to change
afterwards. The question was put again in the reports of two steps, in plain words. It is
still open.

**The first reading of the page of the list showed nothing to mend.** All five charts were
left as they were drawn.

## What was decided

| Decision | By |
| --- | --- |
| The project gets a final list, with one row for each customer | The owner, 28 Dec 2026 |
| The dashboard is built in Power BI and not as a small web app | The owner, 26 Dec 2026 |
| The dashboard loads only small result tables and never the purchases | Claude, 26 Dec 2026 |
| The week of the list is the first week after the data ends, so the list has no test | Claude, with the design that the owner approved |
| Both models learn once more before the list is made, by their unchanged recipes | Claude, the owner can change it |
| The list is built with the discount score as it was tested, and every place that shows a yes says what the test found | Claude, the owner can change it |
| The score, the answer and the note are worked out in a view and are not stored, so that another answer of the owner changes no list | Claude |
| The table of the tests is built without waiting for the owner's "next" | Claude, the owner was told at once |
| The voucher test gets a table of its own | Claude, by the rule that its data is kept apart |
| The dashboard is set aside for now | The owner, 30 Dec 2026 |

[The decisions page](../decisions.md#during-stage-5) has each of them with its reason.

## Where human judgement comes in

- **The owner decided what the stage is for.** The final list was the owner's idea: a
  dashboard of totals does not say what to do about a single customer.
- **A person reads the list.** The list orders, suggests and hints. It sends nothing, and it
  decides nothing.
- **A person decides on every discount.** The answer of the list is yes or no. Whether a
  customer with a yes gets a discount, and how large it is, is never worked out.
- **The owner decides what becomes public.** The list is not public. What a public look-up
  page may show is open, and so is how the dashboard is shown.
- **The owner decides what happens to the discount score.** Keep it and say what it missed,
  change it and test it again on other weeks, or leave out the yes or no. The list is built
  so that each of the three fits.

## What it cost

No money. The one build of the final list from the full data read 13.85 GiB in BigQuery, of
the 1,024 GiB that are free in a month. The list and the tables of its two jobs brought the
stored data to 8.57 GiB of the free 10 GiB. Since step 5.2 every build reads 0.35 GiB more,
for the checks of the table of the tests.

## What is still open

- **The discount score.** The owner was asked how to go on with a score that passed one of
  its two pass lines and missed the other. Until the owner answers, the list uses the score
  as it was tested.
- **The rule on small counts.** One count of the tables of the list can be worked out though
  no table shows it. The stricter rule waits for the owner.
- **The dashboard**, which the owner set aside, and with it the public look-up page and the
  check of the figures on screen.
- **The two later rows of the table of the tests are in BigQuery since 31 Dec 2026.** Code
  wrote the rows for the rule for vouchers and for the assistant on 30 Dec 2026, and
  BigQuery got them when the table was loaded again. So this point is no longer open.

## Words used in this stage

- **Final list**: one row for each customer for one week, with the three answers of the
  project next to each other.
- **Top tenth**: the tenth of the customers who stand first in the order of the purchase
  model.
- **Discount score**: a number from 0 to 100 that is high for a customer who seldom buys on
  their own and who bought at reduced prices before. It is no percentage of anything and
  never the chance that a discount works.
- **Note**: one of four short suggestions to the person who reads the list, which follow
  from the two parts of the score.
- **How much we know**: a word for how many pieces stand behind the second part of the
  score.
- **Look-up view**: a part of the list that a look-up page reads, such as the customers with
  a yes.
- **Table of totals**: a small table that counts customers and never shows one. Only such
  tables are public, apart from the two small tables of the six example customers of
  stage 4, who appear under neutral labels.
- **Seed**: dbt's word for a small file of the repository that is loaded into the warehouse
  as it is. The table of the tests is one.

## Next

Stage 6, automation and AI: a weekly run that plays the last weeks of the data again, a
weekly brief for the marketing team, and an assistant that turns a question into a query.
