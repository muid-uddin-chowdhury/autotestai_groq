"""
parser.py - Recursively parse a Python project and extract all functions/methods.
"""

import ast
import os
import textwrap
from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class FunctionInfo:
    name: str
    qualified_name: str
    module: str
    file_path: str
    lineno: int
    source: str
    args: List[str] = field(default_factory=list)
    defaults: List[str] = field(default_factory=list)
    return_annotation: Optional[str] = None
    docstring: Optional[str] = None
    class_name: Optional[str] = None
    decorators: List[str] = field(default_factory=list)


# Directories to skip during project walk
SKIP_DIRS = {
    "__pycache__", ".git", ".tox", ".mypy_cache", ".pytest_cache",
    "node_modules", "dist", "build", "venv", ".venv", "env",
    "site-packages", "autotestai_output",
}

SKIP_FILES = {"setup.py", "conftest.py"}


def _annotation_to_str(node):
    if node is None:
        return None
    try:
        return ast.unparse(node)
    except Exception:
        return None


def _extract_functions(tree, source_lines, file_path, module_name):
    results = []

    def _process(node, class_name=None):
        arg_names = [a.arg for a in node.args.args]
        defaults_raw = node.args.defaults
        n_no_default = len(arg_names) - len(defaults_raw)
        defaults = [""] * n_no_default + [ast.unparse(d) for d in defaults_raw]

        decorators = []
        for dec in node.decorator_list:
            try:
                decorators.append(ast.unparse(dec))
            except Exception:
                pass

        start = node.lineno - 1
        end = node.end_lineno
        source = textwrap.dedent("".join(source_lines[start:end]))
        docstring = ast.get_docstring(node)

        qualified = (
            f"{module_name}.{class_name}.{node.name}"
            if class_name else
            f"{module_name}.{node.name}"
        )

        results.append(FunctionInfo(
            name=node.name,
            qualified_name=qualified,
            module=module_name,
            file_path=file_path,
            lineno=node.lineno,
            source=source,
            args=arg_names,
            defaults=defaults,
            return_annotation=_annotation_to_str(node.returns),
            docstring=docstring,
            class_name=class_name,
            decorators=decorators,
        ))

    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef):
            for item in node.body:
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    _process(item, class_name=node.name)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            _process(node, class_name=None)

    # Deduplicate (class methods appear twice from ast.walk)
    seen = set()
    unique = []
    for fn in results:
        key = (fn.file_path, fn.lineno, fn.name)
        if key not in seen:
            seen.add(key)
            unique.append(fn)
    return unique


def parse_project(project_path: str) -> List[FunctionInfo]:
    """
    Recursively walk project_path, parse every .py file,
    and return FunctionInfo for every function/method found.
    """
    project_path = os.path.abspath(project_path)
    all_functions = []

    for dirpath, dirnames, filenames in os.walk(project_path):
        # Prune skipped directories
        dirnames[:] = [
            d for d in dirnames
            if d not in SKIP_DIRS and not d.startswith(".")
        ]

        for filename in filenames:
            if not filename.endswith(".py") or filename in SKIP_FILES:
                continue

            file_path = os.path.join(dirpath, filename)
            rel = os.path.relpath(file_path, project_path)
            module_name = rel.replace(os.sep, ".").removesuffix(".py")

            try:
                with open(file_path, "r", encoding="utf-8", errors="replace") as fh:
                    source_text = fh.read()
                    source_lines = source_text.splitlines(keepends=True)
                tree = ast.parse(source_text, filename=file_path)
                all_functions.extend(
                    _extract_functions(tree, source_lines, file_path, module_name)
                )
            except SyntaxError as exc:
                print(f"[parser] SyntaxError in {file_path}: {exc}")
            except Exception as exc:
                print(f"[parser] Skipping {file_path}: {exc}")

    return all_functions


if __name__ == "__main__":
    import sys
    path = sys.argv[1] if len(sys.argv) > 1 else "."
    fns = parse_project(path)
    print(f"\nFound {len(fns)} function(s) in '{path}'\n")
    for fn in fns:
        print(f"  [{fn.module}] {fn.qualified_name} (line {fn.lineno})")
