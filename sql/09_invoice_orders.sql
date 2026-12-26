-- Choose the 120 orders that the synthetic invoices are based on and write their items to data/invoices.
-- Needs the table from 01_invoice_items.sql. Run from the project root with psql.
--
-- An order qualifies if one invoice could have covered it completely, exactly as ordered:
--   all items are standard items in the comparable set of question 1, with one goods receipt each
--   no price or quantity change, no later extra invoice, nothing deleted or cancelled, the same value in every event
--   all goods arrived on one day and all items were invoiced on one later (or the same) day
--   the order has 1 to 10 items and is worth EUR 100 to 50,000, with no item below EUR 10

drop table if exists invoice_orders;
create table invoice_orders as
with item_facts as (
    select
        case_id,
        min(cumulative_net_worth_eur) as value_eur,
        max(cumulative_net_worth_eur) as highest_value_eur,
        count(*) filter (where activity = 'Record Goods Receipt') as goods_receipts,
        count(*) filter (where activity in ('Change Price', 'Change Quantity', 'Record Subsequent Invoice')
                            or activity like 'Delete%'
                            or activity like 'Cancel%') as irregular_events,
        min(event_time) filter (where activity = 'Create Purchase Order Item') as ordered,
        min(event_time) filter (where activity = 'Record Goods Receipt')       as goods_received,
        min(event_time) filter (where activity = 'Record Invoice Receipt')     as invoice_recorded
    from events
    group by case_id
),
orders as (
    select
        c.purchasing_document,
        min(c.vendor) as vendor,
        count(*) as items
    from cases c
    join item_facts f on f.case_id = c.case_id
    left join invoice_items i on i.case_id = c.case_id
    group by c.purchasing_document
    having count(*) between 1 and 10
       and count(i.case_id) = count(*)
       and count(distinct c.vendor) = 1
       and count(distinct f.goods_received::date) = 1
       and count(distinct f.invoice_recorded::date) = 1
       and max(f.goods_received) <= min(f.invoice_recorded)
       and min(f.value_eur) >= 10
       and sum(f.value_eur) between 100 and 50000
       and bool_and(c.item_type = 'Standard'
                    and c.sub_spend_area is not null
                    and f.goods_receipts = 1
                    and f.irregular_events = 0
                    and f.ordered <= f.goods_received
                    and f.value_eur = f.highest_value_eur)
),
-- md5 gives an order that looks random but is the same on every run
one_per_vendor as (
    select
        purchasing_document,
        case when items = 1 then 1 when items <= 4 then 2 else 3 end as size_group,
        row_number() over (partition by vendor order by md5(purchasing_document)) as vendor_rank
    from orders
),
ranked as (
    select
        purchasing_document,
        size_group,
        row_number() over (partition by size_group order by md5(purchasing_document)) as size_rank
    from one_per_vendor
    where vendor_rank = 1
)
select
    c.purchasing_document,
    c.item,
    c.vendor,
    c.spend_area,
    c.sub_spend_area,
    f.value_eur::integer as value_eur,
    f.ordered::date          as ordered,
    f.goods_received::date   as goods_received,
    f.invoice_recorded::date as invoice_recorded
from ranked r
join cases c on c.purchasing_document = r.purchasing_document
join item_facts f on f.case_id = c.case_id
where (r.size_group = 1 and r.size_rank <= 60)
   or (r.size_group = 2 and r.size_rank <= 40)
   or (r.size_group = 3 and r.size_rank <= 20);

-- The sample at a glance: 60 orders with 1 item, 40 with 2 to 4 and 20 with 5 to 10
with orders as (
    select purchasing_document, vendor, count(*) as items, sum(value_eur) as value_eur
    from invoice_orders
    group by purchasing_document, vendor
)
select
    case when items = 1 then '1' when items <= 4 then '2 to 4' else '5 to 10' end as items_per_order,
    count(*) as orders,
    count(distinct vendor) as vendors,
    sum(items) as items,
    min(value_eur) as smallest_order_eur,
    percentile_cont(0.5) within group (order by value_eur) as median_order_eur,
    max(value_eur) as largest_order_eur
from orders
group by 1
order by 1;

\copy (select * from invoice_orders order by purchasing_document, item) to 'data/invoices/orders.csv' with (format csv, header true)
