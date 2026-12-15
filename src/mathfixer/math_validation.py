"""Conservative structural checks between intended TeX and the actual Office Math.

For the supported subset both parsers emit ordered atoms with nested operands.
Other TeX gets only the checks which can be made without guessing its meaning.
"""

from __future__ import annotations

import re
import unicodedata
from collections import Counter

M = "{http://schemas.openxmlformats.org/officeDocument/2006/math}"
TOKENS = re.compile(r"\\[a-zA-Z]+|\\.|[^\s]")
SYMBOLS = {
    r"\times": "×",
    r"\div": "÷",
    r"\in": "∈",
    r"\pi": "π",
    r"\pm": "±",
    r"\cdot": "⋅",
    r"\infty": "∞",
    r"\le": "≤",
    r"\ge": "≥",
    r"\neq": "≠",
    r"\to": "→",
}
FRAC = {r"\frac", r"\dfrac", r"\tfrac"}
SKIP = {r"\,", r"\;", r"\!", r"\quad", r"\qquad", r"\left", r"\right", r"\ "}


class Unsupported(ValueError):
    pass


def compact(value):
    return "".join(value.replace("\u200b", "").replace("−", "-").replace("·", "⋅").split())


def _script_base(out, base):
    """Treat (x)^2 and an Office script attached to its closing fence alike.

    Pandoc can emit either a grouped delimiter or separate runs. Fold only
    a matching, balanced sequence within this operand, retaining both fences.
    """
    if base not in ([")"], ["]"]):
        return base
    opening = {")": "(", "]": "["}
    stack = [opening[base[0]]]
    for i in range(len(out) - 1, -1, -1):
        atom = out[i]
        if atom in (")", "]"):
            stack.append(opening[atom])
        elif atom in ("(", "["):
            if atom != stack.pop():
                return base
            if not stack:
                result = out[i:] + base
                del out[i:]
                return result
    return base


class Tex:
    def __init__(self, text):
        self.tokens = [x for x in TOKENS.findall(text) if x not in SKIP]
        self.i = 0

    def peek(self):
        return self.tokens[self.i] if self.i < len(self.tokens) else ""

    def atom(self, depth):
        if depth > 64 or not self.peek():
            raise Unsupported
        t = self.peek()
        self.i += 1
        if t == "{":
            inner = self.expr(depth + 1)
            if self.peek() != "}":
                raise Unsupported
            self.i += 1
            return inner
        if t in FRAC:
            return [("frac", self.atom(depth + 1), self.atom(depth + 1))]
        if t == r"\sqrt":
            if self.peek() == "[":
                raise Unsupported
            return [("sqrt", self.atom(depth + 1))]
        if t in SYMBOLS:
            return [SYMBOLS[t]]
        if t.startswith("\\") or t in ("'", "~", "&", "}", "_", "^"):
            raise Unsupported
        return [compact(t)]

    def expr(self, depth=0):
        out = []
        while self.peek() and self.peek() != "}":
            base = self.atom(depth)
            scripts = {}
            while self.peek() in ("^", "_"):
                key = self.peek()
                if key in scripts:
                    raise Unsupported
                self.i += 1
                scripts[key] = self.atom(depth + 1)
            if scripts:
                base = _script_base(out, base)
                base = [("script", base, scripts.get("_", []), scripts.get("^", []))]
            out.extend(base)
        return out


def office(node):
    out = []
    for child in node:
        tag = child.tag.removeprefix(M)
        if tag.endswith("Pr"):
            continue
        if tag in ("oMath", "r"):
            out.extend(office(child))
        elif tag == "t":
            out.extend(compact(child.text or ""))
        elif tag == "f":
            out.append(("frac", office(child.find(M + "num")), office(child.find(M + "den"))))
        elif tag in ("sSubSup", "sSup", "sSub"):

            def operand(n, src=child):
                v = src.find(M + n)
                return office(v) if v is not None else []

            out.append(("script", _script_base(out, operand("e")), operand("sub"), operand("sup")))
        elif tag == "rad":
            deg = child.find(M + "deg")
            if deg is not None and office(deg):
                raise Unsupported
            out.append(("sqrt", office(child.find(M + "e"))))
        elif tag == "d":
            parts = child.findall(M + "e")
            if len(parts) != 1:
                raise Unsupported
            for key, default in [("begChr", "("), ("endChr", ")")]:
                mark = child.find(M + "dPr/" + M + key)
                out.extend(mark.get(M + "val", default) if mark is not None else default)
                if key == "begChr":
                    out.extend(office(parts[0]))
        else:
            raise Unsupported
    return out


def compare_math(text, node):
    """Return coverage and a blocking diagnostic, if any."""
    try:
        parser = Tex(text)
        intended = parser.expr()
        if parser.peek():
            raise Unsupported
        actual = office(node)
        if intended != actual:
            return "structure", "Office Math changed an operand, sign, delimiter or script"
        return "structure", ""
    except Unsupported:
        pass
    # Compare simple integral bounds independently of integrand formatting.
    for cmd in ("int", "sum", "prod"):
        bounds = re.findall(r"\\" + cmd + r"\s*_\s*(\{[\w+-]+\}|\w)\s*\^\s*(\{[\w+-]+\}|\w)", text)
        if bounds and len(bounds) == len(node.findall(".//" + M + "nary")):
            for spec, oper in zip(bounds, node.findall(".//" + M + "nary"), strict=True):
                for key, expected in zip(("sub", "sup"), spec, strict=True):
                    value = oper.find(M + key)
                    if value is None or compact("".join(value.itertext())) != expected.strip("{}"):
                        return "bounds", "Upper or lower limit changed"
    matrix = re.fullmatch(r"\\begin\{([bpvBV]?matrix)\}(.*?)\\end\{\1\}", text, re.S)
    if matrix and "\\begin" not in matrix[2] and "\\&" not in matrix[2]:
        shape = [r.count("&") + 1 for r in matrix[2].split("\\\\") if r.strip()]
        rows = node.findall(".//" + M + "mr")
        if shape != [len(r.findall(M + "e")) for r in rows]:
            return "matrix", "Matrix dimensions changed"
        for raw, row in zip([r for r in matrix[2].split("\\\\") if r.strip()], rows, strict=True):
            for entry, cell in zip(raw.split("&"), row.findall(M + "e"), strict=True):
                if re.fullmatch(r"[a-zA-Z0-9+.\s-]+", entry) and compact(entry) != compact(
                    "".join(cell.itertext())
                ):
                    return "matrix", "Matrix entry changed"
    # Persian text, including ZWNJ, must survive even in unsupported macros.
    visible = "".join(v.text or "" for v in node.iter(M + "t"))
    words = re.findall(r"[آ-ی\u200c]+", text)
    if any(visible.count(w) < text.count(w) for w in set(words)):
        return "text", "Persian text or digits changed"
    if not re.search(
        r"\\(?:begin|end|tag|hspace|kern|color|xrightarrow|text|operatorname|math\w*)", text
    ):

        def atoms(s):
            return Counter(
                x
                for x in compact(s)
                if x in "+-" or x.isdecimal() or unicodedata.category(x) == "Ll" and x.isascii()
            )

        literals = re.sub(r"\\[a-zA-Z]+", "", text)
        if atoms(literals) - atoms(visible):
            return "tokens", "Missing number, sign or variable"
    return "partial", ""
