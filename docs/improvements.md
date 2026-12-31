# Improvements, only after stage 7

New ideas are collected here while the plan is being built. They are looked at only after
stage 7 is finished.

- A hand-built Tableau version of the dashboard. A Power BI version stood here as well. Since
  26 Dec 2026 Power BI is the tool of the dashboard itself, on the owner's word.
- Product pictures in the app, if H&M's rules allow.
- The ZOZOTOWN random test as extra proof for "what to show".
- Browsing data (Mercari) or a second retailer (The Complete Journey).
- A second warehouse, such as Snowflake or Databricks.

Noted in step 2.2, when the owner asked for a comparison of many models:

- Settings found by a search. Every model of step 2.2 has fixed settings that were written
  down before it was trained. A search would need weeks of its own to try settings on, apart
  from the selection weeks and the judging weeks.
- Stacking: a further model that learns how much to trust each model of a blend. The blends of
  step 2.2 are plain averages. Stacking would need weeks of its own to learn from as well.
- The neural network in PyTorch, with more layers or with one learned set of numbers for each
  product. The network of step 2.2 is written out in NumPy and sees the same 55 inputs as the
  other models.
- Checking the chances themselves: of the customers who are given a chance of 20 percent, do
  20 percent buy? Step 2.2 only uses the order of the customers.
- Features that step 2.1 left out and the owner can still add: the age and the club status
  from the customer file, the time of the year, and which kinds of products were bought.
- A faster way to read the features from BigQuery (its Storage Read API). The job of step 2.2
  packs the rows into text and reads them through the plain interface.

Noted in step 2.3, the replay of the live weeks:

- Training again every week. The model of the replay learned once, from the 40 weeks before
  the live weeks, and then scored all twelve of them. A retailer could let it learn again each
  week from everything up to then. That is twelve trainings in place of one, and a second
  replay to compare with the first.
- How much of the list changes from week to week. A marketing team that writes to the top
  tenth every week wants to know how many of last week's names are on this week's list. The
  scores of all twelve live weeks are stored, so it can be counted without a new model.
- The chances by part of the line. Step 2.3 sets the model's forecast against what happened
  for all scored customers and for the top tenth. The same can be done for each tenth of the
  line, which shows where the chances are too high and where too low.
- Setting the chances right after the fact. If the forecast is off in the same direction week
  after week, a simple correction learned on earlier weeks could bring it into line without
  changing the order of the customers.
- A margin of error for the read-out, worked out by drawing the customers of a week again and
  again by chance. The page of step 2.3 gives none.

Noted in step 2B.1, the customer groups:

- A stricter rule on small counts. The rule of step 1.2 leaves a count of 1 to 9 customers
  empty. It does not look at what can be worked out from the counts that are shown. Where a
  table shows the size of a group and nearly all of its customers, the few that are missing
  follow by subtraction. And where two counts of one column are left empty, their sum follows
  from the total of the column. Both happen once in the tables of step 2B.1, and
  [decisions.md](decisions.md) says where, without the numbers. A stricter rule would leave
  a second figure empty on purpose in such a case. It needs new SQL, a new check and a new
  build, and it is the owner's to decide.
- A margin of error for the shares of the groups, worked out by drawing the customers of a
  group again and again by chance. The page of step 2B.1 gives none, and the share of a small
  group moves more by chance than the share of a large one.
- A day of the groups for which the customer file is known as it stood on that day. The file
  of the data is one list for its whole time, so the group "No purchase yet" also holds
  everybody who first bought after the day of the groups. The data does not say when a
  customer came into the file. With another source that did, the group could hold only the
  customers the retailer knew on that day.

Noted in step 2B.2, the moves between the groups:

- The way a customer takes between the two days. Step 2B.2 sets the group of one day against
  the group of the day a year later. A customer who is Regular on both days may have stayed
  away for months in between. The groups of a day in every quarter would show the way, at
  the price of days with fewer weeks of purchases behind them.
- How much of a fall is to be expected. A group that is picked because its customers bought
  often will on average buy less often in the year after, even if no customer changes. The
  page of step 2B.2 says so and does not measure it. It could be measured inside one year:
  draw the groups from every second week of a year and count the purchases of the weeks in
  between. The customers and the year are then the same, and what is left of the difference
  comes from the picking.
- A second pair of years. The data holds one pair, and its second year has five weeks
  without sales through one of the two sales channels. With more years of data the same
  table could be counted for a pair of ordinary years.
- A margin of error for the shares of the moves, worked out by drawing the customers of a
  group again and again by chance. The page of step 2B.2 gives none.

Noted in step 4.2, the ranked list:

- More sources of products. The three sources of step 4.2 are what a customer bought before,
  what was bought on the same day as those products, and the best-sellers. Only a small part
  of what the buyers went on to buy was among the candidates that these three bring: the page
  of step 4.2 has the share. Other sources could bring more of it: the newest products of the
  departments a customer buys from, what customers of the same age group buy, what a
  customer's next purchase tends to be after a product, and not only what is bought on the
  same day. Each new source is a change of the rules and needs weeks of its own to be tried on.
- Settings found by a search, and a second kind of model. The model of step 4.2 has settings
  that were fixed in advance, and it is compared with no other model. A model that learns the
  order of a customer's candidates directly, and not a yes or no for each candidate, is one
  to try.
- A rule on variety. A ranked list may hold the same design in two colours. A rule could keep
  only the best colour of a design, or spread the list over several kinds of product. Whether
  that finds more buyers or fewer would have to be counted.
- A score that can be read as a chance. The model learns from every candidate that was bought
  and from one in ten of the others, so its number is too high as a chance and is used only
  as an order. It could be set right for that draw and then checked against what was bought.
- Lists for customers who did not buy in the week. Step 4.2 makes a list for every buyer of a
  week, because a list can only be tried on somebody who bought. Whether the lists of the
  customers who stayed away look sensible is a question that hits cannot answer.

Noted in step 4.3, the judgement on the live weeks:

- A way to tell the weeks from the model. On the live weeks all three lists found a smaller
  share of the buyers than in the first look, and the ranked list was further ahead of "Buy
  again". The two differ in the weeks, in the buyers and in what the model had learned from,
  so no cause can be read from them. The lists of the live weeks could be made a second time
  with the model of step 4.2, which learned from 28 weeks. Then only the model would differ.
- A model that learns again as the weeks go by. The model of step 4.3 learns once, before the
  first live week, and by the last live week it is eleven weeks old. It could learn again
  every week or every month, from everything before the week of the list. Whether that finds
  more buyers would have to be counted, on weeks that no list was tried on.
- A list for a customer of whom nothing is known. For a customer without a purchase in the
  52 weeks before, all three lists hold the best-sellers of the week, so the ranked list
  knows no more of them than what sells. Other sources could give them something better: the
  best-sellers of the same weeks a year before, or what customers buy who buy for the first
  time. Using the customer file for it, such as the age group, would be the owner's
  decision: stage 2 left that file out on purpose.
- More of a product on the list of an example. The list of an example shows the name, the
  type and the colour group of a product, and two different products can agree in all three.
  One more word, such as the pattern of the fabric, would tell most of them apart. It is a
  change of what is shown of an example, so it waits for the owner's word.
- More examples, or examples from several weeks. The six examples come from one week, and
  none of them has a hit, which is the ordinary case. A second fixed draw from another week,
  or two examples for each group, would show more lists. The draw would have to be written
  down before its result is looked at, as this one was.

Noted in step 3.3, the discount score:

- A second version of the score, tested on other weeks. The score did not pass its test: a yes
  says reliably that a customer seldom buys on their own, and not reliably that they buy at
  reduced prices when they buy. A second version could ask for a smallest number of pieces
  behind its second part before it says yes, or pull that part harder towards the average.
  Either is a changed rule, and it would be made by somebody who knows the results of the 12
  live weeks, so those weeks cannot test it. The 12 judging weeks of step 2.2, 8 Apr to 30 Jun
  2020, could. The purchase model has a score for every scored customer of those weeks, and no
  discount score was ever worked out for them. They lie before the live weeks and not after
  them, their first three weeks lie in the time without sales through channel 1, and who bought
  in them is known. The page of a changed score would have to say all of that. It is the
  owner's to decide.
- A look at how many pieces stand behind a yes. A guess, and no result: a customer who is
  unlikely to buy has often bought few pieces, so the second part of their score rests on
  little and is pulled towards the average of all customers. Nobody looked at it. The look
  needs a rule of its own, written down before the numbers are seen.
- A margin of error for the two pass lines. Each line compares two shares in a week and counts
  the weeks in which it holds. It does not ask whether a difference is larger than chance alone
  would give, and the second line rests on a few hundred customers with a yes who bought in a
  week. A range around each share, as step 3.1 works one out for the voucher test, would say
  that.
- A pass line for the simple rule. The rule "part 2 alone" stands next to the score without a
  line of its own. Whether a customer who bought at reduced prices before goes on doing so
  could be tested by itself, with a line that is written down in advance, on the same judging
  weeks.
- The stricter rule on small counts, which is noted under step 2B.1 above, would close two more
  gaps in the tables of this step. [decisions.md](decisions.md) says where, without the
  numbers.
- What a better score cannot do. H&M's data never says who was offered a discount, so no score
  built on it can show what a discount changes. Only a test in which chance decides can show
  that. The second half of step 3.3 describes such a test on one page, and the project runs
  none.

Noted in step 5.1, the final list:

- A look at the lists of products by customer group. On the final list half of the products
  are best-sellers that the customer had not bought, far more than on the lists of the buyers
  of the live weeks. A guess, and no result: many customers of the list last bought months
  ago, few of their products are still sold, and best-sellers fill the rest of their lists.
  Nobody looked at the lists by group. The look needs a rule of its own, written down before
  the numbers are seen.
- A judgement of the lists over all customers of a week. Steps 4.2 and 4.3 judged a list only
  on the customers who bought in its week, because only for them can a list be set against
  what was bought. The final list gives a list to everybody, and most customers of a list do
  not buy in its week. How a list does over all scored customers of a week, the buyers and
  the others together, could be counted on the live weeks, with a rule that is written down
  first.
- Finer words for the chance of buying. The list says "high" for the upper half of the order
  and "low" for the rest. Anything finer, or the model's own chance, needs the look at the
  chances that step 2.3 left open: the scores were good as an order and less sure as chances.
- The stricter rule on small counts, which is noted under step 2B.1 above, would close one
  more gap, in the tables of this step. [decisions.md](decisions.md) says where, without the
  number.
- A newer week. The list is made for the week after the data ends. With newer purchases the
  same two jobs would make a list for a newer week, and nothing else would have to change.

Noted in step 5.2, the table of the tests:

- One sentence on what each test cannot say. A row gives the verdict of a test and sends its
  reader to the page of the step for the limits. A column with the most important limit of
  each test, in one sentence, would bring that limit onto the dashboard, next to the word
  "passed". It needs a rule for which limit is the most important one, and sentences that code
  takes from the pages.
- The day of the rule and the day of the result. The page of every step names the commit with
  its rules and the run that built its tables. Two columns with those two days would let a
  reader of the dashboard see that each rule came before its result.
- A row for each test that came later. Done on 30 Dec 2026: the yes or no rule on the
  customers of the voucher shop has its row in the table of the voucher shop, and the test of
  the ask-the-data assistant has one in the first table.
- Fewer checks on the two tables. Each of their 36 checks is a query of its own, and BigQuery
  counts at least 10 MB for every query that reads a table. So the checks read 0.35 GiB at
  every build, though the two tables hold twelve rows. One check for each table that looks at
  every column at once would read 0.02 GiB. The log would then no longer name each thing
  that is checked.

Noted in step 3.2, the yes or no rule for vouchers:

- Learning from the targeted part as well. The files of the voucher test hold a second,
  larger part, in which the shop chose who got a voucher. The paper behind the test is about
  that very question: how to learn from such data what a voucher adds. The step uses the
  random part alone, because only there did chance decide. A model that also learns from the
  targeted part would have about five times as many customers to learn from, and it would
  still be judged on the random part. It needs the facts of the targeted part, which are not
  loaded, so the owner is asked first, and it needs a rule for how the shop's choice is
  taken into account.
- A larger test. The step says in advance that the test may be too small to tell a good rule
  from a random choice, because the whole effect of the voucher is small. Only the shop
  could run a larger test. A second published test of the same kind would be the nearest
  thing, and it would be a new data set, which the owner decides.
- Other ways of learning what a voucher adds. The step names one rule in advance and shows
  two more orders next to it. Other learners exist, for example one model that reads the
  voucher as an input, or a model that is fitted to the difference directly. Each would be a
  candidate that is named before its result, and a choice among candidates would need
  customers that are held back for the choice alone.
- Settings that are searched for. The models of the step have settings that were fixed in
  advance and never tried against others. A search would need a second cut inside the
  customers to learn from, so that no setting is picked on the customers it is judged on.
- A line that is picked on other customers than it is shown on. The owner picks the line
  between yes and no from the table by tenths, and that table is counted on the same
  customers on whom the line is then shown. A cut into customers for picking the line and
  customers for showing it would make the figures at a picked line fair.
- Money. A voucher costs something and a response is worth something, and the data holds
  neither. With the two numbers of a real shop, the line could be put where one more voucher
  stops paying for itself.
- Names for the facts. Nobody outside the shop knows what the facts of the test mean, so the
  rule can be judged and not explained. With a shop's own data the page could say which
  kinds of customers get a yes.
- A count of the customers who share their facts, taken further. The step counts the
  customers who are written alike in every fact. If there are many, the ranges of steps 3.1
  and 3.2 could be worked out a second time with each set of facts as one unit. That would
  be a new rule, written down before the look.

Noted after the result of step 3.2:

- The simple order, named in advance. In the test the order by who responds at all came out
  ahead of the rule of the step. That order was looked at after the fact, next to two others,
  so the test of this step cannot count as its test. On customers that no order was tried
  on, it could be named as the rule before any result. The data holds no such customers: a
  second published test would be a new data set, which the owner decides.
- Which facts carry a trace of who got a voucher. The answer of the rule hangs together with
  who got a voucher by more than chance gives, although the facts that differed most were
  left out. A model that tries to tell from the facts who got a voucher would show whether
  the facts that are left still say it, and which ones. It would be a new look at the test,
  with a rule that is written down first: what counts as "the facts say it", and what
  follows for the facts that a model may read.
- A range for the gap between two orders. The step has a range for each order and none for
  the gap between two of them, because all orders are tried on the same customers. Drawing
  the customers anew many times, with every order kept on each draw, would give such a
  range. Until then nothing says whether one order is ahead of another by more than chance.
- The effect counted as a share, not in points. The check counts what a voucher adds in
  percentage points. A voucher that raises everybody's chance by a like share then adds the
  most points where the most customers respond anyway. A second read-out could ask where a
  voucher raises the chance by the largest share. Which of the two a shop cares about
  depends on what a response is worth and what a voucher costs, and the data holds neither.
- A row in the table of the tests. The test of this step gets its row in the table of the
  voucher shop when the month's free reading starts anew: the row changes files that the
  checks in BigQuery read.

Noted in step 3.3, second half, the design of a test:

- A test over several weeks. The arithmetic of the design is for one week. More weeks would
  let a test see a smaller effect, but a customer who is drawn in four weeks is not four
  customers. How much more weeks would help could be worked out from how often the same
  customers buy again. That would be a new look at the data, with a rule that is written
  down first.
- The voucher test read in proportion. The design asks its second question in proportion.
  The idea further up, "The effect counted as a share, not in points", would read the test
  of step 3.2 in the same way.
- Several sizes of a discount. The design tries one size, which a person decides. A test
  with several sizes would say where a larger discount stops paying. It needs several times
  the customers, and the side with a yes is small as it is.
- A line in money. The design shows what the customers paid next to its two questions and
  gives it no line. A retailer could write down beforehand what an extra buyer has to bring
  for an offer to pay, and judge by that. This project cannot: its prices have no currency.
- The page printed by a job. The length of the page was measured once, by printing it by
  hand. A job could print the page at every change and count the sheets.

Noted in step 6.3, the ask-the-data assistant and the test of its models:

- A larger hosted model behind the one setting. The models of the test are small ones that
  run inside a GitHub job, on a machine without a graphics card. A hosted model would answer
  more questions right: a larger Nemotron or a Claude model, for example. It needs an account
  and a key that only the owner can create, and it can cost money. The setting has a place for
  the address, the name and the key, and the test can be run again for such a model.
- Letting a model think before it answers. Two of the four models are made to write their
  thinking down first. The test switches that off for all, because thinking takes long on a
  machine without a graphics card. A test with thinking switched on would say what it is
  worth.
- Words and settings for each model. The test asks every model in the same words and with
  the same settings. One publisher recommends another temperature for its model, and the
  practice runs showed that a line that helps one model can cost another. Words for each
  model would need practice questions for each, or the test would flatter the models.
- More rounds, or more questions. The test has three rounds, because the same question can
  get another answer on another machine. More rounds would say more about that. More
  questions would say more about the models: three answers to one question are not three
  questions.
- The tables of the tests for the assistant. The two tables with every test of the project
  are no result tables, so the assistant cannot be asked which tests passed.
- More functions for the assistant. The safety checks allow a short list of functions.
  Arithmetic with days and a cast to a whole number are not on it, so a question that needs
  one of them gets no answer.
- The assistant as a page of a portal or of the dashboard. The assistant is a job on GitHub
  that is started by hand. The code that checks a query and runs it does not care where the
  question comes from, so a page could take it in.

Noted after the result of step 6.3:

- Words that are written before any model answers. The words that a model is told were
  improved on practice questions while all four models answered them, and the model that the
  test names is the one that gained most from the first change. Words that are frozen first,
  or practice with models that take no part in the test, would keep the words from leaning
  towards one model. It would be a new test, with new questions.
- Help where the chosen model stops. It was right least often where two rows or two tables
  are set against each other. Worked examples of such queries in the words that a model is
  told might help. That is a new wording, so it would need new questions as well.

- A safety check for the words that BigQuery keeps for itself. When BigQuery had the last word
  on the test, it refused five of the queries. Each of them names a column `group`, which
  BigQuery does not take as a name. The safety checks could refuse such a query on the first
  machine and say why, and the model would get its second try. It would change what an answer
  of the test is, so the test would need a new run.

Noted in steps 6.1 and 6.2, the weekly run and the weekly brief:

- A replay in which the models learn again. In the weekly run no model learns: the scores
  and the lists of every week of the replay were made once, in steps 2.3, 4.3 and 5.1. A
  replay could let both models learn anew before each week, from everything up to that week,
  as a shop would. It would show how much a model gains from the newest weeks. It needs new
  rules, because the programs of those steps are fixed, and it reads much more in BigQuery.
- A list for every customer of every week of the replay. Only the last place of the replay,
  the week after the data ends, has a list for everybody. The live weeks have lists for the
  customers who bought in them, because only those could be judged. Lists for everybody would
  need about a dozen more runs of the product job and more storage than the free allowance
  leaves.
- A larger model for the opening paragraph. The model of the brief is a small one, and it
  mostly follows the pattern that it is shown. A larger hosted model might write a paragraph
  that picks what is unusual about a week. It needs a key that only the owner can create, and
  the checks would have to be tried on what it writes.
- More than one paragraph, or a paragraph for each part of a brief. The checks work sentence
  by sentence, so they would hold for a longer text. The practice runs would have to be done
  again.
- Checks that read more of a sentence. Code checks that a figure stands next to the words
  for what it counts. It cannot tell what a sentence means. A second model that reads the
  paragraph against the figures could be tried, with a test of its own, on paragraphs that
  are known to be wrong.
- A mark in a brief of the trial for a paragraph that the reading by hand found wrong. The
  briefs of the trial show what the checks let through, as it is. A line under such a
  paragraph could say what the reader found.
- Figures from one week to the next. A brief sets no week against another, because it has no
  figure for that, and the checks refuse words such as "rose" and "fell". A table of changes
  from week to week, with a rule on what counts as a change, would let a brief say them.
- A run log on a page. The weekly run keeps its history in two small tables in BigQuery. A
  page that code writes from them could show when the replay moved and when a run was
  dropped.

Noted after the trial of the weekly brief:

- Both sides of a comparison, or neither. In the trial every paragraph from the second week
  on gave the share of reduced pieces of the buyers with a yes and left out the share of
  the buyers with a no, also in the weeks in which that one was higher. The model is handed
  each share in a sentence of its own. One fact that holds both shares would make it hard to
  name one alone. So would a check that refuses a paragraph which names one share of such a
  pair without the other. Either is a new rule, so the practice runs and the trial would
  have to be done again.
- A fixed sentence in place of the model. The paragraphs of the trial were right and nearly
  all alike. A sentence that code fills with the figures of the week would say as much, could
  not leave out a figure by accident, and would need no model in the weekly run. The brief
  would lose the one part that a model writes, which the design asks for.
- A reading by hand for the briefs of the weekly run. In the trial every paragraph that is
  shown was read once against its figures. A brief of the weekly run appears without such a
  reading. A small file that says which briefs somebody has read, and a line in the list of
  the briefs, would show it.
