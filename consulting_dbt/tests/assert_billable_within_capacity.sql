-- Fails if anyone billed more than 120% of their available hours in a month,
-- which would point to a data error rather than real overtime
select consultant_id, month, billable_hours, available_hours
from {{ ref('fct_consultant_month') }}
where billable_hours > available_hours * 1.2
