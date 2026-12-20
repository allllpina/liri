"""The mapping of domain exceptions to HTTP statuses."""

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.errors import register_exception_handlers
from app.services.exceptions import InputTooLargeError


def test_input_that_is_too_large_answers_413_with_the_reason():
    app = FastAPI()
    register_exception_handlers(app)

    @app.get("/too-big")
    async def too_big():
        raise InputTooLargeError("The project is too large for AI analysis")

    response = TestClient(app).get("/too-big")

    assert response.status_code == 413
    assert response.json() == {"detail": "The project is too large for AI analysis"}
