"""
Download SEC Company Facts data for MarketSignal companies.
"""

import json
import os
from pathlib import Path

import requests
from dotenv import load_dotenv

from ingestion.sec.company_tickers import get_company_by_ticker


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
    Run Company Facts ingestion for one ticker.
    """

    data = fetch_company_facts(ticker)

    save_company_facts(ticker, data)

    print()
    print("Company:", data.get("entityName"))
    print("CIK:", data.get("cik"))
    print("Success.")


if __name__ == "__main__":
    run("AAPL")