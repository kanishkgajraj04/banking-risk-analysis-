"""
04_train_model.py
-----------------
Trains and evaluates a Logistic Regression credit-risk model that predicts
loan default (a proxy for loan-repayment risk).

Outputs
    reports/model_metrics.md          headline metrics + classification report
    reports/figures/confusion_matrix.png
    reports/figures/roc_curve.png
    reports/figures/feature_importance.png
    reports/figures/segment_default_rate.png
    models/logreg_pipeline.joblib     the fitted pipeline

Run:
    python src/04_train_model.py
"""

from __future__ import annotations

import os

import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (accuracy_score, classification_report,
                             confusion_matrix, precision_recall_fscore_support,
                             roc_auc_score, roc_curve)
from sklearn.model_selection import cross_val_score, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

BASE = os.path.join(os.path.dirname(__file__), "..")
PROC_DIR = os.path.join(BASE, "data", "processed")
REPORT_DIR = os.path.join(BASE, "reports")
FIG_DIR = os.path.join(REPORT_DIR, "figures")
MODEL_DIR = os.path.join(BASE, "models")

DROP_COLS = ["customer_id", "loan_default", "city", "cluster", "risk_segment"]

# A calm, professional palette for the figures.
C_PRIMARY = "#1f5673"
C_ACCENT = "#c44e56"
C_MUTED = "#8aa1b1"


def load_data() -> pd.DataFrame:
    seg = os.path.join(PROC_DIR, "customers_segmented.csv")
    ready = os.path.join(PROC_DIR, "model_ready.csv")
    path = seg if os.path.exists(seg) else ready
    return pd.read_csv(path)


def build_pipeline(X: pd.DataFrame) -> Pipeline:
    num = X.select_dtypes(include=[np.number]).columns.tolist()
    cat = [c for c in X.columns if c not in num]
    pre = ColumnTransformer([
        ("num", StandardScaler(), num),
        ("cat", OneHotEncoder(handle_unknown="ignore"), cat),
    ])
    clf = LogisticRegression(max_iter=1000, C=1.0, class_weight=None,
                             random_state=42)
    return Pipeline([("pre", pre), ("clf", clf)])


def feature_names(pipe: Pipeline) -> list[str]:
    pre = pipe.named_steps["pre"]
    num = pre.transformers_[0][2]
    cat_enc = pre.named_transformers_["cat"]
    cat = cat_enc.get_feature_names_out(pre.transformers_[1][2]).tolist()
    return list(num) + cat


def plot_confusion(cm: np.ndarray, path: str) -> None:
    fig, ax = plt.subplots(figsize=(5, 4.2))
    im = ax.imshow(cm, cmap="Blues")
    labels = ["No Default", "Default"]
    ax.set_xticks([0, 1], labels=labels)
    ax.set_yticks([0, 1], labels=labels)
    ax.set_xlabel("Predicted"); ax.set_ylabel("Actual")
    ax.set_title("Confusion Matrix — Test Set")
    for i in range(2):
        for j in range(2):
            ax.text(j, i, f"{cm[i, j]:,}", ha="center", va="center",
                    color="white" if cm[i, j] > cm.max() / 2 else "black",
                    fontsize=12, fontweight="bold")
    fig.colorbar(im, fraction=0.046, pad=0.04)
    fig.tight_layout(); fig.savefig(path, dpi=140); plt.close(fig)


def plot_roc(y_true, y_score, auc, path: str) -> None:
    fpr, tpr, _ = roc_curve(y_true, y_score)
    fig, ax = plt.subplots(figsize=(5, 4.2))
    ax.plot(fpr, tpr, color=C_PRIMARY, lw=2.2, label=f"LogReg (AUC = {auc:.3f})")
    ax.plot([0, 1], [0, 1], color=C_MUTED, ls="--", lw=1)
    ax.set_xlabel("False Positive Rate"); ax.set_ylabel("True Positive Rate")
    ax.set_title("ROC Curve — Credit Default Model")
    ax.legend(loc="lower right"); fig.tight_layout()
    fig.savefig(path, dpi=140); plt.close(fig)


def plot_importance(names, coefs, path: str, top=15) -> None:
    order = np.argsort(np.abs(coefs))[::-1][:top]
    names = np.array(names)[order]; coefs = np.array(coefs)[order]
    colors = [C_ACCENT if c > 0 else C_PRIMARY for c in coefs]
    fig, ax = plt.subplots(figsize=(7, 5.5))
    ax.barh(range(len(coefs)), coefs, color=colors)
    ax.set_yticks(range(len(coefs)), labels=names)
    ax.invert_yaxis()
    ax.axvline(0, color="black", lw=0.8)
    ax.set_xlabel("Coefficient (log-odds of default)")
    ax.set_title("Top Drivers of Credit Risk")
    fig.tight_layout(); fig.savefig(path, dpi=140); plt.close(fig)


def plot_segment(df: pd.DataFrame, path: str) -> None:
    if "risk_segment" not in df.columns:
        return
    order = ["Very Low", "Low", "Medium", "High", "Very High"]
    seg = (df.groupby("risk_segment")["loan_default"].mean()
           .reindex([o for o in order if o in df["risk_segment"].unique()]))
    fig, ax = plt.subplots(figsize=(6, 4))
    ax.bar(seg.index, seg.values * 100, color=C_PRIMARY)
    for i, v in enumerate(seg.values):
        ax.text(i, v * 100 + 0.6, f"{v*100:.1f}%", ha="center", fontsize=10)
    ax.set_ylabel("Default Rate (%)")
    ax.set_title("Default Rate by Risk Segment")
    fig.tight_layout(); fig.savefig(path, dpi=140); plt.close(fig)


def main() -> None:
    os.makedirs(FIG_DIR, exist_ok=True)
    os.makedirs(MODEL_DIR, exist_ok=True)

    df = load_data()
    y = df["loan_default"].astype(int)
    X = df.drop(columns=[c for c in DROP_COLS if c in df.columns])

    X_tr, X_te, y_tr, y_te = train_test_split(
        X, y, test_size=0.25, stratify=y, random_state=42)

    pipe = build_pipeline(X)
    print("Cross-validating (5-fold ROC-AUC) ...")
    cv_auc = cross_val_score(pipe, X_tr, y_tr, cv=5, scoring="roc_auc")
    print(f"  CV AUC: {cv_auc.mean():.3f} +/- {cv_auc.std():.3f}")

    print("Fitting on train, evaluating on hold-out ...")
    pipe.fit(X_tr, y_tr)
    y_pred = pipe.predict(X_te)
    y_score = pipe.predict_proba(X_te)[:, 1]

    acc = accuracy_score(y_te, y_pred)
    auc = roc_auc_score(y_te, y_score)
    prec, rec, f1, _ = precision_recall_fscore_support(
        y_te, y_pred, average="binary", zero_division=0)
    cm = confusion_matrix(y_te, y_pred)
    report = classification_report(y_te, y_pred,
                                   target_names=["No Default", "Default"],
                                   zero_division=0)

    # Figures.
    plot_confusion(cm, os.path.join(FIG_DIR, "confusion_matrix.png"))
    plot_roc(y_te, y_score, auc, os.path.join(FIG_DIR, "roc_curve.png"))
    names = feature_names(pipe)
    coefs = pipe.named_steps["clf"].coef_[0]
    plot_importance(names, coefs, os.path.join(FIG_DIR, "feature_importance.png"))
    plot_segment(df, os.path.join(FIG_DIR, "segment_default_rate.png"))

    # Persist model.
    model_path = os.path.join(MODEL_DIR, "logreg_pipeline.joblib")
    joblib.dump(pipe, model_path)

    # Metrics markdown.
    top = sorted(zip(names, coefs), key=lambda t: abs(t[1]), reverse=True)[:8]
    md = [
        "# Model Metrics — Logistic Regression (Credit Default)\n",
        f"- **Accuracy (hold-out):** {acc:.3f}",
        f"- **ROC-AUC (hold-out):** {auc:.3f}",
        f"- **Cross-val ROC-AUC:** {cv_auc.mean():.3f} ± {cv_auc.std():.3f}",
        f"- **Precision / Recall / F1 (default class):** "
        f"{prec:.3f} / {rec:.3f} / {f1:.3f}",
        f"- **Test set size:** {len(y_te):,} customers "
        f"(default rate {y_te.mean():.1%})\n",
        "## Classification report\n",
        "```",
        report.rstrip(),
        "```\n",
        "## Top risk drivers (by |coefficient|)\n",
        "| Feature | Coefficient (log-odds) | Direction |",
        "|---|---:|---|",
    ]
    for name, c in top:
        md.append(f"| {name} | {c:+.3f} | "
                  f"{'↑ risk' if c > 0 else '↓ risk'} |")
    md.append("\n*Positive coefficients raise the log-odds of default; "
              "negative coefficients lower it.*\n")
    with open(os.path.join(REPORT_DIR, "model_metrics.md"), "w") as f:
        f.write("\n".join(md))

    print("\n=== HOLD-OUT RESULTS ===")
    print(f"  Accuracy : {acc:.4f}")
    print(f"  ROC-AUC  : {auc:.4f}")
    print(f"  Precision: {prec:.4f}  Recall: {rec:.4f}  F1: {f1:.4f}")
    print("\nSaved model, figures, and reports/model_metrics.md")


if __name__ == "__main__":
    main()
