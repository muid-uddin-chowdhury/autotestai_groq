"""
llm_client.py - Groq API wrapper with bulletproof JSON parsing.

Setup:
  1. pip install groq
  2. Get FREE key at: console.groq.com (no credit card needed)
  3. $env:GROQ_API_KEY = "your-key-here"  (PowerShell)
     or
     set GROQ_API_KEY=your-key-here       (CMD)
"""

import json
import os
import re
import time
from typing import Any, Optional

DEFAULT_MODEL  = "llama-3.3-70b-versatile"   # free, fast, 14400 requests/day
DEFAULT_TOKENS = 4096
RETRY_DELAYS   = [3, 8, 20]


# ─────────────────────────────────────────────────────────────────────────────
# Client
# ─────────────────────────────────────────────────────────────────────────────

def _get_client():
    try:
        from groq import Groq
    except ImportError:
        raise ImportError(
            "Groq package not found. Run: pip install groq"
        )
    api_key = os.environ.get("GROQ_API_KEY", "")
    if not api_key:
        raise ValueError(
            "GROQ_API_KEY environment variable not set.\n"
            "Get a FREE key at: https://console.groq.com\n"
            "Then run: $env:GROQ_API_KEY = 'your-key-here'"
        )
    from groq import Groq
    return Groq(api_key=api_key)


# ─────────────────────────────────────────────────────────────────────────────
# Core call
# ─────────────────────────────────────────────────────────────────────────────

def call(prompt, system="", model=DEFAULT_MODEL,
         max_tokens=DEFAULT_TOKENS, temperature=0.2, verbose=False):
    """Send prompt to Groq and return text response."""
    client = _get_client()

    messages = []
    if system.strip():
        messages.append({"role": "system", "content": system.strip()})
    messages.append({"role": "user", "content": prompt})

    last_exc = None
    for attempt, delay in enumerate(RETRY_DELAYS + [None], start=1):
        try:
            response = client.chat.completions.create(
                model=model,
                messages=messages,
                max_tokens=max_tokens,
                temperature=temperature,
            )
            text = response.choices[0].message.content
            if verbose:
                try:
                    u = response.usage
                    print(f"  [llm] tokens in={u.prompt_tokens} out={u.completion_tokens}")
                except Exception:
                    pass
            return text

        except Exception as exc:
            last_exc = exc
            err = str(exc).lower()
            retryable = any(k in err for k in (
                "429", "rate", "quota", "500", "503",
                "overloaded", "unavailable", "timeout"
            ))
            if retryable and delay is not None:
                print(f"  [llm] Attempt {attempt} failed, retrying in {delay}s...")
                time.sleep(delay)
                continue
            raise

    raise RuntimeError(f"LLM call failed after retries: {last_exc}") from last_exc


# ─────────────────────────────────────────────────────────────────────────────
# JSON helpers
# ─────────────────────────────────────────────────────────────────────────────

def _strip_fences(text):
    text = text.strip()
    text = re.sub(r"^```(?:json|python)?\s*\n?", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\n?```\s*$", "", text)
    return text.strip()


def _try_parse(text):
    try:
        return json.loads(text)
    except Exception:
        return None


def _extract_json_block(text):
    """Find first valid JSON array or object via bracket matching."""
    for start_char, end_char in [("[", "]"), ("{", "}")]:
        start = text.find(start_char)
        if start == -1:
            continue
        depth = 0
        for i, ch in enumerate(text[start:], start=start):
            if ch == start_char:
                depth += 1
            elif ch == end_char:
                depth -= 1
                if depth == 0:
                    result = _try_parse(text[start:i + 1])
                    if result is not None:
                        return result
                    break
    return None


def _fix_json_errors(text):
    """Fix trailing commas and literal newlines inside strings."""
    text = re.sub(r",\s*([}\]])", r"\1", text)
    def escape_newlines(m):
        return (m.group(0)
                .replace("\n", "\\n")
                .replace("\r", "\\r")
                .replace("\t", "\\t"))
    text = re.sub(r'"(?:[^"\\]|\\.)*"', escape_newlines, text, flags=re.DOTALL)
    return text


# ─────────────────────────────────────────────────────────────────────────────
# Bulletproof JSON call
# ─────────────────────────────────────────────────────────────────────────────

def call_json(prompt, system="", model=DEFAULT_MODEL,
              max_tokens=DEFAULT_TOKENS, temperature=0.1, verbose=False):
    """
    Call Groq and return parsed JSON.
    Never raises - returns [] on failure so pipeline always continues.
    """
    json_system = (
        (system.rstrip() + "\n\n") if system else ""
    ) + (
        "YOU MUST respond with ONLY a valid JSON array. "
        "Start with [ and end with ]. "
        "No markdown, no code fences, no explanation before or after. "
        "Use double quotes for all strings. "
        "No trailing commas. "
        "No literal newlines inside string values."
    )

    # Initial call
    try:
        raw = call(prompt, system=json_system, model=model,
                   max_tokens=max_tokens, temperature=temperature, verbose=verbose)
    except Exception as exc:
        print(f"  [llm] call() failed: {exc}")
        return []

    cleaned = _strip_fences(raw)

    # Attempt 1: direct parse
    result = _try_parse(cleaned)
    if result is not None:
        return result

    # Attempt 2: bracket matching
    result = _extract_json_block(cleaned)
    if result is not None:
        return result

    # Attempt 3: fix errors then parse
    fixed = _fix_json_errors(cleaned)
    result = _try_parse(fixed) or _extract_json_block(fixed)
    if result is not None:
        return result

    # Attempt 4: retry with temperature=0
    print(f"  [llm] JSON parse failed, retrying...")
    try:
        raw2 = call(
            "Output ONLY a valid JSON array starting with [ :\n\n" + raw[:3000],
            system="Respond with ONLY a valid JSON array. Nothing else. No markdown.",
            model=model, max_tokens=max_tokens, temperature=0.0, verbose=verbose,
        )
        cleaned2 = _strip_fences(raw2)
        result = _try_parse(cleaned2) or _extract_json_block(cleaned2)
        if result is not None:
            return result
    except Exception as exc:
        print(f"  [llm] Retry failed: {exc}")

    # Attempt 5: give up gracefully - pipeline continues
    print(f"  [llm] Warning: all JSON attempts failed, skipping.")
    return []
