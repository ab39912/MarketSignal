
-- ============================================================
-- MarketSignal: Gold Financial Fundamentals Fact Table
-- ============================================================
-- Grain:
-- One latest-filed observation per company, metric,
-- unit, period_start, and period_end.
--
-- Source: SILVER.STG_COMPANY_FACTS
-- Target: GOLD.FACT_COMPANY_FUNDAMENTALS
-- ============================================================

{{ config(
    materialized='table',
    schema='GOLD'
) }}

WITH source_data AS (

    SELECT *
    FROM {{ ref('stg_company_facts') }}
    WHERE
        reported_value IS NOT NULL
        AND period_end IS NOT NULL
),

ranked_observations AS (

    SELECT
        *,
        ROW_NUMBER() OVER (
            PARTITION BY
                company_cik,
                metric_namespace,
                metric,
                unit,
                period_start,
                period_end
            ORDER BY
                filed_date DESC NULLS LAST,
                ingested_at DESC,
                accession_number DESC
        ) AS observation_rank

    FROM source_data
),

latest_observations AS (

    SELECT *
    FROM ranked_observations
    WHERE observation_rank = 1
)

SELECT
    SHA2(
        CONCAT_WS(
            '|',
            company_cik,
            metric_namespace,
            metric,
            unit,
            COALESCE(TO_VARCHAR(period_start), 'INSTANT'),
            TO_VARCHAR(period_end)
        ),
        256
    ) AS observation_id,

    company_cik,
    company_name,
    metric_namespace,
    metric,
    metric_label,
    unit,
    reported_value,
    period_start,
    period_end,
    filing_type,
    accession_number,
    filed_date,
    fiscal_year,
    fiscal_period,
    source_file,
    ingested_at

FROM latest_observations
