"""ChatGoogleGenerativeAI itself runs here; only the HTTP transport is replaced."""

import asyncio
import json

import httpx
import pytest

from app.ai.google_provider import create_google_llm
from app.ai.llm import LLMError, LLMOutputError, LLMRateLimitError, LLMTransientError
from tests.ai.helpers import Answer, make_settings


def generated(text: str, prompt_tokens=11, candidate_tokens=7) -> dict:
    return {
        "candidates": [
            {
                "content": {"role": "model", "parts": [{"text": text}]},
                "finishReason": "STOP",
            }
        ],
        "usageMetadata": {
            "promptTokenCount": prompt_tokens,
            "candidatesTokenCount": candidate_tokens,
            "totalTokenCount": prompt_tokens + candidate_tokens,
        },
    }


def error_body(code: int, status: str, details=None) -> dict:
    error = {"code": code, "message": "text with test-google-key", "status": status}
    if details is not None:
        error["details"] = details
    return {"error": error}


def ask(handler, **settings):
    requests: list[httpx.Request] = []

    def recording(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return handler(request)

    llm = create_google_llm(
        make_settings(llm_provider="google", **settings),
        client_args={"transport": httpx.MockTransport(recording)},
    )

    async def call():
        return await llm.generate_structured(system="SYS", user="USR", schema=Answer)

    return asyncio.run(call()), requests


def respond(status, body, headers=None):
    return lambda request: httpx.Response(status, json=body, headers=headers)


def failure(handler):
    with pytest.raises(LLMError) as caught:
        ask(handler)
    return caught.value


def test_a_successful_call_returns_the_answer_and_the_tokens():
    result, _ = ask(respond(200, generated('{"x": 5}', 21, 9)))

    assert result.parsed == Answer(x=5)
    assert (result.input_tokens, result.output_tokens) == (21, 9)


def test_the_request_uses_the_configured_model_key_and_token_limit():
    _, requests = ask(
        respond(200, generated('{"x": 5}')),
        google_model="some-model",
        llm_max_output_tokens=777,
    )

    request = requests[0]
    assert "some-model" in request.url.path
    assert request.headers["x-goog-api-key"] == "test-google-key"
    config = json.loads(request.content)["generationConfig"]
    assert config["maxOutputTokens"] == 777


def test_the_request_goes_to_the_chosen_model_as_a_json_schema_request():
    _, requests = ask(respond(200, generated('{"x": 5}')))

    config = json.loads(requests[0].content)["generationConfig"]
    assert requests[0].url.path.endswith("/models/gemini-4-hydrogen:generateContent")
    assert config["responseMimeType"] == "application/json"
    assert config["responseJsonSchema"]["required"] == ["x"]


def test_the_thinking_level_comes_from_the_settings():
    _, low = ask(respond(200, generated('{"x": 5}')))
    _, high = ask(respond(200, generated('{"x": 5}')), llm_reasoning_effort="high")

    low_config = json.loads(low[0].content)["generationConfig"]["thinkingConfig"]
    high_config = json.loads(high[0].content)["generationConfig"]["thinkingConfig"]
    assert low_config["thinking_level"] == "LOW"
    assert high_config["thinking_level"] == "HIGH"


def test_no_temperature_is_sent_to_gemini_4():
    """Gemini 3+ keeps its own default; this guards against us setting one."""
    _, requests = ask(respond(200, generated('{"x": 5}')))

    config = json.loads(requests[0].content)["generationConfig"]
    assert "temperature" not in config


def test_instructions_are_kept_apart_from_the_data():
    _, requests = ask(respond(200, generated('{"x": 5}')))

    body = json.loads(requests[0].content)
    assert "SYS" in json.dumps(body["systemInstruction"])
    assert "USR" not in json.dumps(body["systemInstruction"])
    assert "USR" in json.dumps(body["contents"])
    assert "SYS" not in json.dumps(body["contents"])


def test_a_failing_request_is_not_retried_inside_the_client():
    calls = []

    def handler(request):
        calls.append(request)
        return httpx.Response(500, json=error_body(500, "INTERNAL"))

    failure(handler)

    assert len(calls) == 1


def test_429_becomes_a_rate_limit_error_with_the_delay_google_gave():
    retry_info = {
        "@type": "type.googleapis.com/google.rpc.RetryInfo",
        "retryDelay": "55s",
    }
    body = error_body(429, "RESOURCE_EXHAUSTED", [retry_info])

    error = failure(respond(429, body))

    assert isinstance(error, LLMRateLimitError)
    assert error.retry_after == 55


def test_429_without_a_delay_has_no_retry_after():
    error = failure(respond(429, error_body(429, "RESOURCE_EXHAUSTED")))

    assert isinstance(error, LLMRateLimitError)
    assert error.retry_after is None


def test_a_provider_5xx_is_transient():
    error = failure(respond(503, error_body(503, "UNAVAILABLE")))

    assert isinstance(error, LLMTransientError)
    assert not isinstance(error, LLMRateLimitError)


def test_a_lost_connection_is_transient():
    def handler(request):
        raise httpx.ConnectError("refused", request=request)

    assert isinstance(failure(handler), LLMTransientError)


def test_a_rejected_key_is_permanent_and_does_not_leak_the_key():
    error = failure(respond(401, error_body(401, "UNAUTHENTICATED")))

    assert not isinstance(error, LLMTransientError)
    assert "test-google-key" not in str(error)


def test_text_that_is_not_the_requested_json_is_an_output_error():
    with pytest.raises(LLMOutputError):
        ask(respond(200, generated("sorry, I cannot do that", 40, 3)))
