"""
blackbox_generator.py - Generate blackbox test cases using LLM.

Techniques:
  1. Boundary Value Analysis (BVA)       - required
  2. Equivalence Class Partitioning (ECP) - required
  3. Mutation Testing                    - bonus +10%
"""

from typing import List

from spec_associator import AssociatedFunction
from whitebox_generator import TestCase, _parse_response
import llm_client


_BLACKBOX_SYSTEM = """\
You are an expert Python tester specialising in specification-based (blackbox) testing.
Derive tests ONLY from the specification, NOT from source code internals.
Rules:
1. Each test must start with 'def test_'.
2. Use plain assert statements.
3. Add this at the top of each test function body:
   import sys, os
   sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..')))
4. Use pytest.raises() for exception paths.
Respond ONLY with a JSON array. No markdown, no prose.
"""


def _spec_context(af: AssociatedFunction) -> str:
    fn = af.info
    spec = af.spec
    lines = [
        f"Function: {fn.name}",
        f"Qualified: {fn.qualified_name}",
        f"Module: {fn.module}",
        f"Args: {fn.args}",
        f"Returns: {fn.return_annotation or 'unknown'}",
    ]
    if spec:
        lines += [
            f"Description: {spec.description}",
            f"Inputs: {spec.inputs}",
            f"Outputs: {spec.outputs}",
            f"Constraints: {spec.constraints}",
            f"Examples: {spec.examples}",
            f"Raises: {spec.raises}",
        ]
    lines += [
        "",
        "Source (for import reference only - do NOT derive tests from internals):",
        "```python",
        fn.source[:1500],
        "```",
    ]
    return "\n".join(lines)


# ── BVA ───────────────────────────────────────────────────────────────────────

_BVA_PROMPT = """\
## Function Specification
{context}

## Task: Boundary Value Analysis (BVA)
Based ONLY on the specification, test boundary values of each input:
  - Minimum valid value
  - Maximum valid value
  - Just below minimum (invalid lower boundary)
  - Just above maximum (invalid upper boundary)
  - Typical middle value
For strings: empty string, single character, typical length.
For lists: empty list, single element, multiple elements.

Return a JSON array. Each element:
  "test_name"      : unique name starting with test_bva_
  "description"    : which boundary and parameter this tests
  "inputs"         : dict of arg name to value
  "expected_result": expected outcome or exception name
  "test_code"      : complete pytest function as a string

Generate 4 to 10 tests.
"""

def gen_bva_tests(af, verbose=False):
    if verbose:
        print(f"    [blackbox] BVA for {af.info.name}...")
    try:
        raw = llm_client.call_json(_BVA_PROMPT.format(context=_spec_context(af)), system=_BLACKBOX_SYSTEM)
        return _parse_response(raw, "bva", af)
    except Exception as exc:
        print(f"    [blackbox] BVA gen failed for {af.info.name}: {exc}")
        return []


# ── ECP ───────────────────────────────────────────────────────────────────────

_ECP_PROMPT = """\
## Function Specification
{context}

## Task: Equivalence Class Partitioning (ECP)
Based ONLY on the specification, partition inputs into equivalence classes.
Generate ONE representative test per class (valid and invalid classes).

Return a JSON array. Each element:
  "test_name"      : unique name starting with test_ecp_
  "description"    : the equivalence class being tested
  "class_type"     : "valid" or "invalid"
  "inputs"         : dict of arg name to value
  "expected_result": expected outcome
  "test_code"      : complete pytest function as a string

Generate 4 to 10 tests.
"""

def gen_ecp_tests(af, verbose=False):
    if verbose:
        print(f"    [blackbox] ECP for {af.info.name}...")
    try:
        raw = llm_client.call_json(_ECP_PROMPT.format(context=_spec_context(af)), system=_BLACKBOX_SYSTEM)
        return _parse_response(raw, "ecp", af)
    except Exception as exc:
        print(f"    [blackbox] ECP gen failed for {af.info.name}: {exc}")
        return []


# ── Mutation Testing (Bonus) ───────────────────────────────────────────────────

_MUTATION_PROMPT = """\
## Function Source
```python
{source}
```

## Specification
{context}

## Task: Mutation Testing
Apply mutation operators and generate tests that KILL each mutant.
A test kills a mutant if it passes on the original but fails on the mutant.

Mutation operators:
  - AOR: Replace arithmetic operator (+ to -, * to /)
  - ROR: Replace relational operator (> to >=, == to !=)
  - LCR: Replace logical connector (and to or)
  - SVR: Replace a constant value
  - SDL: Delete a statement

Return a JSON array. Each element:
  "test_name"      : unique name starting with test_mut_
  "mutation"       : description of mutation applied
  "operator"       : AOR, ROR, LCR, SVR, or SDL
  "description"    : why this test kills the mutant
  "inputs"         : dict of arg name to value
  "expected_result": correct expected output
  "test_code"      : complete pytest function as a string

Generate 3 to 8 tests.
"""

def gen_mutation_tests(af, verbose=False):
    if verbose:
        print(f"    [blackbox] Mutation testing for {af.info.name}...")
    try:
        raw = llm_client.call_json(
            _MUTATION_PROMPT.format(source=af.info.source[:2000], context=_spec_context(af)),
            system=_BLACKBOX_SYSTEM,
        )
        return _parse_response(raw, "mutation", af)
    except Exception as exc:
        print(f"    [blackbox] Mutation gen failed for {af.info.name}: {exc}")
        return []


# ── Orchestrator ───────────────────────────────────────────────────────────────

def generate_blackbox_tests(associated_functions, include_mutation=True, verbose=False):
    """Run all blackbox generators over the given function list."""
    all_cases = []
    for af in associated_functions:
        if verbose:
            print(f"  [blackbox] Generating tests for: {af.info.qualified_name}")
        all_cases.extend(gen_bva_tests(af, verbose=verbose))
        all_cases.extend(gen_ecp_tests(af, verbose=verbose))
        if include_mutation:
            all_cases.extend(gen_mutation_tests(af, verbose=verbose))
    return all_cases
