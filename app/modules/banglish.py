from __future__ import annotations

import re

_KEEP = {"doctor", "appointment", "report", "test", "cabin", "emergency", "serial", "N/A"}
_NEGATION = re.compile(r"\b(parbo|jabo|lagbe|hobe|chai|ache)\s+na\b", re.I)


def normalize_banglish(text: str) -> str:
    result = text
    result = _NEGATION.sub(lambda m: f"{m.group(1)} না", result)
    if re.search(r"(?:না|n[aă])\s*[.!?]?$", result, re.I) and not result.lower().strip() in {"na", "n/a"}:
        result = re.sub(r"\bna\b\s*[.!?]?$", "না", result, flags=re.I)
    for word in _KEEP:
        result = re.sub(rf"\b{re.escape(word)}\b", word, result, flags=re.I)
    return result
