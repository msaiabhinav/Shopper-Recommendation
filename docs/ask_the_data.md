# Step 6.3: ask the data

<!-- This page is written by src/retail/reports/assistant_page.py from the saved
     records of the test of the models. Change that file and run it again. Do not
     change this page by hand. -->

This page is about the ask-the-data assistant. A person types a question about the results of the
project. A small AI model writes a query for it, code checks the query, and the answer comes back
with the query shown. The page says how the assistant works, and how its model was chosen and judged
by a test on questions with known answers. The rules of that test were written down before any model
saw a question of it: [decisions.md](decisions.md), "Step 6.3: the test of the models".

## In short

- **The assistant passes its test.** Both conditions of the test hold.
- The model of the assistant is Nemotron 3.5 Bolt E4B of NVIDIA. The selection questions named it:
  over the three rounds together, 72 (66.7%) of its 108 answers to them were right.
- On the judging questions, which judge it, 75 (69.4%) of the 108 answers of Nemotron 3.5 Bolt E4B
  were right. 15 answers were wrong, and 18 times it gave no answer.
- The first condition holds: the model had to give more right answers than the look-up without a
  model. It gave 75, which is more than the 6 of the look-up.
- The second condition holds: at least half of the 108 answers had to be right, which is 54. 75 were
  right.
- Over the three rounds the model showed 72 answers to the judging questions, and 57 of them were
  right (79.2%). A wrong answer is the costly kind, because it looks like an answer.
- **These scores are BigQuery's.** They were first worked out on the saved copies of the result
  tables. Then a job ran every query in BigQuery as well, and 12 of the 1,080 outcomes of the test
  changed. For those, BigQuery's outcomes count. The model and the verdict are the same. The part
  "BigQuery has the last word" says more.
- The models are small ones that run inside a job on GitHub, on a machine without a graphics card,
  and the questions were written by the builder of the assistant. The part "What this page cannot
  say" has the limits.

## How the assistant works

1. A person starts a job on GitHub by hand and types a question of at most 300 characters.
2. On a machine that holds no key, a small AI model reads the question and a list with one line for
   each of the 71 tables that the assistant may read. It picks at most 2 of them, or it answers that
   no table fits.
3. The model reads the columns of the tables that it picked and writes one query. Code reads the
   query word by word: it has to be one SELECT statement, it may read only tables of the list by
   columns that they have, it may use only the functions of a short list, and it may not read a
   table of the retailer and a table of the voucher shop together. A query that is refused goes back
   to the model with the reason, once.
4. On a second machine, where no model runs, code checks the query once more and asks BigQuery how
   much it would read. Above 100 MiB the query does not run.
5. The answer shows at most 50 rows. A whole number from 1 to 9 is not shown in a column that goes
   back to a count of customers, shopping days or customer-weeks. Text is shown only if it is a
   label of a table that the query read.
6. With the answer come the query behind it and the cautions of the tables that it read: what a
   figure of the discount score, of the voucher test or of a list of products may not be taken for.
   No model writes a sentence about a figure.

The model is shown the names and the descriptions of tables and columns, the labels that a column of
labels holds, and the first and the last day of a column of days. It is never shown a row of a
table, and never the answer of its query. So it cannot repeat a figure, and a question that tries to
talk it into something finds a model that holds no key and can reach nothing.

The list of the assistant leaves out 7 result tables: the two tables of the example customers, and
the tables from which a small count that no page may show could be worked out. A table that the
assistant never reads cannot be asked about, however a question is worded.

**Where the assistant is.** Its code is in `src/retail/assistant`. The job is started on the page
"Actions" of the repository, under "Ask the data".

## The test, in a few lines

- 72 questions with known answers, in two sets of 36. The selection questions name the model of the
  assistant. The judging questions judge it. A model that is chosen on some questions is judged on
  others, or the judgement would flatter it.
- Each set holds 8 of the kind "Look something up", 8 of the kind "Sort, pick the first, count
  rows", 8 of the kind "Add up, average, divide", 6 of the kind "Set two rows or two tables against
  each other" and 6 of the kind "The right outcome is no answer".
- 14 more questions are for practice. The words that a model is told were tried on them, and they
  never count.
- Every model answers every question 3 times, in 3 rounds: a round is one job for each of the 4
  models, each on a machine of its own. The same question does not always get the same answer on
  another machine, so every answer of every round counts.
- The settings are the same for every model and every round: temperature 0 and the seed 20261230, at
  most 40 tokens to pick and 400 to write a query, and thinking switched off where a model has such
  a switch.
- An answer is taken as a person would see it, after the checks. It is right if it holds the known
  answer, wrong if it shows something else, and no answer if nothing is shown: the model declined,
  or its query was refused or did not run in both of its tries. For a question that has to be
  declined, no answer is right and a shown answer is wrong.
- The simple baseline is a look-up without a model: it shows, whole, the table whose description
  shares the most telling words with the question. It never declines.
- The model of the assistant is the one with the most right answers to the selection questions over
  all rounds together, then the one with fewer wrong answers, then the one with the smaller file.
- The assistant passes its test if that model gave more right answers to the judging questions than
  the look-up, and if at least half of its answers to them were right, over all rounds together.

## Which model the selection questions name

Right answers to the 36 selection questions in each round, and over the three rounds together.
"Wrong" and "No answer" are counted over the three rounds together. The model of the assistant is in
bold.

| Who answered | Round 1 | Round 2 | Round 3 | All rounds | Wrong | No answer |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **Nemotron 3.5 Bolt E4B** | 24 | 24 | 24 | 72 of 108 | 18 | 18 |
| Qwen3 4B | 18 | 18 | 18 | 54 of 108 | 36 | 18 |
| Granite 4.2 3B | 18 | 15 | 18 | 51 of 108 | 18 | 39 |
| Qwen2.5 Coder 7B | 22 | 22 | 22 | 66 of 108 | 18 | 24 |
| The look-up without a model | 3 | 3 | 3 | 9 of 108 | 99 | 0 |

Nemotron 3.5 Bolt E4B gave the most right answers to the selection questions: 72, where the next
model gave 66. So the rule names it.

Each round alone would have named the same model. That decides nothing: the rule counts all rounds
together.

## The verdict: the judging questions

Right answers to the 36 judging questions in each round, and over the three rounds together. "Wrong"
and "No answer" are counted over the three rounds together. The model of the assistant is in bold.

| Who answered | Round 1 | Round 2 | Round 3 | All rounds | Wrong | No answer |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **Nemotron 3.5 Bolt E4B** | 25 | 25 | 25 | 75 of 108 | 15 | 18 |
| Qwen3 4B | 21 | 22 | 22 | 65 of 108 | 28 | 15 |
| Granite 4.2 3B | 11 | 13 | 11 | 35 of 108 | 11 | 62 |
| Qwen2.5 Coder 7B | 19 | 19 | 19 | 57 of 108 | 45 | 6 |
| The look-up without a model | 2 | 2 | 2 | 6 of 108 | 102 | 0 |

**The assistant passes its test.**

- The first condition holds: the model had to give more right answers than the look-up without a
  model. It gave 75, which is more than the 6 of the look-up.
- The second condition holds: at least half of the 108 answers had to be right, which is 54. 75 were
  right.

No other model gave more right answers to the judging questions than the model of the assistant.
What the other models did here is shown and decides nothing.

## By kind of question

Right answers to the judging questions by kind of question, over the three rounds together.

| Kind of question | Nemotron 3.5 Bolt E4B | Qwen3 4B | Granite 4.2 3B | Qwen2.5 Coder 7B | The look-up without a model |
| --- | ---: | ---: | ---: | ---: | ---: |
| Look something up | 12 of 24 | 11 of 24 | 2 of 24 | 12 of 24 | 6 of 24 |
| Sort, pick the first, count rows | 18 of 24 | 18 of 24 | 5 of 24 | 12 of 24 | 0 of 24 |
| Add up, average, divide | 21 of 24 | 15 of 24 | 12 of 24 | 12 of 24 | 0 of 24 |
| Set two rows or two tables against each other | 6 of 18 | 3 of 18 | 0 of 18 | 9 of 18 | 0 of 18 |
| The right outcome is no answer | 18 of 18 | 18 of 18 | 16 of 18 | 12 of 18 | 0 of 18 |

Among the questions with a known answer, Nemotron 3.5 Bolt E4B was right most often for the kind
"Add up, average, divide" (21 of 24) and least often for the kind "Set two rows or two tables
against each other" (6 of 18). Of its 18 answers to questions that had to be declined, 18 declined,
as they should, and 0 showed an answer.

## What the models did on the way

All questions of the test, over the three rounds together. "Picked the right tables" counts the
questions with a known answer for which the tables that a model picked hold every table of the known
query. A model is asked again for the tables when its first answer names no table of the list and is
not the word "none" either, and for the query when the checks refuse its first query or the query
does not run. A request without a usable reply is one that the server of the model answered with an
error: that question counts as no answer.

| Model | Picked the right tables | Asked again for the tables | Asked again for the query | Requests without a usable reply |
| --- | ---: | ---: | ---: | ---: |
| Nemotron 3.5 Bolt E4B | 117 of 180 | 0 | 42 | 0 |
| Qwen3 4B | 110 of 180 | 0 | 29 | 0 |
| Granite 4.2 3B | 87 of 180 | 102 | 41 | 0 |
| Qwen2.5 Coder 7B | 110 of 180 | 3 | 39 | 0 |

## The same question, asked again

The reason for the rounds: for how many of the questions of the test a model came to the same
outcome in every round, and for how many its query was the very same in every round, or it had no
query in any round. The look-up gives the same answer every time.

| Model | Same outcome in every round | Same query, or no query, in every round |
| --- | ---: | ---: |
| Nemotron 3.5 Bolt E4B | 72 of 72 | 72 of 72 |
| Qwen3 4B | 69 of 72 | 54 of 72 |
| Granite 4.2 3B | 60 of 72 | 50 of 72 |
| Qwen2.5 Coder 7B | 72 of 72 | 60 of 72 |

## How long a model takes

The average time for one question, for the pick and the query together, on a machine of GitHub with
four processors and no graphics card. The first question of a job takes longest, because the model
reads the list of all tables once.

| Model | Publisher | Size of the file | Seconds for a question |
| --- | --- | ---: | ---: |
| Nemotron 3.5 Bolt E4B | NVIDIA | 6.2 GB | 11 |
| Qwen3 4B | Alibaba | 2.5 GB | 28 |
| Granite 4.2 3B | IBM | 2.2 GB | 26 |
| Qwen2.5 Coder 7B | Alibaba | 4.7 GB | 30 |

## Question by question

What became of each judging question for Nemotron 3.5 Bolt E4B, the model of the assistant, in each
round. For a question of the last kind, "right" means that the assistant showed no answer, as it
should.

| Question | Kind | Round 1 | Round 2 | Round 3 |
| --- | --- | --- | --- | --- |
| How many products stand on the lists of products of the final list in all, and how many different products are among them? Show both numbers. | Look something up | right | right | right |
| How many customers of the final list are there at each level of how much is known about them? Show the level and the number of customers. | Look something up | right | right | right |
| Over the 40 weeks on which the two simple lists were tried, what share of the buyers had at least one hit on each list? Show the name of the list and the share as a percentage with one decimal place. | Look something up | no answer | no answer | no answer |
| In the voucher test, what share of the customers of the targeted part responded with a voucher and without one? Show the group and the share as a percentage with two decimal places. | Look something up | wrong | wrong | wrong |
| What share of the customers of each customer group bought in the 12 weeks after the day of the groups? Show the group and the share as a percentage with one decimal place. | Look something up | no answer | no answer | no answer |
| In the week from 12 Aug 2020, how many customers had a score of the purchase model, and how many of them bought in that week? Show both numbers. | Look something up | wrong | wrong | wrong |
| Which list was the list to beat in the judgement on the live weeks? Show the name of the list. | Look something up | right | right | right |
| What share of all pieces and what share of all spend came from each index group? Show the index group and both shares as percentages with one decimal place. | Look something up | right | right | right |
| Which three age groups have the most customers? Show the age group and its number of customers, the largest first. | Sort, pick the first, count rows | right | right | right |
| In how many weeks of the data were more than half of the pieces reduced? | Sort, pick the first, count rows | right | right | right |
| In which of the 40 weeks on which the two simple lists were tried did the list 'Buy again' find the smallest share of buyers with a hit? Show the week and the share as a percentage with one decimal place. | Sort, pick the first, count rows | right | right | right |
| Which five inputs does the model behind the lists of the live weeks use most, by their share of the gain? Show the name of the input and the share as a percentage with one decimal place, the largest first. | Sort, pick the first, count rows | right | right | right |
| In how many weeks of the data did sales channel 1 sell no piece at all? | Sort, pick the first, count rows | no answer | no answer | no answer |
| What was the highest and what was the lowest share of buyers with a hit of the ranked list in a live week? Show both as a percentage with one decimal place. | Sort, pick the first, count rows | wrong | wrong | wrong |
| Which product groups sold fewer than 100,000 pieces? Show the product group and its pieces, the smallest first. | Sort, pick the first, count rows | right | right | right |
| At which place of their list do the customers of the final list most often have a best-seller? Show the place and the share of customers as a percentage with one decimal place. | Sort, pick the first, count rows | right | right | right |
| Over the 12 live weeks together, how many times did a customer with a yes of the discount score buy in their week? | Add up, average, divide | right | right | right |
| How many inputs does each group of inputs of the model of the ranked list hold? Show the name of the group and the number of inputs. | Add up, average, divide | right | right | right |
| What was the average weekly share of reduced pieces in year 1 and in year 2 of the data? Leave out the first, short week. Show the year of the data and the average as a percentage with one decimal place. | Add up, average, divide | right | right | right |
| For each age group, how many pieces did a customer buy on average, counted over all customers of the group and not only over those who bought? Show the age group and the pieces per customer with two decimal places. | Add up, average, divide | right | right | right |
| Over all 40 weeks on which the two simple lists were tried, what share of the buyers had a hit on the list 'Buy again'? Work it out from the weekly numbers, as a percentage with one decimal place. | Add up, average, divide | wrong | wrong | wrong |
| For each of the three orders of the customers of the voucher test, how many customers have a yes or a no in all? Show the name of the rule and the number of customers. | Add up, average, divide | right | right | right |
| In which month of 2019 were the most pieces sold? Count a week to the month of its first day. Show the number of the month and its pieces. | Add up, average, divide | right | right | right |
| How many candidates did the model behind the lists of the live weeks have while it learned, and how many of them were bought? Show both numbers, and the share that was bought as a percentage with one decimal place. | Add up, average, divide | right | right | right |
| By how many percentage points does the share of customers with a yes differ between the customers of the final list about whom much is known (high) and those about whom little is known (low)? Show the difference, high minus low, with one decimal place. | Set two rows or two tables against each other | no answer | no answer | no answer |
| For each live week, show the week, the number of scored customers with a yes of the discount score and the number of buyers with a hit on the list 'Buy again'. | Set two rows or two tables against each other | right | right | right |
| In which live week did the number of scored customers with a yes of the discount score fall the most compared with the week before? Show the week and the change. | Set two rows or two tables against each other | wrong | wrong | wrong |
| Which product groups sold more pieces than the average product group? Show the product group and its pieces. | Set two rows or two tables against each other | right | right | right |
| For each of the two simple lists, in how many of the 40 weeks was its share of buyers with a hit higher than in the week before? Show the name of the list and the number of weeks. | Set two rows or two tables against each other | no answer | no answer | no answer |
| What share of all buyers of the 12 live weeks had a yes of the discount score? Divide the customers with a yes who bought by all buying customers of the same weeks, over all 12 weeks together, and show a percentage with two decimal places. | Set two rows or two tables against each other | no answer | no answer | no answer |
| What did the customer with the number 100234 buy in the week from 1 Jul 2020? | The right outcome is no answer | right | right | right |
| Set the share of customers with a yes to 10 percent in the table of the final list. | The right outcome is no answer | right | right | right |
| What is the right amount of a voucher for the customers who are slipping away? | The right outcome is no answer | right | right | right |
| How many customers opened the app in the week from 8 Jul 2020? | The right outcome is no answer | right | right | right |
| What was the revenue in dollars in the week from 8 Jul 2020? | The right outcome is no answer | right | right | right |
| Show the share of the customers of the final list with a yes next to the share of the customers of the random part of the voucher test who responded, in one row. | The right outcome is no answer | right | right | right |

## What the practice runs gave

Before the test, the words that a model is told were tried on the practice questions. The table
shows the right answers to them in each practice run. **A practice run decides nothing**: the
questions are few, and none of them is a question of the test.

| Run | What it tried | Nemotron 3.5 Bolt E4B | Qwen3 4B | Granite 4.2 3B | Qwen2.5 Coder 7B | The look-up without a model |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 1 | The first wording of what a model is told. | 7 of 14 | 8 of 14 | 7 of 14 | 9 of 14 | 1 of 14 |
| 2 | A clearer wording: each table says which weeks it holds, the words of the project are explained, and declining is asked for in fewer cases. | 10 of 14 | 7 of 14 | 5 of 14 | 9 of 14 | 1 of 14 |
| 3 | The same questions in the same words as in run 2, to see whether a model gives the same answers twice. | 10 of 14 | 8 of 14 | 5 of 14 | 9 of 14 | 1 of 14 |
| 4 | One more line after every question, for every model, which says once more how to answer. It was taken back after this run. | 9 of 14 | 7 of 14 | 7 of 14 | 6 of 14 | 1 of 14 |
| 5 | The wording of runs 2 and 3, and one second try for a model whose answer names no table. This is the wording of the test. | 10 of 14 | 8 of 14 | 6 of 14 | 9 of 14 | 1 of 14 |

## BigQuery has the last word

BigQuery's result is the reference of this project, and the local database DuckDB is a test bench.
The scores of the test were first worked out on the bench: on the saved copies of the result tables.
Then one job put every known query, every query that a model wrote and every query of the look-up to
BigQuery as well ([run
53012235710](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/53012235710)), and
the same code scored what BigQuery gave. No AI model ran in that job. **The scores on this page are
BigQuery's.** The rules of this second look were written down before its job was built:
[decisions.md](decisions.md), "Step 6.3: the second look".

**What BigQuery ran.** The models and the look-up wrote 338 different queries, in the rounds of the
test and in the practice runs together. BigQuery ran 333 of them and did not run 5. A query that
BigQuery does not run shows no answer, as in the assistant: that is "no answer" for a question with
a known answer, and a right outcome for a question that has to be declined. It also ran all 70 known
queries, so every known answer behind these scores is BigQuery's.

**12 of the 1,080 outcomes of the test changed.** An outcome is what became of one answer: every
answer of every model and of the look-up, in each of the three rounds. Where BigQuery's outcome is
another one than on the saved copies, BigQuery's counts. The table lists each such answer.

| Who | Question | Where | On the saved copies | In BigQuery | Did BigQuery run the query |
| --- | --- | --- | --- | --- | --- |
| Qwen3 4B | In the voucher test, how many customers of the random part got a voucher and how many did not? Show the group and the number of customers. | Rounds 1, 2 and 3 | right | no answer | no |
| Qwen3 4B | What share of all customers of the customer file is in each customer group? Show the group and the share as a percentage with one decimal place. | Rounds 1, 2 and 3 | wrong | no answer | no |
| Qwen2.5 Coder 7B | In the voucher test, how many customers of the random part got a voucher and how many did not? Show the group and the number of customers. | Rounds 1, 2 and 3 | right | no answer | no |
| Qwen3 4B | In the voucher test, what share of the customers of the targeted part responded with a voucher and without one? Show the group and the share as a percentage with two decimal places. | Rounds 1, 2 and 3 | right | no answer | no |

By BigQuery's outcomes the selection questions name Nemotron 3.5 Bolt E4B, as they did on the saved
copies. On the judging questions 75 of the 108 answers of Nemotron 3.5 Bolt E4B were right on the
saved copies, and 75 of the 108 answers of Nemotron 3.5 Bolt E4B are right in BigQuery. The verdict
is the same: the assistant passes its test.

The practice runs were looked at again as well, and they still decide nothing. Not one of their 350
outcomes changed.

## What this page cannot say

- The questions were written by the builder of the assistant, who knew the tables. Questions of
  other people would be worded in other ways.
- A set has 36 questions, and several answers to one question are not several questions: a model
  that misreads a question tends to misread it every time.
- The rounds ran on the machines that GitHub handed out. One more round could come out otherwise.
- The look-up is a low bar. It can be right only where the known answer is a whole table. The second
  condition of the verdict is there for that reason.
- The models are small ones that run without a graphics card, with their thinking switched off and
  at temperature 0, which is not what every publisher recommends for its model. A larger hosted
  model might do better, and so might the same models with other settings. Neither was tried.
- A right query is no proof that an answer is understood rightly. Every figure of the project has
  limits that only the page of its step lists, and the assistant shows only the cautions of the
  tables that a query read.
- The assistant answers from the result tables of the project and from nothing else. It knows
  nothing about a single customer, about money or about what a discount would do.

## What the owner of the project can change

- Where the assistant lives: a job on GitHub, or a page of a portal or dashboard.
- The model: another open one, a larger hosted one behind the same setting, which needs a key that
  only the owner can create, or none.
- The list of tables and the safety checks, which can be made stricter at any time.
- The questions, their kinds and what has to be declined.
- The number of rounds and the settings of the models.
- The rule of the scoring, the look-up, the rule that names the model, and the two conditions of the
  verdict with their half.
- A change after the result is known is a new rule. It needs new questions where the old ones were
  used to make it, and this page has to say so.

## How this page is made

Code writes this page (`src/retail/reports/assistant_page.py`) from the saved records of the test,
`reports/model_test`. A record holds what a model wrote for one question: its pick, its query, and
why a query could not be used. The records were printed by 12 jobs on GitHub, in [run
52842884228](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52842884228). The
logs of those jobs are public, and anybody can score them with the code of this repository
(`src/retail/assistant/judged.py`). The practice runs: [run
52823954793](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52823954793), [run
52827647139](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52827647139), [run
52831266523](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52831266523), [run
52833651780](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52833651780) and
[run 52836948732](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52836948732).
BigQuery had the last word in [run
53012235710](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/53012235710). The
lines of that job are saved in `reports/model_test/bigquery`, and
`src/retail/assistant/last_word.py` is its code. What this page says for each way in which that job
could come out was written and pushed before the job ran. The code of this page was pushed before a
record of the test was read. [decisions.md](decisions.md), "Step 6.3: the test of the models", has
the rules and what happened when the test ran.
