
"""
MarketSignal: Multi-company SEC ingestion.

Downloads SEC Company Facts for configured companies
and uploads each company's raw JSON to AWS S3.
"""

import argparse
import logging
import time

from ingestion.sec.company_tickers import load_companies
from ingestion.sec.company_facts import (
    fetch_company_facts,
    save_company_facts,
)
from storage.s3 import upload_json


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)

logger = logging.getLogger(__name__)


def ingest_company(company):
    ticker = company["ticker"].upper()

    logger.info("Starting ingestion: %s", ticker)

    # Fetch data from SEC
    data = fetch_company_facts(ticker)

    # Save a local development copy
    save_company_facts(ticker, data)

    # Upload to S3 using the existing bucket structure
    s3_key = (
        f"raw/sec/company_facts/"
        f"{ticker}/company_facts.json"
    )

    upload_json(
        data=data,
        s3_key=s3_key
    )

    logger.info("Completed ingestion: %s", ticker)


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--ticker",
        type=str,
        help="Ingest one ticker instead of all companies"
    )

    args = parser.parse_args()

    companies = load_companies()

    if args.ticker:
        companies = [
            company for company in companies
            if company["ticker"].upper() == args.ticker.upper()
        ]

        if not companies:
            parser.error("Ticker not found in companies.yml")

    failures = []

    for company in companies:
        try:
            ingest_company(company)
        except Exception:
            logger.exception(
                "Failed to ingest %s",
                company["ticker"]
            )
            failures.append(company["ticker"])

        # Keep requests comfortably below SEC rate limits
        time.sleep(1)

    if failures:
        logger.error("Failed tickers: %s", failures)
        raise SystemExit(1)

    logger.info("All companies ingested successfully")


if __name__ == "__main__":
    main()
