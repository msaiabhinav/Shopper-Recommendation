# What the vouchers did: the read-out of a real test

<!-- This page is written by src/retail/reports/voucher_page.py from the saved
     result tables. Change that file and run it again. Do not change this page by hand. -->

Stage 3 of this project asks who really needs a discount. A shop cannot read that from its sales. A
customer who bought with a voucher might have bought without one, and no list of purchases shows
which. The only way to find out is a test: some customers get a voucher by chance, the others do
not, and the two groups are compared.

H&M's data holds no such test. So the project reads the published results of one that another shop
ran. Lazada, an online shop in Southeast Asia, once gave vouchers to some of its customers by
chance, and what happened was published together with the research paper [DESCN (Zhong and others,
KDD 2022)](https://arxiv.org/abs/2207.09920). This page is step 3.1, the first step of stage 3. It
reads that test out and asks one question: did the customers with a voucher respond more often than
the customers without?

The project sends nothing to anybody. No voucher, no e-mail and no message goes out. It only reads
results that a shop published about a past test of its own. This is a personal project. Neither
Lazada nor H&M has a part in it, and the voucher test is kept apart from H&M's data: it proves the
method, and it says nothing about H&M's customers.

## In short

- **The voucher raised the response.** In the part of the test where chance decided who got a
  voucher, 3.70% of the 94,682 customers with a voucher responded, and 3.33% of the 86,987 customers
  without one. The difference is 0.37 percentage points. With 95 percent confidence the true
  difference lies in the range from 0.20 to 0.54 percentage points, so the whole range lies above
  zero.
- **The two groups are alike in what the files say about their customers.** The files hold 83 facts
  about each customer. In none of them do the two groups differ by more than the line that was set
  in advance, 0.1 of the spread of the fact. The largest difference is 0.052. 25 facts differ by
  more than chance gives in 95 of 100 draws. Chance alone puts about 4 of the 82 compared facts
  there, and 9 or fewer in 99 of 100 draws if the facts have nothing to do with each other. So the
  count is higher than chance alone explains under that reading. It has no line of its own, and the
  part on the balance below says why.
- **A caution, added after the result was known.** Three of the 82 compared facts differ between the
  two groups by more than chance explains if every row is a customer of its own, whatever the facts
  have to do with each other: the furthest, `f44`, lies 11.01 standard errors from zero. The
  differences are small in size, at most 0.052 of the spread of a fact, so the line of the check is
  not crossed. But they leave three readings that the files cannot tell apart: such a fact was
  measured after the vouchers went out, or the two groups are not what chance alone gives, or one
  customer stands in many rows. In the second case a part of the difference in the response is not
  the work of the voucher, and in the third the ranges on this page are too narrow. The part on the
  balance below says more.
- **In customers:** of every 1,000 customers with a voucher, about 3.7 more responded than would
  have without one. That is one extra response for about 270 vouchers. And about 90 of 100 customers
  who responded with a voucher would have responded without one, if a voucher keeps nobody from
  responding. These are rough figures: the page says further down what they rest on.
- **A comparison without chance tells another story.** In the other part of the files the shop chose
  who got a voucher. There the two groups lie 4.72 percentage points apart, and in the test 0.37:
  the gap is about 13 times as large where the shop chose. That gap is not the work of the voucher
  alone, because the shop picked the customers who got one. This is why the discount question needs
  a test.
- **What this proves, and what it does not.** The test is about the customers of an online shop in
  Southeast Asia. It is not about fashion and not about H&M's customers. Nobody outside the shop
  knows what counted as a response or how large a voucher was. And the result is one average over
  all customers of the test. So this page proves the method and no more: a retailer would have to
  run such a test on its own customers.

## The rules were written first

What is read out, the two ways of working out a range, the line of the balance and the check were
written down before the project worked out a number of its own from the files of the test: on [the
decisions page](decisions.md), under "Step 3.1", and in [this
commit](https://github.com/msaiabhinav/Shopper-Recommendation/commit/18cc6238c2d89d182249e3ad0cdd4aa4a0391137).
The same commit holds the SQL of the tables and the code that writes this page, with a sentence for
every outcome of the check. Tests write the page from made-up tables for each of them.

After that commit the tables were built for the first time, in [these
checks](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52354938488), into the
datasets that the project uses for trials. The voucher test is small, so it has no tenth of its own,
and those trial tables hold the same figures as the real ones. Their log shows counts only, the
check of the result tables prints no number, and nobody looked at them. Then the tables were built
once in `reporting`, in [this
run](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52360269532), and printed.
No rule, line or range was changed because of a result.

**One thing was known before, and no order of work can change that.** The authors publish how many
customers each group has and how many of them responded ([the data
card](data_card.md#2-the-voucher-test-lazada) has their table). Those four counts settle the second
step of the check: the two shares, their difference and its range all follow from them. Before the
rules were written, a rough calculation from the published counts had shown that the difference is
about four times as large as chance alone would make it. So what was fixed in advance is the method,
so that nobody could pick the one that suits the result. The first step of the check, the balance of
the two groups, was not known to anybody here in advance: nobody had looked at a fact.

Whatever was changed on this page after the result was known is listed on [the decisions
page](decisions.md), under "What happened when the voucher test was read out".

## The test and its two files

The authors' archive holds two files with the same 86 columns: the number of the row, whether the
customer got a voucher, whether the customer responded, and 83 facts about the customer, as numbers
without names. One row counts as one customer on this page.

- **The random part.** Chance decided who got a voucher. So the customers with a voucher and those
  without differ in nothing but the voucher, apart from chance. This part is the test.
- **The targeted part.** The shop chose who got a voucher. Its two groups differ in more than the
  voucher. It is shown next to the test further down, and it decides nothing.

| Part of the files | Customers with a voucher | Customers without | All customers | Share with a voucher |
| --- | ---: | ---: | ---: | ---: |
| Random part: chance decided | 94,682 | 86,987 | 181,669 | 52.1% |
| Targeted part: the shop chose | 205,480 | 721,189 | 926,669 | 22.2% |

Every count of this page that is shown equals the count that the authors publish on [their
page](https://github.com/kailiang-zhong/DESCN/tree/main/data/Lazada_dataset). The job that loaded
the files had compared them before, and it loads nothing if a count differs. The share of customers
with a voucher is shown and not checked: the authors do not say which share they had planned.

The authors leave much open. They do not say what counts as a response, how large a voucher was,
what the 83 facts mean and when they were measured, when and where the test ran, whether one
customer can stand in several rows, or how the customers of each part were chosen among all
customers of the shop. So this page says "responded" and does not guess. [The data
card](data_card.md#2-the-voucher-test-lazada) has what is known.

The numbers: [discount_effect.csv](../reports/voucher_test/discount_effect.csv) and
[discount_readout.csv](../reports/voucher_test/discount_readout.csv). The SQL:
[discount_effect.sql](../dbt/models/reporting/discount_effect.sql) and
[discount_readout.sql](../dbt/models/reporting/discount_readout.sql).

## Step one of the check: are the two groups alike?

A difference between two groups is the work of the voucher only if the groups were alike before. So
the check starts here, as the design asks: the groups of a test are checked for balance first.

The files hold 83 facts about each customer. If chance decided who got a voucher, the two groups
should be alike in every fact, apart from chance. For each fact the table gives the standardised
difference: the average of the fact among the customers with a voucher, minus the average among
those without, divided by how far the values of the fact spread. It has no unit, so facts on any
scale can be set next to each other. The line was set in advance: the two groups count as alike if
no fact is further than 0.1 from zero, in either direction. That is a tenth of the spread, a widely
used rule of thumb.

![A dot for each of the 83 facts about a customer, from f0 on the left to f82 on the right. The height of a dot is the standardised difference of the fact between the two groups. Two dashed lines stand at plus and minus 0.1.](../reports/voucher_test/charts/balance_of_the_facts.png)

| What is counted | Number |
| --- | ---: |
| Facts about a customer in the files | 83 |
| Facts with one value only among all customers, which cannot differ | 1 |
| Facts that were compared | 82 |
| Facts beyond the line of 0.1 | 0 |
| Facts with one value in each group, and not the same one | 0 |
| Largest standardised difference, without its sign | 0.052 (`f44`) |
| Facts that differ by more than chance gives in 95 of 100 draws | 25 |

**Step one holds: the two groups are alike.** No fact lies beyond the line. The largest standardised
difference is 0.052, in the fact `f44`, and the line is 0.1.

**A second number stands next to the line, and it has no line of its own.** With many customers, a
difference far below 0.1 can still be more than chance. So the table also counts the facts whose two
averages lie further apart than chance gives in 95 of 100 draws: more than 1.96 standard errors.
Chance alone puts about 5 in 100 facts there, which is about 4 of the 82 facts compared here. If the
facts had nothing to do with each other, 99 of 100 draws would give 9 or fewer. The count here is
25, which is more than that. The number has no line because nobody outside the shop can say what
chance gives here, and two things can lie behind such a count that the files cannot tell apart. The
facts about a customer hang together, so several can move at once. And the authors do not say when a
fact was measured: a fact that was measured after the vouchers went out can differ because of the
voucher, and then a difference is no fault of the draw. The line of the check is about the size of a
difference, and no fact is beyond it.

**Added after the result was known: how far single facts lie from zero.** The count above has a weak
spot as a yardstick: what chance gives for it depends on how the facts hang together. How far a
single fact lies from zero does not have that weak spot. Whatever the facts have to do with each
other, chance alone leaves even the furthest of the 82 compared facts within 3.84 standard errors of
zero in at least 99 of 100 draws. Three facts lie further out: `f44` at +11.01 standard errors,
`f43` at −9.67 and `f57` at +4.91. So chance does not explain them if every row is a customer of its
own, as this page counts, and facts that hang together do not either: that explains how many facts
move at once, and not how far one of them moves. Three readings are left, and the files cannot tell
them apart. Such a fact was measured after the vouchers went out and moved because of the voucher:
then the draw is not at fault. Or the two groups of the file are not what chance alone gives, for
example because the vouchers went out in different shares to different kinds of customers, or
because the file leaves out customers in a way that has to do with the voucher: then the groups
differed a little before any voucher, and a part of the difference in the response can come from
that and not from the voucher. Or one customer stands in many rows of the file, in the same group
each time: then a standard error on this page is smaller than it should be, the facts lie less far
from zero than the table says, and the ranges of the response are too narrow as well. The
differences are small in size: in these facts the two groups lie 0.052, 0.045 and 0.023 of the
spread apart, where the line of the check is 0.1. So the check stands as it was set, and the two
groups count as alike. How large a part of the difference in the response could come from groups
that differed before is not something the totals of this page can say: it depends on how much the
response hangs on such a fact, and this step does not split the customers by any fact. Step 3.2 has
to say in its rules how it deals with this, before its results.

The numbers: [discount_balance.csv](../reports/voucher_test/discount_balance.csv). The SQL:
[discount_balance.sql](../dbt/models/reporting/discount_balance.sql).

## The two groups of the test

This is the random part, group by group. A share from a test is never exact: another draw of
customers would have given a slightly different one. The range says how far it could be off. With 95
percent confidence the true share lies in it. The range used here is the Wilson score interval. The
simplest textbook range is known to promise more than it keeps when a share is small, and this one
keeps its promise better there.

| Group | Customers | Of them responded | Share | Range (95 percent) |
| --- | ---: | ---: | ---: | ---: |
| With a voucher | 94,682 | 3,503 | 3.70% | 3.58% to 3.82% |
| Without a voucher | 86,987 | 2,893 | 3.33% | 3.21% to 3.45% |

![Two rows on a scale that starts at zero: the share of customers who responded with a voucher and without one. Each is a dot on a short line, which is its range.](../reports/voucher_test/charts/response_by_group.png)

The two ranges do not overlap: the lowest end of the one lies above the highest end of the other.

The numbers: [discount_readout.csv](../reports/voucher_test/discount_readout.csv). The SQL:
[discount_readout.sql](../dbt/models/reporting/discount_readout.sql).

## Step two of the check: did the voucher change the response?

What the voucher changed is the difference of the two shares, in percentage points: one point is one
customer in a hundred. Every customer of the group gets the voucher, and the extra responses are
what the vouchers bring. The difference has a range as well. It is Newcombe's, built from the ranges
of the two shares. The rule was set in advance: the voucher raised the response if the whole 95
percent range lies above zero, and it lowered it if the whole range lies below zero.

The difference is 0.37 percentage points. Its range runs from 0.20 to 0.54 percentage points.

![One row: the difference of the two shares as a dot on a line, which is its range. A dashed line stands at zero, where there is no difference.](../reports/voucher_test/charts/difference_with_its_range.png)

**Step two: the whole range lies above zero. The voucher raised the response.**

The same difference, said in customers and not in percentage points: +3.7 responses for every 1,000
customers with a voucher, with a range from +2.0 to +5.4.

Two rough figures follow from that. They are worked out from the difference itself, and they are no
more exact than its range:

- **One extra response takes about 270 vouchers.** That is one divided by the difference. At the two
  ends of the range it is about 180 and about 490 vouchers.
- **About 90 of 100 customers who responded with a voucher would have responded without one.** That
  is the share of the customers without a voucher who responded, divided by the share with one. It
  rests on one assumption, which no test can check for a single customer: a voucher keeps nobody
  from responding who would have responded without one. If it keeps some, the true figure is lower.

So most of the customers who responded with a voucher would have responded anyway, and a voucher for
everybody reaches all of them. That is the reason for the next step: to look for the customers for
whom the voucher makes the difference.

Both figures are averages over all customers of the test. They say nothing about what a voucher
costs or what a response is worth: nobody outside the shop knows either.

The numbers: [discount_effect.csv](../reports/voucher_test/discount_effect.csv). The SQL:
[discount_effect.sql](../dbt/models/reporting/discount_effect.sql).

## The targeted part, next to the test

The second file holds the customers for whom the shop chose who got a voucher. Here is the same
read-out for that part, next to the test. It decides nothing and has no check.

| Part of the files | Responded with a voucher | Responded without | Difference | Range (95 percent) |
| --- | ---: | ---: | ---: | ---: |
| Random part: chance decided | 3.70% | 3.33% | 0.37 points | 0.20 to 0.54 points |
| Targeted part: the shop chose | 5.66% | 0.94% | 4.72 points | 4.62 to 4.82 points |

![Two rows on one scale that starts at zero, one for each part of the files. In each row a blue dot is the share who responded with a voucher and an orange dot the share without one, and a grey line joins them.](../reports/voucher_test/charts/the_two_parts.png)

The targeted part is the second row. There the two groups lie 4.72 percentage points apart, and in
the test 0.37: the gap is about 13 times as large where the shop chose. Somebody who took that gap
for the work of the voucher would be making a mistake that is easy to make. In the targeted part the
shop decided who got a voucher, by its own way of targeting. The authors say themselves that this
part has "treatment bias": who got a voucher was a choice, so the customers with a voucher can
differ from the others before any voucher is given. The gap between the two groups then holds both
things, the choice and the voucher, and no arithmetic can pull them apart afterwards.

One caution about this picture. The two parts hold different customers, and the authors do not say
how each was drawn from the shop's customers. So the two differences are not two measurements of the
same thing, and this page does not call the difference of the targeted part an effect. What the
picture shows is how far apart two groups can lie where no chance decided. That is the reason for
stage 3: who needs a discount can only be learned from a test.

The numbers: [discount_effect.csv](../reports/voucher_test/discount_effect.csv) and
[discount_readout.csv](../reports/voucher_test/discount_readout.csv). The SQL:
[discount_effect.sql](../dbt/models/reporting/discount_effect.sql) and
[discount_readout.sql](../dbt/models/reporting/discount_readout.sql).

## What this page cannot say

- **It is not about H&M, and not about fashion.** The test is about the customers of an online shop
  in Southeast Asia. It proves the method. A retailer would have to run such a test on its own
  customers, and step 3.3 writes down how.
- **What a voucher costs or earns.** Nobody outside the shop knows what counted as a response, how
  large a voucher was, or when the test ran.
- **Whether the ranges are a little too narrow.** The authors do not say whether one customer can
  stand in several rows. If one does, the ranges on this page are narrower than they should be.
- **For whom the voucher works.** The page gives one average over all customers of the test. A
  voucher can do much for some customers and nothing for others, and an average says nothing about
  that. This step does not split the customers by any of their facts. Somebody who cuts a test into
  many groups after seeing it finds a group with a large effect by chance alone. That belongs to
  step 3.2, with rules of its own that are written down before its results.
- **Whether it would come out the same again.** It is one test at one time. Another season, another
  voucher or another shop can give another result.
- **Whether the two groups differ in something the files do not hold.** The balance can only be
  checked in the 83 facts of the files, and the authors do not say what they mean or when they were
  measured.
- **Whether chance alone decided who got a voucher.** The authors say that it did. Three facts
  differ between the two groups by more than chance explains if every row is a customer of its own,
  and the files cannot say why. If the groups differed before the vouchers went out, a part of the
  difference in the response is not the work of the voucher. The part on the balance above has the
  three readings. This line was added after the result was known.

## What the owner of the project can change

These are choices of method that a reader may reasonably make otherwise. Each change is a new build
with new figures, and it is written down on [the decisions page](decisions.md) before its result is
looked at.

- The 95 percent of the ranges.
- The two ways of working out a range: Wilson's for a share and Newcombe's for the difference.
- The line of the balance, 0.1.
- Whether the balance comes first.
- Whether the targeted part is shown.

## What comes next

Step 3.2 builds on this test. A model looks for the customers who respond because of a voucher, and
a rule turns its answer into a yes or a no for each customer: "give a discount" or "no discount
needed". The rule is judged on customers of the random part that the model has not seen, against a
voucher for everybody: how many responses it keeps and how many vouchers it saves. Its rules are
written down before its results, as on this page. The owner of the project starts that step.

## How this page is made

- The job "Load the voucher test" fetched the authors' archive on GitHub, checked the fingerprints
  that are published for it and for its two files, counted the four groups of each file, compared
  them with the authors' counts and only then loaded the files into BigQuery, into a dataset of
  their own, `raw_voucher_test`. No table joins the voucher test with an H&M table.
  [raw_data.md](raw_data.md) has the counts.
- dbt gives the columns their proper types, in two views of the dataset `staging`. Those views are
  about single customers of the test, so nothing public reads them.
- dbt then builds three small result tables in the dataset `reporting`, which hold totals only: the
  two parts group by group, the difference of each part, and the 83 facts of the random part. The
  SQL, with both formulas of the ranges, is in [dbt/models/reporting](../dbt/models/reporting), in
  the files whose names start with `discount`.
- Five checks run at every build. One counts the customers of every group a second time, straight
  from the raw tables. One puts each end of a range of a share into the equation that defines the
  range. One works every figure of the difference out a second time. One makes sure that every fact
  is in the table once. One works the balance out a second time in another way.
- Tests on a made-up voucher test, whose groups and facts sit on each side of every rule, work all
  three tables out a second time in plain Python and try the two ranges on the examples of the
  papers that introduced them ([tests/test_voucher_readout.py](../tests/test_voucher_readout.py)).
- The job "Build the discount tables" builds the three tables from the files of the test. The job
  "Print the answers" then prints the result tables: [this
  run](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52549811499). Only totals
  are printed, and no count of 1 to 9 customers.
- The printed tables are saved in [reports/voucher_test](../reports/voucher_test), each with a
  fingerprint, so a number changed by hand is noticed.
- `uv run python -m retail.reports.voucher_page` draws the charts and writes this page from the
  saved tables. Before it writes, it works every range out once more and compares the counts with
  the authors'. A test writes the page once more and compares, so the page and the tables cannot
  drift apart.
