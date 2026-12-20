"""The answer schema, checked the way Groq's strict mode will see it."""

import asyncio
import json

import httpx

from app.ai.groq_provider import create_groq_llm
from app.ai.prioritization import PrioritizationAnswer
from tests.ai.helpers import make_settings


def sent_schema() -> dict:
    """The schema that really goes to Groq for PrioritizationAnswer."""
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["body"] = json.loads(request.content)
        message = {"role": "assistant", "content": '{"items":[]}'}
        return httpx.Response(
            200,
            json={
                "id": "c",
                "object": "chat.completion",
                "created": 0,
                "model": "openai/gpt-oss-20b",
                "choices": [{"index": 0, "finish_reason": "stop", "message": message}],
                "usage": {
                    "prompt_tokens": 1,
                    "completion_tokens": 1,
                    "total_tokens": 2,
                },
            },
        )

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    llm = create_groq_llm(make_settings(), http_async_client=client)
    asyncio.run(
        llm.generate_structured(system="S", user="U", schema=PrioritizationAnswer)
    )
    return seen["body"]["response_format"]["json_schema"]


def strict_problems(node, path="#") -> list[str]:
    """Strict mode: every object is closed and has every property required."""
    problems = []
    if isinstance(node, dict):
        if node.get("type") == "object":
            if node.get("additionalProperties") is not False:
                problems.append(f"{path}: additionalProperties is not false")
            if sorted(node.get("properties", {})) != sorted(node.get("required", [])):
                problems.append(f"{path}: not every property is required")
        for key, value in node.items():
            problems += strict_problems(value, f"{path}/{key}")
    elif isinstance(node, list):
        for index, value in enumerate(node):
            problems += strict_problems(value, f"{path}[{index}]")
    return problems


def test_the_answer_schema_is_accepted_by_groqs_strict_mode():
    sent = sent_schema()

    assert sent["strict"] is True
    assert strict_problems(sent["schema"]) == []


def test_the_priority_is_limited_to_the_three_known_values():
    item = sent_schema()["schema"]["properties"]["items"]["items"]

    assert item["properties"]["priority"]["enum"] == ["low", "medium", "high"]


def test_no_field_of_the_answer_is_optional_or_has_a_default():
    """langchain-groq quietly makes optional fields required but leaves their
    "default" in the schema, which strict mode may not accept: avoid both."""
    from app.ai.prioritization import PriorityItem

    for model in (PrioritizationAnswer, PriorityItem):
        assert all(field.is_required() for field in model.model_fields.values())
