"""
spec_associator.py - Associate parsed functions with their specifications using LLM.
Handles all Groq/LLM response shapes safely.
"""

import json
from dataclasses import dataclass, field
from typing import Dict, List, Optional

from parser import FunctionInfo
from spec_reader import FunctionSpec, Spec
import llm_client


@dataclass
class AssociatedFunction:
    """A parsed function paired with its specification."""
    info: FunctionInfo
    spec: Optional[FunctionSpec]
    spec_confidence: float = 0.0
    inferred_description: str = ""


# ── Prompts ───────────────────────────────────────────────────────────────────

_ASSOCIATION_SYSTEM = """\
You are an expert software analyst.
Match each Python function to its specification entry.
Respond ONLY with a JSON array. No prose, no markdown fences.
Each element must have keys: qualified_name, spec_key, confidence, inferred_description
"""

_ASSOCIATION_PROMPT = """\
## Project Specification
{spec_text}

## Functions found in source code
{functions_json}

## Task
For each function, find the best matching spec entry.
Return a JSON array with one object per function containing:
  "qualified_name"       : copy exactly from the input
  "spec_key"             : matching key from spec functions, or null
  "confidence"           : float 0.0 to 1.0
  "inferred_description" : one sentence describing the function

Rules:
- Match by name, args, and docstring.
- Set spec_key to null and confidence to 0.0 if no match.
- Return exactly one object per function.
"""

_INFER_SYSTEM = """\
You are a Python expert.
Analyse the given function and return a JSON object (not an array) with keys:
  "description"  : string
  "inputs"       : array of objects with name/type/description
  "outputs"      : array of objects with type/description
  "constraints"  : array of strings
  "raises"       : array of exception name strings
Respond with ONLY the JSON object. No markdown, no arrays wrapping it.
"""

_INFER_PROMPT = """\
Analyse this Python function and return a JSON object:

```python
{source}
```

Return a JSON object (NOT wrapped in an array) with these keys:
"description", "inputs", "outputs", "constraints", "raises"
"""


# ── Helpers ───────────────────────────────────────────────────────────────────

def _functions_to_json(fns):
    items = []
    for fn in fns:
        items.append({
            "qualified_name": fn.qualified_name,
            "name": fn.name,
            "args": fn.args,
            "return_annotation": fn.return_annotation,
            "docstring": fn.docstring or "",
            "source_preview": fn.source[:300],
        })
    return json.dumps(items, indent=2)


def _unwrap_to_dict(raw):
    """Safely convert any LLM response to a dict."""
    if isinstance(raw, dict):
        return raw
    if isinstance(raw, list):
        for item in raw:
            if isinstance(item, dict):
                return item
    return {}


def _safe_str(value, default=""):
    return value if isinstance(value, str) else default


def _safe_list(value):
    return value if isinstance(value, list) else []


def _safe_float(value, default=0.0):
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


# ── Spec inference ────────────────────────────────────────────────────────────

def _infer_spec(fn: FunctionInfo) -> FunctionSpec:
    """Ask LLM to infer a FunctionSpec from source code."""
    prompt = _INFER_PROMPT.format(source=fn.source[:2000])
    try:
        raw = llm_client.call_json(prompt, system=_INFER_SYSTEM)
        data = _unwrap_to_dict(raw)
        return FunctionSpec(
            name=fn.name,
            description=_safe_str(data.get("description")),
            inputs=_safe_list(data.get("inputs")),
            outputs=_safe_list(data.get("outputs")),
            constraints=_safe_list(data.get("constraints")),
            raises=_safe_list(data.get("raises")),
        )
    except Exception as exc:
        print(f"  [associator] Could not infer spec for {fn.name}: {exc}")
        return FunctionSpec(name=fn.name, description="No specification available.")


# ── Public API ────────────────────────────────────────────────────────────────

def associate_specs(functions, spec, infer_missing=True, verbose=False):
    """Match each parsed function to its spec entry using the LLM."""
    if not functions:
        return []

    CHUNK = 20
    association_map = {}

    for i in range(0, len(functions), CHUNK):
        chunk = functions[i:i + CHUNK]
        prompt = _ASSOCIATION_PROMPT.format(
            spec_text=spec.raw_text[:6000],
            functions_json=_functions_to_json(chunk),
        )
        if verbose:
            print(f"  [associator] Matching functions {i+1}-{i+len(chunk)} of {len(functions)}...")

        try:
            results = llm_client.call_json(prompt, system=_ASSOCIATION_SYSTEM)
            if not isinstance(results, list):
                results = []
            for r in results:
                if isinstance(r, dict):
                    qname = _safe_str(r.get("qualified_name"))
                    if qname:
                        association_map[qname] = r
        except Exception as exc:
            print(f"  [associator] Association failed for chunk {i}: {exc}")
            for fn in chunk:
                association_map[fn.qualified_name] = {
                    "qualified_name": fn.qualified_name,
                    "spec_key": None,
                    "confidence": 0.0,
                    "inferred_description": "",
                }

    results_out = []
    for fn in functions:
        mapping = association_map.get(fn.qualified_name, {})
        if not isinstance(mapping, dict):
            mapping = {}

        spec_key      = mapping.get("spec_key")
        confidence    = _safe_float(mapping.get("confidence"), 0.0)
        inferred_desc = _safe_str(mapping.get("inferred_description"))
        matched_spec  = None

        if spec_key and isinstance(spec_key, str) and spec_key in spec.functions:
            matched_spec = spec.functions[spec_key]
            if verbose:
                print(f"  [associator] OK {fn.name} -> spec[{spec_key}] (conf={confidence:.2f})")
        elif infer_missing:
            if verbose:
                print(f"  [associator] Inferring spec for {fn.name}...")
            matched_spec = _infer_spec(fn)
            confidence = 0.5

        results_out.append(AssociatedFunction(
            info=fn,
            spec=matched_spec,
            spec_confidence=confidence,
            inferred_description=inferred_desc,
        ))

    matched = sum(1 for a in results_out if a.spec_confidence > 0.5)
    print(f"  [associator] Done: {matched}/{len(results_out)} functions matched")
    return results_out
