'''
Minimal JSON5 decoder with zero third-party dependencies.

Supports:
  - // single-line comments
  - /* */ multi-line comments
  - Trailing commas in objects and arrays
  - Single-quoted strings
  - Standard JSON (backward-compatible)

Usage:
    from src.json5 import load, loads
    obj = loads('{"key": "value" /* comment */}')
    with open("file.json5") as f:
        obj = load(f)
'''

import json
import re


def loads(text: str):
    """Parse a JSON5 string, returning a Python object."""
    cleaned = _json5_preprocess(text)
    return json.loads(cleaned)


def load(fp):
    """Parse JSON5 from a file-like object."""
    return loads(fp.read())


# ---- Single-pass preprocessor ----

def _json5_preprocess(text: str) -> str:
    """Convert JSON5 text to strict JSON in a single pass.

    Handles comments and single-quoted strings in one pass so that
    single-quote-like patterns inside double-quoted strings are never
    touched.  Trailing commas are removed in a final regex step.
    """
    result = []
    i = 0
    n = len(text)

    while i < n:
        ch = text[i]

        # Double-quoted string — copy verbatim (already valid JSON)
        if ch == '"':
            end = _find_string_end(text, i, '"')
            result.append(text[i:end])
            i = end
            continue

        # Single-quoted string — convert to double-quoted JSON
        if ch == "'":
            end = _find_string_end(text, i, "'")
            # Extract the content between quotes and unescape
            inner = text[i + 1 : end - 1]
            parsed = _unescape_single(inner)
            result.append(json.dumps(parsed, ensure_ascii=False))
            i = end
            continue

        # // single-line comment
        if ch == '/' and i + 1 < n and text[i + 1] == '/':
            nl = text.find('\n', i)
            if nl == -1:
                i = n  # comment to EOF
            else:
                result.append('\n')
                i = nl + 1
            continue

        # /* multi-line comment */
        if ch == '/' and i + 1 < n and text[i + 1] == '*':
            end = text.find('*/', i + 2)
            if end == -1:
                i = n  # unclosed — consume rest
            else:
                i = end + 2
            continue

        result.append(ch)
        i += 1

    # Final pass: strip trailing commas before ] or }
    return re.sub(r',\s*([}\]])', r'\1', ''.join(result))


# ---- Helpers ----

def _find_string_end(text: str, start: int, quote: str) -> int:
    """Find the end of a string (one past the closing quote), handling escapes.

    *start* points to the opening quote character.
    """
    i = start + 1
    n = len(text)
    while i < n:
        ch = text[i]
        if ch == '\\':
            i += 2  # skip escaped char (and the backslash)
            continue
        if ch == quote:
            return i + 1  # past closing quote
        if ch == '\n':
            if quote == '"':
                return i  # newline in double-quoted string: stop here
            i += 1
            continue
        i += 1
    return n  # unclosed string till EOF


def _unescape_single(s: str) -> str:
    """Parse escape sequences in a single-quoted string body."""
    result = []
    i = 0
    n = len(s)
    while i < n:
        ch = s[i]
        if ch == '\\' and i + 1 < n:
            nxt = s[i + 1]
            esc = {
                "'": "'", '"': '"', '\\': '\\', '/': '/',
                'b': '\b', 'f': '\f', 'n': '\n',
                'r': '\r', 't': '\t', 'v': '\v', '0': '\0',
            }
            if nxt in esc:
                result.append(esc[nxt]); i += 2; continue
            if nxt in ('\n', '\r'):
                # Line continuation — drop the backslash + newline
                i += 2
                if nxt == '\r' and i < n and s[i] == '\n':
                    i += 1
                continue
            # Unicode escape \uXXXX
            if nxt == 'u' and i + 5 < n:
                try:
                    result.append(chr(int(s[i + 2:i + 6], 16)))
                    i += 6; continue
                except (ValueError, OverflowError):
                    pass
            # Hex escape \xXX
            if nxt == 'x' and i + 3 < n:
                try:
                    result.append(chr(int(s[i + 2:i + 4], 16)))
                    i += 4; continue
                except (ValueError, OverflowError):
                    pass
            # Unknown escape — keep the escaped character literally
            result.append(nxt)
            i += 2
        else:
            result.append(ch)
            i += 1
    return ''.join(result)
