"""A module may only import modules below it, so the domains cannot grow back together."""

import ast
from pathlib import Path

MODULES = Path(__file__).resolve().parents[1] / "app" / "modules"
LAYERS = [{"identity"}, {"audit"}, {"customers"}, {"care"}, {"sales"}, {"analytics", "assistant"}]
RANK = {name: i for i, layer in enumerate(LAYERS) for name in layer}


def test_modules_import_only_lower_layers():
    bad = []
    for path in MODULES.rglob("*.py"):
        own = path.relative_to(MODULES).parts[0]
        if own == "__init__.py":
            continue
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.ImportFrom):
                names = [node.module or ""]
            elif isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            else:
                continue
            for name in names:
                parts = name.split(".")
                if name == "main" or parts[0] == "routers" or name == "services.c360_service":
                    bad.append(f"{path.name}: {name}")
                if parts[:2] == ["app", "modules"] and parts[2] != own and RANK[parts[2]] >= RANK[own]:
                    bad.append(f"{path.name}: {name}")
    assert not bad, bad
