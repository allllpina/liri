"""The adapter, tested with a stub chat model (provider specifics are in the
groq/google tests)."""

import asyncio

import pytest
from langchain_core.messages import AIMessage

from app.ai.langchain_client import LangChainLLM, parse_retry_after
from app.ai.llm import LLMError, LLMOutputError, LLMTransientError
from tests.ai.helpers import Answer


class StubModel:
    """Answers like `model.with_structured_output(schema, include_raw=True)`."""

    def __init__(self, answer=None, error: Exception | None = None):
        self.answer = answer
        self.error = error
        self.requested: dict = {}
        self.messages: list = []

    def with_structured_output(self, schema, **options):
        self.requested = {"schema": schema, **options}
        return self

    async def ainvoke(self, messages):
        self.messages = messages
        if self.error:
            raise self.error
        return self.answer


def usage(input_tokens=11, output_tokens=7) -> AIMessage:
    return AIMessage(
        content="",
        usage_metadata={
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "total_tokens": input_tokens + output_tokens,
        },
    )


def ask(model, translate=lambda exc: None, options=None):
    llm = LangChainLLM(model, translate_error=translate, structured_options=options)
    return asyncio.run(llm.generate_structured(system="SYS", user="USR", schema=Answer))


def test_returns_the_parsed_answer_and_the_token_usage():
    model = StubModel({"raw": usage(), "parsed": Answer(x=1), "parsing_error": None})

    result = ask(model)

    assert result.parsed == Answer(x=1)
    assert (result.input_tokens, result.output_tokens) == (11, 7)


def test_instructions_and_data_travel_as_separate_messages():
    model = StubModel({"raw": usage(), "parsed": Answer(x=1), "parsing_error": None})

    ask(model)

    assert model.messages == [("system", "SYS"), ("human", "USR")]
    assert model.requested["schema"] is Answer
    assert model.requested["include_raw"] is True


def test_missing_usage_counts_as_zero_tokens():
    model = StubModel(
        {"raw": AIMessage(content=""), "parsed": Answer(x=1), "parsing_error": None}
    )

    result = ask(model)

    assert (result.input_tokens, result.output_tokens) == (0, 0)


def test_an_unparsable_answer_is_an_output_error_that_keeps_the_tokens():
    boom = ValueError("not json")
    model = StubModel({"raw": usage(30, 4), "parsed": None, "parsing_error": boom})

    with pytest.raises(LLMOutputError) as caught:
        ask(model)

    assert (caught.value.input_tokens, caught.value.output_tokens) == (30, 4)
    assert caught.value.__cause__ is boom


def test_an_answer_of_the_wrong_type_is_an_output_error():
    model = StubModel({"raw": usage(), "parsed": {"x": 1}, "parsing_error": None})

    with pytest.raises(LLMOutputError):
        ask(model)


def test_a_provider_error_is_translated_and_chained():
    original = RuntimeError("provider down")
    model = StubModel(error=original)

    with pytest.raises(LLMTransientError) as caught:
        ask(model, translate=lambda exc: LLMTransientError("down"))

    assert caught.value.__cause__ is original


def test_an_error_that_is_not_the_providers_is_not_disguised():
    model = StubModel(error=KeyError("a bug of ours"))

    with pytest.raises(KeyError):
        ask(model, translate=lambda exc: None)


def test_the_translator_may_also_say_permanent():
    model = StubModel(error=RuntimeError("bad key"))

    with pytest.raises(LLMError) as caught:
        ask(model, translate=lambda exc: LLMError("rejected"))

    assert not isinstance(caught.value, LLMTransientError)


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("7", 7.0),
        ("2.5", 2.5),
        ("55s", 55.0),
        ("1.2s", 1.2),
        ("120ms", 0.12),
        (3, 3.0),
        ("soon", None),
        ("-4", None),
        (None, None),
    ],
)
def test_parse_retry_after(value, expected):
    assert parse_retry_after(value) == expected


def test_structured_output_options_are_passed_to_the_model():
    answer = {"raw": usage(), "parsed": Answer(x=1), "parsing_error": None}
    plain, tuned = StubModel(answer), StubModel(answer)

    ask(plain)
    ask(tuned, options={"method": "json_schema", "strict": True})

    assert "method" not in plain.requested
    assert tuned.requested["method"] == "json_schema"
    assert tuned.requested["strict"] is True
