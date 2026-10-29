
{% macro verify_marketsignal_pipeline() %}

    {% if execute %}

        {% do log("Validating MarketSignal pipeline...", info=True) %}

        {% set validation_sql %}
            SELECT
                (
                    SELECT COUNT(*)
                    FROM MARKETSIGNAL.RAW.EDGAR_COMPANY_FACTS
                ) AS RAW_DOCUMENTS,

                (
                    SELECT COUNT(DISTINCT RAW_DATA:cik::STRING)
                    FROM MARKETSIGNAL.RAW.EDGAR_COMPANY_FACTS
                ) AS UNIQUE_COMPANIES,

                (
                    SELECT COUNT_IF(RAW_DATA:cik IS NULL)
                    FROM MARKETSIGNAL.RAW.EDGAR_COMPANY_FACTS
                ) AS MISSING_CIK,

                (
                    SELECT COUNT(*)
                    FROM MARKETSIGNAL.SILVER.STG_COMPANY_FACTS
                ) AS SILVER_ROWS,

                (
                    SELECT COUNT(*)
                    FROM MARKETSIGNAL.GOLD.FACT_COMPANY_FUNDAMENTALS
                ) AS GOLD_ROWS
        {% endset %}

        {% set results = run_query(validation_sql) %}

        {% if results is none or results.rows | length != 1 %}
            {{ exceptions.raise_compiler_error(
                "Pipeline validation returned no results"
            ) }}
        {% endif %}

        {% set row = results.rows[0] %}

        {% set raw_count = row[0] | int %}
        {% set unique_count = row[1] | int %}
        {% set missing_cik = row[2] | int %}
        {% set silver_count = row[3] | int %}
        {% set gold_count = row[4] | int %}

        {% do log("RAW documents: " ~ raw_count, info=True) %}
        {% do log("Unique companies: " ~ unique_count, info=True) %}
        {% do log("Missing CIK: " ~ missing_cik, info=True) %}
        {% do log("SILVER rows: " ~ silver_count, info=True) %}
        {% do log("GOLD rows: " ~ gold_count, info=True) %}

        {% if raw_count != 5
              or unique_count != 5
              or missing_cik != 0 %}

            {{ exceptions.raise_compiler_error(
                "RAW validation failed"
            ) }}

        {% endif %}

        {% if silver_count == 0 or gold_count == 0 %}

            {{ exceptions.raise_compiler_error(
                "SILVER or GOLD table is empty"
            ) }}

        {% endif %}

        {% do log("All MarketSignal validations PASSED!", info=True) %}

    {% endif %}

{% endmacro %}
