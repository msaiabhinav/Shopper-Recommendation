# The result tables

Step 1.2 answered ten business questions. The answers are on the
[findings page](findings.md). This page is about what stands behind them: the 14 small tables
that hold the answers, how they are checked, how a number gets from BigQuery onto the findings
page, and what it costs.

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

A check that cannot fail proves nothing. `tests/test_clean_tables.py` breaks 29 rules on
purpose in a copy of the made-up tables and makes sure that the check for each rule fails. That
covers all 26 longer checks of the project, the 12 new ones among them.

## From BigQuery to the findings page

The repository and the logs of its jobs are public, and H&M's rules do not allow passing the
data on. So a number takes a guarded way onto the page.

1. **Build.** The job "Build the tables" builds the result tables from the full data and runs
   all checks.
2. **Print.** The job "Print the answers" reads the 14 tables and prints them into its log and
   onto the page of the run. Before it prints, every table has to pass the rules below. If one
   table fails, nothing at all is printed.
3. **Save.** `collect_answers.py` reads the tables out of a saved copy of that log and writes
   them into `reports/business_questions`, one CSV file per table. Each table is printed with a
   fingerprint, a short code worked out from its text. The fingerprint has to fit, so a table
   that was cut or changed on the way is refused. The file `source.json` keeps the number of
   the run and all fingerprints.
4. **Write.** `findings.py` draws the charts and writes [findings.md](findings.md) from the
   saved files. No result is typed by hand. A claim in words, such as "fewer" or "in both
   years", is tested against the tables first, and the page is not written if one fails.

A test compares the page in the repository with the page that the code writes, and the saved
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

4. Draw the charts and write the page:

       uv run python -m retail.reports.findings

5. Run the checks and commit what changed in `reports/business_questions` and `docs`.

If the numbers have changed so much that a sentence of the page is no longer true, step 4 stops
and names the sentence. Then the sentence has to be written anew in `findings.py`.

## What this costs

Nothing so far. [setup.md](setup.md) explains the limits.

- **Storage.** The 14 result tables are too small to show in BigQuery's figures: the dataset
  `reporting` takes 0.0 MiB. Everything together still takes 6.36 GiB, which is 64% of the
  10 GiB that BigQuery stores for free.
- **Reading.** A build of the full tables with all 86 checks read 22.38 GiB and 22.61 GiB in
  two runs on 25 Dec 2026. In step 1.1 it was 15.62 GiB. The checks on every change read
  2.93 GiB and 2.95 GiB on the sample, where it was 1.86 GiB. These figures move a little with
  what BigQuery still remembers from the last 24 hours:
  [clean_tables.md](clean_tables.md#what-this-costs) explains that. BigQuery reads the first
  1,024 GiB of a month for free. A month with 100 changes and 10 full builds would read about
  520 GiB.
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
