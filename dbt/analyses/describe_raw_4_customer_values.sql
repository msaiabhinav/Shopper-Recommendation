-- Title: Customers: every value of four columns
--
-- These four columns hold a handful of labels each, so every value can be listed with the
-- number of customers that have it.
with picked as (
    select
        'FN' as column_name,
        FN as raw_value
    from {{ source('raw', 'customers') }}
    union all
    select
        'Active' as column_name,
        Active as raw_value
    from {{ source('raw', 'customers') }}
    union all
    select
        'club_member_status' as column_name,
        club_member_status as raw_value
    from {{ source('raw', 'customers') }}
    union all
    select
        'fashion_news_frequency' as column_name,
        fashion_news_frequency as raw_value
    from {{ source('raw', 'customers') }}
)

select
    column_name,
    case
        when raw_value is null then '(no value: NULL)'
        when raw_value = '' then '(empty text)'
        else raw_value
    end as value,
    format("%'d", count(*)) as customers,
    format('%.2f%%', 100 * count(*) / sum(count(*)) over (partition by column_name)) as share
from picked
group by column_name, raw_value
order by column_name, count(*) desc
