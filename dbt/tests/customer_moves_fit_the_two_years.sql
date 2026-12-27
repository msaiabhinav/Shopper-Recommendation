-- The table of moves tells the same story as question 6 of step 1.2, in more detail.
-- Question 6 sorts every customer who bought in year 1 or year 2 into three groups: kept
-- (bought in both years), lost (in year 1 only) and new (in year 2 only). customer_moves
-- sorts the same customers by their group on the earlier and on the later day. The two were
-- counted in different ways, so they have to agree. This check returns a row for everything
-- that cannot be right:
--
--   kept   the customers who were in a group that bought in year 1 and are in a group that
--          bought in year 2 are not the kept customers of customers_across_years
--   lost   the customers who were in a group that bought in year 1 and are "Gone" a year
--          later are not its lost customers
--   new    the customers who were in "Gone or No purchase yet" and are in a group that bought
--          in year 2 are not its new customers
--   the customers who were in "Gone or No purchase yet" and are in "No purchase yet" a year
--   later are not the customers of the file without any purchase in the data
--
-- Each line is asked only where every count that it adds up is shown.
--
-- The numbers of the groups: on the earlier day 7 is "Gone or No purchase yet", and the
-- other five bought in year 1. On the later day 7 is "Gone" and 8 is "No purchase yet", and
-- the other six bought in year 2.
with from_the_moves as (
    select
        sum(
            case
                when earlier_group_order != 7 and later_group_order <= 6 then customers
                else 0
            end
        ) as kept_customers,
        sum(
            case
                when earlier_group_order != 7 and later_group_order <= 6 and customers is null
                    then 1
                else 0
            end
        ) as kept_not_shown,
        sum(
            case
                when earlier_group_order != 7 and later_group_order = 7 then customers
                else 0
            end
        ) as lost_customers,
        sum(
            case
                when earlier_group_order != 7 and later_group_order = 7 and customers is null
                    then 1
                else 0
            end
        ) as lost_not_shown,
        sum(
            case
                when earlier_group_order = 7 and later_group_order <= 6 then customers
                else 0
            end
        ) as new_customers,
        sum(
            case
                when earlier_group_order = 7 and later_group_order <= 6 and customers is null
                    then 1
                else 0
            end
        ) as new_not_shown,
        sum(
            case
                when earlier_group_order = 7 and later_group_order = 8 then customers
                else 0
            end
        ) as never_bought,
        sum(
            case
                when earlier_group_order = 7 and later_group_order = 8 and customers is null
                    then 1
                else 0
            end
        ) as never_bought_not_shown
    from {{ ref('customer_moves') }}
),

-- A group of question 6 without any customer has no row there.
question_6 as (
    select
        coalesce(sum(case when group_order = 1 then customers end), 0) as kept_customers,
        coalesce(sum(case when group_order = 2 then customers end), 0) as lost_customers,
        coalesce(sum(case when group_order = 3 then customers end), 0) as new_customers
    from {{ ref('customers_across_years') }}
),

in_the_file as (
    select count(*) as customers
    from {{ ref('dim_customers') }}
),

who_bought as (
    select count(distinct customer_key) as customers
    from {{ ref('fct_customer_week') }}
)

select 'the kept customers of question 6 are not the ones of the table of moves'
    as what_is_wrong
from from_the_moves
cross join question_6
where from_the_moves.kept_not_shown = 0
    and from_the_moves.kept_customers != question_6.kept_customers

union all

select 'the lost customers of question 6 are not the ones of the table of moves'
    as what_is_wrong
from from_the_moves
cross join question_6
where from_the_moves.lost_not_shown = 0
    and from_the_moves.lost_customers != question_6.lost_customers

union all

select 'the new customers of question 6 are not the ones of the table of moves'
    as what_is_wrong
from from_the_moves
cross join question_6
where from_the_moves.new_not_shown = 0
    and from_the_moves.new_customers != question_6.new_customers

union all

select 'the customers without any purchase are not the ones of the table of moves'
    as what_is_wrong
from from_the_moves
cross join in_the_file
cross join who_bought
where from_the_moves.never_bought_not_shown = 0
    and from_the_moves.never_bought != in_the_file.customers - who_bought.customers
