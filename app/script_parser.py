from __future__ import annotations

import re


_CARD_TOKEN_RE = re.compile(r"(?<!\S)(?:%[^\n%]*%|&[^\n&]*&)(?!\S)")


def _normalize_segment(raw_segment: str) -> str:
    text = (raw_segment or "").replace("\r\n", "\n").replace("\r", "\n")
    lines = text.split("\n")

    while lines and not lines[0].strip():
        lines.pop(0)
    while lines and not lines[-1].strip():
        lines.pop()

    if not lines:
        return ""

    return "\n".join(lines).strip()


def ParseNarrationSegments(script_text: str) -> list[str]:
    text = (script_text or "").replace("\r\n", "\n").replace("\r", "\n")

    segments: list[str] = []
    cursor = 0

    for match in _CARD_TOKEN_RE.finditer(text):
        segment = _normalize_segment(text[cursor : match.start()])
        if segment:
            segments.append(segment)
        cursor = match.end()

    tail = _normalize_segment(text[cursor:])
    if tail:
        segments.append(tail)

    return segments
