
-- ============================================================
-- MarketSignal: SEC Company Facts Staging Model
-- ============================================================
-- Purpose:
--   Convert nested SEC Company Facts JSON into structured
--   financial observations using Snowflake LATERAL FLATTEN.
--
-- Source: MARKETSIGNAL.RAW.EDGAR_COMPANY_FACTS
-- Target: MARKETSIGNAL.SILVER.STG_COMPANY_FACTS
-- ============================================================

{{ config(materialized='table') }}

WITH raw_data AS (

    SELECT
        raw_data,
        source_file,
        ingested_at
    FROM {{ source('raw_sec', 'edgar_company_facts') }}

),

flattened_facts AS (

    SELECT
        LPAD(t.raw_data:cik::VARCHAR, 10, '0')
            AS company_cik,

        t.raw_data:entityName::VARCHAR
            AS company_name,

        'us-gaap' AS metric_namespace,

        metric.KEY::VARCHAR AS metric,

        metric.VALUE:label::VARCHAR AS metric_label,

        unit.KEY::VARCHAR AS unit,

        TRY_TO_DECIMAL(
            observation.VALUE:val::VARCHAR, 38, 4
        ) AS reported_value,

        TRY_TO_DATE(
            observation.VALUE:start::VARCHAR
        ) AS period_start,

        TRY_TO_DATE(
            observation.VALUE:end::VARCHAR
        ) AS period_end,

        observation.VALUE:form::VARCHAR AS filing_type,

        observation.VALUE:accn::VARCHAR AS accession_number,

        TRY_TO_DATE(
            observation.VALUE:filed::VARCHAR
        ) AS filed_date,

        observation.VALUE:fy::INTEGER AS fiscal_year,

        observation.VALUE:fp::VARCHAR AS fiscal_period,

        t.source_file,
        t.ingested_at

    FROM raw_data t,
        LATERAL FLATTEN(
            INPUT => t.raw_data:facts:"us-gaap"
        ) metric,
        LATERAL FLATTEN(
            INPUT => metric.VALUE:units
        ) unit,
        LATERAL FLATTEN(
            INPUT => unit.VALUE
        ) observation

)

SELECT *
FROM flattened_facts
