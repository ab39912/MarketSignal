
-- ============================================================
-- MarketSignal: SEC Company Facts Exploration & Profiling
-- ============================================================
-- Purpose:
--   1. Explore nested SEC financial data
--   2. Identify financial reporting categories
--   3. Flatten JSON into structured financial observations
--   4. Profile dataset size and historical coverage
-- ============================================================

USE DATABASE MARKETSIGNAL;
USE SCHEMA RAW;
USE WAREHOUSE MARKETSIGNAL_WH;

-- ============================================================
-- 1. Inspect Financial Data Categories
-- ============================================================

SELECT
    RAW_DATA:entityName::STRING AS COMPANY,
    OBJECT_KEYS(RAW_DATA:facts) AS FACT_CATEGORIES
FROM MARKETSIGNAL.RAW.EDGAR_COMPANY_FACTS;


-- ============================================================
-- 2. Extract Individual Financial Observations
-- ============================================================
-- FLATTEN expands nested US-GAAP metrics, their units,
-- and reported observations into relational rows.

SELECT
    t.RAW_DATA:entityName::STRING AS COMPANY,
    metric.KEY::STRING AS METRIC,
    metric.VALUE:label::STRING AS METRIC_LABEL,
    unit.KEY::STRING AS UNIT,
    observation.VALUE:val::NUMBER(38,4) AS REPORTED_VALUE,
    observation.VALUE:start::DATE AS PERIOD_START,
    observation.VALUE:end::DATE AS PERIOD_END,
    observation.VALUE:form::STRING AS FILING_TYPE,
    observation.VALUE:accn::STRING AS ACCESSION_NUMBER
FROM MARKETSIGNAL.RAW.EDGAR_COMPANY_FACTS t,
    LATERAL FLATTEN(
        INPUT => t.RAW_DATA:facts:"us-gaap"
    ) metric,
    LATERAL FLATTEN(
        INPUT => metric.VALUE:units
    ) unit,
    LATERAL FLATTEN(
        INPUT => unit.VALUE
    ) observation
LIMIT 20;


-- ============================================================
-- 3. Profile Financial Data
-- ============================================================
-- Calculate:
--   Total reported financial observations
--   Unique US-GAAP metrics
--   Unique filing accession numbers
--   Earliest and latest reporting periods

SELECT
    COUNT(*) AS TOTAL_FINANCIAL_RECORDS,
    COUNT(DISTINCT metric.KEY::STRING) AS UNIQUE_METRICS,
    COUNT(DISTINCT observation.VALUE:accn::STRING) AS UNIQUE_FILINGS,
    MIN(observation.VALUE:end::DATE) AS EARLIEST_PERIOD,
    MAX(observation.VALUE:end::DATE) AS LATEST_PERIOD
FROM MARKETSIGNAL.RAW.EDGAR_COMPANY_FACTS t,
    LATERAL FLATTEN(
        INPUT => t.RAW_DATA:facts:"us-gaap"
    ) metric,
    LATERAL FLATTEN(
        INPUT => metric.VALUE:units
    ) unit,
    LATERAL FLATTEN(
        INPUT => unit.VALUE
    ) observation;
