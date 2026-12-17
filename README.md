# Consulting Utilization and Margin BI

**Portfolio case study, synthetic data.** A 280-consultant Canadian IT consulting firm is running at a 36.5% gross margin. This project builds the reporting pipeline from raw timesheets to a Power BI dashboard, finds where margin leaks, and sizes two levers to recover it.

**Stack:** Python (data generator) → DuckDB + dbt (staging, tests, star schema) → Power BI (DAX measures, three-page report)

![Overview](docs/images/01_overview.png)

## The answer

| Metric | Value |
|---|---|
| Billed revenue | $62.3M |
| Labour cost | $39.5M |
| Gross margin | 36.5% |
| Utilization (target 75%) | 73.4% |
| Realization (billed ÷ standard value) | 88.7% |
| Discount given away | $7.9M |

Margin leaks in two places:

1. **Idle capacity in two practices.** SAP and ERP runs at 63.2% utilization and App Modernization at 66.1%, against a 75% target. Together they leave about 18,400 billable hours a year unsold, worth **$3.2M** at their current realized rates. Calgary is the weakest city at 68.5%.
2. **Discounting in Public Sector.** Public Sector clients get 13.4% off standard rates, versus 8.9% to 11.5% in other sectors. Bringing that to 10% is worth **$0.7M** on $20.9M of standard-rate work.

Labour is already paid for, so recovered revenue goes straight to margin. Capturing half of both levers lifts gross margin from **36.5% to 38.4%** (+$1.9M). See the [decision memo](docs/decision_memo.md).

| Share captured | Utilization lever | Pricing lever | Extra margin | Gross margin |
|---|---|---|---|---|
| 25% | $0.79M | $0.18M | $0.97M | 37.5% |
| 50% | $1.58M | $0.36M | $1.94M | 38.4% |
| 100% | $3.16M | $0.72M | $3.88M | 40.2% |

## Pipeline

```
src/generate.py          raw CSVs with realistic problems (duplicates, missing project IDs,
                         hours logged after a consultant left)
        ↓
consulting_dbt/staging   clean views + stg_timesheets_rejected (every dropped row, with a reason)
        ↓
consulting_dbt/marts     dim_consultant, dim_project, fct_consultant_month, fct_project_month
        ↓
PowerBI/Consulting_BI.pbix   Overview · Practice and city · Pricing
        ↓
src/levers.py            sizes the two levers → docs/levers.csv
```

### Data quality is tested, not assumed

`dbt build` runs 35 checks. The important ones:

- **Row reconciliation:** raw 4,314 timesheet rows = 4,275 clean + 39 rejected. Nothing disappears silently.
- **Revenue reconciliation:** billed value in the consultant fact equals billed value in the project fact.
- **No hours after leaving:** no timesheet hours after a consultant's end date.
- **Capacity:** no consultant bills more than 120% of available hours in a month.
- Uniqueness, not-null, accepted values and relationship tests on every key.

The one warning is intentional: the raw source has 8 timesheet rows with no project ID. They are flagged at the source and routed to the rejected table.

### Metric definitions

- **Utilization** = billable hours ÷ available hours. Available hours count the full working month for every month a consultant was employed.
- **Realization** = billed value ÷ standard value (standard value = hours × the consultant's list rate).
- **Gross margin** = (billed value − labour cost) ÷ billed value. Labour cost = available hours × hourly cost, because the firm pays for idle time too.
- **Revenue below target** (dashboard) = hours short of 75% × standard rate. The memo uses the same hours at *realized* rates, which is why the dashboard shows $3.8M for the two practices and the memo $3.2M.

## Dashboard

| Practice and city | Pricing |
|---|---|
| ![Practice and city](docs/images/02_practice_city.png) | ![Pricing](docs/images/03_pricing.png) |

## Run it

Needs Python 3.12 (dbt does not support 3.15 yet) and Power BI Desktop for the report.

```bash
python -m venv .venv
.venv\Scripts\activate            # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt

python src/generate.py            # writes data/raw/*.csv
cd consulting_dbt
dbt build --profiles-dir .        # 35 tests, writes data/marts/*.csv
cd ..
python src/levers.py              # prints the lever sizing, writes docs/levers.csv
```

Open `PowerBI/Consulting_BI.pbix` and refresh. If your repo is in a different folder, point the four sources at your `data/marts/` (Transform data → Data source settings).

## Limits

- The data is synthetic. The generator builds in the patterns the analysis then finds, so the value here is the method, not the discovery.
- The utilization lever assumes demand exists for the extra hours. In practice SAP and ERP may be idle because the market for it is shrinking, in which case the answer is reskilling or smaller hiring, not more selling.
- The pricing lever assumes Public Sector clients keep buying at a lower discount. Some bids will be lost; the 25% and 50% scenarios allow for that.
