"""Recognize feature markers shared by the Core exporter and custom builder."""

from __future__ import annotations

import ast
import re
from itertools import pairwise

FEATURE_MARKER = re.compile(
    r"[ \t]*#[ \t]*feature:[ \t]*(?P<inverse>!)?(?P<owner>[A-Za-z_][A-Za-z0-9_]*)[ \t]*(?=\r?$)",
    re.MULTILINE,
)


def _is_return(statement: ast.stmt, lines: list[str], *, owner: str | None = None) -> bool:
    """Check for a plain return or one marked for the specified owner."""
    if not isinstance(statement, ast.Return):
        return False
    marker = FEATURE_MARKER.search(lines[statement.lineno - 1])
    if owner is None:
        return marker is None
    return marker is not None and not marker["inverse"] and marker["owner"] == owner


def _is_suggestion(statement: ast.stmt, following: ast.stmt) -> bool:
    """Check for an ``if`` without ``else`` that only sets attributes of the name ``following`` returns.

    Cutting such a statement changes nothing but those attributes, so a marker on it cannot drop
    control flow, a call or an await, or state on ``self``; any other statement before a plain
    return is live code and is refused.
    """
    if not isinstance(statement, ast.If) or statement.orelse:
        return False
    if not isinstance(following, ast.Return) or not isinstance(following.value, ast.Name):
        return False
    name = following.value.id
    if name == "self" or any(isinstance(node, (ast.Call, ast.Await)) for node in ast.walk(statement)):
        return False
    return all(
        isinstance(item, ast.Assign)
        and all(
            isinstance(target, ast.Attribute) and isinstance(target.value, ast.Name) and target.value.id == name
            for target in item.targets
        )
        for item in statement.body
    )


def fallback_statements(tree: ast.Module, lines: list[str]) -> list[ast.stmt]:
    """Find inverse-marked statements adjacent to an eligible return in the same suite."""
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
            for previous, following in pairwise(suite):
                if not isinstance(previous, ast.stmt) or not isinstance(following, ast.stmt):
                    continue
                if previous.lineno in pending and _is_return(following, lines) and _is_suggestion(previous, following):
                    statements.append(previous)
                    del pending[previous.lineno]
                if (owner := pending.get(following.lineno)) is not None and _is_return(previous, lines, owner=owner):
                    statements.append(following)
                    del pending[following.lineno]

    if pending:
        number = min(pending)
        owner = pending[number]
        raise ValueError(
            f"{number}: `# feature: !{owner}` must follow a return marked `# feature: {owner}`"
            " or be an attribute-only `if` directly before a plain return of that name in the same block"
        )
    return statements


def source_span(node: ast.stmt | ast.expr) -> tuple[int, int]:
    """Return the first and last line, including any decorators."""
    first = min([node.lineno, *(decorator.lineno for decorator in getattr(node, "decorator_list", ()))])
    return first, node.end_lineno or node.lineno
