{{ config(materialized='external', location='../data/marts/fct_consultant_month.csv', format='csv') }}
-- One row per consultant per month they were employed.
-- Available hours count the whole month if the consultant was employed on any day of it.
with months as (
    select cast(month as date) as month, available_hours
    from {{ ref('monthly_hours') }}
),

employed as (
    select c.consultant_id, c.standard_rate, c.hourly_cost, m.month, m.available_hours
    from {{ ref('stg_consultants') }} as c
    cross join months as m
    where c.start_date <= last_day(m.month)
      and (c.end_date is null or c.end_date >= m.month)
),

billed as (
    select
        t.consultant_id,
        t.month,
        sum(t.billable_hours)                                          as billable_hours,
        sum(t.billable_hours * c.standard_rate)                        as standard_value,
        sum(t.billable_hours * c.standard_rate * (1 - p.discount_pct)) as billed_value
    from {{ ref('stg_timesheets') }} as t
    join {{ ref('stg_consultants') }} as c using (consultant_id)
    join {{ ref('stg_projects') }} as p using (project_id)
    group by 1, 2
)

select
    e.consultant_id,
    e.month,
    e.available_hours,
    coalesce(b.billable_hours, 0)                 as billable_hours,
    coalesce(b.standard_value, 0)                 as standard_value,
    coalesce(b.billed_value, 0)                   as billed_value,
    e.available_hours * e.hourly_cost             as labour_cost
from employed as e
left join billed as b using (consultant_id, month)
