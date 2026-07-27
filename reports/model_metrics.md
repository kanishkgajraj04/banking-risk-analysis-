# Model Metrics — Logistic Regression (Credit Default)

- **Accuracy (hold-out):** 0.849
- **ROC-AUC (hold-out):** 0.828
- **Cross-val ROC-AUC:** 0.832 ± 0.002
- **Precision / Recall / F1 (default class):** 0.662 / 0.338 / 0.447
- **Test set size:** 12,971 customers (default rate 18.1%)

## Classification report

```
              precision    recall  f1-score   support

  No Default       0.87      0.96      0.91     10626
     Default       0.66      0.34      0.45      2345

    accuracy                           0.85     12971
   macro avg       0.77      0.65      0.68     12971
weighted avg       0.83      0.85      0.83     12971
```

## Top risk drivers (by |coefficient|)

| Feature | Coefficient (log-odds) | Direction |
|---|---:|---|
| credit_score | -1.048 | ↓ risk |
| annual_income | -0.608 | ↓ risk |
| employment_status_Salaried | -0.504 | ↓ risk |
| employment_status_Self-Employed | -0.479 | ↓ risk |
| employment_status_Retired | -0.464 | ↓ risk |
| loan_amount | +0.394 | ↑ risk |
| home_ownership_Rented | -0.370 | ↓ risk |
| home_ownership_Family | -0.335 | ↓ risk |

*Positive coefficients raise the log-odds of default; negative coefficients lower it.*
