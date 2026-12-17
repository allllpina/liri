import pytest
from pydantic import ValidationError

from app.core.config import DatabaseSettings, Settings


def test_database_settings_need_only_the_database_variables(monkeypatch):
    for name in (
        "JWT_KEY",
        "GOOGLE_CLIENT_ID",
        "GOOGLE_CLIENT_SECRET",
        "SESSION_MIDDLEWARE_SECRET",
        "FRONTEND_URL",
    ):
        monkeypatch.delenv(name)

    DatabaseSettings(_env_file=None)  # must not raise

    with pytest.raises(ValidationError):  # the full settings still require them
        Settings(_env_file=None)
