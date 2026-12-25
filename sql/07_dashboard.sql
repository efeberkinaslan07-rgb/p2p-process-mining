-- Write the two CSV files behind the Tableau dashboard to data/dashboard.
-- Needs the tables from 01, 03, 04 and 05. Run from the project root with psql.

-- One row per order item. Each question uses its own set of items (see the reports),
-- so the columns of a question are empty for items outside that set.
drop table if exists dashboard_items;
create table dashboard_items as
with usual as (
    select vendor, percentile_cont(0.5) within group (order by days_to_payment) as usual_days
    from invoice_items
    where not blocked
    group by vendor
    having count(*) >= 20
)
select
    c.case_id as item_id,
    c.vendor,
    coalesce(c.spend_area, 'Not stated') as spend_area,
    c.item_type,
    -- question 1
    case when i.blocked then 'Blocked' when not i.blocked then 'Not blocked' end as block_status,
    round(i.days_to_payment::numeric, 2) as days_invoice_to_payment,
    case
        when i.blocked and i.days_blocked > u.usual_days then 'Removed late'
        when i.blocked and i.days_blocked <= u.usual_days then 'Removed in time'
    end as block_removal,
    -- question 2
    case when o.changed then 'Changed' when not o.changed then 'Not changed' end as change_status,
    case when o.comparable then round(o.days_to_payment::numeric, 2) end as days_order_to_payment,
    -- question 3
    case when n.late then '30 days or more' when not n.late then 'Under 30 days' end as invoice_entry,
    round(n.days_to_entry::numeric, 2) as days_goods_to_entry
from cases c
left join invoice_items i on i.case_id = c.case_id
left join order_items o on o.case_id = c.case_id
left join entry_items n on n.case_id = c.case_id
left join usual u on u.vendor = c.vendor
where i.case_id is not null or o.case_id is not null or n.case_id is not null;

-- Extra days until payment: all items together against items of the same vendor
drop table if exists dashboard_comparison;
create table dashboard_comparison as
with samples as (
    select 'Payment block' as topic, 1 as step, 'All vendors together' as comparison,
           'all' as vendor, blocked as affected, days_to_payment as days
    from invoice_items
    union all
    select 'Payment block', 2, 'Inside the same vendor', vendor, blocked, days_to_payment
    from invoice_items
    union all
    select 'Price or quantity change', 1, 'All vendors together', 'all', changed, days_to_payment
    from order_items where comparable
    union all
    select 'Price or quantity change', 2, 'Inside the same vendor', vendor, changed, days_to_payment
    from order_items where comparable
    union all
    select 'Price or quantity change', 3, 'Same vendor, changed in the first 7 days', vendor,
           coalesce(first_change < ordered + interval '7 days', false), days_to_payment
    from order_items where comparable and days_to_goods >= 7
),
per_vendor as (
    select
        topic, step, comparison, vendor,
        count(*) filter (where affected) as affected_items,
        percentile_cont(0.5) within group (order by days) filter (where affected)
            - percentile_cont(0.5) within group (order by days) filter (where not affected) as extra_days
    from samples
    group by topic, step, comparison, vendor
    having count(*) filter (where affected) >= 20 and count(*) filter (where not affected) >= 20
)
select
    topic, step, comparison,
    sum(affected_items) as affected_items,
    round((sum(affected_items * extra_days) / sum(affected_items))::numeric, 1) as extra_days
from per_vendor
group by topic, step, comparison
order by topic, step;

\copy (select * from dashboard_items order by item_id) to 'data/dashboard/items.csv' with (format csv, header true)
\copy (select * from dashboard_comparison order by topic, step) to 'data/dashboard/comparison.csv' with (format csv, header true)
