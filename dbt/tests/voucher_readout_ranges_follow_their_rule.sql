-- discount_readout shows the share of each group who responded, with the range in which
-- the true share lies with 95 percent confidence. This check makes sure that a share and
-- its range fit together. It returns a row for every group where they do not:
--
--   the share is not the customers who responded divided by the customers of the group
--   the range does not hold its share, or it leaves the space between 0 and 1
--   an end of the range is not where the rule of the range puts it
--   a group that nobody is in, or that the rule on small groups hides, has a share or a
--   range all the same
--
-- The range is the Wilson score interval, and it has a plain test. Its two ends are the
-- two shares e for which the distance to the measured share p is exactly z standard errors
-- of e: (p - e) * (p - e) = z * z * e * (1 - e) / customers. So this check does not repeat
-- the formula of the table. It puts each end into that equation.
{% set z = var('z_of_95_percent') %}

select
    part_order,
    group_order
from {{ ref('discount_readout') }}
where
    (
        customers > 0
        and (
            share_responded is null
            or share_lowest is null
            or share_highest is null
            or abs(share_responded - customers_who_responded / nullif(customers, 0)) > 1e-12
            or share_lowest < 0
            or share_highest > 1
            or share_lowest > share_responded
            or share_highest < share_responded
            or abs(
                power(share_responded - share_lowest, 2)
                - {{ z }} * {{ z }} * share_lowest * (1 - share_lowest) / nullif(customers, 0)
            ) > 1e-12
            or abs(
                power(share_highest - share_responded, 2)
                - {{ z }} * {{ z }} * share_highest * (1 - share_highest) / nullif(customers, 0)
            ) > 1e-12
        )
    )
    or (
        (customers = 0 or customers is null)
        and (
            share_responded is not null
            or share_lowest is not null
            or share_highest is not null
        )
    )
    or (customers is null and customers_who_responded is not null)
    or (customers is not null and customers_who_responded is null)
