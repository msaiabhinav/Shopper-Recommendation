# Can a markdown be read from the prices?

<!-- This page is written by src/retail/reports/markdown_page.py from the saved
     result tables. Change that file and run it again. Do not change this page by hand. -->

H&M's data has no column that says whether a piece was sold at a reduced price. It holds the price
that was paid, and nothing more about it. A later step of the project wanted to say for each
customer whether they mostly buy marked-down pieces. That only works if a markdown can be told from
a price. This page checks it on the full data: 31,788,324 pieces of 104,547 products.

This is a personal project on the data that H&M published for a competition on Kaggle. H&M has no
part in it.

## The answer in short

**No.** Reduced prices can be seen in the data, but a reduced price is not always a markdown. Two of
the four pass lines hold, and a "yes" needed all of them.

| No. | Pass line | What a "yes" needs | Found | Holds |
| --- | --- | --- | --- | --- |
| 1 | Enough, and not the rule | Between 10% and 50% of all pieces were bought at a reduced price. | 42.8% | Yes |
| 2 | The same in three ways | For at least 90% of all pieces, three ways of finding the regular price give the same answer to "was it reduced?". | 94.2% | Yes |
| 3 | A price for everybody | Of the reduced pieces that were bought on a busy day of their product, at least 80% were bought on a day when most buyers of that product paid a reduced price. | 70.4% | No |
| 4 | Late in the life of a product | Among the products first sold in year 2, the share of reduced pieces in the first 4 weeks on sale is at most half of the share from week 13 on. | 28.5% in the first 4 weeks and 51.1% from week 13 on. Half of the later share is 25.5% | No |

- **Reduced prices are there to see.** 42.8% of all pieces cost 95 percent or less of the regular
  price of their product. Three ways of finding that regular price give the same answer for 94.2% of
  the pieces.
- **But a low price is not always a price for everybody.** On the busy days of a product, 29.6% of
  its reduced pieces were bought on a day when the most common price of that product was not a
  reduced one.
- **And a low price does not wait for the end of a product's life.** In the first 4 weeks of a new
  product, 28.5% of its pieces were already bought at a reduced price.

So the price column mixes at least two things: a price cut for everybody, such as a sale, and a
lower price that only some buyers got on a day. The prices alone cannot keep the two apart, and the
data does not say what the second kind is.

**What follows.** The design builds a "markdown habit" for each customer in step 3.3 only if this
check passes. It did not pass, so that habit is not built as it was designed. The owner of the
project decides at stage 3 whether something narrower takes its place. Until then nothing is built
on these labels. The [last part of this page](#what-follows-for-the-project) says more.

## The rules were written first

What "reduced" means and what a "yes" needs was written down before the price tables existed. [This
commit](https://github.com/msaiabhinav/Shopper-Recommendation/commit/513c84cc963f57056ed8dab085e517a32adf5b0a)
holds the rules, and [this
run](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/51862263852) built the
tables from the full data for the first time, after it. The order matters. Somebody who sees the
numbers first can always find limits that make them look good. No limit was changed after the result
was known. [decisions.md](decisions.md) has every rule with its reason.

## How a reduced price is found

- **Regular price.** The data names none. So the pieces of a product are put in a line, from the
  highest price to the lowest. The regular price is the price that the first 10 percent of the line
  reached: at least a tenth of the pieces were sold at that price or above it. The page calls this
  way "top tenth".
- **Reduced.** A price is compared with the regular price as a whole percentage. A piece is reduced
  if it cost 95 percent of the regular price or less.
- **Two other ways.** The regular price is also found as the highest price the product was ever sold
  at, and as its most common price in its first 4 weeks on sale. Pass line 2 compares the three.
- **Product day.** One product in one sales channel on one day. Its price of the day is its most
  common price on that day. A product day is busy from 10 pieces on, and it is a reduced day if its
  price of the day is itself reduced.
- **Week of a product's life.** Counted from the week of its first sale in the data, which is
  week 0. Only products first sold in year 2 are followed: they were not sold in the year of data
  before, so their first sale is likely to be their start.
- **Year 1 and year 2.** The two years of the data, of 52 full weeks each, as on the [findings
  page](findings.md#how-to-read-the-numbers).

## What the prices look like

### Most pieces belong to products with many prices

| Sold at | Products | Share of the products | Share of all pieces |
| --- | ---: | ---: | ---: |
| 1 price | 8,085 | 7.7% | 0.1% |
| 2 prices | 6,956 | 6.7% | 0.1% |
| 3 prices | 6,057 | 5.8% | 0.2% |
| 4 prices | 5,144 | 4.9% | 0.2% |
| 5 prices | 4,454 | 4.3% | 0.3% |
| 6 to 10 prices | 15,924 | 15.2% | 1.8% |
| 11 to 20 prices | 16,554 | 15.8% | 4.7% |
| More than 20 prices | 41,373 | 39.6% | 92.6% |

8,085 products, 7.7% of those that were ever sold, had one price only. No reduced price can show on
them, but they hold only 0.1% of the pieces. 92.6% of all pieces belong to products that were sold
at more than 20 different prices.

The numbers: [markdown_price_levels.csv](../reports/markdown_check/markdown_price_levels.csv). The
SQL: [markdown_price_levels.sql](../dbt/models/reporting/markdown_price_levels.sql).

### Reduced prices stand at round steps

![Column chart of the pieces that were bought at a reduced price, by the price paid as a whole percentage of the product's regular price, from 0 to 95 percent. Most columns are low. A few stand far above their neighbours, at 50, 60, 80 and 90 percent.](../reports/markdown_check/charts/prices_below_regular.png)

57.0% of all pieces cost about the regular price of their product: between 96 and 104 percent of it.
0.3% cost more. The other 42.8% were reduced, and the chart shows how far. Half of the reduced
pieces cost 71 percent of the regular price or less.

The reduced prices do not spread out evenly. They pile up at round steps: the four percentages with
the most pieces are 80, 90, 60 and 50, which are cuts of 20, 10, 40 and 50 percent. A list price
with round cuts would look like this. The data does not say that the prices came about that way.

How much hangs on the limit of 95 percent? With a limit of 90 percent, 39.7% of the pieces would
count as reduced, in place of 42.8%. The limit stays where it was set before the numbers were known.

The numbers: [markdown_depth.csv](../reports/markdown_check/markdown_depth.csv). The SQL:
[markdown_depth.sql](../dbt/models/reporting/markdown_depth.sql).

## Pass line 1: enough, and not the rule

Between 10% and 50% of all pieces were bought at a reduced price. With fewer, most customers would
have no reduced piece at all, and nothing could be said about their habit. With more, the reduced
price would be the usual price, and "regular" would have lost its meaning.

**Found: 42.8%. The line holds.** The share is higher in sales channel 1 than in channel 2. The data
does not say which of the two is the shop and which is online.

| Sales channel | Share of all pieces | Reduced pieces, as a share of the channel |
| --- | ---: | ---: |
| 1 | 29.6% | 49.1% |
| 2 | 70.4% | 40.1% |

The numbers: [markdown_depth.csv](../reports/markdown_check/markdown_depth.csv) and
[markdown_by_channel.csv](../reports/markdown_check/markdown_by_channel.csv). The SQL:
[markdown_depth.sql](../dbt/models/reporting/markdown_depth.sql) and
[markdown_by_channel.sql](../dbt/models/reporting/markdown_by_channel.sql).

## Pass line 2: the same in three ways

For at least 90% of all pieces, three ways of finding the regular price give the same answer to "was
it reduced?". The data does not say what the regular price of a product was. If the answer changed
with the way it is found, it would say more about the way than about the piece.

**Found: 94.2%. The line holds.** 54.2% of all pieces are not reduced whichever way is used, and
40.0% are reduced whichever way is used.

| Top tenth | Highest price | Early price | Share of all pieces |
| --- | --- | --- | ---: |
| not reduced | not reduced | not reduced | 54.2% |
| reduced | reduced | reduced | 40.0% |
| reduced | reduced | not reduced | 2.7% |
| not reduced | reduced | not reduced | 2.7% |
| not reduced | reduced | reduced | 0.3% |

Where the three differ: for 2.7% of the pieces only the highest price says reduced. For 2.7% the
early price says not reduced, and the other two say reduced. For 0.3% the top tenth says not
reduced, and the other two say reduced. A piece that is reduced against a lower regular price is
always reduced against the highest price as well, so no other combination can occur.

The numbers: [markdown_methods.csv](../reports/markdown_check/markdown_methods.csv). The SQL:
[markdown_methods.sql](../dbt/models/reporting/markdown_methods.sql).

## Pass line 3: a price for everybody

Of the reduced pieces that were bought on a busy day of their product, at least 80% were bought on a
day when most buyers of that product paid a reduced price. A markdown is a price for everybody. A
low price that only one customer gets on a day when the others pay the regular price is something
else, such as a personal offer.

The check reads this from the price of the day: the most common price of the product in one sales
channel on that day. The day counts if that price is itself a reduced one.

**Found: 70.4%. The line needs 80%, so it does not hold.**

| Pieces of the product on the day | Product days | Days with one price only | Pieces at about the price of the day | Reduced pieces bought on a reduced day |
| --- | ---: | ---: | ---: | ---: |
| 1 piece | 4,008,894 | 100.0% | 100.0% | 100.0% |
| 2 to 4 pieces | 3,039,191 | 52.4% | 82.6% | 72.9% |
| 5 to 9 pieces | 1,090,627 | 24.0% | 79.6% | 64.2% |
| 10 to 19 pieces | 458,701 | 10.1% | 79.4% | 64.0% |
| 20 to 49 pieces | 166,323 | 3.9% | 79.7% | 69.7% |
| 50 pieces or more | 25,174 | 1.5% | 79.6% | 85.1% |

- On a day with one piece, that piece is the price of the day. So the first row proves nothing, and
  the pass line reads only the busy days, from 10 pieces on: 650,198 product days with 40.0% of all
  pieces.
- Even on a busy day the buyers of a product seldom all paid the same. On 8.2% of the busy product
  days every piece had one price.
- 79.6% of the pieces of a busy day cost about the price of the day, which means within 96 and 104
  percent of it. One piece in five did not.
- Of the 5,448,823 reduced pieces on busy days, 70.4% were bought on a reduced day. The other
  1,614,075 were bought at a reduced price on a day when the most common price of their product was
  not reduced.
- Only on the busiest days, with 50 pieces or more, is the share above the line: 85.1%.

The numbers: [markdown_same_day.csv](../reports/markdown_check/markdown_same_day.csv). The SQL:
[markdown_same_day.sql](../dbt/models/reporting/markdown_same_day.sql).

## Pass line 4: late in the life of a product

Among the products first sold in year 2, the share of reduced pieces in the first 4 weeks on sale is
at most half of the share from week 13 on. A markdown clears what is left of a product, so it comes
after the product has been on sale for a while. A price that is low from the first day is no
markdown.

**Found: 28.5% in the first 4 weeks and 51.1% from week 13 on. Half of the later share is 25.5%, so
the line does not hold. It misses by 2.9 percentage points.**

![Line chart of the share of pieces bought at a reduced price in each week of a product's life, for products first sold in year 2. The line is flat for the first weeks, rises until about week 13 and then stays near a half for at least another 13 weeks. Two grey bands mark the first 4 weeks and the weeks from week 13 on, each with its share.](../reports/markdown_check/charts/reduced_by_weeks_on_sale.png)

- 33,233 products were first sold in year 2. The chart follows them through the weeks of their life.
- The share does rise with the age of a product: from 27.6% in week 1 to 50.0% in week 13.
- But more than a quarter of the pieces were reduced from the first week on: 28.5% in week 0, the
  week of the first sale. A markdown that clears what is left of a product would not start there.
- From week 43 on, fewer than 1,000 products are left, so the end of the line rests on few pieces.

The numbers:
[markdown_by_weeks_on_sale.csv](../reports/markdown_check/markdown_by_weeks_on_sale.csv). The SQL:
[markdown_by_weeks_on_sale.sql](../dbt/models/reporting/markdown_by_weeks_on_sale.sql).

## When in the year were pieces bought at a reduced price?

This part is not a pass line. It shows what the reduced prices move with, and it answers a question
that the findings page left open.

![Line chart of the share of each week's pieces that were bought at a reduced price, with one line for each year of the data. Both lines move between about 18% and 82%, and each has its highest point in late November.](../reports/markdown_check/charts/reduced_by_week_of_year.png)

- Over year 1, 40.7% of the pieces were bought at a reduced price. Over year 2 it was 45.4%.
- In both years the highest week is the week with Black Friday: 78.6% in the week from 21 Nov 2018
  and 82.3% in the week from 27 Nov 2019.
- The lowest weeks are the week from 27 Mar 2019 with 17.9% and the week from 16 Sep 2020 with
  20.6%.
- The findings page could not say whether the weeks with the most sales, in June, were a sale
  ([question 1](findings.md#1-how-do-sales-move-from-week-to-week-through-the-year)). In the week
  with the most pieces of each year, 46.0% and 62.5% of the pieces were bought at a reduced price.
  That is more than over the whole year in both years.
- Year 2 holds the five weeks of spring 2020 in which nothing was sold through channel 1. The chart
  marks them.

So reduced prices come and go with the time of the year, and they are most common in the weeks of a
sale that the calendar names. That fits the reading that many of them are price cuts for everybody.
It does not change the answer: the two lines that did not hold ask how much else is mixed in.

The numbers: [markdown_weekly.csv](../reports/markdown_check/markdown_weekly.csv). The SQL:
[markdown_weekly.sql](../dbt/models/reporting/markdown_weekly.sql).

## What this check cannot say

- **Why a price was lower.** The data holds no discounts, no offers and no reasons. "Reduced" on
  this page means only this: clearly below the regular price of the product.
- **What the regular price really was.** It is found from the purchases themselves. A product that
  was reduced for the whole time of the data, or that sold fewer than a tenth of its pieces at its
  full price, gets a regular price that is too low.
- **What the lower price for some buyers is.** On many busy days a part of the buyers paid less than
  the most common price of the day. The data does not say who they were or why. It names no shop and
  no country either, so a price that differs from place to place would look just like this.
- **Anything about a customer.** This check is about prices. It does not ask whether a customer
  keeps buying reduced pieces.
- **Money.** The prices are scaled numbers without a currency. So the page compares each price with
  the regular price of its own product, as a percentage.

## What follows for the project

- **Half of step 3.3 is off as designed.** It was to say for each customer whether they mostly buy
  marked-down pieces, "only if step 1.3 passed". Step 1.3 did not pass. The other half of step 3.3,
  a one-page design of the test a retailer should run, is not touched.
- **The owner decides what takes its place, if anything.** One way is to leave the habit out.
  Another is a narrower label that counts only price cuts for everybody, on busy days when the most
  common price was reduced. That would be a new rule. It would be written down before its result is
  looked at, and its page would say that it is a second attempt. On 25 Dec 2026 the owner chose to
  decide this when the project reaches stage 3. Until then no label for reduced prices is used, also
  not by the models of stage 2.
- **The discount question does not rest on this check.** H&M's data cannot show what a discount
  changes, with or without this label. That question is answered with a real random test from
  another company, which is kept apart from these customers.
- **The check itself stays in the project.** A test whose answer was fixed in advance, and that then
  said "no", is a result.

## How this page is made

- dbt builds seven small result tables, in the dataset `reporting`. Their names start with
  `markdown_`, and the SQL is in [dbt/models/reporting](../dbt/models/reporting). The three steps
  that they share are in [dbt/models/intermediate](../dbt/models/intermediate): how the regular
  price is found, and when a price counts as reduced.
- Checks make sure that the seven tables hold every piece and agree with each other. A second test
  works out all seven once more in plain Python, on made-up rows that sit on each side of every
  limit, and compares the two.
- The job "Build the tables" builds the tables from the full data. The job "Print the answers" then
  prints them: [this
  run](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52006284099).
- The printed tables are saved in [reports/markdown_check](../reports/markdown_check), each with a
  fingerprint, so a number changed by hand is noticed.
- [markdown_check.py](../src/retail/reports/markdown_check.py) holds the limits of the four pass
  lines and works out the answer from the tables.
- `uv run python -m retail.reports.markdown_page` draws the charts and writes this page from the
  saved tables. A test writes the page once more and compares, so the page and the tables cannot
  drift apart.
