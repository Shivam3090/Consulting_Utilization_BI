-- One clean row per project
select
    project_id,
    client_name,
    practice,
    client_sector,
    cast(discount_pct as decimal(5, 3)) as discount_pct
from {{ source('raw', 'projects') }}
