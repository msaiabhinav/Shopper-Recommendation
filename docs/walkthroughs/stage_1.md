# Walkthrough of stage 1: clean tables, ten answers and one check

Stage 1 is the analyst's stage. It turned the raw files into tables that can be trusted, asked
them ten business questions, and checked one thing that a later step wanted to build on. No
model was built yet. A model is only as good as the tables under it, and nobody should build
one before knowing what the data says in plain counts.

This page tells what was done, in the order it happened, and what it means.

## The three steps

| Step | What it was | Finished |
| --- | --- | --- |
| 1.1 | Clean tables, with checks | 25 Dec 2026 |
| 1.2 | Ten business questions answered in SQL, with a findings page | 25 Dec 2026 |
| 1.3 | The markdown check: can a reduced price be read from the prices? | 25 Dec 2026 |

## What exists now

**Four clean tables.** They hold what the raw files hold, in a form that is safe to count with.
A day is a date and a price is a number, where the raw tables hold everything as text. A
customer has a short number in place of a code of 64 characters. Every purchase knows its week.
Nothing was removed: the clean purchases have exactly as many rows as the raw ones.

| Table | One row is | Rows |
| --- | --- | ---: |
| `fct_purchases` | one piece that a customer bought | 31,788,324 |
| `fct_customer_week` | one customer in one week in which they bought | 8,076,318 |
| `dim_customers` | one customer | 1,371,980 |
| `dim_articles` | one product | 105,542 |

[clean_tables.md](../clean_tables.md) describes them, and [erd.md](../erd.md) draws them with
every column and with the links between them.

**21 small result tables.** A result table holds totals only: one row is a week, a group of
customers or a part of the range, never a customer or a purchase. 14 of them answer the ten
questions. Seven belong to the markdown check. [result_tables.md](../result_tables.md) lists
them.

**Two pages of results.** [What the purchases say](../findings.md) answers the ten questions
with ten charts. [Can a markdown be read from the prices?](../markdown_check.md) has the check
with three charts. Code writes both pages from the saved result tables. No number on them is
typed by hand.

**108 data checks.** dbt runs them at every build, on the full tables and on the sample. Each
is a question whose answer has to be "nothing found", such as "which purchase has no customer?".

**Two more jobs on GitHub.**

| Job | When it runs | What it does |
| --- | --- | --- |
| Checks | On every change | As before, and now it also builds every table from the sample in BigQuery and runs all data checks on it |
| Build the tables | When started by hand | Builds the clean tables and the result tables from the full data and runs all data checks |
| Print the answers | When started by hand | Prints the result tables, after making sure that each one is a small table of totals |

## See it yourself

- **The answers.** Open the [findings page](../findings.md). The table at its top has the ten
  answers in one line each.
- **The check.** Open the [page of the markdown check](../markdown_check.md). Its first table
  has the four pass lines and what was found for each.
- **The tables.** Open [erd.md](../erd.md) for the picture. In
  [BigQuery](https://console.cloud.google.com/bigquery), the clean tables are in the dataset
  `marts` and the result tables in `reporting`.
- **A build.** Open
  [this run of "Build the tables"](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/51864181038).
  Near its end the log of dbt says "PASS=137". That is 3 views, 25 tables, 108 checks and the
  line that reports how much data BigQuery read.

## How the work was checked

A wrong number looks just like a right one. So nothing in this stage rests on one calculation.

- **The clean tables add up to the raw ones.** One check proves that the clean purchases are
  exactly the raw purchases: every purchase as often as in the raw table, and nothing else.
- **The result tables add up to the clean ones.** The figures of every week are counted a
  second time, straight from the clean purchases. Every customer is in exactly one group of
  each table about customers, and the parts of the range hold every product and every piece.
- **Every result table is worked out twice.** Once in SQL and once in plain Python, from a
  small set of made-up rows, and the two have to agree number by number. The made-up rows sit
  on each side of every limit, because that is where mistakes hide. They feed no result.
- **Every check is made to fail once.** A test breaks 35 rules on purpose and makes sure that
  the check for each rule notices. A check that cannot fail proves nothing.
- **The pages cannot drift from the tables.** A test writes each page once more and compares.
  A sentence such as "in both years" is tested against the tables before it is written.
- **Nothing public shows a small group.** No table, chart or log shows a count of 1 to 9
  customers. The job that prints the tables refuses to print if one does.

## Five things the ten answers taught us

1. **Sales are uneven, and alike in both years.** The highest weeks are in the second half of
   June. Then comes the week with Black Friday, and each year opens with a strong week in late
   September. A model that is judged on one week has to know what kind of week it is.
2. **The second year sold less.** Year 2 sold 11.2% fewer pieces than year 1, with almost as
   many customers. They came less often. So a comparison with the year before needs care.
3. **Half of the spend comes from a tenth of the customers.** The best tenth brings 51.1% of
   the spend and the lower half only 7.8%. Finding the customers who buy is worth the effort.
4. **Most customers come back soon.** Of the customers who bought in a week of year 1, 46.1%
   bought again within 4 weeks and 73.5% within 13 weeks. So how lately a customer bought is
   likely to say a lot about the next week. Stage 2 will test that.
5. **The range changes fast.** In year 2, 46.5% of the pieces sold came from products that had
   been on sale for under 13 weeks. A recommender that only knows old products misses almost
   half of what sells.

The [findings page](../findings.md) has all ten answers, with the numbers and what each one
cannot say.

## The markdown check, and why its "no" is a result

**The question.** A later step wanted to say for each customer whether they mostly buy
marked-down pieces. H&M's data has no column for that. It holds the price that was paid, and
nothing more. So step 1.3 asked whether a markdown can be told from the prices alone.

**The rules came first.** What "reduced" means, and what a "yes" needs, was written down and
pushed before the price tables were built from the data for the first time. Four pass lines
had to hold, each with a limit that is a round number. The order matters: somebody who sees
the numbers first can always find limits that make them look good.

**What was found.** Two of the four lines hold.

| Pass line | Needed | Found | Holds |
| --- | --- | --- | --- |
| Enough pieces are reduced, and not most of them | Between 10% and 50% | 42.8% | Yes |
| Three ways of finding the regular price agree | At least 90% | 94.2% | Yes |
| On busy days, reduced pieces were bought on a day whose most common price was reduced | At least 80% | 70.4% | No |
| A new product is seldom reduced in its first four weeks | At most half of the later share | 28.5% early, 51.1% later | No |

**What it means.** Reduced prices are real and easy to see. They are most common in the weeks
with Black Friday. But the price column mixes two things: a price cut for everybody, such as a
sale, and a lower price that only some buyers got on a day. The prices alone cannot keep the
two apart. So a label "this customer buys markdowns" would rest on a guess, and the project
does not build it as designed.

**Why this is worth keeping.** A check whose answer was fixed in advance, and that then said
"no", stopped a weak feature before anything was built on it. That is what the check was for.

**What it does not touch.** The question "who really needs a discount?" never rested on H&M's
prices. It is answered with a real random test from another company.

## A fault found on the way

After the price tables were built, every result table was compared with the copy that had
been saved before. One table of step 1.2 had changed, although neither the data nor its SQL
had: the table that sorts the customers into hundredths by what they spent. Up to 41 pieces
had moved between neighbouring hundredths.

The cause was the sort. Spend is a sum of decimal numbers, and BigQuery adds such numbers in
another order on every build, so the last digits of a sum change. Customers with the same
spend then stood in another order each time.

The table now sorts by a sum of whole numbers, which comes out the same in any order. After
the fix the full tables were built twice, and every count in all 21 tables was the same. No
figure on the findings page had changed. A new rule of the project follows from it: never
sort, rank or cut by a sum of decimal numbers.
[result_tables.md](../result_tables.md#the-same-on-every-build) has the details.

## What was decided

- **A week runs from Wednesday to Tuesday**, counted back from the last day of the data, so
  that the data ends with a full week.
- **A basket is a shopping day**: everything one customer bought on one day. The data has no
  order number.
- **No public table shows a count of 1 to 9 customers.** One week of the weekly table has no
  split by sales channel for that reason.
- **The sales channels stay "1" and "2".** No source confirms which is the shop and which is
  online.
- **The limits of the markdown check stay as they were set.** A new limit would be a new
  decision, and its page would have to say so.

[decisions.md](../decisions.md) has every decision of the stage with its reason.

## Where human judgement comes in

SQL counts. It does not know what is worth counting, or when a count may be believed. In this
stage that was the analyst's part:

- Choosing ten questions that a marketing team would ask, and saying for each one how it is
  counted. "How many customers come back?" has no answer until someone says within how many
  weeks.
- Saying what each answer cannot tell. The data shows that sales peak in June. It does not say
  that a sale was the reason.
- Writing down what a "yes" needs before looking, and then taking the "no".
- Not trusting a table that came out differently in two builds, although every check had
  passed.

## What it cost

Nothing. Everything in BigQuery takes 6.36 GiB of the 10 GiB that are stored for free. A build
of the full tables reads 31.70 GiB and a run of the checks on the sample about 4.2 GiB.
BigQuery reads the first 1,024 GiB of a month for free.

## What is still open

- **The markdown habit of step 3.3.** It is not built as designed. The owner decides whether
  it is left out or whether a narrower label is tried as a second attempt. On 25 Dec 2026 the
  owner chose to decide that when stage 3 is reached. Until then no label for reduced prices
  is used, also not by the models of stage 2.
- **The data for the discount question.** The coupon test cannot be used, and the owner has
  been asked to confirm its agreed replacement.
- **The sales channels.** Which is the shop and which is online is not confirmed.
- **The ten questions.** The owner can swap any of them for one that matters more.
- **The free trial.** Before about 24 Mar 2027 the owner activates the full Google Cloud
  account and then sets the daily limit on queries.

## Words used in this stage

| Word | What it means here |
| --- | --- |
| Clean table | A raw table with proper types, short keys and a week for every purchase. Nothing is removed |
| Fact table | A table of things that happened, such as purchases. Its name starts with `fct_` |
| Dimension table | A table of the things a fact is about, such as customers and products. Its name starts with `dim_` |
| ERD | A picture of the tables, their columns and the links between them |
| Result table | A small table of totals that answers a question. No row of it is a customer |
| Check | A question to the data whose answer has to be "nothing found" |
| Shopping day | Everything one customer bought on one day. The closest thing to a basket |
| Index | A number that compares with an average, which is 100 |
| Regular price | The price a product was sold at before any cut. The data names none, so it is worked out from the purchases |
| Reduced | Bought at 95 percent of the regular price or less |
| Pass line | One thing that has to be true for a "yes", with a limit that was set before looking |
| Fingerprint | A short code worked out from the text of a table, so that a changed table is noticed |

## Next

Stage 2 asks who is likely to buy. It starts with step 2.1: what exactly is predicted, and
which facts about a customer may be used for it.
