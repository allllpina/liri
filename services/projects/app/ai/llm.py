"""The LLM port: what the rest of the app needs from a language model.

Graph nodes and jobs depend on this protocol only. The implementations
(Groq, Google AI Studio) are chosen by `app.ai.factory.create_llm`, and tests
plug in a fake, so no test needs a network or an API key.
"""

from dataclasses import dataclass
from typing import Protocol

from pydantic import BaseModel


class LLMError(Exception):
    """The model call failed and repeating it will not help (bad key, bad request)."""


class LLMConfigError(LLMError):
    """The provider is selected or configured wrongly (missing key or model)."""


class LLMTransientError(LLMError):
    """A failure that may pass: a provider 5xx, a timeout, a lost connection."""


class LLMRateLimitError(LLMTransientError):
    """The provider answered 429. `retry_after` is in seconds, when it said so."""

    def __init__(self, message: str, retry_after: float | None = None):
        super().__init__(message)
        self.retry_after = retry_after


class LLMOutputError(LLMError):
    """The model answered, but not in the requested shape.

    The tokens were spent anyway, so they are kept for the job's accounting.
    """

    def __init__(self, message: str, input_tokens: int = 0, output_tokens: int = 0):
        super().__init__(message)
        self.input_tokens = input_tokens
        self.output_tokens = output_tokens


@dataclass(frozen=True, slots=True)
class LLMResult[T: BaseModel]:
    parsed: T
    input_tokens: int
    output_tokens: int


class LLMClient(Protocol):
    async def generate_structured[T: BaseModel](
        self, *, system: str, user: str, schema: type[T]
    ) -> LLMResult[T]:
        """Ask the model for an answer shaped like `schema`.

        `system` holds our instructions and `user` holds the (untrusted) data,
        so project text can never be mistaken for instructions.

        Raises LLMRateLimitError, LLMTransientError, LLMOutputError or LLMError.
        """
        ...
