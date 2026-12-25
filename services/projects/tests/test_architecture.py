"""Import direction between layers: api -> services -> repositories -> db.

If this test fails, a lower layer started to depend on a higher one.
"""

import ast
from pathlib import Path

APP = Path(__file__).resolve().parent.parent / "app"

# layer -> layers it may import from (itself is always allowed)
ALLOWED = {
    "core": set(),
    "db": {"core"},
    "domain": {"db"},
    "repositories": {"db", "domain", "core"},
    "schemas": {"db", "domain"},
    "services": {"repositories", "schemas", "domain", "db", "core", "storage"},
    "jobs": {"core", "db", "repositories", "storage", "domain", "realtime", "ai"},
    "ai": {"schemas", "db", "core"},
    "realtime": {"core"},
    "storage": {"core"},
}
UNRESTRICTED = {"api", "main"}  # the composition root may import everything


def _layer(path: Path) -> str:
    parts = path.relative_to(APP).parts
    return parts[0] if len(parts) > 1 else path.stem  # app/main.py -> "main"


def _imported_layers(path: Path) -> set[str]:
    layers = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        modules = []
        if isinstance(node, ast.ImportFrom) and node.module:
            modules.append(node.module)
        elif isinstance(node, ast.Import):
            modules.extend(alias.name for alias in node.names)
        for module in modules:
            parts = module.split(".")
            if parts[0] == "app" and len(parts) > 1:
                layers.add(parts[1])
    return layers


def test_layers_only_import_downwards():
    violations = []
    for path in APP.rglob("*.py"):
        own = _layer(path)
        if own in UNRESTRICTED or own == "__init__":
            continue
        forbidden = _imported_layers(path) - ALLOWED[own] - {own}
        for layer in sorted(forbidden):
            violations.append(f"{path.relative_to(APP)} ({own}) imports from '{layer}'")

    assert not violations, "Layer violations:\n" + "\n".join(violations)
