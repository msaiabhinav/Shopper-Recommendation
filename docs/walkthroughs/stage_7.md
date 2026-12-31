# Walkthrough of stage 7: the case study, and a look back at the whole project

Stage 7 is the last stage of the build. **It adds no result.** It tells what the other stages
found, in a form that a reader can take in within a few minutes: a case study at the top of the
[front page](../../README.md#the-case-in-short). It also prepares the material for presenting the
project, which is kept outside this repository. And because it is the last stage, this walkthrough
looks back at the whole project and goes through the design's list of how results are verified,
line by line.

**The stage was built on 30 Dec 2026**, after the owner had asked for the rest of the project to be
finished without waiting. **The build is not complete with it.** Four things had waited for January
2027, and the dashboard is set aside: the part [What is still open](#what-is-still-open) says where
each of them stands.

It is a personal project on the data that H&M published for a competition on Kaggle, and H&M has no
part in it. **Nothing is sent to anybody.**

## The two steps

| Step | What it is | What came out |
| --- | --- | --- |
| 7.1 | The case study with real results | The part "The case in short" at the top of the front page, a test that compares it with the saved results, and one command that writes every result page again |
| 7.2 | Material for presenting the project | A pitch in three lengths, a tour of the repository, the numbers, and questions with answers for every stage. It is kept outside this repository, as the design says |

## What exists now

- **The case study.** The part [The case in short](../../README.md#the-case-in-short) of the front
  page: the problem, the data, what was built, one table with the twelve questions that were put to
  a test, what did not work, what the project cannot say, and how it was built.
- **A test of the case study**, `tests/test_case_study.py`. The case study is typed by hand, so the
  test compares it with what code wrote. The part
  [How the work was checked](#how-the-work-was-checked) says how.
- **One command for all result pages.** `uv run python -m retail.reports.every_page` runs the
  commands that write the result pages, the table of the tests and their charts from the saved
  result tables, in the order in which they have to run. There were seventeen when it was written,
  and there are nineteen since the two pages of stage 6 came to the main branch.
- **A walkthrough for every stage.** This one is the last. The others:
  [stage 0](stage_0.md), [stage 1](stage_1.md), [stage 2](stage_2.md), [stage 2B](stage_2b.md),
  [stage 3](stage_3.md), [stage 4](stage_4.md), [stage 5](stage_5.md) and [stage 6](stage_6.md).
- **The material for presenting the project** is not in this repository. The design keeps it
  outside, because it is about the owner and not about the project.

## See it yourself

- Read [the case in short](../../README.md#the-case-in-short). It fits on two screens.
- Follow one row of its table to the page behind it, for example the row of step 3.3 to
  [the discount score](../discount_score.md#in-short), and compare the figures.
- Open [the table of all tests](../project_tests.md). It is written by code, and the verdicts of the
  case study are compared with it.
- Run the tests on a fresh copy of the repository. They need no account and no key:

  ```bash
  git clone https://github.com/msaiabhinav/Shopper-Recommendation.git
  cd Shopper-Recommendation
  uv sync
  uv run pytest
  ```

- Write every result page again from the saved tables:
  `uv run python -m retail.reports.every_page`. Afterwards `git diff --stat docs` shows no change,
  because the pages in the repository are the ones that this code writes.

## How the work was checked

**The case study is typed by hand, and a test holds it to the results.** It checks five things.

- **Every verdict is the one that code wrote.** For each of the twelve tests, the verdict of the
  case study has to be the outcome of its row in the table of the tests, and the link has to
  lead to the page that the row names.
- **Every number of a row is one that code wrote for that test.** The numbers in the column "What
  came out" are compared with the result that the table of the tests holds for the step.
- **Every figure stands on the page that its row leads to.**
- **The two tests whose rows came last are compared with their own sources as well.** The rule for
  vouchers is compared with its page, and the assistant with the saved outcome of the test of the
  models.
- **The count of the tests is the count of the rows.** The sentence "eight passed, one passed with a
  caution and three failed" is worked out from the table of the case study itself.

The test also makes sure that the case study says what the project cannot say, names the paper
behind the voucher test, names no size of a discount, and says who did what.

**Nothing was read in BigQuery.** The stage changed pages, tests and code that writes pages.

## The project in one page

A fashion retailer wants more sales without wasted discounts. The project asks three questions
about every customer and answers each one on real purchases, with a rule that was written down
before its result.

**The data.** 31,788,324 purchases of 1,371,980 customers and 105,542 products, over two years.
Half of the spend comes from the best tenth of the customers: 51.1%.

**Who is likely to buy?** On average 6.7% of the scored customers buy in a given week. The best of
13 models was set against a simple rule on weeks it had not learned from. Its top tenth of the
customers held 34.2% of the buyers with a score, and the rule's held 33.0%. Replayed on 12 later
weeks, the model held 31.9% of all buyers in its top tenth and the rule 31.1%. So the model wins,
and a rule without a model gets most of the way.

**Who are the customers?** Eight groups by plain rules. Of the Frequent customers 92.9% bought
again in the 12 weeks afterwards, and of the Gone ones 6.5%. A year later, 67.8% of the Slipping
away customers were Gone, and 1.1% of the Frequent ones. So rules that anyone can read already tell
apart the customers who come back anyway and those who would have to be won back.

**What to show them?** A list of what a customer bought before named a product that they bought in
the week for 9.0% of the buyers, and the best-sellers did so for 4.8%. A ranked list, built from
what customers buy together and put in order by a model, did so for 11.8% of the buyers of 12 later
weeks, against 8.4% for the list of products bought before. The gain is real and the bar is low:
88.2% of those buyers bought nothing that their ranked list named.

**Who really needs a discount?** Purchases cannot answer that, because nobody in the data was
offered a discount by chance. Three things were tried, and the project says plainly how each
ended.

- A reduced price cannot be read from H&M's prices: 2 of the 4 pass lines of that check hold.
- In a real test that another shop published, 3.70% of the customers responded with a voucher and
  3.33% without one. The voucher raised the response, with one caution about how alike the two
  groups of the test are. A yes or no rule that was learned from that test could not be told from
  a random choice, and a simple order of the customers came out ahead of it.
- A discount score for H&M's own customers gives a yes to 4.5% of the scored customers. It passed
  one of its two pass lines and missed the other. A yes says reliably that a customer seldom buys
  on their own. It does not say reliably that the customer buys at reduced prices. So a yes is a
  hint for a person, and no finding that a discount is needed.

What a discount changes can only be shown by a test in which chance decides who is offered one.
[One page](../retailer_test.md) says how a retailer with customers of its own would run it. The
project itself runs no test.

**The final list.** One row for each of 992,532 customers for the first week after the data ends:
a place in the order of likely buyers, the discount score with its yes or no, and twelve products.
37,400 of them, 3.8%, have a yes. Nothing about that week can be checked, so the list has no test
and no verdict.

**The two helpers of stage 6.** An assistant that turns a question into a query, which code checks
before BigQuery answers: on the questions that judged it, 69.4% of its answers were right, and of
the answers that it showed, 79.2%. So every answer shows its query. And a weekly brief, in which
code writes every figure and a small model adds one paragraph that code checks before it is shown.

**Twelve questions were put to a test.** Eight tests passed, one passed with a caution and three
failed. That count is no score: the tests ask different things, and a pass is the pass of a rule,
not a proof that something works in a shop.

## The design's list of how results are verified, line by line

The frozen design ends with eight lines on how results are verified
([design.md](../design.md#how-results-are-verified)). This is where each one stands.

| The line of the design | Where it stands |
| --- | --- |
| Row counts and totals in BigQuery equal the raw files. dbt tests pass on every change. | **Holds.** Each raw count equals the Kaggle file and the published figure ([raw_data.md](../raw_data.md)), and the checks of dbt run on every change that touches what they read. |
| A test fails the build if any feature uses data from after its cut-off date. | **Holds.** A check at every build counts every feature a second time, and the tests make a feature look ahead on purpose to see the guards fail ([target_and_features.md](../target_and_features.md)). |
| Every model is judged on later weeks it never saw and is compared with a simple baseline. A model that does not beat the baseline is reported as such. | **Holds, with one thing to say.** The purchase model and the ranked list were judged on later weeks and found more buyers than their simple rules. The rule for vouchers was judged on customers that its models had not learned from, and it did not win: a simple order came out ahead of it, and its page says so. The one thing to say: the two models behind the final list could not be judged themselves, because the data ends before their week. Each is made by a recipe that was judged on earlier weeks ([final_list.md](../final_list.md)). |
| Uplift results come from held-out random-test data. Voucher groups are checked for balance first. | **Holds, with a caution.** The balance was checked first and passed by its line. Its page still names three facts in which the two groups differ by more than chance explains ([voucher_test.md](../voucher_test.md)). |
| The app is opened in a clean browser by an automated test. Numbers on screen equal the warehouse. | **Open.** The line was written for an app in this repository. The dashboard is built in Power BI outside it and is set aside for now, so nothing in this repository checks a number on a screen. |
| Every number in a weekly brief is checked by code against the data. | **Holds, in a stricter way.** Code writes every number of a brief itself, and a number in the paragraph of the model has to be one of them. |
| The assistant is scored on a question set with known answers. | **Holds.** The answers were first scored on saved copies of the tables, and BigQuery had the last word on 31 Dec 2026 ([ask_the_data.md](../ask_the_data.md)). |
| A fresh clone rebuilds the results with one documented command. | **Holds in part.** One command writes every result page again from the saved tables, and one command runs every test, with no account and no key. To build the tables themselves anew takes accounts of one's own and five jobs that are started by hand, in the order that the front page lists. One of them, "Build the tables", does all the building and checking. |

## What a marketing team can take from the whole project

- **Past purchases say most of what a model says.** How often and how recently a customer bought
  orders the customers almost as well as the best model. Start with the rule, and add the model
  where its small lead pays.
- **Plain groups are worth having next to a score.** Everybody can read them, and they hold for a
  year as an order, though not as fixed boxes.
- **What a customer bought before is the best first guess at what to show them.** A ranked list
  adds to it, mostly through products that are bought together.
- **Who buys at reduced prices is not who needs a discount.** Purchases show the first at best. The
  second needs a test in which chance decides, and such a test needs many customers.
- **Set the rule before the result.** Three of the twelve tests failed. Each of those was worth
  knowing, and none of them would have been found if the rule had been written afterwards.

## Mistakes found on the way

- **A sentence of the first draft told the story the wrong way round.** It said that the project
  turned to a published test because the check of reduced prices had said "no". The design had a
  real test behind the discount question from its first day. What the "no" changed was smaller: a
  customer's habit of buying at reduced prices became a guess, and is treated as one. The sentence
  was changed before it was pushed.
- **The front page counts its links.** Tests of earlier steps make sure that the front page leads
  to some pages an exact number of times. So the table of the case study leads to the summary of
  each page, which is also the better place for a reader to land.
- **A note said too much.** A first note on this stage said that every numbered step of the design
  was built. Steps 5.3 to 5.5, the dashboard, the look-up page and their deployment, are not built
  in this repository. The note was changed before it was pushed, and this page lists those steps
  as open.

## What was decided

All of these are Claude's decisions of 30 Dec 2026, and the owner can change each one.
[decisions.md](../decisions.md#during-stage-7) has the reasons.

- **What "case study" means.** A short part at the top of the front page that tells the whole
  story, with one table of every test. The longer findings stay below it.
- **The case study says who did what.** The owner set the goal and made the decisions, and an AI
  coding assistant wrote the code and the pages under written rules. The repository shows that in
  every commit, so the front page says it in plain words.
- **One command for all result pages.** It makes the last line of the design's list true as far as
  a fresh clone can go without accounts.
- **The material for presenting the project stays outside the repository**, as the design says.
- **The walkthroughs of stages 6 and 7 were written before the things that had waited for
  January 2027.** They are brought up to date as those are done, the first time on 31 Dec
  2026, for the merge of the side branch.

## Where human judgement comes in

- **How the project is presented is the owner's.** The words of the case study, what it leads with
  and whether it says who did what can all be changed.
- **The open questions stay the owner's.** How to go on with the discount score, how small a count
  may be shown, where the line between yes and no for vouchers lies, and whether a larger hosted
  model takes the place of the small one, which would need a key that only the owner can create.
- **What comes after the build.** The ideas in [improvements.md](../improvements.md) waited for
  this stage to end. Which of them is worth building is a decision about what the project is for.

## What it cost

Nothing. The stage read nothing in BigQuery and stored nothing. The jobs of this repository stayed
inside the free limits of BigQuery and of GitHub Actions through the whole build.

## What is still open

- **The four things that had waited for January 2027.** All four are done. BigQuery had the last
  word on the scores of the test of the models on 31 Dec 2026. The code of stage 6 moved from its
  side branch to `main` on 31 Dec 2026, and the weekly run is on its schedule since then: its
  first scheduled run is due on Wednesday 6 Jan 2027. The table of the tests in BigQuery got its
  eleventh and twelfth row on 31 Dec 2026, for the rule for vouchers and for the assistant: code
  had written both rows on 30 Dec 2026. They had waited because a change to code on
  `main` lets GitHub's checks read in BigQuery, and the free allowance of December was nearly
  used up. On 31 Dec 2026 the owner asked for the last steps to be quick, so they were done on
  that day.
- **The dashboard, the customer look-up page and their deployment.** These are steps 5.3 to 5.5
  of the design. They are built outside this repository, and the owner has set the dashboard
  aside for now. [The walkthrough of stage 5](stage_5.md) says where they stand.
- **The questions for the owner** that are listed above.
- **The Google account.** Before about 24 Mar 2027 the owner has to activate the full account, or
  Google stops the project ([setup.md](../setup.md)).

## Words used in this stage

- **Case study:** a short account of a piece of work: the problem, what was done, what came out and
  what was learned.
- **Verdict:** the sentence that a check in code decides, by a rule that was written down before
  the result.
- **Baseline:** something simple that a model has to beat, such as a rule that needs no model.
- **Pass line:** a condition that has to hold for a test to pass.
- **Fresh clone:** a new copy of the repository on another machine, with nothing else on it.

## Next

Nothing new is started without the owner. The four things that had waited for January 2027 are
done: BigQuery's last word, the merge, the weekly schedule and the load of the table of the
tests. This walkthrough and the one of stage 6 were brought up to date for each of them, the
last time on 31 Dec 2026.
