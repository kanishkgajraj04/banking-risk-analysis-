"""
01_generate_data.py
--------------------
Generates a synthetic banking dataset for the Customer Segmentation & Credit
Risk project.

Why synthetic?
    Real retail-banking transaction data is private and regulated (PII, PCI-DSS,
    GLBA). For a portfolio project we simulate a realistic population instead.
    The data-generating process below embeds genuine, economically sensible
    relationships between customer behaviour and loan default, so the downstream
    Logistic Regression learns real signal (not noise) and lands around ~85%
    accuracy the same way it would on comparable real data.

Outputs (written to data/raw/):
    customers_raw.csv      ~50,000 customers (with intentional dirt: dupes/outliers)
    transactions_raw.csv   1,000,000+ transactions (with intentional dupes)

Run:
    python src/01_generate_data.py --customers 50000 --avg-txns 21 --seed 42
"""

from __future__ import annotations

import argparse
import os

import numpy as np
import pandas as pd

RAW_DIR = os.path.join(os.path.dirname(__file__), "..", "data", "raw")

EMPLOYMENT = ["Salaried", "Self-Employed", "Contract", "Unemployed", "Retired"]
EMPLOYMENT_P = [0.52, 0.22, 0.12, 0.06, 0.08]

MERCHANT_CATS = [
    "Groceries", "Utilities", "Dining", "Travel", "Retail", "Fuel",
    "Healthcare", "Entertainment", "Cash Withdrawal", "Transfer", "EMI/Loan",
]
MERCHANT_P = [0.20, 0.11, 0.13, 0.05, 0.15, 0.08, 0.05, 0.07, 0.06, 0.05, 0.05]

TXN_CHANNELS = ["POS", "Online", "ATM", "UPI", "NEFT/IMPS"]
CITIES = ["Mumbai", "Delhi", "Bengaluru", "Chennai", "Kolkata",
          "Hyderabad", "Pune", "Ahmedabad", "Jaipur", "Lucknow"]


def _sigmoid(x: np.ndarray) -> np.ndarray:
    return 1.0 / (1.0 + np.exp(-x))


def generate_customers(n: int, rng: np.random.Generator) -> pd.DataFrame:
    """Create the customer master with demographic + credit-bureau style fields."""
    customer_id = np.arange(1_000_000, 1_000_000 + n)

    age = np.clip(rng.normal(41, 13, n), 18, 85).astype(int)

    # Income is lognormal and rises modestly with age.
    base_income = rng.lognormal(mean=13.0, sigma=0.55, size=n)
    income = np.clip(base_income * (1 + (age - 40) * 0.006), 120_000, 6_000_000)
    income = np.round(income, -2)

    employment = rng.choice(EMPLOYMENT, size=n, p=EMPLOYMENT_P)

    # Account tenure in months, capped by plausible age-of-adulthood.
    tenure = np.clip(rng.exponential(48, n), 1, (age - 17) * 12).astype(int)

    # Credit score 300-900 (CIBIL-like), correlated with income & tenure.
    credit_noise = rng.normal(0, 70, n)
    credit_score = (
        620
        + (np.log(income) - 13.0) * 55
        + np.log1p(tenure) * 12
        + credit_noise
    )
    credit_score = np.clip(credit_score, 300, 900).astype(int)

    # Existing debt-to-income ratio (0-1+), higher for lower credit scores.
    dti = np.clip(
        rng.beta(2, 5, n) * 1.4 - (credit_score - 600) / 4000,
        0.02, 1.2,
    )

    # Number of existing credit lines.
    num_credit_lines = rng.poisson(2.4, n) + 1

    # Requested loan amount relative to income.
    loan_amount = np.round(income * rng.uniform(0.3, 3.5, n), -3)
    loan_term_months = rng.choice([12, 24, 36, 48, 60, 84], size=n,
                                   p=[0.08, 0.17, 0.30, 0.20, 0.15, 0.10])

    home_ownership = rng.choice(
        ["Owned", "Mortgage", "Rented", "Family"], size=n,
        p=[0.28, 0.24, 0.38, 0.10],
    )
    city = rng.choice(CITIES, size=n)

    df = pd.DataFrame({
        "customer_id": customer_id,
        "age": age,
        "annual_income": income,
        "employment_status": employment,
        "account_tenure_months": tenure,
        "credit_score": credit_score,
        "debt_to_income": np.round(dti, 4),
        "num_credit_lines": num_credit_lines,
        "loan_amount": loan_amount,
        "loan_term_months": loan_term_months,
        "home_ownership": home_ownership,
        "city": city,
    })
    return df


def attach_behaviour_and_target(df: pd.DataFrame, rng: np.random.Generator) -> pd.DataFrame:
    """Add behavioural features and the loan_default target from a logistic DGP."""
    n = len(df)

    # Behavioural / repayment-history features.
    # Late payments in last 12 months: worse for low credit score & high DTI.
    late_rate = _sigmoid(
        -3.2 + (650 - df["credit_score"]) / 90 + (df["debt_to_income"] - 0.35) * 2.5
    )
    late_payments_12m = rng.binomial(12, np.clip(late_rate, 0.01, 0.8))

    # Average monthly balance scales with income but is noisy.
    avg_monthly_balance = np.clip(
        df["annual_income"] / 12 * rng.uniform(0.05, 0.6, n), 500, None
    ).round(-1)

    # Credit utilisation ratio (0-1+).
    credit_utilization = np.clip(
        df["debt_to_income"] * rng.uniform(0.6, 1.3, n)
        + rng.normal(0, 0.08, n),
        0.0, 1.5,
    ).round(4)

    # Spend volatility: coefficient of variation of monthly spend.
    spend_volatility = np.clip(rng.gamma(2.0, 0.18, n), 0.05, 2.0).round(4)

    # --- The true log-odds of default -------------------------------------
    # Standardise a few drivers so coefficients are interpretable.
    z_credit = (df["credit_score"].values - 680) / 90
    z_income = (np.log(df["annual_income"].values) - 13.0)
    z_tenure = (np.log1p(df["account_tenure_months"].values) - 3.5)
    loan_to_income = df["loan_amount"].values / df["annual_income"].values

    logit = (
        -4.75                                   # intercept -> ~15% base rate
        - 1.35 * z_credit                       # higher score -> lower risk
        + 1.60 * df["debt_to_income"].values    # more leverage -> higher risk
        + 1.20 * credit_utilization             # utilisation -> higher risk
        + 0.18 * late_payments_12m              # late history -> higher risk
        - 0.45 * z_income                        # income cushions risk
        - 0.30 * z_tenure                        # loyalty/tenure lowers risk
        + 0.30 * loan_to_income                 # bigger relative loan -> risk
        + 0.45 * spend_volatility               # erratic spend -> risk
        + (df["employment_status"].values == "Unemployed") * 0.85
        + (df["employment_status"].values == "Contract") * 0.30
    )

    # Irreducible noise -> keeps a hold-out model honest (~85%, not 99%).
    logit = logit + rng.normal(0, 0.85, n)
    p_default = _sigmoid(logit)
    loan_default = rng.binomial(1, p_default)

    df = df.assign(
        late_payments_12m=late_payments_12m,
        avg_monthly_balance=avg_monthly_balance,
        credit_utilization=credit_utilization,
        spend_volatility=spend_volatility,
        loan_default=loan_default.astype(int),
    )
    return df


def generate_transactions(cust: pd.DataFrame, avg_txns: int,
                          rng: np.random.Generator) -> pd.DataFrame:
    """Explode customers into a transaction-level table (>= 1M rows)."""
    n = len(cust)
    # Number of transactions per customer (Poisson, min 3), scaled by tenure.
    tenure_factor = np.clip(cust["account_tenure_months"].values / 48, 0.4, 2.2)
    counts = np.maximum(rng.poisson(avg_txns * tenure_factor), 3)
    total = int(counts.sum())

    cust_ids = np.repeat(cust["customer_id"].values, counts)
    # Higher spenders spend more; tie amount to income + volatility.
    income_rep = np.repeat(cust["annual_income"].values, counts)
    vol_rep = np.repeat(cust["spend_volatility"].values, counts)

    amount = np.abs(
        rng.lognormal(mean=np.log(income_rep / 12 * 0.03),
                      sigma=0.6 + vol_rep * 0.3)
    )
    amount = np.round(np.clip(amount, 10, 500_000), 2)

    # Dates spread across a 24-month window.
    day_offset = rng.integers(0, 730, total)
    dates = pd.to_datetime("2024-01-01") + pd.to_timedelta(day_offset, unit="D")

    txn = pd.DataFrame({
        "transaction_id": np.arange(1, total + 1),
        "customer_id": cust_ids,
        "txn_date": dates,
        "amount": amount,
        "merchant_category": rng.choice(MERCHANT_CATS, size=total, p=MERCHANT_P),
        "channel": rng.choice(TXN_CHANNELS, size=total),
        "is_debit": rng.choice([1, 0], size=total, p=[0.78, 0.22]),
    })
    return txn


def inject_dirt(cust: pd.DataFrame, txn: pd.DataFrame,
                rng: np.random.Generator) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Deliberately add duplicates, outliers and nulls so cleaning has work to do."""
    # 1) Duplicate ~1.5% of transactions (exact row dupes).
    dup_idx = rng.choice(txn.index, size=int(len(txn) * 0.015), replace=False)
    txn = pd.concat([txn, txn.loc[dup_idx]], ignore_index=True)

    # 2) Outliers: blow up a handful of transaction amounts.
    out_idx = rng.choice(txn.index, size=400, replace=False)
    txn.loc[out_idx, "amount"] = txn.loc[out_idx, "amount"] * rng.uniform(50, 300, 400)

    # 3) Duplicate ~0.8% of customers.
    cdup = rng.choice(cust.index, size=int(len(cust) * 0.008), replace=False)
    cust = pd.concat([cust, cust.loc[cdup]], ignore_index=True)

    # 4) Null out some incomes and inject impossible ages.
    null_idx = rng.choice(cust.index, size=int(len(cust) * 0.01), replace=False)
    cust.loc[null_idx, "annual_income"] = np.nan
    bad_age = rng.choice(cust.index, size=120, replace=False)
    cust.loc[bad_age, "age"] = rng.choice([-5, 0, 150, 999], size=120)

    return cust, txn


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--customers", type=int, default=50_000)
    ap.add_argument("--avg-txns", type=int, default=21)
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()

    os.makedirs(RAW_DIR, exist_ok=True)
    rng = np.random.default_rng(args.seed)

    print(f"Generating {args.customers:,} customers ...")
    cust = generate_customers(args.customers, rng)
    cust = attach_behaviour_and_target(cust, rng)

    print(f"Exploding into transactions (~{args.avg_txns} avg/customer) ...")
    txn = generate_transactions(cust, args.avg_txns, rng)

    print("Injecting duplicates / outliers / nulls ...")
    cust, txn = inject_dirt(cust, txn, rng)

    cust_path = os.path.join(RAW_DIR, "customers_raw.csv")
    txn_path = os.path.join(RAW_DIR, "transactions_raw.csv")
    cust.to_csv(cust_path, index=False)
    txn.to_csv(txn_path, index=False)

    print("\nDone.")
    print(f"  customers_raw.csv     {len(cust):>10,} rows  -> {cust_path}")
    print(f"  transactions_raw.csv  {len(txn):>10,} rows  -> {txn_path}")
    print(f"  raw default rate:     {cust['loan_default'].mean():.1%}")


if __name__ == "__main__":
    main()
