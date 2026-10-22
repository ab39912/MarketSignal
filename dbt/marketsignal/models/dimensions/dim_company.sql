
-- ============================================================
-- MarketSignal: Gold Company Dimension
-- ============================================================
-- Purpose:
--   Create one record per company from SEC financial data.
-- ============================================================

{{ config(
    materialized='table',
    schema='GOLD'
) }}

SELECT
    company_cik,

    MAX(company_name) AS company_name,

    COUNT(*) AS total_financial_observations,

    COUNT(DISTINCT metric) AS unique_metrics,

    COUNT(DISTINCT accession_number) AS unique_filings,

    MIN(period_end) AS earliest_reporting_period,

    MAX(period_end) AS latest_reporting_period

FROM {{ ref('stg_company_facts') }}

GROUP BY company_cik
