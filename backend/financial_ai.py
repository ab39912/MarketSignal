
"""
MarketSignal Financial AI API.

Converts natural-language financial questions
into validated query plans and executes approved
Snowflake SQL templates.
"""

import logging
from contextlib import closing

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from backend.snowflake_db import get_connection

from ai.text_to_sql.financial_assistant import (
    UnsupportedQuestion,
    generate_plan,
    build_sql,
)


logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/financial",
    tags=["Financial AI"],
)


# ----------------------------------------------------
# Request model
# ----------------------------------------------------

class FinancialQuestion(BaseModel):

    question: str = Field(
        min_length=3,
        max_length=1000,
    )


# ----------------------------------------------------
# Financial AI endpoint
# ----------------------------------------------------

@router.post("/ask")
def ask_financial_question(request: FinancialQuestion):

    question = request.question.strip()

    if len(question) < 3:
        raise HTTPException(
            status_code=422,
            detail="Please enter a valid financial question.",
        )

    try:

        with closing(get_connection()) as conn:

            with closing(conn.cursor()) as cursor:

                # Step 1:
                # Use Cortex to generate a structured
                # financial query plan.

                plan = generate_plan(
                    cursor,
                    question,
                )

                # Step 2:
                # Convert the validated plan into an
                # approved SQL template.

                sql, params = build_sql(plan)

                # Step 3:
                # Execute the financial query.

                cursor.execute(sql, params)

                rows = cursor.fetchall()

        # Step 4:
        # Convert Snowflake results into JSON records.

        records = []

        for row in rows:

            (
                ticker,
                period_end,
                metric_value,
                growth_pct,
                source_accession,
                secondary_accession,
            ) = row

            records.append({
                "ticker": ticker,

                "periodEnd": (
                    period_end.isoformat()
                    if period_end is not None
                    else None
                ),

                "metricValue": (
                    float(metric_value)
                    if metric_value is not None
                    else None
                ),

                "growthPct": (
                    float(growth_pct)
                    if growth_pct is not None
                    else None
                ),

                "sourceAccession": source_accession,

                "secondaryAccession": secondary_accession,
            })

        # Step 5:
        # Return metric information and financial data.

        metric = plan["metric"]

        metric_labels = {
            "revenue": "Annual Revenue",
            "net_income": "Annual Net Income",
            "net_profit_margin": "Net Profit Margin",
        }

        unit = (
            "percent"
            if metric == "net_profit_margin"
            else "USD billions"
        )

        return {
            "status": "success",

            "question": question,

            "source": "Snowflake",

            "queryPlan": {
                "tickers": plan["tickers"],
                "metric": metric,
                "periods": plan["periods"],
                "includeGrowth": plan["include_growth"],
            },

            "metricLabel": metric_labels.get(
                metric,
                metric,
            ),

            "unit": unit,

            "recordCount": len(records),

            "records": records,
        }

    except UnsupportedQuestion as exc:

        return {
            "status": "unsupported",

            "question": question,

            "message": str(exc),

            "recordCount": 0,

            "records": [],
        }

    except Exception as exc:

        logger.exception(
            "Financial AI request failed"
        )

        raise HTTPException(
            status_code=500,

            detail=(
                "Unable to process the financial "
                "question. Please try again."
            ),

        ) from exc
