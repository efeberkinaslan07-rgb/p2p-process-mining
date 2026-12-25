-- Question 2: where do price and quantity changes occur, and do changed orders take longer?

-- Order items created before October 2018, all dates in 2018 or 2019.
-- "comparable" marks the items used for durations: goods received, then one invoice
-- (recorded before October 2018, not cancelled), then one payment.
drop table if exists order_items;
create table order_items as
with item_times as (
    select
        case_id,
        min(event_time) as first_event,
        max(event_time) as last_event,
        min(event_time) filter (where activity = 'Create Purchase Order Item') as ordered,
        min(event_time) filter (where activity = 'Record Goods Receipt')       as goods_received,
        min(event_time) filter (where activity = 'Record Invoice Receipt')     as invoice_recorded,
        max(event_time) filter (where activity = 'Clear Invoice')              as paid,
        min(event_time) filter (where activity in ('Change Price', 'Change Quantity')) as first_change,
        count(*) filter (where activity = 'Change Price')           as price_changes,
        count(*) filter (where activity = 'Change Quantity')        as quantity_changes,
        count(*) filter (where activity = 'Record Invoice Receipt') as invoices,
        count(*) filter (where activity = 'Clear Invoice')          as payments,
        count(*) filter (where activity = 'Cancel Invoice Receipt') as cancellations,
        count(*) filter (where activity = 'Remove Payment Block')   as block_removals
    from events
    group by case_id
)
select
    t.case_id,
    c.vendor,
    c.spend_area,
    c.item_type,
    t.ordered,
    t.goods_received,
    t.invoice_recorded,
    t.first_change,
    t.price_changes > 0         as price_changed,
    t.quantity_changes > 0      as quantity_changed,
    t.first_change is not null  as changed,
    t.block_removals > 0        as blocked,
    extract(epoch from (t.goods_received - t.ordered)) / 86400 as days_to_goods,
    extract(epoch from (t.paid - t.ordered)) / 86400           as days_to_payment,
    coalesce(
        t.invoices = 1 and t.payments = 1 and t.cancellations = 0
        and t.goods_received <= t.invoice_recorded
        and t.paid >= t.invoice_recorded
        and t.invoice_recorded < timestamp '2018-10-01',
        false
    ) as comparable
from item_times t
join cases c on c.case_id = t.case_id
where t.first_event >= timestamp '2018-01-01'
  and t.last_event < timestamp '2020-01-01'
  and t.ordered < timestamp '2018-10-01';

-- Without fresh statistics PostgreSQL can badly misjudge the size of this table.
analyze order_items;

-- 1. How many items were changed?
select
    count(*) as items,
    count(*) filter (where changed) as changed_items,
    round(100.0 * count(*) filter (where changed) / count(*), 1) as changed_percent,
    count(*) filter (where price_changed) as price_changed,
    count(*) filter (where quantity_changed) as quantity_changed,
    count(*) filter (where price_changed and quantity_changed) as both_changed
from order_items;

-- 2. Changes by spend area
select
    spend_area,
    count(*) as items,
    round(100.0 * count(*) filter (where changed) / count(*), 1) as changed_percent,
    round(100.0 * count(*) filter (where price_changed) / count(*), 1) as price_percent,
    round(100.0 * count(*) filter (where quantity_changed) / count(*), 1) as quantity_percent,
    round(100.0 * count(*) filter (where changed) / sum(count(*) filter (where changed)) over (), 1) as percent_of_all_changed
from order_items
group by spend_area
having count(*) >= 500
order by count(*) filter (where changed) desc;

-- 3. Changes by item type
select
    item_type,
    count(*) as items,
    round(100.0 * count(*) filter (where changed) / count(*), 1) as changed_percent
from order_items
group by item_type
having count(*) >= 500
order by changed_percent desc;

-- 4. Vendors with the most changed items
select
    vendor,
    mode() within group (order by spend_area) as main_spend_area,
    count(*) as items,
    count(*) filter (where changed) as changed_items,
    round(100.0 * count(*) filter (where changed) / count(*), 1) as changed_percent,
    round(100.0 * count(*) filter (where changed) / sum(count(*) filter (where changed)) over (), 1) as percent_of_all_changed
from order_items
group by vendor
order by changed_items desc, vendor
limit 10;

-- 5. Durations of changed and unchanged items
select
    changed,
    count(*) as items,
    round((percentile_cont(0.5) within group (order by days_to_goods))::numeric, 1)   as median_days_to_goods,
    round((percentile_cont(0.5) within group (order by days_to_payment))::numeric, 1) as median_days_to_payment
from order_items
where comparable
group by changed
order by changed;

-- 6. The same comparison inside each vendor, weighted by the vendor's changed items
with per_vendor as (
    select
        vendor,
        count(*) filter (where changed)     as changed_items,
        count(*) filter (where not changed) as other_items,
        percentile_cont(0.5) within group (order by days_to_payment) filter (where changed)     as changed_days,
        percentile_cont(0.5) within group (order by days_to_payment) filter (where not changed) as other_days
    from order_items
    where comparable
    group by vendor
)
select
    count(*) as vendors,
    count(*) filter (where changed_days > other_days) as vendors_slower_when_changed,
    sum(changed_items) as changed_items,
    round((sum(changed_items * (changed_days - other_days)) / sum(changed_items))::numeric, 1) as extra_days,
    round((percentile_cont(0.5) within group (order by changed_days - other_days))::numeric, 1) as median_vendor_extra_days
from per_vendor
where changed_items >= 20 and other_items >= 20;

-- 7. A slow order has more time to be changed, which inflates query 6.
--    Here every item was still undelivered after 7 days, and only changes in those 7 days count.
with undelivered as (
    select
        vendor,
        days_to_payment,
        coalesce(first_change < ordered + interval '7 days', false) as changed_early
    from order_items
    where comparable and days_to_goods >= 7
),
per_vendor as (
    select
        vendor,
        count(*) filter (where changed_early)     as changed_items,
        count(*) filter (where not changed_early) as other_items,
        percentile_cont(0.5) within group (order by days_to_payment) filter (where changed_early)     as changed_days,
        percentile_cont(0.5) within group (order by days_to_payment) filter (where not changed_early) as other_days
    from undelivered
    group by vendor
)
select
    count(*) as vendors,
    sum(changed_items) as changed_items,
    round((sum(changed_items * (changed_days - other_days)) / sum(changed_items))::numeric, 1) as extra_days
from per_vendor
where changed_items >= 20 and other_items >= 20;

-- 8. When was the first change made, and how often was the item blocked?
select
    case
        when not changed then '0: never changed'
        when first_change < goods_received then '1: before the goods arrived'
        when first_change < invoice_recorded then '2: between goods and invoice'
        else '3: after the invoice was recorded'
    end as first_change_made,
    count(*) as items,
    round(100.0 * count(*) filter (where blocked) / count(*), 1) as blocked_percent
from order_items
where comparable
group by 1
order by 1;
