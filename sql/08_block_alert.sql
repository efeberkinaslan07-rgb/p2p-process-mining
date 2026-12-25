-- How many alerts would a warning about late payment blocks have raised?
-- Needs the table from 01_invoice_items.sql.
--
-- The rule: warn when an item is still blocked a given number of days before the vendor is usually paid.
-- "Usually paid" is the vendor's median for unblocked items, as in question 1. It comes from the same
-- data the rule is tested on, so real alerts would probably be somewhat less accurate.

with usual as (
    select vendor, percentile_cont(0.5) within group (order by days_to_payment) as usual_days
    from invoice_items
    where not blocked
    group by vendor
    having count(*) >= 20
),
blocked_items as (
    select i.vendor, c.purchasing_document, i.days_blocked, u.usual_days
    from invoice_items i
    join usual u on u.vendor = i.vendor
    join cases c on c.case_id = i.case_id
    where i.blocked
),
rules as (
    select 3 as days_before union all select 7 union all select 14
),
alerts as (
    select r.days_before, b.*
    from blocked_items b
    cross join rules r
    where b.days_blocked > greatest(0, b.usual_days - r.days_before)
)
select
    days_before,
    count(*) as alerted_items,
    count(distinct purchasing_document) as alerted_orders,
    -- the invoices were recorded from January to September 2018, which is 39 weeks
    round(count(distinct purchasing_document) / 39.0) as orders_per_week,
    round(100.0 * count(*) filter (where days_blocked > usual_days) / count(*)) as percent_late_without_action
from alerts
group by days_before
order by days_before;
