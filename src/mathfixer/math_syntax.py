"""Small, offset-preserving lexer for pasted math and balanced TeX arguments."""

from __future__ import annotations

import re
from dataclasses import dataclass

_PRICE = re.compile(r"\$\d+(?:[,.٫٬]\d+)*(?=$|[\s,;:.!?،؛؟)]|[-–—]\s*\$)")
_CODE = re.compile(
    r"(?P<fence>" + chr(96) + r"{1,3}).*?(?P=fence)|<code\b[^>]*>.*?</code>|https?://\S+",
    re.I | re.S,
)
_FUNCTION = re.compile(r"(?<![\\\w])(sin|cos|tan|ln|log|exp|arcsin|arctan)(?=\s*\()")
_BARE = re.compile(r"(?<![\\\w])(?:[dt]?frac|sqrt|binom)(?=\s*{)")
_RATIO = re.compile(r"\d+\s*/\s*\d+(?:\s*[+−*-]\s*\d+\s*/\s*\d+)+")
_CONTROL = re.compile("[\u00ad\u200b\u200e\u200f\u202a-\u202e\u2066-\u2069\ufeff]")
_PLAIN = re.compile(r"[\w\s()+−*/=^.,٫-]+")
_EXPLICIT = re.compile(r"(?<!\\)\$(?!\$)|(?<!\\)\$\$|\\[\[\]()]")


def masked_text(text):
    """Mask code and prices, retaining original character indices and math closers."""
    buf = list(text)
    excluded = []
    for match in _CODE.finditer(text):
        excluded.append(match.span())
        buf[match.start() : match.end()] = " " * len(match[0])
    clean = "".join(buf)
    opening = None
    for m in _EXPLICIT.finditer(clean):
        token = m[0]
        if opening:
            if token == opening:
                opening = None
            continue
        if token == "$":
            price = _PRICE.match(clean, m.start())
            if price:
                # A plus can join two prices. Require a plausible *closing* dollar
                # before interpreting a numeric price-like opening as math.
                close = clean.find("$", price.end())
                tail = clean[price.end() : close] if close >= 0 else ""
                has_operator = re.match(r"\s*(?:[+*/^_=<>−×÷≤≥±-]|\\[a-zA-Z])", tail)
                prose = re.search(r"[.!?،؛]\s+|(?<![\\a-zA-Z])[a-zA-Z]{4,}\s", tail)
                if (
                    not has_operator
                    or prose
                    or not tail.strip()
                    or close < 0
                    or clean[close + 1 : close + 2].isalnum()
                ):
                    buf[m.start()] = " "
                    continue
        opening = {"$": "$", "$$": "$$", r"\(": r"\)", r"\[": r"\]"}.get(token)
    return "".join(buf), excluded


def pasted_expression(text):
    if re.fullmatch(r"[a-zA-Zα-ωΑ-Ω]\s*[∈∉]\s*[\[(][^\n]{1,60},[^\n]{1,60}[])]", text):
        return True
    if (
        re.fullmatch(r"[A-Za-zα-ωΑ-Ω\d²³⁰⁴-⁹₀-₉()∑∫√±+−=×÷*/^.,٫ ≤≥-]{2,160}", text)
        and re.search(r"[²³⁰⁴-⁹₀-₉√∫∑]", text)
        and not re.search("[A-Za-z]{3}", text)
    ):
        return True
    return bool(
        _RATIO.fullmatch(text)
        or _BARE.match(text)
        or (_FUNCTION.search(text) and _PLAIN.fullmatch(text))
        or re.fullmatch(r"\\(?:frac|sqrt)\s*\{.+", text)
        or re.fullmatch(r"[\w²³₀-₉]+\s*[=≤≥]\s*[\w²³₀-₉+−*/.٫ -]*\d", text)
        and not re.search(r"[a-zA-Zآ-ی]{3}", text)
    )


@dataclass(frozen=True)
class Group:
    start: int
    end: int


def groups(text):
    """Index balanced braces in a single pass, ignoring escaped braces."""
    stack = []
    result = {}
    for m in re.finditer(r"\\.|[{}]", text, re.S):
        if m[0] == "{":
            stack.append(m.start())
        elif m[0] == "}" and stack:
            pos = stack.pop()
            result[pos] = Group(pos, m.end())
    return result


def suggest(text, plain=False):
    changes = []
    cleaned = _CONTROL.sub("", text)
    if cleaned != text:
        changes.append("removed invisible formatting inside math")
    text = cleaned
    spans = groups(text)
    # Protect literal text and command names, including nested braces.
    opaque = [
        spans[m.end() - 1]
        for m in re.finditer(r"\\(?:text\w*|operatorname|mathrm|verb|url)\s*{", text)
        if m.end() - 1 in spans
    ]
    inserts = []
    for m in _BARE.finditer(text):
        if any(s.start < m.start() < s.end for s in opaque):
            continue
        pos = m.end()
        for _ in range(1 if m[0] == "sqrt" else 2):
            while pos < len(text) and text[pos].isspace():
                pos += 1
            if pos not in spans:
                break
            pos = spans[pos].end
        else:
            inserts.append(m.start())
    if inserts:
        for i in reversed(inserts):
            text = text[:i] + "\\" + text[i:]
        changes.append("restored missing command backslash")
    if plain and _RATIO.fullmatch(text):
        text = re.sub(r"(\d+)\s*/\s*(\d+)", r"\\frac{\1}{\2}", text)
        changes.append("inferred numeric fractions")
    if plain and _PLAIN.fullmatch(text) and _FUNCTION.search(text):
        text = _FUNCTION.sub(r"\\\1", text)
        changes.append("inferred function notation")
    return text, changes


def pasted_markup(value):
    """Recognize the representation, not a purported author or chat service."""
    if not re.match(r"<(?:\w+:)?math\b", value) or len(value) > 16384 or "<!" in value:
        return None
    from lxml import etree

    from .core.security import parse_xml

    def read(node):
        kind = etree.QName(node).localname
        if kind == "semantics" and len(node):
            for annotation in node[1:]:
                if etree.QName(annotation).localname == "annotation" and annotation.get(
                    "encoding", ""
                ).lower() in {"application/x-tex", "application/x-latex", "tex", "latex"}:
                    tex = (annotation.text or "").strip()
                    if (
                        tex
                        and len(tex) <= 2048
                        and not (node[0].text or "").strip()
                        and etree.QName(node[0]).localname == "mrow"
                        and len(node[0]) == 0
                    ):
                        return tex
            return read(node[0])
        if kind == "mspace":
            return " "
        if kind == "mtext" and not len(node) and re.fullmatch(r"[\w\s.,:+()-]+", node.text or ""):
            return r"\text{" + node.text + "}"
        if kind in ("mi", "mn", "mo") and not len(node):
            v = (node.text or "").strip()
            if re.fullmatch(r"[\w\s.+*/=−×÷≤≥±∞∫∑∏∂≠≈∈→,|\[\]()\-]+", v):
                return v
        if (node.text or "").strip() or any((c.tail or "").strip() for c in node):
            raise ValueError
        children = [read(x) for x in node]
        if kind == "mfenced" and children:
            a, b = node.get("open", "("), node.get("close", ")")
            if a not in ("(", "[", "|", "{", "") or b not in (")", "]", "|", "}", ""):
                raise ValueError
            sep = node.get("separators", ",").strip()
            if sep not in {"", ",", ";", "|"}:
                raise ValueError
            return (r"\{" if a == "{" else a) + sep.join(children) + (r"\}" if b == "}" else b)
        if kind == "mtable" and children:
            return r"\begin{matrix}" + r"\\".join(children) + r"\end{matrix}"
        if kind == "mtr" and children:
            return "&".join(children)
        if kind in ("msubsup", "munderover") and len(children) == 3:
            return "{" + children[0] + "}_{" + children[1] + "}^{" + children[2] + "}"
        if kind in ("math", "mrow", "mstyle", "mtd") and children:
            return "".join(children)
        if kind == "msqrt" and children:
            return r"\sqrt{" + "".join(children) + "}"
        if len(children) == 2:
            a, b = children
            if kind == "mroot":
                return r"\sqrt[" + b + "]{" + a + "}"
            if kind == "mover" and b == "→":
                return r"\vec{" + a + "}"
            if kind in ("munder", "mover"):
                return "{" + a + "}" + ("^" if kind == "mover" else "_") + "{" + b + "}"
            if kind == "mfrac":
                return rf"\frac{{{a}}}{{{b}}}"
            if kind in ("msup", "msub"):
                return "{" + a + "}" + ("^" if kind == "msup" else "_") + "{" + b + "}"
        raise ValueError

    try:
        root = parse_xml(value.encode())
        if not len(root) and root.text and root.text.strip():
            return root.text.strip(), "Wiki math"
        return read(root), "MathML"
    except (ValueError, TypeError, etree.XMLSyntaxError):
        return None
