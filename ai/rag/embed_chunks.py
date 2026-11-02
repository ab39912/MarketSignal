
"""
MarketSignal: Generate and store SEC filing embeddings.

Processes up to 3 chunks by default.
Skips embeddings whose model and text have not changed.
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from ai.rag.load_chunks_to_snowflake import connect


MODEL = "snowflake-arctic-embed-l-v2.0-8k"

SOURCE = "MARKETSIGNAL.GOLD.SEC_FILING_CHUNKS"
TARGET = "MARKETSIGNAL.GOLD.SEC_CHUNK_EMBEDDINGS"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=3)
    args = parser.parse_args()

    if not 1 <= args.limit <= 308:
        raise ValueError("Limit must be between 1 and 308")

    connection = connect()

    try:
        cursor = connection.cursor()

        try:
            # Find chunks with missing or outdated embeddings.
            cursor.execute(f"""
                SELECT
                    c.CHUNK_ID,
                    c.CHUNK_TEXT,
                    SHA2(c.CHUNK_TEXT, 256) AS TEXT_HASH
                FROM {SOURCE} c
                LEFT JOIN {TARGET} e
                    ON c.CHUNK_ID = e.CHUNK_ID
                   AND e.MODEL_NAME = %s
                WHERE e.CHUNK_ID IS NULL
                   OR e.TEXT_SHA256 <> SHA2(c.CHUNK_TEXT, 256)
                ORDER BY c.TICKER, c.SECTION_ID, c.CHUNK_INDEX
                LIMIT {args.limit}
            """, (MODEL,))

            pending = cursor.fetchall()

            print("Embedding model:", MODEL)
            print("Chunks selected:", len(pending))

            for index, (chunk_id, text, text_hash) in enumerate(
                pending, start=1
            ):
                cursor.execute(f"""
                    MERGE INTO {TARGET} target
                    USING (
                        SELECT
                            %s AS CHUNK_ID,
                            %s AS MODEL_NAME,
                            %s AS TEXT_SHA256,
                            AI_EMBED(
                                '{MODEL}',
                                %s
                            ) AS EMBEDDING
                    ) source
                    ON target.CHUNK_ID = source.CHUNK_ID
                       AND target.MODEL_NAME = source.MODEL_NAME

                    WHEN MATCHED THEN UPDATE SET
                        TEXT_SHA256 = source.TEXT_SHA256,
                        EMBEDDING = source.EMBEDDING,
                        EMBEDDED_AT = CURRENT_TIMESTAMP()

                    WHEN NOT MATCHED THEN INSERT (
                        CHUNK_ID,
                        MODEL_NAME,
                        TEXT_SHA256,
                        EMBEDDING
                    )
                    VALUES (
                        source.CHUNK_ID,
                        source.MODEL_NAME,
                        source.TEXT_SHA256,
                        source.EMBEDDING
                    )
                """, (chunk_id, MODEL, text_hash, text))

                print(f"Embedded {index}/{len(pending)}")

            cursor.execute(f"""
                SELECT COUNT(*)
                FROM {TARGET} e
                JOIN {SOURCE} c
                    ON e.CHUNK_ID = c.CHUNK_ID
                WHERE e.MODEL_NAME = %s
                  AND e.TEXT_SHA256 = SHA2(c.CHUNK_TEXT, 256)
                  AND e.EMBEDDING IS NOT NULL
            """, (MODEL,))

            valid_count = cursor.fetchone()[0]

            print("Valid stored embeddings:", valid_count)
            print("Embedding run completed.")

        finally:
            cursor.close()

    finally:
        connection.close()


if __name__ == "__main__":
    main()
