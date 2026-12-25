-- Title: Customers
--
-- One answer row per fact about the customers table.
with customers as (
    select
        customer_id,
        postal_code,
        age,
        safe_cast(age as float64) as age_number
    from {{ source('raw', 'customers') }}
),

totals as (
    select
        count(*) as n_rows,
        count(distinct customer_id) as different_ids,
        countif(not coalesce(regexp_contains(customer_id, r'^[0-9a-f]+$'), false))
            as ids_in_another_form,
        min(length(customer_id)) as shortest_id,
        max(length(customer_id)) as longest_id,
        countif(age is null) as ages_no_value,
        countif(age = '') as ages_empty_text,
        countif(age is not null and age != '' and age_number is null) as ages_not_a_number,
        countif(age_number != floor(age_number)) as ages_not_whole,
        countif(regexp_contains(age, r'\.')) as ages_written_with_a_point,
        min(age_number) as youngest,
        max(age_number) as oldest,
        avg(age_number) as mean_age,
        countif(age_number < 18) as under_18,
        count(distinct postal_code) as postal_codes,
        countif(postal_code is null) as postal_codes_no_value,
        countif(postal_code = '') as postal_codes_empty_text,
        countif(not coalesce(regexp_contains(postal_code, r'^[0-9a-f]+$'), false))
            as postal_codes_in_another_form,
        min(length(postal_code)) as shortest_postal_code,
        max(length(postal_code)) as longest_postal_code
    from customers
),

-- The postal code that the most customers share. Only its number of customers is shown.
largest_postal_code as (
    select count(*) as customers_there
    from customers
    group by postal_code
    order by customers_there desc
    limit 1
),

middle as (
    select distinct percentile_cont(age_number, 0.5) over () as median_age
    from customers
)

select
    item.name as fact,
    item.value as value
from totals
cross join largest_postal_code
cross join middle
cross join
    unnest([
        struct(1 as position, 'Rows' as name, format("%'d", n_rows) as value),
        struct(2, 'Different customer ids', format("%'d", different_ids)),
        struct(
            3,
            'Ids that are not made of the characters 0-9 and a-f only',
            format("%'d", ids_in_another_form)
        ),
        struct(4, 'Shortest id, in characters', format("%'d", shortest_id)),
        struct(5, 'Longest id, in characters', format("%'d", longest_id)),
        struct(6, 'Age: no value (NULL)', format("%'d", ages_no_value)),
        struct(7, 'Age: empty text', format("%'d", ages_empty_text)),
        struct(8, 'Age: text that is not a number', format("%'d", ages_not_a_number)),
        struct(9, 'Age: not a whole number', format("%'d", ages_not_whole)),
        struct(10, 'Age: written with a decimal point, like 24.0', format("%'d", ages_written_with_a_point)),
        struct(11, 'Youngest age', format('%.0f', youngest)),
        struct(12, 'Oldest age', format('%.0f', oldest)),
        struct(13, 'Mean age', format('%.1f', mean_age)),
        struct(14, 'Median age', format('%.1f', median_age)),
        struct(15, 'Customers younger than 18', format("%'d", under_18)),
        struct(16, 'Different postal codes', format("%'d", postal_codes)),
        struct(17, 'Postal code: no value (NULL)', format("%'d", postal_codes_no_value)),
        struct(18, 'Postal code: empty text', format("%'d", postal_codes_empty_text)),
        struct(19, 'Customers who share the most common postal code', format("%'d", customers_there)),
        struct(
            20,
            'Postal codes that are not made of the characters 0-9 and a-f only',
            format("%'d", postal_codes_in_another_form)
        ),
        struct(21, 'Shortest postal code, in characters', format("%'d", shortest_postal_code)),
        struct(22, 'Longest postal code, in characters', format("%'d", longest_postal_code))
    ]) as item
order by item.position
