"""A rough token count, for deciding up front whether a text fits a model's budget."""

import math


def estimate_tokens(text: str) -> int:
    """A deliberately high estimate of how many tokens `text` costs a model.

    No tokenizer is bundled: the real ones are model-specific and some download
    their data at run time. Latin letters and JSON punctuation cost roughly one
    token per 3-4 characters, and Cyrillic and other scripts roughly one per
    1.5-2, so the estimate assumes the worse end of both. It leans high on
    purpose: a budget that errs on the safe side refuses a borderline project
    instead of failing at the provider. The real count comes back with every
    answer (job.tokens) and is the way to tune these two numbers.
    """
    ascii_chars = sum(1 for char in text if ord(char) < 128)
    other_chars = len(text) - ascii_chars
    return math.ceil(ascii_chars / 3 + other_chars / 1.5)
