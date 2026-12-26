import boto3
import pytest
from moto import mock_aws

from app.core.config import get_settings
from app.core.exceptions import StorageUnavailableError
from app.storage.s3 import ObjectStorage


@pytest.fixture
def storage():
    with mock_aws():  # moto answers boto3 calls in memory, no S3 server needed
        client = boto3.client("s3", region_name="us-east-1")
        client.create_bucket(Bucket="docs-test")  # in production Garage creates it
        yield ObjectStorage(client, "docs-test")


def test_put_get_delete(storage):
    storage.put("a/b.txt", b"hello", "text/plain")
    assert storage.get("a/b.txt") == b"hello"
    storage.delete("a/b.txt")
    with pytest.raises(StorageUnavailableError):
        storage.get("a/b.txt")


def test_from_settings_uses_the_configured_bucket():
    assert ObjectStorage.from_settings(get_settings()).bucket == "liri-documents"


def test_a_failed_write_is_reported_as_unavailable_storage(storage):
    missing = ObjectStorage(storage._client, "no-such-bucket")
    with pytest.raises(StorageUnavailableError):
        missing.put("a", b"x", "text/plain")
