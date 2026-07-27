-- ============================================================================
-- 04_risk_analysis.sql  |  Analytical views for the Power BI dashboard
-- ----------------------------------------------------------------------------
-- Reusable views the Power BI model connects to. Each answers a question the
-- loan-risk / retention dashboard visualises.
-- ============================================================================

USE banking_risk;

-- 1. Portfolio KPIs (single-row card values) ---------------------------------
CREATE OR REPLACE VIEW vw_portfolio_kpis AS
SELECT
    COUNT(*)                                    AS total_customers,
    SUM(loan_amount)                            AS total_loan_exposure,
    ROUND(AVG(loan_default) * 100, 2)           AS portfolio_default_rate_pct,
    ROUND(AVG(credit_score), 0)                 AS avg_credit_score,
    SUM(CASE WHEN loan_default = 1 THEN loan_amount ELSE 0 END)
                                                AS exposure_at_default
FROM customer_analytics;

-- 2. Default rate & exposure by risk segment ---------------------------------
CREATE OR REPLACE VIEW vw_risk_by_segment AS
SELECT
    risk_segment,
    COUNT(*)                                    AS customers,
    ROUND(AVG(loan_default) * 100, 2)           AS default_rate_pct,
    SUM(loan_amount)                            AS segment_exposure,
    ROUND(AVG(credit_score), 0)                 AS avg_credit_score,
    ROUND(AVG(debt_to_income), 3)               AS avg_dti
FROM customer_analytics
GROUP BY risk_segment;

-- 3. Risk by employment status -----------------------------------------------
CREATE OR REPLACE VIEW vw_risk_by_employment AS
SELECT
    employment_status,
    COUNT(*)                                    AS customers,
    ROUND(AVG(loan_default) * 100, 2)           AS default_rate_pct,
    ROUND(AVG(annual_income), 0)                AS avg_income
FROM customer_analytics
GROUP BY employment_status
ORDER BY default_rate_pct DESC;

-- 4. Credit-score band analysis ----------------------------------------------
CREATE OR REPLACE VIEW vw_risk_by_score_band AS
SELECT
    CASE
        WHEN credit_score < 580 THEN '300-579 (Poor)'
        WHEN credit_score < 670 THEN '580-669 (Fair)'
        WHEN credit_score < 740 THEN '670-739 (Good)'
        WHEN credit_score < 800 THEN '740-799 (Very Good)'
        ELSE '800-900 (Excellent)'
    END                                         AS score_band,
    COUNT(*)                                    AS customers,
    ROUND(AVG(loan_default) * 100, 2)           AS default_rate_pct
FROM customer_analytics
GROUP BY score_band
ORDER BY MIN(credit_score);

-- 5. Monthly transaction volume & value (spend trend) ------------------------
CREATE OR REPLACE VIEW vw_monthly_txn_trend AS
SELECT
    DATE_FORMAT(txn_date, '%Y-%m-01')           AS month,
    COUNT(*)                                    AS txn_count,
    ROUND(SUM(amount), 2)                       AS total_value,
    ROUND(AVG(amount), 2)                       AS avg_value
FROM transactions_clean
GROUP BY DATE_FORMAT(txn_date, '%Y-%m-01')
ORDER BY month;

-- 6. Geographic risk (default rate by city) ----------------------------------
CREATE OR REPLACE VIEW vw_risk_by_city AS
SELECT
    city,
    COUNT(*)                                    AS customers,
    ROUND(AVG(loan_default) * 100, 2)           AS default_rate_pct,
    SUM(loan_amount)                            AS city_exposure
FROM customer_analytics
GROUP BY city
ORDER BY default_rate_pct DESC;

-- 7. High-value customers at risk (retention target list) --------------------
--    Good income + high engagement but flagged High/Very High risk: the
--    accounts worth a proactive retention / restructuring outreach.
CREATE OR REPLACE VIEW vw_retention_targets AS
SELECT
    customer_id, credit_score, annual_income, loan_amount,
    debt_to_income, risk_segment, txn_count, total_spend
FROM customer_analytics
WHERE risk_segment IN ('High', 'Very High')
  AND annual_income >= 800000
  AND txn_count >= 20
ORDER BY annual_income DESC;
