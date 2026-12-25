"""Recognize feature markers shared by the Core exporter and custom builder."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import ast

FEATURE_MARKER = re.compile(
    r"[ \t]*#[ \t]*feature:[ \t]*(?P<inverse>!)?(?P<owner>[A-Za-z_][A-Za-z0-9_]*)[ \t]*(?=\r?$)",
    re.MULTILINE,
)


def source_span(node: ast.stmt | ast.expr) -> tuple[int, int]:
    """Return the first and last line, including any decorators."""
    first = min([node.lineno, *(decorator.lineno for decorator in getattr(node, "decorator_list", ()))])
    return first, node.end_lineno or node.lineno
