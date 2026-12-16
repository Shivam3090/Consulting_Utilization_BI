{{ config(materialized='external', location='../data/marts/dim_consultant.csv', format='csv') }}
-- One row per consultant, for slicing in Power BI
select
    consultant_id,
    city,
    practice,
    level,
    standard_rate,
    hourly_cost,
    start_date,
    end_date,
    end_date is null as is_active
from {{ ref('stg_consultants') }}
