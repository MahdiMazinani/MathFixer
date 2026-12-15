from __future__ import annotations

import subprocess
from dataclasses import dataclass
from pathlib import Path

from .core.reporting import write_html_report, write_json_report
from .core.tasks import checkpoint
from .docx_engine import convert_document, scan_document
from .features.latex_project import (
    LatexFinding,
    analyze_latex,
    repair_latex,
    repair_latex_workspace,
)
from .features.pdf_compare import compare_pdfs
from .features.word_to_latex import export_word_to_latex
from .models import ConversionWarning, DetectionMode


@dataclass(slots=True)
class UniversalScanResult:
    report: object


def scan_any_document(
    path: Path,
    *,
    mode: DetectionMode,
    ai_enabled: bool = False,
    ai_provider: str = "openai",
    thesis_profile: str = "generic",
    template_adapter_path=None,
    progress=None,
) -> UniversalScanResult:
    if path.suffix.lower() != ".tex":
        return scan_document(path, approve_preview=True, mode=mode, progress=progress)
    if progress:
        progress(20, "Analyzing LaTeX source")
    report = analyze_latex(
        path, thesis_profile=thesis_profile, template_adapter_path=template_adapter_path
    )
    if ai_enabled:
        from .features.ai_assistant import AIAnalysisError

        try:
            if progress:
                progress(45, "Waiting for the optional AI provider (timeout: 90 seconds)")
            from .gui import analyze_latex_with_configured_provider

            for item in analyze_latex_with_configured_provider(
                path.read_text(encoding="utf-8", errors="replace"),
                provider_name=ai_provider,
            ):
                report.findings.append(
                    LatexFinding(
                        "AI_SUGGESTION",
                        item.explanation or item.title,
                        item.suggestion,
                        line=item.line,
                        severity=item.severity,
                        file=path.name,
                        plugin=ai_provider,
                    )
                )
            if progress:
                progress(90, "AI diagnostics completed")
        except AIAnalysisError as exc:
            report.findings.append(LatexFinding("AI_UNAVAILABLE", str(exc), severity="warning"))
    checkpoint()
    report.detected = len(report.changes) + len(report.findings)
    if progress:
        progress(100, "LaTeX analysis completed")
    return UniversalScanResult(report)


def convert_latex_task(path: Path, output: Path, *, progress=None, **options):
    if progress:
        progress(15, "Repairing LaTeX source")
    result = repair_latex(path, output, **options)
    if progress:
        progress(100, "LaTeX repair completed")
    return result


def convert_latex_project_task(path: Path, output_directory: Path, *, progress=None, **options):
    if progress:
        progress(10, "Copying and repairing the complete LaTeX project")
    result = repair_latex_workspace(path, output_directory, **options)
    if progress:
        progress(100, "LaTeX project repair completed")
    return result


def compare_pdf_task(
    before: Path, after: Path, output_directory: Path, *, language="en", progress=None
):
    from tempfile import TemporaryDirectory, mkdtemp

    from .pdf_export import export_docx_to_pdf

    with TemporaryDirectory(prefix="mathfixer-pdf-") as work:
        paths = []
        engine = "auto"
        for index, path in enumerate((before, after)):
            checkpoint()
            if path.suffix.lower() != ".pdf":
                if progress:
                    progress(1 + index * 10, "Exporting Word to PDF")
                target = Path(work) / f"{index}.pdf"
                result = export_docx_to_pdf(path, target, engine=engine)
                engine = result.engine
                path = target
            paths.append(path)
        output = Path(mkdtemp(prefix="MathFixer-", dir=output_directory))

        def report(value, text):
            if progress:
                progress(20 + int(value * 0.8), text)

        try:
            result = compare_pdfs(
                *paths, output, progress=report, gallery=(before, after, language)
            )
        except BaseException:
            import shutil

            shutil.rmtree(output, ignore_errors=True)
            raise
        report(100, "Visual comparison completed")
        return result


def convert_word_task(
    path: Path,
    output: Path,
    *,
    latex_output_path: Path | None = None,
    progress=None,
    **options,
):
    report = convert_document(path, output, approve_preview=True, progress=progress, **options)
    if latex_output_path is not None:
        try:
            export_word_to_latex(
                output, latex_output_path, overwrite=options.get("overwrite", False)
            )
        except (RuntimeError, OSError, subprocess.SubprocessError) as exc:
            report.warnings.append(ConversionWarning("LATEX_EXPORT_FAILED", str(exc)))
            latex_output_path = None
            if options.get("report_path"):
                write_json_report(options["report_path"], report.to_dict())
            if options.get("html_report_path"):
                write_html_report(
                    options["html_report_path"],
                    report.to_dict(),
                    language=options.get("report_language", "en"),
                )
    return report, latex_output_path
