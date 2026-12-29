# Who the customers are: eight groups by plain rules

<!-- This page is written by src/retail/reports/groups_page.py from the saved
     result tables. Change that file and run it again. Do not change this page by hand. -->

Stage 2 of the project asked who is likely to buy in a coming week, and ended with [the
replay](replay.md). The owner of the project then put one question in front of everything that
follows: who are the customers? This page is step 2B.1, the first step of stage 2B. It sorts every
customer of the customer file into one of eight groups by rules that anyone can read, as the
retailer would have seen them on the morning of 1 Jul 2020. Then it describes each group: how big it
is and what it is worth, what it did next, who is in it, what it buys, and what the model of stage 2
thinks of it.

A score says how likely a customer is to buy in a week. A group says what kind of customer that is,
in words that a marketing team can plan with: the customers who buy all the time, the ones who have
just arrived, the ones who are slipping away.

This is a personal project on the data that H&M published for a competition on Kaggle. H&M has no
part in it.

## In short

- **The groups tell the customers apart.** The share of customers who bought in the 12 weeks from
  the day of the groups falls from group to group in the order that was set in advance: Frequent
  92.9%, Regular 66.7%, Occasional 31.0%, Slipping away 18.7%, Gone 6.5%.
- **Every customer of the customer file is in exactly one group.** Of the 1,371,980 customers of the
  file, as they stood on 1 Jul 2020: Frequent 4.2%, Regular 20.8%, Occasional 17.7%, New 7.5%, Back
  2.9%, Slipping away 18.8%, Gone 22.6%, No purchase yet 5.4%.
- **The Frequent customers are 4.2% of all customers and stand for 27.2% of all that was spent in
  the 52 weeks before the day of the groups.** The Occasional customers are 17.7% of all customers
  and stand for 12.2% of all that was spent in the 52 weeks before the day of the groups.
- **28.0% of the customers of the file did not buy in the 52 weeks before the day of the groups.**
  22.6% are Gone: they bought before those weeks. 5.4% are in the group "No purchase yet". Another
  18.8% are Slipping away: they bought in those weeks, but not in the last 26 of them.
- **New and Back customers were given no place in advance.** Of the New customers, 23.2% bought
  again in the 12 weeks from the day of the groups. Of the Back customers, 33.0% bought again in the
  12 weeks from the day of the groups.
- **For the week from 1 Jul 2020, 55.1% of the customers in the model's top tenth are Frequent
  customers.** In the top tenth of the simple rule "Bought most often" it is 58.9%. The model puts
  more customers of the groups "Regular", "Occasional", "New" and "Back" in its top tenth than the
  rule does.
- **The groups are a picture of one day, drawn from purchases alone.** The data holds no purchase
  before 20 Sep 2018, so a New customer is one without a purchase for at least 18 months, and may
  have bought before that. And the 52 weeks before the day hold weeks in which nothing was sold
  through sales channel 1: 25 Mar 2020 to 28 Apr 2020. A customer who buys through that channel
  could not buy in them.

## The rules were written first

Which groups there are, the rule of each, the four limits, what the profile shows and the check on
the groups were written down before any group was counted: on [the decisions page](decisions.md),
under "Step 2B.1", and in the code of [this
commit](https://github.com/msaiabhinav/Shopper-Recommendation/commit/306b776ce479a5ee0391a65eec3de2ecb15bd411).
After that commit the tables were first built on a tenth of the customers, in [these
checks](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52031254641). Their log
shows counts only, and nobody looked at the tables of that trial. Then the tables were built once
from the full data, in [this
run](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52032611694). No rule,
limit, read-out or check was changed because of a result.

The code that writes this page was pushed before any result was printed, in [this
commit](https://github.com/msaiabhinav/Shopper-Recommendation/commit/2794315ef7fbce25bb8b3c1fc77851eb660a6485).
By then the tables had been built from the full data, and the job that prints them had not been
started. The code has a sentence for either outcome of the check, and tests write the page from
made-up tables for each of them. This paragraph was added afterwards, because a commit cannot name
itself. Whatever else was changed on this page after the result was known is listed on [the
decisions page](decisions.md), under "What happened when the groups were counted".

## The eight groups and their rules

The day of the groups is 1 Jul 2020, a Wednesday and the first day of a week of the project. It is a
cut-off date: a group is worked out from purchases before that day and from nothing after. "The last
52 weeks" are the 52 weeks before it, from 3 Jul 2019 to 30 Jun 2020. The first rule that fits gives
the group, in this order: No purchase yet, Gone, Slipping away, New, Back, and then Frequent,
Regular or Occasional by the number of weeks with a purchase.

| Group | Rule | Customers | Share of all customers |
| --- | --- | ---: | ---: |
| Frequent | Bought in 12 or more of the last 52 weeks. | 58,242 | 4.2% |
| Regular | Bought in 4 to 11 of the last 52 weeks. | 285,527 | 20.8% |
| Occasional | Bought in 1 to 3 of the last 52 weeks. | 243,259 | 17.7% |
| New | Every purchase of the last 52 weeks was in the last 13 weeks, and there is none before the 52 weeks. | 102,892 | 7.5% |
| Back | Every purchase of the last 52 weeks was in the last 13 weeks, and the customer had bought before the 52 weeks. | 40,388 | 2.9% |
| Slipping away | Bought in the last 52 weeks, but not in the last 26. | 257,644 | 18.8% |
| Gone | Bought before, but not in the last 52 weeks. | 310,254 | 22.6% |
| No purchase yet | No purchase before the day of the groups. | 73,774 | 5.4% |

Together the eight groups hold 1,371,980 customers: every customer of the customer file, each of
them once.

The four limits are round numbers of the calendar. 12 weeks out of 52 is about once a month, 4 weeks
is about once a quarter, 26 weeks is half a year and 13 weeks is a quarter. How often a customer
bought decides between Frequent, Regular and Occasional, not how much: what each group bought and
spent is a read-out further down, not a rule.

What a group can mean in this data. The purchases start on 20 Sep 2018. So a New customer did not
buy for at least 18 months before their first purchase, and may have bought before that. A Gone
customer bought between 20 Sep 2018 and 2 Jul 2019 and not since. A customer in "No purchase yet" is
in the customer file without a purchase before the day of the groups. The file is one list for the
whole time of the data, so that group also holds whoever first bought after that day: the part on
what each group did next says what follows from that.

The numbers: [customer_groups.csv](../reports/customer_groups/customer_groups.csv). The SQL:
[customer_groups.sql](../dbt/models/reporting/customer_groups.sql).

## How big each group is and what it is worth

The worth of a group is what its customers bought in the 52 weeks before the day of the groups, from
3 Jul 2019 to 30 Jun 2020. Sales are given as shares, because the prices in the data are scaled
numbers and no currency.

| Group | Customers | Share of all customers | Share of all pieces | Share of all that was spent |
| --- | ---: | ---: | ---: | ---: |
| Frequent | 58,242 | 4.2% | 26.3% | 27.2% |
| Regular | 285,527 | 20.8% | 46.7% | 46.1% |
| Occasional | 243,259 | 17.7% | 12.3% | 12.2% |
| New | 102,892 | 7.5% | 3.5% | 3.4% |
| Back | 40,388 | 2.9% | 1.6% | 1.5% |
| Slipping away | 257,644 | 18.8% | 9.7% | 9.7% |
| Gone | 310,254 | 22.6% | 0.0% | 0.0% |
| No purchase yet | 73,774 | 5.4% | 0.0% | 0.0% |

The Frequent customers are 4.2% of all customers and stand for 27.2% of all that was spent in the 52
weeks before the day of the groups. The Occasional customers are 17.7% of all customers and stand
for 12.2% of all that was spent in the 52 weeks before the day of the groups. Gone and No purchase
yet bought nothing in those weeks: that is their rule, so their shares of the pieces and of the
spend are zero.

![Two panels of bars with one bar for each of the eight customer groups, on one scale. The left panel shows each group's share of all customers on 1 Jul 2020, the right panel its share of all that was spent in the 52 weeks before. The table above holds every number.](../reports/customer_groups/charts/customers_and_spend_by_group.png)

How the customers of each group bought in those 52 weeks. The price of a piece is an index: 100 is
the average price of all pieces sold in the 52 weeks. The fashion news is the newsletter of the
customer file: a customer counts if they get it regularly or monthly.

| Group | Weeks with a purchase, per customer | Pieces per customer | Price of a piece (all pieces = 100) | Pieces through sales channel 2 | Customers who get the fashion news |
| --- | ---: | ---: | ---: | ---: | ---: |
| Frequent | 16.36 | 68.57 | 103 | 75.6% | 53.9% |
| Regular | 6.39 | 24.87 | 99 | 69.7% | 43.3% |
| Occasional | 2.03 | 7.67 | 99 | 75.3% | 33.2% |
| New | 1.31 | 5.17 | 96 | 84.5% | 26.8% |
| Back | 1.37 | 5.96 | 98 | 83.0% | 38.1% |
| Slipping away | 1.61 | 5.70 | 100 | 68.5% | 32.5% |
| Gone | 0.00 | 0.00 |  |  | 29.4% |
| No purchase yet | 0.00 | 0.00 |  |  | 33.6% |

The average price of a piece is highest in the group "Frequent" (index 103) and lowest in the group
"New" (index 96). The share of pieces that came through sales channel 2 is highest in the group
"New" (84.5%) and lowest in the group "Slipping away" (68.5%). The share of customers who get the
fashion news is highest in the group "Frequent" (53.9%) and lowest in the group "New" (26.8%).

A blank cell means that there is nothing to count: a group that bought nothing in those weeks has no
average price. The data numbers the two sales channels and does not name them.

The numbers: [customer_groups.csv](../reports/customer_groups/customer_groups.csv). The SQL:
[customer_groups.sql](../dbt/models/reporting/customer_groups.sql).

## What each group did next, and the check

The weeks after the day of the groups are the 12 weeks from 1 Jul 2020 to 22 Sep 2020, the last
weeks of the data. No group was drawn from them. So they can show whether groups that are drawn from
past purchases differ in what the customers do next.

| Group | Customers | Bought in the 12 weeks afterwards | Share of the group | Share of all pieces sold in those weeks |
| --- | ---: | ---: | ---: | ---: |
| Frequent | 58,242 | 54,083 | 92.9% | 23.2% |
| Regular | 285,527 | 190,393 | 66.7% | 40.9% |
| Occasional | 243,259 | 75,406 | 31.0% | 11.7% |
| New | 102,892 | 23,915 | 23.2% | 3.8% |
| Back | 40,388 | 13,340 | 33.0% | 2.1% |
| Slipping away | 257,644 | 48,222 | 18.7% | 7.3% |
| Gone | 310,254 | 20,119 | 6.5% | 2.8% |
| No purchase yet | 73,774 | 64,075 | 86.9% | 8.1% |

The check was set in advance. The groups tell the customers apart if the share of customers who buy
in those weeks falls from group to group in this order: Frequent, Regular, Occasional, Slipping away
and Gone. Each share has to be lower than the one before it. New and Back have no place that was set
in advance, and nobody in "No purchase yet" had bought before.

**The groups tell the customers apart.** The share of customers who bought in the 12 weeks from the
day of the groups falls from group to group in the order that was set in advance: Frequent 92.9%,
Regular 66.7%, Occasional 31.0%, Slipping away 18.7%, Gone 6.5%.

Of the New customers, 23.2% bought again in the 12 weeks from the day of the groups. Of the Back
customers, 33.0% bought again in the 12 weeks from the day of the groups. Of the customers in "No
purchase yet", 86.9% bought in those weeks: their first purchase in the data. The customers of the
group "Regular" bought the largest share of the pieces that were sold in those weeks: 40.9%.

**The share of "No purchase yet" is no finding about customers who have not bought yet.** The
customer file is one list for the whole time of the data: it also holds the customers who first
bought after the day of the groups. So a customer of the file who had not bought before that day
either bought in the 12 weeks afterwards, as 64,075 of the 73,774 customers of that group did, or
has no purchase in the data at all, like the other 9,699. Of all 1,371,980 customers of the file,
99.3% have a purchase somewhere in the data. The share of that group says how the customer file is
made up. It does not say what somebody who has not bought yet will do, and the data does not say
whether the retailer already knew these customers on the day of the groups.

![Bars from left to right, one for each of the eight customer groups: the share of the group's customers who bought at least once from 1 Jul 2020 to 22 Sep 2020. The five groups of the check are dark, the groups without a place set in advance are light. The table above holds every number.](../reports/customer_groups/charts/bought_afterwards_by_group.png)

The numbers: [customer_groups.csv](../reports/customer_groups/customer_groups.csv). The SQL:
[customer_groups.sql](../dbt/models/reporting/customer_groups.sql).

## Who is in each group

The age is the one in the customer file, in the age groups of [question 7 of the
findings](findings.md). Each row is one customer group: the share of its customers in each age
group. A row adds up to 100%.

| Group | 16 to 19 | 20 to 24 | 25 to 29 | 30 to 39 | 40 to 49 | 50 to 59 | 60 to 69 | 70 and older | Age not known |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Frequent | 1.5% | 18.9% | 21.3% | 17.6% | 15.7% | 18.7% | 5.1% | 1.0% | 0.2% |
| Regular | 3.4% | 22.8% | 21.6% | 16.6% | 13.8% | 16.4% | 4.3% | 0.9% | 0.4% |
| Occasional | 6.2% | 22.3% | 18.3% | 16.3% | 13.7% | 16.2% | 4.9% | 1.2% | 0.8% |
| New | 13.8% | 24.5% | 14.3% | 14.3% | 12.7% | 13.3% | 5.0% | 1.3% | 0.8% |
| Back | 4.0% | 22.2% | 18.7% | 16.2% | 15.2% | 16.8% | 4.7% | 1.0% | 1.1% |
| Slipping away | 4.4% | 20.0% | 17.4% | 16.8% | 14.6% | 17.8% | 6.0% | 1.7% | 1.4% |
| Gone | 2.9% | 16.8% | 15.1% | 19.7% | 18.0% | 17.1% | 6.1% | 1.9% | 2.3% |
| No purchase yet | 13.3% | 23.4% | 14.2% | 14.8% | 13.1% | 13.5% | 5.3% | 1.6% | 0.9% |
| All customers | 5.2% | 20.8% | 17.7% | 17.1% | 14.9% | 16.5% | 5.3% | 1.4% | 1.2% |

The last row, "All customers", is the whole customer file: the row to set a group against.

The share of customers under 30 is highest in the group "New" (52.6%) and lowest in the group "Gone"
(34.8%). The share of customers of 50 and older is highest in the group "Slipping away" (25.4%) and
lowest in the group "New" (19.7%).

![A grid with a row for each of the eight customer groups and a column for each of the nine age groups, from 16 to 19 to Age not known. Each cell holds the share of the group's customers in that age group, and the darker the cell, the larger the share. The table above holds every number.](../reports/customer_groups/charts/age_groups_by_group.png)

The numbers:
[customer_groups_by_age_group.csv](../reports/customer_groups/customer_groups_by_age_group.csv). The
SQL: [customer_groups_by_age_group.sql](../dbt/models/reporting/customer_groups_by_age_group.sql).

## What each group buys

An index group is the widest sorting of the products in the data. The table shows how the pieces
that a group bought in the 52 weeks before the day of the groups are spread over the index groups.
Each row adds up to 100%. Gone and No purchase yet bought nothing in those weeks, so they have no
row.

| Group | Ladieswear | Divided | Menswear | Sport | Baby/Children |
| --- | ---: | ---: | ---: | ---: | ---: |
| Frequent | 66.6% | 21.6% | 5.5% | 3.6% | 2.7% |
| Regular | 64.9% | 22.8% | 5.9% | 4.0% | 2.4% |
| Occasional | 64.9% | 23.6% | 4.9% | 4.7% | 1.9% |
| New | 68.1% | 23.1% | 4.4% | 2.9% | 1.5% |
| Back | 71.3% | 20.2% | 4.3% | 3.2% | 1.0% |
| Slipping away | 64.0% | 24.3% | 5.7% | 3.9% | 2.2% |
| All of these groups | 65.5% | 22.7% | 5.6% | 3.9% | 2.4% |

- **Ladieswear.** Its share of a group's pieces is highest in the group "Back" (71.3%) and lowest in
  the group "Slipping away" (64.0%).
- **Divided.** Its share of a group's pieces is highest in the group "Slipping away" (24.3%) and
  lowest in the group "Back" (20.2%).
- **Menswear.** Its share of a group's pieces is highest in the group "Regular" (5.9%) and lowest in
  the group "Back" (4.3%).
- **Sport.** Its share of a group's pieces is highest in the group "Occasional" (4.7%) and lowest in
  the group "New" (2.9%).
- **Baby/Children.** Its share of a group's pieces is highest in the group "Frequent" (2.7%) and
  lowest in the group "Back" (1.0%).

![A grid with a row for each of the six customer groups that bought in the 52 weeks before 1 Jul 2020 and a column for each of the five index groups: Ladieswear, Divided, Menswear, Sport and Baby/Children. Each cell holds the share of the group's pieces that belong to the index group, and the darker the cell, the larger the share. The table above holds every number.](../reports/customer_groups/charts/index_groups_by_group.png)

The second table counts customers, not pieces: the share of a group's customers who bought at least
one piece of the index group in those weeks. A customer can buy from several index groups, so a row
adds up to more than 100%.

| Group | Ladieswear | Divided | Menswear | Sport | Baby/Children |
| --- | ---: | ---: | ---: | ---: | ---: |
| Frequent | 100.0% | 97.2% | 55.0% | 52.4% | 30.5% |
| Regular | 99.5% | 85.6% | 34.0% | 31.8% | 16.9% |
| Occasional | 88.8% | 56.6% | 13.4% | 14.4% | 6.2% |
| New | 83.6% | 45.2% | 8.3% | 7.1% | 3.2% |
| Back | 87.2% | 44.6% | 8.5% | 8.8% | 3.0% |
| Slipping away | 82.9% | 46.6% | 11.5% | 9.0% | 5.1% |

The numbers:
[customer_groups_by_index_group.csv](../reports/customer_groups/customer_groups_by_index_group.csv).
The SQL:
[customer_groups_by_index_group.sql](../dbt/models/reporting/customer_groups_by_index_group.sql).

## What the model thinks of each group

[Step 2.3](replay.md) gave every customer who had bought in the 52 weeks before a week a score for
that week: how likely they are to buy in it. This part looks at one week, the one that starts on the
day of the groups, from 1 Jul 2020 to 7 Jul 2020. 987,952 customers have a score for it, and the top
tenth of a line of them holds 98,800. The customers of Gone and No purchase yet did not buy in those
52 weeks, so they have no score. The simple rule is the one that the model had to beat in the
replay: "Bought most often", the customers with the most weeks with a purchase first.

| Group | Customers with a score | In the model's top tenth | Share of the group | Share of the model's top tenth | In the rule's top tenth | Share of the rule's top tenth |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Frequent | 58,242 | 54,465 | 93.5% | 55.1% | 58,242 | 58.9% |
| Regular | 285,527 | 40,809 | 14.3% | 41.3% | 40,303 | 40.8% |
| Occasional | 243,259 | 842 | 0.3% | 0.9% | 0 | 0.0% |
| New | 102,892 | 1,839 | 1.8% | 1.9% | not shown | not shown |
| Back | 40,388 | 845 | 2.1% | 0.9% | not shown | not shown |
| Slipping away | 257,644 | 0 | 0.0% | 0.0% | 243 | 0.2% |
| Gone | 0 | 0 |  | 0.0% | 0 | 0.0% |
| No purchase yet | 0 | 0 |  | 0.0% | 0 | 0.0% |

A figure that is "not shown" rests on a count of 1 to 9 customers. No page of this project shows a
count that small, and a figure that is worked out from it is left out with it.

For the week from 1 Jul 2020, 55.1% of the customers in the model's top tenth are Frequent
customers. In the top tenth of the simple rule "Bought most often" it is 58.9%. The model puts more
customers of the groups "Regular", "Occasional", "New" and "Back" in its top tenth than the rule
does. The share of a group that stands in the model's top tenth is highest in the group "Frequent"
(93.5%) and lowest in the group "Slipping away" (0.0%).

![Two panels of bars with one bar for each of the six customer groups that have a score, on one scale. The left panel shows which share of the model's top tenth belongs to each group, the right panel the same for the top tenth of the rule "Bought most often", for the week from 1 Jul 2020. The table above holds every number.](../reports/customer_groups/charts/groups_in_the_top_tenth.png)

The model also gives a forecast: the scores of a group, added up, are the number of buyers that it
expects in the group. The second table sets that forecast against the customers who bought in the
week. Step 2.3 did this for all scored customers together and for the top tenth, and here it is done
for each group.

| Group | Customers with a score | Buyers the model expected | Bought in the week | Share of the group that bought | The forecast was |
| --- | ---: | ---: | ---: | ---: | ---: |
| Frequent | 58,242 | 13,452 | 17,488 | 30.0% | 23.1% too low |
| Regular | 285,527 | 31,342 | 36,205 | 12.7% | 13.4% too low |
| Occasional | 243,259 | 11,351 | 11,052 | 4.5% | 2.7% too high |
| New | 102,892 | 5,004 | 4,436 | 4.3% | 12.8% too high |
| Back | 40,388 | 2,114 | 2,174 | 5.4% | 2.8% too low |
| Slipping away | 257,644 | 6,929 | 6,107 | 2.4% | 13.5% too high |
| Gone | 0 | 0 | 0 |  |  |
| No purchase yet | 0 | 0 | 0 |  |  |

A forecast that is too low for one group and too high for another can still add up to the right
number for all customers together. So a later stage that uses a score as a chance, and not only as a
place in a line, should look at this table first.

The numbers:
[customer_groups_and_the_model.csv](../reports/customer_groups/customer_groups_and_the_model.csv)
and [replay_weekly.csv](../reports/replay/replay_weekly.csv). The SQL:
[customer_groups_and_the_model.sql](../dbt/models/reporting/customer_groups_and_the_model.sql) and
[replay_weekly.sql](../dbt/models/reporting/replay_weekly.sql).

## What this page cannot say

- **Why a customer is in a group.** The data holds purchases and nothing else. A customer who went
  to buy somewhere else looks the same as one who stopped buying clothes.
- **Whether a New customer is new.** The purchases start on 20 Sep 2018. A New customer did not buy
  for at least 18 months, and may have bought before that.
- **What somebody who has not bought yet will do.** The group "No purchase yet" holds the customers
  of the file without a purchase before the day of the groups. The file is one list for the whole
  time of the data, so what that group did next says how the file is made up, not how such a
  customer behaves.
- **What the groups look like on another day.** The groups are a picture of 1 Jul 2020. The 52 weeks
  before it were no usual year: nothing was sold through sales channel 1 from 25 Mar 2020 to 28
  Apr 2020. How customers move between the groups over a year is the next step.
- **What to do about a group.** That the customers of a group buy again, or do not, says nothing
  about what a message or an offer would change. Who buys because of an offer is the question of
  stage 3.
- **Whether these are the best limits.** The four limits are round numbers of the calendar, set
  before any group was counted. Other limits give other groups, and this page does not say which
  limits a retailer should use.
- **Which differences are more than chance.** The page gives no margin of error. The share of a
  small group moves more by chance than the share of a large one.
- **Which sales channel is which.** The data numbers the two sales channels and does not name them.

## What the owner of the project can change

- **The day of the groups.** 1 Jul 2020, the first day of the last 12 weeks of the data. An earlier
  day leaves more weeks to see what each group did next.
- **The four limits.** Frequent from 12 weeks with a purchase among the last 52, Regular from 4,
  Slipping away after 26 weeks without a purchase, and New or Back within 13 weeks.
- **The names of the groups.** They are plain words for what each rule counts.
- **Whether New and Back are one group.** They differ only in whether the customer had bought before
  the last 52 weeks.
- **What the profile shows.** Five read-outs: size and worth, what each group did next, age, index
  groups, and the model.
- Each change is a new build with new figures. It is written down on [the decisions
  page](decisions.md) before its result is looked at.

## What comes next

Step 2B.2 asks how customers move between the groups over a year: the groups of this page are a
picture of one day, and a customer does not stay in one group. Step 2B.3 is taken up only if the
owner of the project asks for it: groups found by a model, set against the groups of this page.
Stage 3, the question of who really needs a discount, waits behind stage 2B.

## How this page is made

- dbt sorts the customers. `dim_customer_groups` in the dataset `marts` has one row for each
  customer of the customer file: the group and the counts that gave it. The SQL, with every rule, is
  in [dim_customer_groups.sql](../dbt/models/marts/dim_customer_groups.sql). That table is about
  single customers, so nothing public reads it.
- dbt then builds four small result tables in the dataset `reporting`, which hold totals only: the
  groups, the groups by age group, the groups by index group, and the groups next to the scores of
  the replay. The SQL is in [dbt/models/reporting](../dbt/models/reporting), in the files whose
  names start with `customer_groups`.
- Six checks run at every build. One works every customer's group out a second time, straight from
  the customer-weeks, and reads only purchases from before the day of the groups. One makes sure
  that every customer is in exactly one group. The others count every figure of the four result
  tables a second time and set them against the weekly sales of step 1.2, the age groups of question
  7 and the replay of step 2.3.
- Tests on made-up customers, who buy on days that sit on each side of every limit, make sure that
  the rules do what the words say, and that no group changes when every purchase from the day of the
  groups on is removed ([tests/test_customer_groups.py](../tests/test_customer_groups.py)).
- The job "Build the tables" runs all of this on the full data. The job "Print the answers" then
  prints the result tables: [this
  run](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52549811499). Only totals
  are printed, and no count of 1 to 9 customers.
- The printed tables are saved in [reports/customer_groups](../reports/customer_groups), each with a
  fingerprint, so a number changed by hand is noticed.
- `uv run python -m retail.reports.groups_page` draws the charts and writes this page from the saved
  tables. A test writes the page once more and compares, so the page and the tables cannot drift
  apart.
