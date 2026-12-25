"""Recognize feature markers shared by the Core exporter and custom builder."""

from __future__ import annotations

import ast
import re
from itertools import pairwise

FEATURE_MARKER = re.compile(
    r"[ \t]*#[ \t]*feature:[ \t]*(?P<inverse>!)?(?P<owner>[A-Za-z_][A-Za-z0-9_]*)[ \t]*(?=\r?$)",
    re.MULTILINE,
)


def fallback_statements(tree: ast.Module, lines: list[str]) -> list[ast.stmt]:
    """Find inverse-marked statements that follow a return marked for the same owner."""
    pending = {
        number: marker["owner"]
        for number, line in enumerate(lines, 1)
        if (marker := FEATURE_MARKER.search(line)) and marker["inverse"]
    }
    if not pending:
        return []

    statements: list[ast.stmt] = []
    for node in ast.walk(tree):
        for _, suite in ast.iter_fields(node):
            if not isinstance(suite, list):
                continue
            for previous, statement in pairwise(suite):
                if not isinstance(previous, ast.Return) or not isinstance(statement, ast.stmt):
                    continue
                if (owner := pending.get(statement.lineno)) is None:
                    continue
                marker = FEATURE_MARKER.search(lines[previous.lineno - 1])
                if marker and not marker["inverse"] and marker["owner"] == owner:
                    statements.append(statement)
                    del pending[statement.lineno]

    if pending:
        number = min(pending)
        owner = pending[number]
        raise ValueError(
            f"{number}: `# feature: !{owner}` must follow a return marked `# feature: {owner}` in the same block"
        )
    return statements


def source_span(node: ast.stmt | ast.expr) -> tuple[int, int]:
    """Return the first and last line, including any decorators."""
    first = min([node.lineno, *(decorator.lineno for decorator in getattr(node, "decorator_list", ()))])
    return first, node.end_lineno or node.lineno
