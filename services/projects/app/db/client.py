from motor.motor_asyncio import AsyncIOMotorClient
from pydantic import SecretStr


def create_mongo_client(
    host: str,
    port: int,
    db_name: str,
    user: SecretStr | None = None,
    password: SecretStr | None = None,
) -> AsyncIOMotorClient:
    """Builds a client from plain values, so it does not depend on the API's settings.

    The API keeps one client for its whole life. The worker builds one per task
    (see jobs/tasks.py), because a client belongs to the event loop it was created in.
    """
    auth = {}
    if user and password:
        auth = {
            "username": user.get_secret_value(),
            "password": password.get_secret_value(),
            "authSource": db_name,  # the app user lives in the application database
        }
    return AsyncIOMotorClient(host, port, **auth)
