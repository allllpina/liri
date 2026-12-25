"""Test doubles shared across test packages."""

from pydantic import BaseModel

from app.ai.llm import LLMResult


class FakeLLM:
    """An LLMClient that answers from a script instead of calling a model.

    Each item of `script` is either a model instance (returned as the answer)
    or an exception (raised). `calls` records every request for assertions.
    """

    def __init__(
        self,
        script: list[BaseModel | Exception],
        *,
        input_tokens: int = 10,
        output_tokens: int = 5,
    ):
        self._script = list(script)
        self.input_tokens = input_tokens
        self.output_tokens = output_tokens
        self.calls: list[dict] = []

    async def generate_structured(self, *, system: str, user: str, schema: type):
        self.calls.append({"system": system, "user": user, "schema": schema})
        if not self._script:
            raise AssertionError("FakeLLM was called more often than scripted")
        item = self._script.pop(0)
        if isinstance(item, Exception):
            raise item
        assert isinstance(item, schema), f"scripted {type(item)}, asked {schema}"
        return LLMResult(item, self.input_tokens, self.output_tokens)
