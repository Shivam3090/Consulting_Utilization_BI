-- Fails if the consultant view and the project view disagree on total billed value
with a as (select round(sum(billed_value), 0) as v from {{ ref('fct_consultant_month') }}),
     b as (select round(sum(billed_value), 0) as v from {{ ref('fct_project_month') }})
select a.v as consultant_total, b.v as project_total
from a, b
where abs(a.v - b.v) > 1
