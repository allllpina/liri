"""Object storage over the S3 API (Garage in this project).

Only the S3 protocol is used, so the server behind `S3_ENDPOINT_URL` can be
swapped without touching this code.

boto3 is blocking. The Celery worker is synchronous anyway; async code (FastAPI)
must call these methods through `asyncio.to_thread(...)`.
"""

from collections.abc import Generator
from contextlib import contextmanager

import boto3
from botocore.client import Config
from botocore.exceptions import BotoCoreError, ClientError

from app.core.config import S3Settings
from app.core.exceptions import StorageUnavailableError


class ObjectStorage:
    def __init__(self, client, bucket: str):
        self._client = client
        self.bucket = bucket

    @classmethod
    def from_settings(cls, settings: S3Settings) -> "ObjectStorage":
        client = boto3.client(
            "s3",
            endpoint_url=settings.s3_endpoint_url,
            aws_access_key_id=settings.s3_access_key.get_secret_value(),
            aws_secret_access_key=settings.s3_secret_key.get_secret_value(),
            region_name=settings.s3_region,
            config=Config(
                signature_version="s3v4",
                s3={"addressing_style": "path"},  # self-hosted: no <bucket>.host DNS
                retries={"max_attempts": 3, "mode": "standard"},
                connect_timeout=3,
                read_timeout=10,
            ),
        )
        return cls(client, settings.s3_bucket)

    def put(self, key: str, data: bytes, content_type: str) -> None:
        with _storage_errors():
            self._client.put_object(
                Bucket=self.bucket, Key=key, Body=data, ContentType=content_type
            )

    def get(self, key: str) -> bytes:
        with _storage_errors():
            response = self._client.get_object(Bucket=self.bucket, Key=key)
            return response["Body"].read()

    def delete(self, key: str) -> None:
        with _storage_errors():
            self._client.delete_object(Bucket=self.bucket, Key=key)


@contextmanager
def _storage_errors() -> Generator[None]:
    """Callers must not depend on boto3's exception types."""
    try:
        yield
    except (BotoCoreError, ClientError) as err:
        raise StorageUnavailableError(
            "File storage is unavailable, try again later"
        ) from err
