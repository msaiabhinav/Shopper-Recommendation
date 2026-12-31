# Steps 6.1 and 6.2: the weekly run and the weekly brief

<!-- This page is written by src/retail/reports/brief_page.py from the saved
     records of the trial of the weekly brief. Change that file and run it
     again. Do not change this page by hand. -->

This page is about the weekly brief and about the weekly run that writes it. A brief is one page for
the marketing team of a fashion retailer, about one week of the data. Code works out every figure of
it. A small AI model writes one opening paragraph, and code checks that paragraph before it is
shown. The page says what a brief holds, what the model is shown and told, how its paragraph is
checked, and what came of a trial in which the model wrote for every week of the replay once. The
rules were written down before that trial: [decisions.md](decisions.md), "Step 6.2: the weekly
brief" and "Step 6.1: the weekly run".

## In short

- **A weekly brief is a page to read.** It tells the marketing team of a fashion retailer what is
  known on the first morning of a week and how the week before turned out. The project plays the
  last weeks of its data again, 13 weeks in all, one week of the data for each real week, and writes
  one brief for each. Nothing is sent to anybody.
- **Code writes every figure of a brief, and an AI model writes one paragraph.** The model is
  Nemotron 3.5 Bolt E4B, a small open model of NVIDIA that runs inside the job, without a key. It is
  handed every figure in a plain sentence and writes two or three sentences at the top of the brief.
  Code checks them, and a paragraph that fails twice is left out. The brief is complete without it:
  it then shows its figures only.
- **The trial let the model write for all 13 weeks once.** All 13 briefs of the trial show a
  paragraph of the model, each written at the first try.
- **The words for the model had been tried on 3 of the 13 weeks before.** All 10 briefs of the other
  weeks show a paragraph of the model, each written at the first try.
- **The reading by hand.** Read by hand against the figures of their briefs, all 13 paragraphs that
  are shown say what the figures say. One reader read them, the builder of the checks, so this is no
  second opinion.
- **How alike the paragraphs are.** Once their numbers are taken out, the 13 paragraphs are 3
  different texts. The most common one stands in 11 briefs. Whatever its words, a paragraph holds
  only figures that its brief shows as well.
- **The trial has no pass line and no verdict.** A brief without a paragraph is no failure: it is
  what the design asks for when a paragraph cannot be trusted. The simple baseline is the brief that
  code writes, and it is always complete.
- **The weekly run moves the replay by one week, on Wednesdays.** No model learns in it and no table
  is built anew: the scores and the lists of every week exist since earlier steps. Before the replay
  moves, the run makes sure that the result tables in BigQuery are still the ones that the saved
  copies show. The model never runs on a machine that holds a key.
- **What to keep in mind.** Code can check that a figure stands next to the right words. It cannot
  check what a sentence means. The trial is one draw: 13 weeks, each written once. And every figure
  of a brief has the limits that the page of its own step lists.

## What a brief holds

A brief is written as the marketing team could have read it on the first morning of a week of the
data. So it holds only what was known by then, in two parts.

- **This week.** How many customers have a score of the purchase model, how many of them stand in
  the top tenth of its order, how many have the answer "give a discount" of the discount score, and
  the four notes of that score.
- **Last week.** How the week before turned out: how many customers bought, how many of the buyers
  the purchase model and the simple rule had in their top tenth, how many buyers bought a product of
  each of the three lists of products, and what the two pass lines of the discount score say for
  that week.

The brief of the first week has no "last week": the replay begins there. The brief of week 13 is
about the week after the data ends. Its "this week" holds the totals of the [final
list](final_list.md), and nothing about that week can be checked.

Every brief ends with the same cautions. The weeks lie in one summer of a year that was no ordinary
one, and what happened in them was known before ([the replay](replay.md), [the
lists](judged_lists.md)). The order of the purchase model is an order and no chance. A hit is not an
effect, because nobody was shown a list. The discount score passed one of its two pass lines and
missed the other ([its page](discount_score.md)), so a yes is a hint for a person to look at a
customer, and nothing in the data can show that a discount works. And nothing is sent to anybody.

The figures come from eight result tables, all of them tables of totals: `propensity_lift_weekly`,
`replay_weekly`, `judged_lists_weekly`, `discount_score_weekly`, `discount_score_by_note`,
`final_list_totals`, `final_list_by_note` and `final_list_by_knowledge`. A brief reads no table
about single customers. It names no product and no customer, and it never shows a count of 1 to 9
customers.

[The list of all briefs](../briefs/README.md) has the briefs of the weekly run and those of the
trial. An example: [the brief of the trial for the week from 8 Jul
2020](../briefs/trial/week-from-2020-07-08.md).

## What the model is shown and told

The model is Nemotron 3.5 Bolt E4B of NVIDIA, the model that [the test of step 6.3](ask_the_data.md)
named. It runs inside the job on GitHub, with the settings of that test: temperature 0, a fixed
seed, and its thinking switched off. It may write 220 tokens at most. It is told these words, the
same for every week. Long lines are broken here to fit the page:

```text
You write the opening paragraph of a weekly brief for the marketing team of a fashion retailer.
The brief is about one week. Below are the facts of the week, each in one plain sentence with a
number that code worked out, and what the brief says about two things side by side.

Write a paragraph of 2 or 3 sentences that says what stands out. Keep to these rules:
- Build your sentences from the facts. You may join two facts in one sentence. Begin every
  sentence with "This week" or "Last week", as the facts do, and never with a number.
- Use only numbers from the facts, written exactly as they stand there. Do not round a number,
  and do not work out a new one.
- Keep each number next to the words that it stands with in its fact. A fact of last week stays
  a sentence about last week.
- Write about reduced prices in a sentence of its own.
- Compare two things only as a line under "Side by side" does. Make one comparison in a
  sentence, and name the larger of the two first.
- Describe what the figures show. Do not say why, do not say what will happen, do not say that
  something rose or fell, and give no advice.
- Write nothing about sending something to customers, about the size of a discount, about money,
  or about anything that customers did other than buying.
- One paragraph of plain text, at most 60 words. No heading, no list and no line break.

This is how such a paragraph reads. The letters A to D stand for numbers of the facts:
This week A customers have a score, and B of them stand in the top tenth of the purchase model.
Last week the top tenth of the purchase model held C of the buyers, more than the top tenth of
the simple rule with D.
If there is no fact of last week, write about this week only.
```

And it reads the facts of the week. For the week from 8 Jul 2020 they are these:

```text
The brief of the week from 8 Jul 2020.

Facts:
- This week 987,146 customers have a score.
- This week 98,720 customers stand in the top tenth of the order of the purchase model.
- This week 54,241 customers have a yes, the answer "give a discount".
- This week 5.5% of the customers with a score have a yes.
- Last week 85,648 customers bought at least one piece.
- Last week the top tenth of the purchase model held 30.6% of the buyers.
- Last week the top tenth of the simple rule "Bought most often" held 29.5% of the buyers.
- Last week 12.5% of the buyers bought a product of their list "Ranked list".
- Last week 9.5% of the buyers bought a product of their list "Buy again".
- Last week 3.1% of the buyers bought a product of their list "Best-sellers".
- Last week 1.5% of the customers with a yes bought.
- Last week 7.8% of all customers with a score bought.
- Last week's buyers with a yes paid a reduced price for 53.3% of their pieces.
- Last week's buyers with a no paid a reduced price for 49.0% of their pieces.

Side by side:
- The top tenth of the purchase model held more of last week's buyers than the top tenth of the
  simple rule "Bought most often".
- More of last week's buyers bought a product of their list "Ranked list" than of their list
  "Buy again".
- More of last week's buyers bought a product of their list "Buy again" than of their list
  "Best-sellers".
- More of last week's buyers bought a product of their list "Ranked list" than of their list
  "Best-sellers".
- A smaller share of the customers with a yes bought last week than of all customers with a
  score.
- Last week's buyers with a yes paid a reduced price for a larger share of their pieces than the
  buyers with a no.
```

Every fact is a sentence that code wrote, with one figure in it. The lines under "Side by side" are
the sentences in which the brief itself sets two things against each other. The model never sees a
row of a table, anything about a single customer, or the name of the retailer.

**What the model adds is small, and that is on purpose.** It chooses which facts to use and joins
them. This model is a small one. In the first practice run it was shown each figure with its name,
and it wrote no sentences of its own: it copied the lines. Handed each figure in a sentence, and
shown how two of them are joined, it writes a paragraph. [What the practice runs
gave](#what-the-practice-runs-gave) has the steps on the way.

## How the paragraph is checked

What a model writes is text from outside, and code trusts it in nothing. A paragraph is shown only
if it passes six checks. Each is named here as a brief names it when a paragraph was refused.

| Check | The kind of fault | What the check refuses |
| --- | --- | --- |
| 1 | The form of the paragraph | A text that is no plain paragraph of 8 to 80 words and at most 4 sentences. A paragraph without any figure. A sentence that begins with a number, a number with a colon in front of it or a capital letter right after it, and a single letter where a number belongs: those are lines of the facts that were copied, and no sentences. |
| 2 | A number that is no figure of the brief | A number that the model was not handed, or one that is written in another way. So the model can neither round a figure nor work out a new one. |
| 3 | A figure that does not stand with what it counts | A figure in a sentence that does not hold the words for what the figure counts. A figure of the week before in a sentence that does not say "last week". Two figures that stand in another order than the two things that they count. And a sentence about reduced prices with another figure mixed into it. |
| 4 | A comparison that the figures do not support, or that code cannot check | A sentence that says "more" or "fewer" about two things that the brief itself does not set side by side, or that says it the other way round than the figures. Words such as "the highest" are refused, because code cannot check them. |
| 5 | An amount in words, which code cannot check | Words that give an amount without a figure, such as "half", "twice" or "slightly". |
| 6 | A wording that the rules of the project rule out | Anything about sending something, about vouchers, about the size of a discount, about money, about what customers did other than buying, about why something happened, about what will happen or what rose or fell, advice, a chance, and the name of a retailer. |

A paragraph that fails is given back to the model once, with the reasons. If the second one fails as
well, the brief appears with numbers only. It then says that the model wrote and that the checks
refused, and it names the kinds of fault. It never repeats the text that was refused, because that
text may be wrong. The machine that writes the brief runs no model: it is handed the text of the
model and checks every word of it again.

**The checks are strict on purpose, and they are no proof.** A right paragraph that is refused costs
little, because the brief is complete without it. A paragraph that passes uses real figures next to
the right words. Code cannot tell whether a sentence means what its figure means. So every brief
says under its paragraph that an AI model wrote it, and that the figures are the brief.

## The trial: every week of the replay, written once

A weekly run writes one brief in a real week, so it would take a quarter of a year to see how often
a paragraph can be shown. The trial asked for the paragraphs of all 13 weeks in one job on GitHub,
on a machine without a key: [run
52870065999](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52870065999) of 30
Dec 2026. Nemotron 3.5 Bolt E4B wrote for each week once. The job printed what the model wrote, and
its records hold no verdict. Whether a paragraph is shown was worked out afterwards from those
records, by the code of this repository and by the same checks, and the briefs of the trial were
written from them. The words for the model, the facts and the checks had been fixed before, in [this
commit](https://github.com/msaiabhinav/Shopper-Recommendation/commit/6558b506494fa475ae8bf7748f21ab3a054762eb),
and the rules of the trial were written down before it ran. The words had been tried on 3 weeks of
the replay in the practice runs: the table marks them.

| Week from | Words tried on it before | Paragraph shown | What the checks found | Seconds |
| --- | --- | --- | --- | ---: |
| [1 Jul 2020](../briefs/trial/week-from-2020-07-01.md) | no | yes, written at the first try | nothing | 18 |
| [8 Jul 2020](../briefs/trial/week-from-2020-07-08.md) | yes | yes, written at the first try | nothing | 20 |
| [15 Jul 2020](../briefs/trial/week-from-2020-07-15.md) | no | yes, written at the first try | nothing | 20 |
| [22 Jul 2020](../briefs/trial/week-from-2020-07-22.md) | no | yes, written at the first try | nothing | 20 |
| [29 Jul 2020](../briefs/trial/week-from-2020-07-29.md) | no | yes, written at the first try | nothing | 20 |
| [5 Aug 2020](../briefs/trial/week-from-2020-08-05.md) | no | yes, written at the first try | nothing | 20 |
| [12 Aug 2020](../briefs/trial/week-from-2020-08-12.md) | no | yes, written at the first try | nothing | 20 |
| [19 Aug 2020](../briefs/trial/week-from-2020-08-19.md) | yes | yes, written at the first try | nothing | 20 |
| [26 Aug 2020](../briefs/trial/week-from-2020-08-26.md) | no | yes, written at the first try | nothing | 20 |
| [2 Sep 2020](../briefs/trial/week-from-2020-09-02.md) | no | yes, written at the first try | nothing | 20 |
| [9 Sep 2020](../briefs/trial/week-from-2020-09-09.md) | no | yes, written at the first try | nothing | 20 |
| [16 Sep 2020](../briefs/trial/week-from-2020-09-16.md) | no | yes, written at the first try | nothing | 20 |
| [23 Sep 2020](../briefs/trial/week-from-2020-09-23.md) | yes | yes, written at the first try | nothing | 21 |

All 13 briefs of the trial show a paragraph of the model, each written at the first try. The words
for the model were never tried on 10 weeks of the replay. All 10 briefs of those weeks show a
paragraph of the model, each written at the first try. They were tried on the other 3 weeks, in the
practice runs. All 3 briefs of those weeks show a paragraph of the model, each written at the first
try. The model took between 18 and 21 seconds for a week, and 259 seconds for all 13, on a machine
of GitHub with four processors and no graphics card.

**These counts are a read-out, and no verdict.** The rules gave the trial no pass line. A pass line
needs something that can fail in a way that matters, and a brief without a paragraph is no failure:
it is the answer of the design to a paragraph that cannot be trusted. So the step has no row in the
[table of the tests](project_tests.md).

## What the checks found

The checks found no fault in any paragraph of the trial.

## The paragraphs that are shown

Every paragraph of the trial that passed the checks, as its brief shows it. A paragraph that the
checks refused is shown nowhere: it stays in the saved records.

**The week from 1 Jul 2020** ([its brief](../briefs/trial/week-from-2020-07-01.md)), written at the
first try. Read by hand: it says what the figures say. It names four figures of this week: the
customers with a score, the top tenth, the customers with a yes and their share. Each stands in the
brief with the words for what it counts. The replay starts with this week, so the paragraph rightly
says nothing about a week before. It says the words this week four times, which reads stiffly.

> This week 987,952 customers have a score, and this week 98,800 customers stand in the top tenth of
> the order of the purchase model. This week 53,928 customers have a yes, the answer "give a
> discount". This week 5.5% of the customers with a score have a yes.

**The week from 8 Jul 2020** ([its brief](../briefs/trial/week-from-2020-07-08.md)), written at the
first try. Read by hand: it says what the figures say. It names five figures: the customers with a
score and the top tenth of this week, the two shares of last week's buyers in the top tenth, and the
share of reduced pieces of last week's buyers with a yes. Each stands in the brief with the words
for what it counts, and the share of the model is the larger of the two, as the paragraph says.

> This week 987,146 customers have a score, and 98,720 customers stand in the top tenth of the order
> of the purchase model. Last week the top tenth of the purchase model held 30.6% of the buyers, more
> than the top tenth of the simple rule "Bought most often" with 29.5%. Last week's buyers with a yes
> paid a reduced price for 53.3% of their pieces.

**The week from 15 Jul 2020** ([its brief](../briefs/trial/week-from-2020-07-15.md)), written at the
first try. Read by hand: it says what the figures say. It names five figures, and each stands in the
brief with the words for what it counts. The share of the model is the larger of the two, as the
paragraph says. It leaves out the share of reduced pieces of the buyers with a no, which was the
higher one in that week: read alone, the paragraph does not show that the second pass line of the
score did not hold. The figures below it do.

> This week 985,974 customers have a score, and 98,600 customers stand in the top tenth of the order
> of the purchase model. Last week the top tenth of the purchase model held 31.5% of the buyers, more
> than the top tenth of the simple rule "Bought most often" with 30.6%. Last week's buyers with a yes
> paid a reduced price for 48.2% of their pieces.

**The week from 22 Jul 2020** ([its brief](../briefs/trial/week-from-2020-07-22.md)), written at the
first try. Read by hand: it says what the figures say. It names five figures: the customers with a
score and the top tenth of this week, the two shares of last week's buyers in the top tenth, and the
share of reduced pieces of last week's buyers with a yes. Each stands in the brief with the words
for what it counts, and the share of the model is the larger of the two, as the paragraph says.

> This week 984,078 customers have a score, and 98,410 customers stand in the top tenth of the order
> of the purchase model. Last week the top tenth of the purchase model held 31.4% of the buyers, more
> than the top tenth of the simple rule "Bought most often" with 30.4%. Last week's buyers with a yes
> paid a reduced price for 47.4% of their pieces.

**The week from 29 Jul 2020** ([its brief](../briefs/trial/week-from-2020-07-29.md)), written at the
first try. Read by hand: it says what the figures say. It names five figures: the customers with a
score and the top tenth of this week, the two shares of last week's buyers in the top tenth, and the
share of reduced pieces of last week's buyers with a yes. Each stands in the brief with the words
for what it counts, and the share of the model is the larger of the two, as the paragraph says.

> This week 982,160 customers have a score, and 98,220 customers stand in the top tenth of the order
> of the purchase model. Last week the top tenth of the purchase model held 31.3% of the buyers, more
> than the top tenth of the simple rule "Bought most often" with 30.5%. Last week's buyers with a yes
> paid a reduced price for 42.9% of their pieces.

**The week from 5 Aug 2020** ([its brief](../briefs/trial/week-from-2020-08-05.md)), written at the
first try. Read by hand: it says what the figures say. It names five figures: the customers with a
score and the top tenth of this week, the two shares of last week's buyers in the top tenth, and the
share of reduced pieces of last week's buyers with a yes. Each stands in the brief with the words
for what it counts, and the share of the model is the larger of the two, as the paragraph says.

> This week 983,441 customers have a score, and 98,350 customers stand in the top tenth of the order
> of the purchase model. Last week the top tenth of the purchase model held 31.6% of the buyers, more
> than the top tenth of the simple rule "Bought most often" with 30.8%. Last week's buyers with a yes
> paid a reduced price for 53.2% of their pieces.

**The week from 12 Aug 2020** ([its brief](../briefs/trial/week-from-2020-08-12.md)), written at the
first try. Read by hand: it says what the figures say. It names five figures, and each stands in the
brief with the words for what it counts. The share of the model is the larger of the two, as the
paragraph says. It leaves out the share of reduced pieces of the buyers with a no, which was the
higher one in that week: read alone, the paragraph does not show that the second pass line of the
score did not hold. The figures below it do.

> This week 984,537 customers have a score, and 98,460 customers stand in the top tenth of the order
> of the purchase model. Last week the top tenth of the purchase model held 31.8% of the buyers, more
> than the top tenth of the simple rule "Bought most often" with 31.0%. Last week's buyers with a yes
> paid a reduced price for 42.5% of their pieces.

**The week from 19 Aug 2020** ([its brief](../briefs/trial/week-from-2020-08-19.md)), written at the
first try. Read by hand: it says what the figures say. It names five figures, and each stands in the
brief with the words for what it counts. The share of the model is the larger of the two, as the
paragraph says. It leaves out the share of reduced pieces of the buyers with a no, which was the
higher one in that week: read alone, the paragraph does not show that the second pass line of the
score did not hold. The figures below it do.

> This week 984,293 customers have a score, and 98,430 customers stand in the top tenth of the order
> of the purchase model. Last week the top tenth of the purchase model held 33.4% of the buyers, more
> than the top tenth of the simple rule "Bought most often" with 32.5%. Last week's buyers with a yes
> paid a reduced price for 45.5% of their pieces.

**The week from 26 Aug 2020** ([its brief](../briefs/trial/week-from-2020-08-26.md)), written at the
first try. Read by hand: it says what the figures say. It names five figures: the customers with a
score and the top tenth of this week, the two shares of last week's buyers in the top tenth, and the
share of reduced pieces of last week's buyers with a yes. Each stands in the brief with the words
for what it counts, and the share of the model is the larger of the two, as the paragraph says.

> This week 985,226 customers have a score, and 98,530 customers stand in the top tenth of the order
> of the purchase model. Last week the top tenth of the purchase model held 32.7% of the buyers, more
> than the top tenth of the simple rule "Bought most often" with 31.9%. Last week's buyers with a yes
> paid a reduced price for 37.5% of their pieces.

**The week from 2 Sep 2020** ([its brief](../briefs/trial/week-from-2020-09-02.md)), written at the
first try. Read by hand: it says what the figures say. It names five figures: the customers with a
score and the top tenth of this week, the two shares of last week's buyers in the top tenth, and the
share of reduced pieces of last week's buyers with a yes. Each stands in the brief with the words
for what it counts, and the share of the model is the larger of the two, as the paragraph says.

> This week 987,669 customers have a score, and 98,770 customers stand in the top tenth of the order
> of the purchase model. Last week the top tenth of the purchase model held 31.7% of the buyers, more
> than the top tenth of the simple rule "Bought most often" with 31.2%. Last week's buyers with a yes
> paid a reduced price for 28.4% of their pieces.

**The week from 9 Sep 2020** ([its brief](../briefs/trial/week-from-2020-09-09.md)), written at the
first try. Read by hand: it says what the figures say. It names five figures: the customers with a
score and the top tenth of this week, the two shares of last week's buyers in the top tenth, and the
share of reduced pieces of last week's buyers with a yes. Each stands in the brief with the words
for what it counts, and the share of the model is the larger of the two, as the paragraph says.

> This week 989,183 customers have a score, and 98,920 customers stand in the top tenth of the order
> of the purchase model. Last week the top tenth of the purchase model held 32.0% of the buyers, more
> than the top tenth of the simple rule "Bought most often" with 31.5%. Last week's buyers with a yes
> paid a reduced price for 35.6% of their pieces.

**The week from 16 Sep 2020** ([its brief](../briefs/trial/week-from-2020-09-16.md)), written at the
first try. Read by hand: it says what the figures say. It names five figures: the customers with a
score and the top tenth of this week, the two shares of last week's buyers in the top tenth, and the
share of reduced pieces of last week's buyers with a yes. Each stands in the brief with the words
for what it counts, and the share of the model is the larger of the two, as the paragraph says.

> This week 990,583 customers have a score, and 99,060 customers stand in the top tenth of the order
> of the purchase model. Last week the top tenth of the purchase model held 33.0% of the buyers, more
> than the top tenth of the simple rule "Bought most often" with 32.2%. Last week's buyers with a yes
> paid a reduced price for 28.7% of their pieces.

**The week from 23 Sep 2020** ([its brief](../briefs/trial/week-from-2020-09-23.md)), written at the
first try. Read by hand: it says what the figures say. It names five figures, and each stands in the
brief with the words for what it counts. It rightly speaks of the customers on the final list: the
figures of this week are the totals of that list. It leaves out the share of reduced pieces of the
buyers with a no, which was the higher one in that week: read alone, the paragraph does not show
that the second pass line of the score did not hold.

> This week 992,532 customers are on the final list, and 99,260 customers stand in the top tenth of
> the order of the purchase model. Last week the top tenth of the purchase model held 32.6% of the
> buyers, more than the top tenth of the simple rule "Bought most often" with 31.8%. Last week's
> buyers with a yes paid a reduced price for 15.3% of their pieces.

Once their numbers are taken out, the 13 paragraphs are 3 different texts. The most common one
stands in 11 briefs.

## The reading by hand

Read by hand against the figures of their briefs, all 13 paragraphs that are shown say what the
figures say. One reader read them, the builder of the checks, so this is no second opinion. The
reading was done once, on 30 Dec 2026, by Claude, the AI assistant that built this project: each
paragraph was set against the figures of its brief, sentence by sentence. It is typed by hand into
`reports/brief_trial/read_by_hand.json`, and this page takes it from there. **The reading decides
nothing.** It changes no brief and no count of this page. It is here because the checks cannot tell
what a sentence means, so somebody has to say how often a paragraph that passes is also right.

## What the practice runs gave

Before the trial, the words for the model were tried on 3 weeks of the replay: one early, one in the
middle, and the week after the data ends. **A practice run decides nothing.** It is there to find
words that a small model can follow, and checks that hold.

| Run | What it tried | Week from 8 Jul 2020 | Week from 19 Aug 2020 | Week from 23 Sep 2020 |
| --- | --- | --- | --- | --- |
| 1 | The first words. The model was shown each figure as a line with its name. | numbers only | numbers only | numbers only |
| 2 | The model is shown how a sentence reads, with letters where the numbers go, and is asked for 60 words where the check allows 80. New checks refuse a copied line. | shown, second try | shown, second try | shown, first try |
| 3 | The model is handed every figure in a plain sentence of its own. | shown, second try | shown, first try | shown, second try |
| 4 | The model is told to begin every sentence with "This week" or "Last week", as the facts do. This is the wording of the trial. | shown, first try | shown, first try | shown, first try |

The table judges every run by the checks as they were fixed for the trial, not by the checks of its
time. That matters for the first run: the checks of that time passed a copied line of the facts, and
the checks of the trial refuse it. Where the checks of its time had passed a first paragraph, the
model was not asked a second time, so such a run can show "numbers only" after one paragraph. The
words were fitted to these weeks, so they say little about the others. The runs: [run
52859477748](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52859477748), [run
52861728499](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52861728499), [run
52862751383](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52862751383) and
[run 52863260129](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52863260129).

## The weekly run

**The replay has 13 places.** The first 12 are the live weeks of the project, 1 Jul 2020 to 22 Sep
2020, and the last is the week from 23 Sep 2020, the week after the data ends, for which step 5.1
made the final list. The replay moves one place in a real week, and a real week runs from Wednesday
to Tuesday, as a week of the data does. After place 13 it starts over at the first place, as a new
round. A second run in the same real week moves nothing, and a real week without a run is not made
up for.

**Where the replay stands is kept in BigQuery**, in a dataset of its own, `ops`. The table
`replay_state` gets one row for each move, and the table `run_log` one row for each run. Rows are
only added, so the two tables are also the history of the replay. They are tiny: the run reads them
whole and loads single rows, and BigQuery counts neither as a query.

**No model learns in the weekly run, and no table is built anew.** The scores of every customer for
the live weeks exist since [the replay of step 2.3](replay.md), the lists of the buyers of those
weeks since [step 4.3](judged_lists.md), and the list for the week after the data ends since [step
5.1](final_list.md). The data is fixed, so a model that learned again would write the same tables.
That is less than the words of the design, which let the weekly run start the model jobs:
[design.md](design.md) marks the places.

**"Refresh the tables" is a check.** Before the replay moves, the run reads the eight result tables
of the brief as BigQuery holds them and compares each with the copy that is saved in this
repository, down to the last digit. The figures of a brief come from those copies. If a table
differs, somebody built the tables anew and did not save the new print. Then the run stops: the
replay does not move, no brief is written, and the run shows as failed.

**Three machines, and the model never shares one with a key.** The first machine holds the key for
BigQuery and runs no model: it moves the replay and checks the tables. The second holds no key and
no right to change the repository: there the model writes, and what it hands on is text. The third
runs no model and holds no key for BigQuery: code checks the text once more, writes the brief and
saves it in the folder `briefs/`. A brief that is written is never changed.

**The schedule.** The run is set for Wednesdays at 09:17 world time, the first morning of a week of
the data's calendar, and a person can start it by hand. GitHub does not promise a schedule: a run
can start late or be dropped, and in a public repository GitHub switches a schedule off after 60
days without activity. Its pages do not say whether the weekly brief that the job saves counts as
activity. So a week without a brief is possible, and the replay then goes on one week later. The
first machine also needs the Google Cloud project of the owner, which Google stops if its free trial
is not turned into a full account in time.

**The weekly run was tried once from end to end**, before its schedule began: [run
52871974882](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52871974882) of 30
Dec 2026. The three machines did their work one after the other: the replay moved to its first
place, the model wrote, and the first brief of the weekly run was saved. [The list of all
briefs](../briefs/README.md) shows it.

**Where the weekly run is now.** Until January 2027 its code waits on the side branch
`claude/stage-6` of this repository, in `src/retail/brief`, and so does the file of its job. A
change to code on the main branch starts the data checks of the project in BigQuery, and December's
free allowance of BigQuery was nearly used up. GitHub runs a schedule only from the main branch, so
the weekly schedule begins when the side branch is merged.

## What this page cannot say

- Code cannot check what a sentence means. A paragraph that passes uses real figures next to the
  words for what they count. It can still say something that the figures do not say.
- The paragraph adds nothing to the figures. The model is handed every figure in a sentence, so what
  it adds is the choice of what to say and how to join it. It is a small model, and in the practice
  runs it kept close to the pattern that it is shown.
- The trial is one draw: 13 weeks, each written once, on one machine, at temperature 0. Another
  machine could give another text.
- The words for the model were fitted to 3 of the 13 weeks. The counts for the other weeks are the
  ones to go by.
- The reading by hand is one reader's, and that reader built the checks. It is no second opinion.
- A larger hosted model might write a better paragraph. None was tried: it needs a key that only the
  owner of the project can create.
- Every figure of a brief has limits that only the page of its step lists. The weeks are one summer
  of a year that was no ordinary one, a hit is not an effect, the discount score passed one of its
  two pass lines and missed the other, and nothing about the week after the data ends can be
  checked.
- A brief is a replay of 2020 on public competition data. It is no advice for today, and the project
  sends nothing to anybody.

## What the owner of the project can change

- What a brief shows, and in which words.
- Whether a model writes at all, which model, what it is handed, the pattern that it is shown, and
  the number of tries.
- Each of the six checks, which can be made stricter at any time.
- Whether the trial has a pass line, and whether paragraphs are read by hand.
- The day and the hour of the weekly run, how many places the replay has, and whether a missed week
  is made up for.
- Whether the models learn again as the replay moves. That is new work with rules of its own:
  [improvements.md](improvements.md) has the idea.
- A change to the words for the model or to a check after the trial is a new rule, and this page has
  to say so.

## How this page is made

Code writes this page (`src/retail/reports/brief_page.py`) from the saved records of the trial,
`reports/brief_trial`. A record holds what the model wrote for one week: one paragraph, or two if
the checks refused the first. The records were printed by one job on GitHub, [run
52870065999](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52870065999). Its
log is public, and anybody can judge the records with the code of this repository
(`src/retail/brief/trial.py`). The briefs of the trial are written from the same records, and this
page refuses to be written if a brief or the saved outcome is not what the code makes of them. Two
things on this page are typed by hand: the line on what each practice run tried, and the reading by
hand of the paragraphs. The code of this page was pushed before the trial ran.
[decisions.md](decisions.md), "Step 6.2: the weekly brief" and "Step 6.1: the weekly run", has the
rules and what happened when the trial ran.
