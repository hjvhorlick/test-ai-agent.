"""Static checks for AI-generated, user-installed single-file plugins.

This is a guardrail, not an OS sandbox. Skills stay OFF until a person enables
one in Plugins, and only a deliberately small import/API surface is accepted.
"""
from __future__ import annotations

import ast
import json
import re
from typing import Any

MAX_SOURCE_CHARS = 40_000
_NAME_RE = re.compile(r"^custom_[a-zA-Z0-9_]{1,56}$")
_ALLOWED_IMPORTS = {
    "base64", "collections", "datetime", "decimal", "fractions", "functools",
    "hashlib", "html", "itertools", "json", "math", "re", "statistics",
    "string", "textwrap", "time", "typing", "urllib", "xml",
}
_FORBIDDEN_CALLS = {
    "__import__", "breakpoint", "compile", "delattr", "eval", "exec",
    "getattr", "globals", "input", "locals", "open", "setattr", "vars",
}


def validate_skill_source(source: str, expected_name: str | None = None) -> tuple[dict[str, Any] | None, str]:
    """Validate plugin shape and reject risky imports/module-load behavior.

    Generated Python is not treated as safe merely because it parses. Custom
    plugins must be a single file, have literal metadata and a ``run`` function;
    imports and module-level statements are tightly constrained. Handler code
    remains ordinary Python and should only be enabled after review.
    """
    if not isinstance(source, str) or not source.strip():
        return None, "The generated skill is empty."
    if len(source) > MAX_SOURCE_CHARS:
        return None, f"The generated skill is too large (limit {MAX_SOURCE_CHARS} characters)."
    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        return None, f"Python syntax error on line {exc.lineno}: {exc.msg}"

    metadata_node = None
    functions: set[str] = set()
    for node in tree.body:
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
            continue  # module docstring
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            names = [a.name for a in node.names] if isinstance(node, ast.Import) else [node.module or ""]
            for dotted in names:
                root = dotted.split(".", 1)[0]
                if root not in _ALLOWED_IMPORTS:
                    return None, f"Import '{dotted}' is not allowed in generated skills."
            if isinstance(node, ast.ImportFrom) and node.level:
                return None, "Relative imports are not allowed; skills must be self-contained."
            continue
        if isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            value = node.value
            if value is None:
                return None, "Module-level declarations must use literal values."
            try:
                literal = ast.literal_eval(value)
            except Exception:
                return None, "Module-level assignments must be literal values (no startup code)."
            if any(not isinstance(t, ast.Name) for t in targets):
                return None, "Only simple named constants are allowed at module scope."
            if any(t.id == "PLUGIN" for t in targets):
                metadata_node = literal
            continue
        if isinstance(node, ast.FunctionDef):
            if node.name.startswith("__"):
                return None, "Dunder function names are not allowed in generated skills."
            if node.decorator_list:
                return None, "Decorators are not allowed in generated skills."
            annotations = [node.returns] + [arg.annotation for arg in node.args.args + node.args.posonlyargs + node.args.kwonlyargs]
            if any(isinstance(child, ast.Call) for annotation in annotations if annotation is not None
                   for child in ast.walk(annotation)):
                return None, "Function annotations must not execute code."
            for default in node.args.defaults + [x for x in node.args.kw_defaults if x is not None]:
                try:
                    ast.literal_eval(default)
                except Exception:
                    return None, "Function defaults must be literal values."
            functions.add(node.name)
            continue
        return None, f"Top-level {type(node).__name__} statements are not allowed."

    if not isinstance(metadata_node, dict):
        return None, "Missing literal PLUGIN metadata dictionary."
    name = metadata_node.get("name")
    if not isinstance(name, str) or not _NAME_RE.fullmatch(name):
        return None, "Plugin name must start with 'custom_' and contain only letters, digits, and underscores."
    if expected_name and name != expected_name:
        return None, "The plugin name must match its filename."
    if not isinstance(metadata_node.get("description"), str) or not metadata_node["description"].strip():
        return None, "PLUGIN.description must be a non-empty string."
    params = metadata_node.get("parameters")
    if not isinstance(params, dict) or params.get("type") != "OBJECT" or not isinstance(params.get("properties", {}), dict):
        return None, "PLUGIN.parameters must be an object schema with a properties dictionary."
    if "run" not in functions:
        return None, "The skill must define a run(parameters, ...) function."
    try:
        json.dumps(metadata_node)
    except (TypeError, ValueError):
        return None, "PLUGIN metadata must contain JSON-compatible values."

    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in _FORBIDDEN_CALLS:
            return None, f"Use of '{node.func.id}' is not allowed in generated skills."
        if isinstance(node, ast.Attribute) and node.attr.startswith("__"):
            return None, "Dunder attribute access is not allowed in generated skills."
        if isinstance(node, ast.Name) and node.id.startswith("__"):
            return None, "Dunder names are not allowed in generated skills."
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            names = [a.name for a in node.names] if isinstance(node, ast.Import) else [node.module or ""]
            if any(n.split(".", 1)[0] not in _ALLOWED_IMPORTS for n in names):
                return None, "A function imports a module that is not allowed in generated skills."
            if isinstance(node, ast.ImportFrom) and node.level:
                return None, "Relative imports are not allowed; skills must be self-contained."
        if isinstance(node, ast.While):
            return None, "Unbounded while-loops are not allowed in generated skills."
        if isinstance(node, (ast.Global, ast.Nonlocal, ast.ClassDef, ast.AsyncFunctionDef)):
            return None, f"{type(node).__name__} is not allowed in generated skills."
    return metadata_node, ""
