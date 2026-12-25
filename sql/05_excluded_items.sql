-- Check on question 1: does the result change when the items it left out are included?
-- Needs the table from 01_invoice_items.sql.
-- All dates in 2018 or 2019, first invoice recorded before October 2018.

drop table if exists all_invoiced_items;
create table all_invoiced_items as
with item_times as (
    select
        case_id,
        max(cumulative_net_worth_eur) as value_eur,
        min(event_time) as first_event,
        max(event_time) as last_event,
        min(event_time) filter (where activity = 'Record Invoice Receipt') as invoice_recorded,
        max(event_time) filter (where activity = 'Clear Invoice')          as paid,
        count(*) filter (where activity = 'Remove Payment Block') > 0      as blocked
    from events
    group by case_id
)
select
    t.case_id,
    c.vendor,
    t.value_eur,
    t.blocked,
    extract(epoch from (t.paid - t.invoice_recorded)) / 86400 as days_to_payment,
    t.case_id in (select case_id from invoice_items) as included
from item_times t
join cases c on c.case_id = t.case_id
where t.first_event >= timestamp '2018-01-01'
  and t.last_event < timestamp '2020-01-01'
  and t.invoice_recorded < timestamp '2018-10-01';

-- Without fresh statistics PostgreSQL can badly misjudge the size of this table.
analyze all_invoiced_items;

-- 1. Who was left out?
select
    included,
    count(*) as items,
    round(100.0 * count(*) / sum(count(*)) over (), 1) as percent_of_items,
    round((100 * sum(value_eur) / sum(sum(value_eur)) over ())::numeric, 1) as percent_of_value,
    round(100.0 * count(*) filter (where blocked) / count(*), 1) as blocked_percent
from all_invoiced_items
group by included
order by included;

-- 2. Extra days for blocked items inside the same vendor, by median and by mean
with samples as (
    select 'question 1 items' as sample, * from all_invoiced_items where included
    union all
    select 'all paid items', * from all_invoiced_items where days_to_payment >= 0
),
per_vendor as (
    select
        sample,
        vendor,
        count(*) filter (where blocked) as blocked_items,
        percentile_cont(0.5) within group (order by days_to_payment) filter (where blocked)
            - percentile_cont(0.5) within group (order by days_to_payment) filter (where not blocked) as extra_median,
        avg(days_to_payment) filter (where blocked)
            - avg(days_to_payment) filter (where not blocked) as extra_mean
    from samples
    group by sample, vendor
    having count(*) filter (where blocked) >= 20 and count(*) filter (where not blocked) >= 20
)
select
    sample,
    count(*) as vendors,
    sum(blocked_items) as blocked_items,
    round((sum(blocked_items * extra_median) / sum(blocked_items))::numeric, 1) as extra_days_by_median,
    round((sum(blocked_items * extra_mean) / sum(blocked_items))::numeric, 1) as extra_days_by_mean
from per_vendor
group by sample
order by sample;
