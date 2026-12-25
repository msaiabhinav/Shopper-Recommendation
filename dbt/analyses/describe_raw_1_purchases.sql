-- Title: Purchases (transactions_train)
--
-- One answer row per fact about the whole purchases table.
--
-- The first part, "lines", folds rows that are equal in every column into one row and keeps
-- how often each appeared. That shows how many rows are repeats, and BigQuery has to read the
-- table only once. Everything after it counts from "lines".
--
-- Every column of the raw tables is text, so numbers and dates are tested with safe_cast:
-- it gives no value, and no error, when a text is not a number or a date.
with lines as (
    select
        t_dat,
        customer_id,
        article_id,
        price,
        sales_channel_id,
        count(*) as copies
    from {{ source('raw', 'transactions_train') }}
    group by t_dat, customer_id, article_id, price, sales_channel_id
),

totals as (
    select
        sum(copies) as n_rows,
        count(*) as different_rows,
        countif(copies > 1) as rows_that_repeat,
        max(copies) as most_copies,
        min(t_dat) as first_day,
        max(t_dat) as last_day,
        count(distinct t_dat) as days_with_purchases,
        sum(if(safe_cast(t_dat as date) is null, copies, 0)) as days_not_a_date,
        sum(if(coalesce(regexp_contains(t_dat, r'^\d\d\d\d-\d\d-\d\d$'), false), 0, copies))
            as days_in_another_form,
        count(distinct customer_id) as customers,
        count(distinct article_id) as products,
        count(distinct concat(customer_id, ' ', t_dat)) as shopping_days,
        sum(if(safe_cast(price as float64) is null, copies, 0)) as prices_not_a_number,
        sum(if(safe_cast(price as float64) <= 0, copies, 0)) as prices_zero_or_less,
        min(safe_cast(price as float64)) as lowest_price,
        max(safe_cast(price as float64)) as highest_price,
        sum(safe_cast(price as float64) * copies)
        / sum(if(safe_cast(price as float64) is null, 0, copies)) as mean_price,
        count(distinct price) as different_prices,
        sum(if(sales_channel_id = '1', copies, 0)) as channel_1,
        sum(if(sales_channel_id = '2', copies, 0)) as channel_2,
        sum(if(coalesce(sales_channel_id in ('1', '2'), false), 0, copies)) as channel_other,
        sum(
            if(
                t_dat is null or customer_id is null or article_id is null
                or price is null or sales_channel_id is null,
                copies,
                0
            )
        ) as rows_with_no_value,
        sum(
            if(
                t_dat = '' or customer_id = '' or article_id = ''
                or price = '' or sales_channel_id = '',
                copies,
                0
            )
        ) as rows_with_empty_text
    from lines
)

select
    item.name as fact,
    item.value as value
from totals
cross join
    unnest([
        struct(1 as position, 'Rows' as name, format("%'d", n_rows) as value),
        struct(2, 'First day', first_day),
        struct(3, 'Weekday of the first day', format_date('%A', safe_cast(first_day as date))),
        struct(4, 'Last day', last_day),
        struct(5, 'Weekday of the last day', format_date('%A', safe_cast(last_day as date))),
        struct(
            6,
            'Days from the first to the last day',
            format(
                "%'d",
                date_diff(safe_cast(last_day as date), safe_cast(first_day as date), day) + 1
            )
        ),
        struct(7, 'Days with at least one purchase', format("%'d", days_with_purchases)),
        struct(8, 'Rows whose day is not a date', format("%'d", days_not_a_date)),
        struct(9, 'Rows whose day is not written as 2020-01-31', format("%'d", days_in_another_form)),
        struct(10, 'Customers with at least one purchase', format("%'d", customers)),
        struct(11, 'Products bought at least once', format("%'d", products)),
        struct(12, 'Shopping days (one customer on one day)', format("%'d", shopping_days)),
        struct(13, 'Rows per shopping day, on average', format('%.2f', n_rows / shopping_days)),
        struct(14, 'Different rows', format("%'d", different_rows)),
        struct(15, 'Rows that are a repeat of another row', format("%'d", n_rows - different_rows)),
        struct(16, 'Different rows that appear more than once', format("%'d", rows_that_repeat)),
        struct(17, 'Most copies of one row', format("%'d", most_copies)),
        struct(18, 'Rows whose price is not a number', format("%'d", prices_not_a_number)),
        struct(19, 'Rows whose price is zero or less', format("%'d", prices_zero_or_less)),
        struct(20, 'Lowest price', format('%.6f', lowest_price)),
        struct(21, 'Highest price', format('%.6f', highest_price)),
        struct(22, 'Mean price', format('%.6f', mean_price)),
        struct(23, 'Different prices', format("%'d", different_prices)),
        struct(24, 'Rows with sales channel 1', format("%'d", channel_1)),
        struct(25, 'Rows with sales channel 2', format("%'d", channel_2)),
        struct(26, 'Share of sales channel 2', format('%.2f%%', 100 * channel_2 / n_rows)),
        struct(27, 'Rows with another sales channel', format("%'d", channel_other)),
        struct(28, 'Rows where a column has no value (NULL)', format("%'d", rows_with_no_value)),
        struct(29, 'Rows where a column is empty text', format("%'d", rows_with_empty_text))
    ]) as item
order by item.position
