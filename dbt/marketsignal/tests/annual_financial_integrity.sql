
-- ============================================================
-- MarketSignal: Annual Financial Data Integrity Test
-- ============================================================
-- dbt singular tests pass when this query returns 0 rows.
--
-- Validates:
-- 1. No missing financial values or source metadata.
-- 2. No duplicate company/reporting periods.
-- 3. Annual reporting durations are valid.
-- ============================================================

WITH annual_financials AS (

    SELECT
        'revenue' AS metric_type,
        ticker,
        period_start,
        period_end,
        revenue_usd AS amount_usd,
        accession_number

    FROM {{ ref('annual_revenue') }}

    UNION ALL

    SELECT
        'net_income' AS metric_type,
        ticker,
        period_start,
        period_end,
        net_income_usd AS amount_usd,
        accession_number

    FROM {{ ref('annual_net_income') }}
),

missing_values AS (

    SELECT
        'MISSING_VALUE' AS issue,
        metric_type,
        ticker,
        period_end,
        COUNT(*) AS affected_rows

    FROM annual_financials

    WHERE ticker IS NULL
       OR period_start IS NULL
       OR period_end IS NULL
       OR amount_usd IS NULL
       OR accession_number IS NULL

    GROUP BY metric_type, ticker, period_end
),

duplicate_periods AS (

    SELECT
        'DUPLICATE_PERIOD' AS issue,
        metric_type,
        ticker,
        period_end,
        COUNT(*) AS affected_rows

    FROM annual_financials

    GROUP BY metric_type, ticker, period_end
    HAVING COUNT(*) > 1
),

invalid_durations AS (

    SELECT
        'INVALID_ANNUAL_DURATION' AS issue,
        metric_type,
        ticker,
        period_end,
        COUNT(*) AS affected_rows

    FROM annual_financials

    WHERE DATEDIFF(
        'day',
        period_start,
        period_end
    ) NOT BETWEEN 330 AND 380

    GROUP BY metric_type, ticker, period_end
)

SELECT * FROM missing_values

UNION ALL

SELECT * FROM duplicate_periods

UNION ALL

SELECT * FROM invalid_durations
