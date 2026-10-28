
{% macro refresh_company_facts() %}

    {% do log("Creating temporary Company Facts staging table...", info=True) %}

    {% do run_query("
        CREATE OR REPLACE TEMPORARY TABLE
        MARKETSIGNAL.RAW.COMPANY_FACTS_AIRFLOW_TMP (
            RAW_DATA VARIANT,
            SOURCE_FILE VARCHAR
        )
    ") %}

    {% do log("Loading five SEC documents from S3...", info=True) %}

    {% do run_query("
        COPY INTO MARKETSIGNAL.RAW.COMPANY_FACTS_AIRFLOW_TMP
            (RAW_DATA, SOURCE_FILE)
        FROM (
            SELECT
                t.$1,
                METADATA$FILENAME
            FROM @MARKETSIGNAL.RAW.SEC_STAGE/company_facts/ t
        )
        FILES = (
            'AAPL/company_facts.json',
            'MSFT/company_facts.json',
            'NVDA/company_facts.json',
            'AMZN/company_facts.json',
            'GOOGL/company_facts.json'
        )
        FILE_FORMAT = (TYPE = JSON)
        ON_ERROR = ABORT_STATEMENT
    ") %}

    {% set validation %}
        SELECT
            COUNT(*) AS TOTAL_DOCUMENTS,
            COUNT(DISTINCT RAW_DATA:cik::STRING) AS COMPANIES,
            COUNT_IF(RAW_DATA:cik IS NULL) AS MISSING_CIK
        FROM MARKETSIGNAL.RAW.COMPANY_FACTS_AIRFLOW_TMP
    {% endset %}

    {% set result = run_query(validation) %}

    {% if execute %}
        {% set total = result.rows[0][0] | int %}
        {% set companies = result.rows[0][1] | int %}
        {% set missing = result.rows[0][2] | int %}

        {% if total != 5 or companies != 5 or missing != 0 %}
            {{ exceptions.raise_compiler_error(
                "Company Facts staging validation failed"
            ) }}
        {% endif %}
    {% endif %}

    {% do log("Staging validation passed. Merging into RAW...", info=True) %}

    {% do run_query("
        MERGE INTO MARKETSIGNAL.RAW.EDGAR_COMPANY_FACTS AS target
        USING (
            SELECT
                RAW_DATA,
                SOURCE_FILE,
                RAW_DATA:cik::STRING AS CIK
            FROM MARKETSIGNAL.RAW.COMPANY_FACTS_AIRFLOW_TMP
        ) AS source
        ON target.RAW_DATA:cik::STRING = source.CIK

        WHEN MATCHED THEN UPDATE SET
            RAW_DATA = source.RAW_DATA,
            SOURCE_FILE = source.SOURCE_FILE,
            INGESTED_AT = CURRENT_TIMESTAMP()

        WHEN NOT MATCHED THEN
            INSERT (RAW_DATA, SOURCE_FILE, INGESTED_AT)
            VALUES (
                source.RAW_DATA,
                source.SOURCE_FILE,
                CURRENT_TIMESTAMP()
            )
    ") %}

    {% do log("Company Facts MERGE completed.", info=True) %}

{% endmacro %}
