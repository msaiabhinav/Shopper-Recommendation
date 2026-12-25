# The tables and how they connect (ERD)

An ERD is a picture of a database. The letters stand for "entity relationship diagram". It has
one box for each table, with the columns of the table in it, and a line wherever two tables
share a column.

This page has that picture for the four clean tables in the dataset `marts`. Every answer of
the project is worked out from these four. A second picture shows where they sit between the
files from Kaggle and the results.

Both pictures are written as text on this page, and GitHub draws them. So they are kept in the
repository like the code, and they change together with the tables. Four tests compare them
with what dbt really builds (`tests/test_clean_tables.py`). If a column is added to a table and
not to the picture, one of them fails.

## The four clean tables

```mermaid
erDiagram
    dim_customers ||--o{ fct_purchases : "customer_key"
    dim_articles ||--o{ fct_purchases : "article_id"
    dim_customers ||--o{ fct_customer_week : "customer_key"
    fct_customer_week ||--|{ fct_purchases : "customer_key and week_start"

    dim_customers {
        number customer_key PK
        text customer_id
        true_or_false fn_flag
        true_or_false active_flag
        text club_member_status
        text fashion_news_frequency
        number age
        number postal_code_key
    }
    dim_articles {
        number article_id PK
        number product_code
        text prod_name
        number product_type_no
        text product_type_name
        text product_group_name
        number graphical_appearance_no
        text graphical_appearance_name
        number colour_group_code
        text colour_group_name
        number perceived_colour_value_id
        text perceived_colour_value_name
        number perceived_colour_master_id
        text perceived_colour_master_name
        number department_no
        text department_name
        text index_code
        text index_name
        number index_group_no
        text index_group_name
        number section_no
        text section_name
        number garment_group_no
        text garment_group_name
        text detail_desc
    }
    fct_purchases {
        date purchase_date
        date week_start
        number customer_key FK
        number article_id FK
        decimal price
        number sales_channel_id
    }
    fct_customer_week {
        number customer_key PK
        date week_start PK
        number pieces
        number shopping_days
        number different_articles
        decimal spend
        number pieces_channel_1
        number pieces_channel_2
    }
```

### How to read it

- **A box is a table.** Each line in a box is one column: first the kind of value it holds,
  then its name.
- **The kinds of value.** `number` is a whole number. `decimal` is a number with digits behind
  the point. `date` is a day. `text` is words or a code. `true_or_false` is one of the two.
- **PK** marks the column that names one row of the table. No two rows have the same value in
  it. In `fct_customer_week` two columns do that together: the customer and the week. The
  letters stand for "primary key".
- **FK** marks a column that points to a row of another table. The letters stand for "foreign
  key".
- **A line joins two tables that share a column.** The words on the line name the column.
- **The ends of a line say how many.** The end with two short strokes is the "one" side. The
  end that splits into three is the "many" side: one customer has many purchases, and one
  purchase has one customer. A small ring at the "many" end means "or none at all".

`fct_purchases` has no PK. One row is one piece bought, and the files give a piece no number
of its own. Two rows that are equal in every column are two pieces, and both are kept.

### The four links in words

| Link | In words | What a check makes sure of |
| --- | --- | --- |
| `dim_customers` to `fct_purchases`, through `customer_key` | A customer has many purchases, or none. A purchase has exactly one customer. | Every purchase belongs to a customer that exists |
| `dim_articles` to `fct_purchases`, through `article_id` | A product was bought many times, or never. A purchase is of exactly one product. | Every purchase is of a product that exists |
| `dim_customers` to `fct_customer_week`, through `customer_key` | A customer has a row for every week in which they bought, so many rows or none. | Every customer-week belongs to a customer that exists |
| `fct_customer_week` to `fct_purchases`, through `customer_key` and `week_start` | A customer-week adds up the purchases of one customer in one week. It has at least one purchase. | In every week both tables have the same pieces, the same number of customers and the same spend |

The purchases are in the middle and the other tables stand around them. This shape is called a
**star**. The tables in the middle hold facts, which are things that happened, and their names
start with `fct_`. The tables around them hold dimensions, which are what a fact is about, and
their names start with `dim_`.

[clean_tables.md](clean_tables.md#the-columns) says what each column means.
[The section on the links](clean_tables.md#how-the-tables-connect) there says how many customers
and products no purchase points to, and has an example query that follows a link.

## Where the four tables sit

BigQuery keeps its tables in groups that it calls datasets. This project has one dataset for
each stage of the way from the files to the results. An arrow leads from a table to the
table that is built from it.

```mermaid
flowchart LR
    subgraph raw["raw: the files as they are"]
        raw_transactions_train["transactions_train"]
        raw_customers["customers"]
        raw_articles["articles"]
    end
    subgraph staging["staging: proper types and short keys"]
        stg_purchases
        stg_customers
        stg_articles
    end
    subgraph marts["marts: the four clean tables"]
        fct_purchases
        fct_customer_week
        dim_customers
        dim_articles
    end
    subgraph reporting["reporting: small tables of totals"]
        result_tables["one or more tables for each answer"]
    end

    raw_transactions_train --> stg_purchases
    raw_customers --> stg_customers
    raw_articles --> stg_articles
    stg_customers --> stg_purchases
    stg_purchases --> fct_purchases
    stg_customers --> dim_customers
    stg_articles --> dim_articles
    fct_purchases --> fct_customer_week
    fct_purchases --> result_tables
    fct_customer_week --> result_tables
    dim_customers --> result_tables
    dim_articles --> result_tables
```

| Dataset | What it holds | Who builds it |
| --- | --- | --- |
| `raw` | The three files from Kaggle as they are, every column as text | The job "Load raw data" |
| `staging` | The same three tables with proper types and short keys. They are views: a view stores nothing and reads its raw table whenever it is used | dbt |
| `marts` | The four clean tables of the first picture | dbt |
| `reporting` | Small tables of totals, such as one row per week. The findings page and the page of the markdown check are written from them | dbt |

`stg_purchases` is built from two tables. It takes the purchases from the file and looks up
each customer's short number in `stg_customers`.

## What the pictures do not show

- **The result tables have no links.** A table in `reporting` holds totals. No row of it is a
  customer, a product or a purchase, so none of its columns points to another table.
  [result_tables.md](result_tables.md) lists these tables.
- **Three steps of SQL that are not stored.** The tables of the markdown check share three
  steps, in `dbt/models/intermediate`. dbt pastes them into each table that uses them. They are
  not tables in BigQuery, so the second picture has no box for them.
- **The raw tables are linked in the same way**, by the ids of the files. There a purchase
  names its customer by a code of 64 characters and its product by an id of ten digits. The
  clean tables use numbers in their place, which are smaller and quicker to compare.
- **BigQuery does not guard the links.** It would store a purchase whose customer does not
  exist ([Google's page on keys](https://docs.cloud.google.com/bigquery/docs/primary-foreign-keys),
  read on 25 Dec 2026). So dbt looks for such rows at every build, with the checks that the
  table of the four links names.
- **The sample.** The checks that GitHub runs on every change build the same tables from about
  one customer in ten, in datasets of their own: `sample_staging`, `sample_marts` and
  `sample_reporting`. They are linked exactly as shown here.
