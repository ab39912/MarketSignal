
-- ============================================================
-- MarketSignal: Load SEC Company Facts from AWS S3
-- ============================================================
-- Purpose:
--   1. Load SEC Company Facts JSON from an external S3 stage
--   2. Preserve the original nested JSON using VARIANT
--   3. Record source file metadata
--   4. Verify successful ingestion
-- ============================================================

USE DATABASE MARKETSIGNAL;
USE SCHEMA RAW;
USE WAREHOUSE MARKETSIGNAL_WH;

-- Load AAPL Company Facts from S3 into Snowflake
COPY INTO MARKETSIGNAL.RAW.EDGAR_COMPANY_FACTS
    (RAW_DATA, SOURCE_FILE)
FROM (
    SELECT
        t.$1,
        METADATA$FILENAME
    FROM @MARKETSIGNAL.RAW.SEC_STAGE/company_facts/AAPL/company_facts.json t
)
ON_ERROR = 'ABORT_STATEMENT';

-- Verify total raw documents loaded
SELECT
    COUNT(*) AS TOTAL_DOCUMENTS
FROM MARKETSIGNAL.RAW.EDGAR_COMPANY_FACTS;

-- View ingested company metadata
SELECT
    RAW_DATA:cik::STRING AS CIK,
    RAW_DATA:entityName::STRING AS COMPANY_NAME,
    SOURCE_FILE,
    INGESTED_AT
FROM MARKETSIGNAL.RAW.EDGAR_COMPANY_FACTS;
