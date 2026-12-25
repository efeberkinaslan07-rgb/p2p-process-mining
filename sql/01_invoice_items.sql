-- One row per order item that can be compared fairly:
--   exactly one invoice and one payment, no cancelled invoice, at most one block removal
--   all dates in 2018 or 2019
--   invoice recorded before October 2018 (many later ones were still unpaid when the log ends)

drop table if exists invoice_items;
create table invoice_items as
with item_times as (
    select
        case_id,
        count(*) filter (where activity = 'Record Invoice Receipt') as invoices,
        count(*) filter (where activity = 'Clear Invoice')          as payments,
        count(*) filter (where activity = 'Cancel Invoice Receipt') as cancellations,
        count(*) filter (where activity = 'Remove Payment Block')   as block_removals,
        min(event_time) filter (where activity = 'Record Goods Receipt')   as goods_received,
        min(event_time) filter (where activity = 'Record Invoice Receipt') as invoice_recorded,
        min(event_time) filter (where activity = 'Remove Payment Block')   as block_removed,
        max(event_time) filter (where activity = 'Clear Invoice')          as paid,
        min(event_time) as first_event,
        max(event_time) as last_event
    from events
    group by case_id
)
select
    t.case_id,
    c.vendor,
    c.spend_area,
    t.block_removals = 1 as blocked,
    t.goods_received is not null and t.goods_received > t.invoice_recorded as invoice_before_goods,
    extract(epoch from (t.paid - t.invoice_recorded)) / 86400          as days_to_payment,
    extract(epoch from (t.block_removed - t.invoice_recorded)) / 86400 as days_blocked,
    extract(epoch from (t.paid - t.block_removed)) / 86400             as days_block_to_payment
from item_times t
join cases c on c.case_id = t.case_id
where t.invoices = 1
  and t.payments = 1
  and t.cancellations = 0
  and t.block_removals <= 1
  and t.first_event >= timestamp '2018-01-01'
  and t.last_event < timestamp '2020-01-01'
  and t.invoice_recorded < timestamp '2018-10-01'
  and t.paid >= t.invoice_recorded;

-- Without fresh statistics PostgreSQL can badly misjudge the size of this table.
analyze invoice_items;
