
"""
MarketSignal: SEC Filing Document Downloader.

Reads SEC filing metadata from AWS S3,
downloads filing HTML from SEC EDGAR,
and stores the original documents in S3.
"""

import argparse
import hashlib
import json
import logging
import os
import time
from datetime import datetime, timezone
from urllib.parse import urlparse

import boto3
import requests
from botocore.exceptions import ClientError
from dotenv import load_dotenv

from ingestion.sec.company_facts import get_sec_headers
from storage.s3 import upload_json

load_dotenv()

BUCKET = os.environ["S3_BUCKET_NAME"]

s3 = boto3.client("s3")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)

logger = logging.getLogger(__name__)


def load_filing_metadata(ticker):
    """Read previously collected SEC metadata from S3."""

    key = (
        f"raw/sec/filing_metadata/"
        f"{ticker}/submissions_recent.json"
    )

    response = s3.get_object(Bucket=BUCKET, Key=key)

    return json.loads(response["Body"].read())


def object_exists(key):
    """Check whether a filing already exists in S3."""

    try:
        s3.head_object(Bucket=BUCKET, Key=key)
        return True

    except ClientError as exc:
        code = exc.response["Error"]["Code"]

        if code in ("404", "NoSuchKey", "NotFound"):
            return False

        raise


def download_filing(filing):
    """Download and store an SEC filing HTML document."""

    ticker = filing["ticker"].upper()
    form = filing["form"]
    accession = filing["accession_number"]
    url = filing["document_url"]

    # Only request official SEC archive URLs.
    parsed = urlparse(url)

    if (
        parsed.scheme != "https"
        or parsed.hostname != "www.sec.gov"
        or not parsed.path.startswith("/Archives/edgar/data/")
    ):
        raise ValueError(f"Invalid SEC document URL: {url}")

    prefix = (
        f"raw/sec/filing_documents/"
        f"{ticker}/{form}/{accession}"
    )

    html_key = f"{prefix}/filing.html"

    if object_exists(html_key):
        logger.info("Already downloaded: %s", accession)
        return

    logger.info("Downloading %s %s", ticker, form)

    response = requests.get(
        url,
        headers=get_sec_headers(),
        timeout=(15, 120)
    )

    if response.status_code in (403, 429):
        raise RuntimeError(
            f"SEC access restricted (HTTP {response.status_code}). "
            "Stop downloads and check SEC fair-access guidance."
        )

    response.raise_for_status()

    html = response.content

    # Avoid accidentally storing SEC error pages or
    # non-HTML attachments as financial filings.
    content_type = response.headers.get(
        "Content-Type", ""
    ).lower()

    if (
        "html" not in content_type
        or b"<html" not in html[:16384].lower()
    ):
        raise ValueError(
            f"Unexpected document format for {accession}: "
            f"{content_type}"
        )

    checksum = hashlib.sha256(html).hexdigest()

    s3.put_object(
        Bucket=BUCKET,
        Key=html_key,
        Body=html,
        ContentType="text/html"
    )

    document_metadata = {
        **filing,
        "s3_key": html_key,
        "downloaded_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "size_bytes": len(html),
        "sha256": checksum
    }

    upload_json(
        document_metadata,
        f"{prefix}/metadata.json"
    )

    logger.info(
        "Saved %s (%s bytes)",
        html_key,
        len(html)
    )


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument("--ticker", required=True)
    parser.add_argument(
        "--form",
        choices=["10-K", "10-Q", "8-K"],
        default="10-K"
    )
    parser.add_argument("--limit", type=int, default=1)

    args = parser.parse_args()

    if args.limit < 1:
        parser.error("--limit must be at least 1")

    ticker = args.ticker.upper()
    data = load_filing_metadata(ticker)

    filings = [
        filing
        for filing in data["filings"]
        if filing["form"] == args.form
    ][:args.limit]

    if not filings:
        logger.warning(
            "No %s filings found for %s",
            args.form,
            ticker
        )
        return

    for filing in filings:
        download_filing(filing)
        time.sleep(1.5)

    logger.info("Filing download completed.")


if __name__ == "__main__":
    main()
