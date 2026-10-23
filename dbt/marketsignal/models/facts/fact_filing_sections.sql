
-- =====================================================
-- MarketSignal: Gold SEC Filing Sections
-- One row per ticker, accession number, and section.
-- =====================================================

{{ config(
    materialized='table',
    schema='GOLD'
) }}

WITH ranked_sections AS (

    SELECT
        filing_section_id,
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
        ingested_at,

        ROW_NUMBER() OVER (
            PARTITION BY
                ticker,
                accession_number,
                section_id
            ORDER BY
                ingested_at DESC NULLS LAST,
                source_file DESC
        ) AS section_rank

    FROM {{ ref('stg_filing_sections') }}

    WHERE section_text IS NOT NULL

)

SELECT
    filing_section_id,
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

FROM ranked_sections

WHERE section_rank = 1
