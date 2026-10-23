
"""
MarketSignal: SEC 10-K Section Extraction

Extracts Item 1A (Risk Factors) and
Item 7 (Management Discussion) from
processed SEC filing text in AWS S3.

This is a heuristic extractor. Results need
content-quality validation before AI use.
"""

import argparse
import json
import logging
import os
import re
from datetime import datetime, timezone

import boto3
from dotenv import load_dotenv

load_dotenv()

BUCKET = os.environ["S3_BUCKET_NAME"]
s3 = boto3.client("s3")

logging.basicConfig(
    level=logging.INFO,
    format="%(levelname)s | %(message)s"
)

logger = logging.getLogger(__name__)

# Heading markers used to identify section boundaries.
HEADING_PATTERN = re.compile(
    r"^[ \t]*item[ \t]+"
    r"(?P<item>1A|1B|2|7A|7|8)\b"
    r"[ \t]*[.:\-–]?[ \t]*[^\n]{0,100}$",
    re.IGNORECASE | re.MULTILINE
)

SECTION_CONFIG = {
    "item_1a": {
        "start": "1A",
        "end": {"1B", "2"},
        "name": "Risk Factors"
    },
    "item_7": {
        "start": "7",
        "end": {"7A", "8"},
        "name": "Management Discussion and Analysis"
    }
}


def find_headings(text):
    headings = []

    for match in HEADING_PATTERN.finditer(text):
        headings.append({
            "item": match.group("item").upper(),
            "start": match.start(),
            "end": match.end(),
            "heading": match.group(0).strip()
        })

    return headings


def extract_section(text, headings, config):
    """
    Look for a section heading followed by its
    expected ending heading.

    Choose the longest plausible candidate to
    help exclude short table-of-contents entries.
    """

    candidates = []

    for index, heading in enumerate(headings):
        if heading["item"] != config["start"]:
            continue

        for next_heading in headings[index + 1:]:
            if next_heading["item"] in config["end"]:

                content = text[
                    heading["end"]:next_heading["start"]
                ].strip()

                # Very short intervals are often
                # table-of-contents references.
                if len(content) >= 2000:
                    candidates.append({
                        "text": content,
                        "start_offset": heading["end"],
                        "end_offset": next_heading["start"],
                        "start_heading": heading["heading"],
                        "end_heading": next_heading["heading"]
                    })

                break

    if not candidates:
        return None

    return max(
        candidates,
        key=lambda candidate: len(candidate["text"])
    )


def extract_10k_sections(text):
    headings = find_headings(text)

    logger.info(
        "Detected %d potential section headings",
        len(headings)
    )

    sections = {}

    for key, config in SECTION_CONFIG.items():

        result = extract_section(
            text,
            headings,
            config
        )

        if result is None:
            logger.warning(
                "Could not confidently locate %s",
                key
            )
            continue

        sections[key] = {
            "title": config["name"],
            "text": result["text"],
            "character_count": len(result["text"]),
            "word_count": len(result["text"].split()),
            "start_offset": result["start_offset"],
            "end_offset": result["end_offset"],
            "start_heading": result["start_heading"],
            "end_heading": result["end_heading"]
        }

    return sections


def process_filing(ticker, accession):
    prefix = (
        "processed/sec/filing_text/"
        f"{ticker}/10-K/{accession}"
    )

    text_key = f"{prefix}/filing.txt"
    output_key = f"{prefix}/sections.json"

    response = s3.get_object(
        Bucket=BUCKET,
        Key=text_key
    )

    text = response["Body"].read().decode(
        "utf-8"
    )

    sections = extract_10k_sections(text)

    if not sections:
        raise ValueError(
            "No sections extracted. Review the "
            "filing headings before proceeding."
        )

    for name, section in sections.items():
        logger.info(
            "%s: %d words",
            name,
            section["word_count"]
        )

        logger.info(
            "Preview: %s",
            section["text"][:200].replace(
                "\n", " "
            )
        )

    output = {
        "ticker": ticker,
        "form": "10-K",
        "accession_number": accession,
        "source_s3_key": text_key,
        "extraction_method": "heading_heuristic_v1",
        "validation_status": "needs_review",
        "extracted_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "sections": sections
    }

    s3.put_object(
        Bucket=BUCKET,
        Key=output_key,
        Body=json.dumps(
            output,
            indent=2,
            ensure_ascii=False
        ).encode("utf-8"),
        ContentType="application/json"
    )

    logger.info(
        "Saved sections: s3://%s/%s",
        BUCKET,
        output_key
    )


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--ticker",
        required=True
    )

    parser.add_argument(
        "--accession",
        required=True
    )

    args = parser.parse_args()

    process_filing(
        args.ticker.upper(),
        args.accession
    )


if __name__ == "__main__":
    main()
