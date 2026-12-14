from __future__ import annotations

import html
import json
import os
import tempfile
from collections.abc import Iterable
from pathlib import Path
from typing import Any


def _atomic_text_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        mode="w",
        encoding="utf-8",
        prefix=f".{path.stem}-",
        suffix=path.suffix,
        dir=path.parent,
        delete=False,
    ) as handle:
        temporary = Path(handle.name)
        handle.write(text)
    try:
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def write_json_report(path: Path, data: dict[str, Any]) -> None:
    _atomic_text_write(path, json.dumps(data, ensure_ascii=False, indent=2))


def _change_rows(candidates: Iterable[dict[str, Any]], rtl: bool = False) -> str:
    rows: list[str] = []
    for item in candidates:
        repairs = item.get("repairs") or []
        status = item.get("status", "converted" if item.get("enabled", True) else "disabled")
        label = {
            "converted": ("Applied", "اعمال شد"),
            "disabled": ("Skipped by user", "ردشده توسط کاربر"),
            "outside_scope": ("Outside single-file scope", "خارج از دامنهٔ تک‌فایل"),
            "failed": ("Conversion failed", "تبدیل نشد"),
            "pending": ("Pending", "در انتظار"),
            "needs_review": ("Needs review", "نیازمند بازبینی"),
        }.get(status, (status, status))[int(rtl)]
        reason = " · ".join(
            [
                label,
                str(item.get("representation", "")),
                str(item.get("validation_level", "")),
                *map(str, repairs),
                str(item.get("detail", "")),
            ]
        ).rstrip(" ·")
        after = item.get("normalized" if status == "converted" else "source", "")
        rows.append(
            "<tr>"
            f"<td><code>{html.escape(str(item.get('source', '')))}</code></td>"
            f"<td><code>{html.escape(str(after))}</code></td>"
            f"<td>{html.escape(reason)}</td>"
            f"<td>{html.escape(str(item.get('part', '')))} · {int(item.get('paragraph_index', 0)) + 1}</td>"
            "</tr>"
        )
    return "".join(rows) or '<tr><td colspan="4">No changes were required.</td></tr>'


def _finding_rows(findings: Iterable[dict[str, Any]]) -> str:
    rows: list[str] = []
    for item in findings:
        location = str(item.get("file") or item.get("part") or "")
        line = item.get("line")
        if line is None and item.get("paragraph_index") is not None:
            line = int(item["paragraph_index"]) + 1
        if line is not None:
            location = f"{location}:{line}" if location else f"line {line}"
        severity = str(item.get("severity", "warning")).lower()
        suggestion = item.get("suggestion") or item.get("formula") or ""
        rows.append(
            f'<tr class="severity-{html.escape(severity)}">'
            f"<td><code>{html.escape(str(item.get('code', 'DIAGNOSTIC')))}</code></td>"
            f"<td>{html.escape(str(item.get('message', '')))}</td>"
            f"<td>{html.escape(str(suggestion))}</td>"
            f"<td>{html.escape(location or '-')}</td>"
            "</tr>"
        )
    return "".join(rows)


def write_html_report(path: Path, report: dict[str, Any], *, language: str = "en") -> None:
    rtl = language == "fa"
    title = "گزارش اصلاحات MathFixer" if rtl else "MathFixer repair report"
    labels = (
        (
            "قبل",
            "بعد",
            "دلیل",
            "محل",
            "یافت‌شده",
            "تبدیل‌شده",
            "ردشده",
            "هشدارها",
            "کد",
            "پیام",
            "پیشنهاد",
        )
        if rtl
        else (
            "Before",
            "After",
            "Reason",
            "Location",
            "Detected",
            "Converted",
            "Skipped",
            "Diagnostics",
            "Code",
            "Message",
            "Suggestion",
        )
    )
    (
        before,
        after,
        reason,
        location,
        detected,
        converted,
        skipped,
        diagnostics,
        code,
        message,
        suggestion,
    ) = labels
    document = html.escape(Path(str(report.get("input_path", ""))).name)
    findings = report.get("findings") or report.get("warnings") or []
    diagnostic_table = ""
    if findings:
        diagnostic_table = (
            f"<h2>{diagnostics}</h2><table><thead><tr><th>{code}</th><th>{message}</th>"
            f"<th>{suggestion}</th><th>{location}</th></tr></thead>"
            f"<tbody>{_finding_rows(findings)}</tbody></table>"
        )
    body = f"""<!doctype html>
<html lang="{"fa" if rtl else "en"}" dir="{"rtl" if rtl else "ltr"}">
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title>
<style>
body{{font-family:Segoe UI,Tahoma,sans-serif;margin:0;background:#f4f7fb;color:#172033}}
main{{max-width:1100px;margin:36px auto;padding:0 20px}}h1{{margin-bottom:4px}}.muted{{color:#607086}}
.cards{{display:grid;grid-template-columns:repeat(3,1fr);gap:12px;margin:24px 0}}.card{{background:white;border:1px solid #d9e2ec;border-radius:14px;padding:18px}}
.value{{font-size:28px;font-weight:750;color:#195cc7}}table{{width:100%;border-collapse:collapse;background:white;border-radius:14px;overflow:hidden}}
th,td{{padding:13px;text-align:{"right" if rtl else "left"};border-bottom:1px solid #e5eaf0;vertical-align:top}}th{{background:#eaf2fb}}code{{direction:ltr;unicode-bidi:isolate;white-space:pre-wrap;word-break:break-word;color:#7c2d12}}
.severity-error td:first-child{{border-inline-start:4px solid #dc2626}}.severity-warning td:first-child{{border-inline-start:4px solid #d97706}}
@media(max-width:700px){{.cards{{grid-template-columns:1fr}}table{{font-size:13px}}}}
</style><main><h1>{title}</h1><div class="muted">{document}</div>
<section class="cards"><div class="card"><div class="value">{report.get("detected", 0)}</div>{detected}</div>
<div class="card"><div class="value">{report.get("converted", 0)}</div>{converted}</div>
<div class="card"><div class="value">{report.get("skipped", 0)}</div>{skipped}</div></section>
<table><thead><tr><th>{before}</th><th>{after}</th><th>{reason}</th><th>{location}</th></tr></thead>
<tbody>{_change_rows(report.get("candidates", []), rtl)}</tbody></table>
{diagnostic_table}
</main></html>"""
    _atomic_text_write(path, body)
