-- voucher_rule and voucher_rule_by_tenth count the customers of the voucher test by their
-- answer and by their tenth, for each of the three orders (step 3.2). The voucher test is
-- not H&M's data. This check counts both tables a second time, straight from the scores,
-- and by another route than the tables take: it never divides. A customer stands in tenth
-- t of their quarter if the customers before them, times ten, are fewer than t times the
-- customers of the quarter, and not fewer than t - 1 times. It returns a row for every
-- order with its answer or its tenth where something cannot be right:
--
--   a row is missing from a table, or a table has a row that it should not have
--   a count is not the count of the check where it may be said, or it is said although a
--   count of the row is 1 to 9 customers (the rule on small groups)
--   the customers of a row are not its customers with a voucher and without, added up
{% set counts = [
    'customers',
    'customers_with_voucher',
    'customers_with_voucher_who_responded',
    'customers_without_voucher',
    'customers_without_voucher_who_responded',
] %}

with customers as (
    select
        data_id,
        test_quarter,
        got_voucher,
        responded,
        tie_code
    from {{ ref('dim_voucher_customers') }}
),

scores as (
    select * from {{ source('ml', 'voucher_scores') }}
),

by_rule as (
    {% for rule_order, column in [
        (1, 'two_models_in_billionths'),
        (2, 'x_learner_in_billionths'),
        (3, 'likely_to_respond_in_billionths'),
    ] %}
    select
        {{ rule_order }} as rule_order,
        customers.test_quarter,
        customers.got_voucher,
        customers.responded,
        customers.tie_code,
        scores.{{ column }} as score_in_billionths
    from customers
    inner join scores
        on customers.data_id = scores.data_id
    {% if not loop.last %}
    union all
    {% endif %}
    {% endfor %}
),

counted_before as (
    select
        rule_order,
        got_voucher,
        responded,
        count(*) over (
            partition by rule_order, test_quarter
            order by score_in_billionths desc, tie_code asc
            rows between unbounded preceding and 1 preceding
        ) as customers_before,
        count(*) over (partition by rule_order, test_quarter) as customers_of_the_quarter
    from by_rule
),

in_tenths as (
    select
        rule_order,
        got_voucher,
        responded,
        case
            {% for tenth in range(1, 10) %}
            when customers_before * 10 < {{ tenth }} * customers_of_the_quarter then {{ tenth }}
            {% endfor %}
            else 10
        end as tenth
    from counted_before
),

all_rules as (
    {{ all_voucher_rules() }}
),

all_tenths as (
    {{ whole_numbers(1, 10, 'tenth') }}
),

all_answers as (
    {{ whole_numbers(1, 2, 'answer_order') }}
),

counted_by_tenth as (
    select
        rule_order,
        tenth,
        sum(got_voucher) as customers_with_voucher,
        sum(got_voucher * responded) as customers_with_voucher_who_responded,
        sum(1 - got_voucher) as customers_without_voucher,
        sum((1 - got_voucher) * responded) as customers_without_voucher_who_responded
    from in_tenths
    group by rule_order, tenth
),

expected_by_tenth as (
    select
        all_rules.rule_order,
        all_tenths.tenth,
        coalesce(counted_by_tenth.customers_with_voucher, 0) as customers_with_voucher,
        coalesce(counted_by_tenth.customers_with_voucher_who_responded, 0)
            as customers_with_voucher_who_responded,
        coalesce(counted_by_tenth.customers_without_voucher, 0) as customers_without_voucher,
        coalesce(counted_by_tenth.customers_without_voucher_who_responded, 0)
            as customers_without_voucher_who_responded,
        coalesce(counted_by_tenth.customers_with_voucher, 0)
        + coalesce(counted_by_tenth.customers_without_voucher, 0) as customers
    from all_rules
    cross join all_tenths
    left join counted_by_tenth
        on
            all_rules.rule_order = counted_by_tenth.rule_order
            and all_tenths.tenth = counted_by_tenth.tenth
),

expected_by_answer as (
    select
        all_rules.rule_order,
        all_answers.answer_order,
        coalesce(sum(expected_by_tenth.customers_with_voucher), 0) as customers_with_voucher,
        coalesce(sum(expected_by_tenth.customers_with_voucher_who_responded), 0)
            as customers_with_voucher_who_responded,
        coalesce(sum(expected_by_tenth.customers_without_voucher), 0)
            as customers_without_voucher,
        coalesce(sum(expected_by_tenth.customers_without_voucher_who_responded), 0)
            as customers_without_voucher_who_responded,
        coalesce(sum(expected_by_tenth.customers), 0) as customers
    from all_rules
    cross join all_answers
    left join expected_by_tenth
        on
            all_rules.rule_order = expected_by_tenth.rule_order
            and all_answers.answer_order = (
                case
                    when expected_by_tenth.tenth <= {{ var('voucher_rule_tenths_with_a_yes') }}
                        then 1
                    else 2
                end
            )
    group by all_rules.rule_order, all_answers.answer_order
)

select
    coalesce(expected.rule_order, found.rule_order) as rule_order,
    'answer' as counted_by,
    coalesce(expected.answer_order, found.answer_order) as place
from expected_by_answer as expected
full outer join {{ ref('voucher_rule') }} as found
    on
        expected.rule_order = found.rule_order
        and expected.answer_order = found.answer_order
where
    expected.rule_order is null
    or found.rule_order is null
    {% for name in counts %}
    or found.{{ name }} is distinct from (
        case
            when
                {{ voucher_counts_may_be_said(
                    'expected.customers_with_voucher',
                    'expected.customers_with_voucher_who_responded',
                    'expected.customers_without_voucher',
                    'expected.customers_without_voucher_who_responded'
                ) }}
                then expected.{{ name }}
        end
    )
    {% endfor %}

union all

select
    coalesce(expected.rule_order, found.rule_order) as rule_order,
    'tenth' as counted_by,
    coalesce(expected.tenth, found.tenth) as place
from expected_by_tenth as expected
full outer join {{ ref('voucher_rule_by_tenth') }} as found
    on
        expected.rule_order = found.rule_order
        and expected.tenth = found.tenth
where
    expected.rule_order is null
    or found.rule_order is null
    {% for name in counts %}
    or found.{{ name }} is distinct from (
        case
            when
                {{ voucher_counts_may_be_said(
                    'expected.customers_with_voucher',
                    'expected.customers_with_voucher_who_responded',
                    'expected.customers_without_voucher',
                    'expected.customers_without_voucher_who_responded'
                ) }}
                then expected.{{ name }}
        end
    )
    {% endfor %}
