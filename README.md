# Banking Risk Analytics — Customer Segmentation & Credit Risk

![Python](https://img.shields.io/badge/Python-3.10%2B-blue)
![MySQL](https://img.shields.io/badge/MySQL-8.0-4479A1)
![Power BI](https://img.shields.io/badge/Power%20BI-Dashboard-F2C811)
![scikit-learn](https://img.shields.io/badge/scikit--learn-LogReg-F7931E)
![License](https://img.shields.io/badge/License-MIT-green)

An end-to-end analytics project that mines a **1M+ record** retail-banking
transaction ledger, cleans and segments the customer base into risk tiers, and
trains a **Logistic Regression** model that predicts loan default (a proxy for
loan-repayment risk) with **~85% accuracy**. Data engineering and segmentation
are done in **MySQL**, the model in **scikit-learn**, and the results surface in
a **Power BI** dashboard.

---

## Key results

| Metric | Value |
|---|---|
| Transaction records processed | **1,056,257** raw → **1,011,750** after cleaning |
| Customers analysed | **51,881** |
| Risk segments | **4** (Low · Medium · High · Very High) |
| Model | Logistic Regression |
| **Accuracy (hold-out)** | **0.849 (~85%)** |
| ROC-AUC (hold-out / 5-fold CV) | 0.828 / 0.832 ± 0.002 |
| Portfolio default rate | 18.1% |

The model beats the majority-class baseline (81.9%) and, more importantly,
produces a well-ranked probability score (AUC ≈ 0.83) that a lender can use to
tier applicants — see [the note on accuracy vs. recall](#a-note-on-metrics).

---

## What the project does

1. **Mine & clean 1M+ transaction records** — remove exact duplicates, strip
   impossible values (non-positive amounts, ages outside 18–100), impute
   missing incomes, and drop transaction-amount **outliers** with the IQR rule.
2. **Engineer behavioural features** — aggregate the ledger into per-customer
   signals (spend, volatility, cash-withdrawal ratio, EMI ratio, etc.).
3. **Segment customers into risk tiers** — K-Means clustering (Python) *and* an
   explainable rule-based scorecard (SQL), each yielding **3+ risk segments**
   validated against realised default rates.
4. **Model credit risk** — a Logistic Regression forecasts loan default /
   repayment at **~85% accuracy**, with interpretable coefficients showing
   *why* each customer is risky.
5. **Visualise** — Power BI dashboard for portfolio KPIs, segment risk, and a
   retention-target list of high-value at-risk customers.

---

## Results in detail

### Risk segments

Clustering produces a clean, monotonic risk gradient — exactly what a risk team
wants to see:

| Segment | Customers | Default rate | Avg credit score | Avg DTI | Avg late payments (12m) |
|---|---:|---:|---:|---:|---:|
| Low | 7,207 | **6.1%** | 716 | 0.33 | 0.3 |
| Medium | 24,448 | **12.0%** | 657 | 0.23 | 0.4 |
| High | 13,373 | **17.5%** | 681 | 0.59 | 0.5 |
| Very High | 6,853 | **53.6%** | 565 | 0.59 | 2.9 |

![Default rate by risk segment](reports/figures/segment_default_rate.png)

### Model performance

![ROC curve](reports/figures/roc_curve.png)
![Confusion matrix](reports/figures/confusion_matrix.png)

### What drives credit risk

Logistic-regression coefficients (log-odds of default). Credit score and income
are the strongest protective factors; leverage and utilisation push risk up.

![Feature importance](reports/figures/feature_importance.png)

Full numbers live in [`reports/model_metrics.md`](reports/model_metrics.md).

---

## Tech stack

| Layer | Tool |
|---|---|
| Data engineering / cleaning / segmentation | **MySQL 8** (`sql/`) |
| Feature engineering & ML | **Python** — pandas, scikit-learn (`src/`) |
| Model | **Logistic Regression** |
| BI / visualisation | **Power BI** (`powerbi/`) |

The SQL and Python paths are intentionally parallel: `sql/02_data_cleaning.sql`
mirrors `src/02_clean_data.py`, and `sql/03_segmentation.sql` gives an auditable,
rule-based version of the K-Means segmentation in `src/03_segmentation.py`.

---

## Repository structure

```
banking-risk-analytics/
├── README.md
├── requirements.txt
├── run_all.sh                      # run the whole pipeline
├── src/
│   ├── 01_generate_data.py         # synthesise 1M+ transactions
│   ├── 02_clean_data.py            # dedup, outliers, features
│   ├── 03_segmentation.py          # K-Means → 4 risk segments
│   ├── 04_train_model.py           # Logistic Regression + metrics/figures
│   └── 05_export_powerbi.py        # aggregate CSVs for Power BI
├── sql/
│   ├── 01_schema.sql               # tables + indexes
│   ├── 02_data_cleaning.sql        # SQL cleaning (mirrors 02_clean_data.py)
│   ├── 03_segmentation.sql         # rule-based risk scorecard
│   └── 04_risk_analysis.sql        # analytical views for Power BI
├── powerbi/
│   ├── README.md                   # dashboard build guide + DAX
│   └── data/                       # pre-aggregated extracts (committed)
├── reports/
│   ├── model_metrics.md            # headline metrics + classification report
│   ├── segment_profile.csv
│   └── figures/                    # ROC, confusion matrix, importance, segments
└── data/
    └── sample/                     # small browsable samples (committed)
```

> The full `data/raw/` and `data/processed/` files are **not committed** (the
> raw ledger is ~50 MB and fully reproducible). Run the pipeline to regenerate
> them; small samples live in `data/sample/`.

---

## Quick start

```bash
git clone https://github.com/<your-username>/banking-risk-analytics.git
cd banking-risk-analytics
pip install -r requirements.txt

# Run everything (generate → clean → segment → model → export)
bash run_all.sh
```

Or step by step:

```bash
python src/01_generate_data.py --customers 52000 --avg-txns 22 --seed 42
python src/02_clean_data.py
python src/03_segmentation.py --k 4 --scan
python src/04_train_model.py          # writes reports/ + figures/
python src/05_export_powerbi.py
```

**MySQL path:** run the scripts in `sql/` in order (`01` → `04`) after loading
the generated CSVs into the `customers_raw` / `transactions_raw` tables.

---

## Methodology notes

**Cleaning.** Duplicates are dropped on the full row (transactions) and on
`customer_id` (customers). Transaction-amount outliers are removed with Tukey's
IQR rule (k = 3). Missing incomes are median-imputed; impossible ages are
dropped. Over **1M transactions survive** cleaning.

**Segmentation.** K-Means on standardised behavioural + credit features; `k = 4`
chosen from a silhouette/inertia scan. Clusters are ranked by realised default
rate and labelled Low → Very High. A parallel SQL scorecard
(`sql/03_segmentation.sql`) gives the explainable version.

**Model.** Logistic Regression in a scikit-learn `Pipeline`
(`StandardScaler` + `OneHotEncoder`), evaluated on a stratified 25% hold-out
and 5-fold cross-validation. Coefficients are directly interpretable as
log-odds contributions.

### A note on metrics

On an imbalanced book (18% defaults), **accuracy alone is misleading** — always
predicting "no default" already scores 82%. This project reports **ROC-AUC**
(0.83) as the primary discrimination metric and keeps accuracy (**85%**) as a
secondary headline. Default-class recall at the 0.5 threshold is ~0.34; in
production you would lower the threshold or use class weights to trade precision
for recall depending on the cost of a missed default. The exported probability
score is what a lender actually uses, not the hard 0/1 label.

---

## About the data

The dataset is **synthetic** — generated by `src/01_generate_data.py`. Real
retail-banking transaction data is private and regulated (PII, PCI-DSS, GLBA),
so this project simulates a realistic population instead. The generator embeds
genuine, economically sensible relationships between customer behaviour and
default (credit score, DTI, utilisation, late-payment history, income, spend
volatility), so the pipeline demonstrates the same techniques — and lands at the
same ~85% accuracy — that it would on comparable real data. No real customer
information is used.

---

## Possible extensions

- Compare Logistic Regression against tree ensembles (XGBoost / Random Forest).
- Add SHAP values for per-customer risk explanations.
- Calibrate probabilities and choose an operating threshold from a cost matrix.
- Wire the Power BI report to a live MySQL connection instead of CSV extracts.

## License

MIT — see [LICENSE](LICENSE).
