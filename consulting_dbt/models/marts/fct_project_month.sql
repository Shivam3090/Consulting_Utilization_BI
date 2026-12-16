{{ config(materialized='external', location='../data/marts/fct_project_month.csv', format='csv') }}
-- One row per project per month: where discounts are given
select
    t.project_id,
    t.month,
    sum(t.billable_hours)                                          as billable_hours,
    sum(t.billable_hours * c.standard_rate)                        as standard_value,
    sum(t.billable_hours * c.standard_rate * (1 - p.discount_pct)) as billed_value,
    sum(t.billable_hours * c.standard_rate * p.discount_pct)       as discount_value
from {{ ref('stg_timesheets') }} as t
join {{ ref('stg_consultants') }} as c using (consultant_id)
join {{ ref('stg_projects') }} as p using (project_id)
group by 1, 2
