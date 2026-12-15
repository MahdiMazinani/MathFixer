"""Shared preview validation without initializing a Qt window."""

import re
from functools import lru_cache
from xml.etree import ElementTree as ET

LIMIT = 2048
MATHML = "http://www.w3.org/1998/Math/MathML"


def word_mathml(tex: str) -> str:
    from latex2mathml.converter import convert

    if not tex.strip() or len(tex) > LIMIT or re.search(r"(?<!\\)\$", tex):
        raise ValueError("Expected unwrapped LaTeX")
    # Aligned rows need table markup instead of literal '&' in MathML.
    aligned = re.fullmatch(r"\\begin\{(aligned|align\*?)\}(.*)\\end\{\1\}", tex, re.S)
    if aligned:
        rows = aligned[2].split(r"\\")
        cols = max(len(r.split("&")) for r in rows)
        tex = r"\begin{array}{" + ("rl" * cols)[:cols] + "}" + aligned[2] + r"\end{array}"
    xml = convert(tex)
    root = ET.fromstring(xml)
    if root.tag != "{" + MATHML + "}math" or not "".join(root.itertext()).strip():
        raise ValueError("Empty result")
    arity = {
        "mfrac": 2,
        "mroot": 2,
        "msup": 2,
        "msub": 2,
        "msubsup": 3,
        "mover": 2,
        "munder": 2,
        "munderover": 3,
    }
    for node in root.iter():
        tag = node.tag.rsplit("}", 1)[-1]
        if tag == "merror" or (tag == "mi" and re.search(r"\\[A-Za-z]+", node.text or "")):
            raise ValueError("Unsupported command")
        if tag in arity and len(node) != arity[tag]:
            raise ValueError("Incomplete expression")
        if tag in ("mfrac", "mroot", "msqrt") and any(
            not "".join(c.itertext()).strip() for c in node
        ):
            raise ValueError("Missing argument")
    return xml


# Deliberately exclude prose, code, uncertain bracket substitutions and
# commands outside this small subset. Rendering alone cannot establish intent.
_ALLOWED = re.compile(
    r"\\(?:frac|sqrt|sum|int|prod|alpha|beta|gamma|pi|le|ge|approx|pm|infty|cdot|times)(?![a-zA-Z])"
)


@lru_cache(maxsize=256)
def _valid(tex):
    try:
        word_mathml(tex)
    except Exception:
        return False
    return True


def preview_ready(item):
    tex = item.normalized.strip()
    if not tex or len(tex) > LIMIT or item.context.strip() != item.source.strip():
        return False
    if any(
        r.startswith(("removed unmatched closing", "inferred", "Imported")) for r in item.repairs
    ):
        return False
    if "@" in tex or re.search(r"(?<!\\)\$\s*\d+(?:\.\d+)?\s*$", item.source):
        return False
    plain = _ALLOWED.sub("@", tex)
    if tex.startswith(r"\begin{aligned}") and tex.endswith(r"\end{aligned}"):
        plain = plain.removeprefix(r"\begin{aligned}").removesuffix(r"\end{aligned}")
        plain = plain.replace(r"\\", " ").replace("&", "")
    if not re.fullmatch(r"[\dA-Za-zα-ωΑ-Ω¼-¾⅐-⅞@+\-*/^_={}().\s]+", plain):
        return False
    if re.search(r"[a-zA-Z]{3}|[=+\-*/^_]$|(?<!\d)\.|\.(?!\d)|==", plain):
        return False
    if not re.search(r"[@^_]|[A-Za-z]\([^()]+\)\s*=|[a-zA-Z]\s*[+-]\s*[a-zA-Z]", plain):
        return False
    if not (
        item.source.startswith(("$", "\\(", "\\["))
        or "@" in plain
        or "=" in plain
        and re.search(r"[+\-*/]", plain)
    ):
        return False
    return _valid(tex)
