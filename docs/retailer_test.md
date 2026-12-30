# The test a retailer should run

<!-- This page is written by src/retail/reports/retailer_test_page.py from the saved
     result tables. Change that file and run it again. Do not change this page by hand. -->

**This page is a design on paper. The project runs no test:** it has no customers, offers no
discount and sends nothing to anybody. H&M's data never says who was offered a discount, so it
cannot show what a discount changes. Only a test in which chance decides who is offered one can.
This is how a retailer with customers of its own would run it.

**Why a test.** The [discount score](discount_score.md) passed one of its two pass lines and missed
the other, so a yes is a hint for a person and no finding that a discount works. On another shop's
real test, where a voucher did raise the response ([step 3.1](voucher_test.md), with a caution;
paper: [DESCN](https://arxiv.org/abs/2207.09920), KDD 2022), a yes or no rule could not be told from
a random choice with 181,669 customers, and a simple order by who responds came out ahead of it
([step 3.2](voucher_rule.md)). That shop says nothing about H&M's customers, only that a rule needs
a large test of its own.

## The design

- **Who.** Every customer of the week's list, once. The list and each yes or no are fixed before the
  draw.
- **The draw.** Inside each answer chance alone decides: one in two of the customers with a yes is
  offered the discount, and one in ten of those with a no. The others are held back and get no
  offer.
- **The offer.** One discount for everybody who is drawn, of a size that a person decides.
- **Counted.** Whether a customer bought at least one piece in the week of the test, a week without
  a price cut for everybody. Everybody drawn counts, whether they used the offer or not.
- **Shown next to it.** Pieces bought, what the customers paid after the discount, and the purchases
  of the four weeks after.

## The two questions

1. **Does the offer bring in customers with a yes?** The share of buyers among the offered, minus
   the share among the held back, with its 95 percent range ([as in step 3.1](voucher_test.md)). It
   does if the whole range lies above zero. A range that holds zero means that no effect was found,
   not that there is none.
2. **Is a discount better spent on a yes than on a no?** Of 100 customers who bought with the offer,
   how many would have bought without it. It is if that figure is lower for a yes, by the whole 95
   percent range. The comparison is in proportion, because customers with a no buy 5.7 times as
   often on their own.

## How small an effect one week could find

The customers of [the final list](final_list.md) and their buying in the 12 weeks of [the score's
test](discount_score.md) stand in for a retailer's own:

| Answer | Customers | Offered | Held back | Bought in their week | Smallest rise it would find |
| --- | ---: | ---: | ---: | ---: | ---: |
| Yes | 37,400 | 18,700 | 18,700 | 1.3% | 0.35 points, or 27% more buyers |
| No | 955,132 | 95,513 | 859,619 | 7.3% | 0.25 points, or 3.5% more buyers |

"Would find" means in four of five such tests. The side with a yes is the weak one: about 240 of its
18,700 held-back customers buy in a week. So question 2 is settled only if the offer lifts buying
about 1.3 times as much for a yes as for a no. Four times as many customers would find a rise half
as large.

## What is fixed, and what the test cannot say

- **Written down first:** the customers, the draw, the questions, the ranges and the words of every
  verdict.
- **The balance first:** if the offered and the held back are not alike in what the list knew before
  the draw, nothing is called an effect of the offer.
- **One reading**, when the week and the four weeks after it are over: a test stopped when it looks
  good finds effects that are not there.
- **One discount, one week, one season, one retailer's customers:** the test answers for nothing
  else.
- **A rise in buyers is no gain by itself.** The offer pays only if the extra buyers bring more,
  after the discount, than the discount costs on buyers who would have bought anyway. The retailer
  counts that in its own money.

Every choice and the arithmetic: [decisions.md](decisions.md), "Step 3.3, second half". A personal
project on H&M's public competition data. H&M has no part in it.
