# Walkthrough of stage 0: the setup

Stage 0 produced no result about customers. It made sure that results can be trusted later:
the accounts work, the data is complete, the rules of the data are known, and the plan is fixed.
The design calls this stage the gate, because nothing else starts before it is passed.

This page tells what was done, in the order it happened, and what it means.

## The four steps

| Step | What it was | Finished |
| --- | --- | --- |
| 0.1 | The repository: folders, rules for the work, and checks that run on every change | 24 Dec 2026 |
| 0.2 | Accounts and keys: Kaggle for the data, Google Cloud for the warehouse | 24 Dec 2026 |
| 0.3 | The raw data loaded into the warehouse and counted | 24 Dec 2026 |
| 0.4 | Facts confirmed, the data described, the design frozen | 25 Dec 2026 |

## What exists now

**A public repository.** It holds code and pages, never data and never keys. A test runs on
every change and fails if a file looks like raw data or like a key.

**Two keys, stored as secrets on GitHub.** A key is a long secret text that lets a program act
for an account. One key downloads the H&M files from Kaggle. The other lets the jobs create
tables and run queries in BigQuery. Nobody can read a secret back, and GitHub hides it in the
logs. [setup.md](../setup.md) says where each one is stored.

**A warehouse with the raw data.** A warehouse is a database built for analysing large tables.
This project uses Google BigQuery. It now holds three tables, exactly as H&M published them:

| Table | Rows |
| --- | ---: |
| Purchases | 31,788,324 |
| Customers | 1,371,980 |
| Products | 105,542 |

A second copy holds about one customer in ten. It is called the sample, and it exists so that
the checks on every change are quick and read little data. No result ever comes from it.

**Jobs on GitHub.** A job is a list of steps that GitHub runs on its own machines.

| Job | When it runs | What it does |
| --- | --- | --- |
| Checks | On every change | Code style, the small tests of the code, and the data checks on the sample in BigQuery |
| Check access | When started by hand | Tests that both keys work and that billing is switched on |
| Load raw data | When started by hand | Downloads the three files, loads them and counts them |
| Describe raw data | When started by hand | Asks the tables eight sets of questions and prints the totals |
| Check the coupon test | Twice on 25 Dec 2026, started by hand. Both runs stopped at the download | Was written to download the coupon test's files, count its groups and compare them with the authors' figures. The files are no longer public |

**Five pages that explain the project.** [design.md](../design.md) is the plan.
[decisions.md](../decisions.md) says what was decided and why. [data_card.md](../data_card.md)
describes the data. [setup.md](../setup.md) covers accounts, keys and billing.
[raw_data.md](../raw_data.md) covers the load and the counts.

## See it yourself

- **The jobs.** Open the [Actions tab](https://github.com/msaiabhinav/Shopper-Recommendation/actions).
  A green tick is a run that passed. Click a run to see its steps and its summary.
- **The facts about the data.** Open
  [this run of "Describe raw data"](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/51805102935).
  The tables on that page are the source of every figure in the data card.
- **The tables.** Open [BigQuery](https://console.cloud.google.com/bigquery), pick the project
  and open the dataset `raw`. The tab **Details** of a table shows its rows and its size.

## How the load was checked

A count that nobody checks is worth little. So for every table four numbers have to be equal:
the rows in the file from Kaggle, the rows BigQuery says it loaded, the rows counted in the
finished table, and the figure that other people have published for the same file. All four
are equal for all three tables.

Then eleven data checks run. Every customer and every product has an id, and no id appears
twice. Every purchase has a day, a customer, a product, a price and a sales channel. Every
purchase belongs to a customer and a product that exist. All eleven pass.

## Five things the data taught us

1. **One row is one piece of clothing, not one basket.** Two equal rows mean that the customer
   bought two. An analyst who "removes duplicates" here would delete almost 3 million real
   purchases.
2. **Most customers buy rarely.** Half of them shopped on three days or fewer in two years. One
   in three shopped on a single day. A model has little to learn from such a customer, and that
   shapes what "likely to buy" can mean.
3. **The price is not money.** H&M scaled the prices and named no currency. Results can compare
   sales, as shares or against another week. They cannot be given in dollars.
4. **The data holds purchases and nothing else.** No browsing, no discounts, no returns. So the
   project never claims to know what a customer looked at, and it needs a second data set for
   the discount question.
5. **Spring 2020 looks different.** In April 2020 every purchase came through one of the two
   sales channels. Results that rest on those weeks need a second look.

[data_card.md](../data_card.md) has all of it, with the numbers.

## What was decided

- **H&M's data stays.** Its rules allow non-commercial use for education, and this is a personal
  learning project that sells nothing. The same rules forbid passing the data on. So everything
  public shows results only, never the data itself.
- **The discount answer is yes or no.** For each customer the tool says "give a discount" or
  "no discount needed". It never names a percentage.
- **The app is an internal tool of the retailer's marketing team.** It also says plainly that
  it is a personal project and that H&M has no part in it.
- **BigQuery with a payment card, and a bill of $0.** Without a card BigQuery is too small for
  this data. Every query has a limit on how much it may read, which keeps the bill at zero.
- **The design is frozen.** From now on the data, the tools and the design stay as they are.
  New ideas wait in [improvements.md](../improvements.md).

## Where human judgement comes in

The models in this project are standard tools. They score, rank and estimate. What they cannot
do is decide what the scores are for. That is the analyst's part, and stage 0 already had three
examples of it:

- Reading what the data may be used for, and shaping the public part of the project around it.
- Deciding that a discount answer is a yes or a no, because that is what a team can act on.
- Noticing what the data cannot say, such as dollars or browsing, before anyone promises it.

Later stages add more: where to draw the line between yes and no, whether a model beats a
simple rule, and what a result is worth to the business.

## What it cost

Nothing. BigQuery stores the first 10 GiB for free, and the tables take 4.03 GiB. It also reads
the first 1,024 GiB of a month for free. One run of the data checks on the full tables reads
5.98 GiB, and the eight sets of questions read 9.37 GiB the first time. GitHub's machines are
free for a public repository.

## What is still open

- **The coupon test.** It cannot be used. On 25 Dec 2026 the check tried to fetch its files,
  and Google Drive asked for a signed-in account. A notice on the authors' page, dated
  13 Nov 2026, says that public access was withdrawn. The design names the replacement for this
  case, the Hillstrom e-mail test, and the owner has been asked to confirm it.
- **The free trial.** Google does not charge the card during the trial. Before about
  24 Mar 2027 the owner activates the full account and then sets the daily limit on queries.
  [setup.md](../setup.md), step 7, has the clicks.

## Words used in this stage

| Word | What it means here |
| --- | --- |
| Repository | The folder with all code and pages of the project, kept on GitHub with its full history |
| Secret | A key stored on GitHub so that jobs can use it and nobody can read it |
| Warehouse | A database built for analysing large tables. Here it is BigQuery |
| dbt | A tool that builds tables from SQL files and tests them |
| Sample | About one customer in ten, with all their purchases, used for checks only |
| Data card | One page about a data set: its source, its rules, its content and its gaps |
| Baseline | A simple rule that a model has to beat, such as "show everyone the best-sellers" |
| Random test | A test in which chance decides who gets the offer, so that the groups differ in nothing else |
| Uplift | How much an offer changes what a customer does, compared with no offer |
| Frozen design | A plan that no longer changes, so that the work is finished and not restarted |

## Next

Stage 1 turns the raw tables into clean ones and answers the first business questions. It
starts with step 1.1.
