"""S3 utilities: presigned URLs, upload/download helpers."""

from __future__ import annotations

import boto3

from gutenberg_server.config import settings


def get_s3_client():
    return boto3.client(
        "s3",
        region_name=settings.s3_region,
        aws_access_key_id=settings.aws_access_key_id,
        aws_secret_access_key=settings.aws_secret_access_key,
    )


def customer_prefix(customer_id: str) -> str:
    return f"api/customers/{customer_id}"


def generate_presigned_upload_url(
    customer_id: str,
    dataset_id: str,
    filename: str,
    expires_in: int = 3600,
) -> str:
    s3 = get_s3_client()
    key = f"{customer_prefix(customer_id)}/datasets/{dataset_id}/{filename}"
    return s3.generate_presigned_url(
        "put_object",
        Params={
            "Bucket": settings.s3_bucket,
            "Key": key,
            "ContentType": "application/octet-stream",
        },
        ExpiresIn=expires_in,
    )


def generate_presigned_download_url(s3_key: str, expires_in: int = 900) -> str:
    s3 = get_s3_client()
    return s3.generate_presigned_url(
        "get_object",
        Params={"Bucket": settings.s3_bucket, "Key": s3_key},
        ExpiresIn=expires_in,
    )


def head_object(s3_key: str) -> dict | None:
    from botocore.exceptions import ClientError

    s3 = get_s3_client()
    try:
        return s3.head_object(Bucket=settings.s3_bucket, Key=s3_key)
    except ClientError:
        return None
