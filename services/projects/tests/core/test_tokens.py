from app.core.tokens import estimate_tokens


def test_an_empty_text_costs_nothing():
    assert estimate_tokens("") == 0


def test_the_estimate_grows_with_the_text():
    assert estimate_tokens("a" * 300) > estimate_tokens("a" * 30) > 0


def test_cyrillic_costs_more_than_latin_of_the_same_length():
    assert estimate_tokens("я" * 90) > estimate_tokens("a" * 90)


def test_the_estimate_is_not_below_a_typical_real_count():
    # English prose is about 4 characters per token in practice, and a cautious
    # estimate must not say "fewer tokens" than that.
    text = "Write the quarterly report and send it to the finance team. " * 20
    assert estimate_tokens(text) >= len(text) / 4


def test_the_estimate_is_a_whole_number():
    assert isinstance(estimate_tokens("hello мир"), int)
