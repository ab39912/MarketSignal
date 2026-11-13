
"""
MarketSignal SEC Research API.

Reuses the existing Snowflake semantic search and
RAG answer generation pipeline.
"""

import logging
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from ai.rag.semantic_search import search_filings
from ai.rag.rag_answer import build_prompt, generate_answer


logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/research",
    tags=["SEC AI Research"],
)


# ----------------------------------------------------
# Request model
# ----------------------------------------------------

class ResearchRequest(BaseModel):
    question: str = Field(
        min_length=3,
        max_length=1000,
    )

    ticker: Literal[
        "AAPL",
        "MSFT",
        "AMZN",
        "GOOGL",
        "NVDA",
    ]

    top_k: int = Field(
        default=3,
        ge=1,
        le=5,
    )


# ----------------------------------------------------
# SEC Research endpoint
# ----------------------------------------------------

@router.post("/ask")
def ask_research_question(request: ResearchRequest):

    question = request.question.strip()

    if len(question) < 3:
        raise HTTPException(
            status_code=422,
            detail="Please enter a valid research question.",
        )

    try:

        # Step 1: Retrieve relevant filing passages.

        results = search_filings(
            question=question,
            ticker=request.ticker,
            top_k=request.top_k,
        )

        if not results:
            return {
                "status": "success",
                "ticker": request.ticker,
                "question": question,
                "answer": (
                    "I could not find relevant SEC filing "
                    "passages for your question."
                ),
                "sourceCount": 0,
                "sources": [],
                "requiresReview": False,
            }

        # Step 2: Build a source-grounded RAG prompt.

        prompt = build_prompt(
            question,
            results,
        )

        # Step 3: Generate the answer using Cortex.

        answer = generate_answer(prompt)

        # Step 4: Prepare source metadata for Next.js.

        sources = []

        for index, row in enumerate(results, start=1):

            (
                ticker,
                section_id,
                accession,
                chunk_index,
                start_char,
                end_char,
                similarity,
                chunk_text,
                validation_status,
            ) = row

            section_titles = {
                "item_1a": "Risk Factors",
                "item_7": (
                    "Management's Discussion and Analysis"
                ),
            }

            sources.append({
                "citationId": index,
                "ticker": ticker,
                "filingType": "10-K",
                "accessionNumber": accession,
                "sectionId": section_id,
                "sectionTitle": section_titles.get(
                    section_id,
                    section_id,
                ),
                "chunkIndex": int(chunk_index),
                "startChar": int(start_char),
                "endChar": int(end_char),
                "similarity": round(
                    float(similarity),
                    4,
                ),
                "excerpt": chunk_text,
                "validationStatus": validation_status,
            })

        requires_review = any(
            source["validationStatus"] == "needs_review"
            for source in sources
        )

        # Step 5: Return answer and retrieved evidence.

        return {
            "status": "success",
            "ticker": request.ticker,
            "question": question,
            "answer": answer,
            "sourceCount": len(sources),
            "sources": sources,
            "requiresReview": requires_review,
        }

    except Exception as exc:

        logger.exception(
            "SEC research request failed for %s",
            request.ticker,
        )

        raise HTTPException(
            status_code=500,
            detail=(
                "Unable to generate a research answer. "
                "Please try again."
            ),
        ) from exc
