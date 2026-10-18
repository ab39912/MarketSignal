"""
Download SEC Company Facts data for MarketSignal companies.
"""

import json
import os
from pathlib import Path

import requests
from dotenv import load_dotenv

from ingestion.sec.company_tickers import get_company_by_ticker
from storage.s3 import upload_json


load_dotenv()

BASE_URL = "https://data.sec.gov/api/xbrl/companyfacts"

RAW_DATA_DIR = Path("data/raw/sec/company_facts")


def get_sec_headers():
    """
    Build request headers for SEC EDGAR.
    """

    user_agent = os.getenv("SEC_USER_AGENT")

    if not user_agent:
        raise ValueError(
            "SEC_USER_AGENT is not set. "
            "Add it to your environment or .env file."
        )

    return {
        "User-Agent": user_agent,
        "Accept-Encoding": "gzip, deflate",
    }


def fetch_company_facts(ticker: str):
    """
    Download Company Facts JSON for a ticker.
    """

    company = get_company_by_ticker(ticker)

    if company is None:
        raise ValueError(f"Ticker {ticker} not found in companies.yml")

    cik = company["cik"]

    url = f"{BASE_URL}/CIK{cik}.json"

    print(f"Fetching SEC Company Facts for {ticker}...")
    print(f"CIK: {cik}")

    response = requests.get(
        url,
        headers=get_sec_headers(),
        timeout=30,
    )

    response.raise_for_status()

    return response.json()


def save_company_facts(ticker: str, data: dict):
    """
    Save raw SEC JSON locally.
    """

    ticker = ticker.upper()

    output_dir = RAW_DATA_DIR / ticker
    output_dir.mkdir(parents=True, exist_ok=True)

    output_file = output_dir / "company_facts.json"

    with open(output_file, "w", encoding="utf-8") as file:
        json.dump(data, file, indent=2)

    print(f"Saved to: {output_file}")



def run(ticker: str):
    """
    Download SEC Company Facts and upload to AWS S3.
    """

    ticker = ticker.upper()

    # Step 1: Download data from SEC
    data = fetch_company_facts(ticker)

    # Step 2: Save locally
    save_company_facts(ticker, data)

    # Step 3: Upload to AWS S3
    s3_key = (
        f"raw/sec/company_facts/"
        f"{ticker}/company_facts.json"
    )

    upload_json(
        data=data,
        s3_key=s3_key
    )

    print()
    print("Company:", data.get("entityName"))
    print("CIK:", data.get("cik"))
    print("AWS S3 upload completed!")



if __name__ == "__main__":
    run("AAPL")