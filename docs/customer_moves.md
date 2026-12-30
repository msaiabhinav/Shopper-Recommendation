# How customers move between the groups over a year

<!-- This page is written by src/retail/reports/moves_page.py from the saved
     result tables. Change that file and run it again. Do not change this page by hand. -->

[The page on the customer groups](customer_groups.md) sorted every customer of the customer file
into a group on one day. A group is a picture of one morning. This page is step 2B.2, the second
step of stage 2B, and it asks how long the picture lasts. It sorts every customer twice, by the same
rules, on two days that lie a year apart: 25 Sep 2019 and 23 Sep 2020. Then it counts how many
customers went from each group to each group.

A marketing team that plans with groups needs to know this. If last year's Frequent customers are
mostly still Frequent, a group is something to build a plan on. If they are scattered over all
groups, a group is a picture of one day and no more.

This is a personal project on the data that H&M published for a competition on Kaggle. H&M has no
part in it.

## In short

- **The order of the groups lasts a year.** Both parts of the check hold. The share of customers who
  are Gone a year later rises from group to group in the order that was set in advance: Frequent
  1.1%, Regular 8.4%, Occasional 39.8%, Slipping away 67.8%. And the share who are Frequent a year
  later falls: Frequent 47.3%, Regular 6.7%, Occasional 0.6%.
- **How many customers stay where they were.** The share of the customers of a group who are in the
  same group a year later: Frequent 47.3%, Regular 49.8%, Occasional 20.6%, Slipping away 10.3%.
- **36.3% of the customers who bought in year 1 are Gone a year later**: 364,151 of 1,002,318
  customers did not buy once in year 2.
- **Where the Frequent customers of 23 Sep 2020 stood a year before:** Frequent 57.0%, Regular
  34.0%, Occasional 2.8%, New or Back 2.1%, Slipping away 1.1%, Gone or No purchase yet 3.0%.
- **What became of the customers who had just arrived.** Of the customers in "New or Back" on 25 Sep
  2019, a year later: Frequent 1.2%, Regular 14.3%, Occasional 16.8%, Back 5.3%, Slipping away
  15.6%, Gone 46.9%.
- **Customers who did not buy in year 1 brought 16.1% of the pieces and 15.7% of the spend of year
  2.**
- **The Frequent customers of 25 Sep 2019 bought in fewer weeks of year 2 than of year 1**: in 12.2
  weeks per customer, after 16.5 in year 1. A part of such a fall is to be expected of any group
  that is picked because its customers bought often: for some of them the year was an unusually busy
  one, and such a year does not repeat itself. So the fall is not by itself a finding about these
  customers.
- **The data holds one pair of years, and the page compares two days of it.** In year 2 nothing was
  sold through sales channel 1 from 25 Mar 2020 to 28 Apr 2020. Year 2 sold 11.2% fewer pieces than
  year 1. So a move to a group that buys less can come from that year and need not be a habit of the
  customers.

## The rules were written first

The two days, the groups of each day, what the page reads out and the check were written down before
any move was counted: on [the decisions page](decisions.md), under "Step 2B.2", and in the code of
[this
commit](https://github.com/msaiabhinav/Shopper-Recommendation/commit/ac1228cbac0fb03d2d61752d7f71b605afa16f34).
After that commit the tables were first built on a tenth of the customers, in [these
checks](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52129348327). Their log
shows counts only, and nobody looked at the tables of that trial. Then the tables were built once
from the full data, in [this
run](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52130591000). No day, rule,
read-out or check was changed because of a result.

The code that writes this page was pushed before any result was printed, in [this
commit](https://github.com/msaiabhinav/Shopper-Recommendation/commit/c5c1314b4a05d518e9365294aac8f3cd9b35a7ca).
The job that prints the tables had not been started by then. The code has a sentence for either
outcome of the check, and tests write the page from made-up tables for each of them. This paragraph
was written in that commit and could appear only afterwards, because a commit cannot name itself.
Whatever else was changed on this page after the result was known is listed on [the decisions
page](decisions.md), under "What happened when the moves were counted".

## The two days

The earlier day is 25 Sep 2019 and the later day is 23 Sep 2020. Both are Wednesdays, the first day
of a week of the project, and they lie 52 weeks apart. Each is a cut-off date: the group of a day is
worked out from purchases before that day and from nothing after. So the group of the earlier day
knows nothing of the year that follows it.

A group looks back 52 weeks from its day. The 52 weeks before the earlier day run from 26 Sep 2018
to 24 Sep 2019: this page calls them year 1. The 52 weeks before the later day run from 25 Sep 2019
to 22 Sep 2020, the last day of the data: they are year 2. The two years share no week, and they are
the two years of [the findings page](findings.md).

No other pair of days fits. The purchases of the data start on 20 Sep 2018, six days before year 1,
and end on 22 Sep 2020. Each of the two days needs a full year of purchases before it, and the two
have to lie a year apart. With weeks that run from Wednesday to Tuesday, that leaves exactly this
pair. The day of [the page on the customer groups](customer_groups.md), 1 Jul 2020, lies 12 weeks
before the later day. So the groups of the later day are counted anew, and they are not the groups
of that page.

"Over a year" is read here as: from one day to the day a year later. The page compares where a
customer stood on the earlier day with where they stand on the later day. It does not follow a
customer from month to month.

## The groups on each of the two days

On both days the rules are those of [the page on the customer groups](customer_groups.md), with the
same four limits. "The last 52 weeks" are the 52 weeks before the day. The first rule that fits
gives the group, in this order: No purchase yet, Gone, Slipping away, New, Back, and then Frequent,
Regular or Occasional by the number of weeks with a purchase.

| Group | Rule |
| --- | --- |
| Frequent | Bought in 12 or more of the last 52 weeks. |
| Regular | Bought in 4 to 11 of the last 52 weeks. |
| Occasional | Bought in 1 to 3 of the last 52 weeks. |
| New | Every purchase of the last 52 weeks was in the last 13 weeks, and there is none before the 52 weeks. |
| Back | Every purchase of the last 52 weeks was in the last 13 weeks, and the customer had bought before the 52 weeks. |
| Slipping away | Bought in the last 52 weeks, but not in the last 26. |
| Gone | Bought before, but not in the last 52 weeks. |
| No purchase yet | No purchase before the day. |

The later day has these eight groups. On the earlier day two pairs of them are one group each. The
rules tell New from Back, and Gone from "No purchase yet", by whether a customer bought before the
52 weeks. Before the 52 weeks of the earlier day the data holds six days. That is too little to say
who had been a customer before, so a group that rests on those days would carry a name that says
more than the data knows. The earlier day has six groups:

- **Frequent, Regular, Occasional and Slipping away**, with the same name and the same rule as on
  the later day.
- **New or Back.** Every purchase of the last 52 weeks was in the last 13 weeks.
- **Gone or No purchase yet.** No purchase in the last 52 weeks.

How big each group is on the two days. For the later day the two groups of a pair are added up in
this table, so that a row sets like against like.

| Group | Customers on 25 Sep 2019 | Share of all customers | Customers on 23 Sep 2020 | Share of all customers |
| --- | ---: | ---: | ---: | ---: |
| Frequent | 70,402 | 5.1% | 58,354 | 4.3% |
| Regular | 296,148 | 21.6% | 289,444 | 21.1% |
| Occasional | 253,629 | 18.5% | 282,880 | 20.6% |
| New or Back | 103,205 | 7.5% | 113,356 | 8.3% |
| Slipping away | 278,934 | 20.3% | 248,498 | 18.1% |
| Gone or No purchase yet | 369,662 | 26.9% | 379,448 | 27.7% |

On each of the two days the groups hold the same 1,371,980 customers: every customer of the customer
file, each of them once.

On the later day the two pairs can be told apart: New 72,726 customers (5.3%), Back 40,630 customers
(3.0%), Gone 369,749 customers (27.0%), No purchase yet 9,699 customers (0.7%).

On the later day more customers are in Occasional, New or Back and Gone or No purchase yet than on
the earlier day and fewer are in Frequent, Regular and Slipping away.

![Two panels of bars with one bar for each of the six groups of the earlier day, on one scale. The left panel shows each group's share of all customers on 25 Sep 2019, the right panel the share on 23 Sep 2020. The table above holds every number.](../reports/customer_moves/charts/groups_on_the_two_days.png)

The numbers: [customer_moves.csv](../reports/customer_moves/customer_moves.csv) and
[customer_moves_by_earlier_group.csv](../reports/customer_moves/customer_moves_by_earlier_group.csv).
The SQL: [customer_moves.sql](../dbt/models/reporting/customer_moves.sql) and
[customer_moves_by_earlier_group.sql](../dbt/models/reporting/customer_moves_by_earlier_group.sql).

## Where the customers of each group went

Each row of this table is one group of the earlier day, and it adds up to 100%: of the customers who
were in that group on 25 Sep 2019, the share who are in each group on 23 Sep 2020.

| Group on 25 Sep 2019 | Customers | Frequent | Regular | Occasional | New | Back | Slipping away | Gone | No purchase yet |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Frequent | 70,402 | 47.3% | 44.0% | 2.8% | 0.0% | 0.4% | 4.5% | 1.1% | 0.0% |
| Regular | 296,148 | 6.7% | 49.8% | 17.6% | 0.0% | 3.1% | 14.4% | 8.4% | 0.0% |
| Occasional | 253,629 | 0.6% | 16.7% | 20.6% | 0.0% | 5.6% | 16.6% | 39.8% | 0.0% |
| New or Back | 103,205 | 1.2% | 14.3% | 16.8% | 0.0% | 5.3% | 15.6% | 46.9% | 0.0% |
| Slipping away | 278,934 | 0.2% | 6.3% | 11.3% | 0.0% | 4.0% | 10.3% | 67.8% | 0.0% |
| Gone or No purchase yet | 369,662 | 0.5% | 9.8% | 34.5% | 19.7% | 0.1% | 31.3% | 1.5% | 2.6% |

The share of the customers of a group who are in the same group a year later: Frequent 47.3%,
Regular 49.8%, Occasional 20.6%, Slipping away 10.3%. The group of the later day that holds the
largest part of the customers of an earlier group: of the Frequent customers it is Frequent (47.3%),
of the Regular customers it is Regular (49.8%), of the Occasional customers it is Gone (39.8%), of
the New or Back customers it is Gone (46.9%), of the Slipping away customers it is Gone (67.8%).

Of the 48 cells of the table, 10 cannot hold anybody. A customer who bought in year 1 has a purchase
from before the 52 weeks of the later day. So a year later they are neither New nor in "No purchase
yet".

![A grid of cells with a row for each of the six groups of 25 Sep 2019 and a column for each of the eight groups of 23 Sep 2020. Each cell holds the share of the row's customers who are in the column's group a year later, and the darker the cell, the larger the share. The table above holds every number.](../reports/customer_moves/charts/where_the_customers_went.png)

The numbers: [customer_moves.csv](../reports/customer_moves/customer_moves.csv). The SQL:
[customer_moves.sql](../dbt/models/reporting/customer_moves.sql).

## The check: does the order of the groups last a year?

The check was set in advance, and it has two parts. The order of the groups lasts a year if both
hold for the groups of the earlier day. One: the share of customers who are Gone a year later rises
from group to group in this order: Frequent, Regular, Occasional and Slipping away. Gone on the
later day means that the customer did not buy once in year 2. Two: the share of customers who are
Frequent a year later falls from group to group in this order: Frequent, Regular and Occasional.
Each share has to be higher, or lower, than the one before it.

Slipping away is left out of the second order: that group is drawn by when a customer last bought
and not by how often, so nothing said in advance whether more of its customers or more of the
Occasional ones would buy often a year later. "New or Back" has no place that was set in advance,
and the check does not ask about "Gone or No purchase yet".

**The order of the groups lasts a year.** Both parts of the check hold. The share of customers who
are Gone a year later rises from group to group in the order that was set in advance: Frequent 1.1%,
Regular 8.4%, Occasional 39.8%, Slipping away 67.8%. And the share who are Frequent a year later
falls: Frequent 47.3%, Regular 6.7%, Occasional 0.6%.

Of the customers who were in "New or Back", 46.9% are Gone a year later and 1.2% are Frequent.

![Two panels of bars with one bar for each of the five groups of 25 Sep 2019 that bought in year 1, on one scale. The left panel shows the share of each group's customers who are Gone a year later, the right panel the share who are Frequent a year later. The groups with a place in an order of the check are dark, the others are light. The table of the part before holds every number.](../reports/customer_moves/charts/gone_and_frequent_a_year_later.png)

The numbers: [customer_moves.csv](../reports/customer_moves/customer_moves.csv). The SQL:
[customer_moves.sql](../dbt/models/reporting/customer_moves.sql).

## Where the customers of each group came from

Each row of this table is one group of the later day, and it adds up to 100%: of the customers who
are in that group on 23 Sep 2020, the share who were in each group on 25 Sep 2019.

| Group on 23 Sep 2020 | Customers | Frequent | Regular | Occasional | New or Back | Slipping away | Gone or No purchase yet |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Frequent | 58,354 | 57.0% | 34.0% | 2.8% | 2.1% | 1.1% | 3.0% |
| Regular | 289,444 | 10.7% | 51.0% | 14.7% | 5.1% | 6.1% | 12.5% |
| Occasional | 282,880 | 0.7% | 18.4% | 18.5% | 6.1% | 11.2% | 45.1% |
| New | 72,726 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 100.0% |
| Back | 40,630 | 0.6% | 22.6% | 35.3% | 13.4% | 27.5% | 0.6% |
| Slipping away | 248,498 | 1.3% | 17.1% | 17.0% | 6.5% | 11.6% | 46.6% |
| Gone | 369,749 | 0.2% | 6.8% | 27.3% | 13.1% | 51.1% | 1.5% |
| No purchase yet | 9,699 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 100.0% |

Where the Frequent customers of 23 Sep 2020 stood a year before: Frequent 57.0%, Regular 34.0%,
Occasional 2.8%, New or Back 2.1%, Slipping away 1.1%, Gone or No purchase yet 3.0%. The share of a
group's customers who had not bought in year 1 is highest in the group "Slipping away" (46.6%) and
lowest in the group "Frequent" (3.0%). New and Back are left out of that comparison, because their
rules decide it. By the rules, every customer who is in "New" and "No purchase yet" on the later day
was in "Gone or No purchase yet" a year before: they had no purchase before year 2. Every Back
customer had bought before year 2, so the Back customers who had not bought in year 1 are those who
bought in the six days before it (0.6% of the group).

![A grid of cells with a row for each of the six groups of 25 Sep 2019 and a column for each of the eight groups of 23 Sep 2020. Each cell holds the share of the column's customers who were in the row's group a year before, so each column adds up to 100%. The darker the cell, the larger the share. The table above holds every number, with rows and columns changed round.](../reports/customer_moves/charts/where_the_customers_came_from.png)

The numbers: [customer_moves.csv](../reports/customer_moves/customer_moves.csv). The SQL:
[customer_moves.sql](../dbt/models/reporting/customer_moves.sql).

## What each group did in the year between

Year 2, from 25 Sep 2019 to 22 Sep 2020, lies between the two days. No group of the earlier day was
drawn from it. So it shows what the customers of each group did next.

| Group on 25 Sep 2019 | Customers | Bought in year 2 | Share of the group | Weeks with a purchase per customer, year 1 | Weeks with a purchase per customer, year 2 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Frequent | 70,402 | 69,652 | 98.9% | 16.51 | 12.18 |
| Regular | 296,148 | 271,153 | 91.6% | 6.48 | 5.03 |
| Occasional | 253,629 | 152,735 | 60.2% | 1.99 | 1.82 |
| New or Back | 103,205 | 54,813 | 53.1% | 1.30 | 1.70 |
| Slipping away | 278,934 | 89,814 | 32.2% | 1.46 | 0.81 |
| Gone or No purchase yet | 369,662 | 354,365 | 95.9% | 0.00 | 1.83 |

Among the groups that bought in year 1, the share of customers who bought at least once in year 2 is
highest in the group "Frequent" (98.9%) and lowest in the group "Slipping away" (32.2%). The
customers of Frequent, Regular, Occasional and Slipping away bought in fewer weeks of year 2 than of
year 1 and the customers of New or Back bought in more.

Read the weeks with care. A group that is picked because its customers bought often in one year will
on average buy less often in the next, even if no customer changes: for some of them the year was an
unusually busy one, and such a year does not repeat itself. So a fall in the weeks of the Frequent
customers is not by itself a finding about them. And the customers of "New or Back" bought only in
the last 13 weeks of year 1, by their rule, and had all 52 weeks of year 2 to buy in: their two
figures do not measure the same length of time.

![Two panels of bars with one bar for each of the six groups of 25 Sep 2019, on one scale. The left panel shows in how many weeks of year 1 a customer of the group bought, the right panel in how many weeks of year 2. The table above holds every number.](../reports/customer_moves/charts/weeks_before_and_after.png)

What each group was worth in the two years. Sales are given as shares, because the prices in the
data are scaled numbers and no currency.

| Group on 25 Sep 2019 | Share of the pieces of year 1 | Share of the pieces of year 2 | Share of the spend of year 1 | Share of the spend of year 2 |
| --- | ---: | ---: | ---: | ---: |
| Frequent | 30.2% | 24.0% | 31.5% | 24.9% |
| Regular | 45.8% | 38.7% | 45.1% | 38.3% |
| Occasional | 12.2% | 11.5% | 12.1% | 11.5% |
| New or Back | 3.2% | 4.1% | 2.9% | 4.0% |
| Slipping away | 8.7% | 5.7% | 8.5% | 5.6% |
| Gone or No purchase yet | 0.0% | 16.1% | 0.0% | 15.7% |

The Frequent customers of the earlier day stood for 31.5% of all that was spent in year 1 and for
24.9% of all that was spent in year 2. Customers who did not buy in year 1 brought 16.1% of the
pieces and 15.7% of the spend of year 2. "Gone or No purchase yet" bought nothing in year 1: that is
its rule, so its shares of year 1 are zero. Year 2 sold 11.2% fewer pieces than year 1.

![Two panels of bars with one bar for each of the six groups of 25 Sep 2019, on one scale. The left panel shows each group's share of all that was spent in year 1, the right panel its share of all that was spent in year 2. The table above holds every number.](../reports/customer_moves/charts/spend_before_and_after.png)

The numbers:
[customer_moves_by_earlier_group.csv](../reports/customer_moves/customer_moves_by_earlier_group.csv).
The SQL:
[customer_moves_by_earlier_group.sql](../dbt/models/reporting/customer_moves_by_earlier_group.sql).

## How to read the group "Gone or No purchase yet"

On the earlier day this group holds every customer of the customer file who did not buy in year 1:
369,662 customers, 26.9% of the file. The file is one list for the whole time of the data, and it
lists nobody who never became a customer. So the group is made up of three kinds of customers, and
their group on the later day tells them apart:

- 354,365 customers (95.9%) are in a group that bought in year 2. Their first purchase of these two
  years was in year 2.
- 5,598 customers (1.5%) are Gone a year later. They bought only in the six days before year 1, from
  20 Sep 2018 to 25 Sep 2018.
- 9,699 customers (2.6%) are in "No purchase yet" a year later. They are in the file without any
  purchase in the data.

So the shares of this group say how the customer file is made up. They are no finding about what
people do who have not bought yet: the file knows only those of them who went on to buy. This page
reads the group from the other side instead: which part of each group of the later day had not
bought in the year before, and how much of the sales of year 2 came from such customers.

## What this page cannot say

- **What a customer did between the two days.** Only two days are compared. A customer who is
  Regular on both days may have stayed away for months in between.
- **Whether another pair of years would look the same.** The data holds one pair, and it cannot be
  told what a usual year looks like. In year 2 nothing was sold through sales channel 1 from 25 Mar
  2020 to 28 Apr 2020. Year 2 sold 11.2% fewer pieces than year 1. So a move to a group that buys
  less can come from that year and need not be a habit of the customers. The limit of Slipping away
  on the later day falls on the first day of such weeks: a customer is Slipping away there if they
  bought in year 2 and not since 25 Mar 2020.
- **How much of a fall is chance.** A group that is picked because its customers bought often will
  on average buy less often in the year after, even if no customer changes. The page sets the weeks
  before next to the weeks after, and it does not say how much of the difference is that.
- **Whether a customer of "New or Back" was new.** On the earlier day the data holds six days from
  before the 52 weeks, so new customers and returning ones cannot be told apart there.
- **What somebody who has not bought yet will do.** The customer file lists nobody who never became
  a customer. So the shares of "Gone or No purchase yet" say how the file is made up.
- **Why a customer moved.** The data holds purchases and nothing else. A customer who went to buy
  somewhere else looks the same as one who stopped buying clothes.
- **What to do about a move.** That the customers of a group slip away says nothing about what a
  message or an offer would change. Who buys because of an offer is the question of stage 3.
- **Which differences are more than chance.** The page gives no margin of error. The share of a
  small group moves more by chance than the share of a large one.
- **Which sales channel is which.** The data numbers the two sales channels and does not name them.

## What the owner of the project can change

- **The two days.** 25 Sep 2019 and 23 Sep 2020. The day of the page on the customer groups, 1 Jul
  2020, could be the later day, at the price of an earlier day with fewer weeks of purchases behind
  it.
- **What "over a year" means.** The page compares two days a year apart. It could follow the
  customers from quarter to quarter instead.
- **Whether the two pairs are one group each on the earlier day.** New and Back, and Gone and "No
  purchase yet".
- **What the page reads out.** Four read-outs: the size of each group on the two days, where the
  customers of each group went, where they came from, and what each group did in the year between.
- **The four limits and the names of the groups.** They are those of the page on the customer groups
  and change with them: Frequent from 12 weeks with a purchase among the last 52, Regular from 4,
  Slipping away after 26 weeks without a purchase, and New or Back within 13 weeks.
- Each change is a new build with new figures. It is written down on [the decisions
  page](decisions.md) before its result is looked at.

## What comes next

Step 2B.3 is taken up only if the owner of the project asks for it: groups found by a model, set
against the groups of these two pages. Without it, stage 2B ends here. Stage 3, the question of who
really needs a discount, waits behind stage 2B.

## How this page is made

- dbt sorts the customers. `dim_customer_moves` in the dataset `marts` has one row for each customer
  of the customer file: the group on the earlier day, the group on the later day, and what the
  customer bought in each of the two years. The SQL, with every rule, is in
  [dim_customer_moves.sql](../dbt/models/marts/dim_customer_moves.sql). That table is about single
  customers, so nothing public reads it.
- dbt then builds two small result tables in the dataset `reporting`, which hold totals only: the
  customers of every pair of an earlier and a later group, and what each group of the earlier day
  did in the year between. The SQL is in [dbt/models/reporting](../dbt/models/reporting), in the
  files whose names start with `customer_moves`.
- Four checks run at every build. One works both groups of every customer out a second time,
  straight from the purchases and in days where the table counts in weeks. One makes sure that every
  customer is in the table exactly once. One counts every figure of the groups a second time and
  sets the pieces against the weekly sales of step 1.2. One sets the moves against question 6 of
  [the findings page](findings.md), which counted the customers who were kept, lost and new from
  year 1 to year 2 in another way.
- Tests on made-up customers, who buy on days that sit on each side of every limit of each of the
  two days, make sure that the rules do what the words say, and that no group of the earlier day
  changes when every purchase from that day on is removed
  ([tests/test_customer_moves.py](../tests/test_customer_moves.py)).
- The job "Build the tables" runs all of this on the full data. The job "Print the answers" then
  prints the result tables: [this
  run](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52632588940). Only totals
  are printed, and no count of 1 to 9 customers.
- The printed tables are saved in [reports/customer_moves](../reports/customer_moves), each with a
  fingerprint, so a number changed by hand is noticed.
- `uv run python -m retail.reports.moves_page` draws the charts and writes this page from the saved
  tables. A test writes the page once more and compares, so the page and the tables cannot drift
  apart.
