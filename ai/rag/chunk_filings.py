
"""
MarketSignal RAG: SEC filing text chunking.

Splits filing sections into overlapping passages
while preserving original text offsets.
"""

import hashlib
import re


def chunk_filing(
    text,
    ticker,
    accession_number,
    section_id,
    validation_status="needs_review",
    chunk_words=350,
    overlap_words=50,
):
    if not 0 <= overlap_words < chunk_words:
        raise ValueError("Invalid chunk overlap")

    words = list(re.finditer(r"\S+", text))
    chunks = []

    if not words:
        return chunks

    step = chunk_words - overlap_words

    for start_idx in range(0, len(words), step):
        end_idx = min(start_idx + chunk_words, len(words))

        start_char = words[start_idx].start()
        end_char = words[end_idx - 1].end()

        chunk_text = text[start_char:end_char]

        chunk_key = (
            f"{ticker}|{accession_number}|{section_id}"
            f"|{start_char}|{end_char}"
        )

        chunk_id = hashlib.sha256(
            chunk_key.encode("utf-8")
        ).hexdigest()

        chunks.append({
            "chunk_id": chunk_id,
            "ticker": ticker,
            "accession_number": accession_number,
            "section_id": section_id,
            "validation_status": validation_status,
            "chunk_index": len(chunks),
            "start_char": start_char,
            "end_char": end_char,
            "word_count": end_idx - start_idx,
            "chunk_text": chunk_text,
        })

        if end_idx == len(words):
            break

    return chunks


if __name__ == "__main__":
    sample = " ".join(
        f"word{i}" for i in range(1000)
    )

    chunks = chunk_filing(
        text=sample,
        ticker="MSFT",
        accession_number="test-accession",
        section_id="item_7",
    )

    print("Chunks created:", len(chunks))
    print("First chunk words:", chunks[0]["word_count"])
    print("First chunk offset:", chunks[0]["start_char"])
    print("Last chunk offset:", chunks[-1]["end_char"])

    assert all(
        sample[c["start_char"]:c["end_char"]]
        == c["chunk_text"]
        for c in chunks
    )

    print("Chunk offset validation PASSED")
