
"""
MarketSignal RAG: Semantic search over SEC filings.

Uses Snowflake Cortex embeddings and cosine similarity.
Read-only: does not modify stored data.
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from ai.rag.load_chunks_to_snowflake import connect


MODEL = "snowflake-arctic-embed-l-v2.0-8k"


def search_filings(question, ticker, top_k=3):
    if not question.strip():
        raise ValueError("Question cannot be empty")

    if not 1 <= top_k <= 20:
        raise ValueError("top_k must be between 1 and 20")

    sql = f"""
        WITH query_vector AS (
            SELECT AI_EMBED(%s, %s) AS EMBEDDING
        )
        SELECT
            c.TICKER,
            c.SECTION_ID,
            c.ACCESSION_NUMBER,
            c.CHUNK_INDEX,
            c.START_CHAR,
            c.END_CHAR,
            VECTOR_COSINE_SIMILARITY(
                e.EMBEDDING,
                q.EMBEDDING
            ) AS SIMILARITY_SCORE,
            c.CHUNK_TEXT,
            c.VALIDATION_STATUS
        FROM MARKETSIGNAL.GOLD.SEC_FILING_CHUNKS c
        JOIN MARKETSIGNAL.GOLD.SEC_CHUNK_EMBEDDINGS e
            ON c.CHUNK_ID = e.CHUNK_ID
        CROSS JOIN query_vector q
        WHERE c.TICKER = %s
          AND e.MODEL_NAME = %s
          AND e.TEXT_SHA256 = SHA2(c.CHUNK_TEXT, 256)
        ORDER BY SIMILARITY_SCORE DESC
        LIMIT {top_k}
    """

    connection = connect()

    try:
        cursor = connection.cursor()

        try:
            cursor.execute(
                sql,
                (MODEL, question, ticker.upper(), MODEL)
            )
            return cursor.fetchall()
        finally:
            cursor.close()
    finally:
        connection.close()


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument("--ticker", required=True)
    parser.add_argument("--question", required=True)
    parser.add_argument("--top-k", type=int, default=3)
    parser.add_argument("--max-chars", type=int, default=1500)

    args = parser.parse_args()

    if args.max_chars < 1:
        raise ValueError("max-chars must be positive")

    results = search_filings(
        args.question,
        args.ticker,
        args.top_k
    )

    print("\nMARKETSIGNAL SEMANTIC SEARCH")
    print("Company:", args.ticker.upper())
    print("Question:", args.question)
    print("Results:", len(results))

    for rank, row in enumerate(results, 1):
        (
            ticker,
            section_id,
            accession,
            chunk_index,
            start_char,
            end_char,
            similarity,
            text,
            status,
        ) = row

        print("\n" + "=" * 65)
        print(f"RESULT {rank}")
        print(f"Ticker: {ticker}")
        print(f"Section: {section_id}")
        print(f"Accession: {accession}")
        print(f"Chunk index: {chunk_index}")
        print(f"Source offsets: {start_char}-{end_char}")
        print(f"Similarity: {similarity:.4f}")
        print(f"Validation: {status}")
        print("-" * 65)

        print(text[:args.max_chars])

        if len(text) > args.max_chars:
            print("\n[Passage truncated]")


if __name__ == "__main__":
    main()
