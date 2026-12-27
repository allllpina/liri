"""A rough token count, for deciding up front whether a text fits a model's budget."""

import math

# Measured once on gpt-oss-20b: an English requirements list cost about 0.72 of
# the estimate made with 3 characters per token. 4 still leaves a margin.
ASCII_CHARS_PER_TOKEN = 4
# Not measured yet, so it stays on the safe side.
OTHER_CHARS_PER_TOKEN = 1.5


def estimate_tokens(text: str) -> int:
    """A deliberately high estimate of how many tokens `text` costs a model.

    No tokenizer is bundled: the real ones are model-specific and some download
    their data at run time. It leans high on purpose: a budget that errs on the
    safe side refuses a borderline text instead of failing at the provider. The
    real count comes back with every answer (job.tokens) and is the way to tune
    the two numbers above.
    """
    ascii_chars = sum(1 for char in text if ord(char) < 128)
    other_chars = len(text) - ascii_chars
    return math.ceil(
        ascii_chars / ASCII_CHARS_PER_TOKEN + other_chars / OTHER_CHARS_PER_TOKEN
    )
