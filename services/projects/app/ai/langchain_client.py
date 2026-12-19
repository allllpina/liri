"""One adapter for every LangChain chat model: the providers differ only in how
the model is built and how its errors look (see groq_provider/google_provider)."""

from collections.abc import Callable
from typing import Any

from langchain_core.language_models.chat_models import BaseChatModel
from pydantic import BaseModel

from app.ai.llm import LLMError, LLMOutputError, LLMResult

# Turns a provider exception into one of ours, or returns None for "this is not
# a provider error" (a bug of ours must not be disguised as an LLM failure).
ErrorTranslator = Callable[[Exception], LLMError | None]


class LangChainLLM:
    def __init__(
        self,
        model: BaseChatModel,
        *,
        translate_error: ErrorTranslator,
        structured_method: str | None = None,
    ):
        self._model = model
        self._translate_error = translate_error
        self._structured_method = structured_method

    async def generate_structured[T: BaseModel](
        self, *, system: str, user: str, schema: type[T]
    ) -> LLMResult[T]:
        options: dict[str, Any] = {"include_raw": True}
        if self._structured_method:
            options["method"] = self._structured_method
        runnable = self._model.with_structured_output(schema, **options)

        try:
            answer = await runnable.ainvoke([("system", system), ("human", user)])
        except Exception as exc:
            translated = self._translate_error(exc)
            if translated is None:
                raise
            raise translated from exc

        usage = getattr(answer["raw"], "usage_metadata", None) or {}
        input_tokens = int(usage.get("input_tokens", 0))
        output_tokens = int(usage.get("output_tokens", 0))

        parsed = answer.get("parsed")
        if not isinstance(parsed, schema):
            raise LLMOutputError(
                f"The model did not return a valid {schema.__name__}",
                input_tokens=input_tokens,
                output_tokens=output_tokens,
            ) from answer.get("parsing_error")
        return LLMResult(parsed, input_tokens, output_tokens)


def parse_retry_after(value: object) -> float | None:
    """Seconds from a Retry-After header ("7") or a Google RetryInfo delay ("55s")."""
    if not isinstance(value, str | int | float):
        return None
    text = str(value).strip().lower()
    try:
        if text.endswith("ms"):
            seconds = float(text[:-2]) / 1000
        else:
            seconds = float(text.removesuffix("s"))
    except ValueError:
        return None
    return seconds if seconds >= 0 else None
