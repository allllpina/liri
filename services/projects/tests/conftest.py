"""Shared fixtures for the projects service (tasks_mservice) tests.

Environment variables must be set BEFORE the app is imported, because settings
are read at import time. Plain assignment (not setdefault) guarantees that the
tests never pick up real secrets from a local .env file.

The tests need a real MongoDB:
    docker run --rm -p 27017:27017 mongo:7
Set REQUIRE_MONGO=1 (CI does) to fail instead of skip when Mongo is unreachable,
so a broken service container can never produce a silently green build.

The integration tests (tests/integration) also need Redis:
    docker run --rm -p 6379:6379 redis:7.4-alpine
REQUIRE_REDIS=1 works like REQUIRE_MONGO.
"""

import os

from tests.helpers import JWT_KEY

MONGO_HOST = os.environ.get("TEST_MONGO_HOST", "localhost")
MONGO_PORT = int(os.environ.get("TEST_MONGO_PORT", "27017"))
TEST_DB_NAME = "projects_test"
REDIS_HOST = os.environ.get("TEST_REDIS_HOST", "localhost")
REDIS_PORT = int(os.environ.get("TEST_REDIS_PORT", "6379"))
REDIS_URL = f"redis://{REDIS_HOST}:{REDIS_PORT}/15"

os.environ.update(
    {
        "DATABASE_HOST": MONGO_HOST,
        "DATABASE_PORT": str(MONGO_PORT),
        "DATABASE_NAME": TEST_DB_NAME,
        "FRONTEND_URL": "http://localhost:3000",
        "JWT_KEY": JWT_KEY,
        "GOOGLE_AI_API_KEY": "test-not-a-real-key",
        "GOOGLE_MODEL": "test-model",
        "S3_ENDPOINT_URL": "http://localhost:3900",
        "S3_ACCESS_KEY": "test-access-key",
        "S3_SECRET_KEY": "test-secret-key",
        "REDIS_URL": REDIS_URL,
    }
)

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from pymongo import MongoClient  # noqa: E402
from pymongo.errors import PyMongoError  # noqa: E402

from app.main import app  # noqa: E402
from tests.helpers import ALICE, BOB, CAROL, auth_headers, make_token  # noqa: E402


@pytest.fixture(scope="session")
def mongo_client():
    client = MongoClient(MONGO_HOST, MONGO_PORT, serverSelectionTimeoutMS=2000)
    try:
        client.admin.command("ping")
    except PyMongoError:
        client.close()
        message = f"MongoDB is not reachable at {MONGO_HOST}:{MONGO_PORT}"
        if os.environ.get("REQUIRE_MONGO") == "1":
            pytest.fail(message)
        pytest.skip(f"{message} (docker run --rm -p 27017:27017 mongo:7)")
    yield client
    client.close()


@pytest.fixture(scope="session")
def redis_client():
    """A Redis connection for the integration tests; skips (or fails) like Mongo."""
    import redis

    assert REDIS_URL.endswith("/15")  # never flush a real database
    client = redis.Redis.from_url(REDIS_URL)
    try:
        client.ping()
    except redis.RedisError:
        client.close()
        message = f"Redis is not reachable at {REDIS_HOST}:{REDIS_PORT}"
        if os.environ.get("REQUIRE_REDIS") == "1":
            pytest.fail(message)
        pytest.skip(f"{message} (docker run --rm -p 6379:6379 redis:7.4-alpine)")
    yield client
    client.close()


@pytest.fixture(scope="session")
def client(mongo_client):
    """Session-scoped TestClient. Starts the app lifespan (Mongo connection +
    WSHub) once for the entire test suite to avoid event loop and socket
    teardown races across repeated Motor client restarts."""
    assert TEST_DB_NAME.endswith("_test")  # never drop a real database
    mongo_client.drop_database(TEST_DB_NAME)
    with TestClient(app, raise_server_exceptions=False) as test_client:
        yield test_client
    mongo_client.drop_database(TEST_DB_NAME)


@pytest.fixture(autouse=True)
def mongo_db(mongo_client, client):
    """Clean all collections before every test while preserving indexes."""
    db = mongo_client[TEST_DB_NAME]
    for collection_name in db.list_collection_names():
        db[collection_name].delete_many({})
    return db


@pytest.fixture
def alice():
    return auth_headers(ALICE)


@pytest.fixture
def bob():
    return auth_headers(BOB)


@pytest.fixture
def alice_token():
    return make_token(ALICE, "alice")


@pytest.fixture
def bob_token():
    return make_token(BOB, "bob")


@pytest.fixture
def carol():
    return auth_headers(CAROL)


@pytest.fixture
def carol_token():
    return make_token(CAROL, "carol")
