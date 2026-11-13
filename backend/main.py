
"""
MarketSignal FastAPI Backend

Provides financial analytics and SEC AI research
endpoints for the Next.js frontend.
"""

import logging
from contextlib import closing

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from backend.research import router as research_router
from backend.snowflake_db import get_connection
from backend.financial_ai import router as financial_ai_router
from backend.agent import router as agent_router
from backend.agent_v2 import router as agent_v2_router
from backend.agent_v3 import router as agent_v3_router

logger = logging.getLogger(__name__)

app = FastAPI(
    title="MarketSignal API",
    description="Financial analytics and SEC AI research",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ],
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)
app.include_router(research_router)
app.include_router(financial_ai_router)
app.include_router(agent_router)
app.include_router(agent_v2_router)
app.include_router(agent_v3_router)


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "service": "MarketSignal API",
        "version": "0.1.0",
    }


@app.get("/api/financial/annual")
def get_annual_financials():
    """
    Retrieve the latest three annual financial periods
    for each company from the Snowflake GOLD views.

    Financial values are returned in USD billions.
    """

    query = """
        WITH financials AS (
            SELECT
                r.TICKER,
                r.COMPANY_NAME,
                r.PERIOD_START,
                r.PERIOD_END,
                YEAR(r.PERIOD_END) AS PERIOD_END_YEAR,

                r.REVENUE_USD_BILLIONS AS REVENUE,
                n.NET_INCOME_USD_BILLIONS AS NET_INCOME,

                ROUND(
                    100.0 * n.NET_INCOME_USD
                    / NULLIF(r.REVENUE_USD, 0),
                    2
                ) AS NET_PROFIT_MARGIN,

                r.ACCESSION_NUMBER AS REVENUE_ACCESSION,
                n.ACCESSION_NUMBER AS NET_INCOME_ACCESSION,

                ROW_NUMBER() OVER (
                    PARTITION BY r.TICKER
                    ORDER BY r.PERIOD_END DESC
                ) AS PERIOD_RANK

            FROM MARKETSIGNAL.GOLD.ANNUAL_REVENUE r

            INNER JOIN MARKETSIGNAL.GOLD.ANNUAL_NET_INCOME n
                ON r.TICKER = n.TICKER
                AND r.PERIOD_START = n.PERIOD_START
                AND r.PERIOD_END = n.PERIOD_END

            WHERE r.TICKER IN (
                'AAPL', 'MSFT', 'AMZN', 'GOOGL', 'NVDA'
            )
        )

        SELECT
            TICKER,
            COMPANY_NAME,
            PERIOD_END_YEAR,
            PERIOD_END,
            REVENUE,
            NET_INCOME,
            NET_PROFIT_MARGIN,
            REVENUE_ACCESSION,
            NET_INCOME_ACCESSION

        FROM financials

        WHERE PERIOD_RANK <= 3

        ORDER BY TICKER, PERIOD_END ASC
    """

    try:
        with closing(get_connection()) as conn:
            with closing(conn.cursor()) as cursor:
                cursor.execute(query)
                rows = cursor.fetchall()

        records = []

        for row in rows:
            records.append({
                "ticker": row[0],
                "companyName": row[1],
                "year": int(row[2]),
                "periodEnd": row[3].isoformat(),
                "revenue": float(row[4]),
                "netIncome": float(row[5]),
                "margin": (
                    float(row[6])
                    if row[6] is not None
                    else None
                ),
                "revenueAccession": row[7],
                "netIncomeAccession": row[8],
            })

        return {
            "status": "success",
            "source": "Snowflake",
            "currency": "USD",
            "unit": "billions",
            "recordCount": len(records),
            "records": records,
        }

    except Exception as exc:
        logger.exception("Failed to retrieve annual financials")

        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve financial data.",
        ) from exc
