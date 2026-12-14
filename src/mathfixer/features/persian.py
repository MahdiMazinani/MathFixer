from __future__ import annotations

import re

PERSIAN_TEXT = re.compile(r"[\u0600-\u06ff]")


def analyze_persian_latex(
    source: str, *, settings: str | None = None, check_settings: bool = True
) -> list[dict[str, str]]:
    if not PERSIAN_TEXT.search(source):
        return []
    findings: list[dict[str, str]] = []
    settings = source if settings is None else settings
    if check_settings and not re.search(
        r"\\usepackage\s*(?:\[[^\]]*\]\s*)?\{[^}]*\bxepersian\b", settings
    ):
        findings.append(
            {
                "code": "PERSIAN_PACKAGE",
                "message": "Persian text detected but xepersian is not loaded.",
                "suggestion": r"\usepackage{xepersian}",
            }
        )
    if check_settings and "\\settextfont" not in settings:
        findings.append(
            {
                "code": "PERSIAN_FONT",
                "message": "No Persian main font is configured.",
                "suggestion": r"\settextfont{Vazirmatn}",
            }
        )
    if check_settings and "\\setlatintextfont" not in settings:
        findings.append(
            {
                "code": "LATIN_FONT",
                "message": "No Latin companion font is configured.",
                "suggestion": r"\setlatintextfont{TeX Gyre Termes}",
            }
        )
    if source.count("\\begin{latin}") != source.count("\\end{latin}"):
        findings.append(
            {
                "code": "BIDI_ENV",
                "message": "An unclosed latin environment may break bidirectional layout.",
                "suggestion": r"\end{latin}",
            }
        )
    return findings
