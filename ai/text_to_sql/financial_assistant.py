
"""
MarketSignal: Financial Text-to-SQL Assistant

Uses Snowflake Cortex structured output to interpret questions.
Executes only predefined, parameterized SELECT queries.

Supported:
- Annual revenue
- Annual net income
- Annual net profit margin
- Year-over-year revenue and net income growth
- Latest 1-5 annual periods
- AAPL, AMZN, GOOGL, MSFT, NVDA
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from ai.rag.load_chunks_to_snowflake import connect


MODEL = "llama3.3-70b"

REVENUE_VIEW = "MARKETSIGNAL.GOLD.ANNUAL_REVENUE"
NET_INCOME_VIEW = "MARKETSIGNAL.GOLD.ANNUAL_NET_INCOME"

ALLOWED_TICKERS = {
    "AAPL", "AMZN", "GOOGL", "MSFT", "NVDA"
}

ALLOWED_METRICS = {
    "revenue",
    "net_income",
    "net_profit_margin",
}


class UnsupportedQuestion(Exception):
    """Raised for questions outside supported capabilities."""


def build_prompt(question):
    return f"""
You are MarketSignal's financial query planner.

Interpret the user's question and return a structured plan.
Do not generate SQL.

AVAILABLE COMPANIES:
Apple = AAPL
Amazon = AMZN
Alphabet / Google = GOOGL
Microsoft = MSFT
NVIDIA = NVDA

AVAILABLE METRICS:
revenue:
    Annual company revenue.

net_income:
    Annual net income.

net_profit_margin:
    Annual net income divided by annual revenue,
    multiplied by 100.

SUPPORTED REQUESTS:
- Show or compare annual revenue.
- Show or compare annual net income.
- Show or compare annual net profit margin.
- Calculate year-over-year revenue growth.
- Calculate year-over-year net income growth.
- Retrieve the latest 1 through 5 annual periods.

RULES:
- Set supported to true only for supported requests.
- Use the exact metric identifiers listed above.
- Use only the five approved ticker symbols.
- If the user names specific companies, select only those.
- For an explicit comparison of all five companies,
  select all five ticker symbols.
- Do not guess which companies are intended.
- Default periods to 3 if no count is provided.
- "Last three years" means the latest 3 available
  annual reporting periods.
- Set include_growth to true when the user asks for
  annual or year-over-year growth.
- Growth of net profit margin is not supported.
- Do not support quarterly data, EPS, cash flow,
  stock prices, forecasts, or exact historical
  year filters.
- Company fiscal year-end dates can differ.
- Set reason to an empty string when supported.
- Explain unsupported requests in reason.

EXAMPLE:
supported: true
tickers: ["AAPL", "MSFT"]
metric: "net_income"
periods: 3
include_growth: false
reason: ""

USER QUESTION:
{question}
""".strip()


def parse_plan(raw_response):
    """Decode and validate Cortex structured output."""

    data = raw_response

    for _ in range(3):
        if isinstance(data, dict):
            break

        if not isinstance(data, str):
            raise ValueError(
                "Unexpected Cortex response type"
            )

        data = json.loads(data.strip())

    if not isinstance(data, dict):
        raise ValueError("Invalid AI query plan")

    if data.get("supported") is not True:
        raise UnsupportedQuestion(
            str(data.get("reason") or
                "This question is not supported yet.")
        )

    tickers = data.get("tickers")
    metric = data.get("metric")
    periods = data.get("periods")
    include_growth = data.get("include_growth")

    if not isinstance(tickers, list) or not tickers:
        raise ValueError("Invalid company selection")

    if not all(isinstance(t, str) for t in tickers):
        raise ValueError("Invalid ticker format")

    tickers = list(dict.fromkeys(
        t.strip().upper() for t in tickers
    ))

    if not set(tickers).issubset(ALLOWED_TICKERS):
        raise ValueError("Unapproved ticker selected")

    if metric not in ALLOWED_METRICS:
        raise ValueError("Unapproved financial metric")

    if (
        isinstance(periods, bool)
        or not isinstance(periods, int)
        or not 1 <= periods <= 5
    ):
        raise ValueError("Invalid reporting period count")

    if not isinstance(include_growth, bool):
        raise ValueError("Invalid growth selection")

    if metric == "net_profit_margin" and include_growth:
        raise UnsupportedQuestion(
            "Growth of net profit margin is not supported yet."
        )

    return {
        "tickers": tickers,
        "metric": metric,
        "periods": periods,
        "include_growth": include_growth,
    }


def generate_plan(cursor, question):
    """Generate a structured financial query plan."""

    cursor.execute(
        """
        SELECT TO_JSON(
            AI_COMPLETE(
                model => %s,
                prompt => %s,
                response_format => TYPE OBJECT(
                    supported BOOLEAN,
                    tickers ARRAY(STRING),
                    metric STRING,
                    periods NUMBER,
                    include_growth BOOLEAN,
                    reason STRING
                )
            )
        )
        """,
        (MODEL, build_prompt(question)),
    )

    result = cursor.fetchone()

    if not result or result[0] is None:
        raise RuntimeError("Cortex returned no query plan")

    return parse_plan(result[0])


def build_sql(plan):
    """
    Compile approved SQL templates.

    Only predefined view names and column names are used.
    User-selected tickers and limits are bound parameters.
    """

    metric = plan["metric"]
    tickers = plan["tickers"]
    periods = plan["periods"]

    placeholders = ", ".join("%s" for _ in tickers)
    parameters = tuple(tickers) + (periods,)

    if metric in ("revenue", "net_income"):

        if metric == "revenue":
            source_view = REVENUE_VIEW
            value_column = "REVENUE_USD"
        else:
            source_view = NET_INCOME_VIEW
            value_column = "NET_INCOME_USD"

        sql = f"""
            WITH metric_history AS (
                SELECT
                    TICKER,
                    PERIOD_END,
                    {value_column} AS VALUE_USD,
                    ACCESSION_NUMBER
                FROM {source_view}
                WHERE TICKER IN ({placeholders})
            ),

            growth_history AS (
                SELECT
                    *,
                    LAG(VALUE_USD) OVER (
                        PARTITION BY TICKER
                        ORDER BY PERIOD_END
                    ) AS PREVIOUS_VALUE_USD
                FROM metric_history
            )

            SELECT
                TICKER,
                PERIOD_END,

                ROUND(
                    VALUE_USD / 1000000000,
                    2
                ) AS METRIC_VALUE,

                CASE
                    WHEN PREVIOUS_VALUE_USD > 0
                    THEN ROUND(
                        100.0 * (
                            VALUE_USD - PREVIOUS_VALUE_USD
                        ) / PREVIOUS_VALUE_USD,
                        2
                    )
                    ELSE NULL
                END AS YOY_GROWTH_PCT,

                ACCESSION_NUMBER AS SOURCE_ACCESSION,

                CAST(NULL AS VARCHAR)
                    AS SECONDARY_ACCESSION

            FROM growth_history

            QUALIFY ROW_NUMBER() OVER (
                PARTITION BY TICKER
                ORDER BY PERIOD_END DESC
            ) <= %s

            ORDER BY TICKER, PERIOD_END DESC
            LIMIT 25
        """

    else:
        # Net profit margin:
        # Net income / revenue * 100.
        #
        # Match both reporting start and end dates to
        # avoid combining different accounting periods.

        sql = f"""
            WITH matched_financials AS (
                SELECT
                    r.TICKER,
                    r.PERIOD_END,
                    r.REVENUE_USD,
                    n.NET_INCOME_USD,

                    r.ACCESSION_NUMBER
                        AS SOURCE_ACCESSION,

                    n.ACCESSION_NUMBER
                        AS SECONDARY_ACCESSION

                FROM {REVENUE_VIEW} r

                JOIN {NET_INCOME_VIEW} n
                    ON r.TICKER = n.TICKER
                   AND r.PERIOD_START = n.PERIOD_START
                   AND r.PERIOD_END = n.PERIOD_END

                WHERE r.TICKER IN ({placeholders})
            )

            SELECT
                TICKER,
                PERIOD_END,

                ROUND(
                    100.0 * NET_INCOME_USD
                    / NULLIF(REVENUE_USD, 0),
                    2
                ) AS METRIC_VALUE,

                CAST(NULL AS NUMBER(12, 2))
                    AS YOY_GROWTH_PCT,

                SOURCE_ACCESSION,
                SECONDARY_ACCESSION

            FROM matched_financials

            QUALIFY ROW_NUMBER() OVER (
                PARTITION BY TICKER
                ORDER BY PERIOD_END DESC
            ) <= %s

            ORDER BY TICKER, PERIOD_END DESC
            LIMIT 25
        """

    return sql, parameters


def display_results(rows, plan):
    """Display financial results and filing references."""

    metric = plan["metric"]

    labels = {
        "revenue": "Annual revenue",
        "net_income": "Annual net income",
        "net_profit_margin": "Net profit margin",
    }

    print("\n" + "=" * 65)
    print(labels[metric].upper())
    print("=" * 65)

    if not rows:
        print("No matching financial observations found.")
        return

    for row in rows:
        (
            ticker,
            period_end,
            metric_value,
            growth_pct,
            source_accession,
            secondary_accession,
        ) = row

        print(f"\n{ticker} | Period ending: {period_end}")

        if metric == "net_profit_margin":
            print(f"Net profit margin: {metric_value}%")
        else:
            print(f"{labels[metric]}: ${metric_value} billion")

        if plan["include_growth"]:
            if growth_pct is None:
                print("Year-over-year growth: N/A")
            else:
                print(f"Year-over-year growth: {growth_pct}%")

        print(f"SEC accession: {source_accession}")

        if secondary_accession:
            print(
                "Net income SEC accession:",
                secondary_accession
            )

    print("\n" + "=" * 65)
    print("VALIDATION")
    print("=" * 65)
    print("Rows returned:", len(rows))
    print("Approved SQL template: YES")
    print("Query execution: SUCCESS")
    print(
        "Note: Companies may have different "
        "fiscal year-end dates."
    )


def main():
    parser = argparse.ArgumentParser(
        description="MarketSignal Financial Assistant"
    )

    parser.add_argument(
        "--question",
        required=True,
        help="Natural-language financial question",
    )

    args = parser.parse_args()

    if not args.question.strip():
        parser.error("Question cannot be empty")

    connection = connect()

    try:
        cursor = connection.cursor()

        try:
            print("\nMARKETSIGNAL FINANCIAL ASSISTANT")
            print("Question:", args.question)
            print("\nGenerating financial query plan...")

            try:
                plan = generate_plan(cursor, args.question)

            except UnsupportedQuestion as exc:
                print("\nUNSUPPORTED QUESTION")
                print(exc)
                print("No financial SQL executed.")
                return

            print("\nAI QUERY PLAN")
            print(json.dumps(plan, indent=2))

            sql, parameters = build_sql(plan)

            print("\nAPPROVED SQL")
            print(sql.strip())

            print("\nSQL PARAMETERS")
            print(parameters)

            cursor.execute(sql, parameters)
            rows = cursor.fetchall()

            display_results(rows, plan)

            print("\nMarketSignal execution completed.")

        finally:
            cursor.close()

    finally:
        connection.close()


if __name__ == "__main__":
    main()
