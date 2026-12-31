# The clean tables

Step 1.1 turned the three raw tables into four clean ones and added 39 checks. This page says
what the tables hold, what "clean" means here, how a week is counted and how the tables were
checked. Every later step builds on these tables and not on the raw ones.

## What was built

| Table | One row is | Rows | Size |
| --- | --- | ---: | ---: |
| `marts.fct_purchases` | one piece bought: the day, the week, the customer, the product, the price and the sales channel | 31,788,324 | 1.42 GiB |
| `marts.fct_customer_week` | one customer in one week in which they bought something | 8,076,318 | 492.9 MiB |
| `marts.dim_customers` | one customer | 1,371,980 | 141.1 MiB |
| `marts.dim_articles` | one product in one colour or pattern | 105,542 | 39.2 MiB |

Built on 25 Dec 2026 by the job "Build the tables":
[this run](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/51814073546).
The page of the run shows the same counts, and all 50 checks passed.

Step 2.1 gave `fct_customer_week` two more columns. With them the table takes 616.2 MiB, and
its rows are the same
([this run](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/51875589164)).

Two words from the names. A table that starts with `fct_` holds **facts**: things that
happened, such as a purchase. A table that starts with `dim_` holds **dimensions**: the things a
fact is about, such as the customer and the product. Facts are long and narrow. Dimensions are
short and wide.

Three things the counts already tell:

- The clean purchases have exactly as many rows as the raw purchases: 31,788,324. Nothing was
  dropped and nothing was added.
- The clean purchases take 1.42 GiB where the raw ones take 3.40 GiB. A date and a number are
  smaller than the same thing written as text, and the customer's number is far smaller than
  the id of 64 characters.
- A customer who bought at all did so in about 6 of the 105 weeks on average (8,076,318 rows
  for 1,362,281 customers). In such a week they bought about 4 pieces.

## Two layers

dbt builds the tables in two steps, and each step has its own dataset in BigQuery.

| Layer | Dataset | What it holds | Stored as |
| --- | --- | --- | --- |
| Staging | `staging` | The three raw tables with proper types and short keys: `stg_customers`, `stg_articles`, `stg_purchases` | Views |
| Marts | `marts` | The four clean tables above | Tables |

A **view** is a saved query. It stores nothing and reads the raw table whenever it is used. So
the cleaned copies cost no storage. Only the four tables that everything else reads are stored.
Since step 2B.1 `marts` stores a fifth table, `dim_customer_groups`, with the group of every
customer. Since step 2B.2 it stores a sixth, `dim_customer_moves`, with the group of every
customer on two days that lie a year apart.
[The last part of this page](#what-was-built-on-them-next) says more.

The SQL is in `dbt/models/staging` and `dbt/models/marts`. Every file starts with a note in
plain words on what it does.

## What "clean" means here

**What was changed**

- **Text became dates and numbers.** In the raw tables every column is text. Now a day is a
  date, and a price, an age and a channel are numbers.
- **Customers got a short number.** The id in the file is a code of 64 characters. Every
  customer now also has a number, `customer_key`, counted in the order of the ids: 1, 2, 3 and
  so on up to 1,371,980. Every table uses the number. The long id is kept in one place only,
  `dim_customers`, so that a customer can still be traced back to the raw data.
- **Product ids became numbers.** An id in the file has ten digits and always starts with 0.
  As a number it is the same digits without that 0. Put the 0 back in front and it is the id of
  the file again. A check makes sure that every id has that form.
- **Postal codes became numbers.** They were codes of 64 characters too. Customers with the
  same postal code have the same `postal_code_key`. Like the code in the file, the number does
  not say where anyone lives.
- **The two flags became true or false.** `FN` and `Active` hold `1.0` or nothing in the file.
  Now they are `fn_flag` and `active_flag`, true or false. H&M does not explain them, so their
  names stay close to the file.
- **One spelling for "no newsletter".** The file has `NONE` and, for two customers, `None`.
  Both are `NONE` now. The other two values are in capitals as well: `REGULARLY` and `MONTHLY`.

**What was left alone on purpose**

- **No row was removed.** Rows that are equal in every column are separate purchases of the
  same product, so all of them stay. That is also why the purchases have no key of their own:
  the data has no order number.
- **A missing value stays missing.** 15,861 customers have no age. Nothing is filled in. If a
  later step needs a value there, it decides how, and shows what that choice does.
- **Nobody was taken out.** The customer with 1,895 pieces is still there, and so is the postal
  code that 120,303 customers share. The [data card](data_card.md) describes both.
- **The sales channels are still 1 and 2.** Which one is the shop is not confirmed.
- **The price is still a scaled number**, not an amount in a currency.

## The columns

**`fct_purchases`**

| Column | What it holds |
| --- | --- |
| `purchase_date` | The day of the purchase |
| `week_start` | The Wednesday that starts the week of the purchase |
| `customer_key` | Who bought: the customer's number |
| `article_id` | What was bought: the product's id as a number |
| `price` | The price paid, as a scaled number |
| `sales_channel_id` | 1 or 2 |

**`fct_customer_week`**

| Column | What it holds |
| --- | --- |
| `customer_key`, `week_start` | The customer and the week. Together they are the key: one row for each pair |
| `pieces` | How many pieces the customer bought in the week |
| `shopping_days` | On how many different days of the week they bought, from 1 to 7 |
| `different_articles` | How many different products were among the pieces |
| `spend` | The prices of the pieces added up, in the data's own price units |
| `pieces_channel_1`, `pieces_channel_2` | How many of the pieces came through each sales channel |
| `last_purchase_date` | The last day of the week on which the customer bought |
| `spend_in_billionths` | The spend once more, as a whole number: every price in billionths of a price unit, a half rounded up, and added |

Step 2.1 added the last two columns, for the features of stage 2. `spend` is a sum of numbers
with many decimals, and the last digits of such a sum change from one build to the next. A
whole number comes out the same every time, which a model needs.

A week in which a customer bought nothing has no row. A table with a row for every customer in
every week would have 144 million rows, 18 times as many, and almost all of them would be
zeros.

**`dim_customers`**

| Column | What it holds |
| --- | --- |
| `customer_key` | The customer's number. The key of the table |
| `customer_id` | The id from the file, a code of 64 characters |
| `fn_flag`, `active_flag` | True or false |
| `club_member_status` | `ACTIVE`, `PRE-CREATE`, `LEFT CLUB` or missing |
| `fashion_news_frequency` | `NONE`, `REGULARLY`, `MONTHLY` or missing |
| `age` | A whole number from 16 to 99, or missing |
| `postal_code_key` | A number in place of the postal code |

This table says nothing about what a customer bought, such as their first purchase or how much
they bought in total. That is left out on purpose. A model may only use what was known before
its cut-off date, and a total over all purchases would give away the future.

**`dim_articles`** has the 25 columns of the products file. The eleven columns that hold
numbers are numbers now, and the fourteen that hold words are unchanged.
[data_card.md](data_card.md) says what the columns mean.

## How the tables connect

Two tables are connected when they share a column. A value in that column of one table points
to the row with the same value in the other table. Such a column is called a **key**.

The picture below shows only the keys. [erd.md](erd.md) has the same picture with every column
of every table, and a second one that shows which table is built from which.

```mermaid
erDiagram
    dim_customers ||--o{ fct_purchases : "customer_key"
    dim_articles ||--o{ fct_purchases : "article_id"
    dim_customers ||--o{ fct_customer_week : "customer_key"
    fct_customer_week ||--|{ fct_purchases : "customer_key and week_start"

    dim_customers {
        number customer_key PK
    }
    dim_articles {
        number article_id PK
    }
    fct_purchases {
        number customer_key FK
        number article_id FK
        date week_start
    }
    fct_customer_week {
        number customer_key PK
        date week_start PK
    }
```

A line joins two tables, and the words on it name the column they share. The end of a line
that splits into three is the "many" side: one customer has many purchases, and one purchase
has one customer. A small ring at that end means that there may be none. PK marks the column,
or the two columns together, that name one row of a table. FK marks a column that points to
another table.

| From | To | Through | What a check makes sure of |
| --- | --- | --- | --- |
| `fct_purchases` | `dim_customers` | `customer_key` | Every purchase belongs to a customer that exists |
| `fct_purchases` | `dim_articles` | `article_id` | Every purchase is of a product that exists |
| `fct_customer_week` | `dim_customers` | `customer_key` | Every customer-week belongs to a customer that exists |
| `fct_customer_week` | `fct_purchases` | `customer_key` and `week_start` | In every week both tables have the same pieces, the same number of customers and the same spend |

All four hold on the full data. Three things to know about them:

- **A link can lead to nothing.** 9,699 customers never bought, and 995 products were never
  bought. They are in their tables and no purchase points to them.
- **BigQuery does not guard these links.** It would store a purchase whose customer does not
  exist ([Google's page on keys](https://docs.cloud.google.com/bigquery/docs/primary-foreign-keys),
  read on 25 Dec 2026). So the checks look for such rows at every build.
- **Following a link is called a join.** This query follows the link from the purchases to the
  products and counts the pieces in each product group:

```sql
select
    articles.product_group_name,
    count(*) as pieces
from marts.fct_purchases as purchases
inner join marts.dim_articles as articles
    on purchases.article_id = articles.article_id
group by articles.product_group_name
order by pieces desc
```

## How a week is counted

A week runs from **Wednesday to Tuesday**.

The data ends on Tuesday 22 Sep 2020, and the project keeps asking what a customer does "in the
next seven days". Weeks that are counted back from the last day end exactly with the data, so
the last week is a full one. With weeks from Monday to Sunday the last week would have two days.

| Week | From | To | Days with purchases |
| --- | --- | --- | ---: |
| The first | Wed 19 Sep 2018 | Tue 25 Sep 2018 | 6, because the data starts on Thu 20 Sep 2018 |
| The second | Wed 26 Sep 2018 | Tue 2 Oct 2018 | 7 |
| Every week after it | a Wednesday | the Tuesday after | 7 |
| The last | Wed 16 Sep 2020 | Tue 22 Sep 2020 | 7 |

That makes 105 weeks: 104 full ones and the short first one. The first week has six days of
data, so its figures cannot be compared with those of the other weeks. Weekly charts will leave
it out or mark it. The last 12 weeks, which the design replays as if they were happening now,
start on 1 Jul 2020.

A week is named by its first day. `week_start` is a date, so it reads easily and works the
same way in every table. The rule is written once, in `dbt/macros/week_start.sql`.

## The checks

dbt runs 50 checks: the 11 on the raw tables from step 0.3 and 39 new ones. All of them passed
on the full tables and on the sample.

| What is checked | Checks |
| --- | ---: |
| **On the raw tables** | |
| The checks from step 0.3: every customer and every product has an id and none appears twice, and every purchase has its five values and belongs to a known customer and a known product | 11 |
| The two flags of a customer hold nothing but `1.0` | 2 |
| Every product id has ten digits and starts with 0 | 1 |
| **On the clean tables** | |
| Unique keys: no customer number, customer id or product id appears twice, and no customer-week has two rows | 4 |
| No orphan rows: every purchase and every customer-week belongs to a customer that exists, and every purchase to a product that exists | 3 |
| Equal to the raw data: the clean purchases, customers and products hold exactly what the raw tables hold, a postal code number stands for one postal code, and the customer-weeks add up to the purchases | 5 |
| Nothing is missing where a value has to be | 15 |
| Values are what they can be: the lists of allowed values, ages from 16 to 99, prices above zero, product codes that fit their ids, figures of a customer-week that fit together | 7 |
| Days and weeks: the purchases start and end on the expected days and fall into 105 weeks, and every week runs from Wednesday to Tuesday | 2 |

The short checks are written next to their column in `dbt/models/marts/marts.yml` and
`dbt/models/staging/sources.yml`. The 14 longer ones are queries in `dbt/tests`. Each of those
returns the rows that break a rule, so it passes when it returns nothing.

**The most important check** is `clean_purchases_equal_the_raw_purchases`. It turns the clean
purchases back into the form of the raw table: the date as text, the long customer id in place
of the number, the product id with its 0 in front. Then it compares both sides row for row and
counts how often each row appears. A row that is on one side only, or more often on one side,
fails the check. So the clean table has the same purchases as the raw one, each as often, and
nothing else. On the full data that is 31,788,324 rows on each side.

**A check that cannot fail proves nothing.** So there is a test for the checks themselves,
`tests/test_clean_tables.py`. It builds all tables from a small set of made-up rows in a local
database. Then it breaks 17 rules on purpose in a copy, for example by deleting one purchase or
by swapping two columns of the products, and makes sure that the check for each of those rules
fails. That covers all 14 longer checks and three of the short ones. The made-up rows are only
for this test. No result comes from them. Step 1.2 added 12 rules for the longer checks of its
result tables, so the test now breaks 29.

## How the tables are built

| When | What runs | From which data | Where the tables go |
| --- | --- | --- | --- |
| On every change to `main` | The job "Checks" | One customer in ten (`raw_sample`) | `sample_staging`, `sample_marts` and, since step 1.2, `sample_reporting` |
| When started by hand | The job "Build the tables" | The full raw tables | `staging`, `marts` and, since step 1.2, `reporting` |
| With the tests, before every push and again on GitHub | The test with made-up rows | No real data | A temporary file |

To build the real tables, open the **Actions** tab of the repository, choose **Build the
tables** and click **Run workflow**. The run of 25 Dec 2026 took 70 seconds. It ends with a
list of everything that is stored in BigQuery. Start it after a change to the SQL has passed
the checks on the sample. Every result of the project comes from the full tables, never from
the sample.

## What this costs

Nothing so far. [setup.md](setup.md) explains the limits. The figures below are those of step
1.1. Since step 1.2 the same jobs also build and check the result tables, and read more:
[result_tables.md](result_tables.md#what-this-costs) has the newer figures.

- **Storage.** Everything in BigQuery takes 7.59 GiB together, which is 76% of the 10 GiB that
  BigQuery stores for free. The raw tables take 3.63 GiB, the clean tables with the tables of
  the customer groups, of their moves and of the two simple lists 2.47 GiB, the scores of
  steps 2.2 and 2.3 with the ranked lists of steps 4.2 and 4.3 0.72 GiB, and the sets for the
  sample 0.76 GiB. Until step 4.3 stored the ranked lists of the live weeks, the total was
  7.48 GiB. Until step 4.2 stored the ranked lists, the total was 7.37 GiB. Until step 4.1
  stored the hits of the two simple lists, the total was 7.35 GiB. Until step 2B.2 stored the
  table of the moves between the groups, the total was 7.19 GiB. Until
  step 2B.1 stored the table of the customer groups, the total was 7.07 GiB. Until step 2.3
  stored the scores of the live weeks, the total was 6.78 GiB. Until step 2.2 stored the
  scores of the judging weeks, it was 6.49 GiB, and until step 2.1 gave `fct_customer_week`
  its two new columns, it was 6.36 GiB. The job "Build the tables" prints these figures and
  fails if the total ever goes above 10 GiB.
- **Reading.** One build of the full tables with all checks read 15.62 GiB. The checks on every
  change read 1.86 GiB on the sample. BigQuery reads the first 1,024 GiB of a month for free.
- **Why a run can read more.** BigQuery keeps an answer for about 24 hours and reads nothing
  when the same question comes again and the tables have not changed. The eleven older checks
  on the raw tables had already run less than 24 hours before. The two figures above fit only
  if BigQuery read nothing for them. That is worked out from the sizes of the columns, because dbt
  prints one figure for a whole run. When BigQuery has to read for them again, a full build
  reads about 6 GiB more and a run on the sample about 0.6 GiB more:
  [raw_data.md](raw_data.md) has those two figures. The checks on the clean tables always read,
  because each run has just built those tables again.

## What was built on them next

Step 1.2 built 14 small result tables from these clean tables and added 36 checks, which makes
86. [result_tables.md](result_tables.md) describes them, and [findings.md](findings.md) has
what they say.

Step 1.3 built seven more for the markdown check and added 22 checks, which makes 108.
[markdown_check.md](markdown_check.md) has what they say: a reduced price can be seen in the
prices, but it cannot be told apart from a lower price that only some buyers got.

Step 2.1 began stage 2, which asks who is likely to buy in the next week. It built two views in
`marts` on top of `fct_customer_week`:

| View | One row is | Rows |
| --- | --- | ---: |
| `marts.features_customer_week` | one customer and one week that is predicted: numbers about the customer's purchases in the 52 weeks before that week. Step 2.1 gave it 16, and step 2.2 added 14 | 50,967,878 |
| `marts.labels_customer_week` | the same customer and week: did the customer buy in that week, yes or no | 50,967,878 |

A customer has a row for a week if they bought in the 52 weeks before it, and the weeks are the
52 weeks of year 2. Both are views, so they take no storage. Stored as tables they would not
fit into what BigQuery keeps for free. Step 2.1 also built two small result tables and added
18 checks, which makes 126. One of them fails the build if a feature uses a purchase from the
week it predicts or from later. [target_and_features.md](target_and_features.md) says what is
predicted and from which features, and [erd.md](erd.md) shows the columns and how the tables
connect.

Step 2.2 gave `features_customer_week` 14 more columns, so it holds 30 features now and still
stores nothing. A job then let 13 models learn from these features, compared them and three
blends of them, and tried the best one against a simple rule. It wrote five tables into the
dataset `ml`, among them one score for each scored customer in each of 12 weeks. dbt built
five more result tables from them and added 71 checks, which makes 197.
[model_comparison.md](model_comparison.md) has what came out, and
[result_tables.md](result_tables.md#the-tables-of-the-model-comparison) describes the tables.

Step 2.3 replayed the last 12 weeks of the data, which had no part in building the model. A
second job let the best model learn from the 40 weeks before them, gave every scored customer
a score for each of the 12 weeks, and only then read who bought. It wrote three tables into
the dataset `ml`. dbt built two more result tables from them and added 37 checks, which makes
234. [replay.md](replay.md) has what came out, and
[result_tables.md](result_tables.md#the-tables-of-the-replay) describes the tables.

Step 2B.1 began stage 2B, which asks who the customers are. It sorted every customer of the
customer file into one of eight groups by plain rules, from their purchases before
1 Jul 2020, and stored the groups as a fifth table in `marts`:

| Table | One row is | Rows |
| --- | --- | ---: |
| `marts.dim_customer_groups` | one customer of the customer file: the group, and the counts that gave it | 1,371,980 |

The counts are the features of stage 2 for the week that starts on that day. So the table is
built from `dim_customers`, from `features_customer_week`, and from `fct_customer_week`, which
says whether a customer bought before those 52 weeks. It is about single customers, so
nothing public reads it. dbt built four small result tables from it and added 40 checks,
which makes 274. [customer_groups.md](customer_groups.md) has what came out,
[result_tables.md](result_tables.md#the-tables-of-the-customer-groups) describes the tables,
and [erd.md](erd.md) shows the columns of the new table.

Step 2B.2 asked how long those groups last. It sorted every customer of the customer file
twice, by the same rules, on 25 Sep 2019 and on 23 Sep 2020, and stored both groups as a
sixth table in `marts`:

| Table | One row is | Rows |
| --- | --- | ---: |
| `marts.dim_customer_moves` | one customer of the customer file: the group on the earlier day, the group on the later day, and the weeks with a purchase, the pieces and the spend of each of the two years | 1,371,980 |

Each group is counted from the customer-weeks before its day, so the table is built from
`dim_customers` and from `fct_customer_week`. It is about single customers, so nothing public
reads it. dbt built two small result tables from it and added 34 checks, which makes 308.
[customer_moves.md](customer_moves.md) has what came out,
[result_tables.md](result_tables.md#the-tables-of-the-moves-between-the-groups) describes the
tables, and [erd.md](erd.md) shows the columns of the new table.

Step 4.1 began stage 4, which asks what to show each customer. It made two simple lists of
twelve products for every customer who bought in one of the 40 weeks from 25 Sep 2019 to
30 Jun 2020: the best-sellers of the week before, and "Buy again", the products that the
customer bought in the 52 weeks before. It stored a seventh and an eighth table in `marts`:

| Table | One row is | Rows |
| --- | --- | ---: |
| `marts.fct_best_sellers` | one week and one place: the product at that place of the week's best-seller list, and the pieces it sold in the seven days before the week | 480 |
| `marts.fct_list_hits` | one product that a customer bought in a week and that stood on one of their two lists: the list, the place, and whether it stood there as a product of the customer's own | 483,270 |

The best-sellers are counted from `fct_purchases`. The hits are built from `fct_purchases`,
from `fct_customer_week`, which says who bought in a week, and from the best-sellers. The
lists "Buy again" themselves are not stored: twelve rows for every buyer of every week would
not fit into what BigQuery keeps for free. `fct_list_hits` is about single customers, so
nothing public reads it. dbt built four small result tables from the two and added 43 checks,
which makes 351. [simple_lists.md](simple_lists.md) has what came out,
[result_tables.md](result_tables.md#the-tables-of-the-two-simple-lists) describes the tables,
and [erd.md](erd.md) shows the columns of the two new tables.

Step 4.2 built a third list with more effort, the ranked list. A third job gathers products
for every customer who bought in one of the 12 weeks from 8 Apr 2020 to 30 Jun 2020: what the
customer bought before, what other customers bought on the same day as those products, and
the best-sellers of the week. A model puts them in order, and the job keeps the first twelve.
It wrote three tables into the dataset `ml`, among them one row with twelve products for each
buyer of each of those weeks. Nothing new is stored in `marts`: dbt compares the lists with
the purchases inside its queries and stores no table of hits. dbt built seven more result
tables and added 74 checks, which makes 425. [ranked_lists.md](ranked_lists.md) has what came
out, [result_tables.md](result_tables.md#the-tables-of-the-ranked-list) describes the tables,
and [erd.md](erd.md) shows the columns of the three new tables.

Step 4.3 judged the three lists on the 12 live weeks, 1 Jul 2020 to 22 Sep 2020, the last
weeks of the data. A fourth job makes the ranked lists of those weeks with the program of
step 4.2, and its model learns from the 40 weeks before them. It wrote three more tables into
the dataset `ml`, among them one row with twelve products for each buyer of each live week.
One small table is new in `marts`: `fct_judged_best_sellers` holds the twelve best-sellers of
each live week. The lists "Buy again" of the live weeks and the hits of all three lists are
worked out inside the queries and are not stored. dbt built ten more result tables and added
116 checks, which makes 541. Two of the ten show six example customers under neutral labels,
and they are the only result tables about single customers.
[judged_lists.md](judged_lists.md) has what came out,
[result_tables.md](result_tables.md#the-tables-of-the-judgement) describes the tables, and
[erd.md](erd.md) shows the columns of the four new tables.

Step 3.1 built nothing on these tables. It reads out a voucher test that another shop
published, and that test is not H&M's data. It has two raw tables in a dataset of its own,
`raw_voucher_test`, and two views of its own in `staging`, `stg_voucher_random` and
`stg_voucher_targeted`. No table joins it with one of the tables on this page. dbt builds
three small result tables from the two views and runs 40 more checks, which makes 581.
[result_tables.md](result_tables.md#the-tables-of-the-voucher-test) describes the tables,
and [raw_data.md](raw_data.md#the-voucher-test) says how the test was loaded and counted.

Step 3.3 gives H&M's own customers a discount score, and it stores two more tables in
`marts`:

| Table | One row is |
| --- | --- |
| `marts.fct_discount_scores` | one scored customer and one live week: the two parts of the discount score, and the pieces of the 52 weeks before the week that the second part was worked out from |
| `marts.fct_discount_outcomes` | one customer who bought in a live week, and that week: the pieces, the pieces of products that had a regular price on the first day of the week, and how many of those were reduced |

Both are about single customers, so nothing public reads them. The first has exactly the rows
of the scores that the replay of step 2.3 wrote, and the second has one row for each buyer of
each live week. Neither number is new: the table `replay_weekly` of step 2.3 holds both. Two
more steps are
worked out inside the queries and are not stored: the regular price of every product as it
was known on the first morning of each live week, and the list of every scored customer of
every week with their score, answer and note. dbt builds six small result tables from the
two stored tables and runs 54 more checks, which makes 635.
[result_tables.md](result_tables.md#the-tables-of-the-discount-score) describes the tables,
and [erd.md](erd.md) shows the columns of the two new tables.

Step 5.1 puts the answers of the project into one list, for the week from 23 Sep 2020, the
first week after the data ends. Two more jobs write four tables into the dataset `ml`: a
score of the purchase model for every customer who bought in the 52 weeks before that week,
twelve products for each of them, and one row about each of the two runs. Seven tables and
views are new in `marts`:

| Table | One row is |
| --- | --- |
| `marts.features_final_week`, a view | one customer of the list: the 30 features of the purchase model for the week of the list, counted like the features of every other week |
| `marts.fct_final_best_sellers` | one place of the best-seller list of that week: the product, and the pieces it sold in the seven days before |
| `marts.fct_final_list` | one customer of the list, with facts only: the customer group, four counts of what the customer bought in the 52 weeks before, the place in the order of the purchase model and whether it lies in the top tenth, the two parts of the discount score, and how many products the customer's list holds and where they come from |
| `marts.final_list`, a view | the same customer as a person reads it: the facts, and what follows from them by the rules of step 3.3: the discount score, the yes or no, the note, a word for the chance of buying, and how much is known |
| `marts.final_list_products`, a view | one product of a customer's list: its place, its name, type and colour group, and its source |
| `marts.look_up_customers`, a view | one customer who stands in the top tenth or has a yes: the row of `final_list`, and the numbers of the products in one more column |
| `marts.look_up_products`, a view | one product that stands on the list of at least one of those customers, with its name, type and colour group |

Only two of the seven are stored: the best-sellers and the list. The list stores facts, and
the four views work out the rest whenever they are read. So a rule of the discount score can
be changed in the view without making the list again. Six of the seven are about single
customers, so nothing public reads them, and the two look-up views are there for a look-up
page that is not public. Five more steps are worked out inside the queries and are not
stored: the week of the list, its customers, their own products, the places of their lists,
and the regular price of every product as it was known on the first morning of that week.
dbt builds six small result tables with the totals of the list and runs 102 more checks,
which makes 737. **The week of the list lies after the data, so nothing about it can ever be
checked against what happened.** [decisions.md](decisions.md#during-stage-5) has the rules,
[result_tables.md](result_tables.md#the-tables-of-the-final-list) describes the tables, and
[erd.md](erd.md#the-final-list-of-stage-5) shows the columns of the seven and how they hang
together. The list was built from the full data once, late on 28 Dec 2026:
`fct_final_list` has 992,532 rows, one for each customer who bought in the 52 weeks before
the week, and takes 97.5 MiB, and `fct_final_best_sellers` has 12 rows.
[final_list.md](final_list.md) is the page of the step, with the totals of the list.

**Step 5.2: every test of the project in one table.** This step built nothing on the clean
tables. It set the verdicts of the ten tests that the project had by then side by side, in
two small tables of `reporting` that dbt loads from two files of the repository. Two more
tests got their rows afterwards, so the tables hold twelve. dbt runs 36 checks on them,
which makes 773. [result_tables.md](result_tables.md#the-table-of-the-tests) describes the two
tables, and [project_tests.md](project_tests.md) is the page of the step.

**Step 3.2: a yes or no rule for vouchers, on the voucher test.** This step built nothing on
the clean tables either. It goes on with the voucher test of step 3.1, which another shop
published and which is not H&M's data. Two things of it stand in `marts`, apart from the
tables on this page: the table `dim_voucher_customers`, with one row for each customer of
the random part of that test, and the view `voucher_model_inputs`, which is all that the job
of the step reads. No table joins them with one of the tables on this page. A job gives
every customer of the test three scores, dbt builds six small result tables, and 82 more
checks run, which makes 855.
[result_tables.md](result_tables.md#the-tables-of-the-yes-or-no-rule-for-vouchers) describes
the tables, [erd.md](erd.md) shows the columns of the two in `marts`,
[decisions.md](decisions.md#during-stage-3) has the rules under "Step 3.2", and
[voucher_rule.md](voucher_rule.md) is the page of the step.

## What these tables cannot tell

They hold what the files hold, in a cleaner form. The gaps of the data are still there: no
browsing, no discounts, no returns, no currency and no order number.
[data_card.md](data_card.md) lists them and says what follows from each.
