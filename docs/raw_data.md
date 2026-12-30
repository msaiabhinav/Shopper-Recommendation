# Raw data in the warehouse

Step 0.3 brought the three H&M files from Kaggle into BigQuery and counted them. This page says
what is there, how it got there and how it was checked.

Step 3.1 brought a second, much smaller data set into BigQuery: the voucher test behind the
discount question. It is another company's data and is kept apart from H&M's.
[The voucher test](#the-voucher-test) below has its counts.

## What is in BigQuery

| Table | One row is | Rows | Size |
| --- | --- | ---: | ---: |
| `raw.transactions_train` | one purchase: a day, a customer, a product, a price and a sales channel | 31,788,324 | 3.40 GiB |
| `raw.customers` | one customer | 1,371,980 | 203.2 MiB |
| `raw.articles` | one product | 105,542 | 36.8 MiB |

Loaded on 24 Dec 2026 by
[this run of the load job](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/51722698890).
The page of the run shows the same counts.

The tables hold the files as Kaggle delivers them. Every column is stored as text, so nothing is
rounded and no leading zero is lost. A value that is empty in the file is NULL in the table,
never an empty text. Step 1.1 built clean tables from them, with real dates and numbers:
[clean_tables.md](clean_tables.md) describes those.
[data_card.md](data_card.md) says what each column means and what was measured in the tables.

A second dataset, `raw_sample`, holds the same three tables for about one customer in ten. See
[The sample](#the-sample) below.

## How the load job works

The job is the file `.github/workflows/load_raw.yml`. Its code is in `src/retail/ingest/`.
To run it, open the **Actions** tab of the repository, choose **Load raw data** and click
**Run workflow**. A run takes about four minutes. Running it again replaces the tables with the
same content.

1. It downloads the three files from Kaggle to the temporary disk of the run.
2. For each file it checks the column names and counts the rows.
3. It sends the file to BigQuery, which turns it into a table in the dataset `raw`.
4. It writes the rows of the sampled customers to a second file and loads that into
   `raw_sample`.
5. It asks BigQuery how many rows each table has and compares the numbers.
6. dbt runs the checks that need only the raw tables.

The choice **none** in the "Run workflow" box skips steps 1 to 5 and only runs the checks.

### What the job does not keep

The rules of the H&M competition do not allow passing the data on to people who have not
accepted those rules. This repository is public, and so are the logs of its jobs. So:

- The files exist only on the temporary disk of the run. GitHub wipes it when the run ends.
- The job saves no artifact and uses no cache.
- The log shows counts, never rows. A failed check says how many rows broke a rule, not which.
- The tables are in the owner's private Google Cloud project.

## How the counts are checked

For every table four numbers must be equal. If one differs, the job fails.

| Number | Where it comes from |
| --- | --- |
| Rows in the file | The job reads the whole file from Kaggle and counts, before anything is loaded. |
| Rows BigQuery loaded | BigQuery's own report of the load. |
| Rows counted in BigQuery | A count query on the finished table. |
| Published figure | The row count that others report for the same file. |

The result of the run:

| Table | Rows in the file | Rows BigQuery loaded | Rows counted in BigQuery | Published figure | Result | Size in BigQuery |
| --- | ---: | ---: | ---: | ---: | --- | ---: |
| `raw.articles` | 105,542 | 105,542 | 105,542 | 105,542 | all equal | 36.8 MiB |
| `raw_sample.articles` | 105,542 | 105,542 | 105,542 |  | all equal | 36.8 MiB |
| `raw.customers` | 1,371,980 | 1,371,980 | 1,371,980 | 1,371,980 | all equal | 203.2 MiB |
| `raw_sample.customers` | 139,543 | 139,543 | 139,543 |  | all equal | 20.7 MiB |
| `raw.transactions_train` | 31,788,324 | 31,788,324 | 31,788,324 | 31,788,324 | all equal | 3.40 GiB |
| `raw_sample.transactions_train` | 3,237,032 | 3,237,032 | 3,237,032 |  | all equal | 354.2 MiB |

The published figures are the row counts that other people report after loading the same files.
Table 1 of the paper
[Multimodal Product Recommendations via LLMs](https://www.mahal.dev/_static/multimodal-product-recommendations-using-llms.pdf)
gives 105,542 products, 1,371,980 customers and 31,788,324 transactions.
[A public Kaggle notebook](https://www.kaggle.com/code/saadelkouari/h-m-recommendation-system-code)
shows the same three numbers.

## The sample

The checks that GitHub runs on every change should be quick and should read little data. So the
load job also keeps a sample: about one customer in ten, with every purchase they made.

- **The rule.** A customer id is a long random-looking code written with the characters 0 to 9
  and a to f. The sample keeps the ids that start with `00`, `01`, `02` and so on up to `19`.
  That is 26 of the 256 possible beginnings. In SQL: `substr(customer_id, 1, 2) < '1a'`.
- **The result.** 139,543 of 1,371,980 customers (10.17%), with 3,237,032 of 31,788,324
  purchases (10.18%).
- **Products are not sampled.** The product table is small, and every purchase needs its product.
- **Why whole customers.** The project looks at what each customer does over time. A random
  tenth of all rows would leave every customer with a history full of holes.

The sample is for checks only. Every result of the project comes from the full tables.

## The voucher test

The discount question of stage 3 needs a real test, in which chance decided who got a
discount. H&M's data holds none. The online shop Lazada published the results of such a test
with the research paper DESCN (KDD 2022), and the owner chose it on 28 Dec 2026.
[data_card.md](data_card.md#2-the-voucher-test-lazada) says what the data is, what its authors
say about it and what they leave open. The project only reads those published results. It
sends nothing to anybody.

| Table | One row is | Rows | Size |
| --- | --- | ---: | ---: |
| `raw_voucher_test.random_part` | one customer of the part in which chance decided who got a voucher, with all 86 columns of the file | 181,669 | 108.1 MiB |
| `raw_voucher_test.targeted_part` | one customer of the part in which the shop chose who got a voucher, with three columns of the file | 926,669 | 17.6 MiB |

Loaded on 28 Dec 2026 by
[this run of the job "Load the voucher test"](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52341586231).
The page of the run shows the same counts. Together the two tables take 125.7 MiB.

The job is the file `.github/workflows/load_voucher_test.yml`, and its code is in
`src/retail/discount/`. It is started by hand and takes about a minute and a half.

1. It downloads one archive from GitHub to the temporary disk of the run: 101,629,017 bytes.
   `src/retail/discount/voucher_test.py` names the address.
2. It checks the two fingerprints that are published for the archive. A fingerprint is a
   long code that is worked out from every byte of a file, so a file that was changed has
   another one.
3. It takes the two files of the test out of the archive and checks the fingerprint that
   the authors' page shows for each.
4. It counts the four groups of each file: the customers with a voucher and without one,
   and how many of each responded. It compares them with the counts that the authors
   publish.
5. Only then does it load. The random part goes in whole. From the targeted part it loads
   three columns: the number of the row, who got a voucher and who responded. Every column
   is stored as text, as in the H&M tables.
6. It asks BigQuery how many rows each table has and compares the numbers with the files.

If one check fails, nothing is loaded. The result of the run:

| File | Group | Customers in the file | Of them responded | The authors publish | Result |
| --- | --- | ---: | ---: | --- | --- |
| `full_testset.csv`, the random part | with a voucher | 94,682 | 3,503 | 94,682 and 3,503 | all equal |
| `full_testset.csv`, the random part | without a voucher | 86,987 | 2,893 | 86,987 and 2,893 | all equal |
| `full_trainset.csv`, the targeted part | with a voucher | 205,480 | 11,638 | 205,480 and 11,638 | all equal |
| `full_trainset.csv`, the targeted part | without a voucher | 721,189 | 6,810 | 721,189 and 6,810 | all equal |

The job found two more things, and the SQL of step 3.1 relies on both. Every row has a
number of its own in the column `data_id`. And every value of the 83 facts about a customer
is written as a plain number.

**Why only three columns of the targeted part.** Step 3.1 shows that part next to the test
and needs no more of it: who got a voucher and who responded. All 86 columns of its 926,669
rows would take about five times the space of the random part, of the 10 GiB that BigQuery
stores for free. If a later step needs the facts of that part, the owner is asked first.

**What the job does not keep.** The files are another company's data. They exist only on the
temporary disk of the run, and the job removes them at its end. It saves no artifact and uses
no cache. Its log shows counts and sizes, never a value from inside a file. The tables are in
the owner's private Google Cloud project, in a dataset of their own, and no table joins them
with an H&M table. The voucher test has no sample: it is small enough to be read whole.

## The first checks on the data

dbt runs fourteen checks on the raw tables. Step 0.3 wrote the first eleven. Step 1.1 added
the last three, because the clean tables rely on them. All but one are written down in
`dbt/models/staging/sources.yml`. The check on the form of the product ids is a query of its
own in `dbt/tests`.

| What is checked | Checks | Full tables | Sample |
| --- | ---: | --- | --- |
| Every customer has an id, and no id appears twice | 2 | passed | passed |
| Every product has an id, and no id appears twice | 2 | passed | passed |
| Every purchase has a day, a customer, a product, a price and a sales channel | 5 | passed | passed |
| Every purchase belongs to a customer in the customer table | 1 | passed | passed |
| Every purchase is of a product in the product table | 1 | passed | passed |
| The two flags of a customer, `FN` and `Active`, hold `1.0` or nothing | 2 | passed | passed |
| Every product id has ten digits and starts with 0 | 1 | passed | passed |

After every change to `main`, GitHub first runs the checks that need no data. Then dbt builds
the clean tables from the sample in BigQuery and runs all 50 checks: these fourteen and the 36
on the clean tables, which [clean_tables.md](clean_tables.md) describes.

In the log of that run dbt ends with "PASS=58". That is 3 views, 4 tables and 50 checks. The
last line is not a check. It is the line that reports how much data the run read.

Since step 1.2 the same run also builds 14 result tables and runs 36 more checks, so it ends
with "PASS=108": 3 views, 18 tables, 86 checks and the line about the data read.
[result_tables.md](result_tables.md) describes them.

Since step 1.3 it builds seven more result tables and runs 22 more checks, so it ends with
"PASS=137": 3 views, 25 tables, 108 checks and that line.

Since step 2.1 it builds two more views and two more result tables and runs 18 more checks, so
it ends with "PASS=159": 5 views, 27 tables, 126 checks and that line.

Since step 2.2 a build has three parts. The first is the run above, and it still ends with
"PASS=159". The second is the job that compares the models. The third builds five more result
tables and runs 71 more checks, so it ends with "PASS=77": 5 tables, 71 checks and that line.
That makes 197 checks.

Since step 2.3 a build has four parts. The replay of the live weeks runs after the job that
compares the models. The last part then builds seven result tables and runs 108 checks, so it
ends with "PASS=116": 7 tables, 108 checks and that line. That makes 234 checks.

Since step 2B.1 the first part also builds the table of the customer groups and three more
result tables and runs 34 more checks, so it ends with "PASS=197": 5 views, 31 tables,
160 checks and that line. The last part builds one more result table and runs 6 more checks,
so it ends with "PASS=123": 8 tables, 114 checks and that line. That makes 274 checks.

Since step 2B.2 the first part also builds the table of the moves between the groups and two
more result tables and runs 34 more checks, so it ends with "PASS=234": 5 views, 34 tables,
194 checks and that line. The last part is as it was. That makes 308 checks.

Since step 4.1 the first part also builds the table of the best-sellers, the table of the hits
of the two simple lists and four more result tables and runs 43 more checks, so it ends with
"PASS=283": 5 views, 40 tables, 237 checks and that line. The last part is as it was. That
makes 351 checks.

Since step 4.2 a build has five parts. The what-to-show job runs after the replay and makes
the ranked lists. The last part then builds seven more result tables and runs 74 more checks,
so it ends with "PASS=204": 15 tables, 188 checks and that line. The first part is as it was.
That makes 425 checks.

Since step 4.3 a build has six parts. The job of the live lists runs after the what-to-show
job and makes the ranked lists of the 12 live weeks. The first part also builds the table of
the best-sellers of the live weeks and runs 8 more checks, so it ends with "PASS=292":
5 views, 41 tables, 245 checks and that line. The last part builds ten more result tables and
runs 108 more checks, so it ends with "PASS=322": 25 tables, 296 checks and that line. That
makes 541 checks.

Since step 3.1 the first part also builds the two views and the three result tables of the
voucher test and runs 40 more checks, so it ends with "PASS=337": 7 views, 44 tables,
285 checks and that line. The last part is as it was. That makes 581 checks. Twelve of the
40 are checks on the two raw tables of the voucher test: every row has a number in `data_id`
and no number appears twice, and the two columns that say who got a voucher and who responded
hold a 0 or a 1 and are never empty.

Since step 3.3 the first part also builds the table of what the buyers of the live weeks
paid and runs 7 more checks, so it ends with "PASS=345": 7 views, 45 tables, 292 checks and
that line. The last part builds the table of the discount scores and six more result tables
and runs 47 more checks, so it ends with "PASS=376": 32 tables, 343 checks and that line.
That makes 635 checks. The job "Build the discount score" builds those eight tables alone
and ends with "PASS=63": 8 tables, 54 checks and that line.

Since step 5.1 a build has eight parts. Two jobs of the final list run after the job of the
live lists: the first gives every customer of the list a score of the purchase model, and
the second makes twelve products for each of them. The first part also builds the view with
the features of the week of the list and the table of its best-sellers and runs 13 more
checks, so it ends with "PASS=360": 8 views, 46 tables, 305 checks and that line. The last
part builds the stored list, four views on it and six more result tables and runs 89 more
checks, so it ends with "PASS=476": 4 views, 39 tables, 432 checks and that line. That
makes 737 checks. The job "Build the final list" builds those thirteen tables and views
alone, with the two jobs between its two runs of dbt. The first run ends with "PASS=16":
1 view, 1 table, 13 checks and that line. The second ends with "PASS=101": 4 views,
7 tables, 89 checks and that line.

Since step 5.2 the first part also loads two small files of the repository, the table of
every test of the project, and runs 36 more checks, so it ends with "PASS=398": 8 views,
46 tables, 2 loaded files, 341 checks and that line. The last part still ends with
"PASS=476". That makes 773 checks. The job "Load the table of tests" loads those two files
alone and ends with "PASS=39": 2 loaded files, 36 checks and that line.

Since step 3.2 a build has nine parts. The job of the yes or no rule for vouchers runs after
the two jobs of the final list: it learns on the voucher test and gives every customer of
that test three scores. The first part also builds two views and three tables of that step
and runs 32 more checks, so it ends with "PASS=435": 10 views, 49 tables, 2 loaded files,
373 checks and that line. The last part builds four more result tables and runs 50 more
checks, so it ends with "PASS=530": 4 views, 43 tables, 482 checks and that line. That makes
855 checks. The job "Build the discount tables" builds the tables of steps 3.1 and 3.2 alone,
with the job of the rule between its two runs of dbt. The first run ends with "PASS=83":
4 views, 6 tables, 72 checks and that line. The second ends with "PASS=55": 4 tables,
50 checks and that line.

## What this costs

Nothing so far, and the figures below show how far the project is from the free limits.
[setup.md](setup.md) explains the limits and the free trial.

- **Loading** data into BigQuery is free.
- **Storage.** The six raw tables of H&M's data take 4.03 GiB together, and the two of the
  voucher test 125.7 MiB. With the clean tables of step 1.1,
  6.36 GiB were stored, since step 2.1 it was 6.49 GiB, and since step 2.2, with the scores of
  the best model, it was 6.78 GiB. Since step 2.3, with the scores of the replay, it was
  7.07 GiB. Since step 2B.1, with the table of the customer groups, it was 7.19 GiB. Since
  step 2B.2, with the table of the moves between the groups, it was 7.35 GiB. Since
  step 4.1, with the hits of the two simple lists, it was 7.37 GiB. Since step 4.2, with
  the ranked lists, it was 7.48 GiB. Since step 4.3, with the ranked lists of the live
  weeks, it was 7.59 GiB. Since step 3.1, with the two tables of the voucher test, it was
  7.71 GiB. Since step 3.3, with the discount scores of the live weeks and what their buyers
  paid, it was 8.33 GiB. Since step 5.1, with the final list, its scores and its products,
  it was 8.57 GiB. Since step 3.2, with the customers of the voucher test and their scores,
  it is 8.63 GiB. BigQuery stores the first 10 GiB of a month for free.
- **Reading.** BigQuery charges for the amount of data its queries read, and the first
  1,024 GiB of a month are free. In step 0.3 one run of the eleven checks read 5.98 GiB on the
  full tables and 0.63 GiB on the sample. dbt prints this figure at the end of every run.
  [clean_tables.md](clean_tables.md) has the figures for a build of the clean tables.
- **Reading nothing.** BigQuery keeps the answer of every query for about 24 hours. If the same
  check runs again and the tables have not changed, BigQuery reads nothing and the figure is
  0.00 GiB
  ([Google's page on kept results](https://docs.cloud.google.com/bigquery/docs/cached-results)).
