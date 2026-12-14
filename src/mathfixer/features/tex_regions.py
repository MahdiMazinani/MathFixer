"""Conservative source views. Each character keeps its offset in the original file."""

from __future__ import annotations

import re
from collections.abc import Iterator

from ..core.tasks import checkpoint

_LITERAL = re.compile(
    r"\\begin\s*\{(verbatim\*?|Verbatim|lstlisting|minted|comment|filecontents\*?|alltt)\}"
    r"|\\verb\*?(?![a-zA-Z])([^\r\n])|\\[\\%$]|%[^\r\n]*"
)
_PROTECTED = re.compile(
    r"\\(?:text\w*|operatorname|mbox|hbox|label|tag|url|href|(?:eq|auto|page)?ref|"
    r"\w*cite\w*|includegraphics|input|include|begin|end)\*?\s*(?:\[[^\]]*\]\s*)*\{"
)
_DELIMITER = re.compile(
    r"\\begin\s*\{(?P<env>(?:equation|align|alignat|flalign|gather|multline|eqnarray|displaymath|math)\*?)\}"
    r"|\\[\[\]()$\\]|\$\$?"
)


def _blank(text: str) -> str:
    return re.sub(r"[^\r\n]", " ", text)


def active_source(text: str) -> str:
    parts = []
    start = pos = 0
    while match := _LITERAL.search(text, pos):
        pos = match.end()
        if match[1]:
            end = text.find(r"\end{" + match[1] + "}", pos)
            pos = len(text) if end < 0 else end + len(match[1]) + 6
        elif match[2]:
            close = text.find(match[2], pos)
            line = text.find("\n", pos)
            if line < 0:
                line = len(text)
            pos = close + 1 if 0 <= close < line else line
        elif not match[0].startswith("%"):
            continue
        parts.extend((text[start : match.start()], _blank(text[match.start() : pos])))
        start = pos
    return "".join([*parts, text[start:]])


def _protected(text: str) -> str:
    """Mask text commands, labels and citations even when they occur inside math."""
    pos = 0
    parts = []
    while match := _PROTECTED.search(text, pos):
        parts.append(text[pos : match.start()])
        pos = match.end()
        depth = 1
        while depth and pos < len(text):
            char = text[pos]
            pos += 1
            if char == "\\":
                pos = min(len(text), pos + 1)
            elif char == "{":
                depth += 1
            elif char == "}":
                depth -= 1
        parts.append(_blank(text[match.start() : pos]))
    parts.append(text[pos:])
    return "".join(parts)


def math_regions(active: str) -> Iterator[tuple[int, str]]:
    """Yield the interiors of complete math regions, excluding inactive content."""
    close = ""
    pos = start = 0
    while match := _DELIMITER.search(active, pos):
        checkpoint()
        pos = match.end()
        token = match[0]
        if token in (r"\$", r"\\"):
            continue
        if not close:
            if match["env"]:
                close = r"\end{" + match["env"] + "}"
            else:
                close = {r"\(": r"\)", r"\[": r"\]", "$": "$", "$$": "$$"}.get(token, "")
            start = pos
        elif token == close:
            yield start, _protected(active[start : match.start()])
            close = ""
        if close.startswith(r"\end"):
            end = active.find(close, start)
            if end < 0:
                return
            yield start, _protected(active[start:end])
            pos = end + len(close)
            close = ""


_ATOM = r"(\\[A-Za-z]+(?![A-Za-z])|[A-Za-z0-9])"
_FRACTION = re.compile(rf"(?<![A-Za-z0-9_\\])frac(?=[0-9\\]|\s)\s*{_ATOM}\s*{_ATOM}(?![a-zA-Z0-9])")
_SHORT = re.compile(rf"(?<!\\)\\frac(?![A-Za-z])\s*{_ATOM}\s*{_ATOM}(?![a-zA-Z0-9])")


def fractions(source: str, active: str) -> Iterator[tuple[int, int, str, str]]:
    for base, math in math_regions(active):
        spans = []
        for pattern, reason in (
            (_SHORT, "Expanded valid fraction shorthand"),
            (_FRACTION, "Restored a missing backslash in a math fraction"),
        ):
            for match in pattern.finditer(math):
                start, end = base + match.start(), base + match.end()
                if source[start:end] != match[0]:
                    continue
                if pattern is _FRACTION and not (match[1].isdigit() and match[2].isdigit()):
                    continue
                spans.append((start, end, rf"\frac{{{match[1]}}}{{{match[2]}}}", reason))
        last = -1
        for item in sorted(spans):
            if item[0] >= last:
                yield item
                last = item[1]
