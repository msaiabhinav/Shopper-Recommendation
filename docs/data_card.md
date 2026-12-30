# Data card

A data card is one page about the data behind a project: where it comes from, what its owner
allows, what is in it and what is not. Read it before trusting any result.

This project uses two sets of real data. Nothing in it is made up.

| | H&M purchases | Voucher test (Lazada) |
| --- | --- | --- |
| Published by | H&M Hennes & Mauritz GBC AB, for a competition on Kaggle | The authors of the research paper "DESCN" (2022). The data comes from Lazada, an online shop in Southeast Asia that belongs to Alibaba Group |
| Answers | Who is likely to buy, and what to show them | Who really needs a discount |
| Holds | 31,788,324 purchases by 1,362,281 customers of 104,547 products, on 734 days from 20 Sep 2018 to 22 Sep 2020 | 181,669 rows of a random test, in which chance decided who got a voucher, and 926,669 rows in which the shop chose. Both by the authors' own figures |
| Allowed use | Non-commercial use, including education and research. The data must not be passed on. | A short open licence comes with the files. It allows use if its notice is kept. |
| Where it is now | In BigQuery, in the owner's private Google Cloud project | In BigQuery too, in a dataset of its own. The job "Load the voucher test" puts it there. |

The two sets are never mixed. The voucher test shows that the method works. It says nothing
about H&M's customers. The project only reads what the shop published about its own test. It
sends nothing to anybody.

Until 28 Dec 2026 the second set was a coupon test from Meituan (MT-LIFT). Its authors
withdrew public access to it, so the owner chose the voucher test in its place. Section 3
keeps the record.

## 1. H&M purchases

### Where it comes from

The [H&M Personalized Fashion Recommendations](https://www.kaggle.com/competitions/h-and-m-personalized-fashion-recommendations/data)
competition on Kaggle. The project uses its three table files: `transactions_train.csv`,
`customers.csv` and `articles.csv`. The competition also offers a folder of product pictures.
The project does not use it.

### What the rules allow

Everyone who downloads the data must first accept the
[competition rules](https://www.kaggle.com/competitions/h-and-m-personalized-fashion-recommendations/rules).
The owner accepted them on Kaggle. Rule 7 is about the data. In plain words:

- **7.A** The data may be used for non-commercial purposes only. The rule names the
  competition, Kaggle's forums, academic research and education.
- **7.B** The data must not be passed on to anyone who has not accepted the rules, and
  reasonable care must be taken that such people cannot get to it.

The rules do not mention personal projects. This project reads them as follows. It is a
personal learning project and earns no money, which the owner confirmed on 25 Dec 2026. That is
non-commercial use for education. This is the project's own reading, not legal advice.

What the project does because of rule 7.B:

- The raw files and the tables are only in the owner's private Google Cloud project. Google's
  terms say that the customer keeps all rights in its data and that Google handles it only as
  its data processing terms allow ([Google Cloud terms](https://cloud.google.com/terms),
  sections 5.1 and 5.2).
- This repository holds no data. The jobs on GitHub keep no data in an artifact or a cache, and
  their public logs show counts, never rows.
- The public app shows results only: charts, scores, summaries and recommended products by name.
  It never shows purchase rows, raw files, customer ids or product pictures, and it offers no
  download of data.

### The three tables

**Purchases** (`transactions_train`). One row is one piece bought.

| Column | What it holds |
| --- | --- |
| `t_dat` | The day of the purchase, written like `2020-01-31`. There is no time of day. |
| `customer_id` | Who bought. |
| `article_id` | What was bought. |
| `price` | The price paid, as a scaled number. It is not an amount in a currency. |
| `sales_channel_id` | `1` or `2`. Which is the shop and which is online is [not confirmed](#things-to-know-before-using-it). |

**Customers** (`customers`). One row is one customer.

| Column | What it holds |
| --- | --- |
| `customer_id` | A code of 64 characters, written with 0 to 9 and a to f. It is not a name and not a customer number. |
| `FN`, `Active` | Two yes or no flags. The value is `1.0` or missing. H&M's description does not explain them. |
| `club_member_status` | `ACTIVE`, `PRE-CREATE`, `LEFT CLUB` or missing. |
| `fashion_news_frequency` | How often the customer gets the newsletter: `NONE`, `Regularly`, `Monthly`, `None` or missing. |
| `age` | A whole number from 16 to 99, or missing. |
| `postal_code` | A code of 64 characters. It tells whether two customers share a postal code, not where they live. |

**Products** (`articles`). One row is one product in one colour or pattern. 25 columns.

| Columns | What they hold |
| --- | --- |
| `article_id` | Ten digits. Every id starts with a 0, so it has to be kept as text. |
| `product_code` | The first seven digits of the id. Products that share a code are versions of one design. |
| `prod_name`, `detail_desc` | The name and a description in words. |
| `product_type_no`, `product_type_name`, `product_group_name` | What kind of thing it is: 131 types, in 19 groups such as shoes or swimwear. |
| `graphical_appearance_no`, `graphical_appearance_name` | The pattern of the fabric: 30 values. |
| `colour_group_code`, `colour_group_name`, `perceived_colour_value_id`, `perceived_colour_value_name`, `perceived_colour_master_id`, `perceived_colour_master_name` | The colour, described in three ways. There are 50 colour groups. |
| `department_no`, `department_name`, `index_code`, `index_name`, `index_group_no`, `index_group_name`, `section_no`, `section_name`, `garment_group_no`, `garment_group_name` | Where the product sits in H&M's range: 299 departments, 56 sections, 21 garment groups, 10 indexes and 5 index groups. |

Kaggle's description of the files says three things that matter here: the purchases table lists
what each customer bought on each day, the two other tables describe each customer and each
product, and equal rows in the purchases table are several purchases of the same product.
Kaggle's page does not open for the automated reader used in this project. The wording was read
in [a participant's public copy](https://github.com/austinmccalley/hm-fashion) on 25 Dec 2026.

### What was measured

Every figure below was counted in the full tables in BigQuery on 25 Dec 2026, by the job
"Describe raw data". [The page of the run](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/51805102935)
shows all of them. [How the facts were measured](#how-the-facts-were-measured) explains the job.

**Purchases**

| Fact | Value |
| --- | ---: |
| Rows | 31,788,324 |
| First day | Thursday 20 Sep 2018 |
| Last day | Tuesday 22 Sep 2020 |
| Days from the first to the last, and days with a purchase | 734 and 734 |
| Customers with at least one purchase | 1,362,281 |
| Products bought at least once | 104,547 |
| Shopping days (one customer on one day) | 9,080,179 |
| Pieces per shopping day, on average | 3.50 |
| Rows that repeat another row | 2,974,905 (9.36%) |
| Most copies of one row | 569 |
| Lowest, mean and highest price | 0.000017, 0.027829 and 0.591525 |
| Different prices | 9,857 |
| Rows with sales channel 1 | 9,408,462 (29.60%) |
| Rows with sales channel 2 | 22,379,862 (70.40%) |
| Rows with a missing value, a day that is not a date, or a price that is not above zero | 0 |

**Purchases by month**

| Month | Purchases | Customers who bought | Products sold | Share of channel 2 |
| --- | ---: | ---: | ---: | ---: |
| 2018-09 (from the 20th) | 594,776 | 140,340 | 25,698 | 65.1% |
| 2018-10 | 1,397,040 | 274,220 | 33,376 | 69.7% |
| 2018-11 | 1,270,619 | 274,207 | 31,807 | 71.7% |
| 2018-12 | 1,148,827 | 254,059 | 32,618 | 61.5% |
| 2019-01 | 1,263,471 | 242,024 | 32,309 | 73.8% |
| 2019-02 | 1,152,412 | 238,992 | 32,270 | 67.4% |
| 2019-03 | 1,286,750 | 244,166 | 31,749 | 71.9% |
| 2019-04 | 1,476,454 | 260,875 | 33,136 | 70.0% |
| 2019-05 | 1,560,319 | 271,554 | 34,449 | 68.5% |
| 2019-06 | 1,906,202 | 305,190 | 33,346 | 70.3% |
| 2019-07 | 1,807,494 | 296,683 | 32,644 | 68.0% |
| 2019-08 | 1,253,530 | 234,891 | 32,107 | 67.8% |
| 2019-09 | 1,227,178 | 244,046 | 30,888 | 72.7% |
| 2019-10 | 1,146,772 | 254,146 | 30,484 | 69.2% |
| 2019-11 | 1,198,033 | 270,069 | 29,220 | 72.7% |
| 2019-12 | 1,118,315 | 262,250 | 30,319 | 61.1% |
| 2020-01 | 1,076,354 | 231,018 | 30,167 | 70.5% |
| 2020-02 | 1,001,859 | 226,853 | 31,231 | 67.6% |
| 2020-03 | 1,047,752 | 212,243 | 28,764 | 85.3% |
| 2020-04 | 1,340,882 | 228,713 | 23,000 | 100.0% |
| 2020-05 | 1,361,815 | 247,187 | 29,681 | 71.2% |
| 2020-06 | 1,764,507 | 305,018 | 32,309 | 66.5% |
| 2020-07 | 1,351,502 | 267,924 | 30,897 | 60.4% |
| 2020-08 | 1,237,192 | 254,163 | 30,162 | 66.7% |
| 2020-09 (to the 22nd) | 798,269 | 189,510 | 26,252 | 68.6% |

The 25 monthly counts add up to 31,788,324.

**Customers**

| Fact | Value |
| --- | ---: |
| Rows, and different ids | 1,371,980 and 1,371,980 |
| Customers without any purchase | 9,699 (0.71%) |
| Age missing | 15,861 (1.16%) |
| Youngest, median, mean and oldest age | 16, 32, 36.4 and 99 |
| Customers younger than 18 | 9,553 (0.70%) |
| Different postal codes | 352,899 |
| Customers who share the most common postal code | 120,303 (8.77%) |
| `club_member_status` | `ACTIVE` 92.75%, `PRE-CREATE` 6.78%, missing 0.44%, `LEFT CLUB` 0.03% |
| `fashion_news_frequency` | `NONE` 63.97%, `Regularly` 34.80%, missing 1.17%, `Monthly` 0.06%, `None` 2 customers |
| `FN` is `1.0` | 476,930 (34.76%) |
| `Active` is `1.0` | 464,404 (33.85%) |

**How much one customer buys.** Of the 1,362,281 customers with a purchase:

| Fact | Value |
| --- | ---: |
| Customers with exactly one piece | 131,514 (9.65%) |
| Customers with exactly one shopping day | 447,973 (32.88%) |
| Customers with ten or more shopping days | 294,802 (21.64%) |
| Pieces per customer: median and mean | 9 and 23.3 |
| Pieces per customer: 9 in 10 have at most, 99 in 100 have at most, the most | 60, 187 and 1,895 |
| Shopping days per customer: median and mean | 3 and 6.7 |
| Shopping days per customer: 9 in 10 have at most, 99 in 100 have at most, the most | 17, 45 and 427 |

**Products**

| Fact | Value |
| --- | ---: |
| Rows, and different ids | 105,542 and 105,542 |
| Product codes | 47,224, so 2.2 products share a code on average |
| Product names | 45,875 |
| Products never bought | 995 (0.94%) |
| Description missing | 416 (0.39%) |

| Index group | Products | Share |
| --- | ---: | ---: |
| Ladieswear | 39,737 | 37.65% |
| Baby/Children | 34,711 | 32.89% |
| Divided | 15,149 | 14.35% |
| Menswear | 12,553 | 11.89% |
| Sport | 3,392 | 3.21% |

Divided is the name of one of H&M's own lines: the trade paper WWD writes about
[one of its collections](https://wwd.com/fashion-news/fashion-scoops/gallery/hms-divided-loves-music-summer-collection/).
Among the 19 product groups, the three largest are "Garment Upper body" (40.50% of the
products), "Garment Lower body" (18.77%) and "Garment Full body" (12.59%). A few groups are not
clothes at all, such as "Furniture" with 13 products and "Stationery" with 5.

### Things to know before using it

1. **A row is one piece, not one basket.** A customer who buys two of the same product at the
   same price on the same day appears as two equal rows. So equal rows are real purchases and
   must never be removed as duplicates. 9.36% of all rows repeat another row. There is no order
   number either. The closest thing to a basket is a shopping day: everything one customer bought
   on one day.
2. **The price is not money.** The prices run from 0.000017 to 0.591525. H&M scaled them, and
   the files name no currency. So the project can compare prices and add them up, and it reports
   sales as shares, as index numbers and in these price units. It cannot report dollars.
3. **Which sales channel is the shop is not confirmed.** The column holds `1` or `2`, and no
   source that could be opened says which is which. One thing in the data points to `2` being
   online: in April 2020 every purchase was channel 2, and in March 2020 85.3% were, against 60%
   to 74% in every other month. That fits the weeks in spring 2020 when many shops were closed
   because of the pandemic. It is a reading of the data, not a documented fact, and results will
   name the channels "1" and "2" until it is confirmed.
4. **Missing values are in six columns only.** They are `age`, `FN`, `Active`,
   `club_member_status` and `fashion_news_frequency` for customers and `detail_desc` for
   products. In BigQuery a missing value is always NULL, never an empty text.
5. **"No newsletter" is written in three ways.** `fashion_news_frequency` has `NONE`, `None` and
   missing. `FN` is probably the same information as a flag: 476,930 customers have it, close to
   the 478,258 whose frequency is `Regularly` or `Monthly`. That is a guess from the numbers.
   The clean tables write `NONE` for both spellings and leave a missing value missing.
6. **One postal code holds 120,303 customers.** That is one customer in eleven. It is most
   likely a stand-in for "unknown" and not a real place, so it must not count as a shared
   neighbourhood.
7. **The first and the last month are not full.** The data starts on a Thursday and ends on a
   Tuesday. The 734 days are 104 full weeks plus six days. The competition asked for the seven
   days after the last day, so a week that runs from Wednesday to Tuesday ends exactly with the
   data. Counted that way, the six days from 20 to 25 Sep 2018 do not fill a week. The clean
   tables count their weeks this way: [clean_tables.md](clean_tables.md) shows how.
8. **Spring 2020 is unusual.** April 2020 has the fewest different products sold of any full
   month (23,000) and one sales channel only. Models that learn from these weeks, or are judged
   on them, need a second look.
9. **A few buyers are far from ordinary.** One row appears 569 times: 569 pieces of one product
   by one customer on one day. One customer has 1,895 pieces in total, and one shopped on 427 of
   the 734 days. Half of the customers who bought have nine pieces or fewer. Averages are pulled
   up by the few, so the project reports medians next to them.
10. **Many customers bought only once.** One customer in three has a single shopping day in two
    years. For them a model has very little to learn from.
11. **Some customers and products never appear in a purchase.** 9,699 customers and 995
    products.
12. **Customers are real people.** The ids are scrambled codes, and the files hold no names,
    addresses or e-mail addresses. They do hold an age for almost everyone, and 9,553 customers
    are 16 or 17. The project never shows one customer's rows, id, exact age or postal code.

### What is not in the H&M data

| Not there | What follows |
| --- | --- |
| Browsing, searches, app activity, baskets left behind | Every answer comes from purchases. The project never claims to know what a customer looked at. |
| A discount, a markdown or a regular price | H&M's data cannot show who needs a discount. That is why the coupon test is used. Step 1.3 checked whether a markdown can be read from the prices, and [the answer is no](markdown_check.md): reduced prices show in the data, but they cannot be told apart from lower prices that only some buyers got. |
| Returns | The target is "buys". A purchase that was later returned still counts. |
| A quantity and an order number | Pieces are counted as rows, and baskets as shopping days. |
| A currency | No results in dollars. |
| The time of day, the shop and the country | No answers by hour, by shop or by market. |
| Stock | A product that sold out looks the same as a product nobody wanted. |

## 2. The voucher test (Lazada)

### Where it comes from

Lazada is an online shop in Southeast Asia that belongs to Alibaba Group. It once gave
vouchers to some of its customers and recorded who responded. The data was published with the
paper "DESCN: Deep Entire Space Cross Networks for Individual Treatment Effect Estimation" by
Kailiang Zhong, Fengtong Xiao, Yan Ren, Yaorong Liang, Wenqing Yao, Xiaofeng Yang and Ling
Cen, at the conference KDD 2022 ([arXiv](https://arxiv.org/abs/2207.09920)). The authors keep
it on [their page on GitHub](https://github.com/kailiang-zhong/DESCN/tree/main/data/Lazada_dataset),
as one archive, `lzd_data_public.zip`, of about 100 MB.

The owner chose this test on 28 Dec 2026 and agreed to fetch that one archive.
[decisions.md](decisions.md) records it under "During stage 3".

### What the authors say about it

Read on their page and in the paper on 28 Dec 2026:

- The archive holds two files and a licence file.
- **`full_testset.csv` is the random part.** The authors call it randomized: chance decided
  who got a voucher. This is what makes it a real test. The two groups differ only by chance,
  so a difference in responses is caused by the voucher. It has 181,669 rows.
- **`full_trainset.csv` is the targeted part.** Here the shop chose who got a voucher, by its
  own way of targeting. The authors say that it has "treatment bias": the customers with a
  voucher differ from the others before any voucher is given. It has 926,669 rows.
- Both files have the same 86 columns. `data_id` numbers the rows. `is_treat` says whether
  the customer got a voucher. `label` says whether the customer responded. `f0` to `f82` are
  83 facts about the customer, as numbers without names.
- The authors publish four counts for each file:

| File | Group | Customers | Of them responded | Share |
| --- | --- | ---: | ---: | ---: |
| Random part | With a voucher | 94,682 | 3,503 | 3.70% |
| Random part | Without a voucher | 86,987 | 2,893 | 3.33% |
| Targeted part | With a voucher | 205,480 | 11,638 | 5.66% |
| Targeted part | Without a voucher | 721,189 | 6,810 | 0.94% |

- They publish a fingerprint (MD5) of the archive and of each of the two files. A fingerprint
  is a short code worked out from every byte of a file. If one byte differs, the code differs.

### What they do not say

- **What counts as a response.** `label` is 1 or 0. It is something the shop wanted to happen.
  The project calls it "responded" and does not guess further.
- **How large a voucher was,** and what it could be used for.
- **What the 83 facts mean,** and when each was measured. If a fact was measured after the
  vouchers went out, the voucher itself could have changed it. Step 3.1 looks at whether the
  two random groups are alike in every fact.
- **When and where the test ran.** The shop sells in several countries.
- **Whether one customer stands in more than one row.** The files have a row number and no
  customer number. If the same customer is in many rows, the results are less certain than
  the row count suggests.
- **How the customers of the random part were chosen.** The paper says they were not touched
  by the shop's own targeting. It also says that the published files are a part of a larger
  set.

### What the published figures already tell

The four shares in the table above are the authors' own. So the main figures of the random
part are known before this project counts anything: 3.70% of the customers with a voucher
responded, and 3.33% of those without. Step 3.1 counts them again in the files, and adds what
the authors do not give: how sure the difference is, and whether the two groups were alike.

**What the project's own read-out added.** Step 3.1 found the authors' counts in the files,
worked out how sure the difference is, and compared the two groups of the random part in all
83 facts. By the line that was set in advance the two groups are alike. But a few facts
differ between them by more than chance explains if every row is a customer of its own, and
the files cannot say why. Such a fact may have been measured after the vouchers went out. Or
the two groups are not what chance alone gives. Or one customer stands in many rows. So three
of the points that the authors leave open are more than a formality: when a fact was
measured, how the customers of the file were chosen, and whether a customer stands in several
rows. [The read-out](voucher_test.md) has the figures and this caution.

**What the yes or no rule of step 3.2 added.** A rule for who gets a voucher was learned from
the random part and judged on customers that its models had not seen. The test cannot tell
that rule from a random choice. It is small for the question, because the whole effect of the
voucher is small. The answer of the rule also hangs together with who got a voucher by more
than chance gives, although the facts that differed most in step 3.1 were left out. So the
facts that are left still carry a trace of who got a voucher, and the points that the authors
leave open stay open. Two second looks added a little. Few rows are written exactly alike in
all 83 facts, so nothing in the files speaks for one customer standing in many rows. And
among customers who are alike in the three facts that lay furthest out, the voucher still
raised the response. [The page of the rule](voucher_rule.md) has the figures.

The targeted part shows why a random test is needed. There, 5.66% of the customers with a
voucher responded and 0.94% of those without. That gap holds two things at once: the voucher,
and the shop's choice of who got one. The authors call that "treatment bias", and no
arithmetic can pull the two apart afterwards.

### What it can and cannot prove

- It can show how much a voucher changes what customers do on average. A model can then
  estimate for which kinds of customers it changes little. That is the method behind "who
  really needs a discount". Step 3.2 tried it on this test, and the test could not tell the
  model's rule from a random choice: the test is small for that question.
- It cannot say how large a discount should be. The size of the vouchers is not published.
  The project's answer is therefore yes or no: give a discount, or no discount needed.
- It cannot say in words what kind of customer needs a discount. The facts have no names, so
  a result reads "customers for whom the model expects little change", never "customers who
  buy often".
- It is about an online shop in Southeast Asia, not about fashion and not about H&M. It
  proves the method. A retailer would have to run the same kind of test on its own customers,
  and step 3.3 writes down how.

### How the project handles it

The files are another company's data. Their licence allows use, and this is the project's
reading of it, not legal advice. The rows are about the customers of that company all the
same, so the project treats them as it treats H&M's:

- **One job fetches the archive.** "Load the voucher test"
  (`.github/workflows/load_voucher_test.yml`, with its code in
  `src/retail/discount/load_voucher_test.py`) downloads it to the temporary disk of its run,
  from [a copy on GitHub](https://github.com/maks-sh/scikit-uplift-data/releases/tag/lazada-v1)
  that the maintainer of the Python library scikit-uplift keeps. The authors themselves link
  Google Drive, Baidu and Dropbox.
- **The job does not have to trust the copy.** It checks the authors' fingerprint of the
  archive, a second fingerprint that the page of the copy publishes, and the authors'
  fingerprint of each file. Then it counts the four groups of each file and compares them
  with the authors' counts. Nothing is loaded unless all of it fits.
- **It has a dataset of its own in BigQuery,** `raw_voucher_test`, and no table joins it with
  an H&M table. The random part is loaded whole. Of the targeted part only three columns are
  loaded: the row number, the voucher and the response.
- **Nothing of it is in this repository,** in an artifact, in a cache or in a log. A job
  prints counts only, and no count of 1 to 9.
- **Only results are shown,** and the paper is named wherever a result built on the test
  appears.

## 3. The coupon test (MT-LIFT), which could not be used

The design first named another test for the discount question. This section keeps the record.

**This data set cannot be used any more.** A
[notice on the authors' page](https://github.com/MTDJDSP/MT-LIFT/issues/5), dated 13 Nov 2026
and signed as the authors, says that public access was withdrawn because of their company's
data privacy rules, and that requests for the data cannot be answered. The project found this
out on 25 Dec 2026, when its job tried to fetch the files and Google Drive asked for a
signed-in account. Nothing was downloaded. The rest of this section is kept as a record of what
the authors published. On 28 Dec 2026 the owner chose the voucher test of section 2 in its
place.

### Where it comes from

MT-LIFT is published by its authors on
[GitHub](https://github.com/MTDJDSP/MT-LIFT), with the files on Google Drive. It belongs to the
paper "Entire Chain Uplift Modeling with Context-Enhanced Learning for Intelligent Marketing" by
Huang and others, in the Companion Proceedings of the ACM Web Conference 2024, pages 226 to 234
([doi.org/10.1145/3589335.3648320](https://doi.org/10.1145/3589335.3648320)). The first version
of the paper is also on [arXiv](https://arxiv.org/abs/2402.03379v1). The authors withdrew the
arXiv copy on 23 Jan 2026 and gave further revision as the reason. The conference paper stays
published.

### What the authors say about it

Read on their GitHub page and in the paper on 25 Dec 2026:

- It comes from two months of coupon marketing for food delivery in the Meituan app.
- The coupons were handed out at random. This is what makes it a real test: the groups differ
  only by chance, so a difference in orders is caused by the coupon.
- Two files, `train.csv` and `test.csv`, with 5,541,842 rows together. The paper tests on the
  last week of the two months, which is probably how the two files are split.
- 102 columns: `treatment`, a number from 0 to 4 for the group; `click` and `conversion`, which
  say whether the customer clicked and whether they ordered; and 99 columns named `f0` to `f98`.
  These are the facts a model may use. The authors removed their meaning.
- 33.49% of the rows have a click and 6.82% have an order. With a coupon, the share of clicks is
  13.49 points higher and the share of orders 5.19 points higher than without.

### What they do not say

- **Which number means "no coupon".** The formulas in the paper call the group without a coupon
  group 0. No sentence says that `treatment = 0` in the file is that group.
- **What the other four groups got.** Five groups are named. How large each coupon was is not
  published.
- **Whether one customer appears in several rows.** The files have no customer column. If the
  same customer is in many rows, the results are less certain than the row count suggests.
- **A licence.** The GitHub page has no licence file. The paper says the data was released for
  future research, and the page asks users to cite the paper.

### What the published figures already tell

The authors' figures fix what the group without a coupon must look like. This is a calculation
from their figures, not a count in the file:

| | Without a coupon | With a coupon |
| --- | ---: | ---: |
| Share of rows with a click | about 23.75% | about 37.24% |
| Share of rows with an order | about 3.07% | about 8.26% |
| Share of all rows | about 28% | about 72% |

So the file itself could have settled the first open point: only one of the five groups can
have these shares. The job "Check the coupon test" was written for this. It was to download
the files to the temporary disk of the run, count rows, clicks and orders for each group, try
each group as "no coupon" and say which one gives the authors' figures, in totals only. **It
ran twice on 25 Dec 2026, and both runs stopped at the download**, because Google Drive did
not hand out the file. So nothing in this section has been confirmed in the files. The job
and its code were removed on 28 Dec 2026, when the voucher test took the place of this one.

### What it could have proved

The same as the voucher test: how much a discount changes what customers do on average, and
for which kinds of customers it changes little. It was about food delivery in China, and the
size of its coupons was not published either.

## What is still open

- **The meaning of the two sales channels.** See point 3 above. The competition's Data page and
  its forum on Kaggle may say it. They did not open for the automated reader, so someone who is
  signed in to Kaggle has to look.

## Data that was considered and is not used

| Data | Why it was looked at | Result |
| --- | --- | --- |
| dunnhumby "The Complete Journey" | The agreed replacement if H&M's rules had not allowed this use. About 2,500 households that shop often at one retailer, with every purchase over two years ([dunnhumby](https://www.dunnhumby.com/source-files/)). | Not needed. H&M's data stays. |
| The Hillstrom file | The replacement that the design named in case the coupon test could not be used. The published results of a test from 2008, in which a shop sent mailings to some of 64,000 of its own customers, chosen by chance ([description](https://www.tensorflow.org/datasets/catalog/hillstrom)). | Not used. On 28 Dec 2026 the owner chose the voucher test: it is about a discount, and this file is about mailings. Nothing of it was fetched. |
| The coupon test (MT-LIFT) | The design's first choice for the discount question. | Cannot be used: its authors withdrew public access in November 2026. Section 3 has the record. |
| Other public random tests | Looked at on 28 Dec 2026 through their public descriptions, before the owner was asked. | Not used. Each of them tests something other than a discount in a shop, such as advertising or messages to customers, or its data is made up. |

## How the facts were measured

The questions are eight SQL files in `dbt/analyses/`, named `describe_raw_1_purchases.sql` to
`describe_raw_8_missing_values.sql`. The job "Describe raw data"
(`.github/workflows/describe_raw.yml`) sends them to BigQuery and prints the answers as tables.
To run it again, open the **Actions** tab, choose **Describe raw data** and click
**Run workflow**.

- **Totals only.** The job refuses to print an answer with more than 300 rows or with anything
  that looks like a customer id. The logs of this repository are public.
- **The answers were checked against each other.** The two sales channels add up to all rows.
  The months add up to all rows. Customers with and without a purchase add up to all customers.
  The row counts equal the counts of the load job in [raw_data.md](raw_data.md).
- **Measured twice.** [The first run on the full tables](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/51804339619)
  and [the second](https://github.com/msaiabhinav/Shopper-Recommendation/actions/runs/51805102935)
  gave the same answers. The second added three facts about the length of the codes.
- **What it cost.** Nothing. The first run read 9.37 GiB. The second read 0.56 GiB, because
  BigQuery still had six of the eight answers. The first 1,024 GiB of a month are free.
