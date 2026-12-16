"""Generate synthetic raw data for a 280-person Canadian IT consulting firm.

Writes three CSV files to data/raw/, the way they would arrive from source systems:
  consultants.csv   from the HR system (Workday)
  projects.csv      from the CRM (Salesforce)
  timesheets.csv    from the time-tracking system

The timesheets contain deliberate data-quality problems (duplicates, missing
project IDs, hours logged after a consultant left) for dbt to catch and clean.
"""

from pathlib import Path

import numpy as np
import pandas as pd

SEED = 41
N_CONSULTANTS = 280
YEAR = 2026

CITIES = {
    "Toronto": (0.40, 0.01),
    "Montreal": (0.20, -0.01),
    "Vancouver": (0.15, 0.00),
    "Calgary": (0.12, -0.03),
    "Ottawa": (0.13, 0.03),
}  # share, utilization effect

# practice: (headcount share, mean utilization, mean realization)
PRACTICES = {
    "Data and AI": (0.18, 0.84, 0.93),
    "Cloud and Platform": (0.20, 0.80, 0.91),
    "Cybersecurity": (0.14, 0.81, 0.95),
    "SAP and ERP": (0.18, 0.63, 0.84),
    "App Modernization": (0.18, 0.66, 0.86),
    "Strategy and Change": (0.12, 0.71, 0.89),
}

# level: (share, standard hourly rate $, loaded hourly cost $)
LEVELS = {
    "Analyst": (0.22, 135, 52),
    "Consultant": (0.30, 175, 68),
    "Senior Consultant": (0.25, 215, 88),
    "Manager": (0.15, 265, 115),
    "Director": (0.08, 325, 150),
}

SECTORS = {
    "Public Sector": 0.35,
    "Financial Services": 0.25,
    "Energy": 0.15,
    "Retail": 0.15,
    "Healthcare": 0.10,
}

# Available hours per month: 7.5-hour days, fewer in summer and December
MONTHLY_HOURS = [157, 150, 157, 150, 157, 150, 128, 128, 150, 157, 150, 120]


def pick(rng, options: dict, n: int, share_index: int | None = None):
    names = list(options)
    shares = [
        v[share_index] if share_index is not None else v for v in options.values()
    ]
    return rng.choice(names, size=n, p=np.array(shares) / sum(shares))


def make_consultants(rng):
    n = N_CONSULTANTS
    df = pd.DataFrame(
        {
            "consultant_id": [f"C{i:04d}" for i in range(1, n + 1)],
            "city": pick(rng, CITIES, n, 0),
            "practice": pick(rng, PRACTICES, n, 0),
            "level": pick(rng, LEVELS, n, 0),
        }
    )
    df["standard_rate"] = df["level"].map(lambda l: LEVELS[l][1])
    df["hourly_cost"] = df["level"].map(lambda l: LEVELS[l][2])

    # Most joined before 2026; about 20 joined during the year; about 15 left during it
    start = pd.Timestamp("2018-01-01") + pd.to_timedelta(
        rng.integers(0, 8 * 365, n), unit="D"
    )
    joiners = rng.choice(n, 20, replace=False)
    start = start.to_numpy().copy()
    start[joiners] = (
        pd.Timestamp(f"{YEAR}-02-01")
        + pd.to_timedelta(rng.integers(0, 270, 20), unit="D")
    ).to_numpy()
    df["start_date"] = pd.to_datetime(start).normalize()
    df["end_date"] = pd.NaT
    leavers = rng.choice(np.setdiff1d(np.arange(n), joiners), 15, replace=False)
    df.loc[leavers, "end_date"] = (
        pd.Timestamp(f"{YEAR}-03-01")
        + pd.to_timedelta(rng.integers(0, 240, 15), unit="D")
    ).normalize()
    return df


def make_projects(rng, n_per_practice=20):
    rows = []
    for practice, (_, _, realization) in PRACTICES.items():
        for _ in range(n_per_practice):
            sector = pick(rng, SECTORS, 1)[0]
            r = (
                realization
                + rng.normal(0, 0.03)
                - (0.03 if sector == "Public Sector" else 0)
            )
            rows.append(
                {
                    "practice": practice,
                    "client_sector": sector,
                    "discount_pct": round(float(np.clip(1 - r, 0, 0.35)), 3),
                }
            )
    df = pd.DataFrame(rows)
    df.insert(0, "project_id", [f"P{i:04d}" for i in range(1, len(df) + 1)])
    df.insert(
        1, "client_name", [f"Client {i:03d}" for i in rng.integers(1, 90, len(df))]
    )
    return df


def make_timesheets(rng, consultants, projects):
    rows = []
    for c in consultants.itertuples():
        _, base_util, _ = PRACTICES[c.practice]
        util = np.clip(base_util + CITIES[c.city][1] + rng.normal(0, 0.08), 0.2, 0.98)
        their_projects = projects.loc[
            projects.practice == c.practice, "project_id"
        ].to_numpy()
        for m in range(1, 13):
            month = pd.Timestamp(YEAR, m, 1)
            month_end = month + pd.offsets.MonthEnd(0)
            if c.start_date > month_end or (
                pd.notna(c.end_date) and c.end_date < month
            ):
                continue  # not employed this month
            hours = MONTHLY_HOURS[m - 1] * util * rng.normal(1, 0.07)
            # Split the month across one or two projects
            for share, pid in zip(*_split(rng, their_projects)):
                rows.append(
                    {
                        "consultant_id": c.consultant_id,
                        "month": month.date(),
                        "project_id": pid,
                        "billable_hours": round(max(hours * share, 0), 1),
                    }
                )
    ts = pd.DataFrame(rows)

    # --- Deliberate data-quality problems ---
    dupes = ts.sample(25, random_state=SEED)  # 25 duplicate rows
    ts = pd.concat([ts, dupes], ignore_index=True)
    ts.loc[ts.sample(8, random_state=SEED + 1).index, "project_id"] = (
        None  # 8 missing project IDs
    )
    late = []  # 6 rows after the person left
    for c in consultants[consultants.end_date.notna()].head(6).itertuples():
        late.append(
            {
                "consultant_id": c.consultant_id,
                "month": (c.end_date + pd.offsets.MonthBegin(1)).date(),
                "project_id": projects.loc[
                    projects.practice == c.practice, "project_id"
                ].iloc[0],
                "billable_hours": 40.0,
            }
        )
    ts = pd.concat([ts, pd.DataFrame(late)], ignore_index=True)
    return ts.sample(frac=1, random_state=SEED + 2).reset_index(
        drop=True
    )  # shuffle like a raw export


def _split(rng, their_projects):
    if rng.random() < 0.35:
        a = rng.uniform(0.3, 0.7)
        return (a, 1 - a), rng.choice(their_projects, 2, replace=False)
    return (1.0,), rng.choice(their_projects, 1)


def main():
    rng = np.random.default_rng(SEED)
    consultants = make_consultants(rng)
    projects = make_projects(rng)
    timesheets = make_timesheets(rng, consultants, projects)

    out = Path("data/raw")
    out.mkdir(parents=True, exist_ok=True)
    Path("data/marts").mkdir(parents=True, exist_ok=True)
    consultants.to_csv(out / "consultants.csv", index=False)
    projects.to_csv(out / "projects.csv", index=False)
    timesheets.to_csv(out / "timesheets.csv", index=False)

    print(f"consultants: {len(consultants):,} rows")
    print(f"projects:    {len(projects):,} rows")
    print(
        f"timesheets:  {len(timesheets):,} rows "
        f"(includes {timesheets.duplicated().sum()} duplicates, "
        f"{timesheets.project_id.isna().sum()} missing project IDs)"
    )


if __name__ == "__main__":
    main()
