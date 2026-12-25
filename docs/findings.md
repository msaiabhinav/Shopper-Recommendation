# What the purchases say: ten business questions

<!-- This page is written by src/retail/reports/findings.py from the saved result
     tables. Change that file and run it again. Do not change this page by hand. -->

Ten questions that a marketing team would ask before anyone builds a model, answered with SQL on the
full data: 31,788,324 purchases by 1,362,281 customers in two years. Each answer is a small table of
totals that BigQuery worked out. Every result on this page is read from those tables by code, and
none is typed by hand.

This is a personal project on the data that H&M published for a competition on Kaggle. H&M has no
part in it.

## The answers in short

| No. | Question | Answer in short |
| --- | --- | --- |
| 1 | [How do sales move from week to week through the year?](#1-how-do-sales-move-from-week-to-week-through-the-year) | Unevenly, and alike in both years: the highest weeks are in the second half of June (up to 210, with 100 for an average week), then comes the week with Black Friday, and the week after it is the lowest of the year. |
| 2 | [Did the second year sell more than the first?](#2-did-the-second-year-sell-more-than-the-first) | No. Year 2 sold 11.2% fewer pieces and took 9.0% less spend. Almost as many customers bought (−1.0%), but they came less often. |
| 3 | [How do the two sales channels share the sales?](#3-how-do-the-two-sales-channels-share-the-sales) | Channel 2 is the larger one: 68.5% of the pieces and 74.0% of the spend in ordinary weeks. For 5 weeks in spring 2020 nothing at all was sold through channel 1. |
| 4 | [How many customers come back after a purchase, and how soon?](#4-how-many-customers-come-back-after-a-purchase-and-how-soon) | Most come back soon. Of the customers who bought in a week of year 1, 46.1% bought again within 4 weeks, 73.5% within 13 weeks and 89.4% within a year. |
| 5 | [How much of the sales comes from the best customers?](#5-how-much-of-the-sales-comes-from-the-best-customers) | About half. The best tenth of the customers brings 51.1% of the spend, the best fifth 69.6%, and the lower half only 7.8%. |
| 6 | [How many of the first year's customers were kept in the second year?](#6-how-many-of-the-first-years-customers-were-kept-in-the-second-year) | 63.7% of year 1's customers bought again in year 2, and they brought 84.3% of year 2's spend. The fall in spend comes from these kept customers buying less. |
| 7 | [Which age groups buy the most?](#7-which-age-groups-buy-the-most) | Customers from 25 to 29: 22.8% of the spend from 17.7% of the customers. The largest group by number, 20 to 24, brings 17.2%. |
| 8 | [How much does a customer buy on one shopping day?](#8-how-much-does-a-customer-buy-on-one-shopping-day) | 3.5 pieces on average, but most shopping days are small: 29.6% hold a single piece. Days with six or more pieces are 16.8% of the days and hold 46.0% of the pieces. |
| 9 | [Which parts of the range sell the most?](#9-which-parts-of-the-range-sell-the-most) | Ladieswear: 66.4% of the spend from 37.7% of the products. Baby/Children is the opposite, with 32.9% of the products and 2.7% of the spend. |
| 10 | [How quickly does the range change?](#10-how-quickly-does-the-range-change) | Fast. In year 2, 17.0% of the pieces sold came from products that had been on sale for under 4 weeks and 46.5% from products under 13 weeks. 33,233 products were sold for the first time in that year. |

## How to read the numbers

- **Pieces.** One row of the data is one piece that a customer bought. "Pieces" counts these rows.
- **Spend.** The prices of the pieces, added up. H&M scaled the prices and names no currency, so
  spend is not money. The page gives it as a share, as an index, or in the data's own price units.
- **Index.** A number that compares with an average, which is 100. An index of 120 is 20% above the
  average.
- **Week.** From Wednesday to Tuesday, named by its first day. The data holds 104 full weeks. Its
  first week is not full: it ends on 25 Sep 2018, and the weekly charts leave it out.
- **Year 1 and year 2.** Year 1 runs from 26 Sep 2018 to 24 Sep 2019, and year 2 from 25 Sep 2019 to
  22 Sep 2020. Each has 52 full weeks. The years are counted back from the last day of the data, so
  they start in late September.
- **Shopping day.** Everything one customer bought on one day. The data has no order number, so this
  is the closest thing to a basket.
- **The whole data.** The two years and the short first week together. Questions 5, 7, 8 and 9 and
  the customer table of question 3 count every purchase of the data. The other answers say which
  weeks they use.
- **Sales channel 1 and 2.** The data has two channels and does not say which is the shop and which
  is online.
- **Spring 2020.** For 5 weeks, from 25 Mar 2020 to 28 Apr 2020, nothing was sold through channel 1.
  Results that rest on these weeks say so.
- **Small groups.** No table shows a count of 1 to 9 customers. For that reason the split by channel
  is left empty for one week, the week from 29 Apr 2020.
- **Purchases only.** The data holds no browsing, no discounts, no returns and no stock. So the page
  can say what was sold and when. It cannot say why.

## 1. How do sales move from week to week through the year?

**Sales are far from even, and the same times of the year stand out in both years.** The highest
week of each year is in the second half of June. The week with Black Friday in late November is
among the three highest of its year, and each year opens with a strong week in late September. Right
after the week with Black Friday comes the lowest week of the year, both times.

![Line chart of the pieces sold in each of the 104 full weeks, as an index with 100 for an average week. The line peaks at 210 in the week from 19 Jun 2019 and is lowest at 58 in the week from 4 Dec 2019.](../reports/business_questions/charts/sales_by_week.png)

| Time of the year | Week from | Pieces, index | Price of a piece, index |
| --- | --- | ---: | ---: |
| Highest week of the year, in June | 19 Jun 2019 | 210 | 87 |
|  | 17 Jun 2020 | 181 | 83 |
| Week with Black Friday | 21 Nov 2018 | 154 | 100 |
|  | 27 Nov 2019 | 171 | 103 |
| Week after it, the lowest of the year | 28 Nov 2018 | 70 | 115 |
|  | 4 Dec 2019 | 58 | 120 |
| First week of the year, in late September | 26 Sep 2018 | 138 | 108 |
|  | 25 Sep 2019 | 140 | 118 |

The index compares a week with the average full week of the two years, which is 100. The highest
week of all, from 19 Jun 2019, sold 2.1 times as many pieces as an average week, and 3.6 times as
many as the lowest, from 4 Dec 2019. 77 of the 104 full weeks lie between 75 and 125.

**The peaks are not alike.** The last column is the average price of a piece in that week, again
with 100 for the average of the two years. In the highest June week a piece cost 13% less than on
average in year 1 and 17% less in year 2. In the weeks with Black Friday it cost about the average,
and in the first week of each year it cost more. The data holds no discounts, so it cannot say
whether the June weeks were a sale. The [markdown check](markdown_check.md) reads what it can from
the prices themselves.

**About Black Friday.** It is the day after the fourth Thursday of November: 23 Nov 2018 and 29
Nov 2019. Many shops hold a sale on it. The data does not say that this is the reason for the peak.
But the timing fits in both years, and the peak moves with the day: it comes one week later in year
2 than in year 1.

**What it means for the project.** The week of the year changes sales far more than the year does:
the highest week sold 3.6 times the lowest, and year 2 sold 11.2% less than year 1. So every later
result has to say which weeks it rests on, and a model has to be judged on several weeks. Judged on
one week only, it could look good or bad just because of the week.

The numbers: [kpi_weekly.csv](../reports/business_questions/kpi_weekly.csv). The SQL:
[kpi_weekly.sql](../dbt/models/reporting/kpi_weekly.sql).

## 2. Did the second year sell more than the first?

**No. Year 2 sold 11.2% fewer pieces than year 1 and took 9.0% less spend.** Almost as many
customers bought (−1.0%), but they came less often and took less each time. Shopping days fell by
6.4%, and a shopping day held 3.40 pieces where it had held 3.59.

![Line chart with one line for each year of the data, week by week from late September. In most weeks the line of year 2 runs below the line of year 1.](../reports/business_questions/charts/year_2_next_to_year_1.png)

The table shows the change from year 1 to year 2. A year has 52 weeks and a quarter has 13, counted
back from the last day of the data. "Customers" are the customers who bought in that period.

| Period | Starts in year 1 | Starts in year 2 | Customers | Shopping days | Pieces | Spend |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| Quarter 1 | 26 Sep 2018 | 25 Sep 2019 | −3.7% | −3.4% | −7.4% | −2.8% |
| Quarter 2 | 26 Dec 2018 | 25 Dec 2019 | −5.5% | −10.4% | −16.0% | −14.5% |
| Quarter 3 | 27 Mar 2019 | 25 Mar 2020 | −3.0% | −13.4% | −12.9% | −14.9% |
| Quarter 4 | 26 Jun 2019 | 24 Jun 2020 | +2.2% | +1.6% | −8.8% | −3.3% |
| Whole year | 26 Sep 2018 | 25 Sep 2019 | −1.0% | −6.4% | −11.2% | −9.0% |

- **Every quarter sold fewer pieces** than the same quarter a year before.
- **The fall did not start in spring 2020.** The first quarter of year 2, from 25 Sep 2019 to 24 Dec
  2019, already sold 7.4% fewer pieces. The second quarter sold 16.0% fewer. Its last two weeks are
  among the five lowest of the two years. Without them it still sold 13.5% fewer.
- **Spend fell less than pieces**, because the average price of a piece was 2.5% higher in year 2.
- **A customer who bought came less often**: on 4.39 shopping days in year 2, against 4.64 in
  year 1.
- **The last quarter is different.** From 24 Jun 2020 on, more customers bought than a year before
  (+2.2%), on more shopping days (+1.6%). They still bought 8.8% fewer pieces.

Why year 2 sold less, the data does not say. It holds purchases only: nothing about prices before a
markdown, about stock, or about how many shops were open.

**What it means for the project.** The number of buying customers hardly changed. What fell is how
often a customer bought and how much they took each time. Those two are what the question "who is
likely to buy more" is about.

The numbers: [sales_year_on_year.csv](../reports/business_questions/sales_year_on_year.csv) and
[kpi_weekly.csv](../reports/business_questions/kpi_weekly.csv). The SQL:
[sales_year_on_year.sql](../dbt/models/reporting/sales_year_on_year.sql) and
[kpi_weekly.sql](../dbt/models/reporting/kpi_weekly.sql).

## 3. How do the two sales channels share the sales?

**Channel 2 is the larger one.** Over the 97 ordinary weeks of the data together, it sold 68.5% of
the pieces and took 74.0% of the spend. The other 7 weeks, in spring 2020, are described below. The
data does not say which channel is the shop and which is online, so this page calls them 1 and 2.

![Line chart of the share of each week's pieces that was sold through channel 2. It moves between 51% and 81% in ordinary weeks and stands at 100% for 5 weeks in spring 2020.](../reports/business_questions/charts/channel_share_by_week.png)

**In spring 2020, 7 weeks in a row are not like the others.** In the week from 18 Mar 2020, channel
2 sold 97.1% of the pieces. In the 5 weeks from 25 Mar 2020 to 28 Apr 2020, nothing at all was sold
through channel 1. For the week from 29 Apr 2020 no split is shown, because one channel had fewer
than 10 customers in it. In the other 97 full weeks, channel 2's share of the pieces lay between
50.7% and 80.7%.

- **A piece costs more in channel 2.** Its share of the spend is above its share of the pieces in
  every one of the 97 ordinary weeks.
- **A shopping day in channel 2 is larger.** It holds 4.09 pieces on average, and one in channel 1
  holds 2.55. On 1.0% of the shopping days the customer bought through both channels. Question 8 has
  the table.
- **Channel 1 is strongest right before Christmas.** In both years channel 2's share is lowest in
  the week that holds 24 December: 53.7% and 50.7%.
- **After the unusual weeks, the fall is in channel 2 alone.** In the 20 weeks from 6 May 2020 to
  the end of the data, channel 1 sold about as many pieces as in the same weeks a year before
  (+0.2%), and channel 2 sold 13.0% fewer. In the 25 weeks before the unusual ones, both had sold
  fewer: channel 1 by 12.3% and channel 2 by 10.0%.

**Customers by the channels they used.** 35.5% of the customers bought through both channels at some
time in the data. They stand for 68.4% of the pieces and 67.7% of the spend.

| Customers who used | Customers | Share of customers | Share of pieces | Share of spend | Shopping days each |
| --- | ---: | ---: | ---: | ---: | ---: |
| Only channel 1 | 253,863 | 18.6% | 7.0% | 5.8% | 3.2 |
| Only channel 2 | 625,163 | 45.9% | 24.6% | 26.5% | 3.1 |
| Both channels | 483,255 | 35.5% | 68.4% | 67.7% | 13.0 |

This is no proof that using both channels makes a customer buy more. A customer with 13 shopping
days simply had more chances to use both than a customer with 3.

**Which channel is the shop?** No source that could be opened says it ([data
card](data_card.md#things-to-know-before-using-it), point 3). The stop of channel 1 in spring 2020
and its strong week before Christmas fit channel 1 being the shops. That is a reading of the numbers
and not a fact, so the names stay 1 and 2.

**What it means for the project.** The channel says a lot about how a customer buys, so it belongs
among the inputs of the models. And the mix of the channels shifted in the last months of the data.
Those are the weeks on which the models will be judged, so each result has to be read with that in
mind.

The numbers: [kpi_weekly.csv](../reports/business_questions/kpi_weekly.csv),
[customers_by_channel_use.csv](../reports/business_questions/customers_by_channel_use.csv) and
[baskets_by_channel.csv](../reports/business_questions/baskets_by_channel.csv). The SQL:
[kpi_weekly.sql](../dbt/models/reporting/kpi_weekly.sql),
[customers_by_channel_use.sql](../dbt/models/reporting/customers_by_channel_use.sql) and
[baskets_by_channel.sql](../dbt/models/reporting/baskets_by_channel.sql).

## 4. How many customers come back after a purchase, and how soon?

**Most purchases are followed by another one soon.** Of the customers who bought in a week of year
1, 19.1% bought again in the very next week, 46.1% within 4 weeks, 73.5% within 13 weeks and 89.4%
within a year.

![Line chart of the share of a week's customers who bought again, by the number of weeks after the purchase. It rises from 19% after 1 week to 89% after 52 weeks.](../reports/business_questions/charts/customers_coming_back.png)

| Bought again within | Share of the customers of a week |
| --- | ---: |
| 1 week | 19.1% |
| 2 weeks | 30.6% |
| 4 weeks | 46.1% |
| 8 weeks | 63.0% |
| 13 weeks | 73.5% |
| 26 weeks | 83.8% |
| 52 weeks | 89.4% |

**How it is counted.**

- A customer counts once for every week of year 1 in which they bought. That gives 4,126,976
  customer-weeks.
- "Bought again" means a purchase in a later week. A second visit in the same week does not count.
- Only weeks of year 1 are used. Each of them has a full year of data after it, so every customer
  had the same time to come back.

**Read it with care.** A customer who buys often is counted many times, and a customer who bought
once is counted once. So these are the chances after a purchase, and not the share of customers who
ever return. Counted customer by customer, the picture is less bright: 36.3% of the customers of
year 1 did not buy at all in year 2 (question 6).

**What it means for the project.** A customer who bought lately is likely to buy again soon. So the
model of stage 2 has to be compared with a very simple rule of that kind. It also shows why the
discount question of stage 3 is hard. After most purchases the customer is back within a quarter of
a year. So a coupon for everyone who bought lately would often go to a customer who was coming back
in any case. How often, this data cannot say, because it holds no discounts. That takes a real test.

The numbers: [return_rates.csv](../reports/business_questions/return_rates.csv). The SQL:
[return_rates.sql](../dbt/models/reporting/return_rates.sql).

## 5. How much of the sales comes from the best customers?

**The best tenth of the customers brings half of the spend: 51.1%.** The best fifth brings 69.6%.
The lower half of the customers brings 7.8%.

![Curve of the share of all spend that comes from the best customers. It rises steeply: the best 10% bring 51%, the best 20% bring 70% and the best 50% bring 92%.](../reports/business_questions/charts/spend_by_best_customers.png)

| The best | Share of all spend | Share of all pieces |
| --- | ---: | ---: |
| 1% of the customers | 13.2% | 11.1% |
| 5% of the customers | 35.5% | 31.9% |
| 10% of the customers | 51.1% | 47.4% |
| 20% of the customers | 69.6% | 66.6% |
| 30% of the customers | 80.5% | 78.3% |
| 50% of the customers | 92.2% | 91.0% |

**How it is counted.** The 1,362,281 customers with at least one purchase stand in a line, from the
highest spend over the whole data to the lowest. The line is cut into 100 parts of 13,622 or 13,623
customers.

A customer in the best hundredth bought 259 pieces in that time and spent 8.56 price units. In spend
that is 13 times the average customer, who bought 23 pieces for 0.65 price units. A customer in the
middle of the line bought 9 pieces for 0.25 price units.

**Read it with care.** The whole data counts, so a customer who first bought late had less time to
spend. And a customer here is a customer number. The data does not say whether one number is always
one person.

**What it means for the project.** The best tenth spends about as much as the other nine tenths
together. So for "who is likely to buy more", being right about a small group of customers matters
most.

The numbers:
[spend_by_customer_percentile.csv](../reports/business_questions/spend_by_customer_percentile.csv).
The SQL:
[spend_by_customer_percentile.sql](../dbt/models/reporting/spend_by_customer_percentile.sql).

## 6. How many of the first year's customers were kept in the second year?

**63.7% of the customers of year 1 bought again in year 2.** These kept customers brought 84.3% of
the spend of year 2. 36.3% did not come back, and nearly as many new customers took their place:
354,365 new against 364,151 lost.

| Group | Customers | Share of year 1's spend | Share of year 2's spend | Spend each, year 1 | Spend each, year 2 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Kept: bought in both years | 638,167 | 86.5% | 84.3% | 0.62 | 0.55 |
| Lost: bought in the first year only | 364,151 | 13.5% |  | 0.17 |  |
| New: bought in the second year only | 354,365 |  | 15.7% |  | 0.19 |

"Spend each" is the spend of the group in that year divided by its customers, in the data's price
units. A lost or a new customer spends less than half of what a kept customer spends.

**Where the fall of year 2 comes from.** Question 2 found 9.0% less spend in year 2. The table below
splits that fall. The new customers brought a little more than the lost ones took away. The whole
fall, and more, comes from the kept customers: they spent 11.4% less in year 2 than in year 1.

| From year 1 to year 2 | Spend, in price units |
| --- | ---: |
| Spend of year 1 | 459,126 |
| Lost customers no longer buy | −61,950 |
| New customers buy | +65,786 |
| Kept customers buy less | −45,130 |
| Spend of year 2 | 417,831 |

**Read it with care.**

- "New" means no purchase in year 1 of the data. Such a customer may have bought before the data
  begins.
- "Lost" means no purchase in year 2. Such a customer may come back later.
- 5,598 customers bought only in the first, short week of the data, which ends on 25 Sep 2018. They
  are in none of the three groups.

**What it means for the project.** The new customers made up for the lost ones, in spend and nearly
in number. The fall comes from the kept customers, who spent less. So the customers who still buy,
but less than before, deserve the closest look in the stages that follow.

The numbers: [customers_across_years.csv](../reports/business_questions/customers_across_years.csv)
and [sales_year_on_year.csv](../reports/business_questions/sales_year_on_year.csv). The SQL:
[customers_across_years.sql](../dbt/models/reporting/customers_across_years.sql) and
[sales_year_on_year.sql](../dbt/models/reporting/sales_year_on_year.sql).

## 7. Which age groups buy the most?

**Customers from 25 to 29 bring the most: 22.8% of all spend from 17.7% of the customers.** The
largest group by number is 20 to 24, with 20.8% of the customers. It brings 17.2% of the spend.

![Bar chart of the share of all spend by age group. The longest bar is 25 to 29 with 22.8%.](../reports/business_questions/charts/spend_by_age_group.png)

| Age group | Share of customers | Share of spend | Pieces per buying customer | Price of a piece, index |
| --- | ---: | ---: | ---: | ---: |
| 16 to 19 | 5.2% | 1.8% | 9.8 | 85 |
| 20 to 24 | 20.8% | 17.2% | 20.6 | 94 |
| 25 to 29 | 17.7% | 22.8% | 29.9 | 100 |
| 30 to 39 | 17.1% | 20.4% | 27.6 | 101 |
| 40 to 49 | 14.9% | 15.3% | 24.2 | 99 |
| 50 to 59 | 16.5% | 17.1% | 22.8 | 106 |
| 60 to 69 | 5.3% | 4.1% | 16.7 | 109 |
| 70 and older | 1.4% | 0.8% | 11.6 | 112 |
| Age not known | 1.2% | 0.4% | 8.9 | 97 |

- **Who buys the most pieces.** A customer from 25 to 29 bought 29.9 pieces in the whole data, one
  from 30 to 39 bought 27.6. These are averages over the customers of the group who bought at all.
- **Older customers buy dearer pieces.** The last column is the average price of a piece, with 100
  for the average piece of all purchases. It is lowest for 16 to 19 (85) and highest for 70 and
  older (112).

**Read it with care.** The age is the one in the customer file. The data does not say on which day
it was right. 1.2% of the customers have no age. The table counts all 1,371,980 customers of the
file, and 1,362,281 of them bought something. The project shows age groups only, never single ages.

**What it means for the project.** The age is known for 98.8% of the customers, and the groups
differ clearly in how much they buy and at what price. So the age group is a useful input for the
models.

The numbers: [customers_by_age_group.csv](../reports/business_questions/customers_by_age_group.csv).
The SQL: [customers_by_age_group.sql](../dbt/models/reporting/customers_by_age_group.sql).

## 8. How much does a customer buy on one shopping day?

**3.5 pieces on average, but most shopping days are small.** 29.6% of them hold a single piece, and
52.9% hold one or two. A few large days carry almost half of the sales: days with six or more pieces
are 16.8% of the shopping days and hold 46.0% of the pieces.

![Bar chart of the shopping days by the number of pieces bought. The longest bar is 1 piece with 29.6% of the shopping days.](../reports/business_questions/charts/shopping_days_by_basket_size.png)

| Pieces on the day | Share of shopping days | Share of pieces | Share of spend | Price of a piece, index |
| --- | ---: | ---: | ---: | ---: |
| 1 piece | 29.6% | 8.5% | 10.2% | 120 |
| 2 pieces | 23.4% | 13.3% | 13.8% | 104 |
| 3 pieces | 14.4% | 12.4% | 12.0% | 97 |
| 4 pieces | 9.7% | 11.1% | 10.8% | 97 |
| 5 pieces | 6.1% | 8.7% | 8.4% | 96 |
| 6 to 9 pieces | 11.1% | 22.5% | 22.0% | 98 |
| 10 pieces or more | 5.7% | 23.5% | 22.9% | 97 |

**A piece bought alone costs more.** The last column is the average price of a piece, with 100 for
the average piece of all purchases. On a day with a single piece it is 120. On larger days it lies
between 96 and 104.

**By sales channel.** A shopping day in channel 2 holds more pieces than one in channel 1, and
dearer ones.

| Shopping days in | Shopping days | Share | Pieces per day | Price of a piece, index |
| --- | ---: | ---: | ---: | ---: |
| Only channel 1 | 3,588,472 | 39.5% | 2.55 | 82 |
| Only channel 2 | 5,397,429 | 59.4% | 4.09 | 107 |
| Both channels | 94,278 | 1.0% | 6.08 | 100 |
| All shopping days | 9,080,179 | 100.0% | 3.50 | 100 |

**Read it with care.** A shopping day is everything one customer bought on one day: 9,080,179 in the
whole data. The data has no order number. So two orders of a customer on one day count as one
shopping day.

**What it means for the project.** More than half of the shopping days end with one or two pieces.
So there is room for one more piece that fits, and that is what the recommender of stage 4 is for.
Whether shown products really add to a shopping day could only be proved by a test with real
customers, and this project cannot run one.

The numbers: [baskets_by_size.csv](../reports/business_questions/baskets_by_size.csv),
[baskets_by_channel.csv](../reports/business_questions/baskets_by_channel.csv) and
[baskets_by_channel_and_size.csv](../reports/business_questions/baskets_by_channel_and_size.csv).
The SQL: [baskets_by_size.sql](../dbt/models/reporting/baskets_by_size.sql),
[baskets_by_channel.sql](../dbt/models/reporting/baskets_by_channel.sql) and
[baskets_by_channel_and_size.sql](../dbt/models/reporting/baskets_by_channel_and_size.sql).

## 9. Which parts of the range sell the most?

**Ladieswear brings 66.4% of all spend from 37.7% of the products.** Baby/Children is the opposite:
32.9% of the products and 2.7% of the spend. By kind of product, the three groups of garments bring
79.0% of the spend.

**For whom: the index groups.** The product table sorts every product into one of five index groups.

![Bar chart of the share of all spend by index group. Ladieswear has the longest bar with 66.4%.](../reports/business_questions/charts/spend_by_index_group.png)

| Index group | Share of products | Share of pieces | Share of spend | Pieces per product sold | Price of a piece, index |
| --- | ---: | ---: | ---: | ---: | ---: |
| Ladieswear | 37.7% | 64.2% | 66.4% | 519 | 103 |
| Divided | 14.4% | 22.5% | 21.4% | 474 | 95 |
| Menswear | 11.9% | 5.6% | 5.5% | 142 | 99 |
| Sport | 3.2% | 3.9% | 4.1% | 369 | 103 |
| Baby/Children | 32.9% | 3.8% | 2.7% | 35 | 69 |

A Ladieswear product that sold at all sold 519 pieces on average, and a Baby/Children product 35. A
product here is one product in one colour or pattern. 995 of the 105,542 products were never sold in
the data.

**What kind of thing: the product groups.** The chart and the table show the 8 largest of the 19
groups.

![Bar chart of the share of all spend by product group. The longest bar is Garment Upper body with 38.3%.](../reports/business_questions/charts/spend_by_product_group.png)

| Product group | Share of products | Share of pieces | Share of spend | Price of a piece, index |
| --- | ---: | ---: | ---: | ---: |
| Garment Upper body | 40.5% | 39.5% | 38.3% | 97 |
| Garment Lower body | 18.8% | 22.2% | 26.2% | 118 |
| Garment Full body | 12.6% | 11.2% | 14.5% | 130 |
| Swimwear | 3.0% | 8.1% | 6.5% | 80 |
| Underwear | 5.2% | 8.1% | 6.1% | 76 |
| Shoes | 5.0% | 2.3% | 3.3% | 139 |
| Accessories | 10.6% | 5.0% | 2.8% | 56 |
| Nightwear | 1.8% | 1.1% | 1.0% | 91 |
| The other 11 groups | 2.6% | 2.5% | 1.2% | 48 |

Put together, the largest single part of the range is Ladieswear in the product group "Garment Upper
body": 25.2% of all spend.

**About the names.** They are the names of the product table. Divided is one of H&M's own lines
([the trade paper WWD on one of its
collections](https://wwd.com/fashion-news/fashion-scoops/gallery/hms-divided-loves-music-summer-collection/)).
With 21.4% of the spend it is the second largest index group. "Unknown" is a product group of the
table itself, with 121 products.

**What it means for the project.** 64.2% of all pieces are Ladieswear. So a list of the best-selling
products, the same for every customer, is most likely a list of Ladieswear. That list is the plain
baseline of stage 4. A recommender has to beat it by looking at the customer. A third of the range
is children's wear, and a product there sold 35 pieces on average against 519: few of them can be
expected on such a list.

The numbers: [sales_by_index_group.csv](../reports/business_questions/sales_by_index_group.csv),
[sales_by_product_group.csv](../reports/business_questions/sales_by_product_group.csv) and
[sales_by_index_and_product_group.csv](../reports/business_questions/sales_by_index_and_product_group.csv).
The SQL: [sales_by_index_group.sql](../dbt/models/reporting/sales_by_index_group.sql),
[sales_by_product_group.sql](../dbt/models/reporting/sales_by_product_group.sql) and
[sales_by_index_and_product_group.sql](../dbt/models/reporting/sales_by_index_and_product_group.sql).

## 10. How quickly does the range change?

**Fast.** In year 2, 17.0% of all pieces sold came from products that had been on sale for under 4
weeks, 46.5% from products under 13 weeks, and 81.6% from products under a year. 33,233 products
were sold for the first time in year 2. That is 639 a week on average.

![Line chart with four lines: the share of each week's pieces that came from products first sold under 4, under 13, under 26 and under 52 weeks before. The line for 13 weeks dips in late December and in July and is highest in September.](../reports/business_questions/charts/new_products_by_week.png)

| A product is new for | Share of year 2's pieces | Lowest week | Highest week |
| --- | ---: | ---: | ---: |
| under 4 weeks | 17.0% | 8.9% | 30.8% |
| under 13 weeks | 46.5% | 34.7% | 62.2% |
| under 26 weeks | 67.3% | 60.9% | 73.2% |
| under 52 weeks | 81.6% | 78.5% | 85.6% |

- **How many products sell in a week.** Between 13,982 and 23,281 different products, and 19,663 in
  the middle week.
- **New products sell least in July and in late December.** The six weeks with the lowest share of
  products under 13 weeks start in July or in the second half of December, with 34.7% as the lowest.
  The three highest weeks start in September, up to 62.2% in the last week of the data.
- **Spring 2020 stands out.** In the 5 weeks in which nothing was sold through channel 1, products
  under 13 weeks made 52.1% to 57.5% of the pieces, more than in the year as a whole. Whether that
  is the time of the year or the missing channel cannot be told: the data holds no earlier spring
  that could be measured in the same way.

**Read it with care.** "First sold" means first sold in the data. A product that was on sale before
the data begins, and came back later, counts as new when it comes back. So the true shares can be
lower than these, and never higher. Only the weeks of year 2 are shown, because each of them has at
least a year of data before it.

**What it means for the project.** A recommender that learns only from past purchases knows nothing
about a product on its first day, and 46.5% of the pieces come from products younger than a quarter
of a year. So stage 4 has to check how its recommender deals with new products, and has to say so in
its results.

The numbers: [range_newness_weekly.csv](../reports/business_questions/range_newness_weekly.csv). The
SQL: [range_newness_weekly.sql](../dbt/models/reporting/range_newness_weekly.sql).

## What this page cannot say

- **Why something happened.** The data holds purchases only. A peak can be a sale, a season or a new
  range, and the data does not say which.
- **Money and profit.** Spend is in scaled price units, and the data holds no costs.
- **Which channel is the shop.** See question 3.
- **What a discount changes.** The data holds no discounts. That is why the project answers the
  discount question with a real test from another company, and keeps it apart from these customers.

## How this page is made

- dbt builds one small result table for each answer, in the dataset `reporting`. The SQL is in
  [dbt/models/reporting](../dbt/models/reporting), and each file starts with a note in plain words.
- Checks make sure that every result table adds up to the clean tables it is built from. A second
  test works out every result table once more in plain Python and compares the two.
- The job "Build the tables" builds the tables from the full data. The job "Print the answers" then
  prints them: [this
  run](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/51864362312). Before it
  prints, it makes sure that each table is a small table of totals, with no count of 1 to 9
  customers.
- The printed tables are saved in [reports/business_questions](../reports/business_questions), each
  with a fingerprint, so a number changed by hand is noticed.
- `uv run python -m retail.reports.findings` draws the charts and writes this page from the saved
  tables. A test writes the page once more and compares, so the page and the tables cannot drift
  apart.

[decisions.md](decisions.md) says why the questions are counted the way they are.
