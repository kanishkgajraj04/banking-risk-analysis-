-- ============================================================================
-- 01_schema.sql  |  Banking Risk Analytics — MySQL schema
-- ----------------------------------------------------------------------------
-- Creates the raw landing tables that the CSVs from src/01_generate_data.py
-- are loaded into (e.g. via LOAD DATA INFILE or the MySQL Import Wizard).
-- ============================================================================

CREATE DATABASE IF NOT EXISTS banking_risk
    CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE banking_risk;

-- ---------------------------------------------------------------------------
-- Customer master (one row per customer; raw file contains some duplicates)
-- ---------------------------------------------------------------------------
DROP TABLE IF EXISTS customers_raw;
CREATE TABLE customers_raw (
    customer_id            BIGINT,
    age                    INT,
    annual_income          DECIMAL(12,2),
    employment_status      VARCHAR(20),
    account_tenure_months  INT,
    credit_score           INT,
    debt_to_income         DECIMAL(6,4),
    num_credit_lines       INT,
    loan_amount            DECIMAL(14,2),
    loan_term_months       INT,
    home_ownership         VARCHAR(15),
    city                   VARCHAR(30),
    late_payments_12m      INT,
    avg_monthly_balance    DECIMAL(14,2),
    credit_utilization     DECIMAL(6,4),
    spend_volatility       DECIMAL(6,4),
    loan_default           TINYINT
);

-- ---------------------------------------------------------------------------
-- Transaction ledger (>= 1M rows; raw file contains duplicates + outliers)
-- ---------------------------------------------------------------------------
DROP TABLE IF EXISTS transactions_raw;
CREATE TABLE transactions_raw (
    transaction_id     BIGINT,
    customer_id        BIGINT,
    txn_date           DATE,
    amount             DECIMAL(14,2),
    merchant_category  VARCHAR(30),
    channel            VARCHAR(15),
    is_debit           TINYINT
);

-- Helpful indexes for the cleaning / aggregation queries that follow.
CREATE INDEX idx_txn_customer ON transactions_raw (customer_id);
CREATE INDEX idx_txn_amount   ON transactions_raw (amount);
CREATE INDEX idx_cust_id      ON customers_raw (customer_id);

-- ---------------------------------------------------------------------------
-- Example bulk load (adjust the path & secure_file_priv as needed)
-- ---------------------------------------------------------------------------
-- LOAD DATA INFILE '/var/lib/mysql-files/customers_raw.csv'
--   INTO TABLE customers_raw
--   FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
--   LINES TERMINATED BY '\n' IGNORE 1 ROWS;
--
-- LOAD DATA INFILE '/var/lib/mysql-files/transactions_raw.csv'
--   INTO TABLE transactions_raw
--   FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
--   LINES TERMINATED BY '\n' IGNORE 1 ROWS;
