"""What each process may load. The API never talks to a model, so it must not pay
for the LLM libraries (memory and start-up time): only the worker loads them."""

import subprocess
import sys

LLM_LIBRARIES = ["langgraph", "langchain_groq", "langchain_google_genai", "groq"]


def modules_loaded_by(import_statement: str) -> set[str]:
    code = (
        "import sys; "
        f"{import_statement}; "
        f"print(' '.join(m for m in {LLM_LIBRARIES!r} if m in sys.modules or "
        f"any(k.startswith(m + '.') for k in sys.modules)))"
    )
    out = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, check=True
    ).stdout
    return set(out.split())


def test_the_api_process_loads_no_llm_library():
    assert modules_loaded_by("import app.main") == set()


def test_the_worker_process_does_load_the_graph_library():
    # Guards the test above: if it stopped detecting libraries, it would pass forever.
    # A provider's SDK is loaded later, when the first job creates its model.
    assert "langgraph" in modules_loaded_by("import app.jobs.tasks")
