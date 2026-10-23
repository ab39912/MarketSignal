
"""
MarketSignal: SEC filing metadata ingestion.

Retrieves recent 10-K, 10-Q, and 8-K filings
from the SEC EDGAR Submissions API and saves
metadata to AWS S3.
"""

import argparse
import logging
import time
from datetime import datetime, timezone

import requests

from ingestion.sec.company_tickers import load_companies
from ingestion.sec.company_facts import get_sec_headers
from storage.s3 import upload_json


BASE_URL = "https://data.sec.gov/submissions"
TARGET_FORMS = {"10-K", "10-Q", "8-K"}

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)

logger = logging.getLogger(__name__)


def fetch_filings(company, limit_per_form=2):
    ticker = company["ticker"]
    cik = str(company["cik"]).zfill(10)

    url = f"{BASE_URL}/CIK{cik}.json"

    response = requests.get(
        url,
        headers=get_sec_headers(),
        timeout=60
    )
    response.raise_for_status()

    data = response.json()
    recent = data["filings"]["recent"]

    filings = []
    form_counts = {form: 0 for form in TARGET_FORMS}

    for i, form in enumerate(recent["form"]):

        if form not in TARGET_FORMS:
            continue

        if form_counts[form] >= limit_per_form:
            continue

        accession = recent["accessionNumber"][i]
        primary_doc = recent["primaryDocument"][i]

        accession_no_dash = accession.replace("-", "")
        cik_no_zeros = str(int(cik))

        document_url = (
            "https://www.sec.gov/Archives/edgar/data/"
            f"{cik_no_zeros}/{accession_no_dash}/{primary_doc}"
        )

        filings.append({
            "ticker": ticker,
            "cik": cik,
            "form": form,
            "accession_number": accession,
            "filing_date": recent["filingDate"][i],
            "report_date": recent["reportDate"][i],
            "primary_document": primary_doc,
            "document_url": document_url
        })

        form_counts[form] += 1

        if all(
            count >= limit_per_form
            for count in form_counts.values()
        ):
            break

    return {
        "ticker": ticker,
        "cik": cik,
        "company_name": data.get("name"),
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "filings": filings
    }


def ingest_filings(company):
    ticker = company["ticker"]

    logger.info("Fetching filings for %s", ticker)

    data = fetch_filings(company)

    s3_key = (
        f"raw/sec/filing_metadata/"
        f"{ticker}/submissions_recent.json"
    )

    upload_json(data, s3_key)

    logger.info(
        "Uploaded %s filing records for %s",
        len(data["filings"]),
        ticker
    )


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--ticker",
        help="Ingest one company or all companies"
    )

    parser.add_argument(
        "--all",
        action="store_true",
        help="Ingest all configured companies"
    )

    args = parser.parse_args()
    companies = load_companies()

    if args.ticker:
        companies = [
            c for c in companies
            if c["ticker"].upper() == args.ticker.upper()
        ]

        if not companies:
            parser.error("Ticker not found")

    elif not args.all:
        parser.error("Provide --ticker SYMBOL or --all")

    failures = []

    for company in companies:
        try:
            ingest_filings(company)
        except Exception:
            logger.exception(
                "Failed to ingest filings for %s",
                company["ticker"]
            )
            failures.append(company["ticker"])

        time.sleep(1)

    if failures:
        raise SystemExit(
            f"Ingestion failed for: {', '.join(failures)}"
        )


if __name__ == "__main__":
    main()
