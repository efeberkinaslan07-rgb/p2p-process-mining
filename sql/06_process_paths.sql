-- The paths behind reports/process_map.svg, counted in SQL.
-- 3-way match items where the invoice may come before the goods, ordered January to September 2018,
-- all dates in 2018 or 2019. This is 88% of all order items.

drop table if exists path_events;
create table path_events as
with selected as (
    select e.case_id
    from events e
    join cases c on c.case_id = e.case_id
    where c.item_category = '3-way match, invoice before GR'
    group by e.case_id
    having min(e.event_time) >= timestamp '2018-01-01'
       and max(e.event_time) < timestamp '2020-01-01'
       and min(e.event_time) filter (where e.activity = 'Create Purchase Order Item') < timestamp '2018-10-01'
)
select e.case_id, e.event_number, e.activity, e.event_time
from events e
join selected s on s.case_id = e.case_id;

analyze path_events;

-- 1. Share of items that contain each activity
select
    activity,
    count(distinct case_id) as items,
    round(100.0 * count(distinct case_id) / (select count(distinct case_id) from path_events), 1) as percent_of_items
from path_events
group by activity
having count(distinct case_id) >= 0.02 * (select count(distinct case_id) from path_events)
order by items desc;

-- 2. The most common complete paths
with paths as (
    select case_id, string_agg(activity, ' > ' order by event_number) as path
    from path_events
    group by case_id
)
select
    path,
    count(*) as items,
    round(100.0 * count(*) / sum(count(*)) over (), 1) as percent_of_items
from paths
group by path
order by items desc, path
limit 6;

-- 3. How many different paths are there, and how much do the most common ones cover?
with paths as (
    select case_id, string_agg(activity, ' > ' order by event_number) as path
    from path_events
    group by case_id
),
ranked as (
    select count(*) as items, row_number() over (order by count(*) desc, path) as path_rank
    from paths
    group by path
)
select
    count(*) as different_paths,
    sum(items) as items,
    round(100.0 * sum(items) filter (where path_rank <= 5) / sum(items), 1) as percent_in_top_5,
    round(100.0 * sum(items) filter (where path_rank <= 20) / sum(items), 1) as percent_in_top_20
from ranked;

-- 4. Steps drawn on the map: activities in at least 5% of items, steps taken by at least 2.5% of items
with item_count as (
    select count(distinct case_id) as total from path_events
),
main_activities as (
    select activity
    from path_events
    group by activity
    having count(distinct case_id) >= 0.05 * (select total from item_count)
),
steps as (
    select
        case_id,
        activity as from_activity,
        lead(activity) over (partition by case_id order by event_number) as to_activity,
        lead(event_time) over (partition by case_id order by event_number) - event_time as wait
    from path_events
    where activity in (select activity from main_activities)
)
select
    from_activity,
    to_activity,
    count(distinct case_id) as items,
    round(100.0 * count(distinct case_id) / (select total from item_count), 1) as percent_of_items,
    round((percentile_cont(0.5) within group (order by extract(epoch from wait) / 86400))::numeric, 1) as median_days
from steps
where to_activity is not null
group by from_activity, to_activity
having count(distinct case_id) >= 0.025 * (select total from item_count)
order by items desc;
