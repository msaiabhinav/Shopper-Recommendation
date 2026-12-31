# Walkthrough of stage 6: the assistant, the weekly brief and the weekly run

The stages before this one answered the three questions of the project and put the answers
into tables and pages. Stage 6 is the automation and the AI of the project. It has three
parts: an assistant that answers a question about the results, a weekly brief for the
marketing team, and a weekly run that moves the project one week on.

**All three are built, and each was tried on 30 Dec 2026.** The assistant passed a test on
questions with known answers. The brief was tried on all 13 weeks that the project plays
again. The weekly run was tried once from end to end, and it saved its first brief.

**The code of the stage came to the main branch on 31 Dec 2026.** Until then it had
waited on a side branch, and the part "What it cost" says why. Since that day a person
can start the assistant by hand, and the weekly run is on its schedule. **BigQuery had
the last word on 31 Dec 2026.** The scores of the test of the assistant were first worked
out on saved copies of the result tables. Then a job ran every query in BigQuery as well,
and 12 of the 1,080 outcomes changed. Where an outcome differed, BigQuery's counts. The
model and the verdict stayed the same. The figures on this page are BigQuery's.

**Nothing is sent to anybody.** An answer of the assistant appears on a page of GitHub, and a
brief is a page in this repository, for a person to read.

On 30 Dec 2026 the owner asked for the rest of the project to be finished without waiting
for a "next" after every step. So this stage holds more decisions of Claude's than any stage
before it. Each of them is written down as Claude's, and the owner can change each of them.

## The three steps

| Step | What it was | Where it stands |
| --- | --- | --- |
| 6.3 | The ask-the-data assistant, and a test that names its AI model and judges it | Built and tested on 30 Dec 2026. The assistant passed its test. BigQuery had the last word on 31 Dec 2026 |
| 6.2 | The weekly brief, and a trial in which the model writes for all 13 weeks | Built and tried on 30 Dec 2026. The trial has no pass line and no verdict |
| 6.1 | The weekly run, which moves the project one week on and writes that week's brief | Built, and tried once from end to end on 30 Dec 2026. Its schedule began on 31 Dec 2026 |

Step 6.3 was built first, though it has the highest number: the brief of step 6.2 is written
by the model that the test of step 6.3 names.

## What exists now

**An assistant in two halves.** A person types a question. On a first machine, which holds
no key, a small AI model picks one or two result tables and writes a query. On a second
machine, where no model runs, code checks the query and asks BigQuery. The answer appears
with the query behind it and with the cautions of the tables that it read.

**A test of four small models.** 72 questions with known answers, 14 more for practice, four
models, three rounds, and a look-up without a model as the simple thing to beat. The records
of all of it are saved in this repository, and anybody can score them again.

**A weekly brief.** A page for one week: what is known on the first morning of the week, and
how the week before turned out. Code writes every figure of it. The model of the assistant
adds one opening paragraph, and code shows that paragraph only if it passes six checks.

**13 briefs of a trial, and the first brief of the weekly run.** The trial let the model
write for all 13 weeks once. The weekly run then wrote the brief of its first week.

**A weekly run on three machines.** The first holds the Google key and runs no model. The
second runs the model and holds no key. The third checks the text again and saves the brief.
Where the run stands is kept in a small dataset of its own in BigQuery, `ops`.

**Two more pages that code writes.** [Asking the data](../ask_the_data.md) and [the weekly
brief](../weekly_brief.md).

**Where the code is.** The code of the stage, its tests and its jobs are on the main branch
since 31 Dec 2026, in `src/retail/ai`, `src/retail/assistant` and `src/retail/brief`. Until
then they had waited on the branch `claude/stage-6`, and the main branch had held the rules
of every step, the saved records of the test and of the trial, the page on the assistant,
and tests that compare the pages typed by hand with those records. The part "What it cost"
says why.

## See it yourself

- [Asking the data](../ask_the_data.md): how the assistant works, the test, the verdict, and
  what became of every question.
- [The weekly brief](../weekly_brief.md):
  what a brief holds, the six checks, every paragraph of the trial, and the reading by hand.
- [The list of the briefs](../../briefs/README.md): the briefs of the weekly run, one more in every
  real week. The 13 briefs of the trial lie next to them, in the folder `briefs/trial`.
- [The decisions](../decisions.md#during-stage-6): every rule of the three steps, written
  down before its result, and what happened when the test and the two trials ran.
- Four runs on the page "Actions" of the repository. Their logs are public:
  [the test of the models](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52842884228),
  [one question to the assistant](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52851757018),
  [the trial of the brief](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52870065999)
  and [the weekly run](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52871974882).
  A log shows what a model wrote. It never shows a row of a table.

Since 31 Dec 2026 the assistant can be started by hand, on the page "Actions" of the
repository, under "Ask the data". GitHub offers that to people who may write to the
repository, so a visitor can read the runs and cannot start one.

## How the work was checked

**The rules came first, three times.** For the test of the models and for the trial of the
brief the order was the same. First everything that a model is told was fixed on the side
branch. Then the rules went to the main branch. Then the code that writes the page of the
step was pushed, with a sentence for every outcome. Only then was the job started, by a
commit that changed nothing but the file of the job. The rules of the weekly run were
written down before the model wrote for the trial.

**What was fixed is held by fingerprints.** A fingerprint is a short code that changes when
a file changes. Tests hold the fingerprints of the questions, the known answers, the words
for the models, the scoring and the look-up, and of the words and the checks of the brief.
None of these files was changed after the first record was read.

**No job was started again because of what a model wrote.** The twelve jobs of the test, the
job of the trial and the three jobs of the weekly run each ran to their end at the first go.

**A job prints, and code judges afterwards.** A job of the test or of the trial scores
nothing. It prints what its model wrote, and the records are saved as they were printed. The
scores, the outcome and the pages are worked out from those records by the code of the
repository. The records of the test were scored twice, once with the code exactly as it was
when the test was started, and the outcome came out the same.

**A model never runs on a machine that holds a key.** What a model writes is text from
outside, and so is a question. So every job in which a model runs has no key and may change
nothing in the repository. The job that holds the key runs no model and trusts nothing that
it is handed: it checks the text again.

**A model is shown names and words, never a row.** The model of the assistant sees the names
and the descriptions of tables and columns. The model of the brief is handed the figures of
one week, each in a plain sentence, and all of them are public totals. Neither is shown a
row of a table or anything about a single customer.

**The rules of the project bind the assistant and the brief.** The assistant never reads the
two tables of the example customers, and never one of the five tables from which a small
count that no page may show could be worked out. An answer shows no count of 1 to 9
customers. A brief reads eight tables of totals and refuses to write such a count. And a
table of the retailer and a table of the voucher shop are never read together.

**The pages typed by hand are compared with the records.** Two tests read the saved records
and make sure that the front page, the decisions page and the notes of the
project repeat what the records say.

## Step 6.3: ask the data

**What it is.** A person asks a question about the results in plain words, such as how many
customers are on the final list. A small AI model turns the question into a query. Code
decides whether the query may run. The answer comes back with the query shown.

**The model runs inside the job, and no key is needed.** The design had a hosted model, which
needs an account and a key that only the owner can create, and which can cost money. So a job
fetches a small open model and runs it on its own machine. It fetches the program and the
model file from their publishers' own places, at fixed versions, and checks the fingerprint
of each file before it starts it. A hosted model can take the place of the small one by
changing one setting, once the owner saves a key. That is the owner's decision.

**What the checks do.** A query has to be one statement that only reads. It may read only
the tables of a list, by columns that they have, and use only the functions of a short list.
The list holds 71 of the 78 result tables. Before the query runs, BigQuery is asked how much
it would read, and above 100 MiB it does not run. The checks read the query itself. They do
not rely on the model doing as it was told.

**The test.** 72 questions with known answers, in two sets of 36. The selection questions
name the model, and the judging questions judge it: a model that is chosen on some questions
is judged on others, or the judgement would flatter it. Four models answered every question
three times, in three rounds, with the same words and the same settings. An answer is right,
wrong, or no answer. The simple thing to beat is a look-up without a model: it shows, whole,
the table whose description fits the words of the question best.

**The selection questions name Nemotron 3.5 Bolt E4B of NVIDIA.** Over the three rounds
together, 72 of its 108 answers to them were right, which is 66.7%. The next model,
Qwen2.5 Coder 7B, gave 66. The choice was close: it is two questions of 36, counted
three times.

**The assistant passes its test.** On the judging questions, 75 of the 108 answers of that
model were right, which is 69.4%. 15 were wrong, and 18 times it gave no answer. The look-up
gave 6 right answers of 108. The test asked for more right answers than the look-up, and for
at least half of the answers to be right. Both hold.

**An answer of the assistant can be wrong, so every answer shows its query.** On the judging
questions the model showed an answer 72 times, and 57 of those answers were right, which is
79.2%. So about one shown answer in five was wrong. A wrong answer is the costly kind,
because it looks like an answer. The model was right most often where it had to add up,
average or divide, and least often where two rows or two tables are set against each other.
It declined every time that it had to.

**One question was asked for real.** The job "Ask the data" was tried once from end to end.
Asked how many customers are on the final list and how many of them have a yes of the
discount score, it showed 992,532 and 37,400, the figures of the page of the final list.
Under the answer stood the query and the cautions of the table, among them that the discount
score passed one of its two pass lines and missed the other. That was a trial of the two
machines, and no test of the model.

**What the test cannot say.** The builder of the assistant wrote the questions, and knew the
tables. A set has 36 questions, and three answers to one question are not three questions.
The look-up is a low bar. The models are small ones that run without a graphics card, with
their thinking switched off. A larger hosted model was not tried. And a right query is no
proof that an answer is understood rightly: every figure has limits that only the page of
its step lists.

**BigQuery has had the last word.** The scores were first worked out on the saved copies of
the result tables. On 31 Dec 2026 a job ran every query in BigQuery as well ([run
53012235710](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/53012235710)),
and 12 of the 1,080 outcomes changed. None of them is an answer of the chosen model. Where an
outcome differed, BigQuery's counts. The model and the verdict stayed the same.

**Why the last word was worth having.** All the changed outcomes come from queries that name a
column `group`. BigQuery keeps that word for itself and refuses such a query. The local
database, on which the scores were first worked out, had let it through. A test bench can be
kinder than the warehouse. That is why BigQuery's result is the reference in this project.

## Step 6.2: the weekly brief

**What it is.** A brief is one page for one week, written as a person of the retailer's
marketing team could have read it on the first morning of that week. "This week" holds what
is known then: how many customers have a score, how many stand in the top tenth of the order
of the purchase model, and how many have the answer "give a discount". "Last week" holds how
the week before turned out. A brief never tells how its own week ends: that would look ahead.

**Code writes every figure, and the model writes one paragraph.** Every figure, table and
caution of a brief comes from the result tables, written by code. The model of the assistant
is handed the figures in plain sentences and writes two or three sentences for the top of
the page. The paragraph may add no figure.

**The paragraph is shown only if it passes six checks.** The checks ask, among other things,
that every number is a figure that the model was handed, that it stands next to the words
for what it counts, that "more" and "fewer" say what the figures say, and that nothing is
said that the rules of the project rule out: nothing about sending something, about the size
of a discount, about money, about why something happened or what will happen. A paragraph
that fails goes back to the model once. After a second failure the brief appears with its
figures only.

**The simple thing to compare with is the brief without a paragraph.** It is complete and
right, because code writes it. So the question was never whether the model beats it. The
question was how often a paragraph can be shown, and whether what is shown is right.

**The words for the model were tried on three weeks first.** In the first of four practice
runs the model copied the list of figures that it had been shown. So the checks of the form
were made stricter and the model was shown a pattern, and after the next run it was handed
every figure in a finished sentence. The practice runs decide nothing. The page of the step
shows what each of them gave.

**The trial: all 13 weeks, each written once.** All 13 briefs of the trial show a paragraph
of the model, each written at the first try. On 10 of the 13 weeks the words for the model
had never been tried, and all 10 briefs of those weeks show a paragraph as well. Read by
hand against the figures of their briefs, all 13 paragraphs say what the figures say.

**The trial has no pass line and no verdict.** That was decided before it ran. A brief
without a paragraph is no failure: it is the design's own answer to a paragraph that cannot
be trusted. So the counts are a read-out, and the step has no row in the table of the tests.

**What the checks cannot see.** Two things showed in the trial that no check looks for. Once
their numbers are taken out, the 13 paragraphs are 3 different texts, and one of them stands
in 11 briefs: the model kept to the pattern that it was shown. And in 4 briefs the paragraph
gives the share of reduced pieces of the buyers with a yes and leaves out the share of the
buyers with a no, which was the higher one in the week that the paragraph speaks of. Read
alone, such a paragraph does not show that the second pass line of the discount score did not
hold in the week before. The figures below it do. Every sentence of those paragraphs is true,
so no check refused them, and nothing was changed afterwards: a check that asks for both
shares would be a new rule, made after the trial. It is noted as an idea.

**What the trial cannot say.** It is one draw: 13 weeks, each written once. The words were
fitted to three of those weeks. One reader read the paragraphs, and that reader built the
checks. Code can check that a figure stands next to the right words. It cannot check what a
sentence means. And a larger hosted model was not tried.

## Step 6.1: the weekly run

**What it is.** The data of the project ends in September 2020, so nothing new arrives in a
week. The project therefore plays its last weeks again: the 12 weeks on which its models
were judged, and the first week after the data ends. That makes 13 places. In each real week
the run moves one place on and writes the brief of that week. After the thirteenth it starts
over.

**No model learns in the run, and no table is built anew.** That is less than the words of
the design, which speak of refreshing the tables, and the design marks the place. The data
is fixed, so a new build would write the same tables. "Refresh" is read as a check: before
the run moves, it compares the eight result tables of the brief in BigQuery with their saved
copies. If one differs, the run does not move, and no brief is written.

**Three machines.** The first holds the Google key and runs no model. It compares the
tables, moves the run one place on and remembers where it stands. The second runs the model
and holds no key. The third runs no model: it checks the paragraph again, writes the brief
and saves it in the repository. A brief that is written is never changed.

**It was tried once from end to end.** The first machine found each of the eight tables the
same in every digit and moved the run to its first place, the week from 1 Jul 2020. The
model wrote a paragraph that passed the checks, word for word the one of the trial for that
week. The third machine saved the first brief. The run took two minutes.

**The schedule began on 31 Dec 2026.** GitHub starts a scheduled job only from the main
branch, so the schedule began when the code came there. The start by a push that the trial
had needed was taken out again. The first scheduled run is due on Wednesday 6 Jan 2027.

**What can stop it.** GitHub can start a scheduled run late, or drop it. It switches a
schedule off after 60 days without activity in the repository, and its own page does not say
whether a brief that the run saves counts as activity. And the first machine fails once
Google has stopped the project in BigQuery, which happens if the owner has not activated the
full account before about 24 Mar 2027. A late or repeated run in the same real week comes to
the same place and changes no brief.

## What a marketing team can take from this

- **A question in plain words can be answered from the result tables**, but the answer has to
  be read with its query. About one shown answer in five was wrong in the test.
- **A page of figures needs no AI.** The brief is complete without its paragraph, and the
  paragraph adds nothing to the figures. What the model adds is a few sentences at the top.
- **A paragraph that is true can still leave out what matters.** In 4 of the 13 briefs it
  did. A reader should take the figures as the brief.
- **Small models that cost nothing go a long way when code stands around them.** The model
  is trusted in nothing: code checks every query and every paragraph, and no model can reach
  a key or the data.
- **Nothing here acts by itself.** An answer and a brief are for a person to read. Nothing
  is sent, and no discount is offered to anybody.

## Mistakes found on the way

- **A change of words that helped one model and cost the others.** In a practice run of the
  test, one more line after every question made one model answer more questions right and
  each of the other three fewer. The line was taken back. The practice questions never count.
- **The same question can get another answer on another machine.** A practice run asked the
  same questions in the same words a second time, and two of the four models wrote another
  query for some of them. That is why the test has three rounds.
- **The model of the brief copied what it was shown.** In the first practice run of the brief
  it repeated the list of figures and put the number in front, and for two of three weeks the
  checks let that through. The checks were made stricter before they were fixed.
- **A sentence without a verb, and a missing "This week".** Two more practice runs showed
  them. So the model is handed finished sentences, and it is told to begin a sentence as the
  facts do.
- **Three tests took for granted that the repository holds no weekly brief.** They failed as
  soon as the weekly run had saved its first one. The tests were mended. No program was
  changed.
- **A sentence of a page was ahead of its time.** The page on the assistant said that the job
  of the assistant waits on the side branch before the file of that job existed. The file was
  written right afterwards, before the page was brought to the main branch.

## What was decided

By the owner:

- The rest of the project is finished without waiting for a "next" after every step.
- The dashboard is set aside for now, and it is no part of this stage.

By Claude, and the owner can change each of them:

- The assistant is a job on GitHub that a person starts by hand, and the briefs are files in
  this repository.
- The AI model runs inside the job, and no key is needed. This goes beyond the words of the
  frozen design at one point: the model is not hosted.
- Four candidates, all free to use. One more model of NVIDIA was left out because of a term
  of its licence. Whether to take on such a term is the owner's decision.
- The questions, the rounds, the scoring, the look-up, the rule that names the model, and
  the verdict with its half.
- What a brief shows, what the model is handed, the six checks and the two tries.
- The trial of the brief has no pass line.
- The weekly run moves the project one week on, checks the tables and builds nothing anew.
- The code waited on a side branch until 31 Dec 2026.

## Where human judgement comes in

- **Reading the query.** The assistant can be wrong, and only a person who reads the query
  can tell.
- **Reading the paragraph against the figures.** Code cannot check what a sentence means.
  In the trial one reader did, for every paragraph.
- **The licence of a model.** Claude read the terms and left one model out. Claude is no
  lawyer, and the choice is the owner's.
- **A larger model.** It might answer more questions right and write a better paragraph. It
  needs an account and a key that only the owner can create, and it can cost money.
- **Whether a model should write in the brief at all.** That is Claude's reading of the
  trial, and no result: a fixed sentence that code fills with the same figures would tell a
  reader as much. The model stays, because the design asks for it and because the step shows
  the way around a model: the checks, the second try, and the brief with its figures only.

## What it cost

**No money.** The jobs ran on GitHub's machines, which are free for a public repository. The
models are free to use, and no account or key was needed.

**Next to nothing in BigQuery.** The trial of the assistant ran one query on one small
table. The weekly run compared its eight tables without running a query. The test of the
models and the trial of the brief read nothing in BigQuery: their models never reach it.
BigQuery's last word on the test read about 4 GiB.

**The side branch is the price of December.** A change to code or to a job on the main
branch lets GitHub's checks read data in BigQuery, and the free allowance of December was
nearly used up. So the main branch at first got only what reads nothing: rules, pages,
saved records and tests of the pages. The code was to follow in January. On 31 Dec 2026
the owner asked for the last steps to be quick, and it followed on that day, in one push.

## What is still open

- **The first scheduled run of the weekly run**, due on Wednesday 6 Jan 2027. The side
  branch was merged on 31 Dec 2026, so the schedule has begun.
- **The table of all tests is in BigQuery with its twelve rows since 31 Dec 2026.** The
  row of the test of the assistant was written on the side branch on 30 Dec 2026 and
  came to the main branch with the merge. BigQuery got it when the job "Load the table
  of tests" ran. So this point is no longer open.
- **Whether the schedule stays alive** can only be seen after its first 60 days.
- **For the owner:** whether a larger hosted model should be tried, whether the model of
  NVIDIA that was left out should be added, and whether the brief keeps its paragraph.
- **For the owner, before about 24 Mar 2027:** to activate the full Google account. Without
  it Google stops the project, and the weekly run with it.

## Words used in this stage

- **AI model**: a program that writes text. Here: a small one that runs on an ordinary
  machine, without a graphics card.
- **Query**: a question to the warehouse, written in SQL.
- **Key**: the secret with which a job may ask BigQuery. A machine that holds no key cannot
  reach the data.
- **Look-up without a model**: the simple thing that the assistant had to beat. It shows the
  table that sounds most like the question.
- **Selection questions, judging questions**: the two halves of the test. One half names the
  model, and the other half judges it.
- **Round**: every model answering every question once. The test had three.
- **Record**: what a model wrote for one question or for one week, as a job printed it.
- **Fingerprint**: a short code that changes when a file changes.
- **Replay**: the project playing 13 weeks again, one in each real week: the last 12 weeks of
  its data and the first week after the data ends.
- **Brief**: a page of figures for one week, for a person to read.
- **Trial**: a run that shows what happens, without a pass line.
- **Side branch**: a copy of the repository next to the main one, where code can wait.

## Next

Stage 7 is the case study: the front page of the repository, told with the real results, and
the material for presenting the project. On 31 Dec 2026 the side branch was merged, and this
page was brought up to date for it. BigQuery had the last word on the test of the assistant
on 31 Dec 2026, and this page was brought up to date for that as well.
