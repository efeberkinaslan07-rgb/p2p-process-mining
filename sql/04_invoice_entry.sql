-- Question 3: after the goods arrive, why does it sometimes take long to record the invoice?

-- 3-way match items with goods received before October 2018 and all dates in 2018 or 2019:
-- one goods receipt, then one recorded invoice (not cancelled) with one vendor invoice date.
-- The vendor's time of day is not real, so the vendor date is only used as a date.
drop table if exists entry_items;
create table entry_items as
with item_times as (
    select
        case_id,
        min(event_time) as first_event,
        max(event_time) as last_event,
        min(event_time) filter (where activity = 'Record Goods Receipt')   as goods_received,
        min(event_time) filter (where activity = 'Vendor creates invoice') as vendor_invoice,
        min(event_time) filter (where activity = 'Record Invoice Receipt') as invoice_recorded,
        max(event_time) filter (where activity = 'Clear Invoice')          as paid,
        count(*) filter (where activity = 'Record Goods Receipt')   as goods_receipts,
        count(*) filter (where activity = 'Vendor creates invoice') as vendor_invoices,
        count(*) filter (where activity = 'Record Invoice Receipt') as invoices,
        count(*) filter (where activity = 'Cancel Invoice Receipt') as cancellations,
        count(*) filter (where activity = 'Clear Invoice')          as payments
    from events
    group by case_id
)
select
    t.case_id,
    c.vendor,
    c.spend_area,
    c.item_category,
    extract(epoch from (t.invoice_recorded - t.goods_received)) / 86400 as days_to_entry,
    greatest(0, cast(t.vendor_invoice as date) - cast(t.goods_received as date)) as days_until_vendor_date,
    cast(t.invoice_recorded as date)
        - greatest(cast(t.goods_received as date), cast(t.vendor_invoice as date)) as days_after_both,
    case when t.payments = 1 and t.paid >= t.invoice_recorded
        then extract(epoch from (t.paid - t.goods_received)) / 86400 end as days_to_payment,
    t.invoice_recorded - t.goods_received >= interval '30 days' as late
from item_times t
join cases c on c.case_id = t.case_id
where t.goods_receipts = 1
  and t.vendor_invoices = 1
  and t.invoices = 1
  and t.cancellations = 0
  and t.invoice_recorded >= t.goods_received
  and t.goods_received < timestamp '2018-10-01'
  and t.first_event >= timestamp '2018-01-01'
  and t.last_event < timestamp '2020-01-01'
  and c.item_category like '3-way match%';

-- Without fresh statistics PostgreSQL can badly misjudge the size of this table.
analyze entry_items;

-- 1. How long does it take?
select
    count(*) as items,
    round((percentile_cont(0.5) within group (order by days_to_entry))::numeric, 1) as median_days,
    round((percentile_cont(0.9) within group (order by days_to_entry))::numeric, 1) as days_90th_percentile,
    count(*) filter (where late) as late_items,
    round(100.0 * count(*) filter (where late) / count(*), 1) as late_percent
from entry_items;

-- 2. Is the wait before or after the vendor's invoice date?
select
    late,
    count(*) as items,
    round(avg(days_until_vendor_date), 1) as mean_days_until_vendor_date,
    round(avg(days_after_both), 1) as mean_days_after_both,
    round(100.0 * count(*) filter (where days_until_vendor_date = 0) / count(*), 1) as vendor_date_not_later_percent
from entry_items
group by late
order by late;

-- 3. Vendors with the most late items
select
    vendor,
    mode() within group (order by spend_area) as main_spend_area,
    count(*) as items,
    count(*) filter (where late) as late_items,
    round(100.0 * count(*) filter (where late) / count(*), 1) as late_percent,
    round(100.0 * count(*) filter (where late) / sum(count(*) filter (where late)) over (), 1) as percent_of_all_late
from entry_items
group by vendor
order by late_items desc, vendor
limit 10;

-- 4. Vendors for which late entry is the normal case
with per_vendor as (
    select vendor, count(*) as items, count(*) filter (where late) as late_items
    from entry_items
    group by vendor
)
select
    count(*) filter (where items >= 20 and 2 * late_items >= items) as vendors,
    round(100.0 * sum(items) filter (where items >= 20 and 2 * late_items >= items) / sum(items), 1) as percent_of_items,
    round(100.0 * sum(late_items) filter (where items >= 20 and 2 * late_items >= items) / sum(late_items), 1) as percent_of_all_late
from per_vendor;

-- 5. Late entry by spend area
select
    spend_area,
    count(*) as items,
    round(100.0 * count(*) filter (where late) / count(*), 1) as late_percent
from entry_items
group by spend_area
having count(*) >= 500
order by late_percent desc;

-- 6. Late entry by item category
select
    item_category,
    count(*) as items,
    round(100.0 * count(*) filter (where late) / count(*), 1) as late_percent
from entry_items
group by item_category
order by late_percent desc;

-- 7. Is a late entry followed by a late payment? Goods receipt to payment, inside each vendor.
--    An item entered after 30 days cannot be paid before day 30, so the second row
--    only compares items that were still unpaid on day 30.
with samples as (
    select 'all paid items' as sample, vendor, late, days_to_payment
    from entry_items
    where days_to_payment is not null
    union all
    select 'unpaid on day 30', vendor, late, days_to_payment
    from entry_items
    where days_to_payment >= 30
),
per_vendor as (
    select
        sample,
        vendor,
        count(*) filter (where late) as late_items,
        percentile_cont(0.5) within group (order by days_to_payment) filter (where late)
            - percentile_cont(0.5) within group (order by days_to_payment) filter (where not late) as extra_days
    from samples
    group by sample, vendor
    having count(*) filter (where late) >= 20 and count(*) filter (where not late) >= 20
)
select
    sample,
    count(*) as vendors,
    count(*) filter (where extra_days > 0) as vendors_paid_later,
    sum(late_items) as late_items,
    round((sum(late_items * extra_days) / sum(late_items))::numeric, 1) as extra_days
from per_vendor
group by sample
order by sample;
