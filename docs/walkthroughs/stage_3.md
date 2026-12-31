# Walkthrough of stage 3: who really needs a discount

Stage 2 said who is likely to buy in the coming week, and stage 4 said what to show them.
The third question of the project is the hardest one: who really needs a discount. A
discount that goes to a customer who would have bought anyway costs money and changes
nothing.

**H&M's data cannot answer that question.** It holds purchases and nothing else. It never
says who was offered a discount, so nothing in it can show what a discount changes. Stage 1
had already found that a reduced price cannot be read reliably from the prices either. So
this stage does three things in place of an answer. It reads out a real test that another
shop published, to show how the question is answered where it can be answered. It gives
H&M's own customers a careful hint, a discount score with a yes or a no, and tests what can
be tested about it. And it ends with the design of the test that a retailer would have to
run.

The stage was built after stage 4, because the owner of the project chose that order. Three
questions were put to a test in it. One passed with a caution, and two did not pass. This
page tells what was done, in the order it happened, and what it means.

**Nothing is sent to anybody.** The project has no customers. It reads the results that a
shop published about a past test of its own, and it writes a design on paper.

## The four steps

| Step | What it was | Finished |
| --- | --- | --- |
| 3.1 | The read-out of a real voucher test of another shop | 28 Dec 2026 |
| 3.3, first half | A discount score for H&M's customers, with a yes or a no, and its test | 28 Dec 2026 |
| 3.2 | A yes or no rule for vouchers, made from the voucher test and judged on its customers | 29 Dec 2026 |
| 3.3, second half | The one-page design of the test a retailer should run | 30 Dec 2026 |

The design had the steps in the order 3.1, 3.2, 3.3. On 28 Dec 2026 the owner asked for a
yes or a no for H&M's own customers, so the first half of step 3.3 was built right after
step 3.1. The final list of stage 5 came next, because it needs the score. Step 3.2 and the
second half of step 3.3 followed.

## What exists now

**A real test in the warehouse, kept apart.** The online shop Lazada once gave vouchers to
some of its customers by chance and published what happened, with the research paper
[DESCN](https://arxiv.org/abs/2207.09920) (KDD 2022). The part of the test in which chance
decided has 181,669 customers, and the part in which the shop chose has 926,669. Both are in
BigQuery, in a dataset of their own. No table joins them with a table of H&M, and a test
reads dbt's own list of what is built from what to make sure.

**A discount score for H&M's customers.** Every customer with a score of the purchase model
has a number from 0 to 100 for a week, a yes or a no from it, and one of four notes. The
score is no percentage of anything and never a chance. It was worked out for each of the 12
live weeks, to test it, and for the final list of stage 5.

**A way of making a yes or no rule from a real test.** A job lets models learn from three
quarters of the voucher test and score the fourth, four times over, so that every customer
is judged by models that had not seen them.

**The design of a test, on one page.** [The test a retailer should run](../retailer_test.md)
says who would be drawn, what would be counted, what would decide, and how small an effect
one week could find.

**15 more result tables**, 78 in all with the six of the final list: three of step 3.1, six
of the discount score and six of step 3.2. All fifteen hold totals only.
[result_tables.md](../result_tables.md) lists them.

**Four more pages.** [The voucher test](../voucher_test.md) is the page of step 3.1, with
four charts. [The discount score](../discount_score.md) is the page of the first half of
step 3.3, with five charts. [The yes or no rule for vouchers](../voucher_rule.md) is the
page of step 3.2, with six charts. The design of the test has no chart. Code writes all
four from the saved result tables. No number on them is typed by hand.

**855 data checks.** Stage 4 ended with 541. Step 3.1 added 40, the discount score 54 and
step 3.2 added 82. The others belong to stage 5.

## See it yourself

- **What a voucher did.** Open the page of [the voucher test](../voucher_test.md). The part
  "In short" has the two shares and the range of their difference.
- **The caution.** On the same page, the part "Step one of the check: are the two groups
  alike?" names the three facts that differ between the two groups by more than chance
  explains.
- **Where the discount score failed.** Open the page of
  [the discount score](../discount_score.md). The part "The test, week by week" shows both
  pass lines for each of the 12 weeks.
- **A simple order ahead of the rule.** Open the page of
  [the yes or no rule for vouchers](../voucher_rule.md). The part "The two other orders,
  next to the rule" sets the three orders side by side.
- **The test that is missing.** [The test a retailer should run](../retailer_test.md) is
  one page.
- **All tests of the project side by side.** [project_tests.md](../project_tests.md) has
  them, with the outcome of each.

## How the work was checked

A result about discounts is easy to get wrong. A shop's own choice of who got a voucher can
look like an effect. A model can be judged on the customers it learned from. A score can be
changed until it passes. Each of these was closed before a number was looked at.

- **The files were checked before they were loaded.** The job that fetches the voucher test
  compares the fingerprints of the archive and of its two files with the published ones,
  counts the four groups of each file and compares them with the authors' counts. Only then
  does it load anything. It prints counts only.
- **Only the part with a draw is called a test.** In the other part the shop chose who got
  a voucher. Its figures are shown next to the test, and its difference is never called an
  effect.
- **The balance comes first, twice.** Before a difference is read as the work of a voucher,
  a first step asks whether the two groups are alike. Step 3.1 asks it of the 83 facts of
  the files, and step 3.2 of the answer of the rule.
- **The rules came before the results, three times.** How each step reads its data and
  what its check asks was written down and pushed before a result was built from the real
  data. The commit history proves the order. No commit lies between the rules of a step and
  its one build.
- **Each of the three has a check that can fail, and two did.** Each page has a sentence
  for every outcome, and reports the one that came out.
- **No customer is judged by a model that had seen them.** The voucher test is cut into
  four quarters by a fixed draw. A test turns round the voucher and the answer of every
  customer of one quarter, and not one score of that quarter may change.
- **A fact that may have been measured afterwards is no input.** The models of step 3.2
  read 57 of the 83 facts. The 25 that differ between the two groups by more than chance
  are left out, because such a fact may have been measured after the vouchers went out.
- **The discount score does not look ahead.** Both of its parts use purchases before the
  first day of the week. A test removes every purchase from that day on, and no score of
  the week or of an earlier one may change. Another test makes the SQL look ahead on
  purpose, and the guards have to catch it.
- **Counted twice.** Every result table is worked out a second time in plain Python, from
  made-up rows that sit on each side of every limit. The ranges of steps 3.1 and 3.2 are
  worked out a second time with another program. The made-up rows feed no result.
- **The arithmetic of the design was tried on made-up draws.** The design says how small a
  rise a test could find. A test draws made-up tests with a rise of exactly that size and
  makes sure that the range of step 3.1 finds it about four times of five.
- **No small count is shown.** No table, chart or log shows a count of 1 to 9 customers.
  Three counts that could be worked out from the tables of the score and of the final list
  are written nowhere.
- **The pages cannot drift from the tables.** A test writes each page once more and
  compares. This walkthrough is typed by hand, so tests make sure that each of its figures
  stands on another page as well, and that it gives the verdicts of the saved tables.

## Step 3.1: the read-out of the voucher test

**The question.** In a real test, did a voucher raise the response?

**What was done.** The part of the test in which chance decided was read out group by
group: how many customers had a voucher, how many responded, and the range in which the
true share lies with 95 percent confidence. No model was built.

**The voucher raised the response.** One caution goes with it. 3.70% of the 94,682
customers with a voucher responded, and 3.33% of the 86,987 customers without one. The
difference is 0.37 percentage points, and its range runs from 0.20 to 0.54, so the whole
range lies above zero. In none of the 83 facts do the two groups differ by more than the
line of the check.

**The caution.** Three facts differ between the two groups by more than chance explains if
every row is a customer of its own. Three readings are left, and the files cannot tell them
apart: such a fact was measured after the vouchers went out, or the two groups are not what
chance alone gives, or one customer stands in many rows. The page was given this caution
after its first reading, and it says so.

**What it means.** The rise is small. About 90 of 100 customers who responded with a
voucher would have responded without one. So a voucher for everybody mostly reaches
customers who respond anyway, which is the reason for a yes or no rule. In the part of the
test in which the shop chose, 5.66% of the customers with a voucher responded and 0.94% of
those without. That gap is about 13 times the gap of the test, and the page does not call
it an effect: where the shop chose, the gap holds both the choice and the voucher, and
nothing can pull the two apart afterwards.

**What it does not say.** The test is about the customers of an online shop in Southeast
Asia. It proves the method and says nothing about H&M's customers. Nobody outside that shop
knows what counted as a response, how large a voucher was or when the test ran.

## Step 3.3, first half: a discount score for H&M's customers

**The question.** The owner asked on 28 Dec 2026 why a customer of H&M cannot have a yes or
a no from H&M's own data, with a score next to it, so that a person can decide about a
discount by hand. The step builds that, and asks whether the score holds what it promises.

**What was done.** The score has two parts. Part 1 says how unlikely a customer is to buy
in the week on their own, by the order of the purchase model. Part 2 says how much of what
they bought in the 52 weeks before was bought at a reduced price. The score is the two
parts multiplied and divided by 100, and the answer is yes, "give a discount", from a score
of 50 on. The test has two pass lines, each for a week of the 12 live weeks. "Bought
anyway": a smaller share of the customers with a yes bought in the week than of all scored
customers. "Reduced share later": the customers with a yes who bought paid a reduced price
for a larger share of their pieces than the customers with a no who bought. Each line has
to hold in at least 10 of the 12 weeks.

**The discount score does not pass its test.** It passed one of its two pass lines and
missed the other. The first holds in 12 of the 12 weeks: over all weeks together, 1.3% of
the customers with a yes bought in their week, against 7.0% of all scored customers. The
second holds in 8 of the 12 weeks, and at least 10 were asked for. Over all weeks together,
42.6% of the pieces that customers with a yes bought were reduced, against 38.5% of the
pieces of the customers with a no.

**What it means.** A yes says reliably that a customer seldom buys on their own. It does
not say reliably that the customer buys at reduced prices when they buy. So a yes is a hint
for a person of the marketing team to look at a customer, and no finding that a discount is
needed. 4.5% of the scores are a yes, and in the week from 1 Jul 2020, 88.3% of the
customers with a yes were in the group "Slipping away".

**A simple rule did better on the line that failed.** "Part 2 alone" picks as many
customers as the score, by part 2 only. Its customers paid a reduced price for 72.6% of
their pieces. But 13.9% of them bought in their week, so the simple rule picks customers
who buy anyway. One reading of that, which was not looked into: customers who bought at
reduced prices before go on doing so, and the score loses most of that by asking for an
unlikely buyer as well.

**What it does not say.** The score is not the chance that a discount works. "Reduced" is a
guess: the check of stage 1 said that a reduced price cannot be read reliably from the
prices. The second pass line rests on few customers, because few customers with a yes buy.
And the live weeks are one summer of a year that was no ordinary one.

## Step 3.2: a yes or no rule for vouchers

**The question.** Can a rule find the customers for whom a voucher does more, so that
vouchers can be saved without losing the responses?

**What was done.** Every customer of the test got a score from two models that had not seen
them: one of who responds with a voucher, one of who responds without, and the score is the
first chance minus the second. The upper half of each quarter gets a yes. The check has two
steps. First, the answer of the rule may not hang together with who got a voucher. Then,
the effect of the voucher among the customers with a yes, minus the effect among those with
a no, has to lie above zero with its whole 95 percent range.

**The test cannot tell the rule from a random choice.** A caution goes with it. Among the
90,835 customers with a yes, 4.12% responded with a voucher and 3.69% without one, a
difference of 0.42 percentage points. Among the 90,834 customers with a no it was 3.29% and
2.94%, a difference of 0.35 points. The figure of the check is 0.07 percentage points, and
its range runs from below zero to above it. That is not the same as "the rule does not
work": the rules had called this verdict likely before any result, because the whole effect
of the voucher is small. The caution: the share of customers with a yes is 49.22% among the
customers with a voucher and 50.84% among those without, which is within the line of the
check and still more than chance gives.

**The simple order came out ahead of the rule.** "Likely to respond" is the order of a shop
without a test: who responds at all. For it the figure of the check is 0.36 percentage
points, with a range that lies above zero. It keeps 75.3% of the extra responses that
vouchers bring, where the rule keeps 54.7% and customers picked by chance would keep 50.0%
on average. The verdict of the step stays the one of the rule, which was named before any
result: an order that is picked afterwards because it looks best was chosen on the result.

**What it means.** The rule saves 50.0% of the vouchers and keeps 95.3% of the responses.
That second figure flatters every rule, because 89.6% of the responses come without any
voucher. The honest figure is the share of the extra responses, and there the test cannot
tell the rule from chance. The step proves a method: how a rule is made from a real test
and judged on customers that its models had not seen. It does not prove that the rule
works.

**What it does not say.** Nothing about H&M's customers. The 57 facts have no names, so
nobody can say what kind of customer gets a yes. And a yes or no is judged for groups,
never for a single customer.

## Step 3.3, second half: the test a retailer should run

**The question.** If the data cannot say what a discount changes, what would?

**What was done.** [One page](../retailer_test.md) describes the test. Before the draw, the
list of the week and each yes or no are fixed. Then chance alone decides, inside each
answer: one in two of the customers with a yes is offered a discount, and one in ten of
those with a no. The others are held back and get no offer. What is counted is whether a
customer bought at least one piece in the week, and everybody who was drawn counts. The
page names no size of a discount: a person decides that.

**Two questions, fixed in advance.** Does the offer bring in customers with a yes? And is a
discount better spent on a yes than on a no? The second is asked in proportion: of 100
customers who bought with the offer, how many would have bought without it. That is a
lesson of step 3.2. The customers with a no buy 5.7 times as often on their own, so a
comparison in percentage points would favour them even if each discount did the same work.

**How small an effect one week could find.** With the customers of the final list as a
stand-in, 37,400 customers have a yes, so 18,700 would be offered the discount and 18,700
held back. Of customers with a yes, 1.3% bought in their week over the live weeks. With
these figures one week would find a rise of 0.35 points, which is 27% more buyers, in four
of five such tests. A smaller rise would mostly go unseen. Among the customers with a no,
where 7.3% bought in their week, the test would find 3.5% more buyers.

**What it means.** The side with a yes is the weak one. Few of its customers buy in a week,
so even a test with every customer of the list sees only a large effect. A retailer would
need more customers with a yes, or a longer test. That is worth knowing before a test is
run, and it is the same lesson as in step 3.2, where 181,669 customers were not enough to
judge a rule.

**What it does not say.** The step brings no result. Its figures are arithmetic on figures
that earlier pages show, with H&M's customers of 2020 as stand-ins. The project runs no
test, and a rise in buyers would be no gain by itself: whether an offer pays is counted in
a retailer's own money.

## What a marketing team can take from this

- **A voucher for everybody mostly reaches customers who respond anyway.** In the real
  test, about 90 of 100 customers who responded with a voucher would have responded without
  one.
- **Who a shop chose says nothing about what a voucher does.** Where the shop picked the
  customers, the two groups lay about 13 times as far apart as in the test.
- **A yes of the discount score means "seldom buys on their own".** That part is reliable.
  It is a reason for a person to look at a customer. It is no proof that a discount is
  needed, and nothing in this data can show that a discount works.
- **Try the simple order first.** In the real test, an order by who responds at all came
  out ahead of a rule built from two models.
- **Only a draw can show what a discount changes, and the draw has to be large.** The page
  of the design says who would be drawn, and how small an effect one week could find.

## Mistakes found on the way

The code of each page was pushed before any result was printed, so that no sentence could
be bent to suit the result. Of the three pages with a result, the first reading of two
showed something to mend. Three more things went wrong around the work, and they are told
here as well.

- **The test that the design first named could not be used.** The design had named a coupon
  test for this stage. Its authors had withdrawn public access to the files, and nothing
  was downloaded. The owner chose the voucher test in its place on 28 Dec 2026.
- **A caution that the page of step 3.1 lacked.** The page said how many facts differ
  between the two groups by more than chance. It did not say how far single facts lie from
  zero. The caution was added in three places, each marked as added after the result was
  known. It changes no rule, range, figure, check or verdict.
- **Two sentences of the page of step 3.2 said more than the tables do.** One said, for
  every outcome, that who got a voucher has nothing to do with the answer of the rule,
  though the first step of the check had found that the two hang together by more than
  chance gives. The other said that an order by who responds does not say where a voucher
  adds a response, though that order had come out ahead. Code now writes both by what the
  tables say.
- **A card that was taken back.** When the discount score missed its second pass line, the
  owner was asked on a card how to go on. The card was taken back a few minutes later: the
  first of its three ways changes nothing and is easy to change afterwards. The question is
  still open, and the reports of the steps ask it in plain words.
- **Tests that failed around midnight.** Ten tests of stage 2 compared a date that a job
  had written with today's date. They failed once, when the tests ran across midnight of
  world time. The tests were mended, and the commit that mended them says how. No result
  was touched.

The mends of the two pages have tests that hold them in place.
[decisions.md](../decisions.md#during-stage-3) lists them, as it lists everything that was
changed after a result was known.

## What was decided

- **The voucher test is the real test behind the discount question.** The owner chose it on
  28 Dec 2026, on a card, in place of the coupon test. The choice is also the owner's
  permission to fetch one file, the authors' archive, in one job on GitHub.
- **Nothing is ever sent to anybody.** The owner said it on 26 Dec and again on 28 Dec
  2026. Every page is worded so that it cannot be read as a plan to send something.
- **H&M's own customers get a discount score, and a yes or a no from it.** The owner
  decided it on 28 Dec 2026. It takes the place of the markdown habit of the design, which
  stage 1 had ruled out.
- **The answer is yes or no, never an amount.** The size of a discount is always a person's
  decision, and no page works one out.
- **The score stays as it was tested.** It missed a pass line, and it was not changed to
  make it pass: a changed score would be fitted to weeks whose results are known. Every
  page that shows the score says what it missed.
- **Four quarters in place of one cut.** The plan that the owner saw spoke of one cut of
  the voucher test into customers to learn from and customers to judge on. Step 3.2 cut it
  into four quarters, so that every customer is judged. The owner was told and can ask for
  the one cut.
- **The line between yes and no for vouchers is the half.** It is the line of the check.
  Moving it is the owner's decision.
- **The rule of step 3.2 keeps its name.** A simple order came out ahead of it. Naming that
  order the rule afterwards would be a choice made on the result.
- **The design of the test compares in proportion**, and it draws one in two of the
  customers with a yes and one in ten of those with a no. These are readings of the
  design's half line, and the owner can change them.

[decisions.md](../decisions.md#during-stage-3) has every decision of the stage with its
reason.

## Where human judgement comes in

A library can fit an uplift model in a few lines. It cannot say whether the question can be
answered at all. In this stage that was the analyst's part:

- Seeing that H&M's data cannot say what a discount changes, and saying so, before building
  anything that looks like an answer.
- Finding a real test with a draw, reading only the part with the draw as a test, and
  keeping another company's data apart from H&M's customers.
- Asking first whether the two groups of a test are alike, and adding a caution when a
  closer look showed something that the rule had not foreseen.
- Writing down pass lines that can fail, and reporting two failures as plainly as a pass.
- Setting a simple order next to the model, and saying that it came out ahead.
- Not changing a score, a line or the name of a rule after the result was known.
- Turning the failures into the design of the test that would settle the question, and
  working out beforehand how small an effect such a test could see.

## What it cost

Nothing. Everything in BigQuery takes 8.63 GiB of the 10 GiB that are stored for free. The
two tables of the voucher test take 125.7 MiB of that. The job "Build the discount tables"
reads 2.14 GiB and "Build the discount score" 10.1 GiB, of the 1,024 GiB that BigQuery
reads for free in a month. The last step read nothing: it changed pages, tests and the code
of one page.

## What is still open

- **The row of step 3.2 is in BigQuery since 31 Dec 2026.** Code wrote the row of the
  test of step 3.2 in the table of all tests on 30 Dec 2026. By the rule that was set in
  advance its outcome is "failed". BigQuery got the row when the table was loaded again.
  So this point is no longer open.
- **How to go on with the discount score.** It passed one pass line and missed the other.
  The owner can keep it as it is with what it missed said next to it, have it changed and
  tested again on other weeks, or leave out the yes or no. Until the owner answers, it
  stays as it was tested.
- **What the owner can change in step 3.2.** The line between yes and no, the one cut in
  place of four quarters, and whether another order becomes the rule, which would need
  customers that no order was tried on.
- **What the owner can change in the design of the test.** The two questions, the two
  shares of the draw, the week, what is counted, and whether the comparison is made in
  proportion.
- **Carried over from the earlier stages.** The stricter rule on small counts. Whether less
  should be shown of the example customers of stage 4. And the free trial: before about
  24 Mar 2027 the owner activates the full Google Cloud account and then sets the daily
  limit on queries.

## Words used in this stage

| Word | What it means here |
| --- | --- |
| Voucher test | The published results of a past test of the online shop Lazada, in which chance decided who got a voucher |
| Random part | The part of the voucher test in which chance decided. Only this part is read as a test |
| Targeted part | The part in which the shop chose who got a voucher. It is shown next to the test and decides nothing |
| Response | What the shop counted as a customer answering. Nobody outside the shop knows what it was |
| Effect | The share who responded with a voucher, minus the share without one, where chance decided who got one |
| Range | The stretch in which the true figure lies with 95 percent confidence |
| Balance | Whether the two groups of a test are alike in what is known about their customers |
| Standard error | How far a figure moves by chance alone from one draw to the next |
| Fact | One of the 83 columns that the files of the voucher test hold about a customer. They have no names |
| Quarter | One of four parts of the voucher test. Each is scored by models that learned from the other three |
| Rule | A way of giving each customer a yes or a no. In step 3.2 it is "Two models" |
| Simple order | The customers put in order by who responds at all, without asking what a voucher adds |
| Discount score | A number from 0 to 100 for one customer of H&M and one week. It is no percentage and no chance |
| Part 1, part 2 | The two halves of the score: unlikely to buy on their own, and bought at reduced prices before |
| Pass line | One thing that had to hold for the score to pass its test, written down before the result |
| Held back | Customers of a test who get no offer. The offered customers are compared with them |
| Stand-in | A figure of H&M's data that the design uses where a retailer would put its own |
| Live weeks | The last 12 weeks of the data, 1 Jul to 22 Sep 2020 |

## Next

The owner chooses. Stage 3 is finished. The one row of step 3.2, which had waited for
January, is in BigQuery since 31 Dec 2026. When this walkthrough was written, the plan
still held the pages of the dashboard in Power BI with the look-up page, the weekly job
with its brief and the ask-the-data assistant of stage 6, and the case study of stage 7.
The walkthroughs of [stage 5](stage_5.md), [stage 6](stage_6.md) and [stage 7](stage_7.md)
say what became of each.
