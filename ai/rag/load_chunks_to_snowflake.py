
"""
MarketSignal RAG: Load filing chunks into Snowflake.

Default: dry run (read-only).
Use --apply to insert/update chunks.
"""

import argparse
import os
import sys
from pathlib import Path
from dotenv import dotenv_values
import snowflake.connector

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from ai.rag.chunk_filings import chunk_filing


SOURCE = "MARKETSIGNAL.GOLD.FACT_FILING_SECTIONS"
TARGET = "MARKETSIGNAL.GOLD.SEC_FILING_CHUNKS"
STAGING = "SEC_FILING_CHUNKS_LOAD_TMP"



def connect():
    """
    Snowflake connection for both local Windows
    development and Airflow Docker.
    """

    home = Path.home()

    env_file = home / ".marketsignal" / "airflow.env"

    config = (
        dotenv_values(env_file, interpolate=False)
        if env_file.is_file()
        else {}
    )

    account = (
        os.environ.get("SNOWFLAKE_ACCOUNT")
        or config.get("SNOWFLAKE_ACCOUNT")
    )

    passphrase = (
        os.environ.get("DBT_PRIVATE_KEY_PASSPHRASE")
        or config.get("DBT_PRIVATE_KEY_PASSPHRASE")
    )

    key_file = (
        home / ".dbt" / "keys" / "marketsignal_dbt.p8"
    )

    if not account or not passphrase:
        raise RuntimeError(
            "Missing Snowflake connection credentials."
        )

    if not key_file.is_file():
        raise FileNotFoundError(
            "Snowflake private key was not found."
        )

    return snowflake.connector.connect(
        account=account,
        user="MARKETSIGNAL_DBT_SVC",
        role="MARKETSIGNAL_DBT_ROLE",
        warehouse="MARKETSIGNAL_WH",
        database="MARKETSIGNAL",
        schema="GOLD",
        authenticator="SNOWFLAKE_JWT",
        private_key_file=str(key_file),
        private_key_file_pwd=passphrase,
        login_timeout=30,
    )



def generate_chunks(cursor):
    cursor.execute(f"""
        SELECT
            TICKER,
            ACCESSION_NUMBER,
            SECTION_ID,
            VALIDATION_STATUS,
            SECTION_TEXT
        FROM {SOURCE}
        ORDER BY TICKER, SECTION_ID
    """)

    records = cursor.fetchall()

    if len(records) != 10:
        raise ValueError(
            f"Expected 10 sections, found {len(records)}"
        )

    all_chunks = []

    for ticker, accession, section_id, status, text in records:
        if not text:
            raise ValueError(
                f"Empty text: {ticker}/{section_id}"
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
            assert (
                text[chunk["start_char"]:chunk["end_char"]]
                == chunk["chunk_text"]
            )

        all_chunks.extend(chunks)
        print(f"{ticker} | {section_id}: {len(chunks)} chunks")

    ids = [chunk["chunk_id"] for chunk in all_chunks]

    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate chunk IDs")

    return all_chunks


def load_chunks(cursor, chunks):
    cursor.execute(f"""
        CREATE TEMPORARY TABLE {STAGING} LIKE {TARGET}
    """)

    insert_sql = f"""
        INSERT INTO {STAGING} (
            CHUNK_ID, TICKER, ACCESSION_NUMBER,
            SECTION_ID, VALIDATION_STATUS,
            CHUNK_INDEX, START_CHAR, END_CHAR,
            WORD_COUNT, CHUNK_TEXT
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
    """

    values = [
        (
            c["chunk_id"],
            c["ticker"],
            c["accession_number"],
            c["section_id"],
            c["validation_status"],
            c["chunk_index"],
            c["start_char"],
            c["end_char"],
            c["word_count"],
            c["chunk_text"],
        )
        for c in chunks
    ]

    cursor.executemany(insert_sql, values)

    cursor.execute("BEGIN TRANSACTION")

    try:
        cursor.execute(f"""
            MERGE INTO {TARGET} AS target
            USING {STAGING} AS source
            ON target.CHUNK_ID = source.CHUNK_ID

            WHEN MATCHED THEN UPDATE SET
                TICKER = source.TICKER,
                ACCESSION_NUMBER = source.ACCESSION_NUMBER,
                SECTION_ID = source.SECTION_ID,
                VALIDATION_STATUS = source.VALIDATION_STATUS,
                CHUNK_INDEX = source.CHUNK_INDEX,
                START_CHAR = source.START_CHAR,
                END_CHAR = source.END_CHAR,
                WORD_COUNT = source.WORD_COUNT,
                CHUNK_TEXT = source.CHUNK_TEXT,
                UPDATED_AT = CURRENT_TIMESTAMP()

            WHEN NOT MATCHED THEN INSERT (
                CHUNK_ID, TICKER, ACCESSION_NUMBER,
                SECTION_ID, VALIDATION_STATUS,
                CHUNK_INDEX, START_CHAR, END_CHAR,
                WORD_COUNT, CHUNK_TEXT
            )
            VALUES (
                source.CHUNK_ID, source.TICKER,
                source.ACCESSION_NUMBER, source.SECTION_ID,
                source.VALIDATION_STATUS, source.CHUNK_INDEX,
                source.START_CHAR, source.END_CHAR,
                source.WORD_COUNT, source.CHUNK_TEXT
            )
        """)

        # Remove obsolete chunks only for the filing
        # sections included in this batch.
        cursor.execute(f"""
            DELETE FROM {TARGET}
            USING (
                SELECT DISTINCT
                    TICKER, ACCESSION_NUMBER, SECTION_ID
                FROM {STAGING}
            ) AS scope
            WHERE {TARGET}.TICKER = scope.TICKER
              AND {TARGET}.ACCESSION_NUMBER =
                  scope.ACCESSION_NUMBER
              AND {TARGET}.SECTION_ID = scope.SECTION_ID
              AND {TARGET}.CHUNK_ID NOT IN (
                  SELECT CHUNK_ID FROM {STAGING}
              )
        """)

        cursor.execute(f"""
            SELECT COUNT(*), COUNT(DISTINCT CHUNK_ID)
            FROM {TARGET}
            WHERE CHUNK_ID IN (
                SELECT CHUNK_ID FROM {STAGING}
            )
        """)

        count, unique_count = cursor.fetchone()

        if count != len(chunks) or unique_count != len(chunks):
            raise ValueError("Stored chunk validation failed")

        cursor.execute("COMMIT")
        print(f"Stored and verified {count} chunks.")

    except Exception:
        cursor.execute("ROLLBACK")
        raise


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Write chunks to Snowflake",
    )
    args = parser.parse_args()

    connection = connect()

    try:
        cursor = connection.cursor()

        try:
            chunks = generate_chunks(cursor)

            print(f"\nChunks generated: {len(chunks)}")
            print("Unique chunk IDs: PASSED")
            print("Source offsets: PASSED")

            if args.apply:
                load_chunks(cursor, chunks)
            else:
                print("DRY RUN PASSED: No data written.")

        finally:
            cursor.close()

    finally:
        connection.close()


if __name__ == "__main__":
    main()
