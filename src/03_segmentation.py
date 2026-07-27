"""
03_segmentation.py
------------------
Segments customers into behavioural clusters and maps them to interpretable
risk tiers. This is the "customer segmentation across 3+ risk segments" step.

Method
    1. Select behavioural + credit features.
    2. Standardise, then run K-Means (k chosen via the elbow / silhouette).
    3. Rank clusters by observed default rate and label them
       Low / Medium / High (and, for k>3, Very High) risk.
    4. Save the labelled table and a segment-profile summary.

Run:
    python src/03_segmentation.py --k 4
"""

from __future__ import annotations

import argparse
import os

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import StandardScaler

PROC_DIR = os.path.join(os.path.dirname(__file__), "..", "data", "processed")
REPORT_DIR = os.path.join(os.path.dirname(__file__), "..", "reports")

SEG_FEATURES = [
    "credit_score", "debt_to_income", "credit_utilization",
    "late_payments_12m", "annual_income", "avg_monthly_balance",
    "spend_volatility", "cash_withdrawal_ratio", "loan_amount",
]

RISK_LABELS = {3: ["Low", "Medium", "High"],
               4: ["Low", "Medium", "High", "Very High"],
               5: ["Very Low", "Low", "Medium", "High", "Very High"]}


def choose_k(X: np.ndarray, ks=(3, 4, 5, 6)) -> None:
    """Print silhouette scores to justify the chosen k (diagnostic only)."""
    print("Silhouette scan (higher = better separation):")
    for k in ks:
        km = KMeans(n_clusters=k, n_init=10, random_state=42).fit(X)
        # Silhouette on a subsample for speed.
        idx = np.random.default_rng(0).choice(len(X), size=min(10000, len(X)),
                                              replace=False)
        s = silhouette_score(X[idx], km.labels_[idx])
        print(f"  k={k}: silhouette={s:.3f}, inertia={km.inertia_:,.0f}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--k", type=int, default=4)
    ap.add_argument("--scan", action="store_true", help="print silhouette scan")
    args = ap.parse_args()

    df = pd.read_csv(os.path.join(PROC_DIR, "model_ready.csv"))
    X = StandardScaler().fit_transform(df[SEG_FEATURES])

    if args.scan:
        choose_k(X)

    km = KMeans(n_clusters=args.k, n_init=10, random_state=42)
    df["cluster"] = km.fit_predict(X)

    # Order clusters by default rate, then assign risk labels.
    order = (df.groupby("cluster")["loan_default"].mean()
             .sort_values().index.tolist())
    labels = RISK_LABELS.get(args.k, [f"Tier {i+1}" for i in range(args.k)])
    cluster_to_risk = {c: labels[i] for i, c in enumerate(order)}
    df["risk_segment"] = df["cluster"].map(cluster_to_risk)

    # Segment profile summary.
    profile = (
        df.groupby("risk_segment")
        .agg(customers=("customer_id", "count"),
             default_rate=("loan_default", "mean"),
             avg_credit_score=("credit_score", "mean"),
             avg_dti=("debt_to_income", "mean"),
             avg_utilization=("credit_utilization", "mean"),
             avg_income=("annual_income", "mean"),
             avg_late_payments=("late_payments_12m", "mean"))
        .reindex([l for l in labels if l in df["risk_segment"].unique()])
        .round(3)
    )

    os.makedirs(REPORT_DIR, exist_ok=True)
    out_path = os.path.join(PROC_DIR, "customers_segmented.csv")
    prof_path = os.path.join(REPORT_DIR, "segment_profile.csv")
    df.to_csv(out_path, index=False)
    profile.to_csv(prof_path)

    print(f"\nSegmented {len(df):,} customers into {args.k} risk segments.\n")
    print(profile.to_string())
    print(f"\nSaved: {out_path}")
    print(f"Saved: {prof_path}")


if __name__ == "__main__":
    main()
