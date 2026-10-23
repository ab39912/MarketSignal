
-- ============================================================
-- MarketSignal
-- File: snowflake/sql/stages.sql
--
-- Purpose:
--   Configure AWS S3 access for Snowflake.
--
-- Stages:
--   1. SEC_STAGE
--      SEC Company Facts and raw filing data
--
--   2. SEC_PROCESSED_STAGE
--      Parsed SEC filing text and sections
--
-- IMPORTANT:
--   The AWS role must trust the Snowflake storage
--   integration and have S3 read permissions.
--
--   Do not use CREATE OR REPLACE on an existing
--   storage integration. It can disrupt existing
--   stages.
-- ============================================================


-- ============================================================
-- STEP 1: Snowflake context
-- ============================================================

USE ROLE ACCOUNTADMIN;

USE WAREHOUSE MARKETSIGNAL_WH;

USE DATABASE MARKETSIGNAL;

USE SCHEMA RAW;


-- ============================================================
-- STEP 2: Create storage integration if missing
-- ============================================================
-- The integration already exists in MarketSignal.
-- IF NOT EXISTS preserves the existing integration
-- and its AWS trust configuration.

CREATE STORAGE INTEGRATION IF NOT EXISTS MARKETSIGNAL_S3_INT
    TYPE = EXTERNAL_STAGE
    STORAGE_PROVIDER = 'S3'
    ENABLED = TRUE
    STORAGE_AWS_ROLE_ARN =
        'arn:aws:iam::768132174945:role/MarketSignalSnowflakeRole'
    STORAGE_ALLOWED_LOCATIONS = (
        's3://marketsignal-data-ab39912/raw/',
        's3://marketsignal-data-ab39912/processed/sec/filing_text/'
    )
    COMMENT = 'AWS S3 integration for MarketSignal';


-- ============================================================
-- STEP 3: Extend existing integration permissions
-- ============================================================
-- Keep the original RAW prefix.
-- Add access to processed SEC filing text.

ALTER STORAGE INTEGRATION MARKETSIGNAL_S3_INT
SET STORAGE_ALLOWED_LOCATIONS = (
    's3://marketsignal-data-ab39912/raw/',
    's3://marketsignal-data-ab39912/processed/sec/filing_text/'
);


-- ============================================================
-- STEP 4: Verify storage integration
-- ============================================================

DESC INTEGRATION MARKETSIGNAL_S3_INT;


-- ============================================================
-- STEP 5: RAW SEC external stage
-- ============================================================
-- Existing stage for Company Facts ingestion.
-- IF NOT EXISTS prevents replacing the original.

CREATE STAGE IF NOT EXISTS MARKETSIGNAL.RAW.SEC_STAGE
    URL = 's3://marketsignal-data-ab39912/raw/sec/'
    STORAGE_INTEGRATION = MARKETSIGNAL_S3_INT
    FILE_FORMAT = (TYPE = JSON)
    COMMENT = 'Raw SEC data in AWS S3';


-- ============================================================
-- STEP 6: Processed SEC filing external stage
-- ============================================================
-- New stage for extracted filing text and sections.

CREATE STAGE IF NOT EXISTS MARKETSIGNAL.RAW.SEC_PROCESSED_STAGE
    URL = 's3://marketsignal-data-ab39912/processed/sec/filing_text/'
    STORAGE_INTEGRATION = MARKETSIGNAL_S3_INT
    FILE_FORMAT = (TYPE = JSON)
    COMMENT = 'Processed SEC filing sections in AWS S3';


-- ============================================================
-- STEP 7: Verify both stages exist
-- ============================================================

SHOW STAGES IN SCHEMA MARKETSIGNAL.RAW;


-- ============================================================
-- STEP 8: Verify original SEC data access
-- ============================================================

LIST @MARKETSIGNAL.RAW.SEC_STAGE/company_facts/;


-- ============================================================
-- STEP 9: Verify processed filing access
-- ============================================================

LIST @MARKETSIGNAL.RAW.SEC_PROCESSED_STAGE
PATTERN = '.*sections[.]json';


-- ============================================================
-- STEP 10: Preview Apple 10-K section metadata
-- ============================================================

SELECT
    t.$1:ticker::STRING AS TICKER,

    t.$1:form::STRING AS FORM_TYPE,

    t.$1:accession_number::STRING AS ACCESSION_NUMBER,

    t.$1:sections:item_1a:word_count::INTEGER
        AS RISK_FACTOR_WORDS,

    t.$1:sections:item_7:word_count::INTEGER
        AS MDA_WORDS,

    t.$1:validation_status::STRING
        AS VALIDATION_STATUS

FROM
    @MARKETSIGNAL.RAW.SEC_PROCESSED_STAGE/AAPL/10-K/0000320193-25-000079/sections.json t;


-- ============================================================
-- END OF FILE
-- ============================================================
