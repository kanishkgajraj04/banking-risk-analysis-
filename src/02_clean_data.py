"""
02_clean_data.py
----------------
Cleans the raw banking data and engineers a model-ready, customer-level table.

Cleaning steps
    1. Drop exact duplicate rows (transactions and customers).
    2. Remove impossible values (ages outside 18-100, non-positive amounts).
    3. Impute missing annual_income with the median (robust to skew).
    4. Winsorise/remove transaction-amount outliers using the IQR rule.
    5. Aggregate 1M+ transactions into behavioural features per customer.
    6. Join behaviour onto the customer master -> data/processed/model_ready.csv

Run:
    python src/02_clean_data.py
"""

from __future__ import annotations

import os

import numpy as np
import pandas as pd

RAW_DIR = os.path.join(os.path.dirname(__file__), "..", "data", "raw")
PROC_DIR = os.path.join(os.path.dirname(__file__), "..", "data", "processed")
SAMPLE_DIR = os.path.join(os.path.dirname(__file__), "..", "data", "sample")


def iqr_bounds(series: pd.Series, k: float = 3.0) -> tuple[float, float]:
    """Return lower/upper fences using Tukey's rule (k=3 -> 'far out' outliers)."""
    q1, q3 = series.quantile(0.25), series.quantile(0.75)
    iqr = q3 - q1
    return q1 - k * iqr, q3 + k * iqr


def clean_transactions(txn: pd.DataFrame, log: list[str]) -> pd.DataFrame:
    before = len(txn)
    txn = txn.drop_duplicates()
    log.append(f"Transactions: dropped {before - len(txn):,} duplicate rows.")

    before = len(txn)
    txn = txn[txn["amount"] > 0]
    log.append(f"Transactions: dropped {before - len(txn):,} non-positive amounts.")

    lo, hi = iqr_bounds(txn["amount"], k=3.0)
    before = len(txn)
    txn = txn[txn["amount"].between(lo, hi)]
    log.append(
        f"Transactions: removed {before - len(txn):,} amount outliers "
        f"(fence <= {hi:,.0f})."
    )
    return txn


def clean_customers(cust: pd.DataFrame, log: list[str]) -> pd.DataFrame:
    before = len(cust)
    cust = cust.drop_duplicates(subset="customer_id", keep="first")
    log.append(f"Customers: dropped {before - len(cust):,} duplicate customer_ids.")

    before = len(cust)
    cust = cust[cust["age"].between(18, 100)]
    log.append(f"Customers: removed {before - len(cust):,} impossible ages.")

    n_null = cust["annual_income"].isna().sum()
    median_income = cust["annual_income"].median()
    cust["annual_income"] = cust["annual_income"].fillna(median_income)
    log.append(f"Customers: imputed {n_null:,} missing incomes with median "
               f"({median_income:,.0f}).")
    return cust


def build_features(txn: pd.DataFrame, log: list[str]) -> pd.DataFrame:
    """Aggregate the transaction log into per-customer behavioural features."""
    g = txn.groupby("customer_id")
    feats = g.agg(
        txn_count=("transaction_id", "count"),
        total_spend=("amount", "sum"),
        avg_txn_amount=("amount", "mean"),
        std_txn_amount=("amount", "std"),
        max_txn_amount=("amount", "max"),
        debit_ratio=("is_debit", "mean"),
    )
    feats["std_txn_amount"] = feats["std_txn_amount"].fillna(0.0)

    # Share of spend that is cash withdrawal (a known risk signal).
    cash = (
        txn.assign(is_cash=(txn["merchant_category"] == "Cash Withdrawal").astype(int))
        .groupby("customer_id")["is_cash"].mean()
        .rename("cash_withdrawal_ratio")
    )
    # Share of spend that goes to EMI/Loan repayment.
    emi = (
        txn.assign(is_emi=(txn["merchant_category"] == "EMI/Loan").astype(int))
        .groupby("customer_id")["is_emi"].mean()
        .rename("emi_spend_ratio")
    )
    feats = feats.join(cash).join(emi)
    log.append(f"Feature engineering: built {feats.shape[1]} behavioural features "
               f"for {feats.shape[0]:,} customers.")
    return feats.reset_index()


def main() -> None:
    os.makedirs(PROC_DIR, exist_ok=True)
    os.makedirs(SAMPLE_DIR, exist_ok=True)
    log: list[str] = []

    print("Loading raw data ...")
    cust = pd.read_csv(os.path.join(RAW_DIR, "customers_raw.csv"))
    txn = pd.read_csv(os.path.join(RAW_DIR, "transactions_raw.csv"),
                      parse_dates=["txn_date"])

    print("Cleaning transactions ...")
    txn = clean_transactions(txn, log)

    print("Cleaning customers ...")
    cust = clean_customers(cust, log)

    print("Engineering features ...")
    feats = build_features(txn, log)

    # Merge behaviour onto the master; inner join keeps customers with activity.
    model_df = cust.merge(feats, on="customer_id", how="inner")
    log.append(f"Merged master + behaviour -> {model_df.shape[0]:,} rows, "
               f"{model_df.shape[1]} columns.")

    # Persist outputs.
    clean_txn_path = os.path.join(PROC_DIR, "transactions_clean.csv")
    model_path = os.path.join(PROC_DIR, "model_ready.csv")
    txn.to_csv(clean_txn_path, index=False)
    model_df.to_csv(model_path, index=False)

    # A small, git-friendly sample so the repo is browsable without the big files.
    model_df.sample(min(2000, len(model_df)), random_state=1).to_csv(
        os.path.join(SAMPLE_DIR, "model_ready_sample.csv"), index=False)
    txn.head(5000).to_csv(
        os.path.join(SAMPLE_DIR, "transactions_sample.csv"), index=False)

    print("\n--- Cleaning report ---")
    for line in log:
        print("  •", line)
    print(f"\nSaved: {model_path}  ({model_df.shape[0]:,} x {model_df.shape[1]})")
    print(f"Saved: {clean_txn_path}  ({len(txn):,} transactions)")
    print(f"Final default rate: {model_df['loan_default'].mean():.1%}")


if __name__ == "__main__":
    main()
