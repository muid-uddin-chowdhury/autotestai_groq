"""
whitebox_generator.py - Generate whitebox test cases using LLM.

Coverage criteria:
  1. Statement Coverage  (required)
  2. Condition Coverage  (required)
  3. Block Coverage      (bonus +10%)
  4. Path Coverage       (bonus +10%)
"""

from dataclasses import dataclass, field
from typing import List

from spec_associator import AssociatedFunction
import llm_client


@dataclass
class TestCase:
    test_name: str
    function_name: str
    qualified_name: str
    coverage_type: str
    description: str
    test_code: str
    expected_result: str = ""
    inputs: dict = field(default_factory=dict)


_SYSTEM = """\
You are an expert Python tester writing pytest test functions.
Rules:
1. Each test must start with 'def test_'.
2. Use plain assert statements only.
3. Add this at the top of each test function body:
   import sys, os
   sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..')))
4. Use pytest.raises() for exception paths.
5. One scenario per test function.
6. Respond ONLY with a JSON array. No markdown, no prose.
"""


def _context(af: AssociatedFunction) -> str:
    fn = af.info
    spec = af.spec
    lines = [
        f"Function: {fn.name}",
        f"Qualified: {fn.qualified_name}",
        f"Module: {fn.module}",
        f"File: {fn.file_path}",
        f"Args: {fn.args}",
        f"Returns: {fn.return_annotation or 'unknown'}",
        f"Docstring: {fn.docstring or 'none'}",
        "",
        "Source:",
        "```python",
        fn.source[:2000],
        "```",
    ]
    if spec:
        lines += [
            "",
            "Specification:",
            f"  Description: {spec.description}",
            f"  Inputs: {spec.inputs}",
            f"  Outputs: {spec.outputs}",
            f"  Constraints: {spec.constraints}",
            f"  Examples: {spec.examples}",
            f"  Raises: {spec.raises}",
        ]
    return "\n".join(lines)


def _parse_response(raw, coverage_type, af) -> List[TestCase]:
    cases = []
    if not isinstance(raw, list):
        return cases
    for item in raw:
        if not isinstance(item, dict):
            continue
        code = item.get("test_code", "").strip()
        if not code:
            continue
        cases.append(TestCase(
            test_name=item.get("test_name", f"test_{af.info.name}"),
            function_name=af.info.name,
            qualified_name=af.info.qualified_name,
            coverage_type=coverage_type,
            description=item.get("description", ""),
            test_code=code,
            expected_result=item.get("expected_result", ""),
            inputs=item.get("inputs", {}),
        ))
    return cases


# ── Statement Coverage ─────────────────────────────────────────────────────────

_STATEMENT_PROMPT = """\
## Function Under Test
{context}

## Task: Statement Coverage Tests
Generate pytest tests so EVERY statement is executed at least once.
Cover all branches: if/elif/else, try/except, loops, early returns.

Return a JSON array. Each element:
  "test_name"      : unique name starting with test_
  "description"    : which statements this covers
  "inputs"         : dict of arg name to value
  "expected_result": expected outcome
  "test_code"      : complete pytest function as a string

Generate 2 to 6 tests.
"""

def gen_statement_coverage(af, verbose=False):
    if verbose:
        print(f"    [whitebox] Statement coverage for {af.info.name}...")
    try:
        raw = llm_client.call_json(_STATEMENT_PROMPT.format(context=_context(af)), system=_SYSTEM)
        return _parse_response(raw, "statement", af)
    except Exception as exc:
        print(f"    [whitebox] Statement gen failed for {af.info.name}: {exc}")
        return []


# ── Condition Coverage ─────────────────────────────────────────────────────────

_CONDITION_PROMPT = """\
## Function Under Test
{context}

## Task: Condition Coverage Tests
Generate pytest tests so each BOOLEAN CONDITION evaluates both True and False.
For every if/while/assert condition: one test where it is True, one where False.

Return a JSON array. Each element:
  "test_name"      : unique name starting with test_
  "description"    : which condition and which truth value
  "inputs"         : dict of arg name to value
  "expected_result": expected outcome
  "test_code"      : complete pytest function as a string

Generate 2 to 8 tests.
"""

def gen_condition_coverage(af, verbose=False):
    if verbose:
        print(f"    [whitebox] Condition coverage for {af.info.name}...")
    try:
        raw = llm_client.call_json(_CONDITION_PROMPT.format(context=_context(af)), system=_SYSTEM)
        return _parse_response(raw, "condition", af)
    except Exception as exc:
        print(f"    [whitebox] Condition gen failed for {af.info.name}: {exc}")
        return []


# ── Block Coverage (Bonus) ─────────────────────────────────────────────────────

_BLOCK_PROMPT = """\
## Function Under Test
{context}

## Task: Block/Branch Coverage Tests
Generate pytest tests so EVERY BRANCH is executed at least once.
Cover every if/elif/else/for/while/try/except branch.

Return a JSON array. Each element:
  "test_name"      : unique name starting with test_
  "description"    : which branch this exercises
  "inputs"         : dict of arg name to value
  "expected_result": expected outcome
  "test_code"      : complete pytest function as a string

Generate 2 to 8 tests.
"""

def gen_block_coverage(af, verbose=False):
    if verbose:
        print(f"    [whitebox] Block coverage for {af.info.name}...")
    try:
        raw = llm_client.call_json(_BLOCK_PROMPT.format(context=_context(af)), system=_SYSTEM)
        return _parse_response(raw, "block", af)
    except Exception as exc:
        print(f"    [whitebox] Block gen failed for {af.info.name}: {exc}")
        return []


# ── Path Coverage (Bonus) ──────────────────────────────────────────────────────

_PATH_PROMPT = """\
## Function Under Test
{context}

## Task: Path Coverage Tests
Enumerate distinct execution paths and generate one test per path.
For loops treat zero/one/many iterations as separate paths.

Return a JSON array. Each element:
  "test_name"      : unique name starting with test_
  "description"    : the specific path taken
  "inputs"         : dict of arg name to value
  "expected_result": expected outcome
  "test_code"      : complete pytest function as a string

Generate 2 to 8 tests.
"""

def gen_path_coverage(af, verbose=False):
    if verbose:
        print(f"    [whitebox] Path coverage for {af.info.name}...")
    try:
        raw = llm_client.call_json(_PATH_PROMPT.format(context=_context(af)), system=_SYSTEM)
        return _parse_response(raw, "path", af)
    except Exception as exc:
        print(f"    [whitebox] Path gen failed for {af.info.name}: {exc}")
        return []


# ── Orchestrator ───────────────────────────────────────────────────────────────

def generate_whitebox_tests(associated_functions, include_block=True,
                            include_path=True, verbose=False):
    """Run all whitebox generators over the given function list."""
    all_cases = []
    for af in associated_functions:
        if verbose:
            print(f"  [whitebox] Generating tests for: {af.info.qualified_name}")
        all_cases.extend(gen_statement_coverage(af, verbose=verbose))
        all_cases.extend(gen_condition_coverage(af, verbose=verbose))
        if include_block:
            all_cases.extend(gen_block_coverage(af, verbose=verbose))
        if include_path:
            all_cases.extend(gen_path_coverage(af, verbose=verbose))
    return all_cases
