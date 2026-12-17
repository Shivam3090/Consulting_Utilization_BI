"""Size the two levers in the decision memo, using the dbt marts.

Run after `dbt build`:  python src/levers.py
Writes docs/levers.csv and prints a summary.
"""
from pathlib import Path

import duckdb

MARTS = Path("data/marts")
TARGET_UTIL = 0.75
TARGET_PRACTICES = ("SAP and ERP", "App Modernization")
PUBLIC_SECTOR_TARGET = 0.10  # bring Public Sector in line with Energy/Healthcare (~10%)
CAPTURE = (0.25, 0.50, 1.00)  # share of the opportunity actually won


def q(con, sql):
    return con.execute(sql).fetchdf()


def main():
    con = duckdb.connect()
    for name in ("dim_consultant", "dim_project", "fct_consultant_month", "fct_project_month"):
        con.execute(f"create view {name} as select * from read_csv_auto('{MARTS / name}.csv')")

    base = q(con, """
        select sum(billed_value) as revenue, sum(labour_cost) as labour_cost
        from fct_consultant_month""").iloc[0]
    revenue, cost = float(base.revenue), float(base.labour_cost)
    gm = (revenue - cost) / revenue

    # Lever 1: lift the two weakest practices to 75% utilization.
    # Extra hours are billed at each consultant's own standard rate,
    # less the practice's current average discount. Labour cost is already paid,
    # so the extra revenue drops straight to margin.
    gap = q(con, f"""
        with by_consultant as (
            select f.consultant_id, d.practice, d.standard_rate,
                   sum(f.available_hours) as avail, sum(f.billable_hours) as billable
            from fct_consultant_month f join dim_consultant d using (consultant_id)
            group by all
        ),
        realization as (
            select d.practice, sum(f.billed_value) / sum(f.standard_value) as real
            from fct_consultant_month f join dim_consultant d using (consultant_id)
            group by all
        )
        select b.practice,
               sum(greatest(0, {TARGET_UTIL} * b.avail - b.billable)) as gap_hours,
               sum(greatest(0, {TARGET_UTIL} * b.avail - b.billable) * b.standard_rate) * any_value(r.real) as gap_revenue
        from by_consultant b join realization r using (practice)
        where b.practice in {TARGET_PRACTICES}
        group by b.practice order by gap_revenue desc""")
    lever1 = float(gap.gap_revenue.sum())

    # Lever 2: cut the Public Sector discount rate to the target.
    ps = q(con, """
        select sum(p.standard_value) as std_value, sum(p.discount_value) as disc
        from fct_project_month p join dim_project d using (project_id)
        where d.client_sector = 'Public Sector'""").iloc[0]
    ps_rate = float(ps.disc) / float(ps.std_value)
    lever2 = max(0.0, (ps_rate - PUBLIC_SECTOR_TARGET) * float(ps.std_value))

    rows = []
    for c in CAPTURE:
        extra = c * (lever1 + lever2)
        rows.append({
            "capture": c,
            "lever1_utilization": round(c * lever1),
            "lever2_public_sector_pricing": round(c * lever2),
            "total_extra_margin": round(extra),
            "new_gross_margin_pct": round(100 * (revenue + extra - cost) / (revenue + extra), 1),
        })

    print(f"Baseline: revenue ${revenue/1e6:.1f}M, labour cost ${cost/1e6:.1f}M, gross margin {gm:.1%}")
    print("\nLever 1: lift utilization to 75%")
    for r in gap.itertuples():
        print(f"  {r.practice:<18} {r.gap_hours:>9,.0f} hours  ${r.gap_revenue/1e6:.2f}M")
    print(f"  Total at full capture: ${lever1/1e6:.2f}M")
    print(f"\nLever 2: Public Sector discount {ps_rate:.1%} -> {PUBLIC_SECTOR_TARGET:.0%} "
          f"on ${float(ps.std_value)/1e6:.1f}M standard value: ${lever2/1e6:.2f}M")
    print("\nScenarios (labour cost unchanged):")
    for r in rows:
        print(f"  {r['capture']:>4.0%} captured: +${r['total_extra_margin']/1e6:.2f}M margin, "
              f"gross margin {gm:.1%} -> {r['new_gross_margin_pct']}%")

    Path("docs").mkdir(exist_ok=True)
    import csv
    with open("docs/levers.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0].keys())
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    main()
