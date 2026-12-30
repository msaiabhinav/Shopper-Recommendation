# Every test of the project, and what came out

<!-- This page is written by src/retail/reports/project_tests_page.py from the saved
     result tables. Change that file and run it again. Do not change this page by hand. -->

For a fashion retailer, this project asks three questions: who is likely to buy, what to show them,
and who really needs a discount. On the way it put ten questions to a test: a rule was written down,
and only then was the result looked at. Each of those tests has a page of its own. This page is step
5.2. It sets them side by side: what had to hold, what came out, and whether the test passed.

**This page brings no result of its own.** Every verdict on it was reached on the page of its step,
by the check of that step, and code copies it from there. The same rows are in BigQuery as two small
tables, for the page of the dashboard that shows what was tested.

It is a personal project on the data that H&M published for a competition on Kaggle, and H&M has no
part in it. One of the tests is not on H&M's data: the voucher test of another shop, which is kept
apart from H&M's data here as everywhere else.

## In short

- **The project put ten questions to a test.** Seven tests passed, one passed with a caution and two
  failed. Each rule was written down before its result was known, and the verdict of each test is
  the verdict of its own page: this page only sets them side by side.
- **Failed: test 1, can a markdown be read from the prices (step 1.3).** 2 of the 4 pass lines hold.
  Not held: "A price for everybody" and "Late in the life of a product". The verdict of its page:
  "No: a markdown cannot be read from the prices". [markdown_check.md](markdown_check.md) has the
  figures.
- **Failed: test 7, the discount score for H&M's customers (step 3.3).** "Bought anyway" holds in 12
  of the 12 weeks. "Reduced share later" holds in 8 of the 12 weeks. The verdict of its page: "The
  discount score does not pass its test". [discount_score.md](discount_score.md) has the figures.
- **Passed with a caution: test 6, the voucher test of another shop (step 3.1).** 3.70% of the
  customers with a voucher responded, and 3.33% of those without one. The difference is 0.37
  percentage points, and its 95 percent range runs from 0.20 to 0.54. The largest standardised
  difference of a fact is 0.052. And the caution that goes with it: three of the 82 compared facts
  differ between the two groups by more than chance explains, if every row of the file is a customer
  of its own. Three readings are left, and the files cannot tell them apart: such a fact was
  measured after the vouchers went out, or the two groups are not what chance alone gives, or one
  customer stands in many rows.
- **A test that failed is shown like one that passed.** The table holds every test that had a rule
  set in advance, and leaves none out because of how it ended. A test that failed is a result as
  well: it says that something does not hold, and the steps after it had to know that.
- **The final list has no row.** Nothing about its week can be checked, so it has no test and no
  verdict ([final_list.md](final_list.md)). What speaks for it are three of the tests below: the
  replay of step 2.3, the judgement of the ranked list of step 4.3, and the test of the discount
  score of step 3.3.

## The ten tests

| No. | Step | Part of the project | Test | Outcome | Holds | Page of the step |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 1.3 | First findings | Can a markdown be read from the prices | **failed** | 2 of 4 | [markdown_check.md](markdown_check.md) |
| 2 | 2.2 | Who is likely to buy | The best model against a simple rule | **passed** | 2 of 2 | [model_comparison.md](model_comparison.md) |
| 3 | 2.3 | Who is likely to buy | The replay of the model on the live weeks | **passed** | 2 of 2 | [replay.md](replay.md) |
| 4 | 2B.1 | Who the customers are | Do the customer groups tell the customers apart | **passed** | 1 of 1 | [customer_groups.md](customer_groups.md) |
| 5 | 2B.2 | Who the customers are | Does the order of the customer groups last a year | **passed** | 2 of 2 | [customer_moves.md](customer_moves.md) |
| 6 | 3.1 | Who needs a discount | The voucher test of another shop | **passed with a caution** | 2 of 2 | [voucher_test.md](voucher_test.md) |
| 7 | 3.3 | Who needs a discount | The discount score for H&M's customers | **failed** | 1 of 2 | [discount_score.md](discount_score.md) |
| 8 | 4.1 | What to show | Buy again against the best-sellers | **passed** | 2 of 2 | [simple_lists.md](simple_lists.md) |
| 9 | 4.2 | What to show | The ranked list against the list to beat, a first look | **passed** | 2 of 2 | [ranked_lists.md](ranked_lists.md) |
| 10 | 4.3 | What to show | The ranked list against the list to beat, on the live weeks | **passed** | 2 of 2 | [judged_lists.md](judged_lists.md) |

"Holds" says how many of the things that had to hold do hold. A test passes only if all of them
hold. The words of the three outcomes: "passed" means that everything held that had to hold.
"failed" means that something did not. "passed with a caution" is a pass whose own page carries a
caution about the result, which stands below with the test.

## Test by test

### 1. Can a markdown be read from the prices (step 1.3)

- **Part of the project:** First findings.
- **Judged on:** All purchases of the two years of the data.
- **What had to hold:** All four pass lines: "Enough, and not the rule", "The same in three ways",
  "A price for everybody" and "Late in the life of a product".
- **What came out:** 2 of the 4 pass lines hold. Not held: "A price for everybody" and "Late in the
  life of a product".
- **Outcome:** failed. Two of the four conditions hold. The verdict of the page: "No: a markdown
  cannot be read from the prices".
- **The page of the step:** [markdown_check.md](markdown_check.md).

### 2. The best model against a simple rule (step 2.2)

- **Part of the project:** Who is likely to buy.
- **Judged on:** 12 judging weeks, 8 Apr 2020 to 30 Jun 2020.
- **What had to hold:** The best model finds more buyers in its top tenth of the customers than the
  better of two simple rules: over the 12 weeks together, and in at least 10 of the 12 weeks.
- **What came out:** The model found 34.2% of the buyers with a score in its top tenth, and the rule
  "Bought most often" found 33.0%. The model was ahead in 12 of the 12 weeks.
- **Outcome:** passed. Both conditions hold. The verdict of the page: "The best model beats the
  simple rule".
- **The page of the step:** [model_comparison.md](model_comparison.md).

### 3. The replay of the model on the live weeks (step 2.3)

- **Part of the project:** Who is likely to buy.
- **Judged on:** 12 live weeks, 1 Jul 2020 to 22 Sep 2020.
- **What had to hold:** The model finds more buyers in its top tenth of the customers than the
  better of two simple rules: over the 12 live weeks together, and in at least 10 of the 12 weeks.
- **What came out:** The model found 31.9% of all buyers in its top tenth, and the rule "Bought most
  often" found 31.1%. The model was ahead in 12 of the 12 weeks.
- **Outcome:** passed. Both conditions hold. The verdict of the page: "The model holds up in the
  replay".
- **The page of the step:** [replay.md](replay.md).

### 4. Do the customer groups tell the customers apart (step 2B.1)

- **Part of the project:** Who the customers are.
- **Judged on:** The groups of 1 Jul 2020, and the 12 weeks from that day on.
- **What had to hold:** The share of customers who buy in the 12 weeks afterwards falls from group
  to group, in the order Frequent, Regular, Occasional, Slipping away and Gone.
- **What came out:** Bought afterwards: Frequent 92.9%, Regular 66.7%, Occasional 31.0%, Slipping
  away 18.7%, Gone 6.5%.
- **Outcome:** passed. The one condition holds. The verdict of the page: "The groups tell the
  customers apart".
- **The page of the step:** [customer_groups.md](customer_groups.md).

### 5. Does the order of the customer groups last a year (step 2B.2)

- **Part of the project:** Who the customers are.
- **Judged on:** The groups of 25 Sep 2019 and of 23 Sep 2020, a year apart.
- **What had to hold:** The share of customers who are Gone a year later rises in the order
  Frequent, Regular, Occasional and Slipping away. And the share who are Frequent a year later falls
  in the order Frequent, Regular and Occasional.
- **What came out:** Gone a year later: Frequent 1.1%, Regular 8.4%, Occasional 39.8%, Slipping away
  67.8%. Frequent a year later: Frequent 47.3%, Regular 6.7%, Occasional 0.6%.
- **Outcome:** passed. Both conditions hold. The verdict of the page: "The order of the groups lasts
  a year".
- **The page of the step:** [customer_moves.md](customer_moves.md).

### 6. The voucher test of another shop (step 3.1)

- **Part of the project:** Who needs a discount.
- **Judged on:** The random part of a voucher test of the online shop Lazada, published with the
  paper DESCN (KDD 2022). It is not H&M's data.
- **What had to hold:** First the two groups of the test are alike: no fact differs by more than 0.1
  in its standardised difference. Then the whole 95 percent range of the difference in the response
  lies above zero.
- **What came out:** 3.70% of the customers with a voucher responded, and 3.33% of those without
  one. The difference is 0.37 percentage points, and its 95 percent range runs from 0.20 to 0.54.
  The largest standardised difference of a fact is 0.052.
- **Outcome:** passed with a caution. Both conditions hold. The verdict of the page: "The voucher
  raised the response".
- **The caution:** Three of the 82 compared facts differ between the two groups by more than chance
  explains, if every row of the file is a customer of its own. Three readings are left, and the
  files cannot tell them apart: such a fact was measured after the vouchers went out, or the two
  groups are not what chance alone gives, or one customer stands in many rows.
- **The page of the step:** [voucher_test.md](voucher_test.md).

### 7. The discount score for H&M's customers (step 3.3)

- **Part of the project:** Who needs a discount.
- **Judged on:** 12 live weeks, 1 Jul 2020 to 22 Sep 2020.
- **What had to hold:** Each of two pass lines holds in at least 10 of the 12 weeks. "Bought
  anyway": a smaller share of the customers with a yes bought in the week than of all scored
  customers. "Reduced share later": the customers with a yes who bought paid a reduced price for a
  larger share of their pieces than the customers with a no who bought.
- **What came out:** "Bought anyway" holds in 12 of the 12 weeks. "Reduced share later" holds in 8
  of the 12 weeks.
- **Outcome:** failed. One of the two conditions holds. The verdict of the page: "The discount score
  does not pass its test".
- **The page of the step:** [discount_score.md](discount_score.md).

### 8. Buy again against the best-sellers (step 4.1)

- **Part of the project:** What to show.
- **Judged on:** 40 weeks before the live weeks, 25 Sep 2019 to 30 Jun 2020.
- **What had to hold:** More buyers bought at least one product of their "Buy again" list than of
  the best-seller list: over the 40 weeks together, and in at least 34 of the 40 weeks.
- **What came out:** 9.0% of the buyers bought a product of their "Buy again" list, and 4.8% one of
  the best-seller list. "Buy again" was ahead in 40 of the 40 weeks.
- **Outcome:** passed. Both conditions hold. The verdict of the page: "Buy again finds more buyers
  than the best-sellers".
- **The page of the step:** [simple_lists.md](simple_lists.md).

### 9. The ranked list against the list to beat, a first look (step 4.2)

- **Part of the project:** What to show.
- **Judged on:** 12 judging weeks, 8 Apr 2020 to 30 Jun 2020. The two simple lists had been tried on
  these weeks before.
- **What had to hold:** More buyers bought at least one product of their ranked list than of their
  "Buy again" list, which is the list to beat: over the 12 weeks together, and in at least 10 of the
  12 weeks.
- **What came out:** 13.5% of the buyers bought a product of their ranked list, and 10.1% one of
  their "Buy again" list. The ranked list was ahead in 12 of the 12 weeks.
- **Outcome:** passed. Both conditions hold. The verdict of the page: "The ranked list finds more
  buyers than Buy again".
- **The page of the step:** [ranked_lists.md](ranked_lists.md).

### 10. The ranked list against the list to beat, on the live weeks (step 4.3)

- **Part of the project:** What to show.
- **Judged on:** 12 live weeks, 1 Jul 2020 to 22 Sep 2020.
- **What had to hold:** More buyers bought at least one product of their ranked list than of their
  "Buy again" list, which is the list to beat: over the 12 weeks together, and in at least 10 of the
  12 weeks.
- **What came out:** 11.8% of the buyers bought a product of their ranked list, and 8.4% one of
  their "Buy again" list. The ranked list was ahead in 12 of the 12 weeks.
- **Outcome:** passed. Both conditions hold. The verdict of the page: "The ranked list holds up on
  the live weeks".
- **The page of the step:** [judged_lists.md](judged_lists.md).

## What is no test

- **The final list of step 5.1.** The data ends on the day before the week of the list, so nothing
  on it can be set against what customers did. Its page says how far the tests of earlier weeks
  reach ([final_list.md](final_list.md)).
- **The ten business questions of step 1.2 and the target of step 2.1.** They describe the data:
  nothing had to hold, so nothing could fail ([findings.md](findings.md),
  [target_and_features.md](target_and_features.md)).
- **What a page shows without a line.** Several pages hold read-outs that decide nothing, and say
  so: the second question of step 4.3, whether "Buy again" is still ahead of the best-sellers on the
  live weeks, the simple rule "part 2 alone" next to the discount score, and the look at how much is
  known about the customers with a yes.
- **What is not built yet.** A later step that brings a test gets a row here, such as the yes or no
  rule on the customers of the voucher shop (step 3.2).

## What this page cannot say

- **A pass is the pass of a rule, and no proof that something works in a shop.** Every test looks
  back at purchases that were made anyway. Nobody was shown a list of products and nobody was
  offered a discount, so no test here measures what a list or a discount changes. The project sends
  nothing to anybody.
- **Each test has limits that only its own page lists.** A row of this page is a summary. Before a
  verdict is used, read the part of its page that says what the test cannot say.
- **Three tests share the same weeks.** The tests of steps 2.3, 3.3 and 4.3 were judged on the same
  12 live weeks, one summer of a year that was no ordinary one. They are three looks at one stretch
  of time, and not three independent confirmations.
- **Test 6 is not about H&M's customers.** The voucher test is the data of another shop, published
  with the paper [DESCN](https://arxiv.org/abs/2207.09920) (KDD 2022). It shows that the method can
  be checked on a real test with a draw, and says nothing about how H&M's customers answer a
  discount.
- **The number of tests that passed is no score of the project.** The tests ask different things,
  and some depend on others: the ranked list was looked at first on weeks that were not unseen, and
  then judged on the live weeks. Count them to find your way, not to grade the work.

## The two tables in BigQuery

The dashboard reads tables and no pages, so the same rows are in BigQuery, in the dataset
`reporting`. `project_tests` holds the nine tests on H&M's data, and `project_tests_voucher` the one
test on the data of another shop. They are two tables because the voucher test is another company's
data, which this project keeps apart from H&M's data everywhere. Both have the same columns, and the
numbers of the tests run through both, so a page of the dashboard can set the rows of the two below
each other.

| Column | What it holds |
| --- | --- |
| `test_order` | the place of the test among all of them, in the order of the steps |
| `step` | the step of the design that ran the test |
| `part` | the part of the project that the step belongs to |
| `test` | what was tested, in a few words |
| `judged_on` | the weeks, the days or the customers that the test was judged on |
| `what_had_to_hold` | the rule of the test, as it was written down before the result |
| `result` | what came out, with the shares and the numbers of weeks of the page |
| `conditions` | how many things had to hold |
| `conditions_that_hold` | how many of them hold |
| `outcome` | "passed", "failed" or "passed with a caution" |
| `verdict` | the verdict in the words of the page of the step |
| `caution` | the caution that goes with the verdict, and nothing where there is none |
| `page` | the page of the step, in the folder docs |

The sentences in the tables hold shares and numbers of weeks, never a count of customers. On a build
from a tenth of the customers the two tables hold the same rows as on a full build: they are loaded
from two files, and not worked out from the data of that build.

## What the owner of the project can change

- What counts as a test. Here it is a question whose rule was written down before its result, and
  whose verdict a check in code decides.
- The three outcomes and their words, and whether "passed with a caution" is an outcome of its own.
- The order of the tests, the names of the parts, and the words of every sentence.
- Whether the voucher test is shown next to the tests on H&M's data at all.

## How this page is made

- Every step has a check of its own, in the code of that step, which reads the result tables and
  gives the verdict. `src/retail/reports/project_tests.py` asks each of those checks for its
  verdict, on the saved result tables, and writes one row for each test. It decides nothing itself.
- The rows go into two files, [project_tests.csv](../dbt/seeds/project_tests.csv) and
  [project_tests_voucher.csv](../dbt/seeds/project_tests_voucher.csv), and dbt loads each into the
  dataset `reporting` as it is. The job "Load the table of tests" does that alone, and every build
  does it as well.
- Checks run on the two tables whenever they are loaded: every test is there once, at its place, the
  outcome follows from the conditions, and a caution stands next to its outcome only.
- A test makes sure that the two files and this page are exactly what the code writes from the saved
  tables, and that each verdict is the verdict of the page of its step
  ([tests/test_project_tests.py](../tests/test_project_tests.py)). So after a new print with another
  result that test fails until the files and the page are written again.
- The saved tables were printed by [this
  run](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52632588940).
- `uv run python -m retail.reports.project_tests` writes the two files, and `uv run python -m
  retail.reports.project_tests_page` writes this page.
