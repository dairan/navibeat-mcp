"""Enforces the dependency rule: inner layers never import outer ones."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parent.parent / "src" / "navibeat_mcp"

# layer -> top-level modules it must NOT import
FORBIDDEN: dict[str, set[str]] = {
    "domain": {
        "navibeat_mcp.ports",
        "navibeat_mcp.infrastructure",
        "navibeat_mcp.application",
        "navibeat_mcp.interface",
        "mcp",
        "subprocess",
        "os",
        "sys",
        "shutil",
        "pathlib",
        "socket",
    },
    "ports": {
        "navibeat_mcp.infrastructure",
        "navibeat_mcp.application",
        "navibeat_mcp.interface",
        "mcp",
        "subprocess",
    },
    "infrastructure": {"navibeat_mcp.application", "navibeat_mcp.interface", "mcp"},
    "application": {
        "navibeat_mcp.infrastructure",
        "navibeat_mcp.interface",
        "mcp",
        "subprocess",
        "shutil",
        "os",
        "sys",
    },
}


def imports(path: Path) -> set[str]:
    found: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            found.add(node.module)
            found.update(f"{node.module}.{alias.name}" for alias in node.names)
    return found


def violates(imported: str, banned: set[str]) -> bool:
    return any(imported == b or imported.startswith(b + ".") for b in banned)


@pytest.mark.parametrize("layer", sorted(FORBIDDEN))
def test_layer_respects_boundaries(layer: str) -> None:
    for path in (SRC / layer).rglob("*.py"):
        bad = [i for i in imports(path) if violates(i, FORBIDDEN[layer])]
        assert not bad, f"{path.relative_to(SRC)} imports {bad}"


def test_subprocess_only_in_infrastructure() -> None:
    for path in SRC.rglob("*.py"):
        if "infrastructure" in path.parts:
            continue
        assert "subprocess" not in imports(path), path.name
        assert "shell=True" not in path.read_text(), path.name
