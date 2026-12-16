-- Clean timesheets: remove duplicates, rows with no project,
-- and hours logged after the consultant left. Rejected rows go to stg_timesheets_rejected.
with deduplicated as (
    select distinct
        consultant_id,
        cast(month as date) as month,
        project_id,
        cast(billable_hours as decimal(8, 1)) as billable_hours
    from {{ source('raw', 'timesheets') }}
)

select t.*
from deduplicated as t
join {{ ref('stg_consultants') }} as c using (consultant_id)
where t.project_id is not null
  and (c.end_date is null or t.month <= c.end_date)
