"""Writes the processed event log to S3 when a bucket is configured."""

import json

from turnaround.model import Event


def archive(events: list[Event], bucket: str, key: str, client: object | None = None) -> str:
    if client is None:
        import boto3

        client = boto3.client("s3")
    body = "\n".join(json.dumps(e.to_dict()) for e in events)
    client.put_object(Bucket=bucket, Key=key, Body=body.encode())
    return f"s3://{bucket}/{key}"
