# Walkthrough of stage 2: who is likely to buy

Stage 2 is the first stage with a model. It answers the first of the project's three
questions: who is likely to buy in the coming week? The stage settled what exactly is
predicted, built the facts that a model may use, compared many models with each other and
with a simple rule, and then replayed the last twelve weeks of the data, which no model had
seen until then.

This page tells what was done, in the order it happened, and what it means.

## The three steps

| Step | What it was | Finished |
| --- | --- | --- |
| 2.1 | The target and the features: what is predicted, for whom and from which facts | 25 Dec 2026 |
| 2.2 | More features, a comparison of 13 models and 3 blends, and the best one against a simple rule | 26 Dec 2026 |
| 2.3 | The replay: the best model scores the 12 live weeks, and only then is it read who bought | 26 Dec 2026 |

## What exists now

**Features and answers for every customer and week.** Two views in `marts`:
`features_customer_week` holds 30 facts about a customer on the first day of a week, and
`labels_customer_week` says whether the customer bought in that week. Each has 50,967,878
rows, one for every customer who gets a score in one of the 52 weeks of year 2. A view stores
nothing: BigQuery works its rows out whenever it is read.

**Two model jobs.** The first compares the models
(`python -m retail.propensity.compare_models`). The second replays the live weeks
(`python -m retail.replay.live_weeks`). Together they write eight tables into the dataset
`ml`, and dbt checks what they wrote.

**Nine more result tables**, 30 in all: two about the target, five about the comparison and
two about the replay. [result_tables.md](../result_tables.md) lists them.

**Three more pages of results.** [Who buys next week](../target_and_features.md) is the page
of step 2.1, [the model comparison](../model_comparison.md) is the page of step 2.2, and
[the replay](../replay.md) is the page of step 2.3. Code writes all three from the saved
result tables. No number on them is typed by hand.

**234 data checks.** Stage 1 ended with 108. Step 2.1 added 18, step 2.2 added 71 and
step 2.3 added 37.

**A build with four parts.** "Build the tables" now runs dbt up to the features, then the
comparison of the models, then the replay, then dbt for everything that needs the scores.
Each of the two model jobs does nothing when neither its program nor what it reads has
changed, so a build does not train a model again without a reason.

## See it yourself

- **The result.** Open the page of [the replay](../replay.md). Its first part says in a few
  lines whether the model held up in the live weeks.
- **The comparison.** Open the page of [the model comparison](../model_comparison.md). The
  table under "The comparison, on the selection weeks" has every model, every blend and the
  two simple rules.
- **The order of things.** Each of the three pages has a part "The rules were written first",
  with a link to the commit that holds the rules and to the run that came after it.
- **A build.** Open
  [this run of "Build the tables"](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52002484830).
  The step "Replay the live weeks" shows what the job read and how long each part took. It
  shows no result: a result is shown only after its table has passed the checks.

## How the work was checked

A model can look better than it is in many ways. Each of them was closed before a number was
looked at.

- **The rules came before the results, three times.** What is predicted, how the best model
  is named, and what counts as holding up were each written down and pushed before the full
  data was read for that step. The commit history proves the order.
- **No feature looks ahead.** A feature of a week may use purchases up to the day before the
  week begins. Three guards make sure of it: a check that counts every row a second time at
  every build, a test that removes all later purchases and expects the same features, and a
  second calculation in plain Python. A fourth test makes a feature look ahead on purpose,
  and the guards have to catch it.
- **The weeks are split in the order of time.** The models learned from 20 weeks. The best
  one was picked on 8 later weeks, judged on the 12 weeks after those, and replayed on the
  last 12. The weeks that pick a model are never the weeks that judge it.
- **The judging weeks and the live weeks were each used once.** The job that compares the
  models never reads what happened in a judging week: it stores the scores of the best
  model, and dbt counts the buyers afterwards. It never reads a live week at all.
- **A score first, then what happened.** The replay gives every score of all twelve live
  weeks and works out a short code from them. Only then does it read who bought. One test
  takes the answers of the live weeks away and another turns them round, and the scores have
  to come out the same to the last digit.
- **Counted twice, on the real data too.** The replay job counts the buyers in Python, and
  dbt counts them again in SQL. A check compares the two for every week. On made-up rows,
  every table of both jobs is worked out a second time in plain Python.
- **The logs name no result.** The logs of the jobs are public. They show counts and times,
  never how good a model is, and the log of the replay does not even name the model.
- **The pages cannot drift from the tables.** A test writes each page of results once more
  and compares. This walkthrough is typed by hand, so another test makes sure that each of
  its figures stands on another page as well, and that it gives the verdicts of the saved
  tables.

## Step 2.1: what is predicted, and what a model may know

**The target.** For one customer and one week: does the customer buy at least one piece in
that week? A week runs from Wednesday to Tuesday, and the answer is yes or no.

**Who gets a score.** Every customer who bought in the 52 weeks before the week. That is
between 961,466 and 1,002,318 customers a week. Somebody who never bought, or whose last
purchase is more than a year old, has no score.

**The features.** How recently, how often and how much the customer bought in the 52 weeks
before the week: 16 numbers in step 2.1, and 30 since step 2.2. All of them are whole numbers,
so they come out the same at every build.

**Three things the first look taught us.**

1. **"Yes" is rare.** Over the 40 weeks to learn from, 6.7% of the scored customers bought in
   their week: 4.4% in the lowest week and 11.8% in the week with Black Friday. A model that
   always says "no" would be right most of the time and useless. So a model is judged by the
   buyers it finds, not by its share of right answers.
2. **Some buyers cannot be found.** 11.4% of a week's buyers had no score, because they had
   not bought in the 52 weeks before. No model that is built on purchases can find them.
3. **Single features already say a lot.** Of the customers whose last purchase was 1 to 7
   days ago, 17.8% bought in the following week. Of those whose last purchase was 183 to 364
   days ago, 1.8% did. A model has to beat a simple rule of that kind to be worth having.

The page of [step 2.1](../target_and_features.md) has the rules, five charts and what the
figures cannot say.

## Step 2.2: thirteen models, three blends and one simple rule

**What the owner asked for.** The design named one model, LightGBM. On 26 Dec 2026 the owner
asked for more: engineer more features first, then try many kinds of models and find the best
one. So 14 features were added, which makes 30. From them the job works out more numbers,
such as the pieces per shopping day and the usual wait between two weeks with a purchase, and
a model is given 55 inputs in all. The candidates were a logistic regression, a polynomial
regression, two decision trees, a random forest, gradient boosting from three libraries in
six settings and two neural networks, together with three blends that average the scores of
several models.

**The measure.** In each week the scored customers stand in a line, the one with the highest
score first. The measure is the share of the week's buyers who stand in the top tenth of that
line. A tenth picked by chance would hold 10% of the buyers.

**The comparison.** On the 8 selection weeks the 13 models lie within 0.9 points of each
other, from 34.7% to 35.6%. The better of the two simple rules, "Bought most often", found
34.5% there. The best one is "Neural network, 3 layers".

**The verdict of step 2.2: the best model beats the simple rule.** Over the 12 judging weeks
together it found 34.2% of the buyers in its top tenth of the customers, and the rule found
33.0%. It found more than the rule in 12 of the 12 weeks, and at least 10 were asked for.

**How to read that.** The model wins, and the lead is small: it found 283,509 buyers where
the rule found 273,336, which is 3.7% more. A rule that needs no model gets most of the way.
The new features added little as well: with the same settings, LightGBM found 739 more of
446,991 buyers from all 55 inputs than from the 16 features of step 2.1. And the model leans
most on how often a customer bought, which is what the simple rule sorts by.

The page of [step 2.2](../model_comparison.md) has every candidate, six charts and what the
figures cannot say.

## The replay: twelve weeks the model had never seen

**The question.** The model had beaten the simple rule on the 12 judging weeks. Would that
hold on weeks that had no part in building it? The last 12 weeks of the data, from 1 Jul to
22 Sep 2020, had been kept back for this. Until the replay, nobody had looked at who bought
in them.

**How it went.** The best model of step 2.2 learned once more, from all 40 weeks before the
live weeks: 39,135,636 customer-weeks. Then it gave every scored customer a score for each
of the 12 live weeks, 11,832,242 scores in all. Only after all the scores were fixed did the
job read who bought. The model was not trained again as the weeks went by.

**The rules came first.** What is replayed, with which model and what counts as holding up
was pushed before the job ran on real data. The code that writes the page, with a sentence
for either outcome, was pushed while the job was still running.

**The model holds up in the replay.** Over the 12 live weeks together the model found 31.9%
of all buyers in its top tenth of the customers, and the rule "Bought most often" found
31.1%. Counted among the buyers with a score, which is the measure of step 2.2, that is 35.4%
for the model and 34.5% for the rule. The model found more than the rule in 12 of the 12
weeks, and at least 10 were asked for.

|  | Judging weeks, step 2.2 | Live weeks, the replay |
| --- | ---: | ---: |
| The model: buyers with a score found in the top tenth | 34.2% | 35.4% |
| The rule "Bought most often" | 33.0% | 34.5% |
| Weeks in which the model found more than the rule | 12 of 12 | 12 of 12 |

**Five things the replay taught us.**

1. **The result of step 2.2 was not luck.** On weeks that had no part in picking or judging
   the model, it is ahead of the rule again, and in every week.
2. **The lead is still small.** The model found 292,876 buyers where the rule found 285,376,
   which is 2.6% more. A team without a model would lose little by sorting its customers by
   how often they bought.
3. **A tenth of the customers stands for a third of the week.** Of the customers in the
   model's top tenth, 24.8% bought in their week, against 7.0% of all scored customers. They
   bought 33.5% of all pieces sold in the live weeks, and 34.7% of everything spent in them
   was theirs.
4. **Some buyers stay out of reach.** 9.8% of the buyers of the live weeks had no score,
   because they were new or back after more than a year. That is why the share of all buyers
   is lower than the share of the buyers with a score.
5. **The scores are a good order and a rougher forecast.** Added up, the scores of a week
   are the number of buyers that the model expects. Over the 12 weeks that was 817,548, and
   827,494 bought: 1.2% too low. In a single week it was off by up to 10.1%. The model is
   given nothing about the time of the year, so it expects much the same number of buyers in
   every week, while the real number moves. And in the top tenth the forecast was 17.7% too
   low. A team that only chooses whom to reach needs the order. A team that plans how many
   orders to expect has to treat the forecast with more care.

**What it cannot say.** The live weeks are 12 weeks of one summer, and the weeks around
Black Friday are not among them. And like every result of this stage, the replay says who is
likely to buy. It does not say whose buying a message would change.

The page of [step 2.3](../replay.md) has every week, four charts and what the figures cannot
say.

## A mistake found on the way

Before the page of the replay writes a sentence, its code makes sure that the saved tables
support that sentence. When the page was written for the first time, one of these tests
stopped it: the spend of each live week in the table of the replay was not exactly the spend
that step 1.2 had counted for that week.

Nothing was wrong with the tables. The replay adds the spend up from prices rounded to a
billionth of a price unit, so that the sum comes out the same at every build. Step 1.2 adds
up the prices as they are. The two sums differed by about two parts in a billion. The check
in dbt allows for that rounding, and it had passed. The test in the code of the page was
stricter than the rounding allows, and the made-up prices of the tests were too round to
show it.

The limit was set to the one of the check in dbt, and a new test makes the two sums differ
by rounding. No figure changed. [decisions.md](../decisions.md#during-stage-2) lists this,
as it lists everything that was changed after a result was known.

## What was decided

- **A customer gets a score if they bought in the 52 weeks before the week.** The page of
  each step counts the buyers who have no score for that reason.
- **The last 12 weeks were kept back until the replay.** While the models were built and
  compared, no model learned from those weeks, and nobody looked at who of the scored
  customers bought in them. Two things were known about them: how much was sold in each
  week, which step 1.2 had shown for every week of the data, and how many customers get a
  score.
- **Thirteen models and three blends in place of one model.** The owner's ask of 26 Dec 2026
  changed the frozen design at this one point, and the design marks it.
- **The best model is named on the selection weeks, by a rule that was fixed in advance.** A
  blend is only the best one if it finds clearly more buyers than the best single model. It
  did not, so the best one is a single model.
- **The read-out of the replay shows both shares, all buyers first.** The owner decided this
  on 26 Dec 2026. The share of the buyers with a score stands next to it, because that is
  the measure of step 2.2.
- **The model of the replay learned once, from all 40 weeks before the live weeks,** and was
  not trained again as the weeks went by.
- **No label for reduced prices is an input of a model.** The markdown check of stage 1 said
  "no", and the owner decides at stage 3 what follows from it.

[decisions.md](../decisions.md#during-stage-2) has every decision of the stage with its
reason.

## Where human judgement comes in

A library can train a model in one line. It cannot say what the model is for, or when its
result may be believed. In this stage that was the analyst's part:

- Saying what "likely to buy" means: which customers, which week, and what counts as a yes.
- Choosing a measure that a marketing team can use. "Share of right answers" would have made
  a useless model look good, because most customers do not buy in a given week.
- Setting a simple rule next to every model, and saying plainly how small the lead is.
- Keeping weeks back, twice, and using each set once. The best of many models is partly the
  luckiest one, and only weeks that picked nothing can show how much of its lead is real.
- Writing down what counts as success before looking, and reporting the result as it came
  out.
- Saying what the result cannot tell. The model finds customers who are likely to buy. It
  does not say whether a message or a discount would change what they do. That is the
  question of stage 3.

## What it cost

Nothing. Everything in BigQuery takes 7.07 GiB of the 10 GiB that are stored for free. At
the end of stage 1 it was 6.36 GiB: the scores of the judging weeks and of the live weeks are
the largest new tables. A build of the full tables reads 43.16 GiB and a run of the checks on
the sample about 5.7 GiB. BigQuery reads the first 1,024 GiB of a month for free. The models
learned on the free machines of GitHub: the comparison of all 16 candidates took 42 minutes,
and the replay 27 minutes.

## What is still open

- **The data for the discount question.** The coupon test cannot be used, and the owner has
  been asked to confirm its agreed replacement. Stage 3 needs that answer first. On
  26 Dec 2026, right after this stage, the owner put the question aside: the customers are
  understood first.
- **The markdown habit of step 3.3.** It is not built as designed. The owner decides before
  step 3.3 whether it is left out or whether a narrower label is tried as a second attempt.
- **What the owner can change in this stage.** Who gets a score, the features, the list of
  models, the split of the weeks and the rules of the replay. Each change is a new run with a
  new result, written down before it is looked at.
- **The sales channels.** Which is the shop and which is online is not confirmed.
- **The free trial.** Before about 24 Mar 2027 the owner activates the full Google Cloud
  account and then sets the daily limit on queries.

## Words used in this stage

| Word | What it means here |
| --- | --- |
| Target | What the model has to predict: does the customer buy at least one piece in the week? |
| Feature | A fact about a customer that the model is given, worked out from purchases before the week |
| Cut-off date | The first day of the week that is predicted. Nothing from that day on may be used |
| Score | A number between 0 and 1 that a model gives a customer for a week: how likely they are to buy |
| Scored customer | A customer who gets a score for a week, because they bought in the 52 weeks before it |
| Customer-week | One customer who gets a score in one week. The rows that a model learns from |
| Simple rule | A way to put the customers in a line without a model, such as "who bought most often comes first" |
| Top tenth | The first tenth of the scored customers of a week, when they stand in a line with the highest score first |
| Training weeks | The weeks that every model learns from |
| Selection weeks | Later weeks that pick the best model |
| Judging weeks | Weeks after those, on which the best model is tried against the simple rule, once |
| Live weeks | The last 12 weeks of the data, kept back for the replay |
| Blend | The average of the scores of several models |
| Replay | Scoring past weeks as if each were the coming week, and only then counting who bought |
| Forecast | The number of buyers that the model expects in a week: the scores of the week, added up |

## Next

The owner changed the plan right after this stage, on 26 Dec 2026. Stage 2B comes next: who
the customers are. It sorts the customers into plain groups, describes each group and shows
how customers move between the groups. The owner also changed the tool of the dashboard: it
is built in Power BI, connected to BigQuery, and not in Streamlit.

Stage 3 follows it and asks who really needs a discount. It starts with step 3.1, which needs
a real random test from another company. The owner's choice of that test comes first.
