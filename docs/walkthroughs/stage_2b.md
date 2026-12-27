# Walkthrough of stage 2B: who the customers are

Stage 2 ended with a score that says how likely a customer is to buy in the coming week. A
score puts the customers in a line. It does not say what kind of customer somebody is. On
26 Dec 2026, right after stage 2, the owner of the project put one thing in front of
everything that follows: first the customers are identified and understood, then anything
else. Stage 2B is that work. It sorts every customer into a group by rules that anyone can
read, describes each group, and then asks how long a group lasts.

This page tells what was done, in the order it happened, and what it means.

## The two steps

| Step | What it was | Finished |
| --- | --- | --- |
| 2B.1 | Eight groups of customers by plain rules, and a profile of each group | 26 Dec 2026 |
| 2B.2 | How customers move between the groups over a year | 27 Dec 2026 |

The design names a third step, 2B.3: groups found by a model, set against the groups by
rules. It is taken up only if the owner asks for it, and the owner has not asked. So this
page sums up the two steps that were built. If the third step is built later, it is added
here.

## What exists now

**A group for every customer, on three days.** Two tables in `marts` have one row for each
of the 1,371,980 customers of the customer file. `dim_customer_groups` holds the group of a
customer on 1 Jul 2020. `dim_customer_moves` holds the group on 25 Sep 2019, the group on
23 Sep 2020, and what the customer bought in the year before each of those two days. Both
tables are about single customers, so nothing public reads them.

**Six more result tables**, 36 in all: four about the groups and two about the moves. They
hold totals only. [result_tables.md](../result_tables.md) lists them.

**Two more pages of results.** [The customer groups](../customer_groups.md) is the page of
step 2B.1, with five charts. [The moves between the groups](../customer_moves.md) is the
page of step 2B.2, with six charts. Code writes both from the saved result tables. No number
on them is typed by hand.

**308 data checks.** Stage 2 ended with 234. Step 2B.1 added 40 and step 2B.2 added 34.

**No new model.** Both steps are SQL and counting. The scores of stage 2 are read once, to
see what the model thinks of each group. No model learned again, and no week was replayed
again.

## See it yourself

- **The groups.** Open the page of [the customer groups](../customer_groups.md). The table
  under "The eight groups and their rules" has every group, its rule and its size.
- **The moves.** Open the page of [the moves between the groups](../customer_moves.md). The
  grid under "Where the customers of each group went" shows in one picture where the
  customers of each group stand a year later.
- **The order of things.** Each of the two pages has a part "The rules were written first",
  with a link to the commit that holds the rules and to the run that came after it.
- **A build.** Open
  [this run of "Build the tables"](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52130591000).
  Its log shows that every check passed, and that the two model jobs found nothing changed
  and kept their stored tables.

## How the work was checked

Groups can be made to look good in more than one way: by moving a limit until the picture is
neat, or by reading something into a number afterwards. Each of these was closed before a
number was looked at.

- **The rules came before the results, twice.** The groups, their limits, what each page
  reads out and the check of each step were written down and pushed before the tables of
  that step were built from the full data. The commit history proves the order.
- **Each step has a check that can fail.** Step 2B.1 asked whether the groups differ in what
  the customers do next. Step 2B.2 asked whether that order is still there a year later.
  What counts as a yes was fixed in advance, and each page has a sentence for either
  outcome.
- **The limits are round numbers of the calendar:** about once a month, once a quarter, half
  a year and a quarter. None of them was tuned until the groups looked good.
- **No group looks ahead.** A group is worked out from purchases before its day and from
  nothing after. A check works every customer's group out a second time at every build. A
  test removes every purchase from that day on, and no group may change. Another test makes
  a copy of the table look ahead on purpose, and the guards have to catch it.
- **Counted twice, on the real data too.** The moves are set against question 6 of step 1.2,
  which had counted the customers who were kept, lost and new from year 1 to year 2 in
  another way. The pieces of each group are set against the weekly sales of step 1.2.
- **Made-up customers on each side of every limit.** In the tests, customers buy on days
  that sit on each side of every limit, and each has their group written next to them. The
  made-up rows feed no result.
- **No small count is shown.** No table, chart or log shows a count of 1 to 9 customers.
- **The pages cannot drift from the tables.** A test writes each page once more and
  compares. Before a page writes a sentence, its code makes sure that the saved tables
  support that sentence. This walkthrough is typed by hand, so tests make sure that each of
  its figures stands on another page as well, and that it gives the verdicts of the saved
  tables.

## Step 2B.1: eight groups by plain rules

**The idea.** A marketing team cannot speak to 1.4 million customers one by one. It speaks
to groups: the customers who buy all the time, the ones who have just arrived, the ones who
are slipping away. This step sorts every customer of the customer file into exactly one
group, as the retailer would have seen them on the morning of 1 Jul 2020. That day is a
cut-off date: a group comes from purchases before it and from nothing after.

**The rules.** "The last 52 weeks" are the 52 weeks before that day. The first rule that
fits gives the group. The page of the step has the order of the rules and their full words.

| Group | The rule, in short | Share of all customers |
| --- | --- | ---: |
| Frequent | Bought in 12 or more of the last 52 weeks | 4.2% |
| Regular | Bought in 4 to 11 of the last 52 weeks | 20.8% |
| Occasional | Bought in 1 to 3 of the last 52 weeks | 17.7% |
| New | Bought only in the last 13 weeks, and never before the 52 weeks | 7.5% |
| Back | Bought only in the last 13 weeks, and had bought before the 52 weeks | 2.9% |
| Slipping away | Bought in the last 52 weeks, but not in the last 26 | 18.8% |
| Gone | Bought before, but not in the last 52 weeks | 22.6% |
| No purchase yet | No purchase before the day | 5.4% |

How often a customer bought decides between Frequent, Regular and Occasional, not how much.
What each group spent is a result of the step, not a rule of it.

**The check, set in advance.** Groups that are drawn from past purchases are worth having
only if they differ in what the customers do next. The 12 weeks from 1 Jul 2020 are the last
weeks of the data, and no group was drawn from them. The groups pass if the share of
customers who buy in those weeks falls in this order: Frequent, Regular, Occasional,
Slipping away, Gone.

**The groups tell the customers apart.** The share of customers who bought in those 12
weeks falls from group to group in the order that was set in advance: Frequent 92.9%,
Regular 66.7%, Occasional 31.0%, Slipping away 18.7%, Gone 6.5%.

**Five things the profile taught us.**

1. **A small group carries a large part of the sales.** The Frequent customers are 4.2% of
   all customers and stand for 27.2% of all that was spent in the 52 weeks before the day.
   The Regular customers are 20.8% of all customers and stand for 46.1%. So a quarter of the
   customers brought almost three quarters of the spend.
2. **Almost half of the customer file was not buying.** 28.0% of the customers had not
   bought in the 52 weeks before the day. Another 18.8% were Slipping away: they had bought
   in those weeks, but not in the last 26 of them.
3. **A customer who has just arrived is not yet a customer who stays.** Of the New
   customers, 23.2% bought again in the 12 weeks afterwards, and of the Back customers
   33.0%. Both stand near the Occasional customers and far below the Regular ones.
4. **The groups and the model tell the same story.** For the week from 1 Jul 2020, the
   model's top tenth of the customers is 55.1% Frequent and 41.3% Regular. The top tenth of
   the simple rule "Bought most often" is 58.9% Frequent and 40.8% Regular. So the score of
   stage 2 mostly finds the customers that a plain rule calls Frequent or Regular.
5. **The model's forecast is off in two directions.** For that week it was 23.1% too low for
   the Frequent customers and 13.5% too high for the Slipping away ones. Added up over all
   customers, such errors hide each other. A later stage that uses a score as a chance, and
   not only as a place in a line, has to look at this first.

**One number that looks like a finding and is none.** Of the customers in "No purchase
yet", 86.9% bought in the 12 weeks afterwards. That does not mean that nearly everybody who
has not bought yet buys soon. The customer file is one list for the whole time of the data,
so it also holds everybody who first bought after the day of the groups: 64,075 of the
73,774 customers of that group. The other 9,699 have no purchase in the data at all. The
share says how the file is made up. The first reading of the real page showed this, and the
page now says so in three places.

The page of [step 2B.1](../customer_groups.md) has the rules, the five read-outs, five
charts and what the figures cannot say.

## Step 2B.2: how customers move between the groups over a year

**The question.** A group is a picture of one morning. How long does the picture last? If
last year's Frequent customers are mostly still Frequent, a marketing team can build a plan
on groups. If they are scattered over all groups, a group is a picture of one day and no
more.

**How it was done.** Every customer was sorted twice, by the same rules and the same limits,
on two days that lie 52 weeks apart: 25 Sep 2019 and 23 Sep 2020. Each day is a cut-off
date, so the group of the earlier day knows nothing of the year that follows it. Then the
customers of every pair of an earlier and a later group were counted. The 52 weeks before
the earlier day are called year 1, and the 52 weeks between the two days year 2. No other
pair of days in the data has a full year of purchases before each day.

**Six groups on the earlier day.** The rules tell New from Back, and Gone from "No purchase
yet", by whether a customer bought before the 52 weeks. Before the 52 weeks of the earlier
day the data holds six days, and that is too little to say it. So on the earlier day each of
the two pairs is one group: "New or Back" and "Gone or No purchase yet".

**The check, set in advance.** It has two parts. The share of customers who are Gone a year
later has to rise in the order Frequent, Regular, Occasional, Slipping away. And the share
who are Frequent a year later has to fall in the order Frequent, Regular, Occasional.

**The order of the groups lasts a year.** Both parts of the check hold. Gone a year later,
which means not one purchase in year 2: Frequent 1.1%, Regular 8.4%, Occasional 39.8%,
Slipping away 67.8%. Frequent a year later: Frequent 47.3%, Regular 6.7%, Occasional 0.6%.

**Five things the moves taught us.**

1. **A group says something about the year ahead.** Of the Slipping away customers, 67.8%
   did not buy once in the following year. Of the Frequent customers, 1.1% did not.
2. **A group is no fixed box.** The share of the customers of a group who are in the same
   group a year later: Frequent 47.3%, Regular 49.8%, Occasional 20.6%, Slipping away 10.3%.
   Of the Frequent customers, 44.0% are Regular a year later.
3. **More than a third of a year's customers are Gone a year later.** 36.3% of the customers
   who bought in year 1 did not buy once in year 2: 364,151 of 1,002,318.
4. **A year's sales lean on customers who were not there the year before.** Customers who
   did not buy in year 1 brought 16.1% of the pieces and 15.7% of the spend of year 2.
5. **Many customers who have just arrived do not stay.** Of the customers in "New or Back"
   on the earlier day, 46.9% are Gone a year later and 1.2% are Frequent.

**Three cautions that the page spells out.**

- **One pair of years, and year 2 was no ordinary one.** Nothing was sold through sales
  channel 1 from 25 Mar 2020 to 28 Apr 2020, and year 2 sold 11.2% fewer pieces than year 1.
  So a move to a group that buys less can come from that year and need not be a habit of the
  customers.
- **A fall that is to be expected.** The Frequent customers of the earlier day bought in
  12.2 weeks per customer in year 2, after 16.5 in year 1. A group that is picked because
  its customers bought often will on average buy less often in the next year, even if no
  customer changes: for some of them the year was an unusually busy one. So the fall is not
  by itself a finding about these customers.
- **"Gone or No purchase yet" says how the customer file is made up.** Of its 369,662
  customers, 354,365 first bought in year 2. The file lists nobody who never became a
  customer, so the shares of that group say nothing about people who have not bought yet.

The page of [step 2B.2](../customer_moves.md) has the two days, the four read-outs, six
charts and what the figures cannot say.

## What a marketing team can take from this

- **The groups give the score a face.** The score of stage 2 says whom to reach this week.
  A group says what kind of customer that is, in words that a team can plan with. The two
  mostly agree on who matters.
- **The Regular customers are the largest stake.** On the earlier day of step 2B.2 they
  stood for 45.1% of all that was spent in year 1. A year later 49.8% of them are still
  Regular, 6.7% have become Frequent and 8.4% are Gone.
- **Slipping away comes late.** A customer is Slipping away after half a year without a
  purchase, and two in three of them do not buy in the year ahead. So that group names
  customers who are mostly lost already, not customers who are about to leave.
- **What the groups do not say.** They say who is slipping away. They do not say what a
  message or an offer would change. Who buys because of an offer is the discount question of
  stage 3, and it needs a real random test.

## Mistakes found on the way

The code of each page was pushed before any result was printed, so that no sentence could be
bent to suit the result. The first reading of each real page still showed things to mend.
None of them touches a rule, a limit, a check or a verdict, and no figure of a table changed.

- **A share that looked like a finding.** The 86.9% of "No purchase yet", told above. The
  page of step 2B.1 now says how to read it.
- **Two groups that were left out of a sentence.** The page of step 2B.1 lists the groups of
  which the model's top tenth holds more customers than the rule's. Its code skipped a group
  whenever one of the two counts was too small to be shown. But a count that is not shown
  stands for 1 to 9 customers, so a count of ten or more is larger than it. New and Back
  belong on the list, and the sentence names them now.
- **A share that a rule decides.** The page of step 2B.2 named Back as the group with the
  smallest part of customers who had not bought in year 1. But the rule of Back decides that
  part: every Back customer bought before year 2. The comparison now leaves New and Back
  out and says why.

Each mend has a test that holds it in place. [decisions.md](../decisions.md#during-stage-2b)
lists every one of them, as it lists everything that was changed after a result was known.

## What was decided

- **The customers come first.** The owner decided on 26 Dec 2026 that the customers are
  identified and understood before the discount question.
- **Three steps, of which two were built.** The owner asked for the stage in a few words.
  Groups by plain rules, the moves between them, and groups found by a model as a step to
  ask for: that is how those words were read. The owner was told the reading and can change
  it.
- **Plain rules before a model.** A marketing team can read why a customer is in a group,
  and a model's groups would need such a yardstick to be compared with.
- **How often counts, not how much.** A customer is Frequent, Regular or Occasional by the
  number of weeks with a purchase.
- **Four limits, all round numbers of the calendar,** set before any group was counted.
- **"Over a year" means two days a year apart.** Step 2B.2 compares where a customer stood
  on the earlier day with where they stand on the later day. It does not follow a customer
  from month to month.
- **The rule on small counts stays as step 1.2 set it.** Two small numbers can be worked out
  from the tables of step 2B.1, though no table shows them. Neither is written on any page.
  A stricter rule waits in [the list of improvements](../improvements.md) for the owner's
  decision.
- **The stage is summed up after step 2B.2.** Without the third step the design ends the
  stage here, and every stage ends with a walkthrough. A summary is easy to change, so it
  did not have to wait: if the owner asks for groups found by a model, they are built and
  added to this page.

[decisions.md](../decisions.md#during-stage-2b) has every decision of the stage with its
reason.

## Where human judgement comes in

No library draws groups that a marketing team can use. In this stage that was the analyst's
part:

- Choosing groups that follow the life of a customer, and naming each after what its rule
  counts.
- Setting the limits before looking, as round numbers that can be explained to anyone.
- Writing down a check that can fail, for each step, and reporting it as it came out.
- Noticing a number that looks like a finding and is none: what the group "No purchase yet"
  did next, the share that the rule of Back decides, and a fall that any group picked for
  buying often would show.
- Saying how far one pair of years carries, when the second year had five weeks without
  sales through one of the two channels.
- Saying what the groups cannot tell: why a customer moved, and what to do about it.

## What it cost

Nothing. Everything in BigQuery takes 7.35 GiB of the 10 GiB that are stored for free. At
the end of stage 2 it was 7.07 GiB: the two tables with one row for each customer are the
largest new ones. A build of the full tables reads 47.45 GiB and a run of the checks on the
sample about 7.1 GiB. BigQuery reads the first 1,024 GiB of a month for free. No model
learned in this stage.

## What is still open

- **Groups found by a model.** Step 2B.3 of the design. It is built only if the owner asks
  for it, and the owner can still ask.
- **What is built next.** The owner was asked on 27 Dec 2026 and answered on the same day:
  the product suggestions come next, and the discount part later. By the design stage 3,
  the discount question, would have followed this stage. It first needs the owner's choice
  of a real experiment, which the owner put aside on 26 Dec 2026. So stage 4, what to show
  each customer, is built first, and stage 3 is on hold until the owner takes it up.
- **What the owner can change in this stage.** The day of the groups, the four limits, the
  names, whether New and Back are one group, the two days of the moves, what "over a year"
  means, and what the two pages read out. Each change is a new build with new figures,
  written down before it is looked at.
- **The stricter rule on small counts.** It waits for the owner's decision.
- **Carried over from the earlier stages.** What takes the place of the markdown habit of
  step 3.3. Which sales channel is the shop and which is online. And the free trial: before
  about 24 Mar 2027 the owner activates the full Google Cloud account and then sets the
  daily limit on queries.

## Words used in this stage

| Word | What it means here |
| --- | --- |
| Group | One of eight kinds of customer, given by a plain rule about when and how often the customer bought |
| Limit | A number in a rule, such as 12 weeks with a purchase. The rules have four |
| Day of the groups | The morning for which every customer gets a group. It is a cut-off date |
| Cut-off date | The day up to which purchases count. Nothing from that day on may be used |
| Profile | What is read out about each group: its size and worth, what it did next, who is in it, what it buys, and what the model thinks of it |
| Read-out | One thing that a page shows about the groups, fixed before any result |
| Check | A question with a yes or a no for an answer, written down before the result |
| Verdict | The answer to the check, as it came out |
| Earlier day, later day | The two days of step 2B.2: 25 Sep 2019 and 23 Sep 2020 |
| Year 1, year 2 | The 52 weeks before the earlier day, and the 52 weeks between the two days |
| Move | Where a customer of one group on the earlier day stands on the later day |
| Gone | Bought before, but not in the last 52 weeks |
| Index group | The widest sorting of the products in the data, such as Ladieswear |
| Top tenth | The first tenth of the scored customers of a week, when they stand in a line with the highest score first |

## Next

Stage 4: what to show each customer. The owner chose it on 27 Dec 2026 as the next thing
to build, and said that the discount part comes later. It starts with step 4.1: two simple
lists of twelve products, the best-sellers and "Buy again", as the yardstick for everything
that follows. Stage 4 needs no new data. The design had stage 3 after this one: who really
needs a discount. It is on hold until the owner takes it up, and it then starts with the
owner's choice of a real random test from another company.
