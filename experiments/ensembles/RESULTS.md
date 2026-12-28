# Ensembles: the results

Do several models together find more of next week's buyers than the best single model? This page
answers the side experiment that the owner asked for on 27 Dec 2026. [README.md](README.md) says
what was tried and by which rules. The experiment changes nothing in the product.

## The answer in short

**No combination of models earns its place.** The best of the 517 combinations found a few more
buyers than the best single model in every round, but never enough to pay for the extra work. The
bar was set before the experiment ran: one more buyer found for every 1,000 buyers than the best
single model, in all three rounds.

- **The single model to beat** is "Neural network, 3 layers". Of the 8 single models it found the
  most buyers in its top tenth of the customers on the selection weeks: 159,262 of 446,991, which is
  35.6%.
- **The best combination** on the selection weeks is "Weighted: 20 percent XG, 80 percent N3": an
  average of chances with 20 percent of the weight on XGBoost and 80 percent on the network with 3
  layers. It found 159,370 buyers: 108 more, which is 0.2 for every 1,000 buyers. To earn its place
  it needed 447 more.
- **On the judging weeks**, with every model trained anew, the same combination found 283,864 buyers
  and the same single model 283,509: 355 more, which is 0.4 for every 1,000 buyers. The bar was 830
  more.
- **On the live weeks**, with every model trained anew, the same combination found 293,480 buyers
  and the same single model 292,799: 681 more, which is 0.8 for every 1,000 buyers. The bar was 828
  more.
- **For scale:** the simple rule "Bought most often", which needs no model, found 154,138 buyers on
  the selection weeks. From the rule to the best single model it is 5,124 buyers more, 11.5 for
  every 1,000 buyers. From the single model to the best combination it is 108 more, which is 0.2 for
  every 1,000 buyers.
- **How much is luck:** 5 trainings of the network that differ only in their random start lie up to
  672 buyers apart on the selection weeks, 1.5 for every 1,000 buyers. A lead of that size or
  smaller can be chance.
- **Which single model is first:** "Neural network, 3 layers" was named on the selection weeks. It
  did not stay first: on the judging weeks 2 of the other 7 single models found more buyers than it,
  and on the live weeks 4. Section 2 has the counts.

| Round | Buyers with a score | Simple rule | Best single model | Best combination | Buyers more | For every 1,000 buyers | Weeks ahead | Earned its place |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Selection weeks | 446,991 | 154,138 | 159,262 | 159,370 | +108 | +0.2 | 5 of 8 | no |
| Judging weeks | 829,303 | 273,336 | 283,509 | 283,864 | +355 | +0.4 | 12 of 12 | no |
| Live weeks | 827,494 | 285,376 | 292,799 | 293,480 | +681 | +0.8 | 12 of 12 | no |

Each count is the buyers that a line had in its top tenth of the customers, added up over the weeks
of the round. "Simple rule" is the better of the two rules of step 2.2 in that round. "Weeks ahead"
says in how many weeks the combination found more buyers than the single model. A combination earns
its place from +1.0 for every 1,000 buyers on.

![Line chart over the 32 scored weeks: the share of the week's buyers found in the top tenth by the simple rule, the best single model and the best combination.](charts/week_by_week.png)

![Line chart over the 32 scored weeks: how many more buyers the best combination found than the best single model, for every 1,000 buyers of the week.](charts/lead_week_by_week.png)

The numbers, one file for each round:
[ensemble_weekly.csv](results/round_1_selection/ensemble_weekly.csv),
[ensemble_weeks.csv](results/round_1_selection/ensemble_weeks.csv),
[ensemble_weekly.csv](results/round_2_judging/ensemble_weekly.csv),
[ensemble_weeks.csv](results/round_2_judging/ensemble_weeks.csv),
[ensemble_weekly.csv](results/round_3_live/ensemble_weekly.csv) and
[ensemble_weeks.csv](results/round_3_live/ensemble_weeks.csv).

## What was tried

[README.md](README.md) has the rules, all written before the experiment ran on real data. In short:
8 single models, 517 combinations of them in 6 ways, and three rounds in the order of time. In each
round every model learns anew from the weeks before the scored weeks and never from a scored week.
The measure is the one of step 2.2: the buyers with a score who stand in the top tenth of the line
of their week.

| Code | Model |
| --- | --- |
| N3 | Neural network, 3 layers |
| N2 | Neural network, 2 layers |
| XG | XGBoost, 500 trees |
| LG | LightGBM, 500 trees |
| GB | Gradient boosting, scikit-learn |
| RF | Random forest |
| ET | Extra trees |
| LR | Logistic regression |

| Way | Combinations |
| --- | ---: |
| Average of chances | 247 |
| Average of places | 247 |
| Weighted average | 8 |
| Seed bag | 8 |
| Stack | 5 |
| Cascade | 2 |

| Round | Learns from | Practice weeks | Scores | Customer-weeks scored | Of them bought |
| --- | --- | --- | --- | ---: | ---: |
| 1 | 20 weeks, 19,629,869 customer-weeks | the last 8 | Selection weeks, 12 Feb 2020 to 7 Apr 2020 | 7,717,312 | 446,991 |
| 2 | 28 weeks, 27,347,181 customer-weeks | the last 8 | Judging weeks, 8 Apr 2020 to 30 Jun 2020 | 11,788,455 | 829,303 |
| 3 | 40 weeks, 39,135,636 customer-weeks | the last 12 | Live weeks, 1 Jul 2020 to 22 Sep 2020 | 11,832,242 | 827,494 |

A customer-week is one customer in one week. The names of the combinations use the codes: "Chances:
N3 XG" is the average of the chances of the network with 3 layers and XGBoost.

## 1. Does the experiment count like the product?

7 of the single models, the two simple rules and 3 of the averages are also in step 2.2, and the
best model of step 2.2 was scored on the judging weeks and on the live weeks by the product. So the
counts of the experiment can be set next to the saved counts of the product.

**23 of the 26 counts are the same, and 3 differ.** The largest difference is 10,758: Neural
network, 3 layers: buyers it expected, live weeks. The scored customers and the buyers are the same
in both, so the two read the same data. The experiment trains every model anew, on another machine.
Every count that differs is of a line with a network in it, and all 18 counts without a network are
the same. A network can end a little elsewhere when it learns on another kind of processor:
[README.md](README.md) says why. The product does not say which processor its run had, so this is
the likely reason and not a measured one. The table shows every count as it is.

| Weeks | What is counted | The experiment | The product | Difference |
| --- | --- | ---: | ---: | ---: |
| Selection weeks | Customer-weeks scored | 7,717,312 | 7,717,312 | 0 |
| Selection weeks | Customer-weeks that bought | 446,991 | 446,991 | 0 |
| Selection weeks | Logistic regression | 157,269 | 157,269 | 0 |
| Selection weeks | Random forest | 157,859 | 157,859 | 0 |
| Selection weeks | Gradient boosting, scikit-learn | 158,247 | 158,247 | 0 |
| Selection weeks | LightGBM, 500 trees | 158,965 | 158,965 | 0 |
| Selection weeks | XGBoost, 500 trees | 159,033 | 159,033 | 0 |
| Selection weeks | Neural network, 2 layers | 158,933 | 158,933 | 0 |
| Selection weeks | Neural network, 3 layers | 159,262 | 159,262 | 0 |
| Selection weeks | Blend: boosting and network | 159,341 | 159,341 | 0 |
| Selection weeks | Blend: three kinds of boosting | 158,989 | 158,989 | 0 |
| Selection weeks | Blend: boosting, network, forest | 158,971 | 158,971 | 0 |
| Selection weeks | Bought most often | 154,138 | 154,138 | 0 |
| Selection weeks | Bought most recently | 113,945 | 113,945 | 0 |
| Judging weeks | Customer-weeks scored | 11,788,455 | 11,788,455 | 0 |
| Judging weeks | Customer-weeks that bought | 829,303 | 829,303 | 0 |
| Judging weeks | Neural network, 3 layers | 283,509 | 283,509 | 0 |
| Judging weeks | Bought most often | 273,336 | 273,336 | 0 |
| Judging weeks | Bought most recently | 213,014 | 213,014 | 0 |
| Live weeks | Customer-weeks scored | 11,832,242 | 11,832,242 | 0 |
| Live weeks | Customer-weeks that bought | 827,494 | 827,494 | 0 |
| Live weeks | Neural network, 3 layers | 292,799 | 292,876 | −77 |
| Live weeks | Bought most often | 285,376 | 285,376 | 0 |
| Live weeks | Bought most recently | 215,556 | 215,556 | 0 |
| Live weeks | Neural network, 3 layers: buyers it expected | 828,306 | 817,548 | +10,758 |
| Live weeks | Neural network, 3 layers: buyers it expected in its top tenth | 247,242 | 241,120 | +6,122 |

A blend of step 2.2 is an average of chances here: "Blend: boosting and network" is "Chances: N3
XG", "Blend: three kinds of boosting" is "Chances: XG LG GB" and "Blend: boosting, network, forest"
is "Chances: N3 XG RF". The counts of the product:
[propensity_contest.csv](../../reports/model_comparison/propensity_contest.csv),
[propensity_lift_weekly.csv](../../reports/model_comparison/propensity_lift_weekly.csv) and
[replay_weekly.csv](../../reports/replay/replay_weekly.csv).

## 2. How much is luck? The same model from another random start

The network draws its starting weights by chance, and XGBoost draws the rows and inputs of each
tree. Train the same model again from another random start, with nothing else changed, and it finds
a slightly different set of buyers. How far the starts lie apart is the yardstick for every other
difference on this page: a lead that is smaller can be chance. Start 1 is the start of step 2.2.

| Model | Random start | Selection weeks | against start 1 | Judging weeks | against start 1 | Live weeks | against start 1 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Neural network, 3 layers | start 1 | 159,262 |  | 283,509 |  | 292,799 |  |
| Neural network, 3 layers | start 2 | 158,743 | −1.2 | 283,028 | −0.6 | 293,536 | +0.9 |
| Neural network, 3 layers | start 3 | 159,083 | −0.4 | 283,584 | +0.1 | 293,283 | +0.6 |
| Neural network, 3 layers | start 4 | 158,590 | −1.5 | 283,706 | +0.2 | 292,684 | −0.1 |
| Neural network, 3 layers | start 5 | 158,812 | −1.0 | 283,445 | −0.1 | 293,122 | +0.4 |
| XGBoost, 500 trees | start 1 | 159,033 |  | 283,812 |  | 294,123 |  |
| XGBoost, 500 trees | start 2 | 158,988 | −0.1 | 283,756 | −0.1 | 294,088 | 0.0 |
| XGBoost, 500 trees | start 3 | 159,057 | +0.1 | 283,744 | −0.1 | 294,100 | 0.0 |

"Against start 1" is the difference in buyers for every 1,000 buyers of the round.

Between the best and the worst of the 5 starts of the network with 3 layers lie 672 buyers on the
selection weeks (1.5 for every 1,000 buyers), 678 buyers on the judging weeks (0.8 for every 1,000
buyers) and 852 buyers on the live weeks (1.0 for every 1,000 buyers). Between the best and the
worst of the 3 starts of XGBoost lie 69 buyers on the selection weeks (0.2 for every 1,000 buyers),
68 buyers on the judging weeks (0.1 for every 1,000 buyers) and 35 buyers on the live weeks (0.0 for
every 1,000 buyers).

The best combination is 108 buyers ahead of the single model on the selection weeks. Between the
starts of the network alone lie 672 buyers. So a lead of that size is no more than what another
random start of the same model can bring.

The same yardstick fits the single models themselves. "Neural network, 3 layers" was named as the
single model to beat on the selection weeks. There it found 229 more buyers than the next single
model, "XGBoost, 500 trees". From 3 of its 5 random starts the same model found fewer buyers there
than that next model. So which of the two comes first on those weeks hangs on the random start. It
was not the single model with the most buyers in every round: on the judging weeks "LightGBM, 500
trees" found 394 more buyers than it and "XGBoost, 500 trees" 303 more, and on the live weeks
"XGBoost, 500 trees" found 1,324 more buyers than it, "LightGBM, 500 trees" 1,156 more, "Neural
network, 2 layers" 512 more and "Random forest" 435 more. Which single model finds the most buyers
in a round is known only afterwards, so it is a harder bar than the one of the rule. Set against it,
the best combination, "Weighted: 20 percent XG, 80 percent N3", found 108 more buyers on the
selection weeks, 39 fewer on the judging weeks and 643 fewer on the live weeks.

## 3. The best combinations

The 10 combinations that found the most buyers on the selection weeks, and what became of them
afterwards. Every figure is the buyers more than the best single model, "Neural network, 3 layers",
for every 1,000 buyers of the round. "Place" is the place among the 517 combinations in that round.

| Place | Combination | Models | Selection weeks | Judging weeks | Place | Live weeks | Place |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | Weighted: 20 percent XG, 80 percent N3 | 2 | +0.2 | +0.4 | 169 | +0.8 | 462 |
| 2 | Places: N3 XG | 2 | +0.2 | +0.6 | 71 | +1.2 | 366 |
| 3 | Chances: N3 XG | 2 | +0.2 | +0.6 | 68 | +1.3 | 264 |
| 4 | Stack: N3 XG | 2 | +0.2 | +0.6 | 78 | +1.6 | 44 |
| 5 | Weighted: 30 percent XG, 70 percent N3 | 2 | +0.2 | +0.6 | 83 | +0.9 | 439 |
| 6 | Weighted: 40 percent XG, 60 percent N3 | 2 | +0.2 | +0.6 | 44 | +1.2 | 369 |
| 7 | Places: N3 LG | 2 | +0.2 | +0.6 | 79 | +1.2 | 371 |
| 8 | Weighted: 10 percent XG, 90 percent N3 | 2 | +0.1 | +0.2 | 333 | +0.4 | 504 |
| 9 | Chances: N3 LG | 2 | +0.1 | +0.6 | 60 | +1.3 | 275 |
| 10 | Stack: N3 N2 XG LG GB RF ET LR | 8 | 0.0 | +0.5 | 145 | +1.4 | 174 |

| Of the 517 combinations | Selection weeks | Judging weeks | Live weeks | All three |
| --- | ---: | ---: | ---: | ---: |
| Found more buyers than the best single model | 12 | 403 | 511 | 12 |
| Cleared the bar of one more buyer for every 1,000 | 0 | 0 | 427 | 0 |
| Found more buyers than the single model with the most buyers of the round | 12 | 134 | 56 | 1 |
| Cleared the bar against that model | 0 | 0 | 0 | 0 |

No combination cleared the bar in all three rounds.

The combination that found the most buyers on the judging weeks is "Chances: N2 XG LG RF", and on
the live weeks "Chances: XG LG RF". They are named here only to show how the first place moves from
one set of weeks to the next. A combination that is picked on the weeks it is judged on has luck on
its side.

The last two lines of the table set every combination against the single model that found the most
buyers in the round itself: "Neural network, 3 layers" on the selection weeks, "LightGBM, 500 trees"
on the judging weeks and "XGBoost, 500 trees" on the live weeks. That model is known only
afterwards, so the rule does not use it.

The numbers, one file for each round:
[ensemble_weekly.csv](results/round_1_selection/ensemble_weekly.csv),
[ensemble_lines.csv](results/round_1_selection/ensemble_lines.csv),
[ensemble_weekly.csv](results/round_2_judging/ensemble_weekly.csv),
[ensemble_lines.csv](results/round_2_judging/ensemble_lines.csv),
[ensemble_weekly.csv](results/round_3_live/ensemble_weekly.csv) and
[ensemble_lines.csv](results/round_3_live/ensemble_lines.csv).

## 4. XGBoost together with the network

The owner named this pair. It was put together in every way of the experiment: as a plain average of
chances and of places, with eight other weights, as a stack, as a cascade in both directions, and
with each of the two trained from several random starts. Each count is the buyers found in the top
tenth, and next to it stands the difference to the network alone, for every 1,000 buyers of the
round.

| Line | Selection weeks | against the network | Judging weeks | against the network | Live weeks | against the network |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Neural network, 3 layers | 159,262 |  | 283,509 |  | 292,799 |  |
| XGBoost, 500 trees | 159,033 | −0.5 | 283,812 | +0.4 | 294,123 | +1.6 |
| Chances: N3 XG | 159,341 | +0.2 | 283,995 | +0.6 | 293,883 | +1.3 |
| Places: N3 XG | 159,351 | +0.2 | 283,993 | +0.6 | 293,761 | +1.2 |
| Weighted: 10 percent XG, 90 percent N3 | 159,304 | +0.1 | 283,665 | +0.2 | 293,109 | +0.4 |
| Weighted: 20 percent XG, 80 percent N3 | 159,370 | +0.2 | 283,864 | +0.4 | 293,480 | +0.8 |
| Weighted: 30 percent XG, 70 percent N3 | 159,337 | +0.2 | 283,978 | +0.6 | 293,583 | +0.9 |
| Weighted: 40 percent XG, 60 percent N3 | 159,335 | +0.2 | 284,027 | +0.6 | 293,755 | +1.2 |
| Weighted: 60 percent XG, 40 percent N3 | 159,219 | −0.1 | 283,904 | +0.5 | 293,982 | +1.4 |
| Weighted: 70 percent XG, 30 percent N3 | 159,219 | −0.1 | 283,870 | +0.4 | 294,080 | +1.5 |
| Weighted: 80 percent XG, 20 percent N3 | 159,177 | −0.2 | 283,844 | +0.4 | 294,143 | +1.6 |
| Weighted: 90 percent XG, 10 percent N3 | 159,091 | −0.4 | 283,816 | +0.4 | 294,119 | +1.6 |
| Stack: N3 XG | 159,339 | +0.2 | 283,982 | +0.6 | 294,143 | +1.6 |
| Cascade: N3 with the score of XG | 158,005 | −2.8 | 282,703 | −1.0 | 285,478 | −8.8 |
| Cascade: XG with the score of N3 | 158,264 | −2.2 | 281,751 | −2.1 | 285,160 | −9.2 |
| Bag: N3 from 2 starts | 159,204 | −0.1 | 283,434 | −0.1 | 293,511 | +0.9 |
| Bag: N3 from 3 starts | 159,192 | −0.2 | 283,617 | +0.1 | 293,523 | +0.9 |
| Bag: N3 from 4 starts | 159,122 | −0.3 | 283,844 | +0.4 | 293,475 | +0.8 |
| Bag: N3 from 5 starts | 159,090 | −0.4 | 283,813 | +0.4 | 293,496 | +0.8 |
| Bag: XG from 2 starts | 159,030 | −0.5 | 283,868 | +0.4 | 294,127 | +1.6 |
| Bag: XG from 3 starts | 159,070 | −0.4 | 283,849 | +0.4 | 294,154 | +1.6 |
| Bags: N3 from 5 starts, XG from 3 starts | 159,167 | −0.2 | 284,095 | +0.7 | 294,065 | +1.5 |

![Line chart: buyers found for every 1,000 buyers, set against the network alone, as the weight of XGBoost in the average goes from none to all. One line for each round.](charts/weight_of_boosting.png)

The chart walks from the network alone, at the left, to XGBoost alone, at the right. Read from the
counts: on the selection weeks the mix with 20 percent XGBoost found the most buyers, 108 more than
the network alone; on the judging weeks the mix with 40 percent XGBoost found the most buyers, 518
more than the network alone; on the live weeks the mix with 80 percent XGBoost found the most
buyers, 1,344 more than the network alone.

What the stack "Stack: N3 XG" learned in the practice of each round. A weight says how strongly the
score of a model moves the answer of the stack, and the starting point shifts all chances up or
down:

| Round | Starting point | Neural network, 3 layers | XGBoost, 500 trees |
| --- | ---: | ---: | ---: |
| Selection weeks | 0.20 | 0.56 | 0.57 |
| Judging weeks | −0.09 | 0.53 | 0.52 |
| Live weeks | 0.17 | 0.16 | 0.85 |

The numbers, one file for each round:
[ensemble_weekly.csv](results/round_1_selection/ensemble_weekly.csv),
[ensemble_stack_weights.csv](results/round_1_selection/ensemble_stack_weights.csv),
[ensemble_weekly.csv](results/round_2_judging/ensemble_weekly.csv),
[ensemble_stack_weights.csv](results/round_2_judging/ensemble_stack_weights.csv),
[ensemble_weekly.csv](results/round_3_live/ensemble_weekly.csv) and
[ensemble_stack_weights.csv](results/round_3_live/ensemble_stack_weights.csv).

## 5. Ensembles of trees

Five of the single models are ensembles of trees themselves: XGBoost, 500 trees, LightGBM, 500
trees, Gradient boosting, scikit-learn, Random forest and Extra trees. First each one alone:

| Tree ensemble | Selection weeks | Share of the buyers | Judging weeks | Share of the buyers | Live weeks | Share of the buyers |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| XGBoost, 500 trees | 159,033 | 35.6% | 283,812 | 34.2% | 294,123 | 35.5% |
| LightGBM, 500 trees | 158,965 | 35.6% | 283,903 | 34.2% | 293,955 | 35.5% |
| Gradient boosting, scikit-learn | 158,247 | 35.4% | 282,490 | 34.1% | 292,629 | 35.4% |
| Random forest | 157,859 | 35.3% | 282,458 | 34.1% | 293,234 | 35.4% |
| Extra trees | 157,692 | 35.3% | 281,461 | 33.9% | 291,592 | 35.2% |

"Extra trees" is the one model that step 2.2 did not have. Set against the random forest, whose
settings it has, it found 167 fewer buyers on the selection weeks, 997 fewer on the judging weeks
and 1,642 fewer on the live weeks.

Then the tree ensembles together. 56 of the combinations hold tree ensembles only: every set of two
or more of the five, averaged in two ways, two stacks, and XGBoost from several random starts. The
best of them on the selection weeks, set against the best tree ensemble alone, "XGBoost, 500 trees",
and against the best single model of all, "Neural network, 3 layers". Buyers more for every 1,000
buyers:

| Combination of tree ensembles | Selection weeks: against the best tree ensemble | against the best model | Judging weeks: against the best tree ensemble | against the best model | Live weeks: against the best tree ensemble | against the best model |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Stack: XG LG GB RF ET | +0.2 | −0.3 | +0.1 | +0.4 | −0.1 | +1.5 |
| Places: XG LG | +0.1 | −0.4 | +0.1 | +0.4 | 0.0 | +1.6 |
| Chances: XG LG | +0.1 | −0.4 | +0.1 | +0.4 | −0.1 | +1.5 |
| Bag: XG from 3 starts | +0.1 | −0.4 | 0.0 | +0.4 | 0.0 | +1.6 |
| Stack: XG LG GB | +0.1 | −0.5 | +0.1 | +0.5 | −0.1 | +1.5 |
| Bag: XG from 2 starts | 0.0 | −0.5 | +0.1 | +0.4 | 0.0 | +1.6 |
| Chances: XG LG ET | −0.1 | −0.6 | +0.2 | +0.6 | +0.1 | +1.7 |
| Chances: XG LG GB | −0.1 | −0.6 | −0.1 | +0.3 | −0.2 | +1.4 |
| Places: XG LG GB | −0.2 | −0.7 | −0.1 | +0.3 | −0.2 | +1.4 |
| Chances: XG LG RF | −0.2 | −0.7 | +0.2 | +0.5 | +0.3 | +1.9 |

Set against the best tree ensemble alone, the best combination of tree ensembles, "Stack: XG LG GB
RF ET", found 88 more buyers on the selection weeks (0.2 for every 1,000 buyers), 56 more on the
judging weeks (0.1) and 72 fewer on the live weeks (0.1).

The numbers, one file for each round:
[ensemble_weekly.csv](results/round_1_selection/ensemble_weekly.csv),
[ensemble_weekly.csv](results/round_2_judging/ensemble_weekly.csv) and
[ensemble_weekly.csv](results/round_3_live/ensemble_weekly.csv).

## 6. The six ways side by side

For each way: its best combination on the selection weeks, how many combinations of the way were
tried, and how many of them found more buyers than the best single model, "Neural network, 3
layers", in all three rounds. The last three columns are the buyers more of the best combination of
the way, for every 1,000 buyers.

| Way | Its best on the selection weeks | Tried | Ahead in all three rounds | Selection weeks | Judging weeks | Live weeks |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Average of chances | Chances: N3 XG | 247 | 2 | +0.2 | +0.6 | +1.3 |
| Average of places | Places: N3 XG | 247 | 3 | +0.2 | +0.6 | +1.2 |
| Weighted average | Weighted: 20 percent XG, 80 percent N3 | 8 | 4 | +0.2 | +0.4 | +0.8 |
| Seed bag | Bag: N3 from 2 starts | 8 | 0 | −0.1 | −0.1 | +0.9 |
| Stack | Stack: N3 XG | 5 | 3 | +0.2 | +0.6 | +1.6 |
| Cascade | Cascade: XG with the score of N3 | 2 | 0 | −2.2 | −2.1 | −9.2 |

![Three panels, one for each round. In each, every combination is a dot in the row of its way, placed by how many more buyers it found than the best single model for every 1,000 buyers.](charts/the_six_ways.png)

An average of places uses only the order that each model gives the customers, an average of chances
also how far apart the chances are. Of the 247 sets of models that were averaged in both ways, the
average of places found more buyers than the average of chances in 80 on the selection weeks, 93 on
the judging weeks and 57 on the live weeks.

The numbers, one file for each round:
[ensemble_weekly.csv](results/round_1_selection/ensemble_weekly.csv),
[ensemble_lines.csv](results/round_1_selection/ensemble_lines.csv),
[ensemble_weekly.csv](results/round_2_judging/ensemble_weekly.csv),
[ensemble_lines.csv](results/round_2_judging/ensemble_lines.csv),
[ensemble_weekly.csv](results/round_3_live/ensemble_weekly.csv) and
[ensemble_lines.csv](results/round_3_live/ensemble_lines.csv).

## 7. Do more models find more buyers?

The 247 averages of chances, by how many models they hold. "The middle one" is the combination in
the middle of its row when they are put in order: half found more and half found fewer. All figures
are buyers more than the best single model, "Neural network, 3 layers", for every 1,000 buyers.

| Models in the average | Combinations | Selection weeks: the middle one | the best one | Judging weeks: the middle one | the best one | Live weeks: the middle one | the best one |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2 | 28 | −1.1 | +0.2 | +0.1 | +0.8 | +1.1 | +1.8 |
| 3 | 56 | −1.0 | 0.0 | +0.2 | +0.8 | +1.2 | +1.9 |
| 4 | 70 | −1.0 | −0.1 | +0.3 | +0.9 | +1.4 | +1.8 |
| 5 | 56 | −0.9 | 0.0 | +0.3 | +0.8 | +1.4 | +1.8 |
| 6 | 28 | −0.8 | −0.1 | +0.4 | +0.7 | +1.4 | +1.7 |
| 7 | 8 | −0.8 | −0.5 | +0.4 | +0.6 | +1.5 | +1.7 |
| 8 | 1 | −0.8 | −0.8 | +0.4 | +0.4 | +1.5 | +1.5 |

And the same averages by whether the network with 3 layers is one of their models:

| Averages of chances | Combinations | Selection weeks: the middle one | the best one | Judging weeks: the middle one | the best one | Live weeks: the middle one | the best one |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| With the network with 3 layers | 127 | −0.7 | +0.2 | +0.4 | +0.8 | +1.3 | +1.7 |
| Without it | 120 | −1.2 | −0.2 | +0.2 | +0.9 | +1.4 | +1.9 |

The numbers, one file for each round:
[ensemble_weekly.csv](results/round_1_selection/ensemble_weekly.csv),
[ensemble_lines.csv](results/round_1_selection/ensemble_lines.csv),
[ensemble_weekly.csv](results/round_2_judging/ensemble_weekly.csv),
[ensemble_lines.csv](results/round_2_judging/ensemble_lines.csv),
[ensemble_weekly.csv](results/round_3_live/ensemble_weekly.csv) and
[ensemble_lines.csv](results/round_3_live/ensemble_lines.csv).

## 8. Does a lead on the selection weeks carry over?

If a combination were truly better, it would be ahead again on later weeks. If its lead were luck,
its place on the selection weeks would say little about its place afterwards. The best combination
of the selection weeks, "Weighted: 20 percent XG, 80 percent N3", stands at place 169 on the judging
weeks and place 462 on the live weeks, of 517.

![Two scatter charts. Each dot is one combination: its lead over the best single model on the selection weeks, set against its lead on the judging weeks in the left chart and on the live weeks in the right chart.](charts/carries_over.png)

| Two rounds | How well the two orders agree | Of the 50 best in one, in the 50 best of the other |
| --- | ---: | ---: |
| Selection weeks and judging weeks | 0.83 | 17 |
| Selection weeks and live weeks | 0.45 | 5 |
| Judging weeks and live weeks | 0.67 | 18 |

"How well the two orders agree" puts the 517 combinations in order by the buyers they found, once
for each of the two rounds, and compares the two orders. 1.00 means the very same order, 0.00 means
that one order says nothing about the other. Much of what the orders agree on is which models a
combination holds: a combination of weak models stays behind in every round. It says less about the
small differences at the top.

The numbers, one file for each round:
[ensemble_weekly.csv](results/round_1_selection/ensemble_weekly.csv),
[ensemble_weekly.csv](results/round_2_judging/ensemble_weekly.csv) and
[ensemble_weekly.csv](results/round_3_live/ensemble_weekly.csv).

## 9. Are the combined scores better as chances?

Up to here a score was used only to put the customers in order. A score can also be read as a
chance: 0.2 should mean that one in five such customers buys. Step 2.3 found that the scores of the
network are good as an order and less sure as chances, above all in the top tenth. Two read-outs say
how good the chances of a line are. The log loss measures how far the chances are from what
happened, customer by customer, and lower is better. The forecast adds the chances up: that is how
many buyers the line expected, and it is set against the buyers there were.

The log loss:

| Line | Selection weeks | Judging weeks | Live weeks |
| --- | ---: | ---: | ---: |
| Neural network, 3 layers | 0.1958 | 0.2251 | 0.2206 |
| XGBoost, 500 trees | 0.1949 | 0.2241 | 0.2190 |
| Chances: N3 XG | 0.1951 | 0.2241 | 0.2194 |
| Stack: N3 XG | 0.1945 | 0.2265 | 0.2194 |
| Stack: N3 N2 XG LG GB RF ET LR | 0.1945 | 0.2267 | 0.2194 |
| Bag: N3 from 5 starts | 0.1953 | 0.2251 | 0.2203 |
| Cascade: N3 with the score of XG | 0.1952 | 0.2258 | 0.2217 |
| Cascade: XG with the score of N3 | 0.1953 | 0.2263 | 0.2222 |
| Weighted: 20 percent XG, 80 percent N3 | 0.1955 | 0.2246 | 0.2200 |

Of all 284 lines that give a chance, the lowest log loss has "Stack: XG LG GB RF ET" on the
selection weeks, "Weighted: 80 percent XG, 20 percent N3" on the judging weeks and "Chances: XG LG"
on the live weeks.

The forecast, set against what happened:

| Line | Selection weeks: all scored customers | its top tenth | Judging weeks: all scored customers | its top tenth | Live weeks: all scored customers | its top tenth |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Neural network, 3 layers | 22.0% too high | 6.4% too high | 7.5% too low | 23.6% too low | 0.1% too high | 15.6% too low |
| XGBoost, 500 trees | 16.1% too high | 13.2% too high | 11.9% too low | 9.6% too low | 2.9% too low | 2.8% too low |
| Chances: N3 XG | 19.0% too high | 9.5% too high | 9.7% too low | 16.7% too low | 1.4% too low | 9.4% too low |
| Stack: N3 XG | 10.3% too high | 13.2% too high | 25.0% too low | 26.5% too low | 9.8% too high | 6.0% too high |
| Stack: N3 N2 XG LG GB RF ET LR | 10.3% too high | 13.2% too high | 25.6% too low | 27.3% too low | 9.6% too high | 5.5% too high |
| Bag: N3 from 5 starts | 15.1% too high | 2.0% too low | 11.4% too low | 25.2% too low | 3.8% too low | 18.1% too low |
| Cascade: N3 with the score of XG | 12.8% too high | 1.8% too low | 20.3% too low | 24.7% too low | 6.6% too high | 4.4% too low |
| Cascade: XG with the score of N3 | 12.7% too high | 18.9% too high | 22.6% too low | 22.3% too low | 14.4% too high | 24.8% too high |
| Weighted: 20 percent XG, 80 percent N3 | 20.8% too high | 7.6% too high | 8.4% too low | 20.9% too low | 0.5% too low | 13.2% too low |

A stack learns its weights and its starting point from scores for weeks that its models had not
learned from. So it can put right chances that are too high or too low as a whole, which a plain
average cannot.

The numbers, one file for each round:
[ensemble_weekly.csv](results/round_1_selection/ensemble_weekly.csv),
[ensemble_weekly.csv](results/round_2_judging/ensemble_weekly.csv) and
[ensemble_weekly.csv](results/round_3_live/ensemble_weekly.csv).

## What this means, and what it cannot say

- By the rule that was set in advance, no combination is worth its extra work: "Weighted: 20 percent
  XG, 80 percent N3" would mean training and scoring 2 models every week where one does the work
  now, and it did not find one more buyer for every 1,000 in all three rounds. So no combination
  goes into the product. Which single model the product uses is another question, and the next point
  is about it.
- The first place among the single models is not firm. "Neural network, 3 layers" was named on the
  selection weeks, but from 3 of its 5 random starts it found fewer buyers there than the next
  single model and other single models found more buyers than it on the judging weeks and the live
  weeks. So this experiment does not show that it is better than the next single models. On the live
  weeks "XGBoost, 500 trees" found 1,324 more buyers than it, 1.6 for every 1,000 buyers. That is as
  much as this experiment asks of a combination. Whether it changes the model of the product is for
  the owner to decide: the rule of step 2.2 named its best model on the selection weeks.
- A likely reason, which this experiment did not measure: every single model learns from the same
  inputs about the same purchases, so the models mostly agree on who is likely to buy. Step 2.2
  found them within a point of each other. Putting together models that agree adds little. A
  combination helps most when its models make different mistakes, and that needs different
  information more than a different kind of model.
- The experiment tried 517 combinations. The one that comes out first on some weeks is partly the
  best and partly the luckiest. That is why it was named on the selection weeks only and had to show
  itself again on the judging weeks and on the live weeks.
- The judging weeks and the live weeks were not untouched. Step 2.2 and step 2.3 had already shown
  how the network and the simple rule did in them. No combination of this experiment was tried on
  them before its rules were written down.
- All of it is one year of data, from February to September 2020, with five weeks in which nothing
  was sold through one of the two channels. Another year could give other small differences.
- The measure counts buyers in the top tenth. It says nothing about what a customer bought or spent,
  and nothing about whether a message or a discount would have changed anything.
- Every count on this page is a count of buyers with a score. In each week some buyers have no
  score, because they had not bought in the 52 weeks before. No model and no combination can find
  them.

## How this page was made

Each round ran as a job of its own on GitHub, read the full data in BigQuery, wrote nothing into the
warehouse, and printed five small tables of totals into its log. `collect.py` saved those tables
below [results](results), and `report.py` wrote this page and its charts from them. Nobody typed a
figure into it. A test writes the page once more from the saved tables and compares.

The code of the page was written and pushed before the first round had printed its tables. One
passage came later, after rounds 1 and 2 had been read and before anything of round 3 had been: how
firm the first place among the single models is. It stands at the end of section 2, in one line of
the short answer and in one line of "What this means". Three small things were mended after all
three rounds had been read: two more lines in the table of section 3, the end of the first point of
"What this means", and the words of the last chart. [README.md](README.md) says why, for each of
them. None changes a rule, a count or the verdict.

| Round | Run on GitHub | Job | Day | Minutes | Customer-weeks learned from | Of them in the practice weeks |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1, selection weeks | [52171598838](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52171598838) | [161328626437](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52171598838/job/161328626437) | 27 Dec 2026 | 109 | 19,629,869 | 7,791,530 |
| 2, judging weeks | [52171598838](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52171598838) | [161328626472](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52171598838/job/161328626472) | 27 Dec 2026 | 154 | 27,347,181 | 7,717,312 |
| 3, live weeks | [52171598838](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52171598838) | [161328626409](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/52171598838/job/161328626409) | 28 Dec 2026 | 214 | 39,135,636 | 11,788,455 |

The libraries of every round: lightgbm 4.7.0, numpy 2.5.5, scikit-learn 1.10.0, scipy 1.18.1 and
xgboost-cpu 3.5.0. They are the versions that the comparison of step 2.2 ran with.
