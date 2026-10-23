
"""
MarketSignal: SEC Filing Text Parser.

Reads downloaded filing HTML from S3,
extracts readable text, and saves the
parsed text and metadata back to S3.
"""

import argparse
import hashlib
import json
import logging
import os
import re
from datetime import datetime, timezone

import boto3
from bs4 import BeautifulSoup
from dotenv import load_dotenv

load_dotenv()

BUCKET = os.environ["S3_BUCKET_NAME"]
s3 = boto3.client("s3")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)

logger = logging.getLogger(__name__)


def extract_text(html_bytes):
    """Convert SEC filing HTML into readable text."""

    soup = BeautifulSoup(html_bytes, "lxml")

    # Remove non-content elements
    for tag in soup.find_all([
        "script",
        "style",
        "noscript",
        "svg",
        "ix:header"
    ]):
        tag.decompose()

    # Preserve some separation between sections,
    # paragraphs, headings, and table rows.
    for tag in soup.find_all([
        "p", "div", "section", "tr",
        "li", "br", "h1", "h2", "h3", "h4"
    ]):
        tag.insert_before("\n")

    text = soup.get_text(separator=" ", strip=False)

    # Normalize spaces while retaining line breaks
    text = text.replace("\xa0", " ")
    text = re.sub(r"[ \t\f\v]+", " ", text)
    text = re.sub(r" *\n *", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)

    return text.strip()


def list_filing_keys(ticker, form):
    """Find previously downloaded HTML filings."""

    prefix = (
        f"raw/sec/filing_documents/"
        f"{ticker}/{form}/"
    )

    paginator = s3.get_paginator("list_objects_v2")

    keys = []

    for page in paginator.paginate(
        Bucket=BUCKET,
        Prefix=prefix
    ):
        for obj in page.get("Contents", []):
            if obj["Key"].endswith("/filing.html"):
                keys.append(obj["Key"])

    return sorted(keys)


def parse_filing(source_key, force=False):
    """Read, parse, and upload one filing."""

    parts = source_key.split("/")

    ticker = parts[-4]
    form = parts[-3]
    accession = parts[-2]

    output_prefix = (
        f"processed/sec/filing_text/"
        f"{ticker}/{form}/{accession}"
    )

    text_key = f"{output_prefix}/filing.txt"
    metadata_key = f"{output_prefix}/metadata.json"

    # Skip previously processed documents
    if not force:
        try:
            s3.head_object(
                Bucket=BUCKET,
                Key=text_key
            )
            logger.info(
                "Already parsed: %s", accession
            )
            return

        except s3.exceptions.ClientError as exc:
            code = exc.response["Error"]["Code"]
            if code not in ("404", "NoSuchKey", "NotFound"):
                raise

    response = s3.get_object(
        Bucket=BUCKET,
        Key=source_key
    )

    html_bytes = response["Body"].read()

    text = extract_text(html_bytes)

    if len(text) < 200:
        raise ValueError(
            f"Extracted text too short: {source_key}"
        )

    encoded_text = text.encode("utf-8")
    word_count = len(text.split())

    s3.put_object(
        Bucket=BUCKET,
        Key=text_key,
        Body=encoded_text,
        ContentType="text/plain; charset=utf-8"
    )

    metadata = {
        "ticker": ticker,
        "form": form,
        "accession_number": accession,
        "source_s3_key": source_key,
        "text_s3_key": text_key,
        "source_sha256": hashlib.sha256(
            html_bytes
        ).hexdigest(),
        "text_sha256": hashlib.sha256(
            encoded_text
        ).hexdigest(),
        "character_count": len(text),
        "word_count": word_count,
        "parsed_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "parser_version": "1.0"
    }

    s3.put_object(
        Bucket=BUCKET,
        Key=metadata_key,
        Body=json.dumps(
            metadata,
            indent=2
        ).encode("utf-8"),
        ContentType="application/json"
    )

    logger.info(
        "Parsed %s %s: %s words",
        ticker,
        form,
        word_count
    )


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--ticker",
        required=True
    )

    parser.add_argument(
        "--form",
        choices=["10-K", "10-Q", "8-K", "ALL"],
        default="10-K"
    )

    parser.add_argument(
        "--limit",
        type=int,
        default=1
    )

    parser.add_argument(
        "--force",
        action="store_true",
        help="Reparse existing documents"
    )

    args = parser.parse_args()

    if args.limit < 1:
        parser.error("--limit must be at least 1")

    forms = (
        ["10-K", "10-Q", "8-K"]
        if args.form == "ALL"
        else [args.form]
    )

    for form in forms:
        keys = list_filing_keys(
            args.ticker.upper(),
            form
        )

        if not keys:
            logger.warning(
                "No downloaded %s filings found",
                form
            )
            continue

        for key in keys[:args.limit]:
            parse_filing(key, force=args.force)

    logger.info("Parsing completed successfully")


if __name__ == "__main__":
    main()
