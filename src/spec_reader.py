"""
spec_reader.py - Load project specifications from Context.json or README.md
"""

import json
import os
import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional


@dataclass
class FunctionSpec:
    name: str
    description: str = ""
    inputs: List[Dict] = field(default_factory=list)
    outputs: List[Dict] = field(default_factory=list)
    constraints: List[str] = field(default_factory=list)
    examples: List[Dict] = field(default_factory=list)
    raises: List[str] = field(default_factory=list)


@dataclass
class Spec:
    project_name: str = "UnknownProject"
    description: str = ""
    functions: Dict[str, FunctionSpec] = field(default_factory=dict)
    raw_text: str = ""
    source_file: str = ""


# ── Helpers (defined before loaders to avoid Pylance warnings) ────────────────

def _extract_project_name(text: str, fallback_path: str) -> str:
    m = re.search(r"^#\s+(.+)$", text, re.MULTILINE)
    if m:
        return m.group(1).strip()
    return os.path.basename(os.path.dirname(fallback_path)) or "UnknownProject"


def _extract_description(text: str) -> str:
    lines = text.split("\n")
    in_desc = False
    desc_lines = []
    for line in lines:
        if line.startswith("# "):
            in_desc = True
            continue
        if in_desc:
            if line.startswith("#"):
                break
            desc_lines.append(line)
    return "\n".join(desc_lines).strip()[:1000]


# ── Loaders ───────────────────────────────────────────────────────────────────

def _load_json_spec(path: str) -> Spec:
    with open(path, "r", encoding="utf-8") as fh:
        data = json.load(fh)

    spec = Spec(
        project_name=data.get("project_name", os.path.basename(os.path.dirname(path))),
        description=data.get("description", ""),
        source_file=path,
        raw_text=json.dumps(data, indent=2),
    )
    for fn_name, fn_data in data.get("functions", {}).items():
        spec.functions[fn_name] = FunctionSpec(
            name=fn_name,
            description=fn_data.get("description", ""),
            inputs=fn_data.get("inputs", []),
            outputs=fn_data.get("outputs", []),
            constraints=fn_data.get("constraints", []),
            examples=fn_data.get("examples", []),
            raises=fn_data.get("raises", []),
        )
    return spec


def _load_markdown_spec(path: str) -> Spec:
    with open(path, "r", encoding="utf-8") as fh:
        raw = fh.read()

    spec = Spec(
        project_name=_extract_project_name(raw, path),
        description=_extract_description(raw),
        source_file=path,
        raw_text=raw,
    )

    pattern = re.compile(r"^#{2,4}\s+`?(\w+)`?\s*$", re.MULTILINE)
    matches = list(pattern.finditer(raw))
    for i, m in enumerate(matches):
        fn_name = m.group(1)
        start = m.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(raw)
        section = raw[start:end].strip()
        if fn_name[0].isupper() and fn_name not in {
            "Parameters", "Returns", "Example", "Examples", "Notes"
        }:
            continue
        spec.functions[fn_name] = FunctionSpec(name=fn_name, description=section[:500])

    return spec


# ── Public API ────────────────────────────────────────────────────────────────

def load_spec(spec_path: str) -> Spec:
    """Load a project specification from Context.json or README.md."""
    if not os.path.isfile(spec_path):
        raise FileNotFoundError(f"Spec file not found: {spec_path}")

    ext = os.path.splitext(spec_path)[1].lower()
    if ext == ".json":
        return _load_json_spec(spec_path)
    elif ext in {".md", ".markdown", ".txt", ""}:
        return _load_markdown_spec(spec_path)
    else:
        raise ValueError(f"Unsupported spec file type: {ext}. Use .json or .md")


def find_spec_file(project_path: str) -> Optional[str]:
    """Auto-discover a spec file in project_path."""
    candidates = ["Context.json", "context.json", "README.md", "readme.md", "SPEC.md"]
    for candidate in candidates:
        full = os.path.join(project_path, candidate)
        if os.path.isfile(full):
            return full
    return None
