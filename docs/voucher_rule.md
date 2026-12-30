# Who gets a voucher: a yes or no rule, tried on a real test

<!-- This page is written by src/retail/reports/voucher_rule_page.py from the saved
     result tables. Change that file and run it again. Do not change this page by hand. -->

Stage 3 of this project asks who really needs a discount. A shop cannot read that from its sales: a
customer who bought with a voucher might have bought without one, and no list of purchases shows
which. Only a test can show it. H&M's data holds no such test, so the project reads the published
results of one that another shop ran. Lazada, an online shop in Southeast Asia, once gave vouchers
to some of its customers by chance, and what happened was published together with the research paper
[DESCN (Zhong and others, KDD 2022)](https://arxiv.org/abs/2207.09920).

[Step 3.1](voucher_test.md) read that test out. For all customers of the test taken together, the
share who responded was 0.37 percentage points higher with a voucher than without one, with a range
from 0.20 to 0.54 percentage points. That is one average over everybody. A voucher can do much for
some customers and nothing for others, and a shop that gives one to everybody also gives one to the
many who respond anyway. This page is step 3.2. It asks the next question: can a rule tell in
advance for which customers a voucher does more, so that the others need none?

The answer of such a rule is a yes or a no for each customer: "Give a discount" or "No discount
needed". In this shop a discount is a voucher. The rule is learned from the test and judged on the
test, in a way that never judges a customer by a model that had seen them.

The project sends nothing to anybody. No voucher, no e-mail and no message goes out. It only reads
results that a shop published about a past test of its own. This is a personal project. Neither
Lazada nor H&M has a part in it, and the voucher test is kept apart from H&M's data: it proves the
method, and it says nothing about H&M's customers.

## In short

- **The test cannot tell the rule from a random choice.** Among the 90,835 customers with a yes,
  4.12% responded with a voucher and 3.69% without one: a difference of 0.42 percentage points.
  Among the 90,834 customers with a no it was 3.29% and 2.94%: a difference of 0.35 points. The
  first difference minus the second is 0.07 percentage points, and with 95 percent confidence the
  true figure lies in the range from −0.27 to 0.41. That range holds zero, so the test cannot tell
  the two halves apart. It does not say that the rule does not work. The rules of the step had said
  before any result that this test is small for the question, and that this was the likely outcome.
- **A caution goes with that.** The share of customers with a yes is 49.22% among the customers with
  a voucher and 50.84% among those without. The two differ by 6.90 standard errors, where chance
  alone stays within 1.96 in 95 of 100 draws. The line of the check, 0.1, is not crossed. But the
  answer hangs together with who got a voucher by more than chance gives, and the figures of step
  two are less sure for it.
- **What the rule saves and keeps.** The rule gives a voucher only to the customers with a yes, so
  it saves 50.0% of the vouchers. As far as the test can say, 3.71% of all customers respond if
  everybody gets a voucher, 3.53% with the rule and 3.32% if nobody gets one. So the rule keeps
  95.3% of the responses. That figure flatters every rule, because most customers who respond do so
  without a voucher. Of the extra responses that vouchers bring, the rule keeps 54.7%, where
  customers picked by chance would keep 50.0% on average. By the check above, the test cannot tell
  that gap from chance.
- **Two more orders stand next to the rule, and they decide nothing.** For "X-learner", the second
  way of learning that the design names, the figure of the check is 0.15 percentage points, with a
  range from −0.19 to 0.48 percentage points that holds zero. For "Likely to respond", the simple
  order of a shop without a test: who responds at all, the figure of the check is 0.36 percentage
  points, with a range from 0.02 to 0.70 percentage points that lies above zero. By the figure of
  the check, the simple order "Likely to respond" lies ahead of the rule of the step: 0.36 against
  0.07 percentage points. All orders are tried on the same customers, and this step has no range for
  the gap between two orders, so nothing here says whether that gap is more than chance. The verdict
  of the step comes from "Two models" alone. It was named as the rule of the step before any result,
  and an order that is picked afterwards because it looks best was chosen on the result.
- **Two second looks at the caution of step 3.1.** Among customers who are alike in the three facts
  that lay furthest out in step 3.1, the voucher made a difference of 0.30 percentage points, with a
  range from 0.13 to 0.47 percentage points. For all customers of the test together it is 0.37, with
  a range from 0.20 to 0.54 percentage points. 3,427 of the 181,669 customers of the test, 1.9%, are
  written exactly like at least one other customer in all 83 facts. Neither look decides anything,
  and no range on this page is corrected with it.
- **What this proves, and what it does not.** The test is about the customers of an online shop in
  Southeast Asia, and the facts about them have no names. So this page proves a method: how a yes or
  no rule for discounts is made from a test, and how it is judged on customers that its models did
  not see. It says nothing about H&M's customers, and nobody can say what kind of customer gets a
  yes. The answer is judged for groups of customers and never for a single one. Nothing is counted
  in money.

## The rules were written first

Who is judged, how the test is cut into quarters, which facts a model may read, the rule of the step
and its settings, the line between yes and no, the two steps of the check and every other read-out
of this page were written down before a model had learned from the test and before any customer of
the test had a score: on [the decisions page](decisions.md#during-stage-3), under "Step 3.2", and in
the code of [this
commit](https://github.com/msaiabhinav/Shopper-Recommendation/commit/2235f4c8e7e78c6e14a56b1a798f3da1165d9112).
After that commit the job ran and the tables were built for the first time, in [these
checks](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52620971379), into the
datasets that the project uses for trials. The voucher test is small, so it has no tenth of its own:
the trial learned from all of it, and its tables hold what the real ones hold, or nearly so. Its log
shows counts and times only, the check of the result tables prints no number, and nobody looked at
those tables. Then the tables were built once in `reporting`, in [this
run](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52626438178). No rule,
setting, line or read-out was changed because of a result.

**One outcome was called likely before any result: that the test cannot tell.** The whole effect of
the voucher is 0.37 percentage points ([step 3.1](voucher_test.md)). The rule cuts the customers
into two halves, and the check asks whether the voucher did more in the one than in the other.
Roughly, and worked out from the four counts that the authors publish: chance alone moves the
difference between two such halves by about 0.34 percentage points to either side. So the check can
only be passed if the half with a yes carries about 73% or more of everything that the voucher did.
The rules said this in advance, in rougher words ("roughly three quarters or more"). They also said
that a rule which is right, but less sharp than that, ends with "The test cannot tell the rule from
a random choice", and that this would mean that the test is too small to show it.

The code that writes this page was pushed before any result was printed as well, in [this
commit](https://github.com/msaiabhinav/Shopper-Recommendation/commit/6bfde9465cd81cde695f200591c2b0810e93571b).
It has a sentence for every outcome, and tests write the page from made-up tables for each of them.
This paragraph was added afterwards, because a commit cannot name itself. Whatever else was changed
on this page after the result was known is listed on [the decisions page](decisions.md), under "What
happened when the rule for vouchers was tried".

## How the rule is made

A rule is learned from the test and judged on the test. That is fair only if no customer is judged
by a model that had seen them. This is how the step makes sure of it.

- **Who is judged.** Every customer of the random part of the test, the part in which chance decided
  who got a voucher. One row of the file counts as one customer, as in [step 3.1](voucher_test.md).
  The part in which the shop chose who got a voucher is not used.
- **Four quarters.** A fixed draw cuts the test into four parts. It goes by the 83 facts of a
  customer as the file writes them, and reads neither the voucher nor the response. Customers who
  are written alike share a quarter. Each quarter is scored by models that learned from the other
  three, so every customer gets a score, and no score comes from a model that had seen the customer.
- **57 of the 83 facts.** A model may not read the fact that has one value only, nor the 25 facts
  that differ between the customers with a voucher and those without by more than 1.96 standard
  errors in step 3.1. Such a fact may have been measured after the vouchers went out, and a model
  that reads it would look ahead.
- **The rule of the step: "Two models".** One model learns who responds among the customers who got
  a voucher. A second one learns who responds among the customers who got none. The score of a
  customer is the chance that the first model gives them, minus the chance that the second gives
  them: what a voucher adds for this customer, as far as the two models can tell. Every model is
  LightGBM with settings that were fixed in advance: 200 trees, 15 leaves, a learning rate of 0.05,
  at least 200 customers in a leaf, 0.8 of the rows and 0.8 of the inputs for each tree, and the
  seed 20261229. Nothing is tuned, and no model is chosen among candidates.
- **The answer.** Inside each quarter the customers stand in the order of their score, the highest
  first, and are cut into ten tenths by place. The answer is yes, "Give a discount", in the tenths 1
  to 5, and no, "No discount needed", in the others. In this shop a discount is a voucher. The
  answer is never a percentage and never an amount.
- **Two more orders, which decide nothing.** "X-learner" is the second way of learning that the
  design names: it starts from the two models and lets two more learn what each customer did, minus
  what the model of the other group expects of them. "Likely to respond" is one model of who
  responds at all, whether they got a voucher or not. It says nothing about what a voucher adds, and
  it is what a shop without a test would go by. Both get the same answer, the same tables and the
  same figures as the rule.

| The run of the job |  |
| --- | ---: |
| Customers of the random part, who all got their scores | 181,669 |
| Quarters | 4 |
| Customers in the smallest quarter | 45,308 |
| Customers in the largest quarter | 45,528 |
| Facts that a model may read, of the 83 | 57 |
| Trees of a model | 200 |
| Leaves of a tree, at most | 15 |
| Day of the run, in world time | 29 Dec 2026 |

The scores are an order and no chance: the four quarters are scored by four sets of models, so a
customer is only ever set against the other customers of their own quarter.

The numbers: [voucher_rule_model.csv](../reports/voucher_rule/voucher_rule_model.csv). The SQL:
[voucher_rule_model.sql](../dbt/models/reporting/voucher_rule_model.sql).

## Step one of the check: does the answer hang together with who got a voucher?

Chance decided who got a voucher, long before any rule. The answer of the rule comes from facts
about a customer alone. So the share of customers with a yes should be the same among the customers
with a voucher and among those without, apart from chance. If it is not, the customers with a yes
who got a voucher differ from the customers with a yes who got none in more than the voucher, and
their difference is no longer the work of the voucher alone. Leaving out the 25 facts that differed
in step 3.1 is meant to prevent that, and this step shows whether it did.

| Order | Share with a yes among the customers with a voucher | Share with a yes among those without | Standardised difference | Difference in standard errors |
| --- | ---: | ---: | ---: | ---: |
| Two models: the rule of the step | 49.22% | 50.84% | −0.032 | −6.90 |
| X-learner | 49.47% | 50.58% | −0.022 | −4.71 |
| Likely to respond | 50.17% | 49.81% | 0.007 | +1.53 |

The line of the check is 0.1 in either direction, measured as in step 3.1: the difference of the two
shares, divided by how far such a share spreads. Here the line is crossed if the two shares lie more
than about 5.0 percentage points apart. For the rule of the step the measure is −0.032.

**Step one: the line is not crossed. The answer of the rule does not hang together with who got a
voucher beyond the line.**

The last column has a rule of its own, fixed before the result. With so many customers the line of
0.1 is far away, so it catches a rule that is broken and not one that is doubtful. The last column
does that: it is the difference of the two shares, divided by its standard error, and chance alone
keeps it within 1.96 in 95 of 100 draws. For the rule of the step it is 6.90 standard errors, which
is beyond that.

**So a caution is written.** The share of customers with a yes is 49.22% among the customers with a
voucher and 50.84% among those without. The two differ by 6.90 standard errors, where chance alone
stays within 1.96 in 95 of 100 draws. The line of the check, 0.1, is not crossed. But the answer
hangs together with who got a voucher by more than chance gives, and the figures of step two are
less sure for it.

For "Likely to respond" the two shares lie within 1.96 standard errors of each other. For
"X-learner" they lie further apart than that, so the figures of that order are less sure as well.

The numbers: [voucher_rule_check.csv](../reports/voucher_rule/voucher_rule_check.csv). The SQL:
[voucher_rule_check.sql](../dbt/models/reporting/voucher_rule_check.sql).

## The customers with a yes and the customers with a no

The rule "Two models" says yes to the upper half of each quarter and no to the lower half. Whether a
customer really got a voucher was decided by chance, so it should have nothing to do with the
answer. Step one found that the two hang together by more than chance gives, though by less than the
line. Each answer holds customers who got a voucher and customers who got none, and the difference
between their shares who responded is read as what a voucher did for the customers with that answer.
The caution of step one goes with that reading.

| Answer of the rule | Customers | Of them with a voucher | Of those responded | Without a voucher | Of those responded |
| --- | ---: | ---: | ---: | ---: | ---: |
| Yes: Give a discount | 90,835 | 46,607 | 1,919 | 44,228 | 1,634 |
| No: No discount needed | 90,834 | 48,075 | 1,584 | 42,759 | 1,259 |

| Answer | Responded with a voucher | Range (95 percent) | Responded without | Range (95 percent) | Difference in points | Range (95 percent) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Yes | 4.12% | 3.94% to 4.30% | 3.69% | 3.52% to 3.87% | 0.42 | 0.17 to 0.67 |
| No | 3.29% | 3.14% to 3.46% | 2.94% | 2.79% to 3.11% | 0.35 | 0.12 to 0.58 |

![Two rows on a scale of percentage points that holds zero: what a voucher did for the customers with a yes and for the customers with a no. Each is a dot on a line, which is its range. A dashed line stands at zero.](../reports/voucher_rule/charts/the_voucher_by_answer.png)

For the customers with a yes the difference is 0.42 percentage points, and its range runs from 0.17
to 0.67 percentage points: it lies above zero. For the customers with a no the difference is 0.35
percentage points, and its range runs from 0.12 to 0.58 percentage points: it lies above zero. The
ranges are the ones of step 3.1: Wilson's for a share and Newcombe's for a difference. They take
every row of the file for a customer of their own.

The numbers: [voucher_rule.csv](../reports/voucher_rule/voucher_rule.csv). The SQL:
[voucher_rule.sql](../dbt/models/reporting/voucher_rule.sql).

## Step two of the check: does a voucher do more for the customers with a yes?

The figure of the check is the difference of the two differences: what a voucher did for the
customers with a yes, minus what it did for the customers with a no. If the rule were a random
choice, the voucher would do the same in both halves, apart from chance, and the figure would lie
around zero. Its range puts the two ranges of the last table together by squaring and adding, the
way Newcombe's range itself puts the ranges of two shares together. The rule was set in advance: the
rule finds the customers for whom a voucher does more if the whole 95 percent range lies above zero.

The figure is 0.07 percentage points. Its range runs from −0.27 to 0.41 percentage points.

![Three rows on a scale of percentage points that holds zero, one for each order of the customers: what a voucher did with a yes minus what it did with a no. Each is a dot on a line, which is its range. A dashed line stands at zero, where a voucher does the same with a yes and with a no.](../reports/voucher_rule/charts/yes_against_no.png)

**Step two: the range holds zero. The test cannot tell the rule from a random choice.** That is not
the same as "the rule does not work". A test can be too small to show what a rule does, and the
rules of the step had said in advance that this one is small for the question.

The caution of step one goes with this verdict: the answer hangs together with who got a voucher by
more than chance gives, though by less than the line.

The chart shows the two other orders as well. They are read in their own part further down, and they
decide nothing.

The numbers: [voucher_rule_check.csv](../reports/voucher_rule/voucher_rule_check.csv). The SQL:
[voucher_rule_check.sql](../dbt/models/reporting/voucher_rule_check.sql).

## What the rule saves and keeps

The design asks what the rule keeps and what it saves, against a voucher for everybody. The test
lets three ways of handing out vouchers be set next to each other. Each is the share of all
customers of the test who respond, worked out from the two answers of the last part.

- **A voucher for everybody.** The customers of each answer respond as those of them did who got a
  voucher.
- **The rule.** The customers with a yes respond as those of them did who got a voucher, and the
  customers with a no as those of them did who got none.
- **No vouchers.** The customers of each answer respond as those of them did who got none.

| Who gets a voucher | Share of the customers who get one | Share of all customers who respond |
| --- | ---: | ---: |
| A voucher for everybody | 100.0% | 3.71% |
| The rule: a voucher only with a yes | 50.0% | 3.53% |
| No vouchers | 0.0% | 3.32% |

![Three rows on a scale that starts at zero: the share of all customers of the test who respond if everybody gets a voucher, if only the customers with a yes get one, and if nobody gets one.](../reports/voucher_rule/charts/three_ways_to_hand_out_vouchers.png)

The rule saves 50.0% of the vouchers: the customers with a no, as a share of all customers. It keeps
95.3% of the responses: the second row divided by the first. Said in customers and not in shares:
for every 1,000 customers of the test the rule hands out 500 vouchers fewer than a voucher for
everybody, and 1.8 responses fewer come in.

The responses kept flatter every rule. 89.6% of the responses come without any voucher: the last row
divided by the first. So even a rule that gives nobody a voucher keeps that much. The page shows the
extra responses kept as well, which count only what vouchers add. A voucher for everybody adds 0.39
percentage points to no vouchers at all. The rule adds 0.21 points, which is 54.7% of that.

Customers picked by chance would keep as large a share of the extra responses as their share of all
customers, on average: 50.0%. The rule keeps more than that. By the check above, the test cannot
tell that gap from chance.

None of these figures has a range of its own. They are built from the two differences of the last
part and are no more sure than those.

The numbers: [voucher_rule_check.csv](../reports/voucher_rule/voucher_rule_check.csv). The SQL:
[voucher_rule_check.sql](../dbt/models/reporting/voucher_rule_check.sql).

## Tenth by tenth: where another line would lie

The half is a line for the check. Where the line between yes and no lies in a shop is left to the
owner of the project by the design, from numbers that show vouchers saved against responses kept.
This part holds those numbers: the customers of the test tenth by tenth, in the order of the rule
"Two models", and what each of the nine possible lines would save and keep. Tenth 1 holds the
customers with the highest scores of each quarter.

| Tenth | Answer at the half | Customers | Responded with a voucher | Responded without | Difference in points | Range (95 percent) |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 1 | Yes | 18,168 | 9.77% | 8.69% | 1.08 | 0.23 to 1.92 |
| 2 | Yes | 18,167 | 4.55% | 4.12% | 0.43 | −0.16 to 1.03 |
| 3 | Yes | 18,168 | 3.14% | 2.53% | 0.61 | 0.13 to 1.10 |
| 4 | Yes | 18,167 | 1.93% | 1.62% | 0.31 | −0.08 to 0.70 |
| 5 | Yes | 18,165 | 1.43% | 1.28% | 0.15 | −0.19 to 0.49 |
| 6 | No | 18,168 | 1.32% | 1.12% | 0.19 | −0.13 to 0.51 |
| 7 | No | 18,167 | 1.38% | 1.26% | 0.12 | −0.22 to 0.45 |
| 8 | No | 18,168 | 1.89% | 1.69% | 0.20 | −0.19 to 0.59 |
| 9 | No | 18,167 | 3.41% | 3.10% | 0.30 | −0.22 to 0.82 |
| 10 | No | 18,164 | 8.30% | 7.75% | 0.56 | −0.24 to 1.35 |

![Ten rows on a scale of percentage points that holds zero, one for each tenth of the order of the rule: what a voucher did in that tenth. Each is a dot on a line, which is its range. A dashed line stands at zero, and a thin line divides the tenths with a yes from those with a no.](../reports/voucher_rule/charts/the_voucher_by_tenth.png)

Of the ten ranges, eight hold zero. A single tenth is a small test of its own, so its difference
moves a lot by chance, and this page draws no conclusion from a single tenth. The ranges of the
tenths are worked out by this page from the counts of the table, with the formula of step 3.1.

**What each line would save and keep.** A line says yes to the first so many tenths of each quarter
and no to the others. Its figures are worked out as those of the rule are: the customers above the
line are taken together, and so are those below it.

| Yes for the first ... tenths | Vouchers saved | Share of all customers who respond | Responses kept | Extra responses kept | Customers picked by chance would keep |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 | 90.0% | 3.40% | 91.3% | 24.8% | 10.0% |
| 2 | 80.0% | 3.44% | 92.3% | 31.7% | 20.0% |
| 3 | 70.0% | 3.49% | 93.9% | 45.5% | 30.0% |
| 4 | 60.0% | 3.52% | 94.8% | 52.0% | 40.0% |
| 5: the line of the check | 50.0% | 3.53% | 95.3% | 54.7% | 50.0% |
| 6 | 40.0% | 3.55% | 96.1% | 60.7% | 60.0% |
| 7 | 30.0% | 3.57% | 96.8% | 66.3% | 70.0% |
| 8 | 20.0% | 3.59% | 97.5% | 73.2% | 80.0% |
| 9 | 10.0% | 3.62% | 98.5% | 83.3% | 90.0% |

![A line chart. From left to right the share of the customers who get a voucher, from none to all, the highest scores first. Upwards the share of the extra responses that is kept. One line is the rule of the step and one the simple order by who responds at all. A dashed straight line shows customers picked by chance.](../reports/voucher_rule/charts/what_each_line_keeps.png)

**A line that is picked from this table was chosen on the customers on whom it is shown.** Its
figures then look better than a new test would find them. The check of this step is made at the half
and nowhere else, because the half was written down before any result. If the owner of the project
moves the line, this page names the day, and the verdict stays the one of the half.

The numbers: [voucher_rule_by_tenth.csv](../reports/voucher_rule/voucher_rule_by_tenth.csv). The
SQL: [voucher_rule_by_tenth.sql](../dbt/models/reporting/voucher_rule_by_tenth.sql).

## The two other orders, next to the rule

Two more orders of the customers were made next to the rule. "X-learner" is the second way of
learning that the design names. "Likely to respond" is the simple thing that the rule is set
against: a shop without a test would give its vouchers to the customers who respond most. Each order
gets the same answer, yes for the upper half of each quarter, and the same figures. They decide
nothing.

| Order | What a voucher did with a yes | With a no | Yes minus no | Range (95 percent) | Extra responses kept |
| --- | ---: | ---: | ---: | ---: | ---: |
| Two models: the rule of the step | 0.42 | 0.35 | 0.07 | −0.27 to 0.41 | 54.7% |
| X-learner | 0.46 | 0.31 | 0.15 | −0.19 to 0.48 | 59.4% |
| Likely to respond | 0.54 | 0.18 | 0.36 | 0.02 to 0.70 | 75.3% |

The first four columns of figures are in percentage points. The last column is a share of the extra
responses that a voucher for everybody brings, and customers picked by chance would keep about half.

For "X-learner" the figure of the check is 0.15 percentage points, with a range from −0.19 to 0.48
percentage points that holds zero. For "Likely to respond" the figure of the check is 0.36
percentage points, with a range from 0.02 to 0.70 percentage points that lies above zero. By the
figure of the check, the simple order "Likely to respond" lies ahead of the rule of the step: 0.36
against 0.07 percentage points. All orders are tried on the same customers, and this step has no
range for the gap between two orders, so nothing here says whether that gap is more than chance.

The verdict of the step comes from "Two models" alone. It was named as the rule of the step before
any result, and an order that is picked afterwards because it looks best was chosen on the result.

**Tenth by tenth.** What a voucher did in each tenth of each order, in percentage points. The ranges
of single tenths are wide for every order, as the chart of the last part shows for the rule.

| Tenth | Two models | X-learner | Likely to respond |
| --- | ---: | ---: | ---: |
| 1 | 1.08 | 0.88 | 1.35 |
| 2 | 0.43 | 0.55 | 0.60 |
| 3 | 0.61 | 0.39 | 0.37 |
| 4 | 0.31 | 0.81 | 0.15 |
| 5 | 0.15 | 0.01 | 0.31 |
| 6 | 0.19 | 0.48 | 0.22 |
| 7 | 0.12 | 0.01 | 0.09 |
| 8 | 0.20 | 0.19 | 0.51 |
| 9 | 0.30 | −0.05 | −0.03 |
| 10 | 0.56 | 0.61 | 0.09 |

One more thing can be read from the tenths: how far an order sorts the customers by who responds
anyway. In the first tenth of "Likely to respond", 13.83% of the customers without a voucher
responded, and in its last tenth 0.41%. For the rule of the step the two shares are 8.69% and 7.75%.
An order by who responds is made to say where the responses are, and not where a voucher adds one.
Whether the two go together in this test is what its figure of the check says, in the table above.

The numbers: [voucher_rule_check.csv](../reports/voucher_rule/voucher_rule_check.csv) and
[voucher_rule_by_tenth.csv](../reports/voucher_rule/voucher_rule_by_tenth.csv). The SQL:
[voucher_rule_check.sql](../dbt/models/reporting/voucher_rule_check.sql) and
[voucher_rule_by_tenth.sql](../dbt/models/reporting/voucher_rule_by_tenth.sql).

## Three readings of the caution of step 3.1

[Step 3.1](voucher_test.md) found that the voucher raised the response, and a caution with it: a few
facts differ between the customers with a voucher and those without by more than chance explains.
Three readings were left, and the files cannot tell them apart. This step was asked to say how it
deals with each.

**The first reading: such a fact was measured after the vouchers went out.** Then a model that reads
it looks ahead. So no model of this step reads one: the 26 facts that are left out are the one with
a single value and every fact that differed by more than 1.96 standard errors. Chance alone puts a
few facts there, so a few harmless ones are left out as well. The price is a model that knows less.

**The second reading: the two groups were not alike before the vouchers went out.** Then a part of
the difference between them is not the work of the voucher. So the effect of the voucher is worked
out a second time, among customers who are alike in `f43`, `f44` and `f57`: the facts that lay
further from zero in step 3.1 than chance leaves even the furthest fact. The customers are put into
cells, one for each combination of values of those facts. Inside a cell the customers with a voucher
and those without are alike in them. The effect is worked out in each cell, and the cells are put
together, each weighted with its customers.

| The effect of the voucher | Difference in points | Range (95 percent) |
| --- | ---: | ---: |
| All customers of the test, as [step 3.1](voucher_test.md) read it out | 0.37 | 0.20 to 0.54 |
| Customers who are alike in `f43`, `f44` and `f57` | 0.30 | 0.13 to 0.47 |

![Two rows on a scale of percentage points that holds zero: the effect of the voucher among all customers of the test, and among customers who are alike in three facts. Each is a dot on a line, which is its range. A dashed line stands at zero.](../reports/voucher_rule/charts/the_effect_two_ways.png)

The three facts take 6 combinations of values among the customers of the test, and 6 of them hold
both customers with a voucher and customers without. No customer stands in a combination that cannot
be compared.

Both ranges lie above zero.

How to read the second figure was written down before it was known. If the facts were known before
the vouchers went out, it compares like with like and is the fairer of the two. If they were
measured afterwards, the voucher itself may have moved them, and holding them fixed can take away a
part of what the voucher did, or add to it. The files do not say which is the case. So the two
figures stand next to each other, and this page does not say which is right. No figure of step 3.1
is changed.

**The third reading: one customer of the shop stands in several rows.** Then every range of step 3.1
and of this page is too narrow, because the ranges take every row for a customer of their own. The
authors do not say whether that happens. One count says something about it: the rows that are alike
in all 83 facts.

| Written alike |  |
| --- | ---: |
| Customers of the random part | 181,669 |
| Different sets of 83 facts among them | 179,232 |
| Sets that stand in two or more rows | 990 |
| Customers who are written like at least one other customer | 3,427 |
| The same as a share of all customers | 1.9% |
| Of them: in a set that holds both a customer with a voucher and one without | 2,355 |
| Of them: in a set of ten or more customers | 1,005 |

What these counts can say was written down before they were made. If few rows are alike, nothing in
the files speaks for the third reading, though rows of one customer that differ in a single fact
would stay unseen. If many are alike, they can be one customer in several rows, or different
customers whom 83 facts cannot tell apart. If the rows of a set were one customer with one draw, no
set would hold both a customer with a voucher and one without. This page gives the counts and
corrects no range with them.

One thing this step did about it all the same: the quarter of a customer follows from their facts.
So rows that are written alike are never split between the customers that a model learns from and
the customers that it scores.

The numbers:
[voucher_effect_within_facts.csv](../reports/voucher_rule/voucher_effect_within_facts.csv) and
[voucher_same_facts.csv](../reports/voucher_rule/voucher_same_facts.csv). The SQL:
[voucher_effect_within_facts.sql](../dbt/models/reporting/voucher_effect_within_facts.sql) and
[voucher_same_facts.sql](../dbt/models/reporting/voucher_same_facts.sql).

## What this page cannot say

- **It is not about H&M, and not about fashion.** The test is about the customers of an online shop
  in Southeast Asia. It proves a method. A retailer would have to run such a test on its own
  customers.
- **What kind of customer gets a yes.** The 57 facts that a model reads have no names. So the rule
  can be judged, and it cannot be explained.
- **What a single customer would have done.** A yes or no is judged for groups of customers. Each
  customer either got a voucher or did not, and nobody can know what they would have done with the
  other draw.
- **How many vouchers a shop should hand out.** The half is a line for the check, and no advice. A
  line that is picked from the table of the tenths was chosen on the customers on whom it is shown.
- **What a voucher costs or earns.** Nobody outside the shop knows what counted as a response, how
  large a voucher was or when the test ran. Nothing on this page is counted in money.
- **That a score is a chance.** A score is an order of the customers of one quarter, and nothing
  more.
- **That a model for new customers exists.** What is judged is a way of making a rule: four sets of
  models, each judged on the quarter it had not seen. No single model for new customers is built.
- **Whether the ranges are a little too narrow.** They take every row of the file for a customer of
  their own. The caution of step 3.1 goes with every effect on this page too.
- **Whether it would come out the same again.** It is one test at one time. Another season, another
  voucher or another shop can give another result.
- **That the rule does not work.** A range that holds zero says that this test cannot tell the rule
  from a random choice. A larger test might.

## What the owner of the project can change

These are choices that a reader may reasonably make otherwise. Each change is a new build with new
figures, and it is written down on [the decisions page](decisions.md) before its result is looked
at.

- The four quarters and how they are cut.
- Which facts a model may read.
- The learner and its settings.
- Which of the orders is the rule of the step.
- The line between yes and no, which the check puts at the half.
- The line of step one, 0.1, and whether step one comes first.
- The 95 percent of the ranges, and how two ranges are put together.
- What counts as passed in the table of the tests.
- What the other read-outs show.
- Whether the part of the files in which the shop chose is used.

## What comes next

The line between yes and no is the owner's to place, from the numbers of the part "Tenth by tenth"
above. Stage 3 then ends with the second half of step 3.3: a one-page design of a test that a
retailer would run on its own customers, because nothing on this page is about H&M's customers. The
owner of the project starts that step.

## How this page is made

- The voucher test was loaded into BigQuery for step 3.1, into a dataset of its own,
  `raw_voucher_test`. The job that loaded it had checked the fingerprints that are published for the
  files and compared its counts with the authors'. No table joins the voucher test with an H&M
  table. [raw_data.md](raw_data.md) has the counts, and [the data
  card](data_card.md#2-the-voucher-test-lazada) the source: the paper [DESCN (Zhong and others, KDD
  2022)](https://arxiv.org/abs/2207.09920), and [the authors'
  page](https://github.com/kailiang-zhong/DESCN/tree/main/data/Lazada_dataset).
- dbt works out for each customer of the random part the code of their facts, their quarter and a
  second code for level scores. One view is all that the job reads: the quarter, the voucher, the
  response and the 57 facts.
- The job `python -m retail.discount.learn_voucher_rule` lets the models learn, quarter by quarter,
  and writes three scores for each customer. It turns no score into an answer, counts no response
  among the customers it scored, and prints counts and times only.
- dbt then puts each customer into a tenth and builds six small result tables in the dataset
  `reporting`, which hold totals only. The SQL is in
  [dbt/models/reporting](../dbt/models/reporting), in the files whose names start with `voucher_`.
  The tables and views about single customers of the test are read by nothing public.
- Five checks run at every build. One goes through the table of the customers, their codes and their
  quarters. One makes sure that every customer has scores and that the scores name the quarter of
  the customer. One counts the answers and the tenths a second time, straight from the scores. One
  works every share, range and figure of the check out a second time. One counts the two second
  looks again by another route.
- Tests on made-up voucher tests work every score out a second time with a second set of models and
  all six tables a second time in plain Python. One test turns round the voucher and the response of
  every customer of a quarter, and no score of that quarter may change
  ([tests/test_voucher_rule.py](../tests/test_voucher_rule.py)).
- The job "Build the discount tables" runs these steps on the voucher test. The job "Print the
  answers" then prints the result tables: [this
  run](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52632588940). Only totals
  are printed, and no count of 1 to 9 customers.
- The printed tables are saved in [reports/voucher_rule](../reports/voucher_rule), each with a
  fingerprint, so a number changed by hand is noticed.
- `uv run python -m retail.reports.voucher_rule_page` draws the charts and writes this page from the
  saved tables. Before it writes, it works every share, range and figure of the check out once more
  and compares the counts with the authors'. A test writes the page once more and compares, so the
  page and the tables cannot drift apart.
