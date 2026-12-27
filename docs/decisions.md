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

**On 26 Dec 2026 the owner put this question aside.** Asked which real experiment should prove
the discount method, the owner answered that the customers are identified and understood
first, and everything else after that. So nothing is chosen in place of the coupon test, and
no file is fetched. The question comes back when the stage on discounts is due.

**The owner changed the design twice more on that day,** after stage 2: a new stage 2B about
who the customers are stands in front of the discount question, and the dashboard is built in
Power BI and not in Streamlit. "During stage 2B" below has both.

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
| 25 Dec 2026 | The coupon test (MT-LIFT) cannot be used. The agreed switch to the Hillstrom e-mail test is due. | Its authors withdrew public access on 13 Nov 2026. See the open point above. | Open. The owner put the question aside on 26 Dec 2026: see "During stage 2B" |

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
| 25 Dec 2026 | **Open, for the owner, before step 2.3.** The design reads a model out as the share of next week's buyers found among the tenth of the customers that the model puts first. Does that share count all buyers of the week, or only the buyers with a score? | The two differ by the buyers without a score. The choice changes a result, so it is the owner's. | Answered by the owner on 26 Dec 2026: both, all buyers first. See step 2.3 |

**Step 2.2: more features, a comparison of many models, and the best one against a simple
rule.** The design asks for a simple rule as the baseline against one LightGBM model, judged on
later weeks that were not used in training. On 26 Dec 2026, after this step had started, the
owner asked for more: engineer more features first, then try many kinds of models, "so that we
get the best model". The kinds the owner named are logistic regression, polynomial regression,
tree-based models, gradient boosting, XGBoost, ensembles, and a neural network with ReLU and
dropout. The design is frozen, and this changes it at one point. Only the owner can do that,
and this section is the record. [design.md](design.md) carries a note at the same places.

What stays as designed: a simple rule is the baseline, the model is judged on later weeks that
nothing was fitted to, and a model that does not beat the rule is reported as such.

**Everything in the two tables below was written down on 26 Dec 2026, before any model was
trained on real data and before any customer had a score.** Until then the project knew what
step 2.1 had counted over the 40 weeks to learn from: how many of the scored customers buy in
a week, and how three single features go together with buying. It had not put customers in an
order and counted how many buyers stand at the top. The new features existed only on the test
bench, built from made-up rows, and every model had only ever learned from made-up numbers. No
setting was tried out on real data.

**The words.** A **model** is a way to work out a score for each customer from the features.
The design calls the score **propensity**: how likely the customer is to buy in the week.

- A **logistic regression** adds up the features, each multiplied by a weight, and turns the
  sum into a chance between 0 and 1. The weights are what it learns.
- A **polynomial regression** does the same and is also given squares of features and products
  of two features. So it can learn that two things matter together, such as "bought recently
  and often".
- A **decision tree** asks one question after the other, such as "was the last purchase less
  than 20 days ago?", and ends in a group of customers. Its answer is the share of that group
  that bought.
- A **random forest** is many decision trees, each grown on other rows, whose answers are
  averaged.
- **Gradient boosting** builds many small trees, one after the other. Each new tree corrects
  what the trees before it got wrong. LightGBM and XGBoost are two libraries for it, and
  scikit-learn has a third version.
- A **neural network** passes the features through layers of simple units. **ReLU** is the
  rule by which a unit passes its sum on: as it is if it is above zero, and as zero otherwise.
  **Dropout** switches a share of the units off by chance while the network learns, so that it
  learns less by heart.
- An **ensemble** is several models that answer together. A random forest and gradient
  boosting are ensembles of trees. A **blend** is the plain average of the chances that two or
  three models of different kinds give.

| Date | Decision | Reason | By |
| --- | --- | --- | --- |
| 26 Dec 2026 | **The owner widened the step.** More features first, then a comparison of many kinds of models. The best of them is the model of this project. | The owner's ask of 26 Dec 2026. Step 2.1 had marked the list of features as the owner's to change. The design named one model, LightGBM. It is still among the candidates, once exactly as it was first designed. | Owner |
| 26 Dec 2026 | **The 40 weeks to learn from are split in three, in the order of time.** Twenty **training weeks**, from 25 Sep 2019 to 11 Feb 2020: every model of the comparison learns from them. Eight **selection weeks**, from 12 Feb to 7 Apr 2020: no model has seen them, and the model that does best in them is the best one. Twelve **judging weeks**, from 8 Apr to 30 Jun 2020: only the best model is tried on them, once, against the simple rule. The live weeks stay unseen: the job never reads them. | With one model, two parts would do. With sixteen candidates, the one that looks best in some weeks is partly the best and partly the luckiest. Judged on the weeks that picked it, its luck would count as skill. So the weeks that pick are not the weeks that judge. Twelve judging weeks are as many as the live weeks of the replay, and enough to see whether a difference holds from week to week. | Claude, the owner can change it |
| 26 Dec 2026 | **Both later parts hold unusual weeks.** Nothing was sold through sales channel 1 from 25 Mar to 28 Apr 2020. Two of the eight selection weeks and three of the twelve judging weeks lie in that time, and the page says so. | The weeks are taken in the order of time, as they come. Moving them to get a calmer test would be choosing the test after knowing the weeks. | Claude |
| 26 Dec 2026 | **Who is put in an order.** In each week, every customer who gets a score in that week, as step 2.1 defines it. | The rules and the models are compared on the same customers in the same week. | Claude |
| 26 Dec 2026 | **Feature engineering in SQL: 14 more features, 30 in all.** The four counts of step 2.1 (weeks with a purchase, shopping days, pieces, spend) for the last 26 weeks as well. The pieces through sales channel 2 in the last 4 and in the last 13 weeks. The weeks with a purchase through each of the two channels. How many different products were bought, counted week by week. The pieces of the customer's largest week. The pieces, the spend and the pieces through channel 2 of the last week with a purchase. And one number that says which of the 52 weeks had a purchase, with one binary digit for each week. | The owner asked for feature engineering before the models. The new features follow every rule of step 2.1: whole numbers, 52 weeks back at most, only purchases from before the cut-off date. The three guards of step 2.1 cover them, each is worked out a second time in Python, and the check in dbt that compares the features with each other was extended. They are columns of the same view, so they take no storage. | Owner for more features. Claude for which |
| 26 Dec 2026 | **Feature engineering in Python: 26 more numbers, worked out from the 30.** Ratios, such as the pieces per shopping day, the spend per piece and the share of the pieces that were bought in the last 13 weeks. And the customer's rhythm, read from the digits of the weeks: the gap between the last two weeks with a purchase, the longest break, the typical wait, and how long the customer has waited measured against it, which says whether they are "due". A model is given 55 numbers in all, called its **inputs**, in eight groups: how recently, how often, how much, the rhythm, more or less than before, the basket, the sales channel, and this time a year ago. | A model made of trees asks about one number at a time. It cannot easily ask "more than 2 pieces per shopping day?". Given that ratio as a number of its own, it can. Each of the 26 is worked out from the features of the same row and from nothing else, so none can look ahead. A ratio is a decimal number, but it is worked out from whole numbers in one fixed way, so it comes out the same on every build. Customers are never sorted or cut by it, only by the score. | Claude, the owner can change it |
| 26 Dec 2026 | **What is still not used.** Unchanged from step 2.1: no label for reduced prices, nothing from the customer file, not the time of the year of the week that is predicted, not which products were bought. | The owner asked for more features, and the reasons of step 2.1 still hold: the owner's decision on the price label after step 1.3, a customer file without dates, only one of each week of the year, and the products as the question of stage 4. How many different products a customer bought is counted. That does not say which. The owner can still change the last three. | Owner for the price label. Claude for the rest, the owner can change it |
| 26 Dec 2026 | **Two simple rules.** "Bought most often": the customer with the most weeks with a purchase in the last 52 weeks comes first, and among customers with equally many, the one who bought most recently. "Bought most recently": the customer with the fewest days since the last purchase comes first, and among equals, the one with the most weeks with a purchase. Customers who are still level stand in the order of their customer number, which says nothing about buying. | A marketing team can make both orders without a model, from two numbers it already has. The first look of step 2.1 had shown that both numbers sort customers well, over all 40 weeks, the selection and the judging weeks among them. That is common knowledge in retail, and the rules and the models both use it. | Claude, the owner can change it |
| 26 Dec 2026 | **The measure: buyers found in the top tenth.** For each week and each order, the customers stand in a line, best first, and the line is cut into 100 parts of equal size. The top tenth are the first ten parts. The measure is the share of the week's buyers with a score who stand in the top tenth. Customers with the same score stand in the order of their customer number. | It answers what a marketing team asks: if we can reach a tenth of our customers, how many of next week's buyers are among them? A tenth picked by chance would hold a tenth of the buyers. The share of right answers says nothing, as step 2.1 found. The design gives this measure as its example. | The design. Claude for the details |
| 26 Dec 2026 | **Buyers without a score are not counted in this step.** | They stand in no line, so they cannot change which order is better: counting them would lower every share of a week by the same factor. Whether the read-out of step 2.3 counts them stays the owner's open question. | Claude |
| 26 Dec 2026 | **Two more figures are shown and decide nothing.** The area under the curve: the chance that a buyer picked at random has a higher score than a customer picked at random who did not buy. One half is what chance gives. And the log loss: how far the chances that a model gives are from what happened, where smaller is better. A simple rule has no log loss, because it gives an order and no chance. | They are the usual figures for such models, and a reader who knows them will look for them. The top tenth decides, because that is what a marketing team can act on. | Claude |
| 26 Dec 2026 | **Thirteen candidates with fixed settings**, listed in the second table. Each kind has one plain setting. LightGBM, XGBoost and the neural network have a second one that learns more slowly or is larger. No setting is tuned. | Trying settings until a number looks good is one more way to fit a model to the weeks it is measured on. A plain and a larger setting show whether more of the same helps. | Claude, the owner can change it |
| 26 Dec 2026 | **Polynomial regression is built as a logistic regression with squares and products.** It gets the 55 inputs, the square of each of the 16 features of step 2.1 and the product of every two of them. That makes 136 more terms. | A polynomial regression draws a curve through numbers. Here the answer is yes or no, and the method for that is a logistic regression that is given the same squares and products. All 55 inputs would make 1,540 such terms. The 16 first features carry the plain facts, and 136 terms keep the model small. | Claude, the owner can change it |
| 26 Dec 2026 | **The regressions and the network get their inputs on one scale.** Each input is squeezed with a logarithm, then shifted and stretched so that its average is 0 and its spread is 1 over the rows the model learns from. The models made of trees get the inputs as they are. | A regression and a network add their inputs up, so an input counted in hundreds would drown one counted in single digits. Counts of purchases have a few very large values, and the logarithm pulls them in. A tree only asks "above or below", so the scale does not matter to it. The scale is measured on the rows a model learns from and never on the rows it is measured on. | Claude |
| 26 Dec 2026 | **The neural network is written out in NumPy**, in under 200 lines: layers of units with ReLU, dropout while it learns, and the method called Adam for the size of each step. It comes in two sizes. Each learns in 3 passes over the rows, 4,096 rows at a time. | The owner asked for a network with ReLU and dropout. The usual library for it, PyTorch, is large, and its standard package for Linux brings along the software for graphics cards, which no machine of this project has. A network of this size does not need it. Tests compare the directions it works out with directions measured by trying small changes. | Owner for the network. Claude for how |
| 26 Dec 2026 | **The methods of scikit-learn learn from 2,000,000 customer-weeks**, drawn by chance from the training weeks, the same rows for each of them: the two regressions, the two decision trees, the random forest and its gradient boosting. LightGBM, XGBoost and the network learn from every row. Every candidate is measured on every scored customer of the selection weeks. | These methods hold all their rows in memory at once. A machine of GitHub has 16 GB of memory, and on every row of 20 weeks the squares and products of the polynomial regression alone would not fit into that. One rule for all six keeps the list simple. The result table says how many rows each candidate learned from. | Claude, the owner can change it |
| 26 Dec 2026 | **Three blends.** The average of the best boosting model and the better network. The average of the three kinds of boosting: scikit-learn's, the best LightGBM and the better XGBoost. And the average of the best boosting model, the better network and the random forest. "Best" means: found the most buyers in the selection weeks. | The owner asked for ensembles. A random forest and boosting are ensembles of trees already. A blend is the simplest ensemble of whole models: models of different kinds make different mistakes. It has no settings and learns nothing, so all it takes from the selection weeks is the choice of its members. | Owner for ensembles. Claude for which |
| 26 Dec 2026 | **The best model** is the candidate, single model or blend, that finds the most buyers in the top tenth over the eight selection weeks together. If two are level, the one that stands earlier in the list wins. The list runs from simple to involved. A blend is the best one only if it finds at least one buyer more for every 1,000 buyers of those weeks than the best single model: a tenth of a percentage point. A simple rule cannot be the best model. It is what the best model is tried against. | "Best" is defined before any model is trained, by the same measure the verdict uses. A blend costs the work of all its members in every week of the replay, so it has to earn its place. | Claude, the owner can change it |
| 26 Dec 2026 | **The best model learns once more**, with the same settings, from all 28 weeks before the judging weeks: the training and the selection weeks together, from 25 Sep 2019 to 7 Apr 2020. A method of scikit-learn again learns from 2,000,000 rows drawn by chance, now from the 28 weeks. Then it gives a score to every scored customer of the twelve judging weeks. It is not trained again as the weeks go by. | The selection weeks are the newest weeks before the judging weeks, and a retailer would not leave them unused. Learning again changes the weights of the model, but not its kind or its settings, and those are what the selection weeks picked. One model for all twelve weeks is the simplest setting, and it can only cost the model something: in the last judging week, what it has learned is twelve weeks old. The features it is given are fresh in every week, as they are for the rules. | Claude, can be undone |
| 26 Dec 2026 | **The score** is the best model's estimate of the chance that the customer buys in the week, stored as a whole number of millionths. | A whole number sorts the same way on every build, which is the rule that step 1.3 found. | Claude, can be undone |
| 26 Dec 2026 | **The verdict.** The rule to beat is the one of the two simple rules that finds more buyers in the top tenth over the 12 judging weeks together. The best model beats it if two things are true. Over the 12 weeks together the model finds more buyers in its top tenth than that rule. And it finds more than that rule in at least 10 of the 12 weeks. Otherwise the page says that the model does not beat the simple rule. How large the difference is, is reported as it comes out. No size is called large enough in advance. | The design: every model is compared with a simple baseline, and a model that does not beat it is reported as such. The better of the two rules is picked on the judging weeks themselves, which gives the rule every advantage. If the model and the rule were equally good, ten or more of twelve weeks on one side would happen by chance about one time in fifty. | Claude, the owner can change it |
| 26 Dec 2026 | **Shown next to the verdict, and not part of it.** The whole comparison: every candidate, blend and rule on the selection weeks, the model as first designed among them. The same share for other cuts of the line in the judging weeks: the first 1, 2, 3, 4, 5, 10, 15, 20, 25, 30, 40 and 50 percent. The result without the judging weeks in which nothing was sold through sales channel 1. And what the best model leans on. | A reader should see what the wider comparison and the new features added, and what they did not. Three of the twelve judging weeks, from 8 to 28 Apr 2020, are weeks without sales through channel 1, and a result that rests on them has to say so. | Claude, can be undone |
| 26 Dec 2026 | **What the best model leans on is measured by shuffling.** The values of one input are shuffled among the customers of a week, so that each customer gets somebody else's value, and the buyers that the model no longer finds in its top tenth are counted. The same is done for each of the eight groups of inputs as a whole. It is measured on the selection weeks, with the best model as it stood in the comparison, on at most 1,000,000 customer-weeks. If there are more, every second, third or further customer is taken, by customer number. | It works the same way for every kind of model and for a blend, where each library's own figure would not. It counts found buyers, the measure of this step. Several inputs say similar things, so one of them can be shuffled with little loss while the group as a whole matters. That is why the groups are shuffled too. The judging weeks are not used for it. | Claude, can be undone |
| 26 Dec 2026 | **One run.** The comparison is run once on the full data. No rule, setting or week is changed because of a result. If a mistake is found afterwards, the fix and what it changed are written down below. If the job has to run again later, because its program, a library or the data it reads has changed, the page names the new run and this page says why. | The selection weeks are there to pick, once, and the judging weeks to judge, once. The fair test of the whole method stays the replay of the live weeks in step 2.3. | Claude |
| 26 Dec 2026 | **The same result on every run.** Everything that is drawn by chance starts from one fixed number, 20261226, the day these rules were written: the rows of the slower methods, the starting weights of the network, the units it switches off, the shuffling. LightGBM and XGBoost always work with four processor cores. A second run on the same kind of machine gives the same tables, and a test makes sure of that on made-up rows. Another kind of processor may change the last digits of a score. | A result that changes from run to run cannot be checked. The scores are stored, so the result tables of a build always come from the scores of one run. | Claude |
| 26 Dec 2026 | **Where it runs and what is stored.** A job on GitHub compares the models (`python -m retail.propensity.compare_models`). It reads the features and the answers of the 28 weeks, and the features of the judging weeks without their answers. It never reads a live week. It writes five tables into the dataset `ml`: `propensity_scores`, with one score for each scored customer and judging week, `propensity_scored_weeks`, which says for each scored week what the best model had learned from, `propensity_contest`, with every candidate, blend and rule in every selection week, `propensity_importance`, and `propensity_run`, which says what the run read and with which libraries. dbt then builds five small result tables in `reporting`: `propensity_contest`, `propensity_model`, `propensity_lift_weekly`, `propensity_lift` and `propensity_feature_importance`. How the best model and the rules did in the judging weeks is counted there, in SQL. The models themselves are not saved anywhere. The job's log shows counts and times. It shows nothing about how good a model is, and not which one is the best. | This is the design: the likely-buyer job writes `ml.propensity_scores`, and `reporting.propensity_lift` holds the read-out. Because the job never reads what happened in a judging week, it cannot fit itself to it, not even by mistake. A result becomes public through its table, after the checks on what may be printed. The scores of twelve weeks should take about 0.3 GiB of the 3.5 GiB of free storage that are left. | The design. Claude for the details |
| 26 Dec 2026 | **Who writes which dataset.** dbt builds `staging`, `marts` and `reporting`. The job writes `ml` and nothing else. dbt knows the five tables of `ml` as a source: it describes every column, checks the tables, and builds the result tables from them. So a build has three parts: dbt up to the features, then the job, then dbt for everything that needs the scores. | Rule 2 of the design keeps the SQL in dbt and hands off the tables. The design also has the likely-buyer job write `ml`. Letting a model learn is not SQL. | The design. Claude for the three parts |
| 26 Dec 2026 | **The job does nothing when nothing has changed.** It works out one short code from its own program and the versions of its libraries, and one from the features and the answers it would read. If both are the codes of the last run and all five tables are there, the stored tables are kept. | The checks on GitHub run on every change to the repository, and most changes do not touch the models. Without this, every change would train all models again on the sample, and every build of the full tables would be a second run of the comparison. | Claude |
| 26 Dec 2026 | **One new library.** XGBoost, as the package `xgboost-cpu`: XGBoost without the parts for graphics cards. scikit-learn and LightGBM were in the design already. | The owner asked for XGBoost. All three are free and run on GitHub's machines. | Owner |
| 26 Dec 2026 | **Checks.** On the real data, at every build, seven new ones. Every scored customer of a judging week has exactly one score, and nobody else has one: no live week and no earlier week. The best model had learned only from weeks before the ones it scored. The job counted the same customers and buyers in the selection weeks as the clean tables hold. The job, in Python, and dbt, in SQL, find the same buyers with the two simple rules in every selection week. The best model is the one that the written rule names. The result tables add up to each other. And the figures on what the model leans on fit together. On made-up rows: every result table is worked out a second time in plain Python. The job writes the same tables twice. It writes the same tables when everything it may not read is taken away: the live weeks and what happened in the judging weeks. And each new check fails when its rule is broken on purpose. | The comparison is only worth something if no model saw the weeks it is measured on, if every order is cut in the same way, and if the best model is named by the rule and by nothing else. | Claude |

**The candidates, in the order of the list.** "2,000,000 rows" means customer-weeks drawn by
chance from the weeks the candidate may learn from.

| | Candidate | Settings | Learns from |
| --- | --- | --- | --- |
| 1 | Logistic regression | The 55 inputs on one scale. The library's own setting for how freely the weights may grow. | 2,000,000 rows |
| 2 | Polynomial regression | The 55 inputs and the 136 squares and products of the 16 first features, on one scale. Otherwise as candidate 1. | 2,000,000 rows |
| 3 | Decision tree, 6 levels | Up to 6 questions in a row. A group at the end holds at least 500 customer-weeks. | 2,000,000 rows |
| 4 | Decision tree, 12 levels | Up to 12 questions in a row. Otherwise as candidate 3. | 2,000,000 rows |
| 5 | Random forest | 200 trees. Each is grown on a tenth of the rows, drawn by chance, and may choose among about 7 of the 55 inputs at each question. A group at the end holds at least 100 customer-weeks. | 2,000,000 rows |
| 6 | Gradient boosting, scikit-learn | 200 trees of up to 31 leaves, learning rate 0.1. A leaf holds at least 200 customer-weeks. | 2,000,000 rows |
| 7 | LightGBM, first 16 features | **The model as first designed**: only the 16 features of step 2.1. 100 trees of up to 31 leaves, learning rate 0.1, which are the library's own settings. A leaf holds at least 1,000 customer-weeks. | Every row |
| 8 | LightGBM, 100 trees | The settings of candidate 7 with all 55 inputs. | Every row |
| 9 | LightGBM, 500 trees | 500 trees of up to 63 leaves, learning rate 0.05. Each tree is grown on 80 percent of the rows and 80 percent of the inputs, drawn by chance. A leaf holds at least 1,000 customer-weeks. | Every row |
| 10 | XGBoost, 100 trees | 100 trees of up to 6 levels, learning rate 0.3, which are the library's own settings. | Every row |
| 11 | XGBoost, 500 trees | 500 trees of up to 6 levels, learning rate 0.05. Each tree is grown on 80 percent of the rows and 80 percent of the inputs. A leaf may not be too small (`min_child_weight` of 100). | Every row |
| 12 | Neural network, 2 layers | 64 and 32 units, dropout 0.1. Three passes over the rows, 4,096 rows at a time, Adam with a step size of 0.001. | Every row |
| 13 | Neural network, 3 layers | 256, 128 and 64 units, dropout 0.3. Otherwise as candidate 12. | Every row |
| 14 | Blend: boosting and network | The average of the best of candidates 6 to 11 and the better of candidates 12 and 13. | Nothing: it averages |
| 15 | Blend: three kinds of boosting | The average of candidate 6, the best of candidates 7 to 9 and the better of candidates 10 and 11. | Nothing: it averages |
| 16 | Blend: boosting, network, forest | The average of the best of candidates 6 to 11, the better of candidates 12 and 13, and candidate 5. | Nothing: it averages |

**What happened when the models were compared.** The rules above were pushed in
[this commit](https://github.com/msaiabhinav/Shopper-Recommendation/commit/1053e67876d41a7fe8102e21ffe94d86f06a4d89).
The job was first tried on a tenth of the customers, in
[these checks](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/51974164235).
Their log shows counts and times, and nobody looked at the result tables of the sample. Then
the models learned from the full data, on 26 Dec 2026, in
[this run](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/51977540086).
It ran on the commit with the rules itself: no commit lies between the rules and the run. The
job took 42 minutes, and every one of the 197 checks passed. No week, feature, candidate,
setting or rule was changed after the first numbers were seen.

**The best model beats the simple rule.** The best of the 13 models and 3 blends is "Neural
network, 3 layers". Over the 12 judging weeks together it found 34.2% of the buyers in its top
tenth of the customers, and the rule "Bought most often" found 33.0%. It found more than the
rule in 12 of the 12 weeks, and at least 10 were asked for. The lead is small: the model found
3.7% more buyers than the rule. The page on [the model comparison](model_comparison.md) has
the numbers. The decisions below were taken while that page was written.

| Date | Decision | Reason | By |
| --- | --- | --- | --- |
| 26 Dec 2026 | **A warning of scikit-learn changes nothing.** While the polynomial regression learned, the library printed a warning: its fast way of finding the weights could not go on, because some of the squares and products say nearly the same thing, and it switched to its general way by itself. The model came out, was measured like every other one, and stays in the comparison as it is. | The settings were fixed before the run, and no setting is changed because of what a run shows. The warning stands in the public log of the run. A polynomial regression with fewer terms, or with a firmer limit on its weights, would be a new candidate and a new comparison. | Claude |
| 26 Dec 2026 | **The best blend found more buyers than the best single model, and the single model is still the best one.** "Blend: boosting and network" found 79 more of the 446,991 buyers of the selection weeks than "Neural network, 3 layers". That is 0.2 more for every 1,000 buyers, and the rule asks for one. | The rule on blends was written down in advance and is applied as written. | The rule of 26 Dec 2026 |
| 26 Dec 2026 | **What the best model leans on was measured on one customer in eight** of the selection weeks, picked by customer number: 964,204 customer-weeks. | The selection weeks hold 7,717,312 customer-weeks, and the rule allows at most a million. Every eighth customer is the largest part within that limit. | The rule of 26 Dec 2026 |
| 26 Dec 2026 | **The page gives whole buyers next to the shares.** The table of the comparison has a column with the buyers that each candidate found, and the sentences about small differences count buyers. This was added after the result was known. It changes how figures are shown and changes no figure. | Seven candidates show the same share, 35.6%, when a share is rounded to a tenth of a percent. The shares alone could not show their order. | Claude, can be undone |
| 26 Dec 2026 | **The page sets the lead against the rule's own count as well**: 283,509 buyers found by the model where the rule found 273,336. This too was added after the result was known, and it is no part of the verdict. | A lead of 1.2 points can be read as large or as small. Set against what the rule finds without any model, a reader sees how much the model adds. | Claude, can be undone |
| 26 Dec 2026 | **The chart of the cuts says that the line was cut at 13 places.** Between two cuts the chart draws a straight line. | Nothing was measured between the cuts, and above 50 percent the next cut is the whole line. A reader should not take the straight piece for a measurement. | Claude, can be undone |

**Step 2.3: the replay of the live weeks.** The design treats the last 12 weeks of the data
as live weeks, from 1 Jul to 22 Sep 2020, and replays them: the model gives every customer a
score for a week from what was known before the week began, and only then is it counted who
bought. The design asks for a read-out in business terms, such as the share of next week's
buyers found among the tenth of the customers that the model puts first.

**Everything in the table below was written down on 26 Dec 2026, before the replay ran on
real data and before anything about a live week was looked at.** Until then the project knew
two things about those weeks. Step 1.2 had shown how much was sold in every week of the data
and how many customers bought. Step 2.1 had counted how many customers get a score in each
live week. The project did not know how many of the scored customers bought in a live week,
who they were, or how any score goes together with buying there. The job of step 2.2 never
read a live week.

| Date | Decision | Reason | By |
| --- | --- | --- | --- |
| 26 Dec 2026 | **The read-out shows both shares, all buyers first.** "Buyers found" is the number of a week's buyers who stand in the top tenth of the customers. The page gives it as a share of all customers who bought in the week, and next to it as a share of the buyers with a score, which is the measure of step 2.2. | The owner's answer of 26 Dec 2026 to the question that step 2.1 left open. All buyers is what a marketing team sees in its sales. The buyers with a score keep steps 2.2 and 2.3 comparable. The two differ by the buyers without a score: they are new, or back after more than a year, and no model that is built on purchases can find them. | Owner |
| 26 Dec 2026 | **What is replayed.** The 12 live weeks, in the order of time. Who gets a score in a week, and from which features, is what steps 2.1 and 2.2 laid down: every customer who bought in the 52 weeks before the week, and 55 inputs that use only purchases from before its first day. | Rule 4 of the design. Nothing about the target, the scored customers or the features is changed for the replay. | The design |
| 26 Dec 2026 | **Which model.** The best model of step 2.2, with the same settings: the one that the last run of the comparison named. The replay job reads the name from the tables of that run. It compares no models and tunes nothing. | The comparison picked the model on the selection weeks and judged it on the judging weeks. The live weeks pick nothing. | The rule of step 2.2 |
| 26 Dec 2026 | **What it learns from.** The model learns once more, from all 40 weeks before the live weeks: 25 Sep 2019 to 30 Jun 2020, the training, selection and judging weeks together. A method of scikit-learn would again learn from 2,000,000 rows drawn by chance, now from the 40 weeks. Then the model scores all twelve live weeks. It is not trained again as the weeks go by. | This is the setting of the judging weeks, moved forward by twelve weeks, so the two results can be set side by side. A retailer would not leave the newest twelve weeks unused. One model for all twelve weeks is the simplest setting, and it can only cost the model something: in the last live week, what it has learned is twelve weeks old. The features are fresh in every week. Training again every week is what a retailer might do later. It would be twelve trainings and one more thing to test. | Claude, the owner can change it |
| 26 Dec 2026 | **A score first, then what happened.** The job reads the features of the live weeks without the answers and gives every scored customer a score. It works out a short code from all the scores. Only then does it read who bought in the live weeks. All twelve weeks are scored before the first answer is read. | Rule 3 of the design. The model is not trained again, so what happened in one live week can reach a later score only through the features, and a feature of a week holds nothing from its first day on. One test takes the answers of the live weeks away, another one turns them round, and the scores have to come out the same. | The design. Claude for how |
| 26 Dec 2026 | **The lines and the top tenth are those of step 2.2.** In each week the scored customers stand in a line, best first, in three ways: by the score of the model, by "Bought most often" and by "Bought most recently". The line is cut into 100 equal parts, and the top tenth are the first ten. Customers with the same score stand in the order of their customer number. The score is a whole number of millionths. | One measure for both steps. | The rule of step 2.2 |
| 26 Dec 2026 | **The verdict: does the result of step 2.2 hold on weeks that nothing has looked at?** The rule to beat is the one of the two simple rules that finds more buyers in the top tenth over the 12 live weeks together. The model holds up if two things are true. Over the 12 live weeks together it finds more buyers in its top tenth than that rule. And it finds more than that rule in at least 10 of the 12 weeks. Otherwise the page says that the model did not hold up in the replay. How large the difference is, is reported as it comes out. No size is called large enough in advance. | These are the two conditions of step 2.2, so "holds up" means that what the judging weeks said is true of the live weeks as well. The verdict counts buyers, and a count of buyers is the same whichever way a share is stated. So it does not depend on the choice between all buyers and buyers with a score. The better rule is again picked on the weeks themselves, which gives the rule every advantage. | Claude, the owner can change it |
| 26 Dec 2026 | **The read-out in business terms**, shown next to the verdict and not part of it. One: of the customers in the model's top tenth, how many bought in the week, next to how many of all scored customers did. Two: which share of all the pieces sold in the week, and of all that was spent in it, the customers of the top tenth bought. "All" means every customer, with or without a score. Three: the forecast. The scores of a week, added up, are the number of buyers that the model expects among the scored customers, and that number is set against the number who bought. Four: the buyers without a score in each live week. Five: the judging weeks of step 2.2 next to the live weeks, by the share of the buyers with a score. | The design asks for business terms. A marketing team asks how many of the customers it reaches will buy, how much of the week's sales they stand for, and whether the expected number of buyers can be planned with. The page of step 2.2 said that it could not tell whether the chances themselves are right, and the forecast shows it. Sales are given as shares, never in a currency. | The design. Claude for which |
| 26 Dec 2026 | **One run, after a trial on a tenth of the customers.** GitHub's checks first run the replay on the sample, to see that the job works. Their log shows counts and times, the check of the result tables prints no number, and nobody looks at the tables of the sample. Then the replay is run once on the full data. No rule is changed because of a result. If a mistake is found afterwards, the fix and what it changed are written down below. If the job has to run again later, because its program, a library, the data or the best model of the comparison has changed, the page names the new run and this page says why. | The live weeks can be seen for the first time only once. | Claude |
| 26 Dec 2026 | **The same result on every run.** Everything that is drawn by chance starts from the fixed number of step 2.2, 20261226. A second run on the same kind of machine gives the same tables, and a test makes sure of that on made-up rows. | A result that changes from run to run cannot be checked. The scores are stored, so the result tables of a build always come from the scores of one run. | The rule of step 2.2 |
| 26 Dec 2026 | **Where it runs and what is stored.** A second job on GitHub replays the weeks (`python -m retail.replay.live_weeks`). It reads the features and the answers of the 40 weeks, the features of the live weeks, and the two tables in which the comparison names its best model. After the scores are fixed, it reads the answers of the live weeks and how many customers bought in each of them. It writes three tables into the dataset `ml`. `replay_scores` has one score for each scored customer and live week. `evaluation_weekly` is the table that the design names: for each live week and each of the three lines it holds the customers, the buyers and the buyers in the top tenth, as the job counted them. `replay_run` says what the model learned from and with which libraries. dbt then builds two small result tables in `reporting`, `replay_weekly` and `replay_model`, and everything on the page is counted there, in SQL. The model itself is not saved anywhere. The job's log shows counts and times, and nothing about how good the model is. | The design has a replay runner that writes `ml.evaluation_weekly`. The scores get a table of their own, because the comparison job replaces `propensity_scores` whenever it runs. Counting in two places, in Python and in SQL, gives the main figure of this stage a second calculation on the real data. The scores of twelve weeks should take about 0.3 GiB of the 3.2 GiB of free storage that are left. | The design. Claude for the details |
| 26 Dec 2026 | **The table that remembers the current week comes later.** The design has a table `ops.replay_state`, which says which week is the current one. Step 2.3 replays all twelve weeks in one run and needs no such table. | It belongs to the weekly job of step 6.1. That job moves forward one week of history per real week, so it has to remember where it stands. | Claude |
| 26 Dec 2026 | **A build has four parts.** dbt up to the features, then the comparison of the models, then the replay, then dbt for everything that needs the scores. | The replay needs the best model that the comparison names, and the result tables need the scores of both jobs. | Claude |
| 26 Dec 2026 | **The replay job does nothing when nothing has changed.** It works out one short code from its own program and the versions of the libraries, and one from the features of all 52 weeks, the answers of the 40 weeks and what the last run of the comparison wrote about itself. If both are the codes of the last run and all three tables are there, the stored tables are kept. The answers of the live weeks are no part of the second code: they decide no score, and the job reads them only after the scores are fixed. | The reason of step 2.2: most changes to the repository do not touch the models, and a build of the full tables must not be a second replay. If the answers of a live week ever changed while the scores stayed, the check that compares the job's counts with the SQL would fail, and the job would be started again by hand. | Claude |
| 26 Dec 2026 | **What the pages of steps 2.1 and 2.2 keep.** `target_weekly` still leaves the columns about what happened in a live week empty, and the pages of steps 2.1 and 2.2 stay as they are. The live weeks are shown on the page of this step only. | Those pages describe how the model was built, and it was built without the live weeks. | Claude |
| 26 Dec 2026 | **Checks.** On the real data, at every build, four new longer ones. Every scored customer of a live week has exactly one score, and nobody else has one. The model learned from exactly the 40 weeks before the live weeks, and it is the one that the comparison named. The job, in Python, and dbt, in SQL, count the same customers, the same buyers and the same buyers in the top tenth, for each of the three lines in every live week. And the result tables add up to each other and to the weekly sales of step 1.2. On made-up rows: every table of the job and both result tables are worked out a second time in plain Python. The job writes the same tables twice. The scores stay the same when the answers of the live weeks are taken away or turned round. And each new check fails when its rule is broken on purpose. | The replay is only worth something if no score saw what happened, and if every figure on the page can be traced back to the purchases. | Claude |

**What happened in the replay.** The rules above were pushed in
[this commit](https://github.com/msaiabhinav/Shopper-Recommendation/commit/101cc8c6b871d689d34647ae8b23b748a5a0a809),
together with the code of the job. The job was first tried on a tenth of the customers, in
[these checks](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52001105199).
Their log shows counts and times, and nobody looked at the result tables of the sample. Then
the replay ran once on the full data, on 26 Dec 2026, in
[this run](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52002484830).
It ran on the commit with the rules itself: no commit lies between the rules and the run. The
job took 27 minutes, and every one of the 234 checks passed. While it ran, the code that
writes the page was pushed, with a sentence for either outcome, in
[this commit](https://github.com/msaiabhinav/Shopper-Recommendation/commit/168e84f432b039ac0833d3731d7b331d17c0e206).
That was before any result was printed. No week, feature, model, setting or rule was changed
after the first numbers were seen.

**The model holds up in the replay.** Over the 12 live weeks together the model, "Neural
network, 3 layers", found 31.9% of all buyers in its top tenth of the customers, and the rule
"Bought most often" found 31.1%. Counted among the buyers with a score, which is the measure
of step 2.2, that is 35.4% for the model and 34.5% for the rule. It found more than the rule
in 12 of the 12 weeks, and at least 10 were asked for. The lead is small, as it was in
step 2.2: the model found 2.6% more buyers than the rule. The page on [the replay](replay.md)
has the numbers. What follows was decided or changed after the tables of the replay had been
printed.

| Date | Decision | Reason | By |
| --- | --- | --- | --- |
| 26 Dec 2026 | **One limit in the code of the page was set right. No figure changed.** Before the page writes a sentence, it makes sure that the tables support it. One of these tests compares the spend of each live week in the table of the replay with the spend that step 1.2 counted for the same week. It allowed a difference of a billionth of the spend, and the page stopped there before it was written for the first time. The limit is now the one of the check in dbt, which was pushed with the rules: a billionth of a price unit for each piece sold. | The replay adds the spend up from prices rounded to a billionth of a price unit, so that the sum comes out the same at every build. Step 1.2 adds up the prices as they are. The two sums of a week differed by about two parts in a billion, which is what the rounding explains. The check in dbt had the right limit and passed on the full data. The made-up prices of the tests are round numbers, so the tests had not shown the mistake. A new test makes the two sums differ by rounding. The buyers and the pieces of every week were the same in both tables. | Claude |
| 26 Dec 2026 | **Nothing else on the page was changed after the result was known:** no sentence and no chart. The four charts were looked at with the real numbers and left as they were drawn. One paragraph of the page was added after the commit with its code: the one that names that commit. It was written before the tables were printed. | The code of the page was pushed before any result was printed, so that no sentence could be bent to suit the result. A commit cannot name itself, so the paragraph about it had to come later. | Claude |
| 26 Dec 2026 | **The pages of steps 2.1 and 2.2 name the page of the replay** where they say what comes next. They still show nothing about what happened in a live week. | A reader of those pages should find the page of the step that they announce. The two sentences name the page and no result, and they were written before the tables of the replay were printed. | Claude, can be undone |
| 26 Dec 2026 | **The live weeks have been seen now.** From here on they are weeks like the judging weeks: a later change to the model can be tried on them, but they are no longer weeks that nothing has looked at. | A set of weeks can be seen for the first time only once. Whoever changes the model after this page and tries it on the same weeks again has chosen with those weeks in view. The data ends with them, so a new untouched test would need new data. | Claude |

### During stage 2B

Stage 2B asks who the customers are. The owner put it in front of the discount question on
26 Dec 2026, after stage 2, and changed the tool of the dashboard on the same day. The rules
of each step of the stage are added here before its tables are built from the full data.

| Date | Decision | Reason | By |
| --- | --- | --- | --- |
| 26 Dec 2026 | **The customers come first.** Before the discount question, the customers are identified and understood. A new stage 2B stands in front of stage 3. | The owner's words: first the identification and understanding of the customers, then anything else. | Owner |
| 26 Dec 2026 | Stage 2B has three steps. 2B.1: plain groups of customers by rules that are written down before any result, and a profile of each group. 2B.2: how customers move between the groups over a year. 2B.3, only if the owner asks for it: groups found by a model, compared with the rule groups. | This is how the owner's few words were read. The owner was told the reading on the same day. Groups by plain rules come first because a marketing team can read why a customer is in a group, and because a model's groups need a simple yardstick to be compared with. | Claude, the owner can change it |
| 26 Dec 2026 | **The question of the discount experiment is put aside.** Nothing is chosen in place of the coupon test, and no file is fetched for the discount question. The two cards that asked the owner were taken back. | The owner answered the question with the words of the first line, and with the words that no e-mails are to be sent. The question had named the replacement "the Hillstrom e-mail test", which can be read as sending e-mails. It is a public file from 2008 about a past test of marketing e-mails, and the project never sends anything to anybody. The question is asked again in those words when stage 3 is due. | Owner |
| 26 Dec 2026 | **The dashboard is built in Power BI, connected to BigQuery.** It takes the place of the Streamlit app as the thing people open. | The owner's decision. | Owner |
| 26 Dec 2026 | The rules on what is public hold for the Power BI dashboard as they stand. It reads only `reporting` and `ml`, shows results only, and carries the label of a personal project on its first page. | A dashboard file holds the data it has loaded, and whoever gets the file gets that data. Rule 7.B of H&M's rules forbids passing the data on. So the dashboard loads the small tables of totals and never the purchases. | Claude |
| 26 Dec 2026 | What the change means for the other parts of the app is decided before stage 5: where the customer look-up, the ask-the-data assistant and the weekly briefs live, how the dashboard is shown in public, how it signs in to BigQuery, and how the numbers on screen are checked. Nothing is built for them before that. | None of it is needed before stage 5. Each point rests on facts about Power BI that are read from Microsoft's own pages at that time, because such facts change. | Claude, the owner decides before stage 5 |

**Step 2B.1: groups of customers by plain rules, and a profile of each group.** A marketing
team cannot speak to 1.4 million customers one by one. It speaks to groups: the customers who
buy all the time, the ones who have just arrived, the ones who are slipping away. This step
sorts every customer into one such group by rules that anyone can read, and then describes
each group.

**Everything below was written down on 26 Dec 2026, before the tables of this step were built
from the full data for the first time.** Until then the project knew what the earlier steps
had counted: how many customers bought in each week, how soon a customer comes back, that half
of the spend comes from the best tenth of the customers, how many customers were kept, lost
and new from the first year to the second, what each age group bought, and how the days since
the last purchase and the number of weeks with a purchase go together with buying in the
following week. It had not counted how many customers fall into each of the groups below, what
a group bought, who is in it or what it did afterwards.

| Date | Decision | Reason | By |
| --- | --- | --- | --- |
| 26 Dec 2026 | **The day of the groups is 1 Jul 2020.** Every customer of the customer file gets exactly one group, as the retailer would have seen them on that morning. It is the cut-off date of the groups: a group is worked out from purchases up to 30 Jun 2020 and from nothing after. | Rule 3 of the design. The day is the first day of the first live week. Twelve weeks of data follow it, so the page can say what each group did next. And the replay of step 2.3 gave every scored customer a score for that week, so the page can say what the model thinks of each group. | Claude, the owner can change it |
| 26 Dec 2026 | **The rules of the groups.** "The last 52 weeks" are the 52 weeks before the cut-off date, 3 Jul 2019 to 30 Jun 2020. The last 26 and the last 13 weeks are counted back from the same day. A week runs from Wednesday to Tuesday, as everywhere in the project. The first rule that fits gives the group. **No purchase yet:** no purchase before the cut-off date. **Gone:** bought before, but not in the last 52 weeks. **Slipping away:** bought in the last 52 weeks, but not in the last 26. **New:** every purchase of the last 52 weeks was in the last 13 weeks, and there is none before the 52 weeks. **Back:** every purchase of the last 52 weeks was in the last 13 weeks, and the customer had bought before the 52 weeks. **Frequent:** bought in 12 or more of the last 52 weeks. **Regular:** bought in 4 to 11 of them. **Occasional:** bought in 1 to 3 of them. | The rules follow the life of a customer: arriving, buying more or less often, slipping away, gone. Each one can be read by a marketing team without a formula, and each is counted in whole weeks from the features of stage 2, so a customer gets the same group on every build. | Claude, the owner can change it |
| 26 Dec 2026 | **The limits are round numbers of the calendar,** set before any group was counted. 12 weeks out of 52 is about once a month. 4 weeks is about once a quarter. 26 weeks is half a year, and 13 weeks is a quarter. | A limit that is tuned until the groups look good describes the tuning. Round numbers can be explained to anyone. | Claude, the owner can change it |
| 26 Dec 2026 | **How often counts, not how much.** A customer is Frequent, Regular or Occasional by the number of weeks with a purchase, not by the pieces or the spend. The profile then says how much each group bought and spent. The group that was called "best" when the plan was shown to the owner is named Frequent, after what its rule counts. | Weeks with a purchase are a whole number that cannot be tied, and step 2.2 found that how often a customer bought is what the model leans on most. Whether the most frequent customers are also the ones who spend the most is a result of this step, not a rule of it. | Claude, the owner can change it |
| 26 Dec 2026 | **What "New" and "Gone" can mean in this data.** The purchases start on 20 Sep 2018. So a New customer has not bought for at least 18 months before their first purchase, and may have bought before that. A Gone customer bought between 20 Sep 2018 and 2 Jul 2019 and not since. Somebody who had stopped buying before the data starts is not in the customer file as a buyer at all. | The data cannot say more, and the page says so next to the groups. | The data |
| 26 Dec 2026 | **The profile has five read-outs,** and no others are added after the result is known. One: the size and the worth of each group. How many customers it has, how many pieces they bought and what they spent in the last 52 weeks, as shares of all customers and of all sales, in how many weeks they bought, the average price of a piece set against the average of all pieces, which share of their pieces came through sales channel 2, and how many of them get the fashion news. Two: what each group did next. The share of its customers who bought at least once in the 12 weeks from the cut-off date, 1 Jul to 22 Sep 2020, and its share of the pieces sold in those weeks. Three: who is in each group, by the age groups of step 1.2. Four: what each group buys. The pieces of the last 52 weeks by index group, such as ladieswear or menswear. Five: what the model thinks of each group. For the week of 1 Jul 2020: how many customers of the group have a score, how many stand in the top tenth of the model and in the top tenth of the rule "Bought most often", how many buyers the model expected in the group, and how many bought. | These five answer the questions a marketing team asks about a group: how big, how valuable, who, what do they buy, what will they do. Read-outs two and five use the weeks after the cut-off date, which is the project's way of testing anything: on later weeks. | Claude, the owner can change it |
| 26 Dec 2026 | **The check: do the groups tell the customers apart?** They do if the share of customers who buy in the 12 weeks after the cut-off date falls from group to group in this order: Frequent, Regular, Occasional, Slipping away, Gone. Each share has to be lower than the one before it. New and Back have no place that is set in advance. If the order does not hold, the page says that the groups do not tell the customers apart. | Groups that are drawn from past purchases are worth having only if they differ in what the customers do afterwards. The order is the one the rules were written for. How large the differences are is reported as it comes out, and no size is called large enough in advance. | Claude |
| 26 Dec 2026 | **What a group is not built from:** the customer file (age, club status, fashion news, postal code), the products, the prices, and any label for reduced prices. Age and fashion news describe a group afterwards. The club status is left out of the profile, because nearly every customer has the same one. | The groups should rest on what a customer did, which is what the rest of the project rests on. The owner's decision on labels for reduced prices stands. | Claude, the owner can change it |
| 26 Dec 2026 | **Where the groups are stored.** `dim_customer_groups` in `marts` has one row per customer of the customer file: the group and the counts that gave it. Four small result tables in `reporting` hold the profile: `customer_groups`, `customer_groups_by_age_group`, `customer_groups_by_index_group` and `customer_groups_and_the_model`. Only those four are public. A count of 1 to 9 customers is left empty in them, together with the figures that rest on it. A group without any customer keeps its row, with a count of nobody. | The table of customers is what the retailer's team would work with, and it names nobody: a customer is a number in it. Everything public shows totals only. | Claude |
| 26 Dec 2026 | **How the groups are checked.** Six checks run at every build. One works every customer's group out a second time, straight from the customer-weeks and not from the features, and reads only purchases from before the day of the groups. One makes sure that every customer of the file is in exactly one group. One counts every figure of the groups a second time and compares the pieces with the weekly sales of step 1.2. Two make sure that the age groups and the index groups add up to the groups, and to the table of question 7. One puts the customers in line by their scores once more and compares the groups with the replay of step 2.3. With the short checks next to the columns that makes 40 new checks, 274 in all. | The way of the earlier steps: a figure that is counted in two ways and comes out the same is likely to be right, and a table that looked ahead would not pass. | Claude |
| 26 Dec 2026 | **How the rules are tested before any real data is used.** Made-up customers buy on days that sit on each side of every limit, and each has the group written next to them in the test. Every table of the step is worked out a second time in plain Python. Every purchase from the day of the groups on is removed, and no group may change. A copy of the table is made to look ahead on purpose, and the tests have to notice. Each of the six checks is made to fail once (`tests/test_customer_groups.py`, `tests/test_clean_tables.py`). | Rule 3 of the design, and the way of step 2.1. The made-up rows feed no result. | Claude |
| 26 Dec 2026 | **What the owner can change:** the day of the groups, the four limits, the names, whether New and Back are one group, and what the profile shows. Each change is a new build with new figures, written down here before it is looked at. | These are choices of meaning, not of method. | Owner |
| 26 Dec 2026 | **One build, after a trial on a tenth of the customers.** GitHub's checks first build the tables on the sample, to see that the SQL works. Their log shows counts, the check of the result tables prints no number, and nobody looks at the tables of the sample. Then the tables are built once from the full data. No rule is changed because of a result. If a mistake is found afterwards, the fix and what it changed are written down below. | The way of steps 1.3 to 2.3. | Claude |

**What happened when the groups were counted.** The rules above were pushed in
[this commit](https://github.com/msaiabhinav/Shopper-Recommendation/commit/306b776ce479a5ee0391a65eec3de2ecb15bd411),
together with the SQL of the groups and its tests. The tables were first built on a tenth of
the customers, in
[these checks](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52031254641).
Their log shows counts only, and nobody looked at the tables of the sample. Then the tables
were built once from the full data, on 26 Dec 2026, in
[this run](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52032611694).
It ran on the commit with the rules itself: no commit lies between the rules and the run.
Every one of the 274 checks passed, among them the six that count the groups a second time.
The likely-buyer job and the replay found that nothing had changed and kept their stored
tables: no model learned again, and no live week was replayed again. After that build the
code that writes the page was pushed, with a sentence for either outcome of the check, in
[this commit](https://github.com/msaiabhinav/Shopper-Recommendation/commit/2794315ef7fbce25bb8b3c1fc77851eb660a6485).
Only then were the tables printed, in
[this run](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52036393826).
No rule, limit, read-out or check was changed after the first numbers were seen.

**The groups tell the customers apart.** The share of customers who bought in the 12 weeks
from the day of the groups falls from group to group in the order that was set in advance:
Frequent 92.9%, Regular 66.7%, Occasional 31.0%, Slipping away 18.7%, Gone 6.5%. The page on
[the customer groups](customer_groups.md) has the numbers. What follows was decided or changed
after the tables of the groups had been printed.

| Date | Decision | Reason | By |
| --- | --- | --- | --- |
| 26 Dec 2026 | **The page says how to read the group "No purchase yet".** Of the 73,774 customers of that group, 64,075 bought in the 12 weeks afterwards, which is 86.9%. That is no finding about customers who have not bought yet. The customer file is one list for the whole time of the data, so it also holds everybody who first bought after the day of the groups. A customer of the file without a purchase before that day either bought afterwards or has no purchase in the data at all, like the other 9,699. The page now says so in three places: where the groups are explained, under the table of what each group did next, and in the list of what the page cannot say. The chart of that part has a line of words under its bars. | The rule of the group was written before any group was counted, and it stays: every customer of the file gets a group. But the first reading of the real page showed a share that looks like a finding and is none. A reader could take it to mean that nearly everybody who has not bought yet buys within twelve weeks. This share says how the file is made up. The check does not ask about that group, so the verdict does not rest on it. Step 2B.2 follows customers from one day to a later one and has to keep this in mind for its own rules. | Claude |
| 26 Dec 2026 | **A count that is not shown counts as smaller than a count of ten or more.** The page lists the groups of which the model's top tenth holds more customers than the rule's. The code left a group out whenever one of its two counts was not shown. In the real tables the rule's top tenth holds 1 to 9 New customers and 1 to 9 Back customers, and the model's holds 1,839 and 845. So New and Back were missing from the list, though the tables show that they belong on it. The sentence names them now. | A count that is not shown stands for 1 to 9 customers, so a count of ten or more is larger than it. The mistake was in the code of the page, not in a table: no figure changed. The tests had not tried a count that is left out under the rule and shown under the model. A new test does. | Claude |
| 26 Dec 2026 | **The words for readers who cannot see the last chart name the rule once.** They read: the rule ""Bought most often", the customers with the most weeks with a purchase first". Now they read: the rule "Bought most often". | A slip in the code of the page. In one place the name of the rule had been swapped for a longer phrase, shortly before the code was pushed. No test looked for doubled quotation marks. One does now. | Claude |
| 26 Dec 2026 | **"Not shown" is explained where it stands.** Under a table in which a figure is not shown, a line says that such a figure rests on a count of 1 to 9 customers. The charts of bars say the same under their bars when a share is left out. The two grids already had such a line. | The first real page showed "not shown" in one table and in one chart, and a reader had to look for the reason on another page. The rule itself is the one of step 1.2 and did not change. | Claude |
| 26 Dec 2026 | **The page makes sure that the data ends with the 12 weeks afterwards.** Before it is written, it compares the last week of the weekly sales of step 1.2 with the last of those 12 weeks, and stops if they differ. | The new sentence about customers with no purchase in the data at all is true only then. Every sentence of the page has such a test in front of it. | Claude |
| 26 Dec 2026 | **One paragraph was added to the page after the commit with its code: the one that names that commit.** It was written after the tables had been printed, and it says that it was added afterwards. | A commit cannot name itself. The paragraph holds no figure and no word about the result. | Claude |
| 26 Dec 2026 | **Nothing else on the page was changed after the result was known:** no rule, limit, read-out or check, no other sentence and no figure. All five charts were looked at with the real numbers. Three were left as they were drawn, and two got the line of words that is named above. | The code of the page was pushed before any result was printed, so that no sentence could be bent to suit the result. Each mend above makes the page say what the tables hold, and none makes a result look better or worse. Tests hold each mend in place (`tests/test_groups_page.py`). | Claude |
| 26 Dec 2026 | **Two small numbers can be worked out from the public tables, though no table shows them.** The rule on small groups leaves a count of 1 to 9 customers empty, and every count in the four tables is nobody or at least ten. But a table that shows the size of a group, and next to it nearly all of its customers, gives away how many are missing to anyone who subtracts. That happens once: almost every Frequent customer bought a piece of the largest index group. And where two counts of one column are left empty, their sum follows from the total of the column, though neither count alone. That happens once as well, in the rule's top tenth. Neither number is written on any page, and the rule stays as step 1.2 set it and as the checks test it. | The rule and the SQL were pushed before any group was counted, and a change to them now would be a change after the result. The two numbers name nobody. One says how many customers of a large group did not buy from one index group, and the other how many customers of two groups together a simple rule put first. A stricter rule, which leaves a second figure empty on purpose so that nothing can be worked out, is written down in [the list of improvements](improvements.md). The owner was told on the same day and decides. | Claude, the owner can change it |
| 26 Dec 2026 | **The older pages were written again, and only the run they name changed.** A page names the run that printed its tables, so all five were written again from the new print. Of the 30 older tables, 18 came out the same in every digit, and 12 the same but for the last digits of sums of decimal numbers. No count changed. | The way of the earlier steps: one print saves all tables, so that every page reads tables of the same build. BigQuery adds decimal numbers in another order on every build, which is why nothing is ever sorted or cut by such a sum. | Claude |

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

Since 26 Dec 2026 the dashboard is built in Power BI. These facts matter again only if a part
of the app stays in Streamlit, which is decided before stage 5.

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
| Choose the real experiment that proves the discount method: the Hillstrom e-mail test, with a job on GitHub that fetches its file from its author's site, or another real random discount test that is looked for first. The owner put the question aside on 26 Dec 2026. | Owner decides | After stage 2B, before step 3.1 |
| Where the customer look-up, the ask-the-data assistant and the weekly briefs live, now that the dashboard is built in Power BI. How the dashboard is shown in public, and how it signs in to BigQuery. | Owner decides | Before stage 5 |
| Confirm that the billing overview says "Free Trial account" | Owner | Any time |
| Activate the full Google Cloud account, then set the daily limit on queries | Owner | Before about 24 Mar 2027 |
| The budget alert at $1 ([setup.md](setup.md), step 8) | Owner, optional | Any time |
| What the sales channels 1 and 2 mean. No source that could be opened says it. The competition's pages on Kaggle may. Step 1.2 kept the names 1 and 2. | Owner, signed in to Kaggle | Before a result names the channels |
| Swap one of the ten business questions of step 1.2 for another, if another matters more | Owner | Any time |
| What takes the place of the markdown habit of step 3.3, now that the markdown check of step 1.3 said "no": nothing, or a narrower label as a second attempt. On 25 Dec 2026 the owner chose to decide it when stage 3 is reached | Owner decides | Before step 3.3 |
