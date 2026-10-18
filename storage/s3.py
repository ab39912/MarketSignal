
"""
AWS S3 utilities for MarketSignal.
"""

import json
import os

import boto3
from dotenv import load_dotenv

load_dotenv()


def upload_json(data: dict, s3_key: str):
    """Upload JSON data directly to AWS S3."""

    bucket_name = os.getenv("S3_BUCKET_NAME")

    if not bucket_name:
        raise ValueError("S3_BUCKET_NAME is not configured.")

    s3 = boto3.client(
        "s3",
        region_name=os.getenv("AWS_DEFAULT_REGION", "us-east-1")
    )

    s3.put_object(
        Bucket=bucket_name,
        Key=s3_key,
        Body=json.dumps(data).encode("utf-8"),
        ContentType="application/json"
    )

    print(f"Successfully uploaded to s3://{bucket_name}/{s3_key}")
