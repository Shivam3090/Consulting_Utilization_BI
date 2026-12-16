-- One clean row per consultant
select
    consultant_id,
    city,
    practice,
    level,
    cast(standard_rate as decimal(10, 2)) as standard_rate,
    cast(hourly_cost as decimal(10, 2))   as hourly_cost,
    cast(start_date as date)              as start_date,
    cast(end_date as date)                as end_date
from {{ source('raw', 'consultants') }}
