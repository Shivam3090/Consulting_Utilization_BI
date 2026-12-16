-- Fails if clean rows + rejected rows do not add up to the raw rows,
-- which would mean the cleaning silently lost or invented data
with counts as (
    select
        (select count(*) from {{ source('raw', 'timesheets') }})       as raw_rows,
        (select count(*) from {{ ref('stg_timesheets') }})             as clean_rows,
        (select count(*) from {{ ref('stg_timesheets_rejected') }})    as rejected_rows
)
select *
from counts
where raw_rows != clean_rows + rejected_rows
