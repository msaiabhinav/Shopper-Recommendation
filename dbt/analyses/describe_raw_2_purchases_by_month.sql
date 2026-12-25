-- Title: Purchases by month
--
-- One answer row per month. The first and last day show whether a month is complete.
select
    substr(t_dat, 1, 7) as calendar_month,
    min(t_dat) as first_day,
    max(t_dat) as last_day,
    format("%'d", count(*)) as purchases,
    format("%'d", count(distinct customer_id)) as customers_who_bought,
    format("%'d", count(distinct article_id)) as products_sold,
    format('%.1f%%', 100 * countif(sales_channel_id = '2') / count(*)) as share_of_channel_2
from {{ source('raw', 'transactions_train') }}
group by calendar_month
order by calendar_month
