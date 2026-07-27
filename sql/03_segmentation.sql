-- ============================================================================
-- 03_segmentation.sql  |  Behavioural aggregation + rule-based risk segments
-- ----------------------------------------------------------------------------
-- Aggregates the 1M+ clean transactions into per-customer features and assigns
-- each customer to one of 4 risk segments using transparent business rules.
-- (The K-Means version lives in src/03_segmentation.py; this SQL version is the
--  explainable, auditable tier a risk team would sign off on.)
-- ============================================================================

USE banking_risk;

-- ---------------------------------------------------------------------------
-- 1. Behavioural features from the transaction ledger
-- ---------------------------------------------------------------------------
DROP TABLE IF EXISTS customer_features;
CREATE TABLE customer_features AS
SELECT
    customer_id,
    COUNT(*)                                             AS txn_count,
    SUM(amount)                                          AS total_spend,
    AVG(amount)                                          AS avg_txn_amount,
    STDDEV_SAMP(amount)                                  AS std_txn_amount,
    MAX(amount)                                          AS max_txn_amount,
    AVG(is_debit)                                        AS debit_ratio,
    AVG(CASE WHEN merchant_category = 'Cash Withdrawal'
             THEN 1 ELSE 0 END)                          AS cash_withdrawal_ratio,
    AVG(CASE WHEN merchant_category = 'EMI/Loan'
             THEN 1 ELSE 0 END)                          AS emi_spend_ratio
FROM transactions_clean
GROUP BY customer_id;

-- ---------------------------------------------------------------------------
-- 2. Analytics base table = customer master + behavioural features
-- ---------------------------------------------------------------------------
DROP TABLE IF EXISTS customer_analytics;
CREATE TABLE customer_analytics AS
SELECT c.*,
       f.txn_count, f.total_spend, f.avg_txn_amount, f.std_txn_amount,
       f.max_txn_amount, f.debit_ratio, f.cash_withdrawal_ratio, f.emi_spend_ratio
FROM customers_clean c
JOIN customer_features f USING (customer_id);

-- ---------------------------------------------------------------------------
-- 3. Rule-based risk segmentation (4 tiers)
--    Points-based scorecard on the strongest, most explainable drivers.
-- ---------------------------------------------------------------------------
ALTER TABLE customer_analytics ADD COLUMN risk_score INT;
ALTER TABLE customer_analytics ADD COLUMN risk_segment VARCHAR(12);

UPDATE customer_analytics
SET risk_score =
      (CASE WHEN credit_score      < 600  THEN 3
            WHEN credit_score      < 680  THEN 2
            WHEN credit_score      < 750  THEN 1 ELSE 0 END)
    + (CASE WHEN debt_to_income    > 0.60 THEN 3
            WHEN debt_to_income    > 0.40 THEN 2
            WHEN debt_to_income    > 0.25 THEN 1 ELSE 0 END)
    + (CASE WHEN credit_utilization > 0.75 THEN 2
            WHEN credit_utilization > 0.50 THEN 1 ELSE 0 END)
    + (CASE WHEN late_payments_12m  >= 3   THEN 3
            WHEN late_payments_12m  >= 1   THEN 1 ELSE 0 END);

UPDATE customer_analytics
SET risk_segment = CASE
        WHEN risk_score >= 8 THEN 'Very High'
        WHEN risk_score >= 5 THEN 'High'
        WHEN risk_score >= 2 THEN 'Medium'
        ELSE 'Low'
    END;

-- ---------------------------------------------------------------------------
-- 4. Segment profile — validates the tiers against realised default rates
-- ---------------------------------------------------------------------------
SELECT
    risk_segment,
    COUNT(*)                                   AS customers,
    ROUND(AVG(loan_default), 3)                AS default_rate,
    ROUND(AVG(credit_score), 0)                AS avg_credit_score,
    ROUND(AVG(debt_to_income), 3)              AS avg_dti,
    ROUND(AVG(annual_income), 0)               AS avg_income,
    ROUND(AVG(late_payments_12m), 2)           AS avg_late_payments
FROM customer_analytics
GROUP BY risk_segment
ORDER BY FIELD(risk_segment, 'Low', 'Medium', 'High', 'Very High');
