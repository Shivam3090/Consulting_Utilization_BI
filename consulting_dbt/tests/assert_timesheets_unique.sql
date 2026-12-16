-- Fails if any consultant has more than one row for the same month and project
select consultant_id, month, project_id, count(*) as n
from {{ ref('stg_timesheets') }}
group by 1, 2, 3
having count(*) > 1
