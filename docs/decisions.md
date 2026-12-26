# Decisions and confirmed facts

This page is the record behind the design: what was decided before building, who decided it,
why, and which facts it rests on. The design itself is in [design.md](design.md). The data is
described in [data_card.md](data_card.md).

## The design is frozen

Since 25 Dec 2026 the design does not change. Frozen are the data, the tools, the parts of the
system, the layout of the warehouse, the ten fixed rules and the list of build steps.

- A new idea goes into [improvements.md](improvements.md) and waits until stage 7 is finished.
- If something breaks, it is fixed inside the design. If a fix needs a change of the design,
  the work stops and the owner decides.
- Details inside a step are not frozen, for example which facts about a customer a model uses.
  They are settled in their step. A choice that changes a result goes to the owner first.

**One point is open, and it is the only exception.** The coupon test cannot be used. On
25 Dec 2026 the owner chose to have its files fetched and checked at once. The job that does
this ran twice that day, and both times Google Drive did not hand out the file: it now asks for
a signed-in account. A
[notice on the authors' page](https://github.com/MTDJDSP/MT-LIFT/issues/5), dated 13 Nov 2026
and signed as the authors, says that public access to the data was withdrawn because of their
company's privacy rules. Nothing was downloaded, and the project does not look for a copy
anywhere else.

For this case the design names the replacement: the Hillstrom e-mail test. That switch was
agreed before the build started. It changes what the discount part can show, because that test
was about marketing e-mails and not about coupons. So the owner has been asked to confirm it.
Nothing else in the design depends on it.

## Decisions

"Owner" is the person the project belongs to. "Claude" is the AI that writes the code. Claude
decides only what is easy to undo, and says so.

### Before the build

| Decision | Reason | By |
| --- | --- | --- |
| The project answers three questions for a fashion retailer: who is likely to buy more, what to show them, who really needs a discount. | Together they stand for one aim: more sales without wasted discounts. | Owner |
| Analyst first: SQL on real data, plain business numbers, a real test read-out, a dashboard and one AI feature. Models stay simple and proven. | The three questions are business questions. Simple models answer them and are easy to explain. | Owner |
| Real data only. Nothing is made up, for no result, chart or example. | A result on invented data proves nothing. | Owner |
| H&M's purchases for "who buys" and "what to show". A real random coupon test from Meituan for "who needs a discount". | No public data set has fashion purchases and a random discount test together. | Owner |
| The target is "buys". Returns are accepted. | The data holds no returns. | Owner |
| The warehouse is Google BigQuery. | A real cloud warehouse with a free allowance that does not end. | Owner |
| Small steps. The work stops after every numbered step and the owner starts the next one. | The owner wants to understand each part. | Owner |
| The AI model is chosen at step 6.3 by a test. It is one setting. | The choice must not shape the system. | Owner |
| Free where possible. Anything that would cost money gets a stated cap and the owner's yes first. | No surprise bills. | Owner |

### During stage 0

| Date | Decision | Reason | By |
| --- | --- | --- | --- |
| 24 Dec 2026 | Each step is pushed straight to `main` once the checks pass. No pull requests to approve. | It is the owner's own repository, and a plain summary after each step serves better. | Owner |
| 24 Dec 2026 | Material for presenting the project is kept outside this repository. | The repository is about the work. | Claude, can be undone |
| 24 Dec 2026 | BigQuery gets a payment card. The bill is planned to stay at $0. | Without a card BigQuery stores 10 GiB in total, ever, and deletes tables after 60 days. | Owner |
| 24 Dec 2026 | Every raw column is stored as text. | Nothing is rounded and no leading zero is lost. Clean types come in step 1.1. | Claude, can be undone |
| 24 Dec 2026 | The load job runs when it is started, not every month. | The monthly run was for tables that delete themselves. With billing they stay. | Claude, can be undone |
| 24 Dec 2026 | The checks on every change use about one customer in ten: the ids that start with `00` to `19`. | Quick and cheap, and each sampled customer keeps a full history. No result comes from the sample. | Claude, can be undone |
| 24 Dec 2026 | A job on GitHub prints counts, never rows, and keeps no data in an artifact or a cache. | The repository and its logs are public, and H&M's rules forbid passing the data on. | Claude |
| 25 Dec 2026 | **H&M's data stays.** | Rule 7.A allows non-commercial use, including education. The owner confirmed that this is a personal learning project and that nothing is sold. This is the project's reading, not legal advice. | Owner |
| 25 Dec 2026 | **Everything public shows results only:** charts, scores, summaries and recommended products by name. No purchase rows, no raw files, no customer ids, no product pictures, no data downloads. | Rule 7.B forbids passing the data on. | Owner |
| 25 Dec 2026 | **The discount answer is yes or no.** For each customer the tool says "give a discount" or "no discount needed". It never proposes a percentage or an amount. | The team that uses the tool needs a direction, not a price list. The data could not support a size either: H&M's data holds no discounts, and the coupon test does not publish how large its coupons were. | Owner |
| 25 Dec 2026 | **The app is written as an internal tool of the retailer's marketing team.** It tells the team whom to address, what to show and whether a discount is needed. | That is who would use these three answers. | Owner |
| 25 Dec 2026 | The project speaks of purchases, never of browsing or app activity. | The data holds purchases only. | Owner, agreed in the plan |
| 25 Dec 2026 | The coupon test's files are fetched and checked at once, not at step 3.1. | A fault in the data should show before anything is built on it. | Owner |
| 25 Dec 2026 | The coupon test (MT-LIFT) cannot be used. The agreed switch to the Hillstrom e-mail test is due. | Its authors withdrew public access on 13 Nov 2026. See the open point above. | Open: the owner confirms the switch |

### What the two newest rules mean in practice

**Yes or no.**

These lines were written for the coupon test. Once the owner has confirmed what replaces it,
they are reworded for that test.

- Where the line between yes and no lies is a business choice: how many coupons to save against
  how many sales to keep. Step 3.2 shows that trade in numbers and the owner picks the line.
- On the coupon test the answer rests on a real random test. That is the proof.
- H&M's data holds no such test, so no yes or no can be proven for H&M's customers. If step 1.3
  shows that markdowns can be read from the prices, each H&M customer gets a yes or no from
  their own markdown habit in step 3.3. It is labelled as a habit, not as proof. If not, the app
  shows the yes or no on the coupon test only, next to the design of the test a retailer would
  have to run. Step 1.3 did not show it: [markdown_check.md](markdown_check.md) has the answer.
  So the second case holds, unless the owner chooses a second attempt with a narrower label
  when stage 3 is reached.
- The coupon test has five groups. For a yes or no they are read as "no coupon" against "a
  coupon". Whether the four coupon groups are taken together or one of them is used changes the
  result, so the owner decides it at step 3.1, when the groups are known.

**An internal tool, honestly labelled.**

- The data is H&M's, so the app tells its story as if the team were H&M's.
- The app is a personal project. H&M has no part in it. The first page says so, and so does
  the README. No H&M logo and no H&M brand design is used.
- The link is public even though the story is internal. So the app still shows results only.
  The look-up page offers a small fixed set of example customers under neutral labels such as
  "Customer A". For each it shows the scores, the recommended products and a short summary of
  what they bought before. It never shows their purchase rows, id, exact age or postal code.

### During stage 1

Step 1.1 built the clean tables. [clean_tables.md](clean_tables.md) describes them. None of
the choices in the first table changes a result, and each can be undone by changing one SQL file
and building the tables again.

| Date | Decision | Reason | By |
| --- | --- | --- | --- |
| 25 Dec 2026 | Clean means the same facts in a usable form. No row is removed, no missing value is filled in and no customer is taken out. | Leaving something out is a choice that changes a result. It belongs to the step that needs it, where its effect can be shown. | Claude, can be undone |
| 25 Dec 2026 | Every customer gets a short number, `customer_key`, counted in the order of the ids. The long id stays in `dim_customers` only. | A number is far smaller than a code of 64 characters. With real types this shrinks the purchases from 3.40 to 1.42 GiB, and no other table carries the id. | Claude, can be undone |
| 25 Dec 2026 | Product ids and product codes are numbers. | The id in the file is the number with a 0 in front. A check makes sure that every id has this form, so nothing is lost. | Claude, can be undone |
| 25 Dec 2026 | A postal code becomes a number, `postal_code_key`. The code itself is not in the clean tables. | The code only tells whether two customers share a postal code. A number tells the same and is smaller. | Claude, can be undone |
| 25 Dec 2026 | The two flags `FN` and `Active` are true or false. A missing flag is false. | The file holds `1.0` or nothing, and two checks make sure that it holds no third value. | Claude, can be undone |
| 25 Dec 2026 | `None` and `NONE` in `fashion_news_frequency` become one value. A missing value stays missing. | They are two spellings of one answer. Missing is not the same as "no", so it is kept apart. | Claude, can be undone |
| 25 Dec 2026 | The price is stored as a number with a floating point, in the data's own price units. | The price is a scaled number that is only added up, averaged and compared. This type keeps about 16 digits of a number, wherever the point is. BigQuery's plain decimal type keeps nine digits behind the point. Totals are compared with a tiny tolerance, because the last digits of a sum depend on the order of adding. | Claude, can be undone |
| 25 Dec 2026 | A week is named by its first day, `week_start`, which is always a Wednesday. | A date reads easily and means the same in every table and every tool. Week numbers do not. | Claude, can be undone |
| 25 Dec 2026 | `fct_customer_week` has a row only for a week in which the customer bought. | A row for every customer in every week would be 144 million rows, almost all of them zeros. A step that needs the empty weeks adds them for the customers and weeks it looks at. | Claude, can be undone |
| 25 Dec 2026 | The customer and product tables hold no figures about purchases, such as a first purchase or a total. | Such a figure depends on the day it is counted for. A total over all purchases would give the future away to a model. | Claude, can be undone |
| 25 Dec 2026 | The cleaned copies of the raw tables are views. Only the four clean tables are stored. | A view stores nothing, and storage is the tightest free limit. | Claude, can be undone |
| 25 Dec 2026 | The checks on every change build their tables in datasets of their own, `sample_staging` and `sample_marts`. The full tables are built only by the job "Build the tables", started by hand. | A run on a tenth of the customers must never overwrite the real tables. A full build on every change would read about eight times as much. | Claude, can be undone |
| 25 Dec 2026 | The tables are not split by date inside BigQuery. | They are small, and the queries so far read whole columns. Splitting can be added when a query would gain from it. | Claude, can be undone |
| 25 Dec 2026 | Each of the 14 longer checks is made to fail on purpose in a test with made-up rows. | A check that cannot fail proves nothing. The made-up rows feed no result. | Claude, can be undone |

Step 1.2 answered ten business questions in SQL. [findings.md](findings.md) has the answers and
[result_tables.md](result_tables.md) the tables behind them. The choices below say how each
answer is counted. Another choice would give other numbers, so each one is written down. Each
can be undone by changing one SQL file and building the tables again. The owner saw the list of
the ten questions on 25 Dec 2026 and can swap any of them.

| Date | Decision | Reason | By |
| --- | --- | --- | --- |
| 25 Dec 2026 | The ten questions: sales week by week, year 2 against year 1, the mix of the sales channels, how soon customers come back, how much the best customers bring, how many customers were kept from year 1 to year 2, the age groups, the size of a shopping day, the parts of the range, and how fast the range changes. | The design names three of them: sales by week, repeat rate and channel mix. The other seven are what the three questions of the project need to know first: who buys, how often, and what. | Claude, the owner can swap any |
| 25 Dec 2026 | Each answer is one or more small tables that dbt builds in the dataset `reporting`: 14 in all. | The design gives `reporting` to the small tables behind the app and the brief, and names `kpi_weekly` as one of them. | Claude, can be undone |
| 25 Dec 2026 | A year of the data is 52 full weeks, counted back from the last day. Year 1 runs from 26 Sep 2018 to 24 Sep 2019 and year 2 from 25 Sep 2019 to 22 Sep 2020. A quarter is 13 weeks. The first, short week belongs to no year. | Two years of equal length that hold only full weeks can be compared week by week. Calendar years would give one full year and two halves. | Claude, can be undone |
| 25 Dec 2026 | An index compares with an average that is set to 100: a week with the average full week, and the price of a piece with the average piece. | Sales must not be shown in a currency. An index needs none and is easy to read. | Claude, can be undone |
| 25 Dec 2026 | "Comes back" is counted on the weeks of year 1. A customer who bought in a week counts as back if they bought in a later week, within 1, 2, 4, 8, 13, 26 or 52 weeks. | Every week of year 1 has a full year of data after it, so every customer has the same time to come back. A second visit in the same week does not count, so a purchase spread over two days is not a return. | Claude, can be undone |
| 25 Dec 2026 | The best customers are found by their spend over the whole data, in 100 parts of equal size. Customers with the same spend stand in the order of their customer number. | Spend is what the first question of the project is about. The fixed order makes the table come out the same on every build. | Claude, can be undone |
| 25 Dec 2026 | The spend that sorts the customers is added up in whole numbers: every price as a whole number of billionths of a price unit. The spend that the table shows is still the plain sum of the prices. | A second build of the tables showed that the fixed order did not hold. A sum of decimal numbers changes in its last digits with the order of adding, and BigQuery adds in another order on every build. So customers with the same spend changed places. In 74 of the 100 rows the number of pieces differed between two builds, by 41 pieces at most, in rows of 13,630 pieces and more. The spend of every row was the same to 15 digits, and no figure on the findings page changed. Whole numbers give the same total in any order. | Claude, can be undone |
| 25 Dec 2026 | Kept, lost and new customers are counted between the two years of the data: bought in both, in year 1 only, in year 2 only. | It is the plainest measure of keeping customers. It says nothing about the time before or after the data, and the findings page says so. | Claude, can be undone |
| 25 Dec 2026 | Ages are shown in eight groups: 16 to 19, 20 to 24, 25 to 29, then in tens up to 69, and 70 and older. Customers without an age are a group of their own. | Exact ages are never made public. The steps are narrow where most customers are, and wide where few are. | Claude, can be undone |
| 25 Dec 2026 | A shopping day is sorted by its pieces: 1, 2, 3, 4, 5, 6 to 9, and 10 or more. | Most shopping days are small, so the small sizes are shown one by one. | Claude, can be undone |
| 25 Dec 2026 | A product is "new" for 4, 13, 26 or 52 weeks after its first sale in the data. Only the weeks of year 2 are shown. | The data does not say when a product came into the range. A week of year 2 has at least a year of data before it, so a new product can be told from an old one. | Claude, can be undone |
| 25 Dec 2026 | **No table shows a count of 1 to 9 customers.** The same holds for counts of shopping days and of customer-weeks. A count of nobody is shown. In the weekly table the split by sales channel is left empty for a week in which one channel had 1 to 9 customers. That happens once, in the week from 29 Apr 2020. | A count that small is close to a single person, and everything public shows totals only. The limit of ten is one setting, `smallest_group` in `dbt/dbt_project.yml`. | Claude, the owner can change the limit |
| 25 Dec 2026 | That rule is about counts of people. A total of pieces or of spend is shown even when few pieces stand behind it: the smallest product group sold five pieces. | Such a total is a sales figure of the range. It counts nobody and names nobody. | Claude, can be undone |
| 25 Dec 2026 | The answers reach this repository through the log of the job "Print the answers". The job prints a table only after all result tables have passed the rules for a public log, and prints a fingerprint with it. The tables are saved as CSV files in `reports/business_questions`. | Claude's build machine has no key for BigQuery, and the log is public in any case. The fingerprint shows that a table arrived as it was printed, and later that nobody changed a number by hand. | Claude, can be undone |
| 25 Dec 2026 | The findings page is written by code from the saved tables. No result is typed by hand. A claim in words, such as "fewer" or "in both years", is tested against the tables before the page is written. | A page typed by hand drifts away from its numbers. | Claude, can be undone |
| 25 Dec 2026 | The charts are pictures drawn with matplotlib, in a font that comes with it, so that they look the same on every machine. They use two colours and one scale of blues. These were checked once for readers who see colours differently, with a script that is not part of this repository, and a test keeps them as they are. | A picture shows on GitHub without any program. The app of stage 5 draws its own charts from the same tables. | Claude, can be undone |
| 25 Dec 2026 | The findings page names Black Friday and gives its dates. It does not say that the sale is the reason for the peak. | The dates follow from the calendar. The reason is not in the data. | Claude, can be undone |
| 25 Dec 2026 | The sales channels stay "1" and "2" on the findings page. The page says what in the numbers fits channel 1 being the shops, and calls that a reading. | No source confirms it. | Claude, can be undone |

**What the rule on small groups does not do.** It hides the small count itself. It cannot stop
anyone from working out a hidden total of pieces from other totals: the
[data card](data_card.md) gives the pieces of each sales channel for the whole data, and the
weekly table gives them for every week but one. What comes out that way is a number of pieces.
It is not a count of customers, and it names nobody.

Step 1.3 asks whether a markdown can be read from the prices. H&M's data has no column that
says "this piece was reduced". So the step has to say what "reduced" means, and what a "yes"
needs. **Both were written down on 25 Dec 2026, before the price tables were built from the
data for the first time.** Until then the project knew the lowest, the mean and the highest
price, the number of different prices, and the average price of a piece: in each week, and in
each group of customers, of shopping days and of the range that step 1.2 looked at. It had not
looked at the prices of a single product.

The order matters. Somebody who sees the numbers first can always find limits that make them
look good. The limits below are round numbers, chosen before looking. The result tables hold
enough to see what other limits would give.

| Date | Decision | Reason | By |
| --- | --- | --- | --- |
| 25 Dec 2026 | **The regular price** of a product is the highest price that at least a tenth of its pieces reached: they were sold at that price or above it. The project calls this way "top tenth". | The data names no regular price. A few pieces at an odd high price cannot move this one, and it still finds the full price of a product that sold nine pieces in ten at a reduced price. | Claude, the owner can change it |
| 25 Dec 2026 | Two other ways of finding the regular price are worked out next to it: the highest price the product was ever sold at, and its most common price in its first four weeks on sale. | Each way has a weak spot. The highest price follows a single odd piece. The early price is wrong for a product that was already reduced when the data starts. The top tenth is wrong for a product that sold fewer than a tenth of its pieces at the full price. An answer is trusted only where the three agree. | Claude, can be undone |
| 25 Dec 2026 | A price is compared as a whole percentage of the regular price, and a half is rounded up. **A piece is reduced at 95 percent or less.** From 105 percent on, a price counts as above. | A limit is needed, because the prices of one product may differ a little for reasons that are no markdown. Five percent is a round number, chosen before looking. The table `markdown_depth` has a row for every percentage, so it shows what another limit would give. | Claude, the owner can change it |
| 25 Dec 2026 | The price of the day is the price at which most pieces of a product were sold in one sales channel on one day. If two prices are level, the higher one counts. A day is busy for a product from 10 pieces on. | A markdown is a price for everybody, so on a marked-down day most buyers pay the reduced price. On a day with one piece, that piece is the price of the day, which proves nothing. Ten is a round number, chosen before looking, and `markdown_same_day` shows every size of day. | Claude, can be undone |
| 25 Dec 2026 | The life of a product is counted in full weeks since the week of its first sale in the data, which is week 0. The table on it holds only products first sold in year 2. | The data does not say when a product came into the range. A product first sold in year 2 was not sold in the year of data before it, so its first sale in the data is likely to be its start. | Claude, can be undone |
| 25 Dec 2026 | **Four pass lines, and all four must hold for a "yes".** (1) Enough, and not the rule: between 10% and 50% of all pieces were bought at a reduced price. (2) The same in three ways: for at least 90% of all pieces, the three ways of finding the regular price give the same answer. (3) A price for everybody: of the reduced pieces bought on a busy day of their product, at least 80% were bought on a day whose price of the day was itself reduced. (4) Late in the life of a product: among the products first sold in year 2, the share of reduced pieces in the first four weeks on sale is at most half of the share from week 13 on. | Lines 2 to 4 are true of a markdown and need not be true of any other low price. Line 1 asks whether the answer would be of use: with too few reduced pieces most customers have none, and with too many "regular" has lost its meaning. The limits are settings in `src/retail/reports/markdown_check.py`, and code works out the verdict from the tables. | Claude. The owner decides what follows from a "no" |
| 25 Dec 2026 | The check does not ask whether a customer keeps buying reduced pieces. | That is the question of step 3.3, which is built only after a "yes" here. This step is about prices, not about customers. | Claude, can be undone |
| 25 Dec 2026 | Seven small tables in `reporting` answer the check. The three steps of the SQL that they share, in `dbt/models/intermediate`, are not stored: dbt pastes them into every table that uses them. | The layout of the warehouse is frozen, and storage is the tightest free limit. A stored list of every price of every product would take room, and nothing else needs it yet. | Claude, can be undone |
| 25 Dec 2026 | The seven tables count pieces, products and product days. None of them counts customers. The weekly table is not split by sales channel. | The rule on small groups is about counts of people. A weekly split by channel would give away the split of the week from 29 Apr 2020, which the weekly table of step 1.2 leaves empty. | Claude, can be undone |
| 25 Dec 2026 | The SQL of the check is tested on two sets of made-up rows. The second set is built so that a piece sits on each side of every limit, and often right on it. | A mistake at a limit, such as "less than" where "at most" was meant, moves only a few pieces and is easy to miss. The made-up rows feed no result. | Claude, can be undone |
| 25 Dec 2026 | The page of the check is written by code from the saved tables, like the findings page, and code works out the verdict. The tables are saved in `reports/markdown_check`. | A page typed by hand drifts away from its numbers, and a verdict typed by hand could be bent towards the answer that is hoped for. | Claude, can be undone |
| 25 Dec 2026 | A newly printed table is compared with the copy saved before, and the comparison says how they differ: not at all, only in the last digits of decimal numbers, or really. | The data does not change, so every build has to give the same tables. This comparison found the one table that did not, and it showed that all 21 tables came out the same in two builds after the fix. [result_tables.md](result_tables.md#the-same-on-every-build) has both. | Claude, can be undone |

**The answer of step 1.3 is "no"**, found on 25 Dec 2026 from the full data. Pass lines 1 and
2 hold, and pass lines 3 and 4 do not. The [page of the check](markdown_check.md) has every
figure. Reduced prices can be seen in the data, but the price column mixes price cuts for
everybody with lower prices that only some buyers got on a day, and the prices alone cannot
keep the two apart. No limit was changed after the result was known.

| Date | What follows from the "no" | Reason | By |
| --- | --- | --- | --- |
| 25 Dec 2026 | The markdown habit of step 3.3 is not built as it was designed. Until the owner has decided what takes its place, nothing is built on the labels of the check. | The design builds the habit "only if step 1.3 passed". It did not pass. | The design |
| 25 Dec 2026 | The other half of step 3.3 stays: the one-page design of the test a retailer should run. So does the discount part of stage 3, which never rested on H&M's prices. | H&M's data cannot show what a discount changes, with or without a label for reduced prices. | The design |
| 25 Dec 2026 | A narrower label would be a new rule and a second attempt: for example only pieces bought on a busy day whose price of the day was reduced. It would be written down before its result is looked at, and its page would say that the first attempt said "no". | A rule that is changed after its result is known proves nothing. | Open: the owner decides |
| 25 Dec 2026 | **The owner decides this when the project reaches stage 3.** The question is asked again before step 3.3. Until then no label for reduced prices is used anywhere, also not as an input of the models of stage 2. | The owner chose this from three ways: leave the habit out, try a narrower label as a second attempt, or decide at stage 3. Nothing before step 3.3 needs such a label. | Owner |

### During stage 2

Stage 2 asks who is likely to buy. Step 2.1 says what exactly is predicted, for whom, and from
which facts about a customer. A fact that a model is given is called a **feature**, and what it
has to predict is called the **target**. **Everything below was written down on 25 Dec 2026,
before the two new tables were built from the full data for the first time.** Until then the
project knew what step 1.2 had found, such as how many customers bought in each week and how
soon a customer comes back. It had not counted how many customers can be given a score in a
week, how many of them buy, or how any fact about a customer goes together with buying.

Each choice can be undone by changing one SQL file and building the tables again. A different
choice would give other numbers later, so each one is written down with its reason.

| Date | Decision | Reason | By |
| --- | --- | --- | --- |
| 25 Dec 2026 | **What is predicted.** For one customer and one week: does the customer buy at least one piece in that week? The answer is yes or no. The weeks are the ones of the clean tables, from Wednesday to Tuesday. | The design sets the target: buys in the next 7 days. With the same weeks as everywhere else, a week of the replay is a week of every other table. A piece that was returned later still counts, because the data holds no returns. | The design. Claude for the weeks |
| 25 Dec 2026 | **The cut-off date** of a week is its first day. A feature may use every purchase up to the day before and nothing from the cut-off date on. | This is rule 3 of the design. On the morning of the cut-off date the retailer knows what was bought until the evening before. | The design |
| 25 Dec 2026 | **The weeks that are predicted** are the 52 weeks of year 2, from 25 Sep 2019 to 22 Sep 2020. | Each of them has 52 full weeks of data before it. So every customer is described from a stretch of the same length, whichever week is predicted. A week of year 1 has less data before it, and the same feature would mean something else there. | Claude, can be undone |
| 25 Dec 2026 | **The last 12 of these weeks are the live weeks** of the design, from 1 Jul to 22 Sep 2020. While the model is built, nothing more is looked at about what happened in them: not how many of the scored customers bought, and not how any feature goes together with buying. The 40 weeks before them, from 25 Sep 2019 to 30 Jun 2020, are the weeks to learn from. Every figure of step 2.1 about buying comes from those 40. | The design judges a model on later weeks and replays the last 12 weeks as if they were live. A week that was looked at while the model was built is no fair test any more. Step 1.2 had already shown how much was sold in every week, and that stays as it is. The checks read all 52 weeks, to make sure that the tables are right. They print how many rows break a rule and nothing else. | The design. Claude for how strictly |
| 25 Dec 2026 | **Who gets a score.** A customer has a row for a week if they bought at least one piece in the 52 weeks before its cut-off date. Everybody else has no row for that week. | Purchases are all that is known about a customer on a given day. The customer file has no dates, so it cannot say whether somebody who first buys later was already a customer on the cut-off date. A row for them would use knowledge from after the cut-off. A customer whose last purchase is more than a year old would get a row of empty features. The page of this step counts how many of a week's buyers have no row. | Claude, the owner can change it |
| 25 Dec 2026 | **Every feature looks back 52 weeks at most.** | A feature that looked back to the start of the data would see one year of purchases in September 2019 and two years in September 2020. The same number would mean different things in different weeks. | Claude, the owner can change it |
| 25 Dec 2026 | **Sixteen features.** How long ago the customer last bought, in days. How long ago their first purchase of the 52 weeks was, in weeks. For each of the last 4, 13 and 52 weeks: the weeks with a purchase, the shopping days, the pieces and the spend. The pieces that came through sales channel 2 in the 52 weeks. And in how many of the four weeks that began a year before the week to be predicted the customer bought. | How recently, how often and how much a customer bought are the plainest things a retailer knows about them. Three stretches of time side by side show whether a customer buys more or less than before. The four weeks a year ago are there because step 1.2 found that sales follow the time of the year. Step 2.2 may add a feature or leave one out, and says so if it does. | Claude, the owner can change it |
| 25 Dec 2026 | **Every feature is a whole number.** Spend is added up as whole billionths of a price unit. For this, `fct_customer_week` gets two more columns: the last day of the week on which the customer bought, and the spend of the week as a whole number. | A model sorts and cuts customers by their features. A sum of decimal numbers changes in its last digits from one build to the next, as step 1.3 found, so the same customer could fall on another side of a cut. Whole numbers come out the same every time. A ratio, such as the average price of a piece, can be worked out from two of them. | Claude, can be undone |
| 25 Dec 2026 | **What is not used as a feature.** No label for reduced prices. Nothing from the customer file: not the age, the club status, the newsletter or the two flags. Not the time of the year of the week that is predicted. Not which products were bought. | The owner decided on the price label after step 1.3. The customer file is one list without a date: a flag in it may describe the customer at the end of the data, which is after every cut-off date, and no check could prove otherwise. Each week of the year occurs only once in the 40 weeks to learn from, so a model could only learn that one week by heart. What a customer buys is the question of stage 4. | Owner for the price label. Claude for the rest, the owner can change it |
| 25 Dec 2026 | **The two tables are views:** `features_customer_week` and `labels_customer_week` in `marts`. BigQuery works their rows out from `fct_customer_week` whenever they are read. | Storage is the tightest free limit, and about 3.6 GiB are left. Stored, the features would be a row of 18 numbers for every scored customer in each of 52 weeks. A million customers a week would come to about 7 GiB. Reading a view costs what reading `fct_customer_week` costs, which is well under 1 GiB of the 1,024 GiB that are free each month. | Claude, can be undone |
| 25 Dec 2026 | **Three guards on the cut-off date.** A check in dbt counts every customer's pieces, shopping days, spend and last purchase a second time, day by day and straight from the purchases before the cut-off date, and compares them with the features. It runs on the real data at every build. A test on made-up rows removes every purchase from a cut-off date on and makes sure that no feature up to that week changes. And every feature is worked out a second time in plain Python. | The design asks for a test that fails the build if any feature uses data from after its cut-off date. A model that has seen the future looks better than it is, and the mistake is easy to make and hard to see. | The design. Claude for the three ways |
| 25 Dec 2026 | **A first look, in groups chosen before looking.** For three features the page of this step shows how many customers bought in the following week: by the days since the last purchase (up to 7, 14, 28, 56, 91, 182 and 364 days, the steps of "comes back within" in step 1.2), by the weeks with a purchase in the last 52 weeks (1, 2, 3 to 4, 5 to 8, 9 to 13, 14 to 26, 27 to 52), and by the weeks with a purchase a year ago (0 to 4). Only the 40 weeks to learn from are counted. | It shows, before any model, whether the features say anything about buying. The groups are round steps that were chosen before looking. | Claude, can be undone |
| 25 Dec 2026 | Two small result tables in `reporting` hold these figures: `target_weekly`, with one row per week that is predicted, and `target_by_feature_band`. In a live week the columns about what happened in that week are left empty. | They follow the same rules as every result table: totals only, and no count of 1 to 9 customers. The empty columns keep the live weeks unseen until the replay of step 2.3. | Claude, can be undone |

**What happened when the tables were built.** The full tables were built for the first time
on 25 Dec 2026, by
[this run](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/51875589164),
and every check passed. No rule of the table above was changed after the first numbers were
seen. The page on [the target and the features](target_and_features.md) has the numbers. The
decisions below were taken while that page was written.

| Date | Decision | Reason | By |
| --- | --- | --- | --- |
| 25 Dec 2026 | One commit lies between the rules and the first full build. It gave a step of one check another name and changed no rule and no table. | The step had the same name as a column that the check counts. The test bench could read that and BigQuery could not, so the build on the sample stopped at this check before the two result tables existed. | Claude |
| 25 Dec 2026 | The page shows how many of a week's buyers had no score, next to how many of the scored customers bought. | The rule on who gets a score leaves out new customers and customers who come back after more than a year. A reader has to see how many buyers that is, because no model that is built on purchases can find them. | Claude, can be undone |
| 25 Dec 2026 | The page and its charts read the weekly sales of step 1.2 only for the 40 weeks to learn from. A test changes the saved sales of the live weeks, and then takes them away, and the page and every chart have to come out the same. | The table of step 1.2 holds every week of the data, the live weeks too. The page takes two things from that table: the weeks without sales through sales channel 1, and the three of the 40 weeks in which the most pieces were sold. It must not pick up anything about a live week on the way, so one function hands out the rows of the 40 weeks and nothing else reads the table. | Claude, can be undone |
| 25 Dec 2026 | The three bar charts of the first look share one scale. | They show the same measure, so a bar of the same length has to mean the same share in each of them. | Claude, can be undone |
| 25 Dec 2026 | **Open, for the owner, before step 2.3.** The design reads a model out as the share of next week's buyers found among the tenth of the customers that the model puts first. Does that share count all buyers of the week, or only the buyers with a score? | The two differ by the buyers without a score. The choice changes a result, so it is the owner's. | Open |

### Looked at and not chosen

| Option | Why not |
| --- | --- |
| BigQuery without a card | 10 GiB of storage in total, ever, and tables that delete themselves after 60 days ([Google's page](https://docs.cloud.google.com/bigquery/docs/sandbox)). The purchases table alone takes 3.4 GiB. |
| Databricks Free Edition | Its terms give Databricks wide rights over what is uploaded ([terms](https://www.databricks.com/legal/databricks-free-edition), section 6, read 24 Dec 2026). That does not fit H&M's rule 7.B. |
| MotherDuck's free plan | 10 GB of storage. Its terms treat free use as a trial for trying the service out. |
| Snowflake, Microsoft Fabric, AWS, Azure | Their free offers end after 30 days to 6 months, or need a card as well. |
| dunnhumby "The Complete Journey" in place of H&M | Only needed if H&M's rules had not allowed this use. They do. |

## Confirmed facts

Line F of the gate in [design.md](design.md) asks for these facts. Each was read on the
provider's own page on the day given.

### The terms of the data

| Fact | Source, read on | What follows |
| --- | --- | --- |
| H&M's data may be used for non-commercial purposes only. Education and research are named. | [Competition rules](https://www.kaggle.com/competitions/h-and-m-personalized-fashion-recommendations/rules), rule 7.A, 24 Dec 2026 | The project earns no money and stays a learning project. |
| H&M's data must not be passed on to people who have not accepted the rules. | The same page, rule 7.B | Results only in everything public. No data in the repository, in logs, artifacts or caches. |
| The coupon test has no licence file. Its authors say it was released for research and ask for a citation. | [MT-LIFT on GitHub](https://github.com/MTDJDSP/MT-LIFT) and the paper, 25 Dec 2026 | None of its data is copied or shown. The paper is cited with every result built on it. |
| The coupons were given at random. The group without a coupon is not named in words. | The same sources | The files themselves would have had to show which group it is. |
| Public access to the coupon test was withdrawn. Google Drive asks for a signed-in account. | [Notice on the authors' page](https://github.com/MTDJDSP/MT-LIFT/issues/5) dated 13 Nov 2026, read on 25 Dec 2026, and two runs of the job "Check the coupon test" on 25 Dec 2026 | The coupon test cannot be used. No copy from another place is used either. See the open point. |

[data_card.md](data_card.md) has the details and what was measured in the data.

### BigQuery

| Fact | Source, read on | What follows |
| --- | --- | --- |
| Each month the first 10 GiB of storage and the first 1 TiB of queries are free, with a billing account. | [BigQuery prices](https://cloud.google.com/bigquery/pricing), 24 Dec 2026 | The raw tables take 4.03 GiB. With the clean tables of step 1.1, 6.36 GiB are stored, so about 3.6 GiB are left. Everything built later has to fit into the rest, or the owner is asked first. |
| A new customer gets a free trial of 90 days. The card is not charged during it. If the full account is not activated in time, Google stops the project and later deletes its data. | [Google's free programme](https://docs.cloud.google.com/free/docs/free-cloud-features), 24 Dec 2026 | The owner activates the full account before about 24 Mar 2027. |
| During the trial the daily limit on queries cannot be set. | [Google's rule](https://docs.cloud.google.com/docs/quotas/view-manage#billing-eligibility), 24 Dec 2026 | The owner sets it right after activating. Until then every query has its own limit of 10 GiB, and 1 GiB on the sample. |
| Google does not take rights in a customer's data and handles it only as its data processing terms allow. | [Google Cloud terms](https://cloud.google.com/terms), sections 5.1 and 5.2, 24 Dec 2026 | Keeping H&M's data in the owner's private project fits rule 7.B. |

[setup.md](setup.md) has the steps and the three limits that guard the $0.

### GitHub Actions

| Fact | Source, read on | What follows |
| --- | --- | --- |
| The standard machines are free for public repositories. | [Billing for GitHub Actions](https://docs.github.com/en/billing/concepts/product-billing/github-actions), 25 Dec 2026 | Every job costs $0 while the repository is public. |
| For a public repository a Linux machine has 4 processors, 16 GB of memory and 14 GB of disk. | [GitHub-hosted runners](https://docs.github.com/en/actions/reference/runners/github-hosted-runners), 25 Dec 2026 | The raw files, under 4 GB together, fit on the disk. A model has to train within 16 GB of memory. |
| A job may run for 6 hours at most. On the free plan 20 jobs can run at once. GitHub also limits how much a repository keeps as artifacts and caches. | [Actions limits](https://docs.github.com/en/actions/reference/limits), 25 Dec 2026 | Far from what the project needs. A load takes four minutes, and no data goes into an artifact or a cache. |
| A scheduled job in a public repository is switched off after 60 days without activity in the repository. | [Events that trigger workflows](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule), 25 Dec 2026 | The weekly job of stage 6 writes a brief into the repository every week. Step 6.1 checks that this keeps the schedule alive. |
| A scheduled job can start late when GitHub is busy, most of all at the full hour, and can even be dropped. | The same page | The weekly job is not set to the full hour, and a late or repeated run must give the same result. |

### Streamlit Community Cloud

| Fact | Source, read on | What follows |
| --- | --- | --- |
| It is free. An app gets about 0.078 to 2 processors, 690 MB to 2.7 GB of memory and up to 50 GB of storage. Streamlit gives these figures as of February 2024 and may change them without notice. | [Manage your app](https://docs.streamlit.io/deploy/streamlit-community-cloud/manage-your-app), 25 Dec 2026 | The app reads only the small tables in `reporting` and `ml`, never the purchases. Step 5.3 reads the limits again. |
| An app without visitors for 12 hours goes to sleep. Anyone who opens it can wake it. | The same page | The first visitor after a quiet day waits a moment. The README will say so. |
| The apps run in the United States. | [Status and limitations](https://docs.streamlit.io/deploy/streamlit-community-cloud/status), 25 Dec 2026 | The BigQuery data is in the US as well, so the app reads it from nearby. |

## What the facts mean for the build

These follow from what was measured in [data_card.md](data_card.md). They are not new design.

- One row in the purchases is one piece. Equal rows are kept.
- A basket is a shopping day: everything one customer bought on one day.
- A week runs from Wednesday to Tuesday, counted back from the last day of the data. The last
  12 weeks, which the design replays as live weeks, are 1 Jul to 22 Sep 2020. The clean tables
  of step 1.1 count their weeks this way.
- Sales are reported as shares, as index numbers and in the data's own price units. The price
  is a scaled number, so there are no dollars.
- The two sales channels are called "1" and "2" until their meaning is confirmed.
- Spring 2020 is unusual: in April every purchase came through one sales channel. Results that
  rest on those weeks say so. Step 1.2 found the exact weeks: nothing was sold through channel 1
  in the five weeks from 25 Mar to 28 Apr 2020.
- No public table or chart shows a count of 1 to 9 customers. Step 1.2 set this rule.

## Open, and not part of the design

| What | Who | When |
| --- | --- | --- |
| Confirm the switch from the coupon test to the Hillstrom e-mail test, and allow a job on GitHub to fetch that test's file from its author's site. | Owner decides | Before step 3.1 |
| Confirm that the billing overview says "Free Trial account" | Owner | Any time |
| Activate the full Google Cloud account, then set the daily limit on queries | Owner | Before about 24 Mar 2027 |
| The budget alert at $1 ([setup.md](setup.md), step 8) | Owner, optional | Any time |
| What the sales channels 1 and 2 mean. No source that could be opened says it. The competition's pages on Kaggle may. Step 1.2 kept the names 1 and 2. | Owner, signed in to Kaggle | Before a result names the channels |
| Swap one of the ten business questions of step 1.2 for another, if another matters more | Owner | Any time |
| What takes the place of the markdown habit of step 3.3, now that the markdown check of step 1.3 said "no": nothing, or a narrower label as a second attempt. On 25 Dec 2026 the owner chose to decide it when stage 3 is reached | Owner decides | Before step 3.3 |
