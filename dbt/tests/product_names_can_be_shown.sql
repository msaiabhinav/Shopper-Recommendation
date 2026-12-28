-- Step 4.3 shows the ranked lists of a few example customers with the products by name
-- (customer_example_lists): the name of each product, what kind of thing it is, and its
-- colour. Each of the three is shown as the product table has it, without the blanks at
-- its ends. This check makes sure that all three can be shown in a table of a page and in
-- the log of a job, for every product. It returns every product of which one of the three:
--
--   is missing, or is empty once the blanks at its ends are taken away
--   is longer than 80 characters
--   holds a line break or a tab. A log is read line by line, so a name with a line break
--   would arrive as two halves.
--
-- The job that prints the tables refuses the same things, and every other character that
-- cannot be printed (PRODUCT_NAME in src/retail/reports/answers.py). This check looks at
-- all products, so a name that the job would refuse is found here, on every build, and not
-- only when one of the examples happens to have it on their list.
with words as (
    select
        article_id,
        prod_name as shown_word,
        'the name of a product cannot be shown as it is' as what_is_wrong
    from {{ ref('dim_articles') }}

    union all

    select
        article_id,
        product_type_name as shown_word,
        'the type of a product cannot be shown as it is' as what_is_wrong
    from {{ ref('dim_articles') }}

    union all

    select
        article_id,
        colour_group_name as shown_word,
        'the colour of a product cannot be shown as it is' as what_is_wrong
    from {{ ref('dim_articles') }}
)

select
    article_id,
    what_is_wrong
from words
where shown_word is null
    or length(trim(shown_word)) < 1
    or length(trim(shown_word)) > 80
    or strpos(shown_word, chr(10)) > 0
    or strpos(shown_word, chr(13)) > 0
    or strpos(shown_word, chr(9)) > 0
