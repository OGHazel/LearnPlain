"""Prüft die Schichtregeln automatisch, damit die MVC-Struktur nicht schleichend verwässert.

Regeln (Details in ARCHITECTURE.md):
  models/       importieren keine services, controllers oder schemas
  schemas/      importieren keine models und keine services
  controllers/  greifen nie auf die Datenbank zu: keine models, kein django.db
  services/     nutzen eigene models; andere Module nur über deren services
  alles außer services/, admin.py, migrations/ fasst keine models anderer Module an
"""

import ast
from pathlib import Path

import pytest

APPS = Path(__file__).resolve().parent.parent / "apps"


def imports(path: Path) -> list[str]:
    """Alle importierten Module als absolute Namen (apps.x.y)."""
    pkg = ".".join(path.relative_to(APPS.parent).with_suffix("").parts[:-1])
    out = []
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            out += [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom):
            base = node.module or ""
            if node.level:
                parts = pkg.split(".")
                base = ".".join(parts[: len(parts) - node.level + 1] + ([base] if base else []))
            out += [base] + [f"{base}.{a.name}" for a in node.names]
    return out


def files():
    for p in sorted(APPS.rglob("*.py")):
        rel = p.relative_to(APPS).parts
        if "migrations" in rel or len(rel) < 2:
            continue
        yield rel[0], (rel[1] if len(rel) > 2 else rel[1].removesuffix(".py")), p


def layer_of(name: str):
    parts = name.split(".")
    if len(parts) >= 3 and parts[0] == "apps":
        return parts[1], parts[2]
    return None, None


CASES = list(files())


@pytest.mark.parametrize("module,layer,path", CASES, ids=[str(p.relative_to(APPS)) for _, _, p in CASES])
def test_layer_rules(module, layer, path):
    problems = []
    for imp in imports(path):
        mod, lay = layer_of(imp)
        if layer == "models" and lay in ("services", "controllers", "schemas"):
            problems.append(f"Model importiert {imp}")
        if layer == "schemas" and lay in ("models", "services"):
            problems.append(f"Schema importiert {imp}")
        if layer == "controllers" and (lay == "models" or imp.startswith("django.db")):
            problems.append(f"Controller greift auf die Datenbank zu: {imp}")
        if mod and mod != module and lay == "models" and layer not in ("models",):
            problems.append(f"fremde Models statt Services: {imp}")
        if layer == "services" and mod and mod != module and lay not in ("services", None):
            problems.append(f"Service nutzt fremdes Modul nicht über dessen Services: {imp}")
    assert not problems, f"{path.relative_to(APPS)}: " + "; ".join(problems)


def test_every_module_has_all_layers():
    for mod in sorted(p.name for p in APPS.iterdir() if (p / "apps.py").exists()):
        for layer in ("models", "schemas", "services", "controllers"):
            assert (APPS / mod / layer / "__init__.py").exists(), f"{mod}/{layer} fehlt"
