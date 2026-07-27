#!/usr/bin/env bash
# Run the full pipeline end to end.
# Usage: bash run_all.sh
set -euo pipefail

echo "==> 1/5  Generating synthetic data (1M+ transactions)"
python3 src/01_generate_data.py --customers 52000 --avg-txns 22 --seed 42

echo "==> 2/5  Cleaning + feature engineering"
python3 src/02_clean_data.py

echo "==> 3/5  Customer segmentation (4 risk segments)"
python3 src/03_segmentation.py --k 4

echo "==> 4/5  Training Logistic Regression credit-risk model"
python3 src/04_train_model.py

echo "==> 5/5  Exporting Power BI extracts"
python3 src/05_export_powerbi.py

echo ""
echo "Done. See reports/model_metrics.md and reports/figures/ for results."
