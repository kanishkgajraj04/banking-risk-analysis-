"""
05_export_powerbi.py
--------------------
Exports analyst-ready aggregate CSVs (mirroring the SQL views in
sql/04_risk_analysis.sql) that the Power BI report connects to. Keeping these
small, pre-aggregated extracts in the repo makes the dashboard reproducible
without shipping the multi-hundred-MB raw ledger.

Run (after 03_segmentation.py):
    python src/05_export_powerbi.py
"""

from __future__ import annotations

import os

import pandas as pd

BASE = os.path.join(os.path.dirname(__file__), "..")
PROC_DIR = os.path.join(BASE, "data", "processed")
PBI_DIR = os.path.join(BASE, "powerbi", "data")


def main() -> None:
    os.makedirs(PBI_DIR, exist_ok=True)
    df = pd.read_csv(os.path.join(PROC_DIR, "customers_segmented.csv"))
    txn = pd.read_csv(os.path.join(PROC_DIR, "transactions_clean.csv"),
                      parse_dates=["txn_date"])

    seg_order = ["Low", "Medium", "High", "Very High"]

    # 1. Portfolio KPIs (one row).
    kpis = pd.DataFrame([{
        "total_customers": len(df),
        "total_loan_exposure": df["loan_amount"].sum(),
        "portfolio_default_rate_pct": round(df["loan_default"].mean() * 100, 2),
        "avg_credit_score": round(df["credit_score"].mean()),
        "exposure_at_default": df.loc[df.loan_default == 1, "loan_amount"].sum(),
    }])
    kpis.to_csv(os.path.join(PBI_DIR, "kpis.csv"), index=False)

    # 2. Risk by segment.
    (df.groupby("risk_segment")
       .agg(customers=("customer_id", "count"),
            default_rate_pct=("loan_default", lambda s: round(s.mean() * 100, 2)),
            segment_exposure=("loan_amount", "sum"),
            avg_credit_score=("credit_score", lambda s: round(s.mean())),
            avg_dti=("debt_to_income", lambda s: round(s.mean(), 3)))
       .reindex([s for s in seg_order if s in df.risk_segment.unique()])
       .to_csv(os.path.join(PBI_DIR, "risk_by_segment.csv")))

    # 3. Risk by employment.
    (df.groupby("employment_status")
       .agg(customers=("customer_id", "count"),
            default_rate_pct=("loan_default", lambda s: round(s.mean() * 100, 2)),
            avg_income=("annual_income", lambda s: round(s.mean())))
       .sort_values("default_rate_pct", ascending=False)
       .to_csv(os.path.join(PBI_DIR, "risk_by_employment.csv")))

    # 4. Risk by credit-score band.
    bands = pd.cut(df["credit_score"],
                   [300, 580, 670, 740, 800, 900],
                   labels=["300-579 (Poor)", "580-669 (Fair)", "670-739 (Good)",
                           "740-799 (Very Good)", "800-900 (Excellent)"],
                   right=False)
    (df.assign(score_band=bands)
       .groupby("score_band", observed=True)
       .agg(customers=("customer_id", "count"),
            default_rate_pct=("loan_default", lambda s: round(s.mean() * 100, 2)))
       .to_csv(os.path.join(PBI_DIR, "risk_by_score_band.csv")))

    # 5. Monthly transaction trend.
    (txn.assign(month=txn["txn_date"].dt.to_period("M").dt.to_timestamp())
        .groupby("month")
        .agg(txn_count=("transaction_id", "count"),
             total_value=("amount", "sum"),
             avg_value=("amount", "mean"))
        .round(2)
        .to_csv(os.path.join(PBI_DIR, "monthly_txn_trend.csv")))

    # 6. Risk by city.
    (df.groupby("city")
       .agg(customers=("customer_id", "count"),
            default_rate_pct=("loan_default", lambda s: round(s.mean() * 100, 2)),
            city_exposure=("loan_amount", "sum"))
       .sort_values("default_rate_pct", ascending=False)
       .to_csv(os.path.join(PBI_DIR, "risk_by_city.csv")))

    print("Exported Power BI extracts to powerbi/data/:")
    for f in sorted(os.listdir(PBI_DIR)):
        print("  •", f)


if __name__ == "__main__":
    main()
