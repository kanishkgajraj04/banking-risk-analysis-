# Power BI — Credit Risk Dashboard

This folder contains the pre-aggregated extracts (`powerbi/data/*.csv`) that the
Power BI report connects to. They mirror the SQL views in
[`sql/04_risk_analysis.sql`](../sql/04_risk_analysis.sql), so you can point Power
BI at either the CSVs (quick start) or a live MySQL connection (production).

## Data sources

| CSV | Grain | Used for |
|---|---|---|
| `kpis.csv` | 1 row | Top-band KPI cards |
| `risk_by_segment.csv` | 1 row / risk segment | Segment bar + table |
| `risk_by_score_band.csv` | 1 row / score band | Default-rate-by-score column chart |
| `risk_by_employment.csv` | 1 row / employment type | Risk-by-employment bar |
| `risk_by_city.csv` | 1 row / city | Geographic risk map |
| `monthly_txn_trend.csv` | 1 row / month | Transaction volume trend line |

## Suggested report layout (single page)

```
┌───────────────────────────────────────────────────────────────────┐
│  KPI cards:  Customers │ Loan Exposure │ Default Rate │ Avg Score   │
├──────────────────────────────┬────────────────────────────────────┤
│  Default rate by RISK SEGMENT │  Default rate by CREDIT-SCORE BAND  │
│  (clustered bar)              │  (column chart)                     │
├──────────────────────────────┼────────────────────────────────────┤
│  Monthly transaction trend    │  Default rate by CITY               │
│  (line + volume)              │  (filled map / bar)                 │
├───────────────────────────────────────────────────────────────────┤
│  Slicers: Risk Segment · Employment · Credit-Score Band             │
└───────────────────────────────────────────────────────────────────┘
```

## Build steps

1. **Get Data → Text/CSV** and load all six files from `powerbi/data/`
   (or **Get Data → MySQL database** and select the `vw_*` views).
2. Set data types (percentages, currency for exposure, date for `month`).
3. Add the KPI cards from `kpis.csv`.
4. Build the segment and score-band visuals; sort segments
   Low → Medium → High → Very High.
5. Add slicers for interactivity and a title bar.
6. Apply a clean theme (the figures in `reports/figures/` use navy `#1f5673`
   and red `#c44e56` as accent colours if you want to match).

## Handy DAX measures

```DAX
Default Rate % =
    DIVIDE( SUM(risk_by_segment[customers]) * SUM(risk_by_segment[default_rate_pct]),
            SUM(risk_by_segment[customers]) )

Total Exposure (Cr) =
    DIVIDE( SUM(risk_by_segment[segment_exposure]), 10000000 )   -- to ₹ crore

High Risk Customers =
    CALCULATE( SUM(risk_by_segment[customers]),
               risk_by_segment[risk_segment] IN { "High", "Very High" } )
```

> **Note:** the `.pbix` file itself is not committed (it is a large binary and
> not diff-friendly). Rebuilding from these CSVs takes ~10 minutes with the
> layout above. Export the finished dashboard to PDF/PNG into
> `reports/figures/` if you want a static preview in the repo.
