-- Question 1: how long do payment blocks delay payment, and where do they occur?
-- Needs the table from 01_invoice_items.sql.

-- 1. Blocked and unblocked items side by side
select
    blocked,
    count(*) as items,
    round((percentile_cont(0.5) within group (order by days_to_payment))::numeric, 1) as median_days_to_payment,
    round((percentile_cont(0.5) within group (order by days_blocked))::numeric, 1)    as median_days_blocked
from invoice_items
group by blocked
order by blocked;

-- 2. The same comparison inside each vendor, weighted by the vendor's blocked items
with per_vendor as (
    select
        vendor,
        count(*) filter (where blocked)     as blocked_items,
        count(*) filter (where not blocked) as other_items,
        percentile_cont(0.5) within group (order by days_to_payment) filter (where blocked)     as blocked_days,
        percentile_cont(0.5) within group (order by days_to_payment) filter (where not blocked) as other_days
    from invoice_items
    group by vendor
)
select
    count(*) as vendors,
    sum(blocked_items) as blocked_items,
    round((sum(blocked_items * (blocked_days - other_days)) / sum(blocked_items))::numeric, 1) as extra_days
from per_vendor
where blocked_items >= 20 and other_items >= 20;

-- 3. Was the invoice recorded before the goods arrived?
select
    invoice_before_goods,
    count(*) as items,
    count(*) filter (where blocked) as blocked_items,
    round(100.0 * count(*) filter (where blocked) / count(*), 1) as blocked_percent,
    round((percentile_cont(0.5) within group (order by days_blocked))::numeric, 1) as median_days_blocked
from invoice_items
group by invoice_before_goods
order by invoice_before_goods;

-- 4. Payment after short and long blocks
select
    case
        when days_blocked < 7 then '1: under 7 days'
        when days_blocked < 30 then '2: 7 to 30 days'
        else '3: 30 days or more'
    end as block_length,
    count(*) as items,
    round((percentile_cont(0.5) within group (order by days_block_to_payment))::numeric, 1) as median_days_block_to_payment
from invoice_items
where blocked
group by 1
order by 1;

-- 5. Late blocks: removed after the point where the vendor's unblocked items are usually paid
with usual as (
    select vendor, percentile_cont(0.5) within group (order by days_to_payment) as usual_days
    from invoice_items
    where not blocked
    group by vendor
    having count(*) >= 20
)
select
    count(*) as blocked_items,
    count(*) filter (where i.days_blocked > u.usual_days) as late_items,
    round(100.0 * count(*) filter (where i.days_blocked > u.usual_days) / count(*), 1) as late_percent,
    round((percentile_cont(0.5) within group (order by i.days_to_payment - u.usual_days)
        filter (where i.days_blocked > u.usual_days))::numeric, 1) as median_extra_days_when_late
from invoice_items i
join usual u on u.vendor = i.vendor
where i.blocked;

-- 6. Vendors with the most late blocks
with usual as (
    select vendor, percentile_cont(0.5) within group (order by days_to_payment) as usual_days
    from invoice_items
    where not blocked
    group by vendor
    having count(*) >= 20
)
select
    i.vendor,
    mode() within group (order by i.spend_area) as main_spend_area,
    count(*) as blocked_items,
    count(*) filter (where i.days_blocked > u.usual_days) as late_items,
    round(100.0 * count(*) filter (where i.days_blocked > u.usual_days)
        / sum(count(*) filter (where i.days_blocked > u.usual_days)) over (), 1) as percent_of_all_late
from invoice_items i
join usual u on u.vendor = i.vendor
where i.blocked
group by i.vendor
order by late_items desc, i.vendor
limit 10;

-- 7. Blocks by spend area
select
    spend_area,
    count(*) as items,
    round(100.0 * count(*) filter (where blocked) / count(*), 1) as blocked_percent,
    round(100.0 * count(*) filter (where blocked) / sum(count(*) filter (where blocked)) over (), 1) as percent_of_all_blocks
from invoice_items
group by spend_area
having count(*) >= 500
order by count(*) filter (where blocked) desc;
