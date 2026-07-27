-- ============================================================================
-- 02_data_cleaning.sql  |  Mine & clean 1M+ records
-- ----------------------------------------------------------------------------
-- Mirrors src/02_clean_data.py in pure SQL: removes duplicates, strips
-- impossible values, imputes nulls, and drops transaction-amount outliers.
-- Produces two clean tables: customers_clean and transactions_clean.
-- ============================================================================

USE banking_risk;

-- ---------------------------------------------------------------------------
-- 1. TRANSACTIONS — de-duplicate exact rows
--    (window function keeps the first occurrence of each identical row)
-- ---------------------------------------------------------------------------
DROP TABLE IF EXISTS transactions_clean;
CREATE TABLE transactions_clean AS
WITH deduped AS (
    SELECT *,
           ROW_NUMBER() OVER (
               PARTITION BY transaction_id, customer_id, txn_date,
                            amount, merchant_category, channel, is_debit
               ORDER BY transaction_id
           ) AS rn
    FROM transactions_raw
)
SELECT transaction_id, customer_id, txn_date, amount,
       merchant_category, channel, is_debit
FROM deduped
WHERE rn = 1
  AND amount > 0;                     -- drop non-positive amounts

-- ---------------------------------------------------------------------------
-- 2. TRANSACTIONS — remove amount outliers via the IQR (Tukey) rule, k = 3
-- ---------------------------------------------------------------------------
-- MySQL 8 lacks a built-in PERCENTILE_CONT, so we derive quartiles with
-- ordered window ranks, then delete rows beyond Q3 + 3*IQR / below Q1 - 3*IQR.
SET @q1 := (
    SELECT amount FROM (
        SELECT amount, NTILE(4) OVER (ORDER BY amount) AS q FROM transactions_clean
    ) t WHERE q = 1 ORDER BY amount DESC LIMIT 1);
SET @q3 := (
    SELECT amount FROM (
        SELECT amount, NTILE(4) OVER (ORDER BY amount) AS q FROM transactions_clean
    ) t WHERE q = 3 ORDER BY amount DESC LIMIT 1);
SET @iqr := @q3 - @q1;
SET @upper := @q3 + 3 * @iqr;
SET @lower := @q1 - 3 * @iqr;

DELETE FROM transactions_clean
WHERE amount > @upper OR amount < @lower;

-- ---------------------------------------------------------------------------
-- 3. CUSTOMERS — de-duplicate on customer_id, fix ages, impute income
-- ---------------------------------------------------------------------------
DROP TABLE IF EXISTS customers_clean;

-- Median income for imputation (MySQL 8 percentile workaround).
SET @median_income := (
    SELECT annual_income FROM (
        SELECT annual_income,
               ROW_NUMBER() OVER (ORDER BY annual_income) AS rn,
               COUNT(*)     OVER ()                       AS n
        FROM customers_raw WHERE annual_income IS NOT NULL
    ) t WHERE rn = FLOOR(n / 2));

CREATE TABLE customers_clean AS
WITH deduped AS (
    SELECT *,
           ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY customer_id) AS rn
    FROM customers_raw
)
SELECT customer_id, age, employment_status, account_tenure_months,
       credit_score, debt_to_income, num_credit_lines, loan_amount,
       loan_term_months, home_ownership, city, late_payments_12m,
       avg_monthly_balance, credit_utilization, spend_volatility, loan_default,
       COALESCE(annual_income, @median_income) AS annual_income
FROM deduped
WHERE rn = 1
  AND age BETWEEN 18 AND 100;          -- drop impossible ages

-- ---------------------------------------------------------------------------
-- 4. QA — quick before/after counts to confirm the clean-up
-- ---------------------------------------------------------------------------
SELECT 'transactions_raw'   AS tbl, COUNT(*) AS rows FROM transactions_raw
UNION ALL
SELECT 'transactions_clean', COUNT(*) FROM transactions_clean
UNION ALL
SELECT 'customers_raw',      COUNT(*) FROM customers_raw
UNION ALL
SELECT 'customers_clean',    COUNT(*) FROM customers_clean;
