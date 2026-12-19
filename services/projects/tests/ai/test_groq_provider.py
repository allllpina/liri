"""ChatGroq itself runs here; only the HTTP transport is replaced."""

import asyncio
import json

import httpx
import pytest

from app.ai.groq_provider import create_groq_llm
from app.ai.llm import LLMError, LLMOutputError, LLMRateLimitError, LLMTransientError
from tests.ai.helpers import Answer, make_settings


def completion(arguments: str, prompt_tokens=11, completion_tokens=7) -> dict:
    """A chat completion where the model called the structured-output function."""
    return {
        "id": "cmpl-1",
        "object": "chat.completion",
        "created": 0,
        "model": "test-groq-model",
        "choices": [
            {
                "index": 0,
                "finish_reason": "tool_calls",
                "message": {
                    "role": "assistant",
                    "content": None,
                    "tool_calls": [
                        {
                            "id": "call-1",
                            "type": "function",
                            "function": {"name": "Answer", "arguments": arguments},
                        }
                    ],
                },
            }
        ],
        "usage": {
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "total_tokens": prompt_tokens + completion_tokens,
        },
    }


def ask(handler, **settings):
    """Runs one request against Groq whose HTTP answers come from `handler`."""
    requests: list[httpx.Request] = []

    def recording(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return handler(request)

    client = httpx.AsyncClient(transport=httpx.MockTransport(recording))
    llm = create_groq_llm(make_settings(**settings), http_async_client=client)

    async def call():
        return await llm.generate_structured(system="SYS", user="USR", schema=Answer)

    return asyncio.run(call()), requests


def respond(status, body=None, headers=None):
    return lambda request: httpx.Response(status, json=body or {}, headers=headers)


def failure(handler):
    with pytest.raises(LLMError) as caught:
        ask(handler)
    return caught.value


def test_a_successful_call_returns_the_answer_and_the_tokens():
    result, _ = ask(respond(200, completion('{"x": 5}', 21, 9)))

    assert result.parsed == Answer(x=5)
    assert (result.input_tokens, result.output_tokens) == (21, 9)


def test_the_request_carries_the_configured_model_and_limits():
    _, requests = ask(
        respond(200, completion('{"x": 5}')),
        groq_model="some-model",
        llm_max_output_tokens=777,
    )

    body = json.loads(requests[0].content)
    assert body["model"] == "some-model"
    assert body["max_tokens"] == 777
    assert requests[0].headers["authorization"] == "Bearer test-groq-key"


def test_instructions_and_data_are_separate_messages():
    _, requests = ask(respond(200, completion('{"x": 5}')))

    messages = json.loads(requests[0].content)["messages"]
    assert [m["role"] for m in messages] == ["system", "user"]
    assert messages[0]["content"] == "SYS"
    assert messages[1]["content"] == "USR"


def test_a_failing_request_is_not_retried_inside_the_client():
    """Retries belong to us (Retry-After, job timeout), so the SDK must not retry."""
    calls = []

    def handler(request):
        calls.append(request)
        return httpx.Response(500, json={"error": {"message": "oops"}})

    failure(handler)

    assert len(calls) == 1


def test_429_becomes_a_rate_limit_error_with_the_retry_after():
    error = failure(respond(429, {"error": {"message": "slow"}}, {"retry-after": "7"}))

    assert isinstance(error, LLMRateLimitError)
    assert error.retry_after == 7


def test_429_without_retry_after_has_no_delay():
    error = failure(respond(429, {"error": {"message": "slow"}}))

    assert isinstance(error, LLMRateLimitError)
    assert error.retry_after is None


def test_a_provider_5xx_is_transient():
    error = failure(respond(503, {"error": {"message": "busy"}}))

    assert isinstance(error, LLMTransientError)
    assert not isinstance(error, LLMRateLimitError)


def test_a_lost_connection_is_transient():
    def handler(request):
        raise httpx.ConnectError("refused", request=request)

    assert isinstance(failure(handler), LLMTransientError)


def test_a_rejected_key_is_permanent_and_does_not_leak_the_key():
    error = failure(respond(401, {"error": {"message": "bad key test-groq-key"}}))

    assert not isinstance(error, LLMTransientError)
    assert "test-groq-key" not in str(error)


def test_garbage_arguments_are_an_output_error_with_the_tokens_spent():
    with pytest.raises(LLMOutputError) as caught:
        ask(respond(200, completion("this is not json", 40, 3)))

    assert (caught.value.input_tokens, caught.value.output_tokens) == (40, 3)


def test_arguments_of_the_wrong_shape_are_an_output_error():
    with pytest.raises(LLMOutputError):
        ask(respond(200, completion('{"x": "not a number"}')))
