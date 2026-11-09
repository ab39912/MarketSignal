
-- ============================================================
-- MarketSignal: Annual Net Income
-- ============================================================
-- One annual net income observation per company and period.
-- Source: GOLD.FACT_COMPANY_FUNDAMENTALS
-- ============================================================

{{ config(
    materialized='view',
    schema='GOLD',
    grants={'select': ['ACCOUNTADMIN']}
) }}

WITH annual_candidates AS (

    SELECT
        CASE TRY_TO_NUMBER(company_cik)
            WHEN 320193 THEN 'AAPL'
            WHEN 1018724 THEN 'AMZN'
            WHEN 1652044 THEN 'GOOGL'
            WHEN 789019 THEN 'MSFT'
            WHEN 1045810 THEN 'NVDA'
        END AS ticker,

        company_name,
        company_cik,
        period_start,
        period_end,
        reported_value,
        metric,
        fiscal_year,
        filed_date,
        accession_number,
        observation_id

    FROM {{ ref('fact_company_fundamentals') }}

    WHERE metric_namespace = 'us-gaap'
      AND metric = 'NetIncomeLoss'
      AND unit = 'USD'
      AND filing_type IN ('10-K', '10-K/A')
      AND period_start IS NOT NULL
      AND period_end IS NOT NULL
      AND DATEDIFF(
          'day',
          period_start,
          period_end
      ) BETWEEN 330 AND 380
),

deduplicated AS (

    SELECT *
    FROM annual_candidates
    WHERE ticker IS NOT NULL

    QUALIFY ROW_NUMBER() OVER (
        PARTITION BY company_cik, period_end
        ORDER BY
            filed_date DESC NULLS LAST,
            accession_number DESC,
            observation_id DESC
    ) = 1
)

SELECT
    ticker,
    company_name,
    company_cik,

    YEAR(period_end) AS period_end_year,

    period_start,
    period_end,

    reported_value AS net_income_usd,

    ROUND(
        reported_value / 1000000000,
        2
    ) AS net_income_usd_billions,

    metric AS source_metric,
    fiscal_year AS source_filing_fiscal_year,
    filed_date,
    accession_number

FROM deduplicated
