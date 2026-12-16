-- Fails if any hours are logged after the consultant's end date
select t.consultant_id, t.month, c.end_date
from {{ ref('stg_timesheets') }} as t
join {{ ref('stg_consultants') }} as c using (consultant_id)
where c.end_date is not null
  and t.month > c.end_date
