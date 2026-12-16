{{ config(materialized='external', location='../data/marts/dim_project.csv', format='csv') }}
-- One row per project
select project_id, client_name, practice, client_sector, discount_pct
from {{ ref('stg_projects') }}
