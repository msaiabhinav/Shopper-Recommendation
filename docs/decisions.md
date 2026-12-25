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
  have to run.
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
these choices changes a result, and each can be undone by changing one SQL file and building
the tables again.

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
  rest on those weeks say so.

## Open, and not part of the design

| What | Who | When |
| --- | --- | --- |
| Confirm the switch from the coupon test to the Hillstrom e-mail test, and allow a job on GitHub to fetch that test's file from its author's site. | Owner decides | Before step 3.1 |
| Confirm that the billing overview says "Free Trial account" | Owner | Any time |
| Activate the full Google Cloud account, then set the daily limit on queries | Owner | Before about 24 Mar 2027 |
| The budget alert at $1 ([setup.md](setup.md), step 8) | Owner, optional | Any time |
| What the sales channels 1 and 2 mean. No source that could be opened says it. The competition's pages on Kaggle may. | Owner, signed in to Kaggle | Before step 1.2 names the channels |
