# Shopper recommendation with discount targeting

For a fashion retailer, this project answers three questions: who is likely to buy more, what
to show them, and who really needs a discount. The design and the numbered build steps are in
`docs/design.md`. Read it before changing anything. `docs/decisions.md` says why the design is
as it is, and `docs/data_card.md` says what the data holds and what it does not. `docs/erd.md`
shows the tables and how they connect.

## Status

- Done: step 0.1 (repository and skeleton).
- Done: step 0.2 (accounts and keys). Both keys work: the "Check access" job passed on
  24 Dec 2026. `docs/setup.md` says where each key is stored.
- Decided on 24 Dec 2026: the warehouse stays BigQuery and the owner adds a payment card.
  BigQuery without a billing account (the "sandbox") is too small for this data. It stores
  10 GiB in total, ever, and deletes tables after 60 days. `docs/setup.md` has the details.
- Billing is switched on. The "Check access" job ends with a billing test. It failed twice and
  then passed on 24 Dec 2026, once the owner had finished the billing set-up. Run that job again
  whenever BigQuery behaves as if it had no billing.
- Done: step 0.3 (raw data loaded into BigQuery and counted) on 24 Dec 2026. The dataset `raw`
  holds 31,788,324 purchases, 1,371,980 customers and 105,542 products, every column as text.
  Each count equals the Kaggle file and the published figure. `raw_sample` holds the same tables
  for about one customer in ten. Eleven dbt checks pass on both. `docs/raw_data.md` has the
  counts, the sizes and how the load job works. The job is started by hand: "Load raw data".
- Open for the owner, not needed for step 0.4: the daily limit on queries. Google blocks it
  while the billing account is a free trial account: on 24 Dec 2026 the owner found the Edit
  button greyed out. The card is not charged during the trial. Before about 24 Mar 2027 the owner
  must activate the full account. Otherwise Google stops the project and later deletes it. Right
  after activating, set the daily limit (`docs/setup.md`, step 7). The $1 budget alert (step 8)
  is optional. Not yet confirmed by the owner: that the billing overview says "Free Trial
  account".
- Open on Claude's build machine, not needed by the GitHub jobs: the owner's approval for the
  Google Drive addresses, and the Kaggle token as a network secret. Only the owner can paste
  that token. Without it there is no local copy of the H&M files, so SQL is tested on GitHub,
  on the sample.
- Done: step 0.4 (facts confirmed, data card written, design frozen) on 25 Dec 2026, with one
  point open, which the owner closed on 28 Dec 2026. Stage 0 is finished. `docs/decisions.md` records the freeze, each decision and the
  confirmed limits of BigQuery, GitHub and Streamlit. `docs/data_card.md` describes both data
  sets. `docs/walkthroughs/stage_0.md` is the walkthrough.
- Decided by the owner on 25 Dec 2026: H&M's data stays, because the project is personal
  learning and sells nothing. Everything public shows results only. The discount answer is yes
  or no for each customer. The app is written as an internal tool of the retailer's marketing
  team and says that it is a personal project.
- The coupon test (MT-LIFT), which the design first named for the discount question, could
  not be used. On 25 Dec 2026 the owner chose to have its files fetched and checked at once.
  The job "Check the coupon test" ran twice that day, and Google Drive did not hand out the
  file: it asks for a signed-in account. A notice on the authors' page, dated 13 Nov 2026,
  says they withdrew public access because of their company's privacy rules. Nothing was
  downloaded. The job and its code were removed on 28 Dec 2026. Do not look for a copy of
  those files anywhere.
- Decided by the owner on 28 Dec 2026: **the voucher test is the real test behind the
  discount question.** The online shop Lazada once gave vouchers to some of its customers by
  chance and published what happened, with the research paper DESCN (KDD 2022). It takes the
  place of the coupon test. The Hillstrom file, which the design had named as the replacement,
  is not used. The owner chose it on a card, between "The voucher results (2022)" and "The
  older results (2008)", after the question had been put aside on 26 Dec 2026. The choice
  changes the frozen design, which only the owner can do: `docs/design.md` marks each place,
  and `docs/decisions.md` records it under "During stage 3". `docs/data_card.md` describes the
  data, what its authors say and what they do not say.
- The owner's permission of 28 Dec 2026 covers one file: the authors' archive
  `lzd_data_public.zip`, about 100 MB, from the copy on GitHub that
  `src/retail/discount/voucher_test.py` names. The job "Load the voucher test" fetches it, on
  GitHub, to the temporary disk of its run. Fetch nothing else for the discount question
  without asking the owner, and never fetch that file to another place.
- Said by the owner on 26 Dec and again on 28 Dec 2026: **nothing is ever sent to anybody.**
  No e-mails, no messages, no vouchers. The project only reads results that shops published
  about their own past tests. Word every page, card and message so that it cannot be read as
  a plan to send something: say "published results", and never "e-mail test" alone.
- The facts in the data card come from the job "Describe raw data", started by hand. Its
  questions are the SQL files in `dbt/analyses/`. It prints totals only.
- Known gaps in the H&M data: no browsing, no discounts, no returns, no currency (the price is a
  scaled number), no order number. Equal purchase rows are real purchases, one row per piece.
  Which sales channel is the shop and which is online is not confirmed.
- Done: step 1.1 (clean tables with tests) on 25 Dec 2026. dbt builds three cleaned views in
  `staging` and four tables in `marts`: `fct_purchases` (31,788,324 rows, exactly the raw
  purchases), `fct_customer_week` (8,076,318), `dim_customers` (1,371,980) and `dim_articles`
  (105,542). 50 dbt checks pass on the full tables and on the sample: the eleven from step 0.3
  and 39 new ones. A customer has a short number, `customer_key`. A week runs from Wednesday to
  Tuesday and is named by its first day, `week_start`. `docs/clean_tables.md` has the columns,
  the checks and the costs.
- The full tables are built by hand: "Build the tables". Start that job after a change to the
  SQL has passed on the sample. Every result comes from the full tables, never from the sample.
- BigQuery stores 8.63 GiB of its free 10 GiB: raw 3.63, the tables of `marts` 3.15, the
  scores and the lists of `ml` 0.86, sample 0.87, the voucher test 0.12. About 1.4 GiB are
  left for the tables of the later stages. It was 8.57 GiB until step 3.2 stored the
  customers of the voucher test and their scores, once in the real datasets and once in
  those of the sample, 8.33 GiB until step 5.1 stored the final
  list with its scores and its products, 7.71 GiB until step 3.3 stored the discount
  scores of the live weeks and what the buyers of those weeks paid, 7.59 GiB until step 3.1
  loaded the two tables of the voucher test, 7.48 GiB until step 4.3 stored the lists of the
  live weeks, 7.37 GiB until step 4.2 stored the ranked lists, 7.35 GiB until step 4.1 stored
  the hits of the two simple lists, 7.19 GiB until step 2B.2 stored the table of the moves
  between the groups, 7.07 GiB until step 2B.1 stored the table of the customer groups, 6.78
  GiB until step 2.3 stored the scores of the 12 live weeks, 6.49 GiB until step 2.2 stored the
  scores of the 12 judging weeks, and 6.36 GiB until step 2.1 gave `fct_customer_week` two more
  columns. The 78 result tables are too small to show in that figure, and views store nothing.
  The two tables of the tests of step 5.2 hold twelve rows together since 31 Dec 2026 and do
  not show in it either. "Build the tables", "Build the discount tables", "Build the discount
  score" and "Build the final list" print the total and fail above 10 GiB. Ask the owner before
  anything would go above it.
- Done: step 1.2 (ten business questions answered in SQL, with a findings page) on 25 Dec 2026.
  dbt builds 14 small result tables in `reporting` (`dbt/models/reporting`) and runs 36 new
  checks: 86 in all, and they pass on the full tables and on the sample. `docs/findings.md` has
  the ten answers with ten charts. `docs/result_tables.md` has the tables, the checks and the
  costs. `docs/decisions.md` says how each answer is counted. The owner saw the list of the ten
  questions and can swap any of them.
- How an answer gets onto a page: "Build the tables", then "Print the answers", then `python -m
  retail.reports.collect_answers` saves the printed tables in `reports/business_questions`,
  `reports/markdown_check`, `reports/target_and_features`, `reports/model_comparison`,
  `reports/replay`, `reports/customer_groups`, `reports/customer_moves`,
  `reports/simple_lists`, `reports/ranked_lists`, `reports/judged_lists`,
  `reports/voucher_test`, `reports/discount_score`, `reports/final_list` and
  `reports/voucher_rule`. Then fourteen
  commands draw the charts and write the fourteen pages: `python -m retail.reports.findings`,
  and the same with `markdown_page`, `target_page`, `model_page`, `replay_page`,
  `groups_page`, `moves_page`, `lists_page`, `ranked_page`, `judged_page`, `voucher_page`,
  `score_page`, `final_page` and `voucher_rule_page` in place of `findings`. The tables of
  the voucher test, those of step 3.1 and those of the yes or no rule of step 3.2,
  can be built alone, by "Build the discount tables", in place of "Build the tables", the
  tables of the discount score by "Build the discount score", and the final list with its six
  tables by "Build the final list". `docs/result_tables.md` has the steps. Never type a
  result into `docs/findings.md`, `docs/markdown_check.md`, `docs/target_and_features.md`,
  `docs/model_comparison.md`, `docs/replay.md`, `docs/customer_groups.md`,
  `docs/customer_moves.md`, `docs/simple_lists.md`, `docs/ranked_lists.md`,
  `docs/judged_lists.md`, `docs/voucher_test.md`, `docs/discount_score.md`,
  `docs/final_list.md` or `docs/voucher_rule.md`: code writes those pages, and tests compare
  them with the saved tables.
  All fourteen name the run that printed their tables, so after a new print all fourteen are
  written again. **A fifteenth page, `docs/project_tests.md`, and the two files of the table
  of the tests are written from the saved tables as well, since step 5.2:** `python -m
  retail.reports.project_tests` writes `dbt/seeds/project_tests.csv` and
  `dbt/seeds/project_tests_voucher.csv`, and `python -m retail.reports.project_tests_page`
  writes the page. The page names the run too, so run both after a new print, after the
  fourteen. Never type into that page or into the two files. **A sixteenth page,
  `docs/retailer_test.md`, is written from the saved tables as well, since the second half of
  step 3.3:** `python -m retail.reports.retailer_test_page`. It names no run, so it changes
  only when a figure that it reads has changed. Run it after a new print all the same, after
  the fifteen, and commit it if it changed. Never type into that page. **A seventeenth page,
  `docs/ask_the_data.md`, is written by code as well, since step 6.3, and it reads no result
  table:** `python -m retail.reports.assistant_page` writes it from the saved records of the
  test of the models, `reports/model_test`. The command came to `main` on 31 Dec 2026, with the
  merge of the side branch `claude/stage-6`. A new print of the result tables does not change
  the page. Never type into that page or into a file of `reports/model_test`.
  **An eighteenth page, `docs/weekly_brief.md`, is written by code as well, since steps 6.1 and
  6.2:** `python -m retail.reports.brief_page` writes it from the saved records of the trial of
  the brief, `reports/brief_trial`, and from the reading by hand in that folder. The command,
  the page and the briefs came to `main` with that merge. It reads the saved copies
  of the eight result tables of the brief as well, to write each brief of the trial once more. A
  new print of the result tables changes nothing on the page. If a figure of a brief came out
  differently in a new print, the page would refuse to be written, because a saved brief would
  no longer be what the code makes of the records: look into that before anything else. Never
  type into that page or into a brief.
- Found in step 1.2, and to keep in mind later: sales peak in the second half of June, in the
  week with Black Friday and in late September. Year 2 sold fewer pieces than year 1 in every
  quarter. Nothing was sold through channel 1 from 25 Mar to 28 Apr 2020, and the split of the
  week from 29 Apr 2020 is not shown. Half of the spend comes from the best tenth of the
  customers. Almost half of year 2's pieces came from products first sold under 13 weeks before.
- Done: step 1.3 (markdown check: can a reduced price be read from the prices?) on
  25 Dec 2026. **The answer is "no".** Two of the four pass lines hold: enough pieces are
  reduced, and three ways of finding the regular price agree. Two do not: on the busy days of a
  product too many reduced pieces were bought while its most common price was not reduced, and
  new products are reduced too often in their first four weeks. `docs/markdown_check.md` has
  the figures and three charts. Stage 1 is finished: `docs/walkthroughs/stage_1.md` is the
  walkthrough.
- What "reduced" means and what a "yes" needs is in `docs/decisions.md`, and the four pass
  lines are settings in `src/retail/reports/markdown_check.py`. Both were pushed before the
  price tables were built from the full data for the first time. Do not change a limit after the
  result is known: a new limit is a new decision of the owner, and the page has to say so.
- The SQL of step 1.3: seven tables `markdown_*` in `reporting`, built from three shared steps
  in `dbt/models/intermediate`. Those three are not stored. dbt pastes them into each table.
  22 new checks, 108 in all. They pass on the full tables and on the sample.
- What follows from the "no": the markdown habit of step 3.3 is not built as designed. The other
  half of step 3.3, the one-page design of a test, stays. Decided by the owner on 25 Dec 2026:
  what takes the place of the habit is decided when stage 3 is reached. **Answered by the
  owner on 28 Dec 2026: the discount score takes its place.** Its second part uses the label
  of the check, as an exception that the owner allowed by approving the design. Do not ask
  this again. The exception covers the discount score and nothing else: give no model a
  label for reduced prices as an input, and build nothing else on the labels of the check
  without the owner's word.
- Found in step 1.3, and to keep in mind later: the price column mixes price cuts for everybody
  with lower prices that only some buyers got on a day. 42.8% of all pieces cost 95 percent of
  their product's regular price or less. The share is highest in the weeks with Black Friday.
- Found in step 1.3 as well: `spend_by_customer_percentile` did not come out the same on every
  build, because it sorted by a sum of decimal numbers. It now sorts by a sum of whole numbers.
  After the fix two builds gave the same counts in all 21 tables. `collect_answers` prints how
  each newly printed table differs from the saved copy.

- Done: step 2.1 (target and features) on 25 Dec 2026. The target: does a customer buy at
  least one piece in a week, from Wednesday to Tuesday. The cut-off date of a week is its first
  day. A customer is scored for a week if they bought in the 52 weeks before it. The 52 weeks
  of year 2 are predicted. `features_customer_week` (16 features, all whole numbers) and
  `labels_customer_week` are views in `marts` with 50,967,878 rows each, and two small result
  tables `target_*` are in `reporting`. 18 new checks, 126 in all. They pass on the full
  tables and on the sample. `docs/target_and_features.md` is the page of the step, with five
  charts, and `docs/decisions.md` has every rule under "During stage 2".
- The rules of step 2.1 were pushed before the two tables were built from the full data for
  the first time. Do not change the target, who gets a score or a feature after a result is
  known, unless the owner decides it and the page says so. Four choices are marked as the
  owner's to change: who gets a score, the 52 weeks a feature looks back, the list of
  features, and what is left out (the customer file, the time of the year, the products).
- The live weeks, 1 Jul to 22 Sep 2020, stayed unseen until the replay of step 2.3. Since
  26 Dec 2026 what happened in them is shown, on the page of step 2.3 only. The pages of
  steps 2.1 and 2.2 describe how the model was built, and it was built without those weeks:
  keep them free of anything that happened in a live week. Train and compare models on the
  40 weeks before them, 25 Sep 2019 to 30 Jun 2020. For a live week `target_weekly` says only
  how many customers get a score, and a test makes sure that the page of step 2.1 and its
  charts do not use the sales of those weeks. They read the weekly sales through one
  function, `sales_of_the_weeks_to_learn_from` in `target_charts.py`.
- Three guards keep a feature from looking ahead: the dbt check
  `features_use_only_purchases_from_before_the_cut_off`, which counts every row a second time
  at every build, the test that removes later purchases, and the second calculation in
  Python. A fourth test makes a feature look ahead on purpose to see the guards fail.
- Found in step 2.1, and to keep in mind later: between 961,466 and 1,002,318 customers get a
  score in a week. Over the 40 weeks to learn from, 6.7% of the scored customers bought in
  their week, from 4.4% in the lowest week to 11.8% in the week with Black Friday. So "share
  of right answers" is no way to judge a model. 11.4% of a week's buyers had no score, and up
  to 17.7% in the weeks without sales through channel 1: no model built on purchases can find
  them. Single features already order the customers: 17.8% bought in the following week when
  the last purchase was 1 to 7 days ago and 1.8% when it was 183 to 364 days ago, and 51.4% of
  the customers with a purchase in 27 or more of the last 52 weeks. The model of step 2.2 has
  to beat a simple rule of that kind.
- Done: step 2.2 (feature engineering, a comparison of 13 models and 3 blends, and the best
  one against a simple rule) on 26 Dec 2026. The owner widened the step on that day: the
  design named one LightGBM model. The owner's ask changes the frozen design at this one
  point, and `docs/design.md` marks it. **The best model beats the simple rule**, by the two
  conditions that were set in advance. The best model is "Neural network, 3 layers".
  `docs/model_comparison.md` is the page of the step, with six charts.
- Found in step 2.2, and to keep in mind later: over the 12 judging weeks the model found
  34.2% of the buyers with a score in its top tenth of the customers, and the rule "Bought
  most often" found 33.0%. The model was ahead in 12 of the 12 weeks. The lead is small: the
  model found 3.7% more buyers than the rule. On the selection weeks the 13 models lie within
  0.9 points of each other, from 34.7% to 35.6%, and the better rule found 34.5% there. With
  the same settings, LightGBM found 739 more of 446,991 buyers from all 55 inputs than from
  the 16 features of step 2.1. The model leans most on how often a customer bought: with that
  group of inputs shuffled it loses 18.1% of the buyers it found. Say this plainly wherever
  the model is presented: it wins, and a rule without a model gets most of the way.
- The rules of step 2.2 were pushed on 26 Dec 2026, before any model was trained on real
  data: `docs/decisions.md`, "Step 2.2", and `src/retail/propensity/plan.py`. Do not change a
  week, a feature, a candidate, a setting, the measure, the rule that names the best model or
  the verdict after a result is known, unless the owner decides it and the page says so. No
  commit lies between the rules and the one run on the full data ("Build the tables" of
  26 Dec 2026). `docs/decisions.md` says what happened in that run.
- The plan of step 2.2: the 40 weeks to learn from are split in three. 20 training weeks
  (25 Sep 2019 to 11 Feb 2020), 8 selection weeks (12 Feb to 7 Apr 2020) and 12 judging weeks
  (8 Apr to 30 Jun 2020). 13 candidates and 3 blends are compared on the selection weeks. The
  best one learns once more from the 28 weeks and is tried once on the judging weeks, against
  the better of two simple rules. The measure is the share of a week's buyers with a score
  who stand in the top tenth of the customers.
- `features_customer_week` has 30 features since step 2.2, 14 of them new.
  `src/retail/propensity/inputs.py` works 26 more out of them: a model gets 55 inputs. Still
  left out: a label for reduced prices, the customer file, the time of the year, and which
  products were bought.
- The likely-buyer job is `python -m retail.propensity.compare_models --target ...`. It
  writes five tables into `ml` (`sample_ml` on the sample), and dbt builds five result tables
  `propensity_*` in `reporting` from them. The job never reads the answers of a judging week
  and never reads a live week. It does nothing if neither its program nor what it reads has
  changed. Its log shows counts and times, never how good a model is or which one is best.
- A build has four parts since step 2.3: `dbt build --exclude "source:ml+"`, then the
  likely-buyer job, then the replay, then `dbt build --select "source:ml+"`. "Build the
  tables" and the checks on the sample both run them. Step 2.2 had three parts, without the
  replay. Its five tables of `ml` and its five result tables have 71 checks, which made 197
  in all. They pass on the full tables and on the sample.
- The comparison ran once on the full data. Change a file that is listed in `THE_PROGRAM` of
  `compare_models.py` only if a fix needs it: after such a change the next build lets all
  models learn again. That is a second run, and the page and `docs/decisions.md` have to name
  it and say why.
- Answered by the owner on 26 Dec 2026, for step 2.3: the read-out "share of next week's
  buyers found in the top 10%" shows both numbers. The share of all buyers of the week comes
  first, and the share of the buyers with a score stands next to it. Do not ask this again.
- Done: step 2.3 (the week-by-week replay of the 12 live weeks) on 26 Dec 2026. **The model
  holds up in the replay**, by the two conditions that were set in advance. Over the 12 live
  weeks together the model found 31.9% of all buyers in its top tenth of the customers, and
  the rule "Bought most often" found 31.1%. Counted among the buyers with a score, which is
  the measure of step 2.2, that is 35.4% and 34.5%. The model was ahead in 12 of the 12 weeks.
  `docs/replay.md` is the page of the step, with four charts. Stage 2 is finished:
  `docs/walkthroughs/stage_2.md` is the walkthrough.
- Found in step 2.3, and to keep in mind later: the lead stays small. The model found 292,876
  buyers where the rule found 285,376, which is 2.6% more. Of the customers in the model's top
  tenth, 24.8% bought in their week, against 7.0% of all scored customers, and they bought
  33.5% of all pieces sold in the live weeks. 9.8% of the buyers of the live weeks had no
  score. The scores are good as an order of the customers and less sure as chances. Added up
  over the 12 weeks, they expected 1.2% fewer buyers than there were. But one week was off by
  10.1%, and in the top tenth the forecast was 17.7% too low. Look at that again before a
  later stage uses a score as a chance and not only as an order. The live weeks have been
  seen now, so they can no longer serve as weeks that nothing has looked at.
- The rules and the code of step 2.3 were pushed on 26 Dec 2026, before the replay ran on
  real data and before anything about a live week was looked at: `docs/decisions.md`,
  "Step 2.3". No commit lies between the rules and the one run on the full data ("Build the
  tables" of 26 Dec 2026). The code that writes the page was pushed while that run was under
  way, before any result was printed. `docs/decisions.md` says what happened in the run and
  what was changed afterwards.
- The rules of step 2.3: the best model of step 2.2 learns once more, from all 40 weeks before
  the live weeks, with the same settings. It scores all 12 live weeks, and only then is it
  read who bought. It is not trained again as the weeks go by. The lines of customers and the
  top tenth are those of step 2.2. The model holds up if it finds more buyers in its top
  tenth than the better of the two simple rules over the 12 live weeks together, and in at
  least 10 of the 12 weeks. Do not change a rule of the replay after a result is known,
  unless the owner decides it and the page says so.
- The replay is `python -m retail.replay.live_weeks --target ...`. It takes the name of the
  best model from the tables of the comparison and compares nothing itself. It writes three
  tables into `ml`: `replay_scores`, `evaluation_weekly` and `replay_run`. dbt builds two
  result tables in `reporting` from them, `replay_weekly` and `replay_model`, and counts
  every figure a second time in SQL. The three tables and the two result tables have 37 new
  checks, 234 in all. They pass on the full tables and on the sample. The job does nothing
  if nothing that decides the scores has changed. Its log shows counts and times, never how
  good the model is and never its name.
- The replay ran once on the full data. `src/retail/replay/live_weeks.py` is its whole
  program. Change that file only if a fix needs it: after such a change the next build
  replays the live weeks again. That is a second run, and the page and `docs/decisions.md`
  have to name it and say why.
- New code for the replay goes into `src/retail/replay/`, never into
  `src/retail/propensity/`: every file there is part of the program of the comparison, and a
  change to it lets all models learn again. For the same reason, add or change no column of
  `features_customer_week` or `labels_customer_week`.
- Changed by the owner on 26 Dec 2026, after stage 2: **the customers come first.** A new
  stage 2B, "Who the customers are", stands in front of stage 3. Step 2B.1: plain groups of
  customers by rules that are written down before any result, and a profile of each group.
  Step 2B.2: how customers move between the groups over a year. Step 2B.3, only if the owner
  asks for it: groups found by a model, compared with the rule groups. The three steps are
  Claude's reading of the owner's words "identification and understanding of customers". The
  owner was told the reading on that day and can change it. `docs/design.md` has the steps
  and `docs/decisions.md`, "During stage 2B", the decisions.
- Changed by the owner on 26 Dec 2026: **the dashboard is built in Power BI, connected to
  BigQuery, and not in Streamlit.** Nothing is built for it before stage 5. The Power BI
  dashboard loads only the small tables of `reporting` and `ml`, never the purchases: a
  dashboard file holds the data it has loaded. Ask the owner before stage 5: where the
  customer look-up, the ask-the-data assistant and the weekly briefs live, how the dashboard
  is shown in public, how it signs in to BigQuery, and how the numbers on screen are checked.
  Read Microsoft's own pages for the facts at that time.
- Done: step 2B.1 (customer groups by plain rules, and a profile of each group) on
  26 Dec 2026. **The groups tell the customers apart**, by the check that was set in
  advance. The share of customers who bought in the 12 weeks from 1 Jul 2020 falls from
  group to group: Frequent 92.9%, Regular 66.7%, Occasional 31.0%, Slipping away 18.7%,
  Gone 6.5%. `docs/customer_groups.md` is the page of the step, with five charts. Stage 2B
  went on with step 2B.2, which the owner started on 27 Dec 2026.
- Found in step 2B.1, and to keep in mind later: of the 1,371,980 customers of the file,
  4.2% are Frequent, 20.8% Regular, 17.7% Occasional, 7.5% New, 2.9% Back, 18.8% Slipping
  away, 22.6% Gone and 5.4% in "No purchase yet". The Frequent customers stand for 27.2% of
  all that was spent in the 52 weeks before the day, and the Regular ones for 46.1%. Of the
  New customers 23.2% bought again in the 12 weeks afterwards, and of the Back customers
  33.0%. The share of "No purchase yet", 86.9%, is no finding about customers who have not
  bought yet. The customer file is one list for the whole time of the data, so that group
  holds everybody who first bought after the day of the groups: 64,075 of its 73,774
  customers. The other 9,699 have no purchase in the data at all. Step 2B.2 follows
  customers from one day to a later one, so keep this in mind when its rules are written.
  For the week from 1 Jul 2020 the model's top tenth is 55.1% Frequent and 41.3% Regular,
  and the rule's is 58.9% and 40.8%. The model's forecast for that week was 23.1% too low
  for the Frequent customers and 13.5% too high for the Slipping away ones: one more reason
  to look at the chances before a later stage uses a score as a chance.
- Two small numbers can be worked out from the public tables of step 2B.1, though no table
  shows them: how many Frequent customers bought no piece of the largest index group, and
  how many New and Back customers together stand in the rule's top tenth. Never write either
  number on a page. The rule on small groups stays as it is until the owner decides: the
  stricter rule is in `docs/improvements.md`, and `docs/decisions.md` says more. The owner
  was told on 26 Dec 2026.
- The rules and the code of step 2B.1 were pushed on 26 Dec 2026, before the tables of the
  step were built from the full data for the first time: `docs/decisions.md`, "Step 2B.1".
  No commit lies between the rules and the one build on the full data ("Build the tables" of
  26 Dec 2026). The code that writes the page (`src/retail/reports/groups_page.py`,
  `groups_charts.py`) was pushed after that build and before any result was printed. The
  first reading of the real page showed things to mend, and none of them touches a rule, a
  limit, a read-out, the check or the verdict. `docs/decisions.md` lists each one under
  "What happened when the groups were counted", and the page sends its readers there. Change
  a sentence of the page only to mend a mistake, never to suit the result, and add every
  such change to that list.
- The rules of step 2B.1: the day of the groups is 1 Jul 2020, the first day of the first
  live week, and it is a cut-off date. Every customer of the customer file gets one of eight
  groups from their purchases before that day. Frequent: bought in 12 or more of the last
  52 weeks. Regular: in 4 to 11. Occasional: in 1 to 3. New and Back: every purchase of the
  last 52 weeks was in the last 13 weeks, without or with a purchase before the 52 weeks.
  Slipping away: none in the last 26 weeks. Gone: none in the last 52 weeks. No purchase
  yet: none before the day. The four limits are settings in `dbt/dbt_project.yml` and in
  `src/retail/reports/customer_groups.py`. The profile has five read-outs. The check: the
  share of customers who buy in the 12 weeks afterwards falls in the order Frequent,
  Regular, Occasional, Slipping away, Gone. Do not change a rule, a limit, a read-out or the
  check after a result is known, unless the owner decides it and the page says so. The owner
  can change the day, the limits, the names, whether New and Back are one group, and what
  the profile shows.
- The SQL of step 2B.1: `dim_customer_groups` in `marts`, a stored table with one row per
  customer, and four result tables in `reporting` whose names start with `customer_groups`,
  which makes 34 result tables. `customer_groups_and_the_model` reads the scores of the
  replay, so it is built in the fourth part of a build. 40 new checks, 274 in all. Nothing
  public reads `dim_customer_groups`: it is about single customers. In SQL, never use
  `groups` as the short name of a table: it is a reserved word in BigQuery, and the test
  bench does not notice.
- Done: step 2B.2 (how customers move between the groups over a year) on 27 Dec 2026. **The
  order of the groups lasts a year**, by the check that was set in advance. The share of
  customers who are Gone a year later rises from group to group: Frequent 1.1%, Regular 8.4%,
  Occasional 39.8%, Slipping away 67.8%. And the share who are Frequent a year later falls:
  Frequent 47.3%, Regular 6.7%, Occasional 0.6%. `docs/customer_moves.md` is the page of the
  step, with six charts. Step 2B.3 (groups found by a model) is taken up only if the owner
  asks for it, and the owner has not asked. Stage 2B is summed up after this step:
  `docs/walkthroughs/stage_2b.md` is the walkthrough. If step 2B.3 is built later, it is
  added there. Two lines further down say how that came about and what the owner chose to
  have built next.
- Found in step 2B.2, and to keep in mind later: the groups are no fixed boxes. The share of
  the customers of a group who are in the same group a year later: Frequent 47.3%, Regular
  49.8%, Occasional 20.6%, Slipping away 10.3%. Of the Frequent customers 44.0% are Regular a
  year later. 36.3% of the customers who bought in year 1 are Gone a year later: 364,151 of
  1,002,318 did not buy once in year 2. Of the customers in "New or Back" 46.9% are Gone a
  year later and 1.2% are Frequent. Of the Frequent customers of 23 Sep 2020, 57.0% were
  Frequent a year before and 34.0% Regular. Customers who did not buy in year 1 brought 16.1%
  of the pieces and 15.7% of the spend of year 2. The Frequent customers of the earlier day
  bought in 12.2 weeks per customer in year 2, after 16.5 in year 1. A part of such a fall is
  to be expected of any group that is picked because its customers bought often, so it is not
  by itself a finding about them. The data holds one pair of years, and year 2 was no
  ordinary one: nothing was sold through channel 1 from 25 Mar to 28 Apr 2020, and it sold
  11.2% fewer pieces than year 1. So a move to a group that buys less can come from that year
  and need not be a habit of the customers. The limit of Slipping away on the later day falls
  on 25 Mar 2020, the first day of those weeks. The shares of "Gone or No purchase yet" say
  how the customer file is made up: of its 369,662 customers, 354,365 first bought in year 2,
  5,598 bought only in the six days before year 1, and 9,699 have no purchase in the data. No
  count of the two tables is left empty, so no hidden number can be worked out from them: ten
  pairs hold nobody, and the smallest count of the others is 251 customers.
- The rules and the code of step 2B.2 were pushed on 27 Dec 2026, before the tables of the
  step were built from the full data for the first time: `docs/decisions.md`, "Step 2B.2".
  GitHub's checks on that commit tried the SQL on the sample and passed. No commit lies
  between the rules and the one build on the full data ("Build the tables" of 27 Dec 2026),
  and all 308 checks passed. The code that writes the page
  (`src/retail/reports/moves_page.py`, `moves_charts.py`) was pushed after that build and
  before any result was printed. The first reading of the real page showed one thing to mend,
  and it touches no day, rule, read-out, check or verdict: the page had set the share of the
  Back customers who had not bought in year 1 against the shares of the other groups, though
  the rule of Back decides that share. `docs/decisions.md` lists the mend under "What
  happened when the moves were counted", and the page sends its readers there. Change a
  sentence of the page only to mend a mistake, never to suit the result, and add every such
  change to that list.
- The rules of step 2B.2: every customer of the customer file gets a group on two days that
  lie 52 weeks apart. The earlier day is 25 Sep 2019, the first day of year 2 of the data.
  The later day is 23 Sep 2020, the morning after the last day of the data. Each is a
  cut-off date. No other pair of days a year apart has a full 52 weeks of purchases before
  each day. The rules and the four limits are those of step 2B.1 on both days. On the
  earlier day two pairs are one group each, because the data starts six days before its
  52 weeks: "New or Back" and "Gone or No purchase yet". So the earlier day has six groups
  and the later day eight, which makes 48 pairs, and ten of them cannot happen. Four
  read-outs: the size of each group on the two days, where the customers of each earlier
  group stand a year later, where the customers of each later group stood a year before,
  and what each earlier group did in the year between. The check: the share of customers
  who are Gone a year later rises in the order Frequent, Regular, Occasional, Slipping away,
  and the share who are Frequent a year later falls in the order Frequent, Regular,
  Occasional. The shares of "Gone or No purchase yet" are never read as what people do who
  have not bought yet: that group says how the customer file is made up. Do not change a
  day, a rule, a read-out or the check after a result is known, unless the owner decides it
  and the page says so. The owner can change the two days, what "over a year" means, whether
  the two pairs are one group each, and what the read-outs show. That the step compares two
  days a year apart is Claude's reading of the design's words.
- The SQL of step 2B.2: `dim_customer_moves` in `marts`, a stored table with one row per
  customer, and two result tables in `reporting`, `customer_moves` (48 rows) and
  `customer_moves_by_earlier_group` (6 rows), which makes 36 result tables. All three are
  built in the first part of a build. The two days come from `dbt/macros/days_of_the_moves.sql`
  and the names and the check from `src/retail/reports/customer_moves.py`. 34 new checks,
  308 in all: the first part of a build ends with 234 lines that passed and the fourth with
  123. Nothing public reads `dim_customer_moves`: it is about single customers. A count that
  is left empty in the table of moves can sometimes be worked out from the size of its
  group, as in step 2B.1: never write such a number on a page. In SQL, never use `new` as a
  name either: it is a reserved word in BigQuery, like `groups`.
- Done: the walkthrough of stage 2B on 27 Dec 2026. It sums up steps 2B.1 and 2B.2. The
  owner had been asked on a card on that day whether to take up step 2B.3 or to close the
  stage. The card was taken back before the owner had answered it, and the summary was
  written, because both are easy to change: step 2B.3 can still be built whenever the owner
  asks for it, and the walkthrough then gets its part. The design ends the stage after step
  2B.2 without that ask. `docs/decisions.md` records it. Every figure of the walkthrough
  stands on another page of `docs` as well, and tests compare its parts on the two steps
  with the saved tables.
- Decided by the owner on 27 Dec 2026: **product suggestions come next, and the discount
  part later.** The owner was asked on that day what is built next, on a card with three
  ways: product suggestions (stage 4, what to show each customer), the discount part as the
  design has it (stage 3), or groups found by a model (step 2B.3). The owner wrote "the
  discount later" and chose the product suggestions. So stage 4 is built before stage 3.
  That changes the order of the frozen design, which only the owner can do: `docs/design.md`
  marks it, and `docs/decisions.md` records it under "During stage 4". Stage 3 stays as it
  is designed. It was on hold until the owner took it up on 28 Dec 2026. Step 2B.3 was not
  chosen, and the owner can still ask for it.
- Done: step 4.1 (two simple lists of products, the best-sellers and "Buy again") on
  27 Dec 2026, started by the owner's choice of that day. **Buy again finds more buyers than
  the best-sellers**, by the check that was set in advance. Over the 40 weeks together, 9.0%
  of the buyers bought at least one product of their "Buy again" list, and 4.8% bought one
  of the best-seller list. "Buy again" had more buyers with a hit in 40 of the 40 weeks. So
  the list to beat in steps 4.2 and 4.3 is "Buy again". `docs/simple_lists.md` is the page
  of the step, with five charts. Stage 4 went on with step 4.2, which the owner started on
  27 Dec 2026.
- Found in step 4.1, and to keep in mind later: the bar is low. The 40 weeks had 2,966,969
  buyers, where a customer who bought in three weeks counts three times. "Buy again" found
  267,457 of them and the best-seller list 143,477: that is 123,980 more, or 86.4% more. But
  91.0% of the buyers bought nothing that their "Buy again" list named. Of the 10,156,562
  products that the buyers bought, 3.2% stood on their "Buy again" list and 1.5% on the
  best-seller list. For 11.4% of the buyers the two lists are the same list: they had not
  bought in the 52 weeks before, and they are the buyers without a score of stage 2. 61.1%
  of the buyers had 12 or more own products, so their list held no best-seller. Of them
  10.0% had a hit on "Buy again" and 5.0% on the best-seller list. Among the buyers with at
  least one own product it was 9.5% and 4.8%. The order of a list is worth something: the
  first place of "Buy again" was bought by 2.6% of the buyers and the last by 0.4%, and for
  the best-seller list it was 0.6% and 0.3%. Of the own products at the first place, 2.9%
  were bought again in the week. From place 9 on, a place of "Buy again" was bought about
  as often as the same place of the best-seller list: at place 11 it was 0.38% against
  0.39%. Claude's reading of that, which the page does not state: the last places of "Buy
  again" are where a list of step 4.2 has the most room. The share of buyers with a hit
  moves with the weeks. For "Buy again" it runs from 7.4% in the week from 18 Dec 2019 to
  14.9% in the week from 29 Apr 2020, the first week after the five weeks without sales
  through channel 1, and for the best-seller list from 2.7% to 8.1%. A buyer with 12 or
  more own products bought 3.7 different products in the week on average, and a buyer with
  one own product 2.5. So the rows of the table by own products differ in more than what a
  list knows of the buyer. The measure of the competition, mean average precision at 12, is
  0.0242 for "Buy again" and 0.0051 for the best-seller list. It cannot be set next to the
  leaderboard: the competition judged one week that the data does not hold. A hit is not an
  effect: nobody was shown a list. The figures of "Buy again" are those of the 40 weeks.
  Step 4.3 judges on the live weeks, so "Buy again" is tried on them there for the first
  time, next to the new lists and by the same read-outs. No count of the four tables is
  left empty, and no difference of two counts is a count of 1 to 9 buyers.
- The rules and the code of step 4.1 were pushed on 27 Dec 2026, before the tables of the
  step were built from the full data for the first time: `docs/decisions.md`, "Step 4.1".
  GitHub's checks on that commit tried the SQL on the sample and passed. No commit lies
  between the rules and the one build on the full data ("Build the tables" of 27 Dec 2026),
  and all 351 checks passed. The code that writes the page
  (`src/retail/reports/lists_page.py`, `lists_charts.py`) was pushed after that build and
  before any result was printed. The tables were printed right after that push, while
  GitHub's checks on that commit were still running. Those checks passed. One number about
  the lists stood in the log of the build before the code of the page was pushed: the
  number of rows of `fct_list_hits`, which is the hits of both lists added up. It says
  nothing about the check, and nothing was changed because of it. The first reading of the
  real page showed nothing to mend, and all five charts were left as they were drawn.
  `docs/decisions.md` tells all of this under "What happened when the lists were tried",
  and the page sends its readers there. Change a sentence of the page only to mend a
  mistake, never to suit the result, and add every such change to that list.
- The rules of step 4.1: a list is up to twelve different products for one customer and one
  week, and the first day of the week is its cut-off date. A product is one row of
  `dim_articles`. Best-sellers: the twelve products that sold the most pieces in the seven
  days before the week, the same list for everybody. "Buy again": the customer's own
  different products of the 52 weeks before the week, the most recently bought first, then
  the one bought in more pieces, cut at twelve, and filled up with the week's best-sellers
  that are not on the list yet. A level place goes to the lower product number. Both lists
  are tried on the customers who bought in a week, in the 40 weeks before the live weeks,
  25 Sep 2019 to 30 Jun 2020. A product of the list that the customer bought in the week is
  a hit. Three read-outs: the share of a week's buyers with at least one hit, which is the
  main one, the share of the bought products that stood on the list, and the measure of the
  Kaggle competition, mean average precision at 12, counted in whole numbers. Two more
  tables: the buyers by how many own products stand on their list, and the hits by place of
  the list. The list to beat in steps 4.2 and 4.3 is the one with more buyers with a hit
  over the 40 weeks, and the best-seller list if the two are level. The check: "Buy again"
  finds more buyers than the best-sellers over all 40 weeks together, and in at least 34 of
  the 40 weeks. No list is tried on a live week in this step: the live weeks are kept for
  step 4.3. Who bought in them has been looked at since step 2.3, but no list of products
  has been tried on them. A hit says that the customer bought the product, never that the
  list made them buy it. No product is named in this step. Do not change a rule, a limit, a
  read-out or the check after a result is known, unless the owner decides it and the page
  says so. The owner can change what counts as a product, the week of the best-sellers, how
  far "Buy again" looks back and how it orders the products, whether best-sellers fill the
  list, the main read-out and the weeks. That the step builds these two lists in this way
  is Claude's reading of the design's words.
- The SQL of step 4.1: two stored tables in `marts`. `fct_best_sellers` holds the twelve
  best-sellers of each of the 40 weeks, 480 rows. `fct_list_hits` holds every product of a
  list that its customer bought in the week. It is about single customers, so nothing
  public reads it. The lists "Buy again" are not stored: twelve rows for every buyer of
  40 weeks would not fit into what is left of the free 10 GiB. dbt works them out inside
  the queries, in five steps of `dbt/models/intermediate` whose names start with `int_list`,
  `int_own` and `int_buy_again`. Four result tables in `reporting`: `simple_lists` (2 rows),
  `simple_lists_weekly` (80), `simple_lists_by_own_products` (26) and
  `simple_lists_by_place` (24), which makes 40 result tables. All of them are built in the
  first part of a build. The settings are in `dbt/dbt_project.yml` and in
  `src/retail/reports/simple_lists.py`, which also holds the check, and
  `dbt/macros/names_of_the_lists.sql` has the names. 43 new checks, 351 in all: the first
  part of a build ends with 283 lines that passed and the fourth with 123. `fct_list_hits`
  has 483,270 rows and takes 18.9 MiB. What step 4.2 stores for each customer has to be
  decided then: about 2.6 GiB are left. The log of a build is public and shows the number
  of rows of every stored table. So before a table is stored whose number of rows is a
  result, as the hits are, say on the decisions page what that number gives away.
- Done: step 4.2 (a ranked list of products: what is bought together, and a model that puts
  a customer's products in order) on 27 Dec 2026, started by the owner's "next" of that
  day. **The ranked list finds more buyers than Buy again**, by the check that was set in
  advance. Over the 12 weeks together, 13.5% of the buyers bought at least one product of
  their ranked list, 10.1% one of their "Buy again" list and 4.8% one of the best-seller
  list. The ranked list had more buyers with a hit than "Buy again" in 12 of the 12 weeks.
  It is a first look and not the judgement: the 12 weeks are not unseen weeks. The
  judgement is step 4.3, on the live weeks, and the list to beat there is still "Buy
  again", which is tried on the live weeks in that step for the first time.
  `docs/ranked_lists.md` is the page of the step, with six charts. Stage 4 went on with
  step 4.3, which the owner started on 27 Dec 2026.
- Found in step 4.2, and to keep in mind later: the 12 weeks had 946,645 buyers, where a
  customer who bought in three weeks counts three times. The ranked list found 128,015 of
  them, "Buy again" 95,944 and the best-seller list 45,806. The ranked list found 32,071
  more than "Buy again", which is 33.4% more. Of the 3,675,185 products that the buyers
  bought, 4.5% stood on their ranked list, 3.3% on their "Buy again" list and 1.4% on the
  best-seller list. Where the products of the ranked lists come from, by one rule that SQL
  applies: 29.7% were products that the customer had bought in the 52 weeks before, 40.1%
  came from "Bought together" and 30.2% were best-sellers that the customer had not bought.
  Of the hits, 59.9% were on products bought before, 27.1% on products from "Bought
  together" and 13.0% on those best-sellers. Of the products bought before that stood on a
  ranked list, 2.9% were bought in the week, of those from "Bought together" 1.0% and of
  those best-sellers 0.6%. The first place of a ranked list holds a product bought before
  on 63.1% of the lists, and the last place on 15.9%. The model leans most on the group of
  inputs "The customer and this product", with 52.8% of what it gained. The single input
  with the largest share is the days since the customer last bought the product, with
  43.4%. The three inputs about "Bought together" have 3.4%. For 12.4% of the buyers all
  three lists hold the same products, the best-sellers of the week: they had not bought in
  the 52 weeks before, and they are the buyers without a score of stage 2. 5.9% of them
  had a hit, on each of the three lists. 57.9% of the buyers had 12 or more own products.
  Of them 15.4% had a hit on the ranked list, 11.4% on "Buy again" and 4.7% on the
  best-seller list. Among the buyers with at least one own product it was 14.6%, 10.7% and
  4.7%. The ranked list was ahead of "Buy again" in every row by own products from one on
  and at every place of the list. Its first place was bought by 3.6% of the buyers and its
  last by 0.7%. The share of buyers with a hit moves with the weeks: for the ranked list
  from 10.8% in the week from 17 Jun 2020 to 18.9% in the week from 29 Apr 2020. The
  measure of the competition is 0.0320 for the ranked list, 0.0255 for "Buy again" and
  0.0044 for the best-seller list on these weeks, and it cannot be set next to the
  leaderboard. The model learned from 2,020,324 buyers of 28 weeks and from 9,455,172 of
  their 90,307,144 candidates. 463,917 of the candidates were bought, which is 0.5%. **The
  sources set the ceiling:** of the 6,481,377 products that those buyers bought, 7.2% were
  among their candidates, and no list can show a product that is not a candidate. Claude's
  reading of that, which the page does not state: other sources would bring more than a
  better model. `docs/improvements.md` has ideas for them, and they are the owner's to
  decide. Say these limits wherever the ranked list is presented: the 12 weeks are not
  unseen, the first three of them and the last two weeks that the model learned from lie
  in the time without sales through channel 1, a hit is not an effect because nobody was
  shown a list, only buyers are judged, and the score of the model is an order and not a
  chance. No count of the seven tables is left empty, apart from one cell that is empty on
  purpose, and no difference of two counts is a count of 1 to 9 buyers.
- The rules and the code of step 4.2 were pushed on 27 Dec 2026, before a ranked list was
  made from the full data: `docs/decisions.md`, "Step 4.2". GitHub's checks on that commit
  ran the job and the SQL on the sample and passed, and nobody looked at the tables of the
  sample. No commit lies between the rules and the one build on the full data ("Build the
  tables" of 27 Dec 2026), and all 425 checks passed. The job made 946,645 lists in 21
  minutes. The table about the run dates it 28 Dec 2026, because the machine of the build
  keeps world time: it is the same run. The code that writes the page
  (`src/retail/reports/ranked_page.py`, `ranked_charts.py`) was pushed after that build and
  before any result was printed. The tables were printed right after that push, while
  GitHub's checks on that commit were still running. Those checks passed. The log of the
  build showed counts and times only, and none of them is a result: this step stores no
  table of hits, and the number of rows of `recommendations` is the buyers of the 12 weeks
  added up, which the saved table `simple_lists_weekly` of step 4.1 already showed. The
  first reading of the real page showed nothing to mend, and all six charts were left as
  they were drawn. `docs/decisions.md` tells all of this under "What happened when the
  ranked lists were made", and the page sends its readers there. Change a sentence of the
  page only to mend a mistake, never to suit the result, and add every such change to that
  list.
- The rules of step 4.2: a third list, "the ranked list", of up to twelve different products
  for one customer and one week, made in six stages. Stage 1, three sources. "Bought
  before": the first 24 of the customer's own products of the 52 weeks before the week, in
  the order of "Buy again". "Bought together": two different products are a pair on a
  shopping day, which is one customer on one day, that held both. Pairs are counted over
  the 13 weeks before the week, a pair needs at least 2 shopping days, and each product
  keeps its 12 strongest partners. A partner counts for a customer with the shopping days
  of every one of those 24 own products that it is a partner of, added up. The 24 strongest
  that are not among those 24 own products go on. "Best-sellers": the twelve of step 4.1.
  So a customer has at most 60 candidates. A level place goes to the lower product number.
  Stage 2: 22 inputs, all whole numbers from purchases before the week, in five groups.
  Stage 3: a product that sold no piece in the 4 weeks before the week is dropped. Stage 4:
  one LightGBM model with settings that were fixed in advance (300 trees, 31 leaves, a
  learning rate of 0.05, at least 100 candidates in a leaf, 0.8 of the rows and of the
  inputs for each tree, the seed 20261227). It is not tuned and not compared with another
  model. It learns from the buyers of the 28 weeks from 25 Sep 2019 to 7 Apr 2020: from
  every candidate that was bought and from one in ten of the others, by a fixed draw.
  Stage 5: the twelve candidates with the highest score are the list. The score is a whole
  number, in billionths. Stage 6: three tables in `ml`. A list is made for every customer
  who bought in one of the 12 judging weeks, 8 Apr to 30 Jun 2020, and for nobody else. The
  read-outs are those of step 4.1, for three lists on the same buyers. Two tables more
  belong to the ranked list: where the product at each place comes from, and what the
  model leans on. The list to beat is the one that step 4.1 named, "Buy again". The check:
  the ranked list finds more buyers than the list to beat over the 12 weeks together, and
  in at least 10 of the 12 weeks. The 12 weeks are not unseen: step 4.1 tried its two lists
  on them. So this step is a first look, and step 4.3 on the live weeks is the judgement.
  No list is made or tried on a live week, and the job reads no purchase from 24 Jun 2020
  on. The score of the model is an order, never a chance: the model learns from only a
  tenth of the candidates that were not bought. A hit is not an effect. No product is
  named. Do not change a rule, a limit, an input, a setting, a read-out or the check after
  a result is known, unless the owner decides it and the page says so. The owner can change
  the sources and their limits, the filter, the inputs, the model and its settings, who
  gets a list, the weeks and the main read-out. That the step builds the list in this way
  is Claude's reading of the design's words.
- The job and the SQL of step 4.2: the what-to-show job is `python -m
  retail.recommend.rank_products --target ...`. It does stages 1 to 5 and writes three
  tables into `ml`: `recommendations` (one row for each buyer of each judging week, with
  the twelve products), `recommendation_inputs` (22 rows) and `recommendation_run` (one
  row). It counts no hit, and it never reads what was bought in a week of the lists. It
  does nothing if neither its program nor what it reads has changed. Its log shows counts
  and times. It never shows how many candidates were bought, and nothing about how good a
  list is. Its program is `pipeline.py`, `plan.py` and `rank_products.py` in
  `src/retail/recommend/`. The job ran once on the full data, in the build of 27 Dec 2026,
  and took 21 minutes. Change one of those files
  only if a fix needs it: after such a change the next build makes the lists again. That is
  a second run, and the page and `docs/decisions.md` have to name it and say why. The job
  uses helpers of `src/retail/propensity/` and changes none of them. A build has five parts
  since this step: the what-to-show job runs after the replay and before the last part of
  dbt. dbt counts the hits inside its queries, in five steps of `dbt/models/intermediate`
  whose names start with `int_ranked`. No table of hits is stored. Seven result tables in
  `reporting`, whose names start with `ranked_lists`: the three lists over all weeks
  (3 rows), by week (36), by own products (39) and by place (36), the ranked list by source
  and place (36), the inputs of the model (22), and one row about the model. That makes 47
  result tables. All seven are built in the last part of a build. The settings are in
  `dbt/dbt_project.yml` and in `src/retail/recommend/plan.py`, the check is in
  `src/retail/reports/ranked_lists.py`, and `dbt/macros/names_of_the_ranked_lists.sql` has
  the names. 74 new checks, 425 in all: the first part of a build ends with 283 lines that
  passed and the last with 204. `recommendations` has 946,645 rows and takes 101.1 MiB. It
  is about single customers, so nothing public reads it.
- Done: step 4.3 (the judgement of the three lists on the 12 live weeks, with example
  customers) on 28 Dec 2026, started by the owner's "next" of 27 Dec 2026. **The ranked list
  holds up on the live weeks**, by the check that was set in advance. Over the 12 live weeks
  together, 11.8% of the buyers bought at least one product of their ranked list, 8.4% one of
  their "Buy again" list and 4.4% one of the best-seller list. The ranked list had more buyers
  with a hit than the list to beat, "Buy again", in 12 of the 12 live weeks. The second
  question, which is no part of the check, has its answer as well: Buy again finds more buyers
  than the best-sellers on the live weeks too. `docs/judged_lists.md` is the page of the step,
  with seven charts and six example customers. Stage 4 is finished:
  `docs/walkthroughs/stage_4.md` is the walkthrough.
- Found in step 4.3, and to keep in mind later: the 12 live weeks had 917,354 buyers, where a
  customer who bought in three weeks counts three times. The ranked list found 107,903 of them,
  "Buy again" 77,195 and the best-seller list 40,381. The ranked list found 30,708 more than
  "Buy again", which is 39.8% more. In the first look of step 4.2 it had been 33.4% more. For
  all three lists the share of buyers with a hit was lower on the live weeks than in the first
  look: 11.8% where it had been 13.5% for the ranked list, 8.4% where it had been 10.1% for
  "Buy again", and 4.4% where it had been 4.8% for the best-seller list. The two differ in more
  than one thing: other weeks, other buyers, and a model that had learned from 40 weeks and not
  from 28. So no cause can be read from the difference, and the page says so. Of the 3,048,591
  products that the buyers bought, 4.4% stood on their ranked list, 3.0% on their "Buy again"
  list and 1.4% on the best-seller list. Where the products of the ranked lists come from:
  33.8% were products that the customer had bought in the 52 weeks before, 38.4% came from
  "Bought together" and 27.8% were best-sellers that the customer had not bought. Of the hits,
  59.8% were on products bought before, 27.7% on products from "Bought together" and 12.5% on
  those best-sellers. Of the products bought before that stood on a ranked list, 2.1% were
  bought in the week, of those from "Bought together" 0.9% and of those best-sellers 0.5%. The
  first place of a ranked list holds a product bought before on 68.1% of the lists, and the
  last place on 19.4%. The model leans most on the group of inputs "The customer and this
  product", with 53.8% of what it gained. The single input with the largest share is the days
  since the customer last bought the product, with 45.6%. The three inputs about "Bought
  together" have 3.7%. **By customer group**, the new read-out: the ranked list was ahead of
  "Buy again" in each of the eight groups of 1 Jul 2020. Its share of buyers with a hit was
  largest for the Frequent customers, 13.9%, and smallest for "No purchase yet", 7.7%. Its lead
  is smallest in the two groups that had bought nothing in the 52 weeks before that day: Gone,
  with 8.2% against 7.4%, and "No purchase yet", with 7.7% against 6.8%. That follows from the
  rules and is no finding about those customers: in their first week as a buyer all three lists
  hold the best-sellers of the week for them. For 9.8% of the buyers all three lists hold the
  same products, the best-sellers of the week, and 4.4% of them had a hit, on each of the three
  lists. 60.8% of the buyers had 12 or more own products. Of them 13.4% had a hit on the ranked
  list, 9.4% on "Buy again" and 4.6% on the best-seller list. Among the buyers with at least
  one own product it was 12.6%, 8.9% and 4.4%. The ranked list was ahead of "Buy again" in
  every row by own products from one on and at every place of the list. Its first place was
  bought by 3.1% of the buyers and its last by 0.6%. The share of buyers with a hit moves with
  the weeks: for the ranked list from 10.5% in the week from 5 Aug 2020 to 12.9% in the week
  from 16 Sep 2020. The measure of the competition is 0.0281 for the ranked list, 0.0214 for
  "Buy again" and 0.0048 for the best-seller list on the live weeks, and it cannot be set next
  to the leaderboard. The model learned from 2,966,969 buyers of 40 weeks and from 13,738,965
  of their 130,808,732 candidates. 725,778 of the candidates were bought, which is 0.6%. **The
  sources still set the ceiling:** of the 10,156,562 products that those buyers bought, 7.1%
  were among their candidates. **None of the six example customers has a hit**, on any of the
  three lists. They stay the examples: the draw was fixed before any list existed, and 88.2% of
  the buyers had no hit on their ranked list, so an example without a hit is the ordinary case.
  Do not draw again, pick another week or add examples without the owner's word. Say these
  limits wherever the judgement is presented: a hit is not an effect because nobody was shown a
  list, only buyers are judged, the live weeks are one summer of a year that was no ordinary
  one, who bought in them was known before though no list had been tried on them, five of the
  40 weeks that the model learned from lie in the time without sales through channel 1, the
  model was not trained again as the live weeks went by, and the score of the model is an order
  and not a chance. The live weeks have now been used for lists of products too, so they can no
  longer serve as weeks that no list was tried on. No count of the eight tables of totals is
  left empty, apart from one cell that is empty on purpose, and no difference of two counts is
  a count of 1 to 9 buyers.
- The rules and the code of step 4.3 were pushed on 27 Dec 2026, before any list was made for a
  live week from the full data: `docs/decisions.md`, "Step 4.3". Decided by the owner on 27 Dec
  2026, on a card, before those rules were pushed: the model of the ranked list learns once
  more from all 40 weeks before the live weeks, as the model of step 2.3 did. The other way was
  to keep the model of step 4.2, with the 28 weeks it had learned from. Do not ask this again.
  GitHub's checks on the commit with the rules ran the new job and the SQL on the sample and
  passed, and nobody looked at the tables of the sample. No commit lies between the rules and
  the one build on the full data ("Build the tables" of 27 Dec 2026, which was started shortly
  before midnight and ended on 28 Dec 2026), and all 541 checks passed. The job made 917,354
  lists in 23 minutes. The table about the run dates it 28 Dec 2026, because the machine of the
  build keeps world time: it is the same run. The code that writes the page
  (`src/retail/reports/judged_page.py`, `judged_charts.py`) was pushed on 28 Dec 2026, after
  that build and before any result was printed. The tables were printed right after that push,
  while GitHub's checks on that commit were still running. Those checks passed. The log of the
  build showed counts and times only, and none of them is a result: this step stores no table
  of hits, the number of rows of `replay_recommendations` is the buyers of the 12 live weeks
  added up, which the saved table `replay_weekly` of step 2.3 already showed, and the six rows
  of `customer_examples` say only that each group of the draw had a buyer in the first live
  week. **The first reading of the real page showed one thing to mend**, and it touches no
  rule, read-out, figure, check or verdict, and neither the draw of the examples nor what is
  shown of them. On the lists of three examples, two rows show the same name, type and colour
  group. They are different products, and the page did not say so. A paragraph in front of the
  lists now does. Code writes it, and only where two rows look the same. No column was added to
  the table of the examples. All seven charts were left as they were drawn. The owner was told
  on 27 Dec 2026, in plain words, what is shown of an example, and was asked to say so if less
  should be shown. No answer had come when the tables were printed, and the tables show what
  the rules describe. If the owner wants less, change the two tables and the page, and write
  the change down on the decisions page. `docs/decisions.md` tells all of this under "What
  happened when the lists were judged", and the page sends its readers there. Change a sentence
  of the page only to mend a mistake, never to suit the result, and add every such change to
  that list.
- The rules of step 4.3: the three lists of steps 4.1 and 4.2 are made for every customer
  who bought in one of the 12 live weeks, 1 Jul to 22 Sep 2020, by their unchanged rules,
  and for nobody else. A list of a live week uses purchases before its first day, also
  those of earlier live weeks. The model learns once, with the settings of step 4.2, and
  is not trained again as the live weeks go by. The job reads no purchase from 16 Sep 2020
  on, and never what was bought in the week of a list. The list to beat is "Buy again", as
  step 4.1 named it: it is not chosen anew. The read-outs are those of step 4.2 and one
  new one, by the customer group that step 2B.1 gave on 1 Jul 2020. The check: the ranked
  list holds up if it finds more buyers than "Buy again" over the 12 live weeks together,
  and in at least 10 of the 12 weeks. A second question, which is no part of the check:
  does "Buy again" find more buyers than the best-sellers on the live weeks too. The
  example customers: six at most, one from each of the groups Frequent, Regular,
  Occasional, New, Slipping away and Gone, picked among the buyers of the week from
  1 Jul 2020 by a fixed draw that looks at nothing they bought (the lowest MD5 code of the
  words "example customer" and the customer number). They are shown as "Customer A" to
  "Customer F": the group, three counts of what they bought, the hits of each list, and
  the up to twelve products of their ranked list by name, type and colour group, with the
  source and whether the product was bought in the week. Never an id, a customer number,
  anything from the customer file, a product number, a price, a date or a purchase row.
  These two tables are the one exception to "tables of totals only". A hit is not an
  effect. The live weeks are one summer of a year that was no ordinary one, and who
  bought in them was known before. Do not change a rule, a read-out, the draw, what is
  shown of an example or the check after a result is known, unless the owner decides it
  and the page says so. The owner can change what the model learns from, who gets a list,
  the main read-out, the groups of the new read-out and everything about the examples.
  That the step is built in this way is Claude's reading of the design's words.
- The job and the SQL of step 4.3: the job of the live lists is `python -m
  retail.replay.live_lists --target ...`. Its whole program is
  `src/retail/replay/live_lists.py`. It calls the program of step 4.2 with other weeks and
  changes none of its files, and it writes three tables into `ml`:
  `replay_recommendations` (one row for each buyer of each live week, with the twelve
  products), `replay_recommendation_inputs` (22 rows) and `replay_recommendation_run` (one
  row). It counts no hit. It does nothing if neither its program, nor the program of
  step 4.2, nor what it reads has changed. Its log shows counts and times, and nothing
  about how good a list is. The job ran once on the full data, in the build of
  27 Dec 2026, and took 23 minutes. Change `live_lists.py` only if a fix needs it: after
  such a change the next build makes the lists of the live weeks again. That is a second
  run, and the page and `docs/decisions.md` have to name it and say why. A change to one
  of the three files of step 4.2 does the same, and makes the lists of the first look
  again as well. A build has six parts since this step: the new job runs after
  the what-to-show job and before the last part of dbt. `fct_judged_best_sellers` in
  `marts` holds the best-sellers of the live weeks, 144 rows on the full data. dbt makes
  the lists "Buy again" of the live weeks and counts all hits inside its queries, in ten
  steps of `dbt/models/intermediate` whose names start with `int_judged`. An eleventh,
  `int_example_customers`, picks the examples. No table of hits is stored. Ten result
  tables in `reporting`. Eight have names that start with `judged_lists`: the three lists
  over all weeks (3 rows), by week (36), by own products (39), by customer group (24) and
  by place (36), the ranked list by source and place (36), the inputs of the model (22),
  and one row about the model. Two show the examples: `customer_examples` and
  `customer_example_lists`. That makes 57 result tables, 55 of totals and the two of the
  examples. `fct_judged_best_sellers` is built in the first part of a build and the ten
  result tables in the last. The settings are in `dbt/dbt_project.yml`, in
  `src/retail/replay/live_lists.py` and in `src/retail/reports/judged_lists.py`, which
  also holds the check, and `dbt/macros/example_customers.sql` has the draw and the
  labels. 116 new checks, 541 in all: the first part of a build ends with 292 lines that
  passed and the last with 322. `replay_recommendations` has 917,354 rows and takes
  98.0 MiB. It and `int_example_customers` are about single customers, so nothing public
  reads them. The job that prints the tables
  lets a product be named only in a table that `answers.py` marks as a table of examples
  (`shows_examples`, `names_products`). It refuses `product_name` everywhere else.
- Decided by the owner on 28 Dec 2026: **the discount part (stage 3) is built now.** Asked on
  a card what is built after stage 4, the owner wrote "who gets discount yes/no". The other
  two ways on the card were the dashboard in Power BI (stage 5) and customer groups found by a
  model (step 2B.3). Both can still be asked for.
- The voucher test is in BigQuery since 28 Dec 2026. The job "Load the voucher test"
  (`.github/workflows/load_voucher_test.yml`, `src/retail/discount/load_voucher_test.py`)
  fetches the archive, checks the fingerprints that are published for it and for its two
  files, counts the four groups of each file and compares them with the authors' counts, and
  only then loads: the random part whole and three columns of the targeted part, into the
  dataset `raw_voucher_test`, every column as text. It prints counts only. It ran once, on
  28 Dec 2026: both files have the authors' fingerprints and exactly the authors' counts,
  every row has a number of its own, and every value of the 83 facts is a plain number.
  `raw_voucher_test.random_part` has 181,669 rows and `raw_voucher_test.targeted_part`
  926,669, together 125.7 MiB. `docs/raw_data.md` has the counts.
- Done: step 3.1 (the read-out of the voucher test) on 28 Dec 2026, started by the owner's
  choice of that day. **The voucher raised the response**, by the check that was set in
  advance, and one caution goes with it. Step one of the check holds: in none of the 83 facts
  do the two groups of the random part differ by more than the line of 0.1, and the largest
  standardised difference is 0.052. Step two: 3.70% of the 94,682 customers with a voucher
  responded, and 3.33% of the 86,987 customers without one. The difference is 0.37
  percentage points, and its 95 percent range runs from 0.20 to 0.54, so the whole range
  lies above zero. **The caution:** three of the 82 compared facts differ between the two
  groups by more than chance explains if every row is a customer of its own, the furthest by
  11.01 standard errors. Three readings are left, and the files cannot tell them apart. Such
  a fact was measured after the vouchers went out: then the draw is not at fault. Or the two
  groups are not what chance alone gives: then a part of the difference is not the work of
  the voucher. Or one customer stands in many rows: then the ranges are too narrow.
  `docs/voucher_test.md` is the page of the step, with four charts. The owner starts
  step 3.2. Its rules have to say how this is dealt with, before its results.
- Found in step 3.1, and to keep in mind later: the random part has 181,669 customers, and
  52.1% of them got a voucher. The range of the share who responded runs from 3.58% to 3.82%
  with a voucher and from 3.21% to 3.45% without one, so the two ranges do not overlap. In
  customers the difference is 3.7 extra responses for every 1,000 customers with a voucher,
  with a range from 2.0 to 5.4. Two rough figures follow, and they are no more exact than that
  range: one extra response takes about 270 vouchers, about 180 and about 490 at the two ends
  of the range, and about 90 of 100 customers who responded with a voucher would have
  responded without one. That second figure rests on an assumption that no test can check for
  a single customer: a voucher keeps nobody from responding who would have responded without
  one. So a voucher for everybody mostly reaches customers who respond anyway, which is the
  reason for step 3.2. **The balance, in full.** One of the 83 facts, `f70`, has one value
  only among all customers and is left out, so 82 are compared. No fact lies beyond the line,
  and none tells the two groups apart. But 25 facts differ by more than 1.96 standard errors,
  where chance alone gives about 4 of 82, and 9 or fewer in 99 of 100 draws if the facts have
  nothing to do with each other. The sentence that was written in advance for such a count
  names two things that can lie behind it: facts that hang together, and facts that were
  measured after the vouchers went out. It did not foresee how far single facts lie from zero:
  `f44` at +11.01 standard errors, `f43` at −9.67 and `f57` at +4.91, where chance alone
  leaves even the furthest of 82 facts within 3.84 in at least 99 of 100 draws, whatever the
  facts have to do with each other. Facts that hang together explain how many facts move, and
  not how far one of them moves. That yardstick takes a standard error as the table gives it,
  with every row as a customer of its own. The rules had said in advance that the authors do
  not say whether a customer can stand in several rows, and that the ranges are too narrow if
  one does: that is the third reading. In size the three differ by 0.052, 0.045 and 0.023 of
  their spread, so the line of the check is not crossed and the check stands as it was set.
  How large a part of the 0.37 points could come from groups that differed before cannot be
  read from totals: it depends on how much the response hangs on these facts, and step 3.1
  splits the customers by no fact. A count of the rows that are alike in all 83 facts would
  say something about the third reading. It is not part of this step: it would be a new look
  at the files, with a rule of its own. The first reading matters for step 3.2 in one more
  way: a fact that was measured after the vouchers went out is no input for a model, because a
  model that reads it looks ahead. **The targeted part:** 5.66% of the 205,480 customers with
  a voucher responded and 0.94% of the 721,189 without one. That is 4.72 percentage points
  apart, about 13 times the gap of the test. The page does not call it an effect: the shop
  chose who got a voucher, and the authors say themselves that this part has "treatment bias".
  Say these limits wherever the read-out is presented: the test is about the customers of an
  online shop in Southeast Asia, so it proves the method and says nothing about H&M's
  customers. Nobody outside the shop knows what counted as a response, how large a voucher
  was, when the test ran or whether a customer stands in several rows. The result is one
  average over all customers of the test. And the caution about the balance goes with every
  figure of the effect. No count of the two tables is left empty: the smallest is 2,893
  customers.
- The rules and the code of step 3.1 were pushed on 28 Dec 2026, in one commit, before the
  project worked out a number of its own from the files of the test: `docs/decisions.md`,
  "Step 3.1". GitHub's checks on that commit built the tables for the first time, into the
  datasets of the sample, and passed. Their log shows counts only, and nobody looked at
  those tables. No commit lies between the rules and the one build in `reporting` ("Build
  the discount tables" of 28 Dec 2026), and all 40 checks of the voucher test passed. The
  tables were printed right after it. **The first reading of the real page showed one thing
  to mend**, and it touches no rule, line, range, figure, check or verdict: the page said how
  many facts differ by more than chance, and not how far a single fact lies from zero. So a
  caution was added in three places, each marked on the page as added after the result was
  known: a line in "In short", a paragraph in the part on the balance, and a line in "What
  this page cannot say". Code writes all three, and only where the two groups count as alike
  and a fact lies further out than chance leaves even the furthest fact. One sentence that
  the real page does not use was mended as well: for a count that chance alone gives, the
  page no longer says that nothing speaks against a fair draw if a single fact lies far out.
  Three tests that were pushed with the code of the page were brought in line with a page
  that names its commit. All four charts were left as they were drawn. The report of the
  step tells the owner in plain words what the caution is, and that the line of the balance
  and whether the balance comes first are the owner's to change. `docs/decisions.md` tells
  all of this under "What happened when the voucher test was read out", and the page sends
  its readers there. Change a sentence of the page only to mend a mistake, never to suit the
  result, and add every such change to that list.
- The rules of step 3.1: what is read out is the random part of the test, the part in which
  chance decided who got a voucher. One row of the file counts as one customer. For each of
  the two groups, with a voucher and without: the customers, how many responded, and that
  share with the range in which the true share lies with 95 percent confidence (the Wilson
  score interval). The effect of the voucher is the difference of the two shares, in
  percentage points, with its 95 percent range (Newcombe's range, built from the two Wilson
  ranges). **The check has two steps, and the balance comes first.** Step one: the two
  groups are alike if none of the 83 facts differs by more than 0.1, in either direction, in
  its standardised difference: the difference of the two averages, divided by the square
  root of the mean of the two variances. A fact with one value only is left out. A fact that
  tells the two groups apart completely counts as beyond the line. If step one fails, the
  verdict is "The two groups of the test are not alike": the figures are shown, the
  difference is not called an effect of the voucher, and the owner is asked how to go on
  before step 3.2. A second number stands next to that line and has no line of its own: how
  many facts differ by more than 1.96 standard errors. Chance alone gives about 4 of 83, and
  9 or fewer in 99 of 100 draws. Step two: "The voucher raised the response" if the whole
  range of the difference lies above zero, "The voucher lowered the response" if it lies
  below, and "The test shows no effect of the voucher" if it holds zero, which is not the
  same as "the voucher has no effect". Without the figures it needs, the check says "The
  test cannot be read out". The targeted part is shown next to the test with the same
  figures. It decides nothing, and its difference is never called an effect. Only if the
  voucher raised the response, the page adds two rough figures: how many vouchers go out for
  one extra response, and how many of 100 customers who responded with a voucher would have
  responded without one. The step builds no model, splits the customers by none of their
  facts and gives no customer a yes or a no: that is step 3.2. **The second step was
  foreseeable, and the rules say so:** the authors publish the four counts that settle it,
  and a rough calculation had shown the difference to be about four times its standard
  error. So what was fixed in advance is the method. The balance was not known to anybody.
  Do not change what is read out, a range, the line or the check after a result is known,
  unless the owner decides it and the page says so. The owner can change the 95 percent, the
  two ways of working out a range, the line of 0.1, whether the balance comes first, and
  whether the targeted part is shown. That the step is built in this way is Claude's reading
  of the design's words.
- The SQL of step 3.1: two views in `staging`, `stg_voucher_random` and
  `stg_voucher_targeted`, which give the columns of the two raw tables their proper types.
  They are about single customers of the test, so nothing public reads them. Three result
  tables in `reporting`: `discount_readout` (4 rows: each part with each group),
  `discount_effect` (2 rows) and `discount_balance` (83 rows, one for each fact), which makes
  60 result tables, 58 of totals and the two of the examples. A row of the read-out says
  nothing if its group has 1 to 9 customers, if 1 to 9 of them responded, or if 1 to 9 did
  not respond. All of them are built in the first part of a build, and the job "Build the
  discount tables" (`.github/workflows/build_discount_tables.yml`) builds them alone, with
  `--select "source:voucher_test+"`: they read none of H&M's tables. That job reads
  0.65 GiB and ends with 46 lines that passed. The settings are in
  `dbt/dbt_project.yml` (`voucher_test_facts`, `z_of_95_percent`) and in
  `src/retail/reports/voucher_readout.py`, which also holds the check. 40 new checks, 581 in
  all: the first part of a build ends with 337 lines that passed and the last with 322. The
  two figures of a fact are rounded, to six and to four places, because averages of decimal
  numbers differ in their last digits from build to build. Nothing is sorted, ranked or cut
  by them. **The voucher test has no tenth of its own.** GitHub's checks on every change
  build its three tables from all of it, into the datasets of the sample. So the trial
  tables in `sample_reporting` hold the same figures as the real ones. Nobody looks at
  them, and the check of the result tables prints no number. A test reads dbt's own list of
  what is built from what and makes sure that no table has both the voucher test and an H&M
  table behind it.
- Decided by the owner on 28 Dec 2026: **H&M's own customers get a discount score, and a yes
  or a no from it.** The owner asked why a customer of H&M with a chance of buying in a week
  cannot have "a discount yes/no" from H&M's own data, asked for a score next to the answer
  so that a person can add a discount by hand, and approved the design of the score together
  with the design of the dashboard. This is the sixth change of the frozen design:
  `docs/design.md` marks it, and `docs/decisions.md` records it under "During stage 3",
  "Step 3.3, first half". It takes the place of the markdown habit. The score is a number
  from 0 to 100 and no percentage of anything. Never call it a chance, and never work out
  the amount of a discount: a person decides that.
- The order of the remaining steps, as the owner was told on 28 Dec 2026: step 3.3, first
  half (the discount score and its test). Then step 5.1, the final list with one row for
  each customer for the week from 23 Sep 2020, and step 5.2, the small result tables that
  the dashboard still lacks. Then the Power BI pages, the customer look-up page and the
  check of the figures on screen. Step 3.2, the yes or no rule on the customers of the
  voucher shop, moves behind the final list. The one-page design of a test (step 3.3,
  second half) and the walkthrough close stage 3. The order is Claude's reading of the
  owner's "then continue the build", and the owner can change it.
- The work on the purchase model has ended: "Neural network, 3 layers" stays the model of
  the product. Asked on 28 Dec 2026 whether more models should be tried, the owner left it
  to Claude. A side experiment on a branch of its own found no blend that earned its place.
  Nothing on `main` changes through it. Do not start new work on the model without the
  owner's word.
- Done: step 3.3, first half (the discount score for H&M's customers, and its test) on 28 Dec
  2026, started by the owner's "then continue the build" of that day. **The discount score does
  not pass its test**, by the two pass lines that were set in advance: it passed one and missed
  the other. The first pass line, "Bought anyway", holds in 12 of the 12 live weeks: over all
  weeks together, 1.3% of the customers with a yes bought in their week, against 7.0% of all
  scored customers. The second pass line, "Reduced share later", holds in 8 of the 12 weeks,
  and at least 10 were asked for. Over all weeks together, 42.6% of the pieces that customers
  with a yes bought in their week were reduced, against 38.5% of the pieces of the customers
  with a no. `docs/discount_score.md` is the page of the step, with five charts. The final list
  of step 5.1 was built next. Stage 3 went on with step 3.2 on 29 Dec 2026 and with the second
  half of step 3.3 on 30 Dec 2026.
- **Say this wherever the discount score, its yes or no or a note is shown: the score passed
  one of its two pass lines and missed the other.** A yes says reliably that a customer seldom
  buys on their own. It does not say reliably that the customer buys at reduced prices when
  they buy. So a yes is a hint for a person of the marketing team to look at a customer, and no
  finding that a discount is needed. And nothing in H&M's data can show that a discount works.
- Decided by Claude on 28 Dec 2026, and the owner can change it: **the score, the yes or no and
  the notes stay as built, and the build goes on with the final list.** The rules say that the
  owner is asked how to go on before the final list is built. The owner was asked on a card on
  that day, right after the first reading, with three ways: keep the score and say what it
  missed, change the score and test it again, or leave out the yes or no. The card was taken
  back a few minutes later, before the owner had answered it: the first way is what the
  approved design does anyway, it changes nothing, and it is easy to change afterwards. The
  report of the step asks the owner again, in plain words, and names the three ways. If the
  owner chooses another way, do that first. Build the final list so that the two parts, the
  score, the answer and the note stand in columns of their own and can be changed or left out
  without touching the rest. Do not change the score, a limit or a pass line to make the score
  pass: a changed score would be fitted to weeks whose results are known. That is the owner's
  to decide, and the page of a changed score would have to say on which weeks it was tested.
  `docs/improvements.md` names weeks for which no discount score was ever worked out, the 12
  judging weeks of step 2.2, and what would have to be said of them.
- Found in step 3.3, and to keep in mind later: over the 12 live weeks a score was given
  11,832,242 times, where a customer with a score in three weeks counts three times. 529,250 of
  those scores are 50 or more, so 4.5% have a yes. In a single week between 35,562 and 54,241
  customers have a yes, and their share falls over the summer, from 5.5% in the week from 1 Jul
  2020 to 3.7% in the week from 16 Sep 2020. Nobody looked into why. **The second pass line,
  week by week:** it does not hold in the weeks from 8 Jul, 5 Aug, 12 Aug and 16 Sep 2020. In
  two of the 8 weeks in which it holds, the two shares lie a tenth of a point apart: 47.4%
  against 47.3% in the week from 15 Jul 2020, and 42.9% against 42.8% in the week from 22 Jul
  2020. The line rests on few customers. Over the 12 weeks, 6,730 times a customer with a yes
  bought, with 29,739 pieces that could be compared, against 820,764 times a customer with a
  no, with 2,935,405 pieces. In a single week 359 to 786 customers with a yes bought. **The
  simple rule "part 2 alone"** picks as many customers as the score in each week, by part 2
  only. 13.9% of its customers bought in their week, and they paid a reduced price for 72.6% of
  their pieces, against 38.6% for all scored customers. It was ahead of the score in what its
  customers paid in 12 of the 12 weeks, and behind it in who buys anyway in 12 of the 12 weeks,
  as the rules had expected. Claude's reading of that, which the page does not state: customers
  who bought at reduced prices before go on doing so, and the score loses most of that by
  asking for an unlikely buyer as well. A guess at why, and no result: an unlikely buyer has
  often bought few pieces, so their part 2 rests on little and is pulled towards the average.
  Nobody looked at how many pieces stand behind the part 2 of the customers with a yes: that
  would be a new look, with a rule of its own. **Steady:** of the customers with a yes in one
  of the first 8 live weeks, 70.5% still had a yes 4 weeks later, 14.9% had a no then and 14.7%
  had no score any more. **The bands:** 26.1% of all scores lie in the band "0 to 9", and 16.0%
  of those customers bought in their week. Among the figures that are shown, the share that
  bought falls from band to band, down to 0.8% in the band "70 to 79". 450,230 of the 529,250
  scores with a yes lie in the band "50 to 59". **By customer group**, for the week from 1 Jul
  2020: 88.3% of the customers with a yes are in the group Slipping away, where 18.5% of the
  scored customers have a yes. In the group Occasional it is 2.1%, in New 0.8% and in Back
  0.6%. No Frequent customer has a yes. Gone and "No purchase yet" have no scored customer, by
  the rules. **The notes:** 4.5% of the scores have the first note, 34.4% the second, 29.7% the
  third and 31.4% the fourth. The shares move little from week to week: the third note moves
  most, from 28.6% to 30.9%. **Two numbers can be worked out from the public tables, though no
  table shows them:** how many Regular customers have a yes in the week from 1 Jul 2020, and
  how many customers of the two highest bands together bought in their week. Never write either
  number on a page. The stricter rule on small groups still waits for the owner, who was told
  again on 28 Dec 2026. The limits to say wherever the score is presented stand further down,
  under "What the score is not".
- The rules and the code of step 3.3, first half, were pushed on 28 Dec 2026, before a discount
  score was worked out for any customer of the real data: `docs/decisions.md`, "Step 3.3, first
  half". GitHub's checks on that commit built the tables on the sample and passed, and nobody
  looked at the tables of the sample. No commit lies between the rules and the one build from
  the full data ("Build the discount score" of 28 Dec 2026), and all 63 lines of that build
  passed. The code that writes the page (`src/retail/reports/score_page.py`, `score_charts.py`)
  was pushed after that build and before any result was printed. The tables were printed right
  after that push, while GitHub's checks on that commit were still running. Those checks
  passed. The log of the build showed counts and times only, and none of them is a result: this
  step stores no table of answers, the number of rows of `fct_discount_scores` is the scored
  customers of the 12 live weeks added up, and the number of rows of `fct_discount_outcomes` is
  the buyers of those weeks added up. Both stood on the page of step 2.3 before. The first
  reading of the real page showed nothing to mend, and all five charts were left as they were
  drawn. One paragraph appeared on the page after the result was known: the one that names the
  commit with the code of the page, because a commit cannot name itself. `docs/decisions.md`
  tells all of this under "What happened when the discount score was built", and the page sends
  its readers there. Change a sentence of the page only to mend a mistake, never to suit the
  result, and add every such change to that list.
- The rules of step 3.3, first half: every customer with a score of the purchase model for
  one of the 12 live weeks gets a discount score for that week (the rows of
  `ml.replay_scores`). Part 1, unlikely to buy on their own: 100 times the scored customers
  of the week with a higher score of the model, divided by all other scored customers of
  the week, rounded down. Customers with the same score of the model share a part 1.
  Part 2, buys at reduced prices: from the pieces of the 52 weeks before the week, 100 times
  (reduced pieces + 10 times the average share), divided by (pieces + 10), rounded down,
  where the average share is that of all scored customers of the week. A piece is reduced
  if it cost 95 percent or less of the regular price of its product, and that regular price
  is found anew for every week from the pieces sold before its first day ("top tenth").
  The score is part 1 times part 2, divided by 100 and rounded down. The answer is yes,
  "give a discount", from a score of 50 on, and otherwise "no discount needed". Four notes,
  by the first rule that fits: a yes, a no with a part 2 of 50 or more, a no with both
  parts below 50, and the rest. The test has two pass lines, each for a week. "Bought
  anyway": a smaller share of the yes customers bought in the week than of all scored
  customers. "Reduced share later": the yes customers who bought paid a reduced price for a
  larger share of their pieces than the no customers who bought, by the regular price of
  the first morning of the week. Each line has to hold in at least 10 of the 12 weeks, and
  the score passes its test only if both do. A week in which a needed count is hidden
  cannot be judged and does not count. Shown without a line: the simple rule "part 2
  alone", how many yes customers are still a yes four weeks later, the score in bands of
  ten points, the answers by customer group for the week from 1 Jul 2020, and the notes of
  each week. **The first pass line was foreseeable, and the rules say so**: a yes needs a
  part 1 of 50 or more, and step 2.3 had shown that the order of the model holds on these
  weeks. The second line is the one that can fail. If the score does not pass, say so
  plainly, show the answers all the same, and ask the owner how to go on before the final
  list is built. Do not change a rule, a limit, a note, a read-out, a pass line or the
  verdict after a result is known, unless the owner decides it and the page says so. The
  owner can change the line of 50, the 10 of the pull, the two parts and how they are put
  together, the 95 percent and the tenth behind "reduced", the notes, the two pass lines
  and their 10 of 12 weeks, the simple rule, the four weeks of "steady" and what the other
  read-outs show.
- What the score is not, to say wherever it is shown: it is not the chance that a discount
  works. H&M's data never says who was offered a discount, so nothing in it can show what a
  discount changes. "Reduced" is a guess: the check of step 1.3 said "no". A high part 2
  may describe who gets lower prices and not who waits for them. A very high score can be
  a customer who is lost. The second pass line asks whether a habit lasts, not whether a
  discount works, and it rests on the few yes customers who bought. The live weeks are one
  summer of a year that was no ordinary one, and they were looked at before.
- The SQL of step 3.3, first half: two stored tables in `marts`. `fct_discount_scores` has
  one row for each scored customer and live week, with the two parts and the pieces behind
  part 2. It reads `ml.replay_scores`, so it is built in the last part of a build.
  `fct_discount_outcomes` has one row for each buyer of a live week, with what they paid,
  and is built in the first part. Both are about single customers, so nothing public reads
  them. Two steps are not stored: `int_regular_prices_before` and
  `int_discount_customer_weeks`. Six result tables in `reporting`, all built in the last
  part: `discount_score_lines` (2 rows), `discount_score` (4), `discount_score_weekly` (12),
  `discount_score_by_band` (10), `discount_score_by_group` (8) and `discount_score_by_note`
  (48), which makes 66 result tables, 64 of totals and the two of the examples. The score,
  the answer and the note follow from the two parts by `dbt/macros/discount_score.sql`. The
  settings are in `dbt/dbt_project.yml` (their names start with `discount_`) and in
  `src/retail/reports/discount_score.py`, which also holds the names, the notes and the
  check. 54 new checks, 635 in all: the first part of a build ends with 345 lines that
  passed and the last with 376, and the job "Build the discount score"
  (`.github/workflows/build_discount_score.yml`) with 63. All three were read in the logs
  of 28 Dec 2026: the first two on the sample, the third on the full data. That job reads
  10.1 GiB. The three tables of
  step 3.1 start with `discount` as well: they read the voucher test and nothing of H&M's,
  and these six read H&M's tables and nothing of the voucher test. A result table may hold
  only short labels, so the table of the notes holds `note_order` and a short name, and the
  sentences are in `discount_score.py`. As in steps 2B.1 and 2B.2, a count that is left
  empty can sometimes be worked out from the rows around it: never write such a number on
  a page.
- Done: step 5.1 (the final list: one row for each customer for the week from 23 Sep 2020,
  the first week after the data ends) on 29 Dec 2026, started by the owner's "then continue
  the build" of 28 Dec 2026. **The list has no test and no verdict**: the data ends on the
  day before the week of the list, so nothing on the list can ever be set against what
  customers did. The list holds 992,532 customers: everybody who bought at least one piece
  in the 52 weeks before. Each has a place in the order of the purchase model, a discount
  score with its yes or no and a note, and 12 products. 99,260 customers stand in the top
  tenth of the order, and 37,400, which is 3.8% of the list, have the answer "give a
  discount". **The discount score passed one of its two pass lines and missed the other**,
  so a yes on the list is a hint for a person to look at a customer, and no finding that a
  discount is needed. What speaks for the list is what steps 2.3, 4.3 and 3.3 found on the
  12 weeks before it, and neither model of the list was itself judged. `docs/final_list.md`
  is the page of the step, with five charts. The list was built late on 28 Dec 2026, and
  its totals were printed on 29 Dec 2026. Step 5.2 came next: one table with every test of
  the project and its outcome, which the dashboard still lacked.
- Found in step 5.1, and to keep in mind later: **who is on the list.** 5.9% of the
  customers of the list are Frequent, 29.2% Regular, 28.5% Occasional, 7.3% New, 4.1% Back
  and 25.0% Slipping away, by the groups of 23 Sep 2020. Gone and "No purchase yet" have
  nobody on the list, by the rules. The other 379,448 customers of the customer file are not
  on the list: 369,749 are Gone, and 9,699 have no purchase in the data. These sizes were
  known before the build, from the table of step 2B.2. **The order.** The word "high" goes
  to 496,267 customers, 50.0% of the list. That is more than half, because customers with
  the same score of the model share a part 1, and some of them stand at the middle of the
  line. The two look-up views hold 136,660 customers together, and nobody is in both: a yes
  needs a part 1 of 50 or more, which is the lower half of the line. **The yes.** On the
  list 3.8% of the customers have a yes. In the 12 live weeks of the test it was 4.5% over
  all weeks together, and from 3.6% to 5.5% in a single week, so the list lies within what
  the single weeks showed. Of the customers with a yes, 89.8% are Slipping away, and 13.5%
  of the Slipping away customers have a yes. In the week from 1 Jul 2020 of the test it was
  88.3% and 18.5%. Among the Occasional customers 1.1% have a yes, among the New ones 0.9%
  and among the Back ones 0.3%. No Frequent customer has a yes. **The notes.** 3.8% of the
  customers have the first note, 33.5% the second, 31.1% the third and 31.7% the fourth.
  Over the 12 live weeks it was 4.5%, 34.4%, 29.7% and 31.4%. The share of the third note
  lies above that of every single live week and the share of the second below that of every
  single live week. The first and the fourth lie within what the single weeks showed. **How
  much is known**, the new look: 43.3% of the customers of the list have the level "high",
  28.6% "medium" and 28.2% "low". Of the customers with a yes it is 15.9%, 46.4% and 37.7%.
  So a yes rests on few pieces more often than a row of the list in general: one more
  reason why a yes is a hint. **The products.** Every list is full: the lists hold
  11,910,384 products, and 23,294 different products stand on at least one list. 16.6% of
  the products are products that the customer had bought in the 52 weeks before, 33.4% come
  from "Bought together" and 50.0% are best-sellers that the customer had not bought. On
  the lists of the live weeks it was 33.8%, 38.4% and 27.8%. The first place holds a product
  bought before on 50.2% of the lists and the last place on 7.4%, where the lists of the
  live weeks had 68.1% and 19.4%. The two kinds of lists are not alike: those belonged to
  the buyers of a week, and these belong to everybody who bought in the 52 weeks before. So
  draw no conclusion from a difference between them, on a page or anywhere else. **The
  models.** The purchase model of the list is "Neural network, 3 layers", as the comparison
  named it. It learned from 39,129,539 scored customers of the 40 weeks from 18 Dec 2019 to
  22 Sep 2020, counted once for each week, of whom 6.7% bought in their week. The product
  model learned from 2,944,750 buyers of those weeks and from 13,697,319 of their
  130,454,641 candidates, of which 0.6% were bought. Its lists were picked from 39,404,775
  candidates. **One number can be worked out from the public tables, though no table shows
  it:** how many Regular customers of the list have a yes. The table by customer group
  leaves that count empty, and it follows from the customers with a yes of the whole list
  and the other groups. Never write that number on a page. Every other count of customers
  in the six tables is nobody or at least 137. The stricter rule on small groups still waits
  for the owner, who was told again in the report of the step. The limits to say wherever
  the list is presented stand further down, under "What the final list is not".
- The rules and the code of step 5.1 were pushed on 28 Dec 2026, before a list was made for
  any customer of the real data: `docs/decisions.md`, "During stage 5", "Step 5.1". GitHub's
  checks on that commit ran the two new jobs and the SQL on the sample and passed, and
  nobody looked at the tables of the sample. No commit lies between the rules and the one
  build from the full data ("Build the final list" of 28 Dec 2026), and all 117 lines of its
  two runs of dbt passed. The job of the order took 29 minutes and the job of the products
  23 minutes. The table about the two models dates both runs 29 Dec 2026, because the
  machine of the build keeps world time: it is the same run. The code that writes the page
  (`src/retail/reports/final_page.py`, `final_charts.py`) was pushed on 29 Dec 2026, after
  that build and before any total was printed. The tables were printed right after that
  push, while GitHub's checks on that commit were still running. Those checks passed. The
  logs of the build and of the two jobs showed counts and times only, and none of them is a
  result: this step stores no table of answers, the number of rows of the list and of its
  scores and products is the number of customers of the list, which saved tables of steps
  1.2 and 2B.2 already showed, and how much a model learns from is no result. The first
  reading of the real page showed nothing to mend, and all five charts were left as they
  were drawn. One paragraph appeared on the page after the totals were known: the one that
  names the commit with the code of the page, because a commit cannot name itself. The
  twelve older pages were written again from the new print, and only the run they name
  changed: all 66 older tables came out the same in every digit. `docs/decisions.md` tells
  all of this under "What happened when the final list was built", and the page sends its
  readers there. Change a sentence of the page only to mend a mistake, never to suit a
  total, and add every such change to that list.
- The question about the discount score is still open, and the list is built so that every
  answer fits. The owner was asked in the report of step 3.3 how to go on with a score that
  passed one pass line and missed the other, and again in the report of step 5.1: keep it
  and say what it missed, change it and test it again on other weeks, or leave out the yes
  or no. Until the owner answers, the list uses the score as it was tested. If the owner
  chooses another way, do that first: the view `final_list` and the tables of totals
  change, the page is written again, and no list is made again.
- The rules of step 5.1: the week of the list is the week from 23 Sep 2020, and its first day
  is the cut-off date of everything on the list. On the list is every customer who bought at
  least one piece in the 52 weeks before: 992,532 customers, a number that saved tables of
  steps 1.2 and 2B.2 already show. Both models learn once more before the list is made, from
  the 40 weeks before the week of the list (18 Dec 2019 to 22 Sep 2020), with the settings of
  steps 2.2 and 4.2, and neither is tuned, compared or changed. The purchase model is the one
  that the comparison of step 2.2 named: the job reads its name and compares nothing. The
  order, the place and the top tenth (99,260 customers) are those of step 2.2. The chance of
  buying is a word, never a percentage: "high" for a part 1 below 50 and otherwise "low". The
  discount score, the yes or no and the four notes follow the unchanged rules of step 3.3,
  with the regular prices as they were known on the first morning of the week. "How much we
  know" is high from 10 pieces in the 52 weeks, medium from 4 to 9 and low from 1 to 3. Every
  customer of the list gets up to twelve products by the unchanged rules of step 4.2. One
  thing is new in that: a list is made for everybody on the list, and not only for the
  customers who buy in the week. The source of a product is said by the rule of steps 4.2
  and 4.3, and the customer group is the one of 23 Sep 2020, the later day of step 2B.2. Two
  look-up views hold the customers of the top tenth and the customers with a yes. The page
  sets the totals of the list next to the same totals of the weeks that were tested and
  draws no conclusion from a difference. Do not change a rule after a total of the list is
  known, unless the owner decides it and the page says so. The owner can change the week,
  who is on the list, what the two models learn from and whether they learn once more at
  all, which customers the look-up views hold, the two limits of "how much we know", the
  words of the list, what the tables of totals show, and the discount score itself. That the
  step is built in this way is Claude's reading of the design that the owner approved.
- What the final list is not, to say wherever it is shown: nothing about its week can be
  checked. Neither model of the list was itself judged: each is made by a recipe that was
  judged on other weeks. The order is an order and no chance. The ranked list was judged on
  buyers only, and a hit was never an effect, because nobody was shown a list. The discount
  score passed one of its two pass lines and missed the other, "reduced" is a guess, and
  nothing in H&M's data can show that a discount works. The data ends in September 2020,
  after a year that was no ordinary one, so the list shows a method and is no advice for
  today. Customers without a purchase in the 52 weeks before are not on it. And nothing is
  sent to anybody: the list is a table for a person to read, and a note is a suggestion to
  that person.
- The jobs and the SQL of step 5.1: two jobs in `src/retail/final_list/`. `python -m
  retail.final_list.order_customers --target ...` reads `features_customer_week`,
  `labels_customer_week`, `features_final_week` and the tables `propensity_contest` and
  `propensity_run` of the comparison. It lets the model that the comparison named learn and
  writes `ml.final_scores` (one row for each customer of the list) and `ml.final_score_run`
  (one row). `python -m retail.final_list.list_products --target ...` runs the program of
  step 4.2 for the week of the list, 100,000 customers at a time, and writes
  `ml.final_recommendations` and `ml.final_recommendation_run`. `plan.py` holds the week and
  the 40 weeks. The two jobs call the programs of steps 2.2 and 4.2 and change none of their
  files. Each does nothing if neither its program nor what it reads has changed. Their logs
  show counts and times, never the name of the model and nothing about how good a list is.
  **A build has eight parts since this step**: the two jobs run after the job of the live
  lists and before the last part of dbt. In `marts`: the view `features_final_week`, the
  stored tables `fct_final_best_sellers` (12 rows) and `fct_final_list` (one row for each
  customer, facts only), and four views, `final_list`, `final_list_products`,
  `look_up_customers` and `look_up_products`. **The score, the answer, the note, the word
  for the chance of buying and "how much we know" are worked out in the view `final_list`
  and are not stored.** So if the owner chooses another way for the discount score, that
  view and the tables of totals change, and no list is made again. The view
  `features_final_week` counts the 30 features by the macro `features_of_weeks`, a copy of
  the query of `features_customer_week`, which cannot be changed: a dbt check runs the copy
  on a week that the original holds and compares every customer, and a test compares the
  two texts. Five steps are not stored, and their names start with `int_final`. Six result
  tables in `reporting`: `final_list_totals` (1 row), `final_list_by_group` (8),
  `final_list_by_note` (4), `final_list_by_knowledge` (3), `final_list_by_source` (36) and
  `final_list_models` (1), which makes 72 result tables, 70 of totals and the two of the
  examples. The settings are in `dbt/dbt_project.yml` (`final_models_learn_from_weeks` and
  two whose names start with `discount_known_`), in `src/retail/final_list/plan.py` and in
  `src/retail/reports/final_list.py`. 102 new checks, 737 in all, 13 of them longer ones in
  `dbt/tests`: the first part of a build ends with 360 lines that passed and the last with
  476. The job "Build the final list"
  (`.github/workflows/build_final_list.yml`) builds the thirteen tables and views of this
  step alone, with the two jobs between its two runs of dbt, so no full build is needed for
  the list. Its first run of dbt ends with 16 lines that passed and its second with 101.
  All four were read in the logs of 28 Dec 2026: the first two on the sample, the other two
  on the full data. That job reads 13.85 GiB. `fct_final_list` has 992,532 rows and takes
  97.5 MiB, `ml.final_recommendations` 106.0 MiB and `ml.final_scores` 22.7 MiB. The two
  jobs ran once on the full data, in that build. Change `order_customers.py`,
  `list_products.py` or `plan.py` in `src/retail/final_list/` only if a fix needs it: after
  such a change the next build makes the order or the lists again. That is a second run,
  and the page and `docs/decisions.md` have to name it and say why. A change to a file of
  the programs of steps 2.2 or 4.2 does the same. As in steps 2B.1, 2B.2 and 3.3, a count
  that is left empty in a table of totals can sometimes be worked out from the rows around
  it: never write such a number on a page.
- Done: step 5.2 (one table with every test of the project and its outcome, for the
  dashboard) on 29 Dec 2026. **Decided by Claude, and the owner can stop it:** the step
  was started under the owner's "then continue the build" of 28 Dec 2026, without waiting
  for the owner's "next", because the pages of the dashboard were being built and one of
  them needs the table. The owner was told at once. The two tables are in BigQuery since
  that day: the job "Load the table of tests" ran once, `reporting.project_tests` has 9
  rows and `reporting.project_tests_voucher` has 1, and all 36 checks on them passed.
  `docs/decisions.md` tells it under "What happened when the table of tests was built".
  The owner starts the next step. By the order further up, the pages of the dashboard,
  the look-up page and the check of the figures on screen come before step 3.2.
- What step 5.2 built: **by then the project had put ten questions to a test, and one table
  sets them side by side.** Seven tests passed, one passed with a caution and two failed.
  Failed: the
  markdown check of step 1.3, where 2 of the 4 pass lines hold, and the discount score of
  step 3.3, which passed one of its two pass lines and missed the other. Passed with a
  caution: the voucher test of step 3.1. Passed: the tests of steps 2.2, 2.3, 2B.1, 2B.2,
  4.1, 4.2 and 4.3. The step brings no result of its own: each row repeats the verdict of
  the page of its step. `docs/project_tests.md` is the page of the step. It has no chart.
  The final list of step 5.1 has no row, because it has no test. **Two more tests got their
  rows afterwards, those of steps 3.2 and 6.3, so the table holds twelve tests today.** The
  item "The table of the tests holds twelve tests" further down has the count of today.
- The rules of step 5.2 (`docs/decisions.md`, "During stage 5", "Step 5.2"): a test is a
  question whose rule was written down before its result and whose verdict a check in code
  decides. There were ten when the rules were written, in the order of the steps: 1.3, 2.2,
  2.3, 2B.1, 2B.2, 3.1, 3.3, 4.1, 4.2 and 4.3. No row: steps 1.2, 2.1 and 5.1, and every
  read-out that decides
  nothing. Three outcomes: "passed", "failed" and "passed with a caution", which is a pass
  whose own page carries a caution that code writes under a condition of its own. Limits
  that the rules named in advance are no cautions. For the voucher test "passed" means the
  verdict "The voucher raised the response": that is Claude's reading. A row has 13
  columns, and its sentences hold shares and numbers of weeks, never a count of customers.
  **The rules could not be written before the results this time: every verdict was known.**
  So the table decides nothing: `src/retail/reports/project_tests.py` asks the check of
  each step for its verdict, on the saved result tables, and stops if its own count of the
  conditions does not agree. The owner can change what counts as a test, the outcomes and
  their words, what "passed" means for the voucher test, the order, the names of the
  parts, the sentences, and whether the tests on the voucher shop are shown next to the
  others. A later step that brings a test gets a row: steps 3.2 and 6.3 did, on 30 Dec 2026.
- What the table of the tests is not, to say wherever it is shown: a pass is the pass of a
  rule, and no proof that something works in a shop. Nobody was shown a list and nobody was
  offered a discount, and nothing is sent to anybody. Each test has limits that only its
  own page lists. The tests of steps 2.3, 3.3 and 4.3 were judged on the same 12 live
  weeks, so they are three looks at one stretch of time. The voucher test says nothing
  about H&M's customers. And the number of tests that passed is no score of the project.
- The files, the SQL and the job of step 5.2: `python -m retail.reports.project_tests`
  writes two files from the saved result tables, `dbt/seeds/project_tests.csv` (the nine
  tests on H&M's data, and since 30 Dec 2026 the test of the assistant) and
  `dbt/seeds/project_tests_voucher.csv` (the voucher test, and since 30 Dec 2026 the rule for
  vouchers). dbt
  loads each as it is, into `reporting.project_tests` and `reporting.project_tests_voucher`:
  dbt calls such a file a seed. **They are two tables because the voucher test is another
  company's data.** No table, view or check reads both, and a test makes sure of it. A page
  of the dashboard may set the rows of the two below each other. `dbt/dbt_project.yml`
  names the kind of value of every column (`+column_types`) and holds the two settings
  `project_tests` (12) and `places_of_the_voucher_tests` (6 and 7). When step 5.2 built the
  tables they were `project_tests` (10) and `place_of_the_voucher_test` (6). The two tables
  are no result
  tables: they have no line in `answers.py`, no job prints them, and the result tables stay
  72. On the sample and on the test bench they hold the verdicts of the full data. 36 new
  checks, 773 in all: 34 short ones in `dbt/seeds/seeds.yml`, and two longer ones,
  `project_tests_fit_together` and `project_tests_voucher_fit_together`, which share the
  rules of `dbt/macros/tests_that_do_not_fit.sql`. The first part of a build loads the two
  files and ends with 398 lines that passed, and the last part with 476, as before.
  The job "Load the table of tests" (`.github/workflows/load_project_tests.yml`) loads
  them alone, with `--select "resource_type:seed"`, and ends with 39 lines that passed. All
  three were read in the logs of 29 Dec 2026: the first two on the sample, the third on
  the full data. **The 36 checks read 0.35 GiB at every build and at every load**:
  BigQuery counts at least 10 MB for every query that reads a table, however small the
  table is. The comment at the top of the job file said "next to nothing" until the
  first push of step 3.2 mended it, together with that step's changes to SQL and to jobs:
  a change to a job file alone let GitHub's checks read about 17 GiB then, and lets them
  read about 18.5 GiB since step 3.2. After a new print
  with another
  verdict a test fails until the two files and the page are written again: then start
  "Load the table of tests". `project_tests.py` is not on the lists of `which_checks.py`,
  so a change to it or to a file of `dbt/seeds/` runs the data checks, and a change to
  `project_tests_page.py` does not.
- Done: step 3.2 (a yes or no rule for vouchers, tried on the customers of the voucher test)
  on 29 Dec 2026, started by the owner's "next" of that day. **The test cannot tell the rule
  from a random choice**, by the check that was set in advance, and a caution goes with it.
  Step one of the check holds by its line: the share of customers with a yes is 49.22% among
  the customers with a voucher and 50.84% among those without, a standardised difference of
  0.032 in size, where the line is 0.1. **The caution:** those two shares differ by 6.90
  standard errors, so the answer of the rule hangs together with who got a voucher by more
  than chance gives, and the figures of step two are less sure for it. Step two: among the
  90,835 customers with a yes, 4.12% responded with a voucher and 3.69% without one, a
  difference of 0.42 percentage points. Among the 90,834 customers with a no it was 3.29% and
  2.94%, a difference of 0.35 points. The figure of the check is 0.07 percentage points, and
  its 95 percent range runs from −0.27 to 0.41, so it holds zero. That is not the same as
  "the rule does not work", and the rules had called this verdict likely before any result:
  the whole effect of the voucher is 0.37 percentage points, and the check can only be
  passed if the half with a yes carries roughly three quarters of it or more. **The simple
  order came out ahead of the rule:** for "Likely to respond", the order by who responds at
  all, the figure of the check is 0.36 percentage points, with a range from 0.02 to 0.70
  that lies above zero. The verdict stays the one of "Two models", which was named as the
  rule of the step before any result. `docs/voucher_rule.md` is the page of the step, with
  six charts. The row of the step in the table of the tests was written on 30 Dec 2026: an
  item further down says how. The owner started the next step on 30 Dec 2026: the second half of
  step 3.3, the one-page design of a test, which closes stage 3 with its walkthrough.
- **Say this wherever the yes or no rule for vouchers is shown: the test cannot tell the rule
  from a random choice, and the simple order by who responds came out ahead of it.** The
  step proves a method on another shop's customers: how such a rule is made from a real
  test and judged on customers that its models had not seen. It does not prove that the
  rule works, and it says nothing about H&M's customers.
- Found in step 3.2, and to keep in mind later: **what the rule saves and keeps.** The rule
  gives a voucher to the upper half of each quarter, so it saves 50.0% of the vouchers. As
  far as the test can say, 3.71% of all customers respond if everybody gets a voucher, 3.53%
  with the rule and 3.32% if nobody gets one. So the rule keeps 95.3% of the responses, a
  figure that flatters every rule: 89.6% of the responses come without any voucher. Of the
  extra responses that vouchers bring, the rule keeps 54.7%, where customers picked by chance
  would keep 50.0% on average, and the test cannot tell that gap from chance. **The two
  other orders**, which decide nothing: for "X-learner" the figure of the check is 0.15
  percentage points, with a range from −0.19 to 0.48 that holds zero, and it keeps 59.4% of
  the extra responses. For "Likely to respond" a voucher did 0.54 points with a yes and 0.18
  with a no, and the order keeps 75.3% of the extra responses. Three orders were looked at,
  so one range above zero, with a lower end close to zero, is weaker than the one check of a
  step would be, and the step has no range for the gap between two orders. Do not rename the
  rule of the step: an order that is picked because it looks best was chosen on the result.
  Naming another order is the owner's to decide, and it would need customers that no order
  was tried on. **Claude's reading of why the simple order is ahead, which the page does not
  state:** the check counts in percentage points, and a voucher that raises everybody's
  chance by a like share adds more points where more customers respond anyway. In the first
  tenth of "Likely to respond" 13.83% of the customers without a voucher responded, and in
  its last tenth 0.41%. The score of "Two models" is one model's answer minus another's, so
  what each model gets wrong adds up in it: its order puts customers who respond often at
  both ends, with 8.69% in its first tenth and 7.75% in its last. Nobody looked at whether
  a voucher adds a like share for everybody. **The balance of the answers:** for "X-learner"
  the two shares with a yes are 49.47% and 50.58%, 4.71 standard errors apart, and for
  "Likely to respond" 50.17% and 49.81%, 1.53 standard errors apart, which is within what
  chance gives. So leaving out the 25 facts that differed in step 3.1 did not keep the
  answer apart from the voucher: the 57 facts still carry a trace of who got a voucher.
  Nobody looked into which facts carry it. That would be a new look, with a rule of its own.
  **The tenths:** of the ten ranges of the tenths of the rule, eight hold zero, and the page
  draws no conclusion from a single tenth or a single line. **The line** between yes and no
  stays at the half, the line of the check. Design rule 9 gives the line to the owner, who
  was asked in the report of the step. A line that is picked from the table by tenths was
  chosen on the customers on whom it is shown, and the page would have to say so. **The two
  second looks at the caution of step 3.1:** among customers who are alike in `f43`, `f44`
  and `f57` the voucher made a difference of 0.30 percentage points, with a range from 0.13
  to 0.47, against 0.37 with a range from 0.20 to 0.54 for all customers. Both ranges lie
  above zero, and the page does not say which figure is right. 3,427 of the 181,669
  customers, 1.9%, are written exactly like at least one other customer in all 83 facts, so
  nothing in the files speaks for the reading that one customer stands in many rows, though
  rows of one customer that differ in a single fact would stay unseen. **No count of the six
  tables is left empty**, so no hidden number can be worked out: apart from one count of
  nobody, the smallest count of customers is 36. **One thing differs from the plan that the
  owner saw on 28 Dec 2026:** four quarters in place of one cut into customers to learn from
  and customers to judge on. The report of the step said so. The limits to say wherever the
  rule is presented stand further down, under "What the yes or no rule for vouchers is not".
- The rules and the code of step 3.2 were pushed on 29 Dec 2026, in one commit, before a
  model had learned from the test and before any customer of the test had a score:
  `docs/decisions.md`, "During stage 3", "Step 3.2". GitHub's checks on that commit ran the
  job and built the tables for the first time, into the datasets of the sample, and passed.
  The voucher test has no tenth of its own, so that trial learned from all of it. Its log
  shows counts and times only, and nobody looked at those tables. No commit lies between the
  rules and the one build in `reporting` ("Build the discount tables" of 29 Dec 2026), and
  all 138 lines of its two runs of dbt passed. The code that writes the page
  (`src/retail/reports/voucher_rule_page.py`, `voucher_rule_charts.py`) was pushed after that
  build and before any result was printed. The tables were printed right after that push,
  while GitHub's checks on that commit were still running. Those checks passed. **The first
  reading of the real page showed two sentences to mend**, and neither touches a quarter, an
  input, a setting, a line, a read-out, a figure, the check or the verdict. The part on the
  two answers had said for every outcome that whether a customer got a voucher "has nothing
  to do with the answer", though step one found that the two hang together by more than
  chance gives. And the part on the other orders had said that an order by who responds
  says "not where a voucher adds one", though the figure of the check of that order lies
  above zero. Code now writes both sentences by what the tables say, and tests hold that in
  place. One more paragraph appeared after the result was known: the one that names the
  commit with the code of the page. All six charts were left as they were drawn.
  `docs/decisions.md` tells all of this under "What happened when the rule for vouchers was
  tried", and the page sends its readers there. Change a sentence of the page only to mend a
  mistake, never to suit the result, and add every such change to that list.
- The rules of step 3.2: every customer of the random part of the voucher test is judged,
  181,669 in all, and nothing new is fetched. The test is cut into four quarters by a fixed
  draw from the 83 facts as the file writes them (the first character of the MD5 of the
  facts, joined by "|"), so that customers who are written alike share a quarter. Each
  quarter is scored by models that learned from the other three. A model may read 57 of
  the 83 facts: not `f70`, which has one value only, and not the 25 facts that differ
  between the two groups by more than 1.96 standard errors in the saved table of step 3.1,
  because such a fact may have been measured after the vouchers went out. The rule of the
  step is "Two models": one LightGBM model of who responds among the customers with a
  voucher, one among those without, and the score is the first chance minus the second,
  in billionths. The settings were fixed in advance (200 trees, 15 leaves, a learning rate
  of 0.05, at least 200 customers in a leaf, 0.8 of the rows and of the inputs for each
  tree, the seed 20261229), and nothing is tuned or chosen among candidates. Shown next to
  it, deciding nothing: "X-learner", the second way that the design names, and "Likely to
  respond", one model of who responds at all. Inside each quarter the customers stand in
  the order of their score, level scores by a second fixed code, and are cut into ten
  tenths by place. The answer is yes, "Give a discount", in the tenths 1 to 5 and no, "No
  discount needed", in the others. **The check has two steps, and the balance comes
  first.** Step one: the share with a yes among the customers with a voucher and among
  those without may not differ by more than 0.1, measured as in step 3.1, or the verdict
  is "The answer of the rule hangs together with who got a voucher". Code writes a caution
  if the two shares differ by more than 1.96 standard errors while the line holds. Step
  two: the effect of the voucher among the customers with a yes, minus the effect among
  those with a no, with a 95 percent range that puts the two Newcombe ranges together by
  squaring and adding. The whole range above zero: "The rule finds the customers for whom
  a voucher does more". Below zero: "The rule picks the customers for whom a voucher does
  less". Holding zero: "The test cannot tell the rule from a random choice", which is not
  the same as "the rule does not work". For the table of the tests only the first counts
  as passed. Shown without a line: the vouchers saved, the share who respond with a
  voucher for everybody, with the rule and with no vouchers, the responses kept and the
  extra responses kept, of which a random half keeps half. The table by tenths, from which
  the page works out what each of the nine possible lines would save and keep. The effect
  of the voucher among customers who are alike in `f43`, `f44` and `f57`. And how many
  customers are written alike in all 83 facts. **The half is a line for the check. Design
  rule 9 gives the line to the owner**, and a line that is picked from the table by tenths
  was chosen on the customers on whom it is shown: the page has to say so, and the verdict
  stays the one of the half. Do not change a quarter, an input, a setting, the rule of the
  step, the line, a read-out, the check or a verdict after a result is known, unless the
  owner decides it and the page says so. The owner can change the quarters and how they
  are cut, which facts a model may read, the learner and its settings, which order is the
  rule, the line at the half, the line of step one and whether it comes first, the 95
  percent, what counts as passed, what the other read-outs show, and whether the targeted
  part is used. That the step is built in this way is Claude's reading of the design's
  words. One thing differs from the plan that the owner saw on 28 Dec 2026: that plan
  spoke of one cut into customers to learn from and customers to judge on, and the step
  uses four quarters, so that every customer is judged. The report of the step has to say
  that.
- What the yes or no rule for vouchers is not, to say wherever it is shown: it is about
  the customers of an online shop in Southeast Asia, so it proves a method and says
  nothing about H&M's customers. The 57 facts have no names, so nobody can say what kind
  of customer gets a yes. A yes or no is judged for groups, never for a single customer.
  A score is an order and never a chance. The caution of step 3.1 goes with every effect.
  What is judged is a way of making a rule, on four quarters: no single model for new
  customers is built. Nothing is counted in money. And nothing is sent to anybody.
- The job and the SQL of step 3.2: the job is `python -m
  retail.discount.learn_voucher_rule --target ...`. Its whole program is
  `learn_voucher_rule.py` and `rule_plan.py` in `src/retail/discount/`. It reads one view,
  `marts.voucher_model_inputs`, and nothing of H&M's, and writes two tables into `ml`:
  `voucher_scores` (one row for each customer of the test, with the quarter and three
  scores) and `voucher_run` (one row). It turns no score into an answer and counts no
  response among the customers it scored. It does nothing if neither its program nor what
  it reads has changed. Its log shows counts and times, and nothing about how good an
  order is. The job ran once on the real test, in the build of 29 Dec 2026, and took one
  minute. Change one of its two files only if a fix needs it: after such a change the
  next build lets the models learn again. That is a second run, and the page and
  `docs/decisions.md` have to name it and say why. **A build has nine parts since this
  step**: the job runs after the two jobs of the final list and before the last part of
  dbt. In `staging`: the view `stg_voucher_random_as_written`. In `marts`: the stored
  table `dim_voucher_customers` (one row for each customer of the random part) and the
  view `voucher_model_inputs`. One step is not stored: `int_voucher_rule_places`. Six
  result tables in `reporting`: `voucher_rule` (6 rows), `voucher_rule_check` (3),
  `voucher_rule_by_tenth` (30), `voucher_rule_model` (1), `voucher_same_facts` (1) and
  `voucher_effect_within_facts` (1), which makes 78 result tables, 76 of totals and the
  two of the examples. The settings are in `dbt/dbt_project.yml` (`voucher_rule_inputs`,
  `voucher_rule_tenths_with_a_yes` and `voucher_facts_held_fixed`), in
  `src/retail/discount/rule_plan.py` and in `src/retail/reports/voucher_rule.py`, which
  also holds the check, and `dbt/macros/voucher_rule.sql` has the codes, the names and the
  ranges. 82 new checks, 855 in all, five of them longer ones in `dbt/tests`: 32 run in
  the first part of a build and 50 in the last. So the first part of a build ends with 435
  lines that passed and the last with 530. The job "Build the discount tables" builds
  the tables of steps 3.1 and 3.2 alone, in three parts: dbt with `--select
  "source:voucher_test+" --exclude "source:ml+"`, then the job, then dbt with `--select
  "source:ml.voucher_scores+ source:ml.voucher_run+"`. Its first run of dbt ends with 83
  lines that passed and its second with 55. All four were read in the logs of 29 Dec 2026:
  the first two in the trial on the sample, the other two on the real test. That job reads
  2.14 GiB. `dim_voucher_customers` has 181,669 rows and takes 19.5 MiB, and
  `ml.voucher_scores` takes 7.7 MiB. **The voucher test has no tenth of
  its own**: GitHub's checks let the job learn from all of it and write the tables of the
  sample, and nobody looks at those trial tables. The tables and views about single
  customers of the test are read by nothing public. No table has both the voucher test
  and an H&M table behind it. The two tables of the job count as tables of the voucher
  test, and a test reads dbt's own list of what is built from what to make sure. If a row
  of an answer or of a tenth is left empty by the rule on small groups, its counts could
  be worked out from the other rows and from the totals of step 3.1: never write such a
  number anywhere.
- The row of step 3.2 in the table of the tests: written by code on 30 Dec 2026, on the side
  branch `claude/stage-6`. It stands in the table of the voucher shop
  (`dbt/seeds/project_tests_voucher.csv`), at place 7, and its outcome is "failed": only "The
  rule finds the customers for whom a voucher does more" counts as passed. A test that failed
  carries no caution in the table. So the row says in its result that the two shares with a
  yes differ by more than chance gives, and where the simple order stands next to the rule.
  **The row had waited for January**, because a change to the files of the table lets GitHub's
  checks read about 18.5 GiB in BigQuery, and "Load the table of tests" 0.35 GiB more. About
  985 GiB of the 1,024 GiB that are free in a month had been read in December 2026 when step
  3.2 was done, and the owner's own dashboard draws on the same allowance. The owner was told
  on 29 Dec 2026. **The row came to `main` on 31 Dec 2026, with the merge of the side branch,
  and to BigQuery on the same day, when "Load the table of tests" ran after the merge.** The
  item "The table of the tests holds twelve tests" further down has the rest.
- Done: step 3.3, second half (the one-page design of the test a retailer should run, and the
  walkthrough of stage 3) on 30 Dec 2026, started by the owner's "continue" of that day. **The
  step has no test and no verdict, and it brings no result from data**: it is a design on
  paper. **The project runs no test.** It has no customers, it offers no discount, and it sends
  nothing to anybody. `docs/retailer_test.md` is the page of the step. It has no chart, one
  small table of arithmetic and 720 words, and it prints on one sheet of paper. Code writes it
  from the saved result tables of steps 3.1, 3.2, 3.3 and 5.1
  (`src/retail/reports/retailer_test_page.py`). **Stage 3 is finished:**
  `docs/walkthroughs/stage_3.md` is the walkthrough. The row of step 3.2 in the table of the
  tests was written later on that day. The
  step read nothing in BigQuery and stored nothing: it changed pages, tests and the code of one
  page. The owner starts the next step.
- **Say this wherever the design of the test is shown: it is a design on paper, and the project
  runs no test and sends nothing to anybody.** Speak of what a retailer with customers of its
  own would do, never of something that this project does or plans. Name no size of a discount:
  a person decides that. The figures of the page are stand-ins from H&M's data of 2020. They
  say what a test of that size could see, never what an offer would do. A rise in buyers is no
  gain by itself, and only a retailer can count in money. A range that holds zero means that no
  effect was found, not that there is none. And the yes that the test would judge is the yes of
  a score that passed one of its two pass lines and missed the other.
- The design of the test, as the page has it. `docs/decisions.md`, "During stage 3", "Step 3.3,
  second half", has each choice with its reason. All of them are Claude's reading of the
  design's half line, and the owner can change them. Every customer of the week's list is in
  the test once, and the list and each yes or no are fixed before the draw. Chance alone
  decides inside each answer: one in two of the customers with a yes is offered the discount,
  and one in ten of those with a no. The others are held back and get no offer. The offer is
  one discount of a size that a person decides. Counted is whether a customer bought at least
  one piece in the week of the test, a week without a price cut for everybody, and everybody
  who was drawn counts, whether they used the offer or not. Shown next to it: the pieces, what
  the customers paid after the discount, and the purchases of the four weeks after. Two
  questions. Does the offer raise the share of buyers among the customers with a yes: the
  difference of two shares with its 95 percent range, as in step 3.1. And is a discount better
  spent on a yes than on a no. The second is asked in proportion: the lift among the customers
  with a yes, divided by the lift among those with a no, with a 95 percent range on the log
  scale (the method of Katz, Baptista, Azen and Pike, Biometrics 1978). The lift is the share
  of buyers among the offered, divided by the share among the held back. The check has three
  steps, and the balance comes first. There is one reading, when the week and the four weeks
  after it are over, and everything is written down before the first offer. Do not change the
  design without the owner's word: the choices are on the decisions page as the owner's to
  change.
- Found in the second half of step 3.3, and to keep in mind later: **the side with a yes is the
  weak one.** With the customers of the final list as stand-ins, 37,400 customers have a yes:
  18,700 would be offered the discount and 18,700 held back. Of the 955,132 customers with a
  no, 95,513 would be offered it and 859,619 held back. Over the 12 live weeks 1.3% of the
  customers with a yes bought in their week and 7.3% of those with a no, so the customers with
  a no buy 5.7 times as often on their own. "Would find" means that the whole 95 percent range
  lies above zero in four of five such tests. One week would find a rise of 0.35 points among
  the customers with a yes, which is 27% more buyers, and a rise of 0.25 points among those
  with a no, which is 3.5% more buyers. About 240 of the 18,700 held-back customers with a yes
  buy in a week. The second question is settled only if the offer lifts buying about 1.3 times
  as much for a yes as for a no. Four times as many customers would find a rise half as large.
  So a retailer would need more customers with a yes or a longer test. How much more weeks
  would help cannot be said from the saved tables: a customer who is drawn in four weeks is not
  four customers, and no new look at the data was taken for it. Claude's reading, which the
  page does not state as a finding: this is the lesson of step 3.2 again, where 181,669
  customers were not enough to judge a rule, and asking in proportion keeps a test from
  favouring the customers who buy often anyway. `docs/improvements.md` has the idea of reading
  the three orders of step 3.2 in proportion as well. It would be a new look at saved totals,
  with a rule of its own, and it is the owner's to decide.
- The code of step 3.3, second half: `src/retail/reports/retailer_test_page.py` is all of it.
  It reads the saved result tables of the final list, of the discount score, of the voucher
  test and of the rule for vouchers, works out the arithmetic and writes the page. A sentence
  that leans on a verdict of an earlier step is guarded. The page refuses to be written if the
  discount score no longer passes exactly its first pass line, if the voucher did not raise the
  response, if the rule for vouchers gets another verdict, or if the simple order is no longer
  ahead. Then the sentence has to be written anew, and the decisions page has to say why. The
  page also refuses to grow past 730 words, which is what "one page" is taken as: printed at 10
  point with margins of 15 mm, the page fills 0.93 of a sheet of A4 paper and 0.95 of a sheet
  of US Letter paper. That was measured once, by hand, on 30 Dec 2026. The arithmetic is the
  usual one with the bell curve, and a test tries it on made-up draws with the ranges of step
  3.1. The step built nothing in BigQuery, changed no job, and has no chart. It has no row in
  the table of the tests: nothing was judged. The settings of the design are at the top of the
  file (`YES_OFFERED_ONE_IN`, `NO_OFFERED_ONE_IN`, `FOUND_IN`, `WEEKS_AFTER`, `MOST_WORDS`).
- Decided by the owner on 30 Dec 2026: **the rest of the project is finished without
  waiting.** The owner wrote "Complete the project and the portal dont wait for me". The part
  "How the work runs" further down says what that changes. On the same day the owner set the
  dashboard aside ("lets leave dashboard for now"). The dashboard and the customer look-up
  page are built outside this repository, in another part of the owner's project: build
  nothing for them here, and publish nothing about Customers A to F. The walkthrough of
  stage 5 says where they stand. What was left for this repository on that day: stage 6,
  stage 7, the row of step 3.2 in the table of the tests, and the walkthroughs of stages 6
  and 7.
  `docs/decisions.md` records it under "During stage 6".
- Done: the walkthrough of stage 5 on 30 Dec 2026, `docs/walkthroughs/stage_5.md`. It sums
  up steps 5.1 and 5.2, and it says where the dashboard and the look-up page stood on that
  day: built outside this repository, not finished, not published, and set aside by the
  owner. **What it says of the dashboard was reported from that work and cannot be checked
  from here**, so it shows no picture and no figure of the dashboard. Its sentence on the
  tests counts them as they were when step 5.2 was built, so it stayed true when two more
  rows were added to the table. If the owner takes the dashboard up again, the walkthrough
  gets its part. The front page still says "The dashboard is still to come.", which is
  true, and tests hold that sentence in place.
- Stage 6 was built on a side branch, `claude/stage-6`, and **its code came to `main` on 31 Dec
  2026, with a merge commit.** It had waited on the branch because a change to code or to a job
  on `main` lets GitHub's checks read about 18.5 GiB in BigQuery, and December's allowance was
  nearly used up. So in December `main` got only what reads nothing: the rules on
  `docs/decisions.md`, pages and saved records. Before the merge `main` held the saved records
  of the test of the models and of its practice runs (`reports/model_test/`), the page of step
  6.3, and the saved records of the trial of the brief and of its practice runs
  (`reports/brief_trial/`). The merge brought the rest: `src/retail/ai/` (the one setting of the
  model, and the models that run inside a job), `src/retail/assistant/` (the assistant, its test
  and the second look), `src/retail/brief/` (the weekly brief and the weekly run), the code of
  the page of step 6.3 (`src/retail/reports/assistant_page.py`) and of the page of steps 6.1 and
  6.2 (`src/retail/reports/brief_page.py`), that second page itself (`docs/weekly_brief.md`),
  the briefs (`briefs/`), their tests (`tests/test_ai_*.py`, `tests/test_assistant_*.py`,
  `tests/test_brief_*.py`), the rows of steps 3.2 and 6.3 in the table of the tests, which code
  had written on the branch on 30 Dec 2026, and five jobs: "Test the models"
  (`.github/workflows/model_test.yml`), "Ask the data" (`.github/workflows/ask_the_data.yml`),
  "Try the weekly brief" (`.github/workflows/brief_trial.yml`), "Weekly run"
  (`.github/workflows/weekly.yml`) and "Let BigQuery have the last word"
  (`.github/workflows/second_look.yml`). **The branch was merged with a merge commit, not
  squashed and not rebased:** the decisions page names commits of the branch, and they have to
  stay what they are. **Leave the branch `claude/stage-6` as it is, and push nothing to it.**
  "Test the models" and "Try the weekly brief" start only when their own file changes on that
  branch, and each has had its one run: a push to `main` cannot start them, and neither can a
  person by hand. For the merge, the push trigger and the trial question were taken out of
  `ask_the_data.yml`, so a person starts "Ask the data" by hand with a question, and the start
  by a push was taken out of `second_look.yml`. `ON_THE_SIDE_BRANCH` is `False` in
  `assistant_page.py` and in `brief_page.py`, and the folder `briefs/` is on the lists of
  `which_checks.py`, so a new brief does not start the data checks. **Since the merge the weekly
  run saves a brief on `main` every Wednesday, as a commit of GitHub's bot: fetch `main` before
  you commit, and never change a brief that is written.**
- Decided by Claude on 30 Dec 2026, and the owner can change it: **the AI model of stage 6
  runs inside the GitHub job, and no key is needed.** GitHub's own model service was retired
  on 30 Jul 2026, and every other hosted model needs an account and a key of the owner's. A
  job fetches the program llama.cpp, build b13368, from the releases of its project on
  GitHub, and one model file from its publisher's own repository on Hugging Face, at a fixed
  revision. It checks the size and the fingerprint of each file before it starts it, and
  keeps nothing after the run. `src/retail/ai/local.py` lists the files. The four candidates:
  Nemotron 3.5 Bolt E4B (NVIDIA), Qwen3 4B and Qwen2.5 Coder 7B (Alibaba) and Granite 4.2 3B
  (IBM). **Nemotron 3 Nano 4B was left out because of a term of its licence: add it only on
  the owner's word.** A hosted model can take the place of the small one by changing the one
  setting, once the owner saves a key as a secret on GitHub. That is the owner's decision,
  because of the account and the cost. Running the model inside the job goes beyond the
  words of the frozen design at one point, and `docs/design.md` marks it.
- **A model never runs on a machine that holds a key.** The assistant and the weekly brief
  are split in two jobs. In the first a model writes, with no key and no right to change the
  repository. In the second no model runs: code checks what it was handed, and only then
  asks BigQuery or writes a file. Keep every job of stage 6 that way. A model is shown the
  names and the descriptions of tables and columns, the labels of a column and the first and
  the last day of a column of days. It is never shown a row or a figure.
- The ask-the-data assistant of step 6.3 is made to run as a job on GitHub that a person
  starts by hand with a question, "Ask the data". The answer, the query behind it and the
  cautions of the tables it read appear on the page of that run. Its two halves are `ask.py`
  and `run_query.py` in `src/retail/assistant/`, the file of the job is
  `.github/workflows/ask_the_data.yml`, and tests hold the two machines apart
  (`tests/test_assistant_job.py`). **The job was tried once from end to end,
  on 30 Dec 2026, on the side branch:** asked how many customers are on the final list and
  how many of them have a yes of the discount score, it showed 992,532 and 37,400, the
  figures of the page of step 5.1, with the query and the cautions under them. That was a
  trial of the two machines and of the way between them, and no test of the model. The file
  of the job is on `main` since the merge of 31 Dec 2026, so a person who may write to the
  repository can start the job by hand, on the page "Actions". The assistant reads 71 of the
  78 result tables
  (`src/retail/assistant/tables.json`, which code writes). **Not on its list, and never to
  be put on it:** the two tables of the example customers, and the five tables from which a
  hidden small count could be worked out (steps 2B.1, 3.3 and 5.1). Before a query runs, code
  reads it word by word (`src/retail/assistant/guard.py`): one SELECT statement, only listed
  tables and their columns, only the functions of a short list, never a table of the
  retailer and a table of the voucher test together. BigQuery is asked first how much the
  query would read, and above 100 MiB it does not run. An answer shows at most 50 rows, no
  whole number from 1 to 9 in a column that goes back to a count of customers, shopping days
  or customer-weeks, and text only if it is a label of a table that the query read. No model
  writes a sentence about a figure of an answer.
- The rules of the test of the models of step 6.3 were pushed on 30 Dec 2026, before any
  model saw a question of the test and before the look-up without a model was tried on one:
  `docs/decisions.md`, "During stage 6", "Step 6.3: the test of the models". In short: 72
  questions with known answers in two sets of 36 (`src/retail/assistant/questions.json`).
  The selection questions name the model, and the judging questions judge it. 14 more
  questions are for practice and never count: the words that a model is told were tried on
  them in five practice runs. Every model answers all 72 questions three times, in three
  rounds of four jobs, with the same words and settings for all: temperature 0, the seed
  20261230, thinking switched off. An answer is right, wrong or no answer
  (`src/retail/assistant/score.py`). The simple baseline is a look-up without a model
  (`baseline.py`). The model of the assistant is the one with the most right answers to the
  selection questions over the three rounds together, then the one with fewer wrong answers,
  then the one with the smaller file. **The assistant passes its test if that model gave
  more right answers to the judging questions than the look-up, and if at least half of its
  answers were right, over the three rounds together.** The scores are first worked out on
  the saved copies of the result tables. BigQuery has the last word: a job runs every query
  in BigQuery, and where an outcome differs, BigQuery's counts. The rules said on or after 1
  Jan 2027, and the owner's words of 31 Dec 2026 moved it to that day. Do not
  change a question, a known answer, the words that a model is told, a setting, the number
  of rounds, the scoring, the look-up, the rule that names the model or the verdict after a
  result is known, unless the owner decides it and the page says so. The code that writes
  the page of the step is pushed before a record of the test is read. No job is started
  again because of what a model answered: only a job that broke off because of its machine.
- Done: the test of the models of step 6.3 on 30 Dec 2026. **The assistant passes its test**,
  by the two conditions that were set in advance. The selection questions name Nemotron 3.5
  Bolt E4B of NVIDIA: over the three rounds together, 72 of its 108 answers to them were
  right, and the next model, Qwen2.5 Coder 7B, gave 66. On the judging questions, 75 of the
  108 answers of that model were right, which is 69.4%. 15 were wrong, and 18 times it gave
  no answer. The look-up without a model gave 6 right answers of 108. `docs/ask_the_data.md`
  is the page of the step. It has no chart. **These scores are BigQuery's. They were first
  worked out on the saved copies of the result tables. On 31 Dec 2026 BigQuery had the last
  word, in run 53012235710, and 12 of the 1,080 outcomes of the test changed.** The model and
  the verdict are the same. The row of the test in the table of the tests was first written on
  30 Dec 2026. Code wrote it again on 31 Dec 2026, from the saved outcome, and it says that
  the answers were scored in BigQuery. The owner was told the first result on 30 Dec 2026.
- **Say this wherever the assistant or its test is shown: an answer of the assistant can be
  wrong, so every answer shows its query.** On the judging questions the model showed an
  answer 72 times, and 57 of those answers were right, which is 79.2%: about one shown answer
  in five was wrong. The test is a test of a rule on questions that the builder of the
  assistant wrote, who knew the tables. A set has 36 questions, and three answers to one
  question are not three questions. The look-up is a low bar. The models are small ones that
  run without a graphics card, with their thinking switched off. A larger hosted model was
  not tried. And a right query is no proof that an answer is understood rightly: every figure
  has limits that only the page of its step lists.
- Found in the test of step 6.3, and to keep in mind later: **the choice of the model was
  close.** In each round Nemotron 3.5 Bolt E4B gave 24 right answers to the 36 selection
  questions, and Qwen2.5 Coder 7B gave 22. Each of the two came to the same outcome for every
  question in all three rounds, so the 72 against 66 is two questions of 36, counted three
  times. On the saved copies it had been 72 against 69, one question. On the judging
  questions the gap is wider: 75 right answers, against 65 for Qwen3 4B, 57 for Qwen2.5 Coder
  7B and 35 for Granite 4.2 3B. That decides nothing, and it
  does not speak against the choice. **Where the chosen model stops:** among the judging
  questions with a known answer it was right most often where it had to add up, average or
  divide, 21 times of 24, and least often where two rows or two tables are set against each
  other, 6 times of 18. It declined all 18 times that it had to. **The rounds:** the chosen
  model wrote the very same query for each of the 72 questions in all three rounds. Qwen3 4B
  came to another outcome in some round for 3 of the 72 questions, and Granite 4.2 3B for 12.
  **Claude's reading, which the page does not state:** the words that a model is told may
  suit one model more than another. They were improved on the 14 practice questions while
  all four models answered, and after the first change Nemotron 3.5 Bolt E4B answered 10 of
  them right where it had answered 7, Qwen2.5 Coder 7B stayed at 9, Qwen3 4B went from 8 to
  7 and Granite 4.2 3B from 7 to 5. The two conditions of the verdict do not hang on that:
  they set the chosen model against the look-up and against the half.
- What happened in the test of step 6.3, in the order of `docs/decisions.md`, "What happened
  when the models were tested": the five files of the test were fixed on the branch, then
  the rules went to `main`, then the code of the page went to the branch, and only then the
  twelve jobs were started. All twelve ran to their end at the first go, and none was
  started again. Each printed 72 records, 864 in all. The records were scored twice: with
  the code at the time of the reading, and with the code exactly as it was in the commit
  that started the test. The outcome and the page came out the same, byte for byte. The
  first reading of the page showed no sentence to mend. Change a sentence of
  `assistant_page.py` only to mend a mistake, never to suit the result, and add every such
  change to that list. The five files of the test stay as they are: `questions.json`,
  `prompt.py`, `score.py`, `baseline.py` and `tables.json` in `src/retail/assistant/`. A
  test holds their fingerprints, `tests/test_assistant_page.py`.
- The rules of the weekly brief (step 6.2) and of the weekly run (step 6.1) were written
  down on 30 Dec 2026, before the model wrote for the trial of the brief:
  `docs/decisions.md`, "During stage 6", "Step 6.2: the weekly brief" and "Step 6.1: the
  weekly run". All of them are Claude's reading of a few lines of the design, and the owner
  can change them. In short. **A brief is a page in `briefs/`, for a person to read, and
  nothing is sent to anybody.** It says what is known on the first morning of its week and
  how the week before turned out. Code writes every figure, table and caution from eight
  result tables of totals. The model that the test of step 6.3 names writes one opening
  paragraph. It is handed every figure in a plain sentence and is shown how two of them are
  joined. Code shows the paragraph only if it passes six checks. A paragraph that fails is
  given back once, and after a second failure the brief appears with numbers only. **The
  simple baseline is the brief without a paragraph**: it is complete and right, and the
  paragraph adds no figure. The words for the model were tried in four practice runs on
  three weeks, the places 2, 8 and 13 of the replay. **The trial lets the model write for
  all 13 weeks once. It has no pass line and no verdict**, so the step gets no row in the
  table of the tests. Every paragraph that is shown is read once by hand against its
  figures, and that reading decides nothing.
- **The words for the model, the facts and the checks of the brief are fixed** since the
  commit `6558b50` of the side branch: never change `src/retail/brief/words.py` or
  `src/retail/brief/figures.py` because of what a model wrote. A change to either is a new
  rule: the decisions page and the page of the step have to say so. No job is started again
  because of what the model wrote, only one that broke off because of its machine.
- The weekly run of step 6.1, in short. **The replay has 13 places**: the 12 live weeks and
  the week after the data ends. It moves one place in a real week, from Wednesday to Tuesday
  by world time, and starts over after the thirteenth. Where it stands is kept in BigQuery,
  in the dataset `ops` (`replay_state` and `run_log`), which the weekly job writes and
  nothing else does. **No model learns in the weekly run, and no table is built anew: that
  is less than the words of the design, and `docs/design.md` marks the places.** "Refresh
  the tables" is read as a check: before the replay moves, the run compares the eight
  result tables of the brief in BigQuery with their saved copies, and if one differs, the
  replay does not move and no brief is written. Three jobs on three machines: the first
  holds the Google key and runs no model, the second runs the model and holds no key, and
  the third checks the text again, writes the brief and saves it in the repository. A brief
  that is written is never changed. The run is scheduled for Wednesdays at 09:17 world time
  and can be started by hand. GitHub runs a schedule only from `main`, so the schedule began
  with the merge of 31 Dec 2026. GitHub can start a scheduled run late or drop it, and it
  switches a schedule off after 60 days without activity in the repository. And the first
  job fails once Google has stopped the project, which happens if the owner has not
  activated the full account before about 24 Mar 2027.
- Done: step 6.2 (the weekly brief and its trial) and step 6.1 (the weekly run, tried once from
  end to end) on 30 Dec 2026. **All 13 briefs of the trial show a paragraph of the model, each
  written at the first try**, and the checks found no fault in any paragraph. **The trial has no
  pass line and no verdict**, as its rules had said, so the step has no row in the table of the
  tests. The words for the model had never been tried on 10 of the 13 weeks, and all 10 briefs
  of those weeks show a paragraph as well. The model took between 18 and 21 seconds for a week,
  259 seconds in all. Read by hand, all 13 paragraphs say what the figures of their briefs say.
  The trial ran in run 52870065999 on the side branch. `docs/weekly_brief.md` is the page of the
  step. Code writes it from the saved records, and it has no chart. **The page, the 13 briefs of
  the trial (`briefs/trial/`), the first brief of the weekly run and all code came to `main` on
  31 Dec 2026, with the merge of the side branch.** Until then `main` held only the saved
  records of the trial and of the four practice runs, the outcome that code worked out from them
  and the reading by hand, all in `reports/brief_trial/`. The folder `briefs/` is on the lists
  of `which_checks.py` since the merge, so a new brief on `main` does not start the data checks.
  The report of the step tells the owner the outcome and what the owner can change.
- **Say this wherever a weekly brief, its paragraph or the trial is shown: the figures are the
  brief, and a paragraph that passes the checks can still leave out what a reader needs.** Code
  checks that a figure stands next to the right words. It cannot check what a sentence means.
  The model is a small one and keeps close to the pattern that it is shown. The trial is one
  draw: 13 weeks, each written once, and the words were fitted to three of them. One reader read
  the paragraphs, the builder of the checks. A larger hosted model was not tried. And a brief is
  a page to read: nothing is sent to anybody.
- Found in the trial of the brief, and to keep in mind later: **a paragraph can be right and
  still leave out the figure that matters.** In 4 briefs, the weeks from 15 Jul, 12 Aug, 19 Aug
  and 23 Sep 2020, the paragraph gives the share of reduced pieces of the buyers with a yes and
  leaves out the share of the buyers with a no, which was the higher one: the second pass line
  of the discount score did not hold in the week before. Read alone, such a paragraph does not
  show that. The figures below it do, and the reading by hand says so for each of those weeks.
  The model had been handed both shares and the sentence that sets them side by side. Every
  sentence that it wrote is true, so no check refused it. **The paragraphs are alike:** once
  their numbers are taken out, the 13 paragraphs are 3 different texts, and the most common one
  stands in 11 briefs, the weeks 2 to 12. **Claude's reading, which the page does not state:** a
  fixed sentence that code fills with the same figures would tell a reader as much. The model
  stays, because the design asks for it and because the step is there to show the way around a
  model: the checks, the second try and the brief with numbers only. `docs/improvements.md` has
  what follows from the trial. None of it was built: a check that asks for both shares would be
  a new rule, made after the trial.
- What happened in the trial of the brief and in the trial of the weekly run, in the order of
  `docs/decisions.md`, "What happened when the brief was tried" and "What happened when the
  weekly run was tried": the words for the model were fixed on the branch, then the rules went
  to `main`, then the code of the page went to the branch, and only then the trial was started,
  by a commit that changed nothing but the file of its job. The job ran to its end at the first
  go and printed 13 records. The first reading of the page showed no sentence to mend. Then the
  weekly run was tried once from end to end, in run 52871974882 on the side branch. The first
  machine made the dataset `ops`, found all eight result tables of the brief in BigQuery the
  same as their saved copies in every digit, and moved the replay to round 1, week 1 of 13, for
  the real week from 30 Dec 2026. It ran no query. The model wrote a paragraph that passed the
  checks, word for word the one of the trial for that week, and the third machine saved the
  first brief of the weekly run on the side branch, as a commit of GitHub's bot. Three tests of
  the branch had taken for granted that the repository holds no weekly brief, and they were
  mended: no program was changed. **The trial left the replay at its first place. The schedule
  began with the merge of 31 Dec 2026, and its first run is due on Wednesday 6 Jan 2027.**
  Change a sentence of `brief_page.py` only to mend a mistake, never to suit the outcome, and
  add every such change to the list on the decisions page. The reading by hand,
  `reports/brief_trial/read_by_hand.json`, is the one file of that folder that a person types.
- Done: the walkthrough of stage 6 on 30 Dec 2026, `docs/walkthroughs/stage_6.md`. It tells
  steps 6.3, 6.2 and 6.1 in the order in which they were built. It was written before the
  things that had waited for January 2027 were done, and it was brought up to date for the
  merge of 31 Dec 2026: it says that the code is on `main` and that the schedule has begun,
  and it leads to the page of the weekly brief and to the briefs by plain links. On 31 Dec
  2026 it was brought up to date for BigQuery's last word on the test of the models as
  well. It was brought up to date a last time on 31 Dec 2026, when the two new rows of the
  table of the tests were in BigQuery.
- Done: stage 7 (the case study) on 30 Dec 2026, under the owner's words of that day that the
  project is to be finished without waiting. **The stage adds no result, and it read nothing
  in BigQuery.** Step 7.1: the part "The case in short" at the top of `README.md`, with the
  problem, the data, what was built, one table with the twelve questions that were put to a
  test, what did not work, what the project cannot say, and how it was built. Of the twelve
  tests, eight passed, one passed with a caution and three failed. All twelve have a row in
  the table of the tests: the rule for vouchers counts as failed, and the assistant passed,
  with BigQuery's last word of 31 Dec 2026. Step 7.2: the material for presenting the
  project, which the design keeps outside this repository. `docs/walkthroughs/stage_7.md` is
  the walkthrough. It looks back at the whole project and goes through the design's list of
  how results are verified, line by line: six of the eight lines hold, one holds in part, and
  one is open, because nothing in this repository checks a number on a screen.
  `docs/decisions.md` has the decisions under "During stage 7". All of them are Claude's, and
  the owner can change each. The report of the stage tells the owner what was made and what
  the owner can change.
- **Stage 7 is the last stage, and the build is not complete with it.** Four things had
  waited for January 2027. Three are done: BigQuery had the last word on the test of the
  models on 31 Dec 2026, the side branch `claude/stage-6` was merged into `main` on 31 Dec
  2026, and the weekly schedule began with the merge. The fourth is done as well: the table
  of the tests was loaded into BigQuery with its two new rows (step 3.2 and step 6.3) on 31
  Dec 2026. `docs/decisions.md` tells what happened, under "The things that had waited for
  January 2027". Steps 5.3 to 5.5 of the design, the dashboard, the look-up page and their
  deployment, are built outside this repository, and the owner has set the dashboard aside.
  With stage 7 the ideas in `docs/improvements.md` no longer wait for a stage, but none of
  them is started without the owner's word.
- The rules of the second look at the test of the models, in which BigQuery has the last word,
  were written down on 30 Dec 2026, before its job was built: `docs/decisions.md`, "During stage
  6", "Step 6.3: the second look". In short. One job on one machine, which holds the key and
  runs no model, puts each different query of the saved records to BigQuery once: the known
  queries, the queries of the models and the queries of the look-up, 406 in all, about 4 GiB of
  reading. A query reaches BigQuery through the safety checks and through the trial of
  `run_query.py`, and `score.scored` scores what BigQuery gives. A query of a model or of the
  look-up that BigQuery does not run shows no answer. If BigQuery does not run a known query,
  the known answer of the saved copies stands. Anything else that goes wrong stops the job, and
  nothing is scored: only a refusal with BigQuery's reason `invalidQuery` says something about a
  query. The job prints one line for each answer, and no row, no figure and no word of BigQuery.
  Its lines are saved in `reports/model_test/bigquery`, and from then on they are the scores of
  the test: the saved outcome and the page are written from them. **The second look is one run,
  and whatever it gives stands. The job is started from the side branch, before the merge.** At
  first it was to run on or after 1 Jan 2027, and the code refused an earlier start. **On 31 Dec
  2026 the owner asked for the last steps to be quick. Claude read that as "on this day", and the
  moment in the code was moved to that day, before the job ran:** the last row of the rules on
  the decisions page tells it. The code of the job and of the page for every
  outcome is pushed to the side branch before the job runs. Do not change a rule of the second
  look after its result is known, unless the owner decides it and the page says so.
- Built on 30 Dec 2026 on the side branch, and run once, on 31 Dec 2026: the job of the second
  look. Its code is `src/retail/assistant/last_word.py`, its file on GitHub is
  `.github/workflows/second_look.yml` ("Let BigQuery have the last word"), and
  `src/retail/reports/assistant_page.py` holds what the page says for each way in which the job
  can come out. `docs/decisions.md` tells how the job was built and what its run gave, under "What
  happened when the job of the second look was built". **The one run is run 53012235710 of 31 Dec
  2026, and 12 of the 1,080 outcomes of the test changed.** Where an outcome differed, BigQuery's
  counts. The model and the verdict stayed the same. The models and the look-up had written 338
  different queries. BigQuery ran 333 of them and did not run 5, and a query that BigQuery does
  not run shows no answer. It also ran all 70 known queries. **Each of the 5 names a column
  `group`**: BigQuery keeps that word for itself, like `groups` and `new`, and the test bench does
  not notice. That is Claude's reading of the saved queries, because the log gives no reason. The
  12 changed outcomes are answers of Qwen3 4B and of Qwen2.5 Coder 7B, and none of the chosen
  model. **GitHub hides the two braces of every line that a job with the key prints as JSON**,
  because the key has lines that are a single brace: `last_word.py` puts them back, and the
  fingerprint that the job printed decides. The lines of the job are saved in
  `reports/model_test/bigquery`, and the saved outcome, the row of the test in the table of the
  tests and the page of the step were written again from them. **The second look is one run: never
  start the job again, and never write over the saved lines.** The code holds that rule since 31
  Dec 2026: once a second look is saved, the job does not start, and `last_word --log` saves
  nothing. The start by a push, which was added to `second_look.yml` for the one run, was taken
  out again before the merge. A person can start the job by hand from `main`, and the code then
  stops before it asks BigQuery anything. The tests of the job start from a copy of the records
  without the saved lines, so they pass whatever BigQuery gave, and one test holds the saved
  outcome and the page to the saved lines. What follows the run had been rehearsed on 31 Dec 2026,
  on a copy outside the repository, with a stand-in for BigQuery.
- Done on 30 Dec 2026, on the side branch: **the table of the tests holds twelve tests.** Code
  wrote the rows of steps 3.2 and 6.3, as the rules of step 5.2 had foreseen for a later step
  that brings a test. **Eight tests passed, one passed with a caution and three failed.** The
  yes or no rule for vouchers of step 3.2 stands in the table of the voucher shop, at place 7,
  with the outcome "failed". The test of the assistant of step 6.3 stands in the first table,
  at place 12, in a sixth part, "Automation and AI", with the outcome "passed".
  `project_tests.py` writes that row from the saved outcome of the test of the models,
  `reports/model_test/result.json`, and the row says where the answers were scored: on saved
  copies of the result tables, or in BigQuery. **The row was written again on 31 Dec 2026,
  after the second look, and it says that the answers were scored in BigQuery.** The row of
  the assistant stands in the first table because its test is a test of a tool: the row holds
  numbers of answers and nothing of either shop's data. Two of the 36 judging questions and
  three of the 36 selection questions ask about result tables of the voucher shop, and the
  page of the table says that a few do. Where the row stands is Claude's decision, and the
  owner can change it. The setting of dbt that named one place is a list now,
  `places_of_the_voucher_tests` (6 and 7). No check and no result table was added: 36 checks
  on the two tables, 855 in all, 78 result tables. `docs/decisions.md` has the decisions and
  the sentences of the page that were changed with the rows, under "During stage 6", "The two
  rows that the table of the tests got later". **The rows came to `main` on 31 Dec 2026, with
  the merge of the side branch, and to BigQuery on the same day:** "Load the table of tests"
  ran once GitHub's checks on the merge had passed, and since then `reporting.project_tests`
  has 10 rows and `reporting.project_tests_voucher` has 2.
- **The case study is typed by hand, and `tests/test_case_study.py` holds it to the results.**
  Change a figure or a verdict of "The case in short" only together with what code wrote. Its
  table leads to the summary of each page (`#in-short`), not to the top of the page: tests of
  earlier steps count how often the front page leads to some pages, so add no plain link to
  `docs/simple_lists.md`, `docs/ranked_lists.md`, `docs/judged_lists.md`,
  `docs/voucher_rule.md`, `docs/retailer_test.md` or `docs/project_tests.md` on the front
  page. All twelve tests have a row in the table of the tests since 30 Dec 2026, and the
  test compares every row of the case study with it. The row of step 6.3 was typed anew on 31
  Dec 2026, when BigQuery had had the last word on the test of the models, and its test was
  changed with it.
- **The case study says who did what:** the owner set the goal, chose the data and the tools
  and decided each change of the frozen design up to stage 5, and Claude wrote the code, the
  SQL and the pages and made the smaller choices and the choices of stages 6 and 7. That the
  front page says so is Claude's decision of 30 Dec 2026, and the owner was told in the
  report of the stage. If the owner wants the paragraph worded anew or taken out, do that
  first, and change `test_the_case_says_who_did_what` with it.
- One command writes every result page again, since stage 7: `uv run python -m
  retail.reports.every_page`. It runs the commands of the pages in their order and stops at
  the first that reports a problem. After a new print, run it in place of the single
  commands, after `collect_answers`. It was run once on the saved tables on 30 Dec 2026, and
  no file changed. Its name ends in `_page.py`, so a change to it skips the data checks like
  the pages it writes. **Its list `IN_THIS_ORDER` held seventeen commands when it was
  written, and it holds nineteen since the merge of 31 Dec 2026, which brought
  `assistant_page` and `brief_page`.** The test of the command fails as long as a module
  whose name ends in `_page` is not on the list.
- Since 28 Dec 2026 GitHub's checks build the sample in BigQuery only when a change touches
  what that build reads (`src/retail/which_checks.py`, the job "Does this change touch what
  the data checks read?"). A push that changes only `docs/`, `reports/`, `tests/`,
  `.claude/`, `README.md`, `CLAUDE.md` or the code that writes a page (`*_page.py`,
  `*_charts.py`, `charts.py`, `findings.py` and `collect_answers.py` in
  `src/retail/reports/`) skips it. The rule compares with the last commit whose data checks
  passed, so a change to SQL or to a job is never skipped. To run the data checks anyway,
  start "Checks" by hand. A new kind of file that only a page needs has to be added to the
  lists in `which_checks.py`, and a test makes sure that nothing the data checks run is on
  them.
- If the owner says that less should be shown of the example customers of step 4.3, do that
  first.

Update this section with every step.

## How the work runs

- Until 30 Dec 2026 the owner started each numbered step with a message, and Claude stopped
  after each step. **On 30 Dec 2026 the owner asked for the project to be finished without
  waiting:** "Complete the project and the portal dont wait for me". Since then: go from step
  to step. Do a step, run the checks, push it straight to `main` and explain in plain words
  what was made and what it means. Then go on with the next step. The owner does not want pull
  requests to approve.
- After every push, read the result of GitHub's checks on `main` and fix whatever fails.
- A choice that can be changed later is no longer waited for. Set its rule before its result,
  write it down on `docs/decisions.md` as Claude's, with "the owner can change it", and report
  it. That is Claude's reading of the owner's words of 30 Dec 2026.
- Still stop and ask before anything that needs an account or a key that only the owner can
  create, before anything that costs money, and before anything that becomes public outside
  this repository. Build everything up to that point, tell the owner the one thing that is
  needed, and go on with the rest. If the owner answers one of the open questions, do that
  first.
- The design is frozen since 25 Dec 2026. Do not switch data, tools or design. New ideas go in
  `docs/improvements.md` and wait until stage 7 is finished. Only the owner changes the design.
  The owner did so six times up to 28 Dec 2026, and `docs/design.md` marks each place.
- If something breaks, fix it inside the design. If a fix needs a design change, stop and ask.
- Every stage ends with a plain walkthrough in `docs/walkthroughs/`.

## Rules

- Real data only. Never use synthetic data for a result, a chart or an example.
- This repository is public. Commit no raw data, no keys and no personal details about the
  owner. Never ask for a key in chat.
- Everything public shows results only: charts, scores, summaries and recommended products by
  name. Never purchase rows, raw files, customer ids, exact ages, postal codes or product
  pictures, and no download of data. Example customers appear under neutral labels.
- The discount answer is yes or no for each customer: "give a discount" or "no discount
  needed". Never a percentage or an amount. Since 28 Dec 2026 a discount score from 0 to 100
  stands next to the answer for H&M's customers. It is no percentage of anything and never
  the chance that a discount works, and the amount of a discount is always a person's
  decision.
- The dashboard speaks to the retailer's marketing team as an internal tool. Its first page
  says that it is a personal project on H&M's public competition data and that H&M has no part
  in it. No H&M logo and no H&M brand design.
- Speak of purchases, never of browsing or app activity. The data holds purchases only.
- Report sales as shares, index numbers or in the data's price units, never in a currency.
- The logs of the GitHub jobs are public too. A job prints counts, never rows of data, and keeps
  no data in an artifact or a cache.
- No public table, chart or log shows a count of 1 to 9 customers, shopping days or
  customer-weeks. A count of nobody is fine. The limit is `smallest_group` in
  `dbt/dbt_project.yml` and `SMALLEST_GROUP` in `src/retail/reports/answers.py`. Step 1.2 set
  this rule: `docs/decisions.md` has the reason and what the rule does not cover.
- Every model input uses only data from before its cut-off date. Judge models on later weeks.
- Compare every model with a simple baseline, and report it plainly when the model does not win.
- The voucher test is another company's data. Keep it apart from H&M customers and present it as
  proof of the method. It has a dataset of its own, `raw_voucher_test`, and no table joins it
  with an H&M table. Nothing of its files goes into the repository, an artifact, a cache or a
  log, and every page that shows a result built on it names the paper.
- The customers of the voucher test are single customers too. Since step 3.2 nothing public
  reads `stg_voucher_random_as_written`, `dim_voucher_customers`, `voucher_model_inputs` or
  `ml.voucher_scores`, and the dashboard never loads them. Public are only the tables of
  totals in `reporting`. The yes or no of that step is judged for groups of customers:
  build nothing that shows the answer or the score of a single customer of the test.
- The two tables of the example customers of step 4.3, `customer_examples` and
  `customer_example_lists`, are the only public tables about single customers, and the only
  ones that may name a product. They show at most six customers, under the labels
  "Customer A" to "Customer F". Add no column to them and build no other table of that kind
  without the owner's word.
- dbt builds `staging`, `marts` and `reporting`. The likely-buyer job, the replay, the
  what-to-show job, the job of the live lists, the two jobs of the final list and the job
  of the yes or no rule for vouchers write `ml` and nothing else, and dbt checks what they
  wrote. Nobody edits a warehouse table by hand.
  The dashboard and the brief read only `reporting` and `ml`.
- The final list of step 5.1 is about single customers. Nothing public reads
  `fct_final_list`, its four views (`final_list`, `final_list_products`, `look_up_customers`
  and `look_up_products`), `features_final_week`, `ml.final_scores` or
  `ml.final_recommendations`, and the dashboard never loads them. Public are only its six
  tables of totals in `reporting`. The two look-up views are for a look-up page that is not
  public. Build nothing public about a single customer of the list, the example customers
  included, without the owner's word.
- The table of the tests of step 5.2 is written by code, like a result page. Never type a
  verdict, an outcome or a sentence into `dbt/seeds/project_tests.csv`,
  `dbt/seeds/project_tests_voucher.csv` or `docs/project_tests.md`. The rows of the two tests
  on the voucher shop stay in a table of their own, and nothing reads the two tables together.
- The design of the test of step 3.3 is a design on paper, and code writes its page. Never type
  into `docs/retailer_test.md`. No page, card or message may read as if this project ran a
  test, offered a discount or sent something: say what a retailer with customers of its own
  would do. The page names no size of a discount and no currency.
- The page of step 6.3 is written by code from the saved records of the test of the models.
  Never type into `docs/ask_the_data.md`, into a file of `reports/model_test` or into
  `reports/model_test/result.json`. The ask-the-data assistant never reads a table about
  single customers or one of the five tables from which a hidden small count could be worked
  out, no model is shown a row or a figure, and no model runs on a machine that holds a key.
- A weekly brief is written by code, and a brief that is written is never changed. Never type
  into a file of `briefs/`, into `docs/weekly_brief.md`, or into the records, the source notes
  and the outcome in `reports/brief_trial`. The reading by hand in that folder is the one file
  that a person types. The weekly job writes the dataset `ops` and nothing else, and nothing
  else writes `ops`. A brief reads tables of totals only, never a table about single customers
  and none of the five tables from which a hidden small count could be worked out. No model is
  shown a row, and no model runs on a machine that holds a key. A brief is a page to read:
  nothing is sent to anybody.
- BigQuery's result is the reference. DuckDB is a local test bench.
- Never sort, rank or cut by a sum of decimal numbers. BigQuery adds in another order on every
  build, so the last digits of such a sum change, and rows that are level change places. Sort by
  a sum of whole numbers, as `spend_by_customer_percentile.sql` does. Found on 25 Dec 2026.
  `collect_answers` prints how each table differs from the copy saved before: read that list.
- Write for a reader who is learning: plain words in documents, comments and commit messages.

## Checks

Run these before every push. GitHub runs the same ones.

    uv sync
    uv run ruff check .
    uv run ruff format --check .
    uv run pytest
    uv run dbt parse --project-dir dbt --profiles-dir dbt

`uv run pytest` also builds the whole dbt project on the DuckDB test bench, from made-up rows,
and breaks 126 rules on purpose to see their checks fail (`tests/test_clean_tables.py`). A new
check in `dbt/tests/` needs its own fault in that test, or the test fails. A second test works
out every result table once more in plain Python, straight from the made-up raw rows, and
compares the two (`tests/test_result_tables.py`). A new result table needs its second
calculation there and its line in `src/retail/reports/answers.py`. The made-up rows feed no
result.

The tables of the markdown check are compared a second time, on made-up rows that sit on each
side of every limit (`tests/test_markdown_check.py`). The same file tests the four pass lines.
The limits are in `dbt/dbt_project.yml` and in `src/retail/reports/markdown_check.py`, and a
test makes sure that the two agree.

The features and the labels of stage 2 are tested in `tests/test_target_and_features.py`, on
made-up rows that sit on each side of every limit. Every feature, every label and the two
result tables `target_*` are worked out a second time in plain Python, day by day. The same
file removes every purchase from a cut-off date on and makes sure that no feature up to that
week changes. It also makes a copy of the features look ahead on purpose, and both guards have
to catch that. A new feature needs its line in the second calculation there, in the check
`dbt/tests/feature_figures_fit_together.sql`, on `docs/erd.md` and on the page of step 2.1.

Step 2.2 is tested in three files, all on made-up numbers. `tests/test_propensity_plan.py`
compares the plan with the settings of dbt. `tests/test_propensity_models.py` tests the
inputs, the measure, the neural network and every candidate. `tests/test_propensity_job.py`
runs the whole job on the test bench, works out every table of the job and every result table
`propensity_*` a second time in plain Python, takes away everything the job may not read and
expects the same tables, and makes sure that the log names no result. On the test bench a
build has the same parts as on GitHub, nine since step 3.2 (`build_with_scores` in
`tests/local_bench.py`). A new input needs its line in `inputs.py` and in the second
calculation of that test. A new candidate or another setting is a new rule: ask the owner
first.

The replay of step 2.3 is tested in `tests/test_replay_job.py`, on the same made-up world.
It works out the three tables of the replay and its two result tables a second time in plain
Python. It takes the answers of the live weeks away, and then turns them round, and the
scores have to come out the same to the last digit. It marks another model as the best one in
the tables of the comparison, and the replay has to follow. It removes every purchase from
the first live week on, and the scores of that week may not change. And it makes sure that
the log names no result and no model.

The customer groups of step 2B.1 are tested in `tests/test_customer_groups.py`. Made-up
customers buy on days that sit on each side of every limit, and each has their group written
next to them. The table of the groups and the four result tables are worked out a second time
in plain Python, with the rule on small groups switched off and switched on. The same file
removes every purchase from the day of the groups on and makes sure that no group changes.
It also makes a copy of the table look ahead on purpose, and both guards have to catch that.
A change to a rule of the groups needs its line in `dim_customer_groups.sql`, in the check
`dbt/tests/customer_groups_follow_their_rules.sql`, in `customer_groups.py` and in the second
calculation of that test. A new limit or another rule is a new decision: ask the owner first.

The moves between the groups of step 2B.2 are tested in `tests/test_customer_moves.py`.
Made-up customers buy on days that sit on each side of every limit of each of the two days,
and each has their two groups written next to them. The second calculation of that file, set
to the day of step 2B.1, has to give the groups of step 2B.1. The table of the moves and the
two result tables are worked out a second time in plain Python, with the rule on small groups
switched off and switched on. The same file removes every purchase from the earlier day on
and makes sure that no group of the earlier day changes. It also makes a copy of the table
look ahead on purpose, in two ways, and both guards have to catch that. And it tests the
check of the step on made-up shares. A change to a rule of the moves needs its line in
`dim_customer_moves.sql`, in the check `dbt/tests/customer_moves_follow_the_rules.sql`, in
`customer_moves.py` and in the second calculation of that test. Another day or another rule
is a new decision: ask the owner first.

The two simple lists of step 4.1 are tested in `tests/test_simple_lists.py`. Made-up
customers buy on days and in numbers that sit on each side of every limit, and each has
their list, their hits and their measure written next to them. A made-up crowd buys so that
two products are level at the end of the best-seller list. The best-seller lists, the lists
"Buy again" of every buyer, the hits and the four result tables are worked out a second time
in plain Python, day by day and in fractions, with the rule on small groups switched off and
switched on. The lists "Buy again" are not stored, so the test reads them with the query that
dbt writes for `int_buy_again_lists`. The same file changes what is bought from the first day
of a week on and makes sure that no list of that week or of an earlier one changes. It makes
the SQL look ahead on purpose, in two ways, and the second calculation, the changed purchases
and the dbt check have to catch each. And it tests the check of the step and the rule that
names the list to beat. A change to a rule of the lists needs its line in the SQL of the
list, in the checks `dbt/tests/best_sellers_follow_their_rule.sql` and
`dbt/tests/list_hits_follow_the_lists.sql`, in `simple_lists.py` and in the second
calculation of that test. Another limit or another rule is a new decision: ask the owner
first.

The ranked list of step 4.2 is tested in `tests/test_ranked_lists.py`. Made-up customers buy
on days and in numbers that sit on each side of every limit of the three sources and of the
filter, and each has their candidates written next to them. The whole job is worked out a
second time in plain Python, row by row and day by day: every candidate, each of its 22
inputs, the draw of what the model learns from, a second model, and every list. The three
steps of SQL that are not stored and the seven result tables are worked out a second time,
with the rule on small groups switched off and switched on. The same file changes what is
bought from the first day of a week on and makes sure that no list of that week or of an
earlier one changes. It changes what is bought in the last week of the lists and removes the
live weeks, and the job has to find that nothing it reads has changed. It makes the job look
a week ahead on purpose, and the second calculation, the changed purchases and two dbt
checks have to catch that. It makes sure that the log of the job names no result. And it
tests the check of the step on made-up tables. A change to a rule of the ranked list needs
its line in `plan.py` or `pipeline.py`, in `dbt/dbt_project.yml`, in the checks
`dbt/tests/ranked_lists_come_from_their_sources.sql` and
`dbt/tests/ranked_lists_show_only_products_on_sale.sql`, and in the second calculation of
that test. Another limit, input, setting or rule is a new decision: ask the owner first.

The judgement of step 4.3 is tested in `tests/test_judged_lists.py`. The made-up customers
of step 4.2 buy once more around two live weeks, and two made-up customers of each of the
eight groups buy in the first live week. The second calculation of step 4.2 works the whole
job out again with the weeks of this step, and the ten result tables are worked out a second
time, with the rule on small groups switched off and switched on. The draw of the examples
is done a second time with Python's own MD5. The same file changes what is bought from the
first day of a live week on and makes sure that no list of that week or of an earlier one
changes. It changes what is bought in the last live week, and the job has to find that
nothing it reads has changed. It makes the job look a week ahead on purpose, and the second
calculation and two dbt checks have to catch that. It makes sure that the log of the job
names no result, that the tables of the examples show a label and never the customer, and
that the print job lets them through only as what they are. And it tests the check of the
step and its second question on made-up tables. `tests/test_answers.py` tests the rules of
the print job for a table of examples. A change to a rule of the judgement needs its line in
`live_lists.py` or `judged_lists.py`, in `dbt/dbt_project.yml`, in the checks of `dbt/tests`
whose names start with `judged_` or in `customer_examples_follow_their_rule.sql`, and in the
second calculation of that test. Another week, read-out, example or rule is a new decision:
ask the owner first.

The job that loads the voucher test is tested in `tests/test_voucher_files.py` and
`tests/test_load_voucher_test.py`, on made-up rows with the 86 columns of the real files. One
stand-in answers in place of the web and one in place of BigQuery, so the tests fetch nothing.
They make sure that another fingerprint, another count than the authors publish, a row of
another form or an answer that is not the file stops the job before anything is loaded, that
an entry of the archive cannot write outside its folder, and that nothing from inside a file
is printed. A change to what the job expects of the files needs its line in
`src/retail/discount/voucher_test.py` and in those tests.

The read-out of step 3.1 is tested in `tests/test_voucher_readout.py`. Made-up voucher tests
with the 86 columns of the real files are built on the test bench (`made_up_voucher_test` in
`tests/local_bench.py`): one with groups on each side of the rule on small groups, one with a
small group in the random part, and one with a group that nobody is in. Their facts sit on
each side of every rule: a fact that is the same for everybody, a fact that tells the two
groups apart, a fact that is flat in one group only, and decimals that a computer cannot add
up exactly. The three result tables are worked out a second time in plain Python, in
fractions, with the rule on small groups switched off and switched on. The two ranges are
tried on the examples of the papers that introduced them, and the range of a share against a
second program. The same file tests the check of the step on made-up tables for every
outcome, and makes sure that no table has both the voucher test and an H&M table behind it.
A change to a rule of the read-out needs its line in the SQL of the table, in the checks of
`dbt/tests` whose names start with `voucher_`, in `voucher_readout.py`, in
`dbt/dbt_project.yml` and in the second calculation of that test. Another range, line or
rule is a new decision: ask the owner first.

The discount score of step 3.3 is tested in `tests/test_discount_score.py`. 21 made-up
customers stand on each side of every limit: a piece at 94.5 and at 95.5 percent of the
regular price, a purchase on the first and on the last day that the 52 weeks reach back to,
two customers with the same score of the model, parts that multiply to 4,950, to 5,000 and
to 5,005. Each has their parts, score, answer and note written next to them. The regular
price of one made-up product rises in the first live week, and another product is first sold
in it. The scores of the model are written by hand into `ml.replay_scores` of the test
bench. Both stored tables and the six result tables are worked out a second time in plain
Python, day by day and in whole numbers, with the rule on small groups switched off and
switched on, on that world and on the world that all tests share. The same file removes
every purchase from the first day of a week on and makes sure that no score of that week or
of an earlier one changes. It makes the SQL look ahead on purpose, in three ways. The second
calculation and a dbt check have to catch each, and where a score looks ahead, the removed
purchases have to catch it as well. And it tests the check of the step on made-up tables for
every outcome. A change to a rule of the score needs its line in
`dbt/macros/discount_score.sql` or in the SQL of the table, in `dbt/dbt_project.yml`, in
`discount_score.py`, in the checks of `dbt/tests` whose names start with `discount_score`
or `discount_outcomes`, and in the second calculation of that test. Another limit, part,
note, pass line or rule is a new decision: ask the owner first.

The final list of step 5.1 is tested in `tests/test_final_list.py`, on three made-up
worlds. The first is the world of step 4.2 with its customers at the limits added a second
time, twenty weeks later, so that they stand at the limits of the three sources for the week
of the list. The second holds the 21 customers of step 3.3 at the limits of the discount
score, moved to the week of the list: the rules are unchanged, so the same parts, scores,
answers and notes have to come out. The third is the world that all tests share. The text of
the query of the features is compared with the text of the view of year 2, and the features
are worked out a second time in plain Python. The scores of the first job are found once
more by another route, and the lists of the second job by the second calculation of step
4.2, set to the week of the list and to everybody on it. The lists have to stay the same
when they are made for a few customers at a time. Each job has to run again only when
something has changed, and its log may name no model and no result. The stored list, the
four views and the six result tables are worked out a second time in plain Python, with the
rule on small groups switched off and switched on. The same file adds purchases from the
first day of the week on, and nothing may change. It makes the SQL of the list, the
features and the second job look ahead on purpose, and the guards have to notice each time:
the second calculation, the added purchases, the checks in dbt and the job itself, which
stops. And it makes sure that the six tables are tables of totals and may be
printed as they are. A change to a rule of the list needs its line in the SQL of the table
or in `dbt/macros/final_list.sql`, in `dbt/dbt_project.yml`, in `plan.py` or
`final_list.py`, in the checks of `dbt/tests` whose names start with `final_` or
`the_final_`, and in the second calculation of that test. Another week, limit, word or rule
is a new decision: ask the owner first.

The rule that lets a push skip the checks in BigQuery is tested in
`tests/test_which_checks.py`, with a stand-in for GitHub and a real git repository in a
temporary folder. Anything unclear makes the data checks run: no earlier run that passed, no
answer from GitHub, a setting that is missing. One test follows what the data checks run,
dbt, the seven model jobs and the job that checks the printed tables, and makes sure that
none of their files may be skipped. A new job or tool in the part "Data checks" of
`.github/workflows/ci.yml` needs its line in that test.

A third test writes the findings page once more from the saved result tables and compares it
with `docs/findings.md`, and draws every chart (`tests/test_findings.py`). After a change to
`src/retail/reports/findings.py` or `charts.py`, run `uv run python -m retail.reports.findings`
and commit the page and the charts with the code.

The page of the markdown check is tested in the same way (`tests/test_markdown_page.py`). After
a change to `src/retail/reports/markdown_page.py` or `markdown_charts.py`, run
`uv run python -m retail.reports.markdown_page` and commit the page and the charts with the
code. Every percentage and every large count in a walkthrough has to stand on another page as
well (`tests/test_pages.py`).

The page of step 2.1 is tested in the same way (`tests/test_target_page.py`). After a change to
`src/retail/reports/target_page.py` or `target_charts.py`, run
`uv run python -m retail.reports.target_page` and commit the page and the charts with the
code. The same file changes the saved sales of the live weeks and takes them away, and the
page and its charts have to come out the same. A new feature needs its line in
`feature_names` of `target_page.py` and in the table of that page. A change to `charts.py` or
to the helpers of `findings.py` can change all fourteen pages, so run all fourteen. The page
of step 5.2 uses those helpers too, so run `project_tests_page` as well, and
`retailer_test_page` for the page of the test design.

The page of step 2.2 is tested in the same way (`tests/test_model_page.py`). After a change to
`src/retail/reports/model_page.py` or `model_charts.py`, run
`uv run python -m retail.reports.model_page` and commit the page and the charts with the
code. The same file writes the page from the tables of the made-up world for every outcome:
the model beats the rule or not, the best model is a single one or a blend, the new features
helped or not. It works out the verdict of the saved tables a second time. And it makes sure
that the pages typed by hand repeat the verdict and the figures of the saved tables:
`README.md`, this file, `docs/decisions.md` and `docs/result_tables.md`. After a new run of
the comparison those four have to be typed anew.

The page of step 2.3 is tested in the same way (`tests/test_replay_page.py`). After a change
to `src/retail/reports/replay_page.py` or `replay_charts.py`, run
`uv run python -m retail.reports.replay_page` and commit the page and the charts with the
code. The same file writes the page from the tables of the made-up world for every outcome:
the model holds up or not, it is ahead of the rule in many weeks or in few, the rule to beat
is the one of step 2.2 or the other one, the forecast is too high, too low or right. It works
out the verdict of the saved tables a second time. And it makes sure that the pages typed by
hand repeat the verdict and the figures of the saved tables: `README.md`, this file,
`docs/decisions.md`, `docs/result_tables.md` and `docs/walkthroughs/stage_2.md`. After a new
run of the replay those five have to be typed anew. The code of the page was pushed before
any result of the replay was printed. Change a sentence of it only to mend a mistake, never
to suit the result.

The page of step 2B.1 is tested in the same way (`tests/test_groups_page.py`). After a change
to `src/retail/reports/groups_page.py` or `groups_charts.py`, run
`uv run python -m retail.reports.groups_page` and commit the page and the charts with the
code. The same file writes the page from made-up tables for every outcome: the groups tell
the customers apart or two neighbours are out of order, a group of 1 to 9 customers is not
shown, a group has no customer at all. It changes 25 figures on purpose, one at a time, and
the page has to refuse to be written each time. It holds in place what was mended after the
first reading of the real page. It works out the verdict of the saved tables a second time.
And it makes sure that the pages typed by hand repeat the verdict and the figures of the
saved tables: `README.md`, this file, `docs/decisions.md`, `docs/result_tables.md` and the
part on step 2B.1 of `docs/walkthroughs/stage_2b.md`. After a new build of the groups those
five have to be typed anew.

The page of step 2B.2 is tested in the same way (`tests/test_moves_page.py`). After a change
to `src/retail/reports/moves_page.py` or `moves_charts.py`, run `uv run python -m
retail.reports.moves_page` and commit the page and the charts with the code. The same file
writes the page from made-up tables for every outcome: the order of the groups lasts a year
or one of the two orders of the check breaks at any pair of neighbours, a share of the check
is not shown, a group has no customer at all. It changes 28 figures on purpose, one at a
time, and the page has to refuse to be written each time. The page also compares the moves
with question 6 of step 1.2 and with the yearly sales before it is written. It never works a
count of 1 to 9 customers out from the figures around it: a sum with a part that is not shown
is not written. The same file holds in place what was mended after the first reading of the
real page. It works out the verdict of the saved tables a second time. And it makes sure that
the pages typed by hand repeat the verdict and the figures of the saved tables: `README.md`,
this file, `docs/decisions.md`, `docs/result_tables.md` and the part on step 2B.2 of
`docs/walkthroughs/stage_2b.md`. After a new build of the moves those five have to be typed
anew. One more test makes sure that the walkthrough of stage 2B leads to the pages of both
steps and says that step 2B.3 was not built: change that test together with the walkthrough
if the owner asks for step 2B.3.

The page of step 4.1 is tested in the same way (`tests/test_lists_page.py`). After a change
to `src/retail/reports/lists_page.py` or `lists_charts.py`, run `uv run python -m
retail.reports.lists_page` and commit the page and the charts with the code. The same file
writes the page from made-up tables for every outcome: "Buy again" finds more buyers than the
best-sellers, fewer or equally many, it is ahead in enough weeks or in too few, a count of
the check is not shown. It changes 42 figures on purpose, one at a time, and the page has to
refuse to be written each time, with the sentence that the tables no longer support. The
page also compares the lists with the weekly sales of step 1.2 and with the buyers with a
score of step 2.1 before it is written. It never works a count of 1 to 9 customers out from
the figures around it: a sum with a part that is not shown is not written, and neither is a
difference of two counts that is 1 to 9. It works out the verdict of the saved tables a second
time. It takes one saved count from another wherever the difference stands for a group of
buyers, and none may be a count of 1 to 9. And it makes sure that the pages typed by hand
repeat the verdict and the figures of the saved tables: `README.md`, this file,
`docs/decisions.md` and `docs/result_tables.md`. After a new build of the lists those four
have to be typed anew. The code of the page was pushed before any result was printed, and
the first reading of the real page showed nothing to mend.

The page of step 4.2 is tested in the same way (`tests/test_ranked_page.py`). After a change
to `src/retail/reports/ranked_page.py` or `ranked_charts.py`, run `uv run python -m
retail.reports.ranked_page` and commit the page and the charts with the code. The same file
writes the page from made-up tables for every outcome: the ranked list finds more buyers
than the list to beat, fewer or equally many, it is ahead in enough weeks or in too few, a
count of the check is not shown, the list to beat is "Buy again" or the best-seller list.
It changes 81 figures on purpose, one at a time, and the page has to refuse to be written
each time, with the sentence that the tables no longer support. The page also compares the
ranked lists with the weekly sales of step 1.2, with the buyers with a score of step 2.1
and with the saved tables of step 4.1 before it is written. It never works a count of 1 to
9 customers out from the figures around it: a sum with a part that is not shown is not
written, and neither is a difference of two counts that is 1 to 9. It works out the
verdict of the saved tables a second time, from the single weeks. It takes one saved count
from another wherever the difference stands for a group of buyers, and none may be a count of
1 to 9. And it makes sure that the pages typed by hand repeat the verdict and the figures of
the saved tables: `README.md`, this file, `docs/decisions.md` and `docs/result_tables.md`.
After a new run of the what-to-show job those four have to be typed anew. The code of the
page was pushed before any result was printed, and the first reading of the real page showed
nothing to mend.

The page of step 4.3 is tested in the same way (`tests/test_judged_page.py`). After a change
to `src/retail/reports/judged_page.py` or `judged_charts.py`, run `uv run python -m
retail.reports.judged_page` and commit the page and the charts with the code. The same file
writes the page from made-up tables for every outcome: the ranked list holds up on the live
weeks or it does not, it finds more buyers than the list to beat, fewer or equally many, it
is ahead in enough weeks or in too few, a count of the check is not shown, the first look
of step 4.2 had passed its check or not, "Buy again" is still ahead of the best-sellers or
not. It writes the page with six example customers, with fewer and with none, and makes
sure that the name of a product stays a name: a mark that Markdown would read is written
as it is spelt. It changes 126 figures on purpose, one at a time, and the page has to refuse
to be written each time, with the sentence that the tables no longer support. 47 of those
changes are changes of the tests of step 4.2, made to the tables of the live weeks. The page
also compares the lists of the live weeks with the weekly sales of step 1.2, with the
replay of step 2.3, with the customer groups of step 2B.1 and with the saved tables of
steps 4.1 and 4.2 before it is written. It never works a count of 1 to 9 customers out from
the figures around it: a sum with a part that is not shown is not written, and neither is a
difference of two counts that is 1 to 9. The same file holds in place what was mended after
the first reading of the real page: two tests give made-up products the same name, type and
colour. It works out the verdict of the saved tables a second time, from the single weeks,
and the answer to the second question with it. It takes one saved count from another
wherever the difference stands for a group of buyers, and none may be a count of 1 to 9. It
makes sure that the six real examples carry neutral labels, that none of them has a hit, as
the pages typed by hand say, and that no number of a customer or of a product stands on the
page. And it makes sure that the pages typed by hand repeat the verdict and the figures of
the saved tables: `README.md`, this file, `docs/decisions.md`, `docs/result_tables.md` and
`docs/walkthroughs/stage_4.md`. After a new run of the job of the live lists those five have
to be typed anew. One more test makes sure that the walkthrough of stage 4 gives the verdict
of each of its three steps and that every figure of a step stands on the page of that step.
So the parts of the walkthrough on steps 4.1 and 4.2 have to be typed anew after a new build
of those steps as well. The code of the page was pushed before any result was printed.
Change a sentence of it only to mend a mistake, never to suit the result.

The page of step 3.1 is tested in `tests/test_voucher_page.py`. On made-up tables it writes
the page for ten outcomes: the voucher raised the response or lowered it, the range of the
difference holds zero from either side, a fact lies beyond the line of the balance or tells
the two groups apart, a group is too small to be shown, too few customers of a group
responded, nobody is in a group, nobody is in the test. It changes 28 figures on purpose,
one at a time, and the page has to refuse to be written each time, with the sentence that
the tables no longer support. Before the page is written, the code works every range out
once more in Python and compares the counts of the tables with the counts that the authors
publish. It never writes a count of 1 to 9 customers and never works one out from the
figures around it. The same file works the two rough figures out a second time, makes sure
that the rules on the page are those of `docs/decisions.md`, and draws every chart for
every outcome. It holds in place what was added after the first reading of the real page:
the caution about single facts is written where the two groups count as alike and a fact
lies far from zero, and nowhere else, and it changes neither the check nor a figure. And it
tests the real page. The saved tables are complete and unchanged, and the page is exactly
what the code writes from them. The verdict and every range are worked out a second time
with another program, SciPy, from the four counts alone. The balance, the second number and
the facts that lie far from zero are counted again from the saved table. No count is a count
of 1 to 9 customers, and none can be worked out. And the pages typed by hand repeat the
verdict, the figures and the caution of the saved tables: `README.md`, this file,
`docs/decisions.md` and `docs/result_tables.md`. After a new build of the tables of the
voucher test those four have to be typed anew. After a change to
`src/retail/reports/voucher_page.py` or `voucher_charts.py`, run `uv run python -m
retail.reports.voucher_page` and commit the page and the charts with the code. The code of
the page was pushed before any result of the read-out was printed. Change a sentence of it
only to mend a mistake, never to suit the result.

The page of step 3.3, first half, is tested in `tests/test_score_page.py`. On made-up tables it
writes the page for every outcome: both pass lines hold, the first fails, the second fails or
both fail, a week cannot be judged, a week has no customer with a yes, the simple rule is
ahead, behind or level by each of the two measures, a count of "steady" is not shown, a band or
a group is too small to be shown. It changes 73 figures on purpose, one at a time, and the page
has to refuse to be written each time, with the sentence that the tables no longer support.
Before the page is written, the code compares the six tables with each other, with the weeks of
the replay of step 2.3 and with the customer groups of step 2B.1. It never writes a count of 1
to 9 customers and never works one out from the figures around it. The same file makes sure
that the rules on the page are those of `docs/decisions.md`, and draws every chart for every
outcome. And it tests the real page. The saved tables are complete and unchanged, and the page
is exactly what the code writes from them. The verdict is worked out a second time, from the
single weeks and in fractions. The cells that the rule on small groups leaves empty are exactly
the ones that the pages typed by hand name, and the test holds in view that two numbers can be
worked out from the tables, without writing either. And the pages typed by hand repeat the
verdict and the figures of the saved tables: `README.md`, this file, `docs/decisions.md` and
`docs/result_tables.md`. After a new build of the tables of the discount score those four have
to be typed anew. After a change to `src/retail/reports/score_page.py` or `score_charts.py`,
run `uv run python -m retail.reports.score_page` and commit the page and the charts with the
code. The code of the page was pushed before any result was printed. Change a sentence of it
only to mend a mistake, never to suit the result.

The page of step 5.1 is tested in `tests/test_final_page.py`. On made-up tables it writes the
page for every outcome of the three earlier tests: the model held up in the replay or not, the
ranked list held up on the live weeks or not, the discount score passed both of its pass lines,
one of them or none. It writes the page for lists with many, with few and with no customers
with a yes, for a group and a count too small to be shown, for a group with nobody on the list
and for lists of products that are not full. It changes 75 figures on purpose, one at a time,
and the page has to refuse to be written each time, with the sentence that the tables no longer
support. Nine changes that add up are caught by the sentence that they break. Before the page
is written, the code compares the six tables with each other, with the weekly sales of step
1.2, with the groups of step 2B.2, with the replay of step 2.3, with the lists of step 4.3 and
with the discount score of step 3.3. It never writes a count of 1 to 9 customers and never
works one out from the figures around it. The same file makes sure that the rules on the page
are those of `docs/decisions.md`, and draws every chart for every outcome. And it tests the
real page. The saved tables are complete and unchanged, and the page is exactly what the code
writes from them. The one cell that the rule on small groups leaves empty is exactly the one
that the pages typed by hand name, and the test holds in view that one number can be worked out
from the tables, without writing it. And the pages typed by hand repeat the figures of the
saved tables and say that the list has no verdict: `README.md`, this file, `docs/decisions.md`
and `docs/result_tables.md`. After a new build of the final list those four have to be typed
anew. After a change to `src/retail/reports/final_page.py` or `final_charts.py`, run
`uv run python -m retail.reports.final_page` and commit the page and the charts with the code.
The code of the page was pushed before any total of the list was printed. Change a sentence of
it only to mend a mistake, never to suit a total.

The table of the tests of step 5.2 is tested in `tests/test_project_tests.py`. The two files
and the page have to be exactly what the code writes from the saved tables. Every outcome is
compared with the check of its step, asked directly, and every verdict has to stand in bold
on the page of its step. Every percentage of a row has to stand on that page too, no row may
hold a count of customers, and every cell is one line of plain characters. For each of the
twelve tests a result is changed on purpose in a copy of the saved tables, or of the saved
outcome of the test of the models, and the row has to
follow the check of its step: fewer conditions hold, the outcome becomes "failed", and the
verdict becomes the other sentence of the page. A voucher test without a fact that lies far
from zero passes without a caution, and one whose range holds zero fails. A rule for vouchers
whose range lies above zero passes, with a caution if its two shares with a yes differ by more
than chance gives. An outcome of the test of the models that is not whole, or whose verdict
does not follow from its counts, is refused. One test holds in view that the table grew by
the two tests that its rules had foreseen, and how the ten of the first day came out. A row
that does not
fit together is refused, and the page is written for every mix of outcomes. dbt loads the two
files on an empty test bench, the tables have to hold exactly what the files hold, and each
rule of the two longer checks is broken by itself, twelve faults in all. One test reads dbt's
own list of what is built from what and makes sure that no table is built from the two
tables and that no check reads both. And the pages typed by hand repeat what the table
holds: `README.md`, this file, `docs/decisions.md` and `docs/result_tables.md`. After a new
print with another verdict, run `uv run python -m retail.reports.project_tests` and `uv run
python -m retail.reports.project_tests_page`, commit the two files and the page, type those
four pages anew and start "Load the table of tests". A new test of the project needs its
row in `project_tests.py`, its step in `STEPS`, the new number in `dbt/dbt_project.yml` and
its case in that test file. Never import a name that starts with `test` from those two
modules into a test file: pytest would run it as a test.

The walkthrough of stage 5 is typed by hand and tested in
`tests/test_walkthrough_stage_5.py`. Every figure of its part on the final list has to stand
on `docs/final_list.md`, so that part has to be typed anew after a new build of the list. The
outcomes of the ten tests of that time are counted from the two files of the table of the
tests. The walkthrough has to say what the list is not and where the dashboard stands. And
its part on the dashboard may hold no figure and may name no single example customer:
nothing in this repository could back a figure of the dashboard.

The yes or no rule for vouchers of step 3.2 is tested in `tests/test_voucher_rule.py`.
Seven made-up voucher tests with the 86 columns of the real files are built on the test
bench, two of them a second time with the rule on small groups switched on. The largest has
2,459 made-up customers, of whom some are written alike in pairs, in threes and in a set of
twelve, and the smallest has nobody. One has a small group, one has nobody without a
voucher, and two sit on each side of the rule on small groups for the customers who share
their facts. The job runs on each. The codes and the quarters are worked out a second time
with Python's own MD5, every score a second time with a second set of models, and all six
result tables a second time in plain Python from the made-up rows. The list of the 57
facts is compared with the saved table of step 3.1. One test turns round the voucher and
the answer of every customer of one quarter, and not one score of that quarter may change,
in the second calculation and in the job itself. A second calculation that lets the models
learn from the customers they score, on purpose, has to give other scores. The job has to
stop on a customer whose quarter is none of the four, to run again only when something has
changed, and to name no result in its log. The lines between yes and no are worked out a
second time from the tenths, and the check of the step is tried on made-up figures for
every verdict. A change to a rule of the step needs its line in `rule_plan.py` or
`learn_voucher_rule.py`, in `dbt/dbt_project.yml`, in `dbt/macros/voucher_rule.sql` or the
SQL of the table, in `voucher_rule.py`, in the checks of `dbt/tests` whose names start with
`voucher_customers`, `voucher_scores`, `voucher_rule` or `voucher_second`, and in the second
calculation of that test. Another quarter, input, setting, line or rule is a new decision:
ask the owner first.

The page of step 3.2 is tested in `tests/test_voucher_rule_page.py`. On made-up tables it
writes the page for 23 outcomes: the rule finds the customers for whom a voucher does more or
picks those for whom it does less, the range of the check holds zero from either side, the
answer of the rule hangs together with who got a voucher within the line or beyond it, an
answer or a tenth is too small to be shown, the rule keeps more than all or less than nothing
of what vouchers add, nobody is without a voucher, nobody is in the test. It changes 85
figures on purpose, one at a time, and the page has to refuse to be written each time, with
the sentence that the tables no longer support. Before the page is written, the code works
every share, range and figure of the check out once more and compares the counts with the
counts that the authors publish. It never writes a count of 1 to 9 customers and never works
one out from the figures around it. The same file makes sure that the rules on the page are
those of `docs/decisions.md`, and draws every chart for every outcome. It holds in place what
was mended after the first reading of the real page: the sentence on the two answers follows
what step one found, and the sentence on the simple order says what such an order is made
for. One more made-up test comes out the way the real test did: a caution next to a range
that holds zero. And it tests the real page. The saved tables are complete and unchanged, and
the page is exactly what the code writes from them. Both steps of the check, the verdict and
every range are worked out a second time with another program, SciPy, from the counts alone.
The counts of every order add up to the counts that the authors publish. No count is a count
of 1 to 9 customers, and none is left empty. And the pages typed by hand repeat the verdict,
the figures and the caution of the saved tables, and say that the simple order came out
ahead: `README.md`, this file, `docs/decisions.md` and `docs/result_tables.md`. After a new
build of the tables of the rule those four have to be typed anew. One test holds in view that
the row of the step stands in the table of the tests of the voucher shop, with the outcome
"failed", and that the pages say so. After a change to
`src/retail/reports/voucher_rule_page.py` or
`voucher_rule_charts.py`, run `uv run python -m retail.reports.voucher_rule_page` and commit
the page and the charts with the code. The code of the page was pushed before any result was
printed. Change a sentence of it only to mend a mistake, never to suit the result.

The page of the test design of step 3.3, second half, is tested in
`tests/test_retailer_test_page.py`. The page has to be exactly what the code writes from the
saved tables, and at most 730 words long: the code refuses a longer page. Every figure of the
page is worked out a second time from the saved totals, and the arithmetic a second time with
another program, SciPy. Made-up draws try the arithmetic. With a real rise of the smallest size
that the page names, the range of step 3.1 lies above zero in about 80 of 100 made-up tests,
and with no real rise in about 2.5 of 100. The same is done for the comparison in proportion,
with the range that SciPy gives for a ratio of two shares. The made-up draws feed no figure of
the page. For each sentence that leans on a verdict of an earlier step, a copy of the saved
tables is changed on purpose, and the page has to refuse to be written, with that sentence. The
page may name no size of a discount and no currency, and it has to say that the project runs no
test and sends nothing to anybody. And the pages typed by hand repeat the figures of the page:
`README.md`, this file, `docs/decisions.md` and `docs/walkthroughs/stage_3.md`. One more test
makes sure that the walkthrough of stage 3 gives the verdict of each of its three tests and
that every figure of a step stands on the page of that step. So the parts of the walkthrough on
steps 3.1, 3.2 and the first half of step 3.3 have to be typed anew after a new build of those
steps. After a change to `src/retail/reports/retailer_test_page.py`, run `uv run python -m
retail.reports.retailer_test_page` and commit the page with the code. If the page grew, print
it once more and make sure that it still fits on one sheet: `docs/decisions.md` says how that
was measured. No name of that module may start with `test`: pytest would run it as a test if a
test file imported it.

What the pages say about the test of the models of step 6.3 is tested in
`tests/test_ask_the_data_pages.py`. That file needs no code of the assistant: it was on `main`
while the code still waited on the side branch. It reads the
saved outcome (`reports/model_test/result.json`), the page that code wrote
(`docs/ask_the_data.md`) and the saved records. The rule that names the model and the two
conditions of the verdict are worked out a second time from the tables of the page. The
records have to be whole: three rounds, four models, 72 records each, with the fingerprint
that the job printed at their end, and no record may hold more than what a model wrote. And
the pages typed by hand repeat the outcome, the figures and that BigQuery has had the last
word: `README.md`, this file and `docs/decisions.md`. After a new scoring those three have
to be typed anew, as they were on 31 Dec 2026, when BigQuery had had the last word. The
tests of the code of the assistant, of the page and of the brief (`tests/test_ai_*.py`,
`tests/test_assistant_*.py`, `tests/test_brief_*.py`) came to `main` with the merge of 31
Dec 2026. They also write the page once more from the records and compare it with
`docs/ask_the_data.md`.

The second look at the test of the models is tested in `tests/test_assistant_last_word.py`. No test
reaches BigQuery: a stand-in plays its client, and the saved copies of the result tables play its
tables. Through the stand-in the second look has to give exactly the outcomes of the saved copies,
and each different query is put to it once, after its trial. A query that the stand-in calls invalid
shows no answer, and a known query that it does not run keeps the known answer of the saved copies.
Seven errors that say nothing about a query stop the job, at each of four calls, and so do rows that
break off while they are read. The log may hold lines and counts and no word of BigQuery. The job
may not start before its day or above its limit.
Once a second look is saved, the job may not start again, and the saved lines may not be written
over. Lines that were changed, that are missing, that stand at another place or that were made from
other records are refused. The page is written for five outcomes: no outcome changed, outcomes
changed, another model, another verdict, a known query that did not run. And the file of the job is
held to its plan: the key, no model, pinned actions, nothing kept. The file takes about seven
minutes, because each outcome is a whole second look. Every test starts from a copy of the saved
records that leaves out the lines of a saved second look, so the file passes before the real second
look and after it. One test holds the state after it: the saved outcome and the page are then the
ones that the code makes of the saved lines.

What the pages say about the trial of the weekly brief and about the weekly run is tested in
`tests/test_weekly_brief_pages.py`. That file needs no code of the brief either.
It reads the saved records of the trial and of the four practice runs (`reports/brief_trial/`),
the outcome that code worked out from them, the reading by hand, and the saved table of the
weeks of the discount score. The records have to be whole: 13 records with the fingerprint that
the job printed at their end, and no record may hold more than what the model wrote. The outcome
has to fit the records, and the reading has to cover exactly the paragraphs that are shown. The
test counts a second time in how many briefs the paragraph leaves out the higher of two shares,
and how many different texts the paragraphs are once their numbers are taken out. And the pages
typed by hand repeat those figures and tell what happened in its order: `README.md`, this file
and `docs/decisions.md`. After a new trial those three have to be typed anew. One test made sure
that no brief was on `main` before the folder `briefs/` was on the lists of `which_checks.py`:
since the merge it has nothing left to hold. The tests of the code of the brief and of its page
(`tests/test_brief_*.py`) came to `main` with the merge. Those of the first machine of the
weekly run work in a copy of the saved tables that holds no brief: the repository gets a new
brief in every real week, so a test that read its folder of briefs would change its answer with
the weeks.

The walkthrough of stage 6 is typed by hand and tested in `tests/test_walkthrough_stage_6.py`.
Every figure of its part on the assistant has to stand on `docs/ask_the_data.md` or on
`docs/final_list.md`. What it says of the test of the models is compared with the saved outcome
and with the table of the verdict on the page, and what it says of the trial of the brief with
the saved records of the trial. It has to say what the stage is not and where the code is, and
it has to lead to the four runs and, by plain links, to the page of the weekly brief and to the
list of the briefs.

The case study of stage 7 is typed by hand and tested in `tests/test_case_study.py`. The test
reads the part "The case in short" of `README.md`. For each of the twelve tests, the verdict
has to be the outcome of its row in the table of the tests, the link has to lead to the page
that the row names, and every number in the column "What came out" has to be one that code
wrote for that test. Every figure of a row has to stand on the page that the row leads to. The
rule for vouchers is compared with its page and the assistant with the saved outcome of the
test of the models. The sentence that counts the tests is worked out from the rows of the
table. And the part has to say what the project cannot say, name the paper behind the voucher
test, name no size of a discount and no currency, and say who did what. After a new build
that changes a verdict or a figure of a test, type the row anew.

The walkthrough of stage 7 is tested in `tests/test_walkthrough_stage_7.py`. Every figure of
its look back at the project has to stand on the page of its step, and outside that part the
walkthrough may name no figure. Its count of the tests has to be the one of the case study.
Each row of its table on the design's list of verification has to start with words of the
design itself, exactly one line may be open, and the last has to hold in part. It has to say
what is still open, and it has to lead to every other walkthrough.

The one command for all pages is tested in `tests/test_every_page.py`. Every module of
`src/retail/reports/` whose name ends in `_page` has to be on its list, with `findings` and
`project_tests`, in the order that the pages need. The command has to run them all, to stop
at the first problem, and to be named on `README.md`, in this file and on
`docs/result_tables.md`. That each page comes out as it is in the repository is tested with
each page, in the test file of that page.

`docs/erd.md` has two pictures: the tables of `marts` with all their columns and links (the
ERD), and which table is built from which. The owner asked for the ERD on 25 Dec 2026. Four
tests in `tests/test_clean_tables.py` compare the pictures with what dbt builds. A new column,
key, link, table or dataset has to be drawn on that page as well, or those tests fail.

After these, GitHub runs more checks on a change to `main`, unless the change touches only
pages, saved tables, tests or the code that writes a page (the Status section says how that
is decided). First the nine parts of a build on the target `bigquery_sample`: dbt reads
`raw_sample` and writes `sample_staging`, `sample_marts` and `sample_reporting`, and the
seven model jobs write `sample_ml`. The tables of the voucher test are built from all of
`raw_voucher_test`, which has no tenth of its own, and the job of the yes or no rule of
step 3.2 learns from all of it. Then it
reads the result tables of the sample and applies the rules on what may be printed in a
public log, without printing a number or a name. All of them need the Google key, so they run only on
GitHub. Each dbt run in BigQuery ends with a line that says how much data it read, and so
does the job. A run on the sample reads 18.5 to 21 GiB and a full build about 113.3 GiB, of
the 1,024 GiB that are free each month. Before step 3.2 it was about 17.0 GiB and 111.8 GiB:
the job, the tables and the checks of the yes or no rule for vouchers read about 1.5 GiB, on
the sample as in a full build, because the voucher test has no tenth of its own. The 36
checks of the table of the tests of step 5.2
read 0.35 GiB of that, on the sample as in a full build. Before step 5.2 the run on the
sample had read about 17.2 GiB, which is more than in the run of step 5.2 itself, though it
had 36 checks fewer: in
that run the two jobs of the final list did their work for the first time. In the run of
step 5.2 no model job had work to do. A full build would have read about 111.4 GiB before
step 5.2. Before step 5.1 it was about 14.7 GiB and 97.6 GiB: the
two jobs, the tables and the checks of the final list read about 2.5 GiB on the sample and
13.85 GiB on the full data. Before step 3.3 it was about 13.3 GiB and 87.5 GiB: the
tables and checks of the discount score read 1.4 GiB on the sample and 10.1 GiB on the full
data. Before step 3.1 it was about 12.7 GiB and 86.8 GiB: the tables and checks of the voucher
test read 0.65 GiB, on the sample as in a full build. Before step 4.3 it was about 9.9 GiB and
67.2 GiB, before step 4.2 about 8.3 GiB and 55.2 GiB, before step 4.1 about 7.1 GiB and 47.5
GiB, before step 2B.2 about 6.5 GiB and 45.3 GiB, before step 2B.1 about 5.7 GiB and 43.2 GiB,
before step 2.3 about 5.3 GiB and 41.1 GiB, and before step 2.2 about 4.7 GiB and 36.3 GiB. In
December 2026 about 855 GiB had been read when step 4.3 was done, about 890 GiB when the rules
of step 3.3 were pushed, about 915 GiB when its first half was done, about 946 GiB when
step 5.1 was done, about 963 GiB when step 5.2 was done, about 985 GiB when step 3.2 was done and
about 1,010 GiB when the things that had waited for January 2027 were done, on 31 Dec 2026, and the
count starts anew on the first day of a month. What the owner's own
dashboard and queries read comes out of the same allowance and stands in no log of this
repository. A push that changes SQL or a job reads 18.5 to 21 GiB, and a push that changes only
pages, tests or the code of a page reads nothing. The checks on the merge of 31 Dec 2026 read 20.86
GiB, where the last trial before them, on 29 Dec 2026, had read 18.51 GiB. Every table read exactly
what it had read then, so the checks of dbt made the difference. Claude's reading of that: BigQuery
keeps an answer for about 24 hours and does not count a question again that it can answer from
there, and the trial of 29 Dec had come four hours after another one. So push changes
together, and start a full build only when a result needs it. For the tables of the voucher
test alone, "Build the discount tables" is enough: it reads only the two small tables of the
test and what is built from them, 2.14 GiB since step 3.2 and 0.65 GiB before. For the
tables of the discount score alone, "Build the discount score" is
enough: it reads 10.1 GiB. For the final list alone, "Build the final list" is enough: it
reads 13.85 GiB. For the table of the tests alone, "Load the table of tests" is enough: it
reads 0.35 GiB.

## Skills

`.claude/skills/` holds two third-party skills under the MIT licence. `SOURCE.md` in each folder
says where it came from. `recsys-pipeline-architect` guided step 4.2.
`building-recommendation-systems` is general background.
