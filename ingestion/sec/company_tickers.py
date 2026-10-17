"""
Utility functions for loading MarketSignal target companies.
"""

from pathlib import Path

import yaml


CONFIG_PATH = Path("config/companies.yml")


def load_companies():
    """
    Load target companies from config/companies.yml.
    """

    with open(CONFIG_PATH, "r", encoding="utf-8") as file:
        config = yaml.safe_load(file)

    return config["companies"]


def get_company_by_ticker(ticker: str):
    """
    Return company information for a ticker.
    """

    companies = load_companies()

    ticker = ticker.upper()

    for company in companies:
        if company["ticker"].upper() == ticker:
            return company

    return None


if __name__ == "__main__":
    companies = load_companies()

    for company in companies:
        print(
            f"{company['ticker']} | "
            f"{company['name']} | "
            f"CIK: {company['cik']}"
        )