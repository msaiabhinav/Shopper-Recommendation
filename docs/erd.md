# The tables and how they connect (ERD)

An ERD is a picture of a database. The letters stand for "entity relationship diagram". It has
one box for each table, with the columns of the table in it, and a line wherever two tables
share a column.

This page has that picture for the twenty-two tables and views in the dataset `marts`. Four of
them are the clean tables, and every answer about H&M's customers is worked out from these four. Two
belong to stage 2, which predicts who buys in the next week: `features_customer_week` and
`labels_customer_week`. Two belong to stage 2B, which asks who the customers are:
`dim_customer_groups` and `dim_customer_moves`. Three belong to stage 4, which asks what to
show each customer: `fct_best_sellers`, `fct_list_hits` and `fct_judged_best_sellers`. Two
belong to stage 3, which asks who really needs a discount: `fct_discount_scores` and
`fct_discount_outcomes`. The last seven belong to stage 5, which puts the three answers into
one list with a row for each customer: `features_final_week`, `fct_final_best_sellers`,
`fct_final_list`, and four views that read the list. The last two hold nothing of H&M's:
`dim_voucher_customers` and `voucher_model_inputs` hold the customers of the voucher test of
stage 3, which another shop published. No line joins them with any other box. A second
picture shows where all of them sit between the files and the results.

Both pictures are written as text on this page, and GitHub draws them. So they are kept in the
repository like the code, and they change together with the tables. Four tests compare them
with what dbt really builds (`tests/test_clean_tables.py`). If a column is added to a table and
not to the picture, one of them fails.

## The tables of `marts`

```mermaid
erDiagram
    dim_customers ||--o{ fct_purchases : "customer_key"
    dim_articles ||--o{ fct_purchases : "article_id"
    dim_customers ||--o{ fct_customer_week : "customer_key"
    fct_customer_week ||--|{ fct_purchases : "customer_key and week_start"
    dim_customers ||--o{ features_customer_week : "customer_key"
    dim_customers ||--o{ labels_customer_week : "customer_key"
    features_customer_week ||--|| labels_customer_week : "customer_key and week_start"
    labels_customer_week |o--o| fct_customer_week : "customer_key and week_start"
    dim_customers ||--|| dim_customer_groups : "customer_key"
    dim_customers ||--|| dim_customer_moves : "customer_key"
    dim_articles ||--o{ fct_best_sellers : "article_id"
    dim_customers ||--o{ fct_list_hits : "customer_key"
    dim_articles ||--o{ fct_list_hits : "article_id"
    fct_customer_week ||--o{ fct_list_hits : "customer_key and week_start"
    dim_articles ||--o{ fct_judged_best_sellers : "article_id"
    dim_customers ||--o{ fct_discount_scores : "customer_key"
    dim_customers ||--o{ fct_discount_outcomes : "customer_key"
    fct_customer_week ||--o| fct_discount_outcomes : "customer_key and week_start"
    fct_discount_scores |o--o| fct_discount_outcomes : "customer_key and week_start"
    dim_customers ||--o| features_final_week : "customer_key"
    dim_articles ||--o{ fct_final_best_sellers : "article_id"
    dim_customers ||--o| fct_final_list : "customer_key"
    features_final_week ||--|| fct_final_list : "customer_key"
    dim_customer_moves ||--o| fct_final_list : "customer_key"
    fct_final_list ||--|| final_list : "customer_key"
    fct_final_list ||--o{ final_list_products : "customer_key"
    dim_articles ||--o{ final_list_products : "article_id"
    final_list ||--o| look_up_customers : "customer_key"
    dim_articles ||--o| look_up_products : "article_id"
    dim_voucher_customers ||--|| voucher_model_inputs : "data_id"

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
        date last_purchase_date
        number spend_in_billionths
    }
    features_customer_week {
        number customer_key PK
        date week_start PK
        number days_since_last_purchase
        number weeks_since_first_purchase
        number weeks_with_purchase_last_4
        number shopping_days_last_4
        number pieces_last_4
        number spend_in_billionths_last_4
        number weeks_with_purchase_last_13
        number shopping_days_last_13
        number pieces_last_13
        number spend_in_billionths_last_13
        number weeks_with_purchase_last_52
        number shopping_days_last_52
        number pieces_last_52
        number spend_in_billionths_last_52
        number pieces_channel_2_last_52
        number weeks_with_purchase_a_year_ago
        number weeks_with_purchase_last_26
        number shopping_days_last_26
        number pieces_last_26
        number spend_in_billionths_last_26
        number pieces_channel_2_last_4
        number pieces_channel_2_last_13
        number weeks_with_channel_1_last_52
        number weeks_with_channel_2_last_52
        number different_articles_by_week_last_52
        number most_pieces_in_a_week_last_52
        number pieces_in_last_purchase_week
        number spend_in_billionths_in_last_purchase_week
        number pieces_channel_2_in_last_purchase_week
        number purchase_weeks_as_bits
    }
    labels_customer_week {
        number customer_key PK
        date week_start PK
        true_or_false bought
    }
    dim_customer_groups {
        number customer_key PK
        date cut_off_date
        number group_order
        text customer_group
        true_or_false bought_before_the_last_52_weeks
        number weeks_with_purchase_last_52
        number shopping_days_last_52
        number pieces_last_52
        number spend_in_billionths_last_52
        number pieces_channel_2_last_52
        number days_since_last_purchase
        number weeks_since_first_purchase
    }
    dim_customer_moves {
        number customer_key PK
        date earlier_day
        date later_day
        number earlier_group_order
        text earlier_group
        number later_group_order
        text later_group
        number weeks_with_purchase_year_1
        number weeks_with_purchase_year_2
        number pieces_year_1
        number pieces_year_2
        number spend_in_billionths_year_1
        number spend_in_billionths_year_2
    }
    fct_best_sellers {
        date week_start PK
        number place PK
        number article_id FK
        number pieces_in_the_week_before
    }
    fct_list_hits {
        date week_start PK
        number customer_key PK
        number article_id PK
        number list_order PK
        number place
        true_or_false from_own_purchases
    }
    fct_judged_best_sellers {
        date week_start PK
        number place PK
        number article_id FK
        number pieces_in_the_week_before
    }
    fct_discount_scores {
        date week_start PK
        number customer_key PK
        number pieces_last_52
        number reduced_pieces_last_52
        number part_1
        number part_2
    }
    fct_discount_outcomes {
        date week_start PK
        number customer_key PK
        number pieces
        number pieces_with_regular_price
        number reduced_pieces
    }
    features_final_week {
        number customer_key PK
        date week_start
        number days_since_last_purchase
        number weeks_since_first_purchase
        number weeks_with_purchase_last_4
        number shopping_days_last_4
        number pieces_last_4
        number spend_in_billionths_last_4
        number weeks_with_purchase_last_13
        number shopping_days_last_13
        number pieces_last_13
        number spend_in_billionths_last_13
        number weeks_with_purchase_last_52
        number shopping_days_last_52
        number pieces_last_52
        number spend_in_billionths_last_52
        number pieces_channel_2_last_52
        number weeks_with_purchase_a_year_ago
        number weeks_with_purchase_last_26
        number shopping_days_last_26
        number pieces_last_26
        number spend_in_billionths_last_26
        number pieces_channel_2_last_4
        number pieces_channel_2_last_13
        number weeks_with_channel_1_last_52
        number weeks_with_channel_2_last_52
        number different_articles_by_week_last_52
        number most_pieces_in_a_week_last_52
        number pieces_in_last_purchase_week
        number spend_in_billionths_in_last_purchase_week
        number pieces_channel_2_in_last_purchase_week
        number purchase_weeks_as_bits
    }
    fct_final_best_sellers {
        date week_start
        number place PK
        number article_id FK
        number pieces_in_the_week_before
    }
    fct_final_list {
        date week_start
        number customer_key PK
        number group_order
        number weeks_with_purchase_last_52
        number different_products_last_52
        number pieces_last_52
        number reduced_pieces_last_52
        number place_by_the_model
        true_or_false in_top_tenth
        number part_1
        number part_2
        number products_on_the_list
        text sources
    }
    final_list {
        date week_start
        number customer_key
        number group_order
        text customer_group
        number weeks_with_purchase_last_52
        number different_products_last_52
        number pieces_last_52
        number reduced_pieces_last_52
        number place_by_the_model
        true_or_false in_top_tenth
        text chance_of_buying
        number part_1
        number part_2
        number discount_score
        true_or_false is_yes
        text discount_answer
        number note_order
        text note
        number knowledge_order
        text how_much_we_know
        number products_on_the_list
        text sources
    }
    final_list_products {
        date week_start
        number customer_key
        number place
        number article_id
        text product_name
        text product_type
        text colour_group
        number source_order
        text source_name
    }
    look_up_customers {
        date week_start
        number customer_key
        number group_order
        text customer_group
        number weeks_with_purchase_last_52
        number different_products_last_52
        number pieces_last_52
        number reduced_pieces_last_52
        number place_by_the_model
        true_or_false in_top_tenth
        text chance_of_buying
        number part_1
        number part_2
        number discount_score
        true_or_false is_yes
        text discount_answer
        number note_order
        text note
        number knowledge_order
        text how_much_we_know
        number products_on_the_list
        text sources
        text products
    }
    look_up_products {
        number article_id
        text product_name
        text product_type
        text colour_group
    }
    dim_voucher_customers {
        text data_id PK
        number got_voucher
        number responded
        text facts_code
        number customers_with_these_facts
        number test_quarter
        text tie_code
    }
    voucher_model_inputs {
        text data_id PK
        number test_quarter
        number got_voucher
        number responded
        text f1
        text f2
        text f3
        text f4
        text f5
        text f6
        text f7
        text f8
        text f9
        text f11
        text f12
        text f13
        text f14
        text f15
        text f16
        text f17
        text f20
        text f21
        text f22
        text f23
        text f24
        text f25
        text f27
        text f29
        text f34
        text f36
        text f37
        text f38
        text f39
        text f41
        text f42
        text f46
        text f50
        text f51
        text f54
        text f55
        text f58
        text f59
        text f60
        text f62
        text f63
        text f64
        text f65
        text f66
        text f67
        text f68
        text f69
        text f71
        text f72
        text f73
        text f74
        text f77
        text f78
        text f79
        text f80
        text f81
        text f82
    }
```

### How to read it

- **A box is a table.** Each line in a box is one column: first the kind of value it holds,
  then its name.
- **The kinds of value.** `number` is a whole number. `decimal` is a number with digits behind
  the point. `date` is a day. `text` is words or a code. `true_or_false` is one of the two.
- **PK** marks the column that names one row of the table. No two rows have the same value in
  it. In `fct_customer_week` two columns do that together: the customer and the week. The same
  two name a row of the features and of the labels, and a row of each of the two tables of
  the discount score. In `fct_best_sellers` and in `fct_judged_best_sellers` the week and
  the place name a row, and in `fct_list_hits` it takes four columns: the week, the
  customer, the product and the list. The three stored tables of the final list hold one
  week only, so one column is enough there: the customer in `features_final_week` and in
  `fct_final_list`, and the place in `fct_final_best_sellers`. In the two boxes of the
  voucher test it is `data_id`, the number of a row in the published file. The letters
  stand for "primary key".
- **FK** marks a column that points to a row of another table. The letters stand for "foreign
  key".
- **The four views of the final list carry no marks.** A view stores nothing. dbt's short
  checks stand next to the columns of the table that a view reads, and one longer check
  compares each view with that table. Their lines are drawn all the same, and the table
  further down names the check behind each.
- **A line joins two tables that share a column.** The words on the line name the column.
- **The ends of a line say how many.** The end with two short strokes is the "one" side. The
  end that splits into three is the "many" side: one customer has many purchases, and one
  purchase has one customer. A small ring at an end means "or none at all". A line with two
  short strokes at both ends joins exactly one row with exactly one row. An end with a ring
  and one short stroke means "one row or none".

`fct_purchases` has no PK. One row is one piece bought, and the files give a piece no number
of its own. Two rows that are equal in every column are two pieces, and both are kept.

### The four clean tables and their links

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

### The features and the labels of stage 2

Stage 2 asks, for a customer and a week: will this customer buy in that week? The two tables
hold one row for each such question. `week_start` is the first day of the week that is
predicted. It is also the **cut-off date** of the row.

- `features_customer_week` says what was known about the customer before that day. Each of its
  thirty figures is counted from the customer's purchases in the 52 weeks before it. Step 2.1
  wrote the first sixteen. Step 2.2 added fourteen, because the owner asked on 26 Dec 2026 for
  more features before the models are compared.
- `labels_customer_week` says what happened from that day on: whether the customer bought in
  the week.

A customer has a row for a week only if they bought in the 52 weeks before it. The two tables
are **views**. A view stores nothing: it is a saved query, and BigQuery works its rows out from
`fct_customer_week` whenever somebody reads it. [decisions.md](decisions.md#during-stage-2)
gives the reason for each of these choices, and
[target_and_features.md](target_and_features.md) describes the two tables in plain words and
takes a first look at what they hold.

| Link | In words | What a check makes sure of |
| --- | --- | --- |
| `dim_customers` to `features_customer_week` and to `labels_customer_week`, through `customer_key` | A customer has a row for every week before which they bought, so many rows or none. | Every row belongs to a customer that exists |
| `features_customer_week` to `labels_customer_week`, through `customer_key` and `week_start` | Every row of features has exactly one row of labels, for the same customer and week, and the other way round. | No customer and week is in one of the two tables only |
| `labels_customer_week` to `fct_customer_week`, through `customer_key` and `week_start` | A label that says "bought" has the customer-week that holds what was bought. A label that says "not bought" has none. A customer-week has no label if the customer had not bought in the 52 weeks before it, or if its week is not one that is predicted. | Every label says what the purchases of that week say |

No line leads from the features to `fct_customer_week`, although they are counted from it. A
row of features does not point to one customer-week: it adds up all the customer-weeks of the
52 weeks before its cut-off date.

### The customer groups of stage 2B

Stage 2B asks who the customers are. `dim_customer_groups` sorts every customer of the
customer file into exactly one of eight groups by plain rules, such as "Frequent", "New" or
"Slipping away". It does so for one day, the **day of the groups**, 1 Jul 2020, which is the
column `cut_off_date`: a group is worked out from purchases before that day and from nothing
after. The other columns are the counts of the 52 weeks before that day which decide the
group. They are the features of stage 2 for the week that starts on that day.

The table is stored, and it has one row per customer, like `dim_customers`. A customer is a
number in it, never a name or an id. It is still a table about single customers, so nothing
public reads it: the result tables that are built from it hold totals only.
[decisions.md](decisions.md#during-stage-2b) has the rule of each group and the reason for
each choice.

`dim_customer_moves` asks how long such a group lasts. It sorts every customer twice, by the
same rules, on two days that lie 52 weeks apart: the **earlier day**, 25 Sep 2019, and the
**later day**, 23 Sep 2020, which is the morning after the last day of the data. So a row
says where a customer stood a year ago and where they stand now. The 52 weeks before the
earlier day are year 1 of the data and the 52 weeks between the two days are year 2, and the
other columns say in how many weeks of each year the customer bought, how many pieces, and
what they spent. The later day has the eight groups. The earlier day has six: the data starts
six days before year 1, which is too little to tell "New" from "Back" or "Gone" from "No
purchase yet", so each of those pairs is one group there.

| Link | In words | What a check makes sure of |
| --- | --- | --- |
| `dim_customers` to `dim_customer_groups`, through `customer_key` | Every customer has exactly one row with their group, and every row belongs to one customer. | No customer is missing or there twice, and every row belongs to a customer that exists |
| `dim_customers` to `dim_customer_moves`, through `customer_key` | Every customer has exactly one row with their group on the earlier day and their group on the later day, and every row belongs to one customer. | No customer is missing or there twice, and every row belongs to a customer that exists |

No line leads from these two tables to the features or to `fct_customer_week`, although the
groups are counted from them, for the same reason as above: a group adds up the purchases of
many weeks. And no line joins the two tables with each other: they hold the groups of
different days, and each is counted from the purchases, not from the other.

### The lists of stage 4

Stage 4 asks what to show each customer: twelve products for a customer and a week. Step 4.1
starts with two lists that need no model. The **best-sellers** are the twelve products that
sold the most pieces in the week before. **"Buy again"** is the customer's own products of
the 52 weeks before, the most recent first, filled up with best-sellers where fewer than
twelve are known. As in stage 2, `week_start` is the first day of the week a list is made
for, and it is the **cut-off date** of the list: a list is made from purchases before that
day and from nothing after.

- `fct_best_sellers` holds the best-seller list of each of the 40 weeks from 25 Sep 2019 to
  30 Jun 2020: one row for each week and place, with the product at that place and the
  pieces it sold in the week before. It is the same list for every customer.
- `fct_list_hits` says where a list was right. It has one row for every product that a
  customer bought in a week and that stood on one of the customer's two lists for that week:
  on which list (`list_order` 1 is the best-sellers, 2 is "Buy again"), at which place, and
  whether it stood on "Buy again" because the customer had bought it before.

- `fct_judged_best_sellers` holds the best-seller list of each of the 12 live weeks, from
  1 Jul to 22 Sep 2020, made by the same rule. Step 4.3 judges the lists on those weeks. It
  is a table of its own so that the table of step 4.1 stays as that step built it.

The lists "Buy again" themselves are not stored. Twelve rows for every buyer of every week
would take more room than the project has left in BigQuery, so only the hits are kept. A
customer is a number in `fct_list_hits`, never a name or an id. It is still a table about
single customers, so nothing public reads it: the result tables that are built from it hold
totals only. [decisions.md](decisions.md#during-stage-4) has the rule of each list and the
reason for each choice.

| Link | In words | What a check makes sure of |
| --- | --- | --- |
| `dim_articles` to `fct_best_sellers`, through `article_id` | A product stands on the best-seller lists of many weeks, or of none. A place of a list holds exactly one product. | Every product on a list is a product that exists |
| `dim_articles` to `fct_judged_best_sellers`, through `article_id` | The same for the best-seller lists of the live weeks. | Every product on a list is a product that exists |
| `dim_customers` to `fct_list_hits`, through `customer_key` | A customer has many hits, or none. A hit belongs to exactly one customer. | Every hit belongs to a customer that exists |
| `dim_articles` to `fct_list_hits`, through `article_id` | A product is a hit many times, or never. A hit is exactly one product. | Every hit is a product that exists |
| `fct_customer_week` to `fct_list_hits`, through `customer_key` and `week_start` | A customer who bought in a week has many hits in it, or none. A hit belongs to exactly one customer-week. | Every hit is a product that the customer bought in that week, and it stood on their list at that place |

No line joins `fct_list_hits` with `fct_best_sellers`, although a hit of the best-seller list
is a row of both. Only the hits of one of the two lists point there, so it is not a link
that holds for every row. A check still compares the two: a hit of the best-seller list has
the place that the list gives the product. Step 4.3 stores no table of hits for the live
weeks at all. It counts them inside its queries, twice and in two ways, and a check compares
the two counts.

### The discount score of stage 3

Stage 3 asks who really needs a discount. H&M's data cannot answer that fully: it holds
purchases only, and it never says who was offered a discount. Step 3.3 builds a score from
two things that the data does say about a customer on the first morning of a week, and
tests it on the 12 live weeks, 1 Jul to 22 Sep 2020. As before, `week_start` is the first
day of the week and the **cut-off date** of a score.

- `fct_discount_scores` has one row for every scored customer of a live week: a customer who
  bought in the 52 weeks before it. `part_1` says how unlikely the customer is to buy in the
  week on their own, from the order of the purchase model of stage 2. `part_2` says how much
  of what the customer bought in the 52 weeks before was bought at a reduced price. Both
  are whole numbers from 0 to 100. The table also keeps the two counts behind part 2: the
  pieces and the reduced pieces. The score itself is not stored. It is part 1 times part 2,
  divided by 100 and rounded down, and the answer is yes, "give a discount", from a score
  of 50 on.
- `fct_discount_outcomes` says what happened: one row for every customer who bought in a
  live week, with the pieces, the pieces of products that had a regular price on the first
  day of the week, and how many of those were reduced. The score is tested against this
  table, so the two are kept apart, and the table of the scores does not read it.

"Reduced" is a guess. A piece counts as reduced if it cost 95 percent or less of the
regular price that its product had on the first day of the week, found from earlier prices
only. Step 1.3 asked whether a reduced price can be read from the prices at all, and the
answer was no ([markdown_check.md](markdown_check.md)). The owner allowed the label for the
discount score as an exception. A customer is a number in both tables, never a name or an
id. They are still tables about single customers, so nothing public reads them: the result
tables that are built from them hold totals only. [decisions.md](decisions.md#during-stage-3)
has every rule of the score and of its test.

| Link | In words | What a check makes sure of |
| --- | --- | --- |
| `dim_customers` to `fct_discount_scores`, through `customer_key` | A customer has a score in many live weeks, or in none. A score belongs to exactly one customer. | Every score belongs to a customer that exists |
| `dim_customers` to `fct_discount_outcomes`, through `customer_key` | A customer bought in many live weeks, or in none. A row of outcomes belongs to exactly one customer. | Every row of outcomes belongs to a customer that exists |
| `fct_customer_week` to `fct_discount_outcomes`, through `customer_key` and `week_start` | A customer-week of a live week has exactly one row of outcomes, and a customer-week of another week has none. | Every buyer of a live week has one row, with the pieces of that customer-week, and all three counts are what the single purchases say |
| `fct_discount_scores` to `fct_discount_outcomes`, through `customer_key` and `week_start` | A scored customer has a row of outcomes if they bought in the week, and none if not. A buyer has a score if they bought in the 52 weeks before, and none if not. | In every live week the scores are as many as the scored customers of the replay of step 2.3, and those with a row of outcomes as many as its scored buyers |

No line joins `fct_discount_scores` with the features or the labels of stage 2, although
the scored customers of a live week are the same in all three. The table takes them from
the scores that the replay wrote (`replay_scores` in the dataset `ml`), and a check makes
sure that it has exactly those rows.

### The final list of stage 5

Stage 5 puts the three answers of the project into one list: who is likely to buy, who gets
a discount yes or no, and what to show. The list is made for one week, the week from
23 Sep 2020, which is the first week after the data ends. Its first day is the **cut-off
date**: everything on the list comes from purchases before that day. Nobody can ever read
who bought in that week, so nothing on the list can be set against what happened. The two
models and the discount score were judged on earlier weeks, in steps 2.3, 4.3 and 3.3.

- `features_final_week` holds the thirty features of stage 2 for that one week: one row for
  every customer who bought in the 52 weeks before it. These customers are the customers of
  the list. It is a view. `features_customer_week` has rows for the weeks of year 2 only,
  and its query is not changed any more, so this view is counted by a copy of that query.
  A check runs the copy on a week that both hold and compares every customer.
- `fct_final_best_sellers` holds the twelve best-sellers of the week before, by the rule of
  step 4.1.
- `fct_final_list` is the list itself: a stored table with one row for each customer of the
  list. It holds facts only: the customer group on 23 Sep 2020, four counts of what the
  customer bought in the 52 weeks before, the place in the order of the purchase model and
  whether that place lies in the top tenth, the two parts of the discount score, and where
  the products of the customer's list come from, one digit for each place.
- `final_list` is a view on that table, with one row for each of its rows. It adds what
  follows from the facts: the name of the group, a word for the chance of buying, the
  discount score with its yes or no and a note, and how much is known about the customer.
  So a rule of the score can be changed without making the list again.
- `final_list_products` is a view with one row for each product of a customer's list: the
  place, the product with its name, its type and its colour group, and where it comes
  from. The products themselves are in `final_recommendations` in the dataset `ml`.
- `look_up_customers` and `look_up_products` are two views for a page on which a person
  looks up single customers. The first has the rows of `final_list` for the customers who
  stand in the top tenth or have a yes, each with their products in one column. The second
  names the products on the lists of those customers.

A customer is a number in all seven, never a name or an id. They are still tables and views
about single customers, so nothing public reads them: the six result tables that are built
from them hold totals only. The discount score passed one of its two pass lines in step 3.3
and missed the other. So a yes on the list is a hint for a person to look at a customer, and
no finding that a discount is needed. [decisions.md](decisions.md#during-stage-5) has every
rule of the list.

| Link | In words | What a check makes sure of |
| --- | --- | --- |
| `dim_customers` to `features_final_week` and to `fct_final_list`, through `customer_key` | A customer has one row, or none: a customer who did not buy in the 52 weeks before the week is not on the list. A row belongs to exactly one customer. | Every row belongs to a customer that exists, and no customer has two rows |
| `features_final_week` to `fct_final_list`, through `customer_key` | Every customer with features for the week has exactly one row on the list, and the other way round. | No customer is in one of the two only, each has exactly one score of the model, and the places on the list follow those scores (`final_list_follows_the_order_of_the_model`) |
| `dim_customer_moves` to `fct_final_list`, through `customer_key` | A customer of the customer file has one row on the list, or none. Every row of the list has the customer's row in the table of the moves, whose later day is the first day of the week of the list. | The group on the list is the group that the table of the moves gives the customer on its later day (`final_list_parts_follow_their_rule`) |
| `dim_articles` to `fct_final_best_sellers`, through `article_id` | A product stands at one place of the best-seller list, or at none. A place holds exactly one product. | Every product on the list is a product that exists |
| `fct_final_list` to `final_list`, through `customer_key` | Every row of the stored list has exactly one row in the view, and the other way round. | No customer is in one of the two only, and everything that the view adds follows from its rule (`final_list_answers_follow_the_parts`) |
| `fct_final_list` to `final_list_products`, through `customer_key` | A customer of the list has up to twelve rows, one for each product of their list. | The rows are the places of the customer's list, and each source is what the purchases before the week say (`final_list_sources_follow_their_rule`) |
| `dim_articles` to `final_list_products`, through `article_id` | A product stands on the lists of many customers, or of none. A row holds exactly one product. | Every product of a list is named as the products table names it (`final_list_answers_follow_the_parts`) |
| `final_list` to `look_up_customers`, through `customer_key` | A customer of the list has one row in the look-up view if they stand in the top tenth or have a yes, and none if not. | The view holds exactly those customers, and it shows of each what the list shows (`final_list_answers_follow_the_parts`) |
| `dim_articles` to `look_up_products`, through `article_id` | A product has one row if it stands on the list of a customer of the look-up view, and none if not. | The view holds exactly those products, each once and under its name (`final_list_answers_follow_the_parts`) |

No line joins the list with `fct_customer_week` or with `fct_purchases`, although its counts
come from them, for the same reason as above: a row of the list adds up the purchases of
52 weeks. A check counts them a second time, day by day, and looks at no day from
23 Sep 2020 on (`final_list_counts_only_earlier_purchases`).

### The voucher test of stage 3

Two boxes stand apart from all the others. They hold no customer of H&M's. The online shop
Lazada once gave vouchers to some of its customers by chance and published what happened,
with the research paper DESCN (KDD 2022). Step 3.2 tries a yes or no rule for vouchers on
those published results. The project only reads them, and nothing is sent to anybody.

- `dim_voucher_customers` is a stored table with one row for each row of the random part
  of the published file, which counts as one customer of that shop. It says whether the
  customer got a voucher and whether they responded, and it puts the customer in one of
  four quarters of the test. The quarter comes from `facts_code`, a code worked out from
  all 83 facts that the file holds about the customer. So customers who are written alike
  in every fact are always in the same quarter. `tie_code` puts customers with the same
  score in an order that has nothing to do with the file.
- `voucher_model_inputs` is a view with the same customers. It is everything that the job
  of step 3.2 may read: the quarter, the voucher, the response, and 57 of the 83 facts, as
  the file writes them. The facts have no names in the file, only numbers. The other 26
  are left out by a rule that [decisions.md](decisions.md#during-stage-3) gives.

`data_id` is the number of a row in the file and no customer id: the file holds none.
Both are still about single customers of that shop, so nothing public reads them. The six
result tables of the step hold totals only.

| Link | In words | What a check makes sure of |
| --- | --- | --- |
| `dim_voucher_customers` to `voucher_model_inputs`, through `data_id` | Every customer of the test has exactly one row in the view, and the other way round. | Every row of the view belongs to a customer of the table and no customer has two rows. A longer check makes sure that no customer is missing from the view, and that the view says the same quarter, voucher and response as the table (`voucher_customers_follow_their_rule`) |

No line joins the two boxes with a box that holds H&M's data, and none ever may: a test
reads dbt's own list of what is built from what and makes sure of it
(`tests/test_voucher_readout.py`).

## Where the tables sit

BigQuery keeps its tables in groups that it calls datasets. This project has one dataset for
each stage of the way from the files to the results. An arrow leads from a table to the
table that is built from it. The seven rounded boxes are not tables. They are Python
programs: the job of step 2.2, which compares the models and gives the customers a score, the
replay of step 2.3, which scores the 12 live weeks with the best model and then counts who
bought, the what-to-show job of step 4.2, which makes a ranked list of twelve products
for every customer who bought in a judging week, the job of the live lists of step 4.3,
which makes the same kind of list for every customer who bought in a live week, the two
jobs of the final list of step 5.1, of which the first puts the customers of the list in
the order of the purchase model and the second makes twelve products for each of them, and
the job of step 3.2, which learns a yes or no rule for vouchers on the voucher test.

One dataset stands apart: `raw_voucher_test`. It holds the voucher test of stage 3, which
is another company's data and not H&M's. Its two tables lead to three views. From there
one way leads straight to the result tables, and a second way leads through the customers
of the test and the job of step 3.2 to the scores of those customers, and then to the
result tables. No arrow joins anything on these ways with a table that holds H&M's data.

```mermaid
flowchart LR
    subgraph raw["raw: the files as they are"]
        raw_transactions_train["transactions_train"]
        raw_customers["customers"]
        raw_articles["articles"]
    end
    subgraph raw_voucher_test["raw_voucher_test: the voucher test, not H&M's data"]
        random_part
        targeted_part
    end
    subgraph staging["staging: proper types and short keys"]
        stg_purchases
        stg_customers
        stg_articles
        stg_voucher_random
        stg_voucher_targeted
        stg_voucher_random_as_written
    end
    subgraph marts["marts: the four clean tables, the features and labels, the customer groups, the lists, the discount score, the final list, the customers of the voucher test"]
        fct_purchases
        fct_customer_week
        dim_customers
        dim_articles
        features_customer_week
        labels_customer_week
        dim_customer_groups
        dim_customer_moves
        fct_best_sellers
        fct_list_hits
        fct_judged_best_sellers
        fct_discount_scores
        fct_discount_outcomes
        features_final_week
        fct_final_best_sellers
        fct_final_list
        final_list
        final_list_products
        look_up_customers
        look_up_products
        dim_voucher_customers
        voucher_model_inputs
    end
    subgraph ml["ml: what the seven model jobs write"]
        propensity_scores
        propensity_scored_weeks
        propensity_contest
        propensity_importance
        propensity_run
        replay_scores
        evaluation_weekly
        replay_run
        recommendations
        recommendation_inputs
        recommendation_run
        replay_recommendations
        replay_recommendation_inputs
        replay_recommendation_run
        final_scores
        final_score_run
        final_recommendations
        final_recommendation_run
        voucher_scores
        voucher_run
    end
    subgraph reporting["reporting: small tables of totals"]
        result_tables["one or more tables for each answer"]
    end
    likely_buyer_job(["the likely-buyer job, in Python"])
    replay_job(["the replay of the live weeks, in Python"])
    what_to_show_job(["the what-to-show job, in Python"])
    live_lists_job(["the job of the live lists, in Python"])
    final_order_job(["the job that puts the final list in order, in Python"])
    final_products_job(["the job of the products of the final list, in Python"])
    voucher_rule_job(["the job of the yes or no rule on the voucher test, in Python"])

    raw_transactions_train --> stg_purchases
    raw_customers --> stg_customers
    raw_articles --> stg_articles
    stg_customers --> stg_purchases
    stg_purchases --> fct_purchases
    stg_customers --> dim_customers
    stg_articles --> dim_articles
    fct_purchases --> fct_customer_week
    fct_customer_week --> features_customer_week
    fct_customer_week --> labels_customer_week
    features_customer_week --> labels_customer_week
    fct_customer_week --> dim_customer_groups
    features_customer_week --> dim_customer_groups
    dim_customers --> dim_customer_groups
    dim_customer_groups --> result_tables
    fct_customer_week --> dim_customer_moves
    dim_customers --> dim_customer_moves
    dim_customer_moves --> result_tables
    fct_purchases --> fct_best_sellers
    fct_purchases --> fct_list_hits
    fct_customer_week --> fct_list_hits
    fct_best_sellers --> fct_list_hits
    fct_list_hits --> result_tables
    fct_best_sellers --> result_tables
    fct_purchases --> result_tables
    fct_customer_week --> result_tables
    dim_customers --> result_tables
    dim_articles --> result_tables
    features_customer_week --> result_tables
    labels_customer_week --> result_tables
    features_customer_week --> likely_buyer_job
    labels_customer_week --> likely_buyer_job
    likely_buyer_job --> propensity_scores
    likely_buyer_job --> propensity_scored_weeks
    likely_buyer_job --> propensity_contest
    likely_buyer_job --> propensity_importance
    likely_buyer_job --> propensity_run
    propensity_scores --> result_tables
    propensity_scored_weeks --> result_tables
    propensity_contest --> result_tables
    propensity_importance --> result_tables
    propensity_run --> result_tables
    features_customer_week --> replay_job
    labels_customer_week --> replay_job
    fct_customer_week --> replay_job
    propensity_contest --> replay_job
    propensity_run --> replay_job
    replay_job --> replay_scores
    replay_job --> evaluation_weekly
    replay_job --> replay_run
    replay_scores --> result_tables
    replay_run --> result_tables
    fct_purchases --> what_to_show_job
    fct_customer_week --> what_to_show_job
    dim_articles --> what_to_show_job
    what_to_show_job --> recommendations
    what_to_show_job --> recommendation_inputs
    what_to_show_job --> recommendation_run
    recommendations --> result_tables
    recommendation_inputs --> result_tables
    recommendation_run --> result_tables
    fct_purchases --> fct_judged_best_sellers
    fct_judged_best_sellers --> result_tables
    fct_purchases --> live_lists_job
    fct_customer_week --> live_lists_job
    dim_articles --> live_lists_job
    live_lists_job --> replay_recommendations
    live_lists_job --> replay_recommendation_inputs
    live_lists_job --> replay_recommendation_run
    replay_recommendations --> result_tables
    replay_recommendation_inputs --> result_tables
    replay_recommendation_run --> result_tables
    random_part --> stg_voucher_random
    targeted_part --> stg_voucher_targeted
    stg_voucher_random --> result_tables
    stg_voucher_targeted --> result_tables
    random_part --> stg_voucher_random_as_written
    stg_voucher_random --> dim_voucher_customers
    stg_voucher_random_as_written --> dim_voucher_customers
    dim_voucher_customers --> voucher_model_inputs
    stg_voucher_random_as_written --> voucher_model_inputs
    voucher_model_inputs --> voucher_rule_job
    voucher_rule_job --> voucher_scores
    voucher_rule_job --> voucher_run
    dim_voucher_customers --> result_tables
    voucher_scores --> result_tables
    voucher_run --> result_tables
    fct_purchases --> fct_discount_outcomes
    fct_purchases --> fct_discount_scores
    replay_scores --> fct_discount_scores
    fct_discount_scores --> result_tables
    fct_discount_outcomes --> result_tables
    fct_customer_week --> features_final_week
    fct_purchases --> fct_final_best_sellers
    features_customer_week --> final_order_job
    labels_customer_week --> final_order_job
    features_final_week --> final_order_job
    propensity_contest --> final_order_job
    propensity_run --> final_order_job
    final_order_job --> final_scores
    final_order_job --> final_score_run
    fct_purchases --> final_products_job
    fct_customer_week --> final_products_job
    dim_articles --> final_products_job
    final_products_job --> final_recommendations
    final_products_job --> final_recommendation_run
    fct_customer_week --> fct_final_list
    fct_purchases --> fct_final_list
    dim_customer_moves --> fct_final_list
    fct_final_best_sellers --> fct_final_list
    final_scores --> fct_final_list
    final_recommendations --> fct_final_list
    fct_final_list --> final_list
    fct_final_list --> final_list_products
    final_recommendations --> final_list_products
    dim_articles --> final_list_products
    final_list --> look_up_customers
    final_recommendations --> look_up_customers
    final_list --> look_up_products
    final_list_products --> look_up_products
    dim_articles --> look_up_products
    final_list --> result_tables
    final_list_products --> result_tables
    final_recommendations --> result_tables
    final_score_run --> result_tables
    final_recommendation_run --> result_tables
```

| Dataset | What it holds | Who builds it |
| --- | --- | --- |
| `raw` | The three files from Kaggle as they are, every column as text | The job "Load raw data" |
| `raw_voucher_test` | The two files of the voucher test of stage 3, every column as text: the random part whole, and three columns of the targeted part. It is another company's data, so it has a dataset of its own | The job "Load the voucher test" |
| `staging` | The same three tables with proper types and short keys, and the two tables of the voucher test with proper types. The random part of the voucher test has a second view, which keeps every fact as the file writes it. They are views: a view stores nothing and reads its raw table whenever it is used | dbt |
| `marts` | The twenty-two tables and views of the first picture: the four clean tables, which are stored, the features and labels of stage 2, which are views, the two tables of the customer groups of stage 2B, which are stored, the three tables of the lists of stage 4, which are stored, the two tables of the discount score of stage 3, which are stored, the seven of the final list of stage 5: two stored tables and five views, and the two of the voucher test of step 3.2, which hold nothing of H&M's: a stored table and a view | dbt |
| `ml` | What the seven model jobs write. Step 2.2: how the models compared, the scores that the best model gives the customers in the judging weeks, and what it leans on. Step 2.3: the scores for the live weeks and what happened in them. Step 4.2: a ranked list of twelve products for every buyer of a judging week, and what the model of the list leans on. Step 4.3: the same for every buyer of a live week. Step 5.1: a score of the purchase model and twelve products for every customer of the final list. Step 3.2: three scores for every customer of the voucher test, which is not H&M's data | The jobs `retail.propensity.compare_models`, `retail.replay.live_weeks`, `retail.recommend.rank_products`, `retail.replay.live_lists`, `retail.final_list.order_customers`, `retail.final_list.list_products` and `retail.discount.learn_voucher_rule`, between two runs of dbt |
| `reporting` | Small tables of totals, such as one row per week. The pages with results are written from them | dbt |

`stg_purchases` is built from two tables. It takes the purchases from the file and looks up
each customer's short number in `stg_customers`. The view of the labels reads the features to
know which customers and weeks have a row, and `fct_customer_week` to see who bought. The
table of the customer groups reads the features for the counts of the last 52 weeks,
`fct_customer_week` to see who bought before those weeks, and `dim_customers` so that every
customer of the file gets a row. The table of the moves counts both of its days straight from
`fct_customer_week`: the features exist only for the weeks of year 2, and the later day lies
after the last of them. The best-seller lists are counted from the purchases. The table of
the hits reads the purchases twice, for what a customer bought before a week and for what
they bought in it, `fct_customer_week` for who bought in a week, and the best-seller lists.
The result tables of step 4.2 read the best-seller lists too: they say which products of a
ranked list are best-sellers of the week. The best-seller lists of the live weeks are
counted from the purchases in the same way, and the result tables of step 4.3 read them.
Those tables also read the customer groups of step 2B.1, for the table by group and for
the example customers, and the products table, for the names of the products on the lists
of the examples.

The table of the discount scores of step 3.3 reads the scores that the replay wrote for
the live weeks, and the purchases twice: for the pieces that a customer bought in the
52 weeks before a week, and for the prices that every product was sold at before it. It is
the one table of `marts` that reads a table of `ml`, so it is built in the last part of a
build, after the replay. The table of the outcomes reads the purchases only. The result
tables of the discount score read both, and the customer groups of step 2B.1 for the table
by group.

The final list of step 5.1 is built from five sides. The view of the features of its
week reads `fct_customer_week`, as the features of every other week do, and the best-sellers
of the week before are counted from the purchases. The first of the two jobs reads the
features and the labels of the 40 weeks that the purchase model learns from, the two tables
in which the comparison names its best model, and the features of the week of the list. The
second reads what the what-to-show job reads. The stored list then reads the scores and the
products that the two jobs wrote, `fct_customer_week` for who is on the list, the purchases
twice, for what a customer bought in the 52 weeks before and for the prices that every
product was sold at, the table of the moves for the customer group, and the best-sellers
for where a product of a list comes from. The four views read the stored list, the products
that the second job wrote, and the products table for the names. The six result tables of
the step read the views, the products of the lists and the two rows about the runs of the
jobs.

The three views of the voucher test read their raw tables and nothing else, and the three
result tables of step 3.1, whose names start with `discount`, read two of those views and
nothing else. Step 3.2 goes on from there. The table of the customers of the test reads two
views of the random part: one for the voucher and the response, and one for the facts as
the file writes them, from which the quarter of each customer follows. The view of the
inputs reads that table and the facts. The job of the step reads this one view and writes
the scores. Two of the six result tables of the step, whose names start with `voucher`, need
no score: one counts the customers who share all their facts, and one works the effect of
the voucher out among customers who are alike in three facts. The other four read the
scores and the table of the customers. A test reads dbt's own list of what is built from
what and makes sure that no table has both the voucher test and an H&M table behind it
(`tests/test_voucher_readout.py`).

### The dataset `ml`

A model is trained in Python, not in SQL. So one dataset is not built by dbt. The likely-buyer
job reads the features and the labels, compares the models, and writes five tables into `ml`.
The replay writes three more, the what-to-show job another three, the job of the live lists
three, the two jobs of the final list two each, and the job of the yes or no rule on the
voucher test two. dbt then reads all of them like the raw tables, checks them, and builds
tables from them.

| Table | One row is | Columns |
| --- | --- | --- |
| `propensity_scores` | a customer and a judging week | `customer_key`, `week_start`, `score_in_millionths` |
| `propensity_scored_weeks` | a week that was scored | which model gave the scores, and the weeks and rows it had learned from |
| `propensity_contest` | a model, blend or simple rule in a selection week | the buyers it found in the top tenth of the customers |
| `propensity_importance` | an input of the best model, or a group of inputs | the buyers found before and after its values are shuffled |
| `propensity_run` | the last run of the job | the day, the weeks of the comparison, and two codes that say whether anything has changed |

`propensity_scores` is the only one of them with a row per customer. Its `customer_key` points
to `dim_customers`, and a check follows that link. A second check makes sure that every row of
`features_customer_week` in a judging week has exactly one score, and that no other row has one.

The replay of step 2.3 takes the model that the comparison named, lets it learn once more from
all 40 weeks before the live weeks, and scores the 12 live weeks. Only after the scores are
fixed does it read who bought. So besides the features and the labels it reads
`propensity_contest` and `propensity_run`, which name the best model, and `fct_customer_week`,
which says how many customers bought in a week at all.

| Table | One row is | Columns |
| --- | --- | --- |
| `replay_scores` | a customer and a live week | `customer_key`, `week_start`, `score_in_millionths` |
| `evaluation_weekly` | a live week and one of three lines of customers: by the model and by the two simple rules | the scored customers, the buyers, and the buyers in the top tenth of the line, as the job counted them |
| `replay_run` | the last run of the replay | the day, the model, the weeks it learned from, and three codes: two say whether anything has changed, and one stands for all the scores |

`replay_scores` has a row per customer too, with the same two checks: its `customer_key` points
to `dim_customers`, and every row of `features_customer_week` in a live week has exactly one
score. No result table is built from `evaluation_weekly`. dbt counts the same figures a second
time in SQL, and a check compares the two counts for every week and line.

The what-to-show job of step 4.2 has no score of a customer. It asks which products to show.
For every customer who bought in a judging week it gathers products from three sources, lets
a model give each of them a chance of being bought, and writes the twelve with the highest
chance as that customer's list. It reads the purchases from before the last week of the
lists, the products table for the design, the type and the department of a product, and
`fct_customer_week` for who bought in each week of the lists. It never reads what was bought
in a week before the lists of that week are fixed, and it counts no hit.

| Table | One row is | Columns |
| --- | --- | --- |
| `recommendations` | a customer and a judging week in which they bought | `week_start`, `customer_key`, and the twelve products of the list, `product_01` to `product_12` |
| `recommendation_inputs` | an input of the model | its name and group, how often the model split by it, and how much that helped the model |
| `recommendation_run` | the last run of the job | the day, the model, the weeks it learned from and the weeks of the lists, how many candidates and lists there were, and three codes: two say whether anything has changed, and one stands for all the lists |

`recommendations` has a row per customer and week. Its `customer_key` points to
`dim_customers`, and a check follows that link. More checks make sure that every buyer of a
judging week has exactly one list and nobody else has one, that a list holds different
products without a gap, that each of them was sold in the four weeks before the week, and
that each of them comes from one of the three sources. dbt compares the lists with the
purchases of the week in SQL: the hits are counted inside the queries and stored nowhere.
`dbt/models/ml/sources.yml` describes every column.

The job of the live lists of step 4.3 makes the same kind of list for every customer who
bought in one of the 12 live weeks. It has no rule of its own for a list: it runs the
program of the what-to-show job with other weeks. The model learns once, from the buyers of
the weeks before the live weeks, and is not trained again as the live weeks go by. A list of
a later live week may use what was bought in an earlier one, because by then that is the
past. The job reads the purchases from before the last live week, and it counts no hit.

| Table | One row is | Columns |
| --- | --- | --- |
| `replay_recommendations` | a customer and a live week in which they bought | the columns of `recommendations` |
| `replay_recommendation_inputs` | an input of the model | the columns of `recommendation_inputs` |
| `replay_recommendation_run` | the last run of the job | the columns of `recommendation_run` |

The same checks stand behind `replay_recommendations` as behind `recommendations`: every
buyer of a live week has exactly one list and nobody else has one, a list holds different
products without a gap, each of them was sold in the four weeks before the week, and each
comes from one of the three sources. It is a table about single customers, so nothing
public reads it, with one exception that the design asks for: the lists of six example
customers are shown under neutral labels, with the products by name
([decisions.md](decisions.md#during-stage-4) says how they are picked and what is shown).

The two jobs of the final list of step 5.1 have no rule of their own for a model either.
The first takes the model that the comparison named, lets it learn once more from the
40 weeks before the week from 23 Sep 2020, and gives a score to every customer who bought
in the 52 weeks before that week. It calls the program of the comparison as it is. There
are no answers for that week, so the job reads none and counts nothing. The second runs the
program of the what-to-show job for that one week. Its model learns once, from the buyers
of the same 40 weeks, and then it makes a list for every customer of the final list, and
not only for the buyers of a week: nobody can know who buys in the week after the data.

| Table | One row is | Columns |
| --- | --- | --- |
| `final_scores` | a customer of the final list | `customer_key`, `week_start`, `score_in_millionths` |
| `final_score_run` | the last run of the first job | the day, the model, the weeks and the rows it learned from, how many customers it scored, and three codes: two say whether anything has changed, and one stands for all the scores |
| `final_recommendations` | a customer of the final list | the columns of `recommendations` |
| `final_recommendation_run` | the last run of the second job | the columns of `recommendation_run` |

`final_scores` and `final_recommendations` have one row for each customer of the list. The
`customer_key` of each points to `dim_customers`, and a check follows that link. More
checks make sure that every customer of the list has exactly one score and exactly one
list and nobody else has one, that a list holds different products without a gap, that
each of them was sold in the four weeks before the week, and that each comes from one of
the three sources. The score is used as an order and never shown as a chance: dbt turns it
into a place, and the list shows the place. Both tables are about single customers, so
nothing public reads them.

The job of step 3.2 is the one job that reads nothing of H&M's. It reads the view
`voucher_model_inputs`: the customers of the voucher test, which the online shop Lazada
published with the research paper DESCN (KDD 2022). The test is cut into four quarters. For
each quarter, models learn from the customers of the other three who responds with a
voucher and who responds without, and then score the customers of this quarter. So every
customer gets scores, and none from a model that saw them. The job turns no score into a
yes or a no and counts no response among the customers it scored: dbt does that.

| Table | One row is | Columns |
| --- | --- | --- |
| `voucher_scores` | a customer of the random part of the voucher test | `data_id`, `test_quarter`, and three scores in billionths, one for each order that the step tries: `two_models_in_billionths`, `x_learner_in_billionths` and `likely_to_respond_in_billionths` |
| `voucher_run` | the last run of the job | the day, how many customers it scored and in how many quarters, the settings of the models, and three codes: two say whether anything has changed, and one stands for all the scores |

`voucher_scores` has one row for each customer of the test. Its `data_id` points to
`dim_voucher_customers`, and a check follows that link. A longer check makes sure that
every customer has scores and nobody else has, and that the scores name the quarter that
the customer is in: a wrong quarter would mean that a model had seen the customer it
scored. A score is an order of the customers of a quarter and never a chance. The table is
about single customers of that shop, so nothing public reads it.

## What the pictures do not show

- **The result tables have no links.** A table in `reporting` holds totals. No row of it is a
  customer, a product or a purchase, so none of its columns points to another table.
  [result_tables.md](result_tables.md) lists these tables.
- **Thirty-five steps of SQL that are not stored.** The tables of the markdown check share three
  steps, in `dbt/models/intermediate`. The tables of stage 2 share the list of the weeks that
  are predicted. Two tables of step 2.2 share the lines of customers that are cut into
  parts, and the tables of step 2.3 share the same lines for the live weeks. The tables of
  step 4.1 share five: the weeks of the lists, the buyers of each week, what each buyer
  bought before, the list "Buy again" of each buyer, and what each list found for each
  buyer. The tables of step 4.2 share five more: the weeks of the ranked lists, the ranked
  lists with one row for each place, the products of a ranked list that were bought, where
  the product at each place comes from, and what each of the three lists found for each
  buyer. The tables of step 4.3 share eleven: nine do for the live weeks what the steps
  of 4.1 and 4.2 do for their weeks, one finds the hits a second time by the day of each
  purchase, and one draws the example customers. The tables of step 3.3 share two: the
  regular price of every product as it was known on the first day of each live week, and
  every scored customer of a live week with their score, their answer and what happened in
  the week. The tables of step 5.1 share five: the week of the final list, the customers of
  the list, what each of them bought in the 52 weeks before, the products of the lists
  with one row for each place, and the regular price of every product as it was known on
  the first day of that week. Three tables of step 3.2 share one: every customer of the
  voucher test with their place and their tenth in each of the three orders. dbt pastes
  them into each table that uses them. They are not tables in BigQuery, so the second
  picture has no box for them.
- **The two tables of the tests.** Step 5.2 put the verdicts of the tests of the project,
  ten by then and twelve today,
  into two small tables of `reporting`, `project_tests` and `project_tests_voucher`. dbt loads
  them from two files of the repository and builds them from no other table. So no arrow leads
  to them, and nothing is built from them.
  [result_tables.md](result_tables.md#the-table-of-the-tests) describes them.
- **The raw tables are linked in the same way**, by the ids of the files. There a purchase
  names its customer by a code of 64 characters and its product by an id of ten digits. The
  clean tables use numbers in their place, which are smaller and quicker to compare.
- **BigQuery does not guard the links.** It would store a purchase whose customer does not
  exist ([Google's page on keys](https://docs.cloud.google.com/bigquery/docs/primary-foreign-keys),
  read on 25 Dec 2026). So dbt looks for such rows at every build, with the checks that the
  table of the four links names.
- **The sample.** The checks that GitHub runs on every change build the same tables from about
  one customer in ten, in datasets of their own: `sample_staging`, `sample_marts`, `sample_ml`
  and `sample_reporting`. They are linked exactly as shown here. The voucher test has no
  tenth of its own: it is small, so those checks build everything that belongs to it from
  all of it, into the datasets of the sample, and the job of step 3.2 runs there on the
  whole test as well. Nobody looks at those tables.
