"""Check the layering rules from AGENTS.md by scanning import statements.

The simulator core (`rvcoh/`) must stay free of UI and plotting libraries so it
can run headless in tests and experiments.
"""

import ast
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
FORBIDDEN_IN_RVCOH = {"ui", "pygame", "matplotlib", "multiprocessing"}


def imported_top_level_modules(source_file):
    """Return the top-level module names imported by one Python file."""
    tree = ast.parse(source_file.read_text(encoding="utf-8"))
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                names.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            names.add(node.module.split(".")[0])
    return names


RVCOH_FILES = sorted((ROOT / "rvcoh").rglob("*.py"))


@pytest.mark.parametrize("source_file", RVCOH_FILES, ids=lambda p: p.name)
def test_rvcoh_does_not_import_ui_or_plotting(source_file):
    bad = imported_top_level_modules(source_file) & FORBIDDEN_IN_RVCOH
    assert not bad, f"{source_file.relative_to(ROOT)} imports {sorted(bad)}"


def test_packages_import():
    import rvcoh  # noqa: F401
    import ui  # noqa: F401
