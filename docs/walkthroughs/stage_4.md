# Walkthrough of stage 4: what to show each customer

Stage 2 said who is likely to buy in the coming week, and stage 2B said what kind of
customer somebody is. Neither says what to put in front of a customer. Stage 4 does: twelve
products for one customer and one week. On 27 Dec 2026 the owner of the project chose it as
the next thing to build and said that the discount part comes later. So this stage was built
before stage 3.

The stage makes three lists, from the simplest to the one with the most effort, and asks of
each whether the effort was worth it. This page tells what was done, in the order it
happened, and what it means.

## The three steps

| Step | What it was | Finished |
| --- | --- | --- |
| 4.1 | Two simple lists without a model: the best-sellers and "Buy again" | 27 Dec 2026 |
| 4.2 | A ranked list from three sources and a model, and a first look at it | 27 Dec 2026 |
| 4.3 | The judgement of all three lists on the 12 live weeks, with example customers | 28 Dec 2026 |

## What exists now

**Three lists for one customer and one week.** The best-sellers of the week before, the
same for everybody. "Buy again", the customer's own products of the last 52 weeks, the most
recent first. And the ranked list, which gathers products from three sources and lets a
model put them in order. Each list has up to twelve different products, and each is made
only from purchases before the first day of its week.

**Two jobs that make ranked lists.** The what-to-show job of step 4.2 made 946,645 lists
for the buyers of the 12 weeks from 8 Apr 2020. The job of the live lists of step 4.3 made
917,354 lists for the buyers of the 12 live weeks, 1 Jul to 22 Sep 2020, with the same
program. Each job writes three tables into the dataset `ml`. Those tables are about single
customers, so nothing public reads them.

**21 more result tables**, 57 in all: four of step 4.1, seven of step 4.2 and ten of
step 4.3. Nineteen hold totals only. Two show six example customers under neutral labels,
and they are the only result tables of the project about single customers.
[result_tables.md](../result_tables.md) lists them.

**Three more pages of results.** [The two simple lists](../simple_lists.md) is the page of
step 4.1, with five charts. [The ranked list](../ranked_lists.md) is the page of step 4.2,
with six charts. [The judgement](../judged_lists.md) is the page of step 4.3, with seven
charts and the six example customers. Code writes all three from the saved result tables.
No number on them is typed by hand.

**541 data checks.** Stage 2B ended with 308. Step 4.1 added 43, step 4.2 added 74 and
step 4.3 added 116.

**One kind of model, with settings that were fixed in advance.** A LightGBM model with 300
trees puts a customer's candidates in order. It was not tuned and not compared with another
model. It learned twice: from 28 weeks for the first look, and from 40 weeks for the
judgement. No model of stage 2 learned again in this stage.

## See it yourself

- **The three lists against each other.** Open the page of
  [the judgement](../judged_lists.md). The table under "What the three lists found" has the
  buyers that each list found, and the chart under "The check" shows them week by week.
- **What a ranked list looks like.** On the same page, the part "The example customers"
  shows the twelve products of six customers by name.
- **How a ranked list is made.** Open the page of [the ranked list](../ranked_lists.md).
  The part "How the ranked list is made" goes through the six stages.
- **The order of things.** Each of the three pages has a part "The rules were written
  first", with a link to the commit that holds the rules and to the run that came after it.
- **A build.** Open
  [this run of "Build the tables"](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52227527376).
  Its log shows that every check passed, and that the three older model jobs found nothing
  changed and kept their stored tables.

## How the work was checked

A list of products can be made to look good in more than one way: by trying many versions
and keeping the best one, by judging it on weeks it has already seen, or by letting a list
know what was bought in its own week. Each of these was closed before a number was looked
at.

- **The rules came before the results, three times.** How each list is made, what each page
  reads out and the check of each step were written down and pushed before a list was made
  from the full data. The commit history proves the order. No commit lies between the rules
  of a step and its one run on the full data.
- **Each step has a check that can fail.** Step 4.1 asked whether "Buy again" finds more
  buyers than the best-sellers. Steps 4.2 and 4.3 asked whether the ranked list finds more
  buyers than the list to beat. What counts as a yes was fixed in advance: more buyers over
  all weeks together, and in most of the single weeks. Each page has a sentence for either
  outcome.
- **The list to beat was named before the ranked list existed.** Step 4.1 named "Buy
  again", by a rule that was written down before its result. Steps 4.2 and 4.3 did not
  choose it anew.
- **A first look, then the judgement.** The 12 weeks of step 4.2 were not unseen: step 4.1
  had tried its two lists on them. So the page of step 4.2 calls its result a first look.
  The judgement is step 4.3, on the 12 live weeks, on which no list of products had been
  tried before.
- **No list looks ahead.** A list is made from purchases before the first day of its week.
  The jobs know who bought in a week and never read what was bought in it. The hits are
  counted afterwards, in SQL. A test changes what is bought from the first day of a week
  on, and no list of that week or of an earlier one may change. Another test makes a job
  look a week ahead on purpose, and the guards have to catch it.
- **Counted twice.** The lists come from Python and the checks from SQL. At every build SQL
  works out a second time where each product of a ranked list comes from, that it was on
  sale, and every hit. The buyers of the live weeks are set against the buyers that the
  replay of step 2.3 had counted, in an earlier step and for another purpose.
- **Made-up customers on each side of every limit.** In the tests, customers buy on days
  and in numbers that sit on each side of every limit of the lists, and the whole job is
  worked out a second time in plain Python. The made-up rows feed no result.
- **No small count is shown, and the examples were not picked.** No table of totals, chart
  or log shows a count of 1 to 9 customers. The six example customers were picked by a draw
  that was fixed before any list existed and that looks at nothing they bought.
- **The pages cannot drift from the tables.** A test writes each page once more and
  compares. Before a page writes a sentence, its code makes sure that the saved tables
  support that sentence. This walkthrough is typed by hand, so tests make sure that each of
  its figures stands on another page as well, and that it gives the verdicts of the saved
  tables.

## Step 4.1: two simple lists

**The idea.** Before anything clever is built, the project needs a bar to clear. What would
a retailer show without any model at all? Two answers come to mind: what sells best right
now, and what this customer bought before.

**The two lists.** The best-seller list is the twelve products that sold the most pieces in
the seven days before the week. It is the same list for everybody. "Buy again" is the
customer's own different products of the 52 weeks before the week, the most recently bought
first, cut at twelve and filled up with best-sellers if the customer has fewer.

**How a list is tried.** A list can only be right or wrong for somebody who buys something.
So each list is made for the customers who bought in a week, and set against what they
bought in that week. A product of the list that the customer bought is a hit. The main
read-out is the share of a week's buyers with at least one hit. Both lists were tried on
the 40 weeks from 25 Sep 2019 to 30 Jun 2020.

**The check, set in advance.** "Buy again" finds more buyers than the best-sellers over all
40 weeks together, and in at least 34 of the 40 weeks. The list with more buyers is the
list to beat for everything that follows.

**Buy again finds more buyers than the best-sellers.** Over the 40 weeks together, 9.0% of
the buyers bought at least one product of their "Buy again" list, and 4.8% bought one of
the best-seller list. "Buy again" had more buyers with a hit in 40 of the 40 weeks. So the
list to beat is "Buy again".

**Three things the simple lists taught us.**

1. **The bar is low.** 91.0% of the buyers bought nothing that their "Buy again" list
   named. A list has twelve places, and a customer chooses from the whole range of
   products.
2. **For some buyers nothing is known.** For 11.4% of the buyers the two lists are one and
   the same list. They had not bought in the 52 weeks before, so "Buy again" has nothing of
   their own to show.
3. **The order of a list is worth something.** The first place of "Buy again" was bought by
   2.6% of the buyers and the last place by 0.4%.

The page of [step 4.1](../simple_lists.md) has the rules, the read-outs, five charts and
what the figures cannot say.

## Step 4.2: a ranked list, and a first look at it

**The idea.** "Buy again" can only show what the customer already bought. A better list
would also show products that go with them, and it would put the most likely product
first. That takes more effort: several sources of products, and a model that puts them in
order.

**How the list is made, in six stages.** The step follows a shape for such systems that
was popularized by xAI's open-sourced "For You" algorithm
([github.com/xai-org/x-algorithm](https://github.com/xai-org/x-algorithm), Apache 2.0).
Only the shape is taken from there. No code is copied.

1. **Three sources gather candidates.** "Bought before": the customer's own products of the
   52 weeks before the week. "Bought together": products that other customers bought on the
   same day as one of those products, counted over the 13 weeks before the week.
   "Best-sellers": the twelve of step 4.1. A customer has at most 60 candidates.
2. **Each candidate gets 22 inputs.** All of them are whole numbers that are worked out
   from purchases before the week, such as the days since the customer last bought the
   product.
3. **A filter drops what no longer sells:** a product that sold no piece in the 4 weeks
   before the week.
4. **A model gives each candidate a score.** It learned from the buyers of 28 earlier
   weeks which candidates were bought.
5. **The twelve candidates with the highest score are the list.**
6. **The lists are stored,** and nothing is counted yet. The hits are counted afterwards,
   in SQL.

**The check, set in advance.** The ranked list finds more buyers than "Buy again" over the
12 weeks from 8 Apr 2020 to 30 Jun 2020 together, and in at least 10 of the 12 weeks.

**The ranked list finds more buyers than Buy again.** Over the 12 weeks together, 13.5% of
the buyers bought at least one product of their ranked list, 10.1% one of their "Buy
again" list and 4.8% one of the best-seller list. The ranked list had more buyers with a
hit in 12 of the 12 weeks. It found 33.4% more buyers than "Buy again".

**It was a first look.** Step 4.1 had tried its two lists on these 12 weeks, and the step
was designed by somebody who knew those results. So the page says plainly that the
judgement is still to come.

**Three things the first look taught us.**

1. **What a customer bought before carries most of the hits.** Of the hits of the ranked
   list, 59.9% were on products that the customer had bought before, 27.1% on products from
   "Bought together" and 13.0% on best-sellers that the customer had not bought.
2. **The model leans on one thing above all.** The single input with the largest share is
   the days since the customer last bought the product, with 43.4% of what the model
   gained.
3. **The sources set the ceiling.** Of the products that the buyers of the 28 weeks bought,
   7.2% were among their candidates. No list can show a product that is not a candidate, so
   a better model alone could not have found more than that.

The page of [step 4.2](../ranked_lists.md) has the six stages, the 22 inputs, six charts
and what the figures cannot say.

## Step 4.3: the judgement on the live weeks

**The question.** Does the ranked list still find more buyers than "Buy again", the list
to beat, on weeks that no list of products had been tried on? If the lead of the first look
came from weeks that had been looked at before, it would be gone here.

**How it was done.** All three lists were made for the customers who bought in the 12 live
weeks, 1 Jul to 22 Sep 2020, the last weeks of the data. No rule of a list was changed.
One thing was the owner's choice, made before the rules were pushed: the model learns once
more, from all 40 weeks before the live weeks, with the same settings. It then stays as it
is: it was not trained again as the live weeks went by.

**The check, set in advance.** The ranked list holds up if it finds more buyers than "Buy
again" over the 12 live weeks together, and in at least 10 of the 12 weeks.

**The ranked list holds up on the live weeks.** Over the 12 live weeks together, 11.8% of
the buyers bought at least one product of their ranked list, 8.4% one of their "Buy again"
list and 4.4% one of the best-seller list. The ranked list had more buyers with a hit than
"Buy again" in 12 of the 12 live weeks. It found 107,903 of the 917,354 buyers, where "Buy
again" found 77,195: that is 39.8% more.

**Five things the judgement taught us.**

1. **The lead was no matter of weeks that had been seen.** In the first look the ranked
   list found 33.4% more buyers than "Buy again", and on the live weeks 39.8% more.
2. **All three lists found a smaller share of the buyers than in the first look.** For the
   ranked list it was 11.8% where it had been 13.5%, and for "Buy again" 8.4% where it had
   been 10.1%. The two differ in more than one thing: other weeks, other buyers, and a
   model that had learned from 40 weeks and not from 28. So no cause can be read from the
   difference, and the page says so.
3. **The ranked list was ahead for every kind of customer.** It found more buyers than "Buy
   again" in each of the eight customer groups of step 2B.1. Its share of buyers with a hit
   was largest for the Frequent customers, 13.9%, and smallest for "No purchase yet", 7.7%.
4. **Where nothing is known, no list knows more than what sells.** For 9.8% of the buyers
   all three lists hold the same products, the best-sellers of the week: they had not
   bought in the 52 weeks before.
5. **Most lists still find nothing.** 88.2% of the buyers had no hit on their ranked list.

**The example customers.** The design asks for a few example customers, so that a reader
can see what a list looks like. Six were picked among the buyers of the first live week,
one from each of six customer groups, by a draw that was fixed before any list existed.
They are shown as "Customer A" to "Customer F", with the twelve products of their ranked
list by name, type and colour group. None of the six has a hit, on any of the three lists.
They stay the examples: drawing again until a list looks good is exactly what the fixed
draw is there to prevent, and an example without a hit is the ordinary case.

The page of [step 4.3](../judged_lists.md) has the read-outs, seven charts, the six
examples and what the figures cannot say.

## What a marketing team can take from this

- **Start with what the customer bought before.** It is the best single hint in this data.
  "Buy again" finds almost twice as many buyers as the best-sellers, and most hits of the
  ranked list are on products that the customer had bought before.
- **The effort adds something on top.** On the live weeks the ranked list found two fifths
  more buyers than "Buy again". "Bought together" brings products that neither simple list
  could have shown: 38.4% of the products on the ranked lists and 27.7% of its hits.
- **A list is a small nudge, no forecast of a basket.** Nearly nine in ten buyers bought
  nothing that their ranked list named. Twelve places stand against the whole range of
  products.
- **For a customer of whom nothing is known, show what sells.** No list of this stage knows
  more of such a customer.
- **What the lists do not say.** A hit says that a list named a product that the customer
  bought. Nobody was shown a list, so no figure of this stage says that showing one would
  make anybody buy. That needs a test in which some customers see a list and others do not.

## Mistakes found on the way

The code of each page was pushed before any result was printed, so that no sentence could be
bent to suit the result. The first readings of the pages of steps 4.1 and 4.2 showed nothing
to mend. Two things are told here all the same, because a reader should know them.

- **A number that stood in a public log too early.** Step 4.1 stored a table with one row
  for every hit of its two lists. The log of a build shows the number of rows of every
  stored table, so the hits of both lists added up could be read there before the code of
  the page was pushed. The number says nothing about the check, and nothing was changed
  because of it. Steps 4.2 and 4.3 store no table of hits: the hits are counted inside the
  queries.
- **Rows of a list that look the same.** The list of an example shows the name, the type
  and the colour group of a product. On the lists of three examples, two rows show the same
  three words, though they are different products. The page of step 4.3 did not say so. A
  paragraph in front of the lists now does. It touches no rule, read-out, figure, check or
  verdict, and nothing more is shown of an example than before.

The mend has tests that hold it in place. [decisions.md](../decisions.md#during-stage-4)
lists it, as it lists everything that was changed after a result was known.

## What was decided

- **Product suggestions before the discount part.** The owner decided it on 27 Dec 2026.
  Stage 3 stays as it is designed and is on hold until the owner takes it up.
- **How each step was read.** The design names the steps in a few words. How the lists are
  made, on which weeks they are tried and what counts as a yes is how those words were
  read. Each reading is written down on the decisions page, and the owner can change it.
- **A product is one design in one colour.** It is one row of the products table. So a list
  can hold the same design in two colours.
- **Only buyers get a list.** A list can only be tried on somebody who bought.
- **The simple list to beat is named once.** Step 4.1 named "Buy again", and no later step
  chose it anew.
- **One model, with settings fixed in advance.** It is not tuned and not compared with
  another model. Its score is used as an order of a customer's candidates, never as a
  chance.
- **A first look on weeks that had been seen, and the judgement on the live weeks.**
- **The model learned once more before the judgement.** The owner chose it on 27 Dec 2026,
  before the rules of step 4.3 were pushed: from all 40 weeks before the live weeks.
- **Six example customers, by a fixed draw, under neutral labels.** Their two tables are
  the one exception to "tables of totals only", and the only tables that name a product.
  The owner was told in plain words what is shown of an example. Less can be shown at any
  time.
- **No table of hits is stored after step 4.1.**

[decisions.md](../decisions.md#during-stage-4) has every decision of the stage with its
reason.

## Where human judgement comes in

A library can train a model that puts products in order. It cannot say whether the result
is worth anything. In this stage that was the analyst's part:

- Building the simple lists first, so that the model has something to beat, and naming the
  list to beat before the model existed.
- Telling a first look from a judgement, and keeping 12 weeks free of any list of products
  until the end.
- Writing down a check that can fail, for each step, and reporting it as it came out.
- Asking where the hits come from, and finding that the sources limit the list more than
  the model does.
- Saying what a hit is not: no effect, no chance, and nothing about customers who did not
  buy.
- Fixing the draw of the examples in advance, and keeping six examples without a hit.
- Saying how far one summer carries, in a year with five weeks without sales through one of
  the two channels.

## What it cost

Nothing. Everything in BigQuery takes 7.59 GiB of the 10 GiB that are stored for free. At
the end of stage 2B it was 7.35 GiB: the two tables of ranked lists are the largest new
ones. A build of the full tables reads 86.81 GiB and a run of the checks on the sample
about 12.7 GiB. BigQuery reads the first 1,024 GiB of a month for free. The what-to-show
job took 21 minutes on the full data and the job of the live lists 23 minutes, on the
machines that GitHub lends for free.

## What is still open

- **What is built next.** The owner was asked on 28 Dec 2026. The discount part, stage 3,
  is the next stage of the design, and it first needs the owner's choice of a real random
  test from another company. The dashboard of stage 5 and the groups found by a model of
  step 2B.3 are open as well.
- **Whether less should be shown of the example customers.** The owner can say so at any
  time.
- **What the owner can change in this stage.** What counts as a product, the sources and
  their limits, the filter, the inputs, the model and its settings, what the model learns
  from, who gets a list, the weeks, the main read-out and everything about the examples.
  Each change is a new run with new figures, written down before it is looked at.
- **More sources of products.** The sources set the ceiling of the ranked list.
  [The list of improvements](../improvements.md) has ideas for more of them. They wait
  until the plan is built, unless the owner decides otherwise.
- **Carried over from the earlier stages.** The stricter rule on small counts. What takes
  the place of the markdown habit of step 3.3. Which sales channel is the shop and which is
  online. And the free trial: before about 24 Mar 2027 the owner activates the full Google
  Cloud account and then sets the daily limit on queries.

## Words used in this stage

| Word | What it means here |
| --- | --- |
| List | Up to twelve different products for one customer and one week |
| Product | One row of the products table: one design in one colour or pattern |
| Buyer | A customer who bought in a week. Over several weeks, a customer who bought in three of them counts as three buyers |
| Hit | A product of a list that the customer bought in the week of the list |
| Best-sellers | The twelve products that sold the most pieces in the seven days before the week |
| Buy again | The customer's own products of the 52 weeks before the week, the most recent first |
| Ranked list | The list of step 4.2: candidates from three sources, put in order by a model |
| Source | A way of gathering products for a customer: bought before, bought together, best-sellers |
| Candidate | A product that a source brings for a customer. The model puts the candidates in order |
| Bought together | Bought by the same customer on the same day. The data has no order number |
| Filter | The rule that drops a product that sold no piece in the 4 weeks before the week |
| List to beat | The better of the two simple lists, named by step 4.1: "Buy again" |
| First look | The trial of step 4.2, on 12 weeks that the simple lists had been tried on before |
| Judgement | The trial of step 4.3, on the 12 live weeks |
| Live weeks | The last 12 weeks of the data, 1 Jul to 22 Sep 2020 |
| Example customer | One of six customers picked by a fixed draw and shown under a neutral label |
| Check | A question with a yes or a no for an answer, written down before the result |

## Next

The owner chooses. By the design, stage 3 comes now: who really needs a discount. It is on
hold until the owner takes it up, and it then starts with the owner's choice of a real
random test from another company. Stage 5, the dashboard in Power BI, could also come
first: it would show the scores of stage 2, the groups of stage 2B and the lists of this
stage.
