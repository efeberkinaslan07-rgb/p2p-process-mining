-- Create the two tables and load the CSV files written by src/xes_to_csv.py.
-- Run from the project root with psql. After running it again, run the other files again too.

\set ON_ERROR_STOP on

begin;

drop table if exists events, cases cascade;

create table cases (
    case_id                      text primary key,
    purchasing_document          text not null,
    item                         text not null,
    item_type                    text,
    item_category                text,
    document_type                text,
    document_category            text,
    company                      text,
    source_system                text,
    vendor                       text,
    vendor_name                  text,
    spend_classification         text,
    spend_area                   text,
    sub_spend_area               text,
    gr_based_invoice_verification boolean,
    goods_receipt_expected       boolean
);

create table events (
    case_id                  text not null,
    event_number             integer not null,
    activity                 text not null,
    event_time               timestamp not null,  -- UTC
    resource                 text,
    cumulative_net_worth_eur double precision
);

\copy cases from 'data/interim/cases.csv' with (format csv, header true)
\copy events from 'data/interim/events.csv' with (format csv, header true)

alter table events add primary key (case_id, event_number);
alter table events add foreign key (case_id) references cases (case_id);
create index on events (activity);

commit;

analyze cases;
analyze events;

select (select count(*) from cases) as cases, (select count(*) from events) as events;
