
-- ============================================================
-- MarketSignal: RAW Layer Tables
-- ============================================================
-- Purpose:
--   Create raw ingestion tables for SEC financial data.
--
-- Data Source:
--   SEC EDGAR Company Facts API
--
-- Storage:
--   AWS S3 -> Snowflake RAW schema
-- ============================================================

USE DATABASE MARKETSIGNAL;
USE SCHEMA RAW;
USE WAREHOUSE MARKETSIGNAL_WH;

-- Create raw SEC Company Facts table
CREATE TABLE IF NOT EXISTS MARKETSIGNAL.RAW.EDGAR_COMPANY_FACTS (
    RAW_DATA VARIANT,
    SOURCE_FILE VARCHAR,
    INGESTED_AT TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP()
);
