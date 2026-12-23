import pytest

from app.ai import factory
from app.ai.langchain_client import LangChainLLM
from app.ai.llm import LLMConfigError
from tests.ai.helpers import make_settings


def test_groq_is_the_default_provider():
    llm = factory.create_provider_llm(make_settings())

    assert type(llm._model).__name__ == "ChatGroq"
    assert isinstance(llm, LangChainLLM)


def test_google_is_chosen_by_the_setting():
    llm = factory.create_provider_llm(make_settings(llm_provider="google"))

    assert type(llm._model).__name__ == "ChatGoogleGenerativeAI"


def test_groq_asks_for_a_strict_json_schema_by_default():
    llm = factory.create_provider_llm(make_settings())

    assert llm._structured_options == {"method": "json_schema", "strict": True}


def test_the_groq_structured_method_comes_from_the_settings():
    llm = factory.create_provider_llm(
        make_settings(groq_structured_method="function_calling")
    )

    assert llm._structured_options == {"method": "function_calling"}


@pytest.mark.parametrize(
    ("overrides", "missing"),
    [
        ({"groq_api_key": None}, "GROQ_API_KEY"),
        ({"groq_model": None}, "GROQ_MODEL"),
        ({"llm_provider": "google", "google_ai_api_key": None}, "GOOGLE_AI_API_KEY"),
        ({"llm_provider": "google", "google_model": None}, "GOOGLE_MODEL"),
    ],
)
def test_a_missing_setting_of_the_chosen_provider_is_named(overrides, missing):
    with pytest.raises(LLMConfigError, match=missing):
        factory.create_llm(make_settings(**overrides))


def test_the_other_providers_settings_are_not_needed():
    groq_only = make_settings(google_ai_api_key=None, google_model=None)
    google_only = make_settings(
        llm_provider="google", groq_api_key=None, groq_model=None
    )

    factory.create_llm(groq_only)
    factory.create_llm(google_only)


def test_only_the_chosen_providers_sdk_is_loaded():
    import subprocess
    import sys

    code = (
        "import sys;"
        "from tests.ai.helpers import make_settings;"
        "from app.ai.factory import create_llm;"
        "create_llm(make_settings());"
        "print('google.genai' in sys.modules, 'groq' in sys.modules)"
    )
    out = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, check=True
    ).stdout.strip()

    assert out == "False True"


def test_the_model_a_job_gets_retries_failures_that_may_pass():
    from app.ai.retry import RetryingLLM

    llm = factory.create_llm(
        make_settings(llm_max_attempts=5, llm_max_wait_seconds=12.5)
    )

    assert isinstance(llm, RetryingLLM)
    assert type(llm.inner._model).__name__ == "ChatGroq"
    assert (llm._max_attempts, llm._max_wait) == (5, 12.5)


def test_every_job_gets_its_own_waiting_budget():
    first = factory.create_llm(make_settings())
    second = factory.create_llm(make_settings())

    assert first is not second
