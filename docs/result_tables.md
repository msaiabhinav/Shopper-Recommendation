# The result tables

Step 1.2 answered ten business questions. The answers are on the
[findings page](findings.md). This page is about what stands behind them: the 14 small tables
that hold the answers, how they are checked, how a number gets from BigQuery onto the findings
page, and what it costs.

Step 1.3 added seven tables of the same kind for the [markdown check](markdown_check.md). They
take the same way onto their page, and they have
[a part of their own](#the-tables-of-the-markdown-check) further down.

Step 2.1 added two more for the page on [the target and the features](target_and_features.md)
of stage 2. [Their part](#the-tables-of-the-target-and-the-features) comes after that.

## What was built

dbt builds one or more small tables for each question, in the dataset `reporting`. A result
table holds totals only. One row is a week, a group of customers or a part of the range. It is
never a customer or a purchase.

| Question | Table | One row is | Rows |
| ---: | --- | --- | ---: |
| 1 and 3 | `kpi_weekly` | one week: customers, shopping days, pieces and spend, in total and by sales channel | 105 |
| 2 | `sales_year_on_year` | one quarter, or the whole year: year 2 next to year 1 | 5 |
| 3 | `customers_by_channel_use` | the customers who used only channel 1, only channel 2, or both | 3 |
| 4 | `return_rates` | a length of time: the share of customers who bought again within it | 7 |
| 5 | `spend_by_customer_percentile` | one hundredth of the customers, sorted by spend | 100 |
| 6 | `customers_across_years` | the customers kept, lost or new from year 1 to year 2 | 3 |
| 7 | `customers_by_age_group` | one age group | 9 |
| 8 | `baskets_by_size` | the shopping days with so many pieces | 7 |
| 8 | `baskets_by_channel` | the shopping days in one channel, in the other, or in both | 4 |
| 8 | `baskets_by_channel_and_size` | the two above together | 20 |
| 9 | `sales_by_index_group` | one index group, such as Ladieswear | 5 |
| 9 | `sales_by_product_group` | one product group, such as Shoes | 19 |
| 9 | `sales_by_index_and_product_group` | one index group and one product group together | 61 |
| 10 | `range_newness_weekly` | one week of year 2: how many of its pieces came from new products | 52 |

Built from the full data on 25 Dec 2026 by the job "Build the tables":
[this run](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/51828216966).

The SQL is in `dbt/models/reporting`. Every file starts with a note in plain words on what it
counts and how. `dbt/models/reporting/reporting.yml` describes every column, and BigQuery shows
those descriptions next to the columns. [decisions.md](decisions.md) says why each answer is
counted the way it is.

The app and the weekly brief of the later stages read these tables. They never read the
purchases.

## The tables of the markdown check

Step 1.3 asks whether a reduced price can be read from the prices. Its answer and its charts
are on the page of the [markdown check](markdown_check.md). Seven more tables in `reporting`
hold the numbers. Their names start with `markdown_`.

| Table | One row is | Rows |
| --- | --- | ---: |
| `markdown_price_levels` | the products that were sold at so many different prices | 8 |
| `markdown_depth` | one whole percentage of the regular price, with the pieces that cost so much | 106 |
| `markdown_methods` | one combination of the answers that three ways of finding the regular price give | 5 |
| `markdown_same_day` | the days of a product with so many pieces: did the buyers pay the same? | 6 |
| `markdown_by_weeks_on_sale` | one week in the life of the products first sold in year 2 | 52 |
| `markdown_weekly` | one week of the data: the share of its pieces that were reduced | 105 |
| `markdown_by_channel` | one sales channel | 2 |

Built from the full data on 25 Dec 2026, for the first time by
[this run](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/51862263852).
The rules of the check were pushed before that run started:
[decisions.md](decisions.md) has them.

**Three shared steps that are not stored.** All seven tables need the same three steps first:
the prices that were paid for each product on each day, the regular price of each product, and
the label "reduced" for each price. These steps are the three files in
`dbt/models/intermediate`. dbt does not store them as tables. It pastes their SQL into every
table that uses them. That costs no storage, and it is why a build now reads more data than
before.

**What the tables count.** Pieces, products and product days. A product day is one product in
one sales channel on one day. None of the seven counts customers, and the weekly table is not
split by sales channel, so the week whose split `kpi_weekly` hides stays hidden.

**22 new checks**, 108 in all. They pass on the full data and on the sample.

| What is checked | Checks |
| --- | ---: |
| The key of each table is filled and appears once, and a sales channel is 1 or 2 | 16 |
| Six tables sort every piece that was ever sold into groups, and each adds up to all pieces of the purchases. The products of the price levels add up to all products that were ever sold | 1 |
| Five tables count the reduced pieces, each in another way, and all find the same number. A row is marked as reduced exactly up to the limit | 1 |
| The three ways of finding the regular price fit together: a piece that is reduced against a lower regular price is also reduced against the highest price | 1 |
| The days of a product fit together: the pieces fit the size of the day, a day with one piece has one price, and no figure is larger than the one it is a part of | 1 |
| The weeks are exactly the weeks of `kpi_weekly`, with the same pieces | 1 |
| The weeks of a product's life fit together: week 0 holds every product first sold in year 2, as `range_newness_weekly` counts them, and no later week holds more products | 1 |

The six longer checks are queries in `dbt/tests`, and `tests/test_clean_tables.py` breaks the
rule of each one on purpose to see it fail.

The second calculation in plain Python covers these tables too. It runs on the made-up rows
of step 1.2 and on a second set (`tests/test_markdown_check.py`), built so that a piece sits on
each side of every limit and often right on it: a price at exactly 95 percent of the regular
price, a product day of exactly 10 pieces, a product that sold exactly a tenth of its pieces at
its full price. The made-up rows feed no result.

The answer of the check is not typed either. `src/retail/reports/markdown_check.py` holds the
limits of the four pass lines and works out "yes" or "no" from the saved tables.

## The tables of the target and the features

Stage 2 asks who is likely to buy in the next week. Step 2.1 says what exactly is predicted,
for whom and from which facts about a customer, and takes a first look. The page of
[the target and the features](target_and_features.md) has the words and the charts. Two more
tables in `reporting` hold its numbers. Their names start with `target_`.

| Table | One row is | Rows |
| --- | --- | ---: |
| `target_weekly` | one week that is predicted: how many customers get a score, how many of them bought, and how many of the week's buyers had no score | 52 |
| `target_by_feature_band` | one group of one of three features: how many of its customers bought in the following week | 19 |

Built from the full data on 25 Dec 2026, for the first time by
[this run](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/51875589164).
What is predicted and from which features was pushed before that run started:
[decisions.md](decisions.md#during-stage-2) has the rules.

**Two views that are not stored.** Both tables read `features_customer_week` and
`labels_customer_week` in `marts`. These hold one row for each scored customer in each of the
52 weeks: 50,967,878 rows. They are views, so BigQuery stores nothing for them and works the
rows out from `fct_customer_week` whenever they are read.
[clean_tables.md](clean_tables.md#what-was-built-on-them-next) and [erd.md](erd.md) describe
them.

**What the tables count.** Customers, and customers in a week. So the rule about small groups
applies to every count in them. The smallest count in the two tables is 5,640 customers.

**The live weeks stay empty.** The last 12 weeks of the data are kept for judging the model.
`target_weekly` has a row for each of them and says how many customers get a score, which is
known on the first day of the week. The five columns about what happened in the week are left
empty there. `target_by_feature_band` counts the 40 weeks before them only. A check makes sure
of both.

**18 new checks**, 126 in all. They pass on the full data and on the sample.

| What is checked | Checks |
| --- | ---: |
| The two new columns of `fct_customer_week` are filled, every customer of the two views is in `dim_customers`, and the keys of the two result tables are filled and appear once | 10 |
| Each view has one row for each customer and week, and the two views have the same rows | 3 |
| No feature uses a purchase from its cut-off date on. The pieces, the shopping days, the spend and the last purchase of every row are counted a second time, day by day and straight from the purchases | 1 |
| The features of a row fit together: no shorter stretch of time holds more than a longer one, and every figure stays in its range | 1 |
| The label says "bought" exactly when the customer has a purchase in that week | 1 |
| `target_weekly` adds up to the labels, to the purchases and to `kpi_weekly`, has exactly the 52 weeks of year 2, and is empty where it would say what happened in a live week | 1 |
| The groups of each feature hold every scored customer of the 40 weeks to learn from exactly once | 1 |

The eight longer checks are queries in `dbt/tests`. Two older checks on `fct_customer_week`
were made longer as well, for its two new columns.

**The same tables, worked out twice.** `tests/test_target_and_features.py` works out every
feature, every label and both result tables once more in plain Python, day by day, on made-up
rows that sit on each side of every limit. The same file removes every purchase from a cut-off
date on and makes sure that no feature up to that week changes. It also makes a copy of the
features look ahead on purpose, and both guards have to notice. The made-up rows feed no
result.

## How the tables are checked

A result table is easy to get wrong without anyone noticing. A join that loses a few customers
still gives a number, and the number looks fine. So every table has to add up to the clean
tables it is built from, and it is worked out twice.

### Checks in dbt

Step 1.2 added 36 checks. With the 50 of step 1.1 that makes 86. All of them pass on the full
data and on the sample.

| What is checked | Checks |
| --- | ---: |
| The key of each table is filled and appears once, so no week, group or part is there twice | 24 |
| The weekly figures equal the purchases. Every figure of every week, in total and by channel, is counted a second time, straight from the clean purchases | 1 |
| The two years add up: four quarters make the year, and the year equals its 52 weeks | 1 |
| Every customer is in exactly one group, with all pieces and all spend: by channel use, by hundredth of spend, by age group, and as kept, lost or new | 4 |
| The return rates fit together. Nobody comes back within a short time who has not come back within a longer one | 1 |
| The shopping days add up to the customer-weeks, and the three tables about them agree | 2 |
| The parts of the range hold every product and every piece sold, and the three tables about them agree | 2 |
| The figures about new products fit together, and the weeks are exactly the weeks of year 2 | 1 |

The 12 longer checks are queries in `dbt/tests`. Each returns what breaks a rule, so it passes
when it returns nothing. The other 24 are written next to their column in `reporting.yml`.

### A second, independent calculation

`tests/test_result_tables.py` builds all tables from a small set of made-up rows in a local
database. Then it works out every result table once more in plain Python, straight from the
made-up raw rows and without any of the SQL, and compares the two, number by number.

The made-up rows are chosen to sit on every edge of the rules: a customer who buys exactly at
the end of a time limit, a shopping day of exactly 9 and one of exactly 10 pieces, an age on
each side of every age group, a product that is never sold. A test of its own makes sure that
these cases stay in the rows. The made-up rows feed no result.

While the SQL was written, 35 faults were put into it on purpose, one at a time, such as a
limit moved by one or a join turned around. One fault was missed at first: "up to 9 pieces"
had become "up to 10", and no made-up shopping day had exactly 10 pieces. So the made-up rows
got a case on each side of every limit. After that the tests noticed all 35. This was done once
by hand. It is not part of the automatic tests.

### Checks that can fail

A check that cannot fail proves nothing. `tests/test_clean_tables.py` breaks 43 rules on
purpose in a copy of the made-up tables and makes sure that the check for each rule fails. That
covers all 40 longer checks of the project: the 12 of step 1.2, the six of step 1.3 and the
eight of step 2.1 among them.

## From BigQuery to the pages

The repository and the logs of its jobs are public, and H&M's rules do not allow passing the
data on. So a number takes a guarded way onto the page.

1. **Build.** The job "Build the tables" builds the result tables from the full data and runs
   all checks.
2. **Print.** The job "Print the answers" reads all 23 result tables and prints them into its
   log and onto the page of the run. Before it prints, every table has to pass the rules below.
   If one table fails, nothing at all is printed.
3. **Save.** `collect_answers.py` reads the tables out of a saved copy of that log and writes
   them into `reports/business_questions`, `reports/markdown_check` and
   `reports/target_and_features`, one CSV file per table.
   Each table is printed with a fingerprint, a short code worked out from its text. The
   fingerprint has to fit, so a table that was cut or changed on the way is refused. The file
   `source.json` in each folder keeps the number of the run and all fingerprints.
4. **Compare.** Before it saves, `collect_answers.py` says how each table differs from the copy
   that was saved before: not at all, only in the last digits of decimal numbers, or really.
   [The part below](#the-same-on-every-build) says why that list has to be read.
5. **Write.** `findings.py` draws the charts and writes [findings.md](findings.md) from the
   saved files. `markdown_page.py` does the same for
   [markdown_check.md](markdown_check.md), and `target_page.py` for
   [target_and_features.md](target_and_features.md). No result is typed by hand. A claim in words, such
   as "fewer" or "in both years", is tested against the tables first, and the page is not
   written if one fails.

Tests compare each page in the repository with the page that the code writes, and the saved
files with their fingerprints. So a number that someone changes by hand is noticed.

**The rules for printing a table:**

- It has at most 120 rows. More would be a list of data, not a table of totals.
- No column names a single customer, product or home: no id, no key, no code, no age and no
  postal code.
- Every text in it is a plain label, such as "Both channels". Nothing looks like an id.
- No count of customers, shopping days or customer-weeks lies between 1 and 9. A count of
  nobody is fine.
- Every row has its own key.

The fourth rule is why one week of `kpi_weekly` has no split by sales channel. In the week from
29 Apr 2020 one channel had fewer than ten customers. The SQL leaves the split of such a week
empty, a check in dbt makes sure that it does, and the job would refuse to print if it did not.

The checks that GitHub runs on every change apply the same rules to the tables of the sample,
without printing a number. A number from the sample is not a result.

### Working out the answers again

1. Open the **Actions** tab of the repository, choose **Build the tables** and click
   **Run workflow**. When it has passed, do the same with **Print the answers**.
2. Save the log of the job as a text file. With GitHub's command-line tool, where `JOB` is
   the number at the end of the address of the job's page:

       gh api repos/msaiabhinav/Shopper-Recommendation/actions/jobs/JOB/logs > the_log.txt

3. Save the tables, with the number of the run from the address of its page:

       uv run python -m retail.reports.collect_answers --log the_log.txt --run 1234567890

   It prints how each table differs from the copy saved before. Read that list. A table that
   is marked as changed, although neither the data nor its SQL changed, is a fault to look
   into.

4. Draw the charts and write the three pages:

       uv run python -m retail.reports.findings
       uv run python -m retail.reports.markdown_page
       uv run python -m retail.reports.target_page

5. Run the checks and commit what changed in `reports` and `docs`.

If the numbers have changed so much that a sentence of a page is no longer true, step 4 stops
and names the sentence. Then the sentence has to be written anew, in `findings.py`, in
`markdown_page.py` or in `target_page.py`.

### The same on every build

The data does not change, so every build should give the same tables. Step 1.3 found one
table that did not. `spend_by_customer_percentile` puts the customers in a line by what they
spent and cuts the line into hundredths. Spend is a sum of decimal numbers. BigQuery does not
add such numbers in the same order on every build, so the last digits of a sum differ from one
build to the next. Customers who spent exactly the same then stood in another order each time,
and some changed sides at a cut. Between two builds 74 of the 100 rows had other counts of
pieces, by 41 pieces at most, in rows of 13,630 pieces and more. No figure on the findings page
changed.

The table now sorts by the spend as a whole number, in billionths of the data's price unit,
and customers who are level stand in the order of their customer number
([decisions.md](decisions.md) has the decision). A whole number adds up the same in any order.

After the fix the full tables were built twice on 25 Dec 2026 and printed twice (print runs
[51864362312](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/51864362312)
and
[51864785766](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/51864785766)).
The two prints were compared:

- Every count is the same in all 21 tables.
- Nine tables are the same in every digit: the seven tables of the markdown check,
  `return_rates` and `range_newness_weekly`. They hold counts and shares of counts only.
- The other twelve differ only in the last digits of decimal numbers such as spend. The
  comparison counts two decimal numbers as the same if they differ by less than a billionth of
  their size, and the pages round long before that.

The rule that follows is in `CLAUDE.md`: never sort, rank or cut by a sum of decimal numbers.

Step 2.1 built the full tables once more on 25 Dec 2026 (print run
[51875955009](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/51875955009)),
and the 21 tables of stage 1 were compared with their saved copies in the same way. The result
was the same again: every count the same, the same nine tables the same in every digit, and
the other twelve different only in the last digits of decimal numbers. The two new tables
hold counts and shares of counts only.

## What this costs

Nothing so far. [setup.md](setup.md) explains the limits.

- **Storage.** The 23 result tables are too small to show in BigQuery's figures. Everything
  together takes 6.49 GiB, which is 65% of the 10 GiB that BigQuery stores for free. It was
  6.36 GiB before step 2.1, which gave `fct_customer_week` two more columns. The three shared
  steps of the markdown check and the two views of stage 2 are not stored at all.
- **Reading.** A build of the full tables with all 126 checks read 36.28 GiB on 25 Dec 2026
  ([this run](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/51875589164)).
  With the 108 checks of step 1.3 it was 31.70 GiB, with the 86 checks of step 1.2 about
  22.5 GiB, and in step 1.1 it was 15.62 GiB. Each of the seven tables of the markdown check
  reads 1.2 GiB, because each works out the three shared steps anew. The two tables of step 2.1
  read 123.2 MiB and 184.9 MiB, and a check on one of the two views reads about as little: a
  view is worked out from `fct_customer_week`, which is small. The checks on every change read
  4.72 GiB on the sample, where it was 4.13 GiB and 4.16 GiB in step 1.3 and about 2.9 GiB in
  step 1.2. These figures move a little with what BigQuery still remembers from the last 24
  hours: [clean_tables.md](clean_tables.md#what-this-costs) explains that. BigQuery reads the
  first 1,024 GiB of a month for free. A month with 100 changes and 10 full builds would read
  about 835 GiB.
- **Printing.** The job "Print the answers" reads each small table as a whole and sends no
  query. BigQuery counts no data for that: Google lists this way of reading a table among the
  ones that cost nothing
  ([Estimate and control costs](https://docs.cloud.google.com/bigquery/docs/best-practices-costs#preview-data),
  read on 25 Dec 2026).

## What these tables cannot tell

They count what was sold, to whom and when. They cannot say why. The data holds no browsing, no
discounts, no returns, no currency and no order number. [data_card.md](data_card.md) lists
these gaps and says what follows from each, and the findings page repeats the ones that matter
for an answer.
