
"""
MarketSignal RAG: Read SEC filings from Snowflake
and generate validated text chunks.

Read-only: does not modify Snowflake or S3.
"""

import os
import sys
from pathlib import Path

import snowflake.connector

sys.path.insert(
    0,
    str(Path(__file__).resolve().parents[2])
)

from ai.rag.chunk_filings import chunk_filing


def main():
    connection = snowflake.connector.connect(
        account=os.environ["SNOWFLAKE_ACCOUNT"],
        user="MARKETSIGNAL_DBT_SVC",
        role="MARKETSIGNAL_DBT_ROLE",
        warehouse="MARKETSIGNAL_WH",
        database="MARKETSIGNAL",
        schema="GOLD",
        authenticator="SNOWFLAKE_JWT",
        private_key_file=(
            "/home/airflow/.dbt/keys/marketsignal_dbt.p8"
        ),
        private_key_file_pwd=os.environ[
            "DBT_PRIVATE_KEY_PASSPHRASE"
        ],
        login_timeout=30,
    )

    try:
        cursor = connection.cursor()

        try:
            cursor.execute("""
                SELECT
                    TICKER,
                    ACCESSION_NUMBER,
                    SECTION_ID,
                    VALIDATION_STATUS,
                    SECTION_TEXT
                FROM MARKETSIGNAL.GOLD.FACT_FILING_SECTIONS
                ORDER BY TICKER, SECTION_ID
            """)

            records = cursor.fetchall()

        finally:
            cursor.close()

    finally:
        connection.close()

    print("Snowflake sections retrieved:", len(records))

    if len(records) != 10:
        raise ValueError(
            f"Expected 10 filing sections, found {len(records)}"
        )

    all_chunks = []

    for ticker, accession, section_id, status, text in records:

        if not text:
            raise ValueError(
                f"Empty filing section: {ticker}/{section_id}"
            )

        chunks = chunk_filing(
            text=text,
            ticker=ticker,
            accession_number=accession,
            section_id=section_id,
            validation_status=status or "needs_review",
            chunk_words=350,
            overlap_words=50,
        )

        for chunk in chunks:
            extracted = text[
                chunk["start_char"]:chunk["end_char"]
            ]

            assert extracted == chunk["chunk_text"]

        all_chunks.extend(chunks)

        print(
            f"{ticker} | {section_id} | "
            f"{len(chunks)} chunks | "
            f"status={status}"
        )

    chunk_ids = [c["chunk_id"] for c in all_chunks]

    if len(chunk_ids) != len(set(chunk_ids)):
        raise ValueError("Duplicate chunk IDs detected")

    print()
    print("Total chunks generated:", len(all_chunks))
    print("Unique chunk IDs:", len(set(chunk_ids)))
    print("Source offset checks: PASSED")
    print("Chunk generation: SUCCESS")


if __name__ == "__main__":
    main()
