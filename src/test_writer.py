"""
test_writer.py - Write generated test cases to a structured test folder.

Output layout:
  tests/
    conftest.py
    whitebox/
      test_statement_<module>.py
      test_condition_<module>.py
      test_block_<module>.py
      test_path_<module>.py
    blackbox/
      test_bva_<module>.py
      test_ecp_<module>.py
      test_mutation_<module>.py
"""

import os
import re
import textwrap
from collections import defaultdict
from typing import Dict, List

from whitebox_generator import TestCase


COVERAGE_TO_DIR = {
    "statement": "whitebox",
    "condition": "whitebox",
    "block":     "whitebox",
    "path":      "whitebox",
    "bva":       "blackbox",
    "ecp":       "blackbox",
    "mutation":  "blackbox",
}

_CONFTEST = '''\
"""conftest.py - AutoTestAI shared pytest configuration."""
import sys
import os

_PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

import pytest

@pytest.fixture
def tmp_file(tmp_path):
    return tmp_path / "test_file.txt"
'''


def _safe_id(s: str) -> str:
    s = re.sub(r"[^a-zA-Z0-9_]", "_", s)
    s = re.sub(r"_+", "_", s).strip("_")
    return s or "unknown"


def _module_slug(qualified_name: str) -> str:
    parts = qualified_name.split(".")
    return _safe_id(parts[0]) if parts else "unknown"


def _write_test_file(filepath, coverage_type, module_slug, cases, project_path):
    header = f'''\
"""
AutoTestAI - Generated Tests
Coverage : {coverage_type}
Module   : {module_slug}
"""

import pytest
import sys
import os

_PROJECT_ROOT = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "..", "..")
)
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

'''
    body_lines = [header]
    seen_names = set()

    for case in cases:
        base = case.test_name if case.test_name.startswith("test_") else f"test_{case.test_name}"
        name = base
        counter = 2
        while name in seen_names:
            name = f"{base}_{counter}"
            counter += 1
        seen_names.add(name)

        code = case.test_code.strip()
        if not code.startswith("def "):
            code = f"def {name}():\n" + textwrap.indent(code, "    ")
        else:
            code = re.sub(r"^def\s+\w+\s*\(", f"def {name}(", code, count=1)

        body_lines.append(f"# {case.description}\n")
        body_lines.append(code)
        body_lines.append("\n\n")

    with open(filepath, "w", encoding="utf-8") as fh:
        fh.writelines(body_lines)


def write_test_folder(test_cases: List[TestCase], output_dir: str,
                      project_path: str) -> Dict[str, str]:
    """Write all test cases to a structured test folder."""
    tests_root   = os.path.join(output_dir, "tests")
    whitebox_dir = os.path.join(tests_root, "whitebox")
    blackbox_dir = os.path.join(tests_root, "blackbox")

    for d in [tests_root, whitebox_dir, blackbox_dir]:
        os.makedirs(d, exist_ok=True)
        init = os.path.join(d, "__init__.py")
        if not os.path.exists(init):
            open(init, "w", encoding="utf-8").close()

    # Write conftest.py
    with open(os.path.join(tests_root, "conftest.py"), "w", encoding="utf-8") as fh:
        fh.write(_CONFTEST)

    # Group by (coverage_type, module_slug)
    groups = defaultdict(list)
    for case in test_cases:
        slug = _module_slug(case.qualified_name)
        groups[(case.coverage_type, slug)].append(case)

    written = {}
    for (coverage_type, module_slug), cases in groups.items():
        subdir   = COVERAGE_TO_DIR.get(coverage_type, "misc")
        abs_subdir = os.path.join(tests_root, subdir)
        os.makedirs(abs_subdir, exist_ok=True)

        filename = f"test_{coverage_type}_{module_slug}.py"
        abs_path = os.path.join(abs_subdir, filename)
        rel_path = os.path.relpath(abs_path, output_dir)

        _write_test_file(abs_path, coverage_type, module_slug, cases, project_path)
        written[rel_path] = abs_path
        print(f"  [writer] Wrote {rel_path}  ({len(cases)} tests)")

    # Summary file
    _write_summary(os.path.join(tests_root, "SUMMARY.md"), test_cases, written)
    written["tests/SUMMARY.md"] = os.path.join(tests_root, "SUMMARY.md")

    return written


def _write_summary(path, cases, files):
    from collections import Counter
    counts = Counter(c.coverage_type for c in cases)
    lines = [
        "# AutoTestAI - Test Generation Summary\n\n",
        f"**Total tests generated:** {len(cases)}\n\n",
        "## By Coverage Type\n\n",
        "| Coverage Type | Tests |\n",
        "|---|---|\n",
    ]
    for ctype, n in sorted(counts.items()):
        lines.append(f"| {ctype} | {n} |\n")
    lines += ["\n## Files Written\n\n"]
    for rel in sorted(files.keys()):
        lines.append(f"- `{rel}`\n")
    with open(path, "w", encoding="utf-8") as fh:
        fh.writelines(lines)
