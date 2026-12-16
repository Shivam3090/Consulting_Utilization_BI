-- Every raw timesheet row that did not make it into stg_timesheets, with the reason
with raw as (
    select
        consultant_id,
        cast(month as date) as month,
        project_id,
        cast(billable_hours as decimal(8, 1)) as billable_hours,
        row_number() over (
            partition by consultant_id, month, project_id, billable_hours
        ) as copy_number
    from {{ source('raw', 'timesheets') }}
)

select
    r.consultant_id,
    r.month,
    r.project_id,
    r.billable_hours,
    case
        when r.copy_number > 1 then 'duplicate row'
        when r.project_id is null then 'missing project ID'
        when c.end_date is not null and r.month > c.end_date then 'logged after consultant left'
    end as reject_reason
from raw as r
join {{ ref('stg_consultants') }} as c using (consultant_id)
where r.copy_number > 1
   or r.project_id is null
   or (c.end_date is not null and r.month > c.end_date)
