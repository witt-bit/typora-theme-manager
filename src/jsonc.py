'''
Lightweight JSONC (JSON with Comments) decoder — zero third-party dependencies.

JSONC = standard JSON plus:
  - // single-line comments
  - /* */ multi-line comments
  - Trailing commas

Usage:
    from src.jsonc import load, loads
    obj = loads('{"key": "value" /* comment */}')
    with open("file.jsonc") as f:
        obj = load(f)
'''

import json
import re


def loads(text: str):
    """Parse a JSONC string, returning a Python object."""
    cleaned = _strip_comments(text)
    cleaned = _strip_trailing_commas(cleaned)
    return json.loads(cleaned)


def load(fp):
    """Parse JSONC from a file-like object."""
    return loads(fp.read())


# ---- Comment stripping ----

def _strip_comments(text: str) -> str:
    """Remove // and /* */ comments, preserving string literals."""
    result = []
    i = 0
    n = len(text)

    while i < n:
        ch = text[i]

        # String literal — copy verbatim
        if ch == '"':
            end = _find_string_end(text, i)
            result.append(text[i:end])
            i = end
            continue

        # // single-line comment
        if ch == '/' and i + 1 < n and text[i + 1] == '/':
            nl = text.find('\n', i)
            if nl == -1:
                return ''.join(result)  # rest is comment
            result.append('\n')
            i = nl + 1
            continue

        # /* multi-line comment */
        if ch == '/' and i + 1 < n and text[i + 1] == '*':
            end = text.find('*/', i + 2)
            if end == -1:
                return ''.join(result)  # unclosed — ignore rest
            i = end + 2
            continue

        result.append(ch)
        i += 1

    return ''.join(result)


def _find_string_end(text: str, start: int) -> int:
    """Return index one past the closing double-quote, handling backslash escapes."""
    i = start + 1
    n = len(text)
    while i < n:
        ch = text[i]
        if ch == '\\':
            i += 2  # skip escaped char
            continue
        if ch == '"':
            return i + 1
        if ch == '\n':
            return i  # unterminated string
        i += 1
    return n


# ---- Trailing comma removal ----

def _strip_trailing_commas(text: str) -> str:
    """Remove trailing commas before ] or }."""
    return re.sub(r',\s*([}\]])', r'\1', text)
