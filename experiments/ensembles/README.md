# Ensembles: do several models together find more buyers than the best single one?

This is a side experiment. The owner asked for it on 27 Dec 2026: try many combinations of
models, such as XGBoost together with the neural network, and ensembles of trees, each
combination on its own, in a folder of its own, while the build of the product goes on.

It is not a step of `docs/design.md`, and it changes nothing in the product. It reads the
features and the answers that the product built, through the product's own code, and it
writes nothing into the warehouse. The best model of the product stays the one that the
comparison of step 2.2 named, whatever comes out here. If a combination does better, that is
something for the owner to decide on, not something this folder decides.

This page says what is tried and by which rules. Every rule here was written down before
the experiment ran on real data for the first time. The results get a page of their own in
this folder, `RESULTS.md`, once the experiment has run.

## What an ensemble is, and what step 2.2 already knows

An ensemble is several models that answer together. Different kinds of models make different
mistakes, so an answer that several of them agree on can be better than the answer of each.

Step 2.2 compared 13 models and 3 "blends" on the question "who buys in the next week?"
([docs/model_comparison.md](../../docs/model_comparison.md)). A blend there is the plain
average of the chances of two or three models. The best single model, "Neural network, 3
layers", found 159,262 of the 446,991 buyers of the selection weeks in its top tenth of the
customers. The best blend, XGBoost with that network, found 159,341: 79 more. The rule of
step 2.2 asks a blend for one more buyer in every thousand, which is 447 more, so no blend
earned its place.

Three blends are not many. This experiment tries 517 combinations, in six ways.

## The single models

Eight models can be part of a combination. Seven are candidates of step 2.2 and learn here
through the very code of step 2.2, with every setting they have there. One is new.

| Code | Model | Where it comes from | Learns from |
| --- | --- | --- | --- |
| N3 | Neural network, 3 layers | step 2.2, its best model | every row |
| N2 | Neural network, 2 layers | step 2.2 | every row |
| XG | XGBoost, 500 trees | step 2.2 | every row |
| LG | LightGBM, 500 trees | step 2.2 | every row |
| GB | Gradient boosting, scikit-learn | step 2.2 | 2,000,000 rows drawn by chance |
| RF | Random forest | step 2.2 | the same 2,000,000 rows |
| ET | Extra trees | new here | the same 2,000,000 rows |
| LR | Logistic regression | step 2.2 | the same 2,000,000 rows |

XG, LG, GB, RF and ET are ensembles of trees themselves: each is many trees that answer
together. "Extra trees" works like the random forest, but each question of a tree is asked
at a value drawn by chance, so its trees differ more from each other. It has the settings of
the forest: 200 trees, each grown on a tenth of the rows, with at least 100 rows in a leaf.
No setting of it was tried out on real data before it was written down.

The network and XGBoost draw things by chance when they learn: the network its starting
weights and which units it switches off, XGBoost the rows and inputs of each tree. So both
are also trained from further random starts: the network from five in all, XGBoost from
three. The first start is the one of step 2.2, so the first model is the model of the
product. The other starts show how much of a difference between two lines is luck.

## The combinations

| Way | What it does | How many |
| --- | --- | ---: |
| Average of chances | The chances of the models are averaged. This is the blend of step 2.2. Every set of two or more of the eight models is tried. | 247 |
| Average of places | Each model puts the customers of a week in a line. A customer's place in each line is averaged, not the chance. The same 247 sets. | 247 |
| Weighted average | XGBoost and the network, with 10, 20, 30, 40, 60, 70, 80 or 90 percent of the weight on XGBoost. | 8 |
| Seed bag | The same model from several random starts, averaged: the network from 2, 3, 4 and 5 starts, XGBoost from 2 and 3, both bags together, and both with LightGBM. | 8 |
| Stack | A small logistic regression learns how much weight the score of each model gets. Five sets of models: N3 and XG. N3, XG and LG. The three kinds of boosting. All five tree ensembles. All eight models. | 5 |
| Cascade | One model is given the score of another as a 56th input: the network with the score of XGBoost, and XGBoost with the score of the network. | 2 |

With the two simple rules of step 2.2 and the 14 single models, that makes 533 lines of
customers. `plan.py` holds the list.

## The three rounds

A round lets the models learn from some weeks and then scores the weeks that follow. The
weeks are the ones of step 2.2 and step 2.3.

| Round | Learns from | Scores |
| --- | --- | --- |
| 1 | the 20 training weeks, 25 Sep 2019 to 11 Feb 2020 | the 8 selection weeks, 12 Feb to 7 Apr 2020 |
| 2 | those 28 weeks | the 12 judging weeks, 8 Apr to 30 Jun 2020 |
| 3 | those 40 weeks | the 12 live weeks, 1 Jul to 22 Sep 2020 |

A stack and a cascade have to learn something from scores. A model's score for a row it has
learned from is too sure of itself, so those scores would teach the wrong thing. Every round
therefore begins with a **practice**. The eight models learn from all but the last weeks of
the weeks to learn from and score those last weeks, the practice weeks. A stack learns its
weights from the scores of the practice weeks, and the second model of a cascade learns from
the practice weeks. Then every single model learns once more, from all weeks of the round.
In round 1 the practice weeks are the last 8 training weeks. In rounds 2 and 3 they are the
weeks that the round before scored.

So nothing in a round is learned from a week that the round scores, or from a later one. The
second model of a cascade learns from fewer weeks than the other models, 8 or 12. That is
the price of keeping the order of time.

## How a line is measured, and when a combination earns its place

The measure is the one of step 2.2. The scored customers of a week stand in a line, best
first. The top tenth of the line is taken, and the week's buyers in it are counted. A line
is judged by the buyers it found over all weeks of a round.

- **The single model to beat** is the model of the pool that found the most buyers in the
  selection weeks, with the random start of step 2.2. The other starts do not count for
  this: picking the luckiest start would be no fair bar.
- **The best combination** is the one of the 517 that found the most buyers in the selection
  weeks. On a tie the one with fewer models wins, then the one that comes first in the list.
  It is named in round 1 only. Rounds 2 and 3 do not name anything.
- **A combination earns its place** if it finds at least one more buyer for every 1,000
  buyers than the single model to beat. This is the rule of step 2.2 for a blend: several
  models cost several times the work in every week, so they have to pay for it.
- **The verdict is "yes"** only if the best combination earns its place in all three rounds:
  on the selection weeks that named it, and again on the judging weeks and on the live weeks,
  each time against the same single model, with every model trained anew for the round.

Three more things are reported, and they decide nothing: in how many weeks a combination was
ahead, how far the random starts of the same model lie apart, and how good the scores are as
chances (the log loss, and the buyers a line expected in its top tenth next to the buyers
that were there).

## What keeps it honest, and what it cannot show

- **No look ahead.** The job reads the answers of the weeks to learn from. It reads the
  scored weeks without their answers, lets every single model and cascade give its chances,
  and only then reads who bought. After that nothing learns: a combination is a sum of
  those chances, with weights that were fixed before. Tests take the answers of the scored
  weeks away, turn them round, and remove every later purchase, and the chances have to come
  out the same.
- **It counts like the product.** On the made-up rows of the tests, round 1 gives the counts
  that the comparison of step 2.2 wrote for the same models. With the network named as the
  best model, round 2 gives the scores of the likely-buyer job and round 3 the counts of the
  replay. On the real data, the page of the results sets the experiment's counts next to
  the saved ones of the product.
- **Another machine, another last digit.** Each round runs on a machine of GitHub of its
  own, and the product ran on others. A network multiplies tables of numbers through a
  library that has routines of its own for each kind of processor, and they round the last
  digit of a sum differently. A network learns in many small steps, so on another kind of
  processor it ends a little elsewhere. In a test on random numbers, 2 of the 1,000
  customers in its top tenth were other customers, while XGBoost and LightGBM came out the
  same to the last digit. So the count of a network in this experiment need not be the count
  of the same network in the product to the last buyer. Inside a round every line is
  measured on the same machine. The log of each round names its processor.
- **Many tries.** With 517 combinations, the one that comes out first on the selection weeks
  is partly the luckiest. That is why it is named there and then has to show itself twice
  more, on weeks that had no part in naming it.
- **The later weeks have been looked at before.** Step 2.2 and step 2.3 have shown how the
  network and the simple rule did in the judging weeks and in the live weeks. No combination
  of this experiment was tried on them before its rules were written. But they are no longer
  weeks that nothing has looked at, and this page does not claim that they are.
- **One year of data.** All three rounds lie between February and September 2020, a year in
  which nothing was sold through one of the two channels for five weeks.
- **Public rules.** The repository and the logs of its jobs are public. A round prints five
  small tables of totals and nothing else: no customer, no score of a customer, and no
  count of 1 to 9 customers. A trial on a tenth of the customers prints no table at all.
- **Nothing is kept.** A round writes nothing into the warehouse and uploads no file. While
  its models learn, their inputs lie in a temporary file on the disk of GitHub's machine,
  because the largest round needs more memory than that machine has. The file is deleted
  before the round ends, and the machine is thrown away after the job.

## How it is run

The data is in BigQuery, and only a job on GitHub holds the key. The job "Ensemble
experiment" (`.github/workflows/ensemble_experiment.yml`) first runs the tests of this
folder and then the three rounds next to each other, each on a machine of its own:

    uv run python -m experiments.ensembles.job --target bigquery --round 1

It starts when `run_request.txt` changes on the branch of the experiment, or by hand in the
Actions tab. The first word of that file is `sample` for a trial or `full` for the
experiment. Afterwards the tables are read out of the log of each round and saved below
`results`, and the page of the results is written from them:

    uv run python -m experiments.ensembles.collect --log round_1.txt --run 1234 --job 5678
    uv run python -m experiments.ensembles.report

Nobody types a result into the page of the results: code writes it from the saved tables.
The code of the page was written and pushed before the experiment printed its first result
on the full data, so the page says what it would have said for any outcome.

One passage of the page came later, and this is why. The first two rounds showed something
the page had no words for. On the judging weeks two other single models found a few more
buyers than the single model to beat, and the page called that model "the best single model"
in every round. That read as if it had found the most buyers in every round. So a passage
was added that says how firm its first place is: which single models were ahead of it in
the later rounds, how its lead on the selection weeks compares with its own random starts,
and how the best combination does against the single model with the most buyers of each
round. It stands at the end of section 2, in one line of the short answer and in one line
of "What this means". It was written after rounds 1 and 2 had been read and before anything
of round 3 had been read. It is tested for every outcome like the rest of the page. It
changes no rule, no line that is measured and no verdict: the single model to beat is still
the one that the rule named on the selection weeks.

Three more things were mended after all three rounds had been read, at the first reading of
the real page. None of them changes a rule, a count or the verdict.

- The table in section 3 got two more lines. On the live weeks 427 combinations cleared
  the bar against the single model to beat. The table did not say that a single model had
  cleared it there as well. The new lines count the combinations against the single model
  that found the most buyers in each round.
- The first point of "What this means" ended with "The best model of step 2.2 stays". The
  point after it says that one single model was ahead by as much as the bar on the live
  weeks, and that the choice is the owner's. The two did not fit together. When a single
  model is that far ahead, the first point now says only that no combination goes into the
  product.
- In the last chart the words "The best on the selection weeks" lay on the dots. They stand
  above the two plots now.

## What was decided afterwards

On 28 Dec 2026 the owner asked whether this is enough modelling and whether the model can
still get better, and left the answer to Claude. The answer: the work on the model that says
who is likely to buy ends here, and "Neural network, 3 layers" stays the model of the
product. The owner can overturn that at any time. It is a decision and not a result, so it
stands here and not on the page of the results.

- **The product uses only the order of the customers.** The discount score, as it was
  designed on 28 Dec 2026, takes a customer's place in the model's order as its first part.
  The final list shows the chance of buying as "high" or "low". Nothing reads a score as a
  chance. Setting the chances right leaves the order as it is, so it would change nothing
  in the product.
- **More models add next to nothing.** The 13 models of step 2.2 lie within a point of each
  other, and no combination of this experiment earned its place. "XGBoost, 500 trees" found
  303 more buyers than the network on the judging weeks and 1,324 more on the live weeks,
  of more than 800,000 buyers each time. On the selection weeks it found fewer than the
  network.
- **No week is left that nothing has looked at.** A new model could only be compared on
  weeks that were already seen. A change of the model would also mean building the discount
  score again, which is being built on the network's order.

Two ideas could still help. Both stood in `docs/improvements.md` before this experiment, and
that list is looked at after stage 7: telling the model which kinds of products a customer
buys, and setting the chances right. This experiment shows a catch in the second one. The
network's forecast for its top tenth was 6.4% too high on the selection weeks, 23.6% too low
on the judging weeks and 15.6% too low on the live weeks. So a fixed correction that is
learned on one stretch of weeks need not fit the next.

## The files

| File | What it holds |
| --- | --- |
| `plan.py` | The single models, the 533 lines, the three rounds, and the rule that names the best combination. |
| `members.py` | How a single model, a stack and a cascade learn. |
| `combine.py` | How scores become one line of customers, and how a line is measured. |
| `job.py` | One round, from reading the features to printing the tables. |
| `tables.py` | The five tables of a round, and the rules they pass before they are printed. |
| `collect.py` | Saves the printed tables of a round below `results`. |
| `report.py` | Writes the page of the results from the saved tables. |
| `report_charts.py` | Draws the charts of that page. |
| `tests/` | Tests on made-up numbers and on the made-up world of the product's tests. |

The tests of this folder are run with `uv run pytest experiments/ensembles/tests`.
