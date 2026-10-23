
-- MarketSignal: SEC Filing Sections Silver Model

{{ config(materialized='table') }}

WITH source_data AS (

    SELECT
        raw_data,
        source_file,
        ingested_at
    FROM {{ source('raw_sec', 'sec_filing_sections') }}

),

flattened AS (

    SELECT
        r.raw_data:ticker::STRING AS ticker,
        r.raw_data:form::STRING AS filing_type,
        r.raw_data:accession_number::STRING AS accession_number,
        r.raw_data:validation_status::STRING AS validation_status,

        s.key::STRING AS section_id,
        s.value:title::STRING AS section_title,
        s.value:text::STRING AS section_text,
        s.value:word_count::INTEGER AS word_count,
        s.value:character_count::INTEGER AS character_count,

        r.source_file,
        r.ingested_at

    FROM source_data r,
    LATERAL FLATTEN(INPUT => r.raw_data:sections) s

)

SELECT
    SHA2(
        CONCAT_WS(
            '|',
            ticker,
            filing_type,
            accession_number,
            section_id
        ),
        256
    ) AS filing_section_id,

    ticker,
    filing_type,
    accession_number,
    section_id,
    section_title,
    section_text,
    word_count,
    character_count,
    validation_status,
    source_file,
    ingested_at

FROM flattened
