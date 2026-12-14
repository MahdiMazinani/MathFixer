from __future__ import annotations

import hashlib
import os
import re
import shutil
import tempfile
from dataclasses import asdict, dataclass, field
from pathlib import Path

from ..core.output_naming import validate_outputs
from ..core.project_output import MARKER, check_project, publish_project
from ..core.reporting import write_html_report, write_json_report
from ..core.tasks import checkpoint
from ..pandoc_backend import _run_bounded
from ..plugins.sdk import PluginContext, PluginManager
from ..plugins.template_adapter import load_template_adapter
from ..plugins.thesis import THESIS_PROFILES
from .latex_log import parse_latex_log
from .latex_workspace import build_latex_workspace
from .persian import PERSIAN_TEXT, analyze_persian_latex
from .tex_regions import fractions

PACKAGE_HINTS = {
    r"\begin{align": ("amsmath", r"\usepackage{amsmath}"),
    r"\includegraphics": ("graphicx", r"\usepackage{graphicx}"),
    r"\mathbb": ("amssymb", r"\usepackage{amssymb}"),
}


@dataclass(slots=True)
class LatexChange:
    before: str
    after: str
    reason: str
    line: int
    file: str = ""
    start: int = 0
    end: int = 0
    change_id: str = ""
    applied: bool = False
    context: str = ""
    status: str = "pending"


@dataclass(slots=True)
class LatexFinding:
    code: str
    message: str
    suggestion: str = ""
    line: int | None = None
    severity: str = "warning"
    file: str = ""
    plugin: str = ""


@dataclass(slots=True)
class LatexReport:
    input_path: str
    thesis_profile: str = "generic"
    output_path: str = ""
    detected: int = 0
    converted: int = 0
    skipped: int = 0
    changes: list[LatexChange] = field(default_factory=list)
    findings: list[LatexFinding] = field(default_factory=list)
    pdf_path: str = ""
    success: bool = False

    def to_dict(self) -> dict:
        candidates = [
            {
                "source": item.before,
                "normalized": item.after,
                "repairs": [item.reason],
                "part": item.file or Path(self.input_path).name,
                "paragraph_index": max(0, item.line - 1),
                "candidate_id": item.change_id,
                "status": item.status,
                "enabled": item.applied if self.output_path else True,
            }
            for item in self.changes
        ]
        data = asdict(self)
        for change in data["changes"]:
            change.pop("context", None)
        return {**data, "candidates": candidates}


def _line_number(source: str, offset: int) -> int:
    return source.count("\n", 0, offset) + 1


def analyze_latex(
    path: str | os.PathLike[str],
    *,
    thesis_profile: str = "generic",
    template_adapter_path: str | os.PathLike[str] | None = None,
    plugin_manager: PluginManager | None = None,
    _workspace=None,
) -> LatexReport:
    source_path = Path(path).expanduser().resolve()
    if source_path.suffix.lower() != ".tex" or not source_path.is_file():
        raise ValueError("LaTeX analysis requires an existing .tex file.")
    workspace = _workspace or build_latex_workspace(source_path)
    source = "\n".join(unit.active for unit in workspace.sources)
    known_profiles = {profile.key for profile in THESIS_PROFILES}
    if thesis_profile not in known_profiles:
        raise ValueError(f"Unknown thesis profile: {thesis_profile}")
    report = LatexReport(input_path=str(source_path), thesis_profile=thesis_profile)
    if (
        thesis_profile != "generic"
        and not any(source_path.parent.glob("*.cls"))
        and not any(source_path.parent.glob("*.sty"))
    ):
        report.findings.append(
            LatexFinding(
                "THESIS_TEMPLATE_MISSING",
                "A university compatibility profile was selected, but no local .cls or .sty template was found.",
                "Place the licensed or university-provided template beside the TEX project.",
            )
        )
    checked_persian = False
    for unit in workspace.sources:
        checkpoint()
        for start, end, fixed, reason in fractions(unit.text, unit.active):
            report.changes.append(
                LatexChange(
                    unit.text[start:end],
                    fixed,
                    reason,
                    _line_number(unit.text, start),
                    unit.relative_path,
                    start,
                    end,
                    context=unit.text[max(0, start - 60) : end + 60],
                )
            )
        for token, (package, command) in PACKAGE_HINTS.items():
            if token in unit.active and not re.search(
                rf"\\usepackage(?:\[[^]]*\])?\{{[^}}]*\b{package}\b[^}}]*\}}", source
            ):
                report.findings.append(
                    LatexFinding(
                        "MISSING_PACKAGE",
                        f"{package} appears to be required.",
                        command,
                        file=unit.relative_path,
                    )
                )
        for item in analyze_persian_latex(
            unit.active, settings=source, check_settings=not checked_persian
        ):
            report.findings.append(
                LatexFinding(
                    item["code"], item["message"], item["suggestion"], file=unit.relative_path
                )
            )
        checked_persian |= bool(PERSIAN_TEXT.search(unit.active))
        groups = re.sub(r"\\[{}]", "", unit.active)
        if groups.count("{") != groups.count("}"):
            report.findings.append(
                LatexFinding(
                    "UNBALANCED_BRACES",
                    "The source file has unbalanced curly braces.",
                    "Review the nearest LaTeX group before compiling.",
                    severity="error",
                    file=unit.relative_path,
                )
            )
        if len(re.findall(r"\\begin\{(?:tabular|longtable)\}", unit.active)) != len(
            re.findall(r"\\end\{(?:tabular|longtable)\}", unit.active)
        ):
            report.findings.append(
                LatexFinding(
                    "TABLE_ENVIRONMENT_MISMATCH",
                    "A tabular/longtable environment is not opened and closed consistently.",
                    "Match every table environment begin/end pair before compiling.",
                    severity="error",
                    file=unit.relative_path,
                )
            )
    for item in workspace.findings:
        report.findings.append(
            LatexFinding(
                item.code, item.message, item.suggestion, item.line, item.severity, item.file
            )
        )
    log_path = source_path.with_suffix(".log")
    if log_path.is_file():
        for item in parse_latex_log(log_path.read_text(encoding="utf-8", errors="replace")):
            report.findings.append(
                LatexFinding(
                    str(item["code"]),
                    str(item["message"]),
                    str(item["suggestion"]),
                    line=item.get("line"),
                    severity=str(item["severity"]),
                    file=str(item.get("file") or source_path.name),
                )
            )
    context = PluginContext(
        project_root=workspace.root,
        main_file=workspace.main,
        sources=workspace.source_map,
        metadata={"thesis_profile": thesis_profile},
    )
    plugins = plugin_manager or PluginManager().discover()
    if template_adapter_path:
        plugins.plugins.append(load_template_adapter(template_adapter_path))
    for item in plugins.analyze(context):
        report.findings.append(
            LatexFinding(
                item.code,
                item.message,
                item.suggestion,
                item.line,
                item.severity,
                item.file,
                item.plugin,
            )
        )
    for error in plugins.load_errors:
        report.findings.append(
            LatexFinding(
                "PLUGIN_LOAD_ERROR",
                error,
                "Update or remove the incompatible plugin.",
                severity="warning",
            )
        )
    for change in report.changes:
        identity = hashlib.sha256(
            f"{change.start}:{change.before}:{change.context}".encode()
        ).hexdigest()[:16]
        change.change_id = f"tex:{change.file}:{identity}"
    report.detected = len(report.changes) + len(report.findings)
    return report


def _apply_latex_changes(
    source: str,
    changes: list[LatexChange],
    *,
    enabled_change_ids: set[str] | None = None,
    change_overrides: dict[str, str] | None = None,
) -> str:
    overrides = change_overrides or {}
    chunks = []
    end = len(source)
    for change in sorted(changes, key=lambda item: item.start, reverse=True):
        enabled = enabled_change_ids is None or change.change_id in enabled_change_ids
        checkpoint()
        if not enabled:
            change.status = "disabled"
            continue
        replacement = overrides.get(change.change_id, change.after).strip()
        if not replacement or len(replacement) > 100_000:
            raise ValueError(f"Invalid replacement for LaTeX change {change.change_id}")
        if change.end > end or source[change.start : change.end] != change.before:
            raise RuntimeError(
                f"LaTeX source changed after analysis at {change.file}:{change.line}; rescan before repair."
            )
        chunks.extend((source[change.end : end], replacement))
        end = change.start
        change.after = replacement
        change.applied = True
        change.status = "converted"
    chunks.append(source[:end])
    return "".join(reversed(chunks))


def _compile(source: Path, cwd: Path) -> Path:
    engine = shutil.which("xelatex")
    if not engine:
        raise RuntimeError("XeLaTeX was not found.")
    pdf = source.with_suffix(".pdf")
    pdf.unlink(missing_ok=True)
    process = _run_bounded(
        [
            engine,
            "-no-shell-escape",
            "-interaction=nonstopmode",
            "-halt-on-error",
            f"-output-directory={source.parent}",
            str(source),
        ],
        cwd=cwd,
        timeout=180,
    )
    if process.returncode or not pdf.is_file():
        raise RuntimeError("XeLaTeX could not build the PDF. " + process.stdout[-1200:])
    return pdf


def repair_latex(
    input_path: str | os.PathLike[str],
    output_path: str | os.PathLike[str],
    *,
    overwrite: bool = False,
    create_pdf: bool = False,
    report_path: str | os.PathLike[str] | None = None,
    html_report_path: str | os.PathLike[str] | None = None,
    language: str = "en",
    thesis_profile: str = "generic",
    template_adapter_path: str | os.PathLike[str] | None = None,
    enabled_change_ids: set[str] | None = None,
    change_overrides: dict[str, str] | None = None,
    extra_findings: list[LatexFinding] | None = None,
) -> LatexReport:
    source_path = Path(input_path).expanduser().resolve()
    target = Path(output_path).expanduser().resolve()
    if source_path == target:
        raise ValueError("Output must be different from the source file.")
    if target.exists() and not overwrite:
        raise FileExistsError(target)
    workspace = build_latex_workspace(source_path)
    report = analyze_latex(
        source_path,
        _workspace=workspace,
        thesis_profile=thesis_profile,
        template_adapter_path=template_adapter_path,
    )
    validate_outputs(
        [unit.path for unit in workspace.sources],
        [target, report_path, html_report_path, target.with_suffix(".pdf") if create_pdf else None],
        overwrite=overwrite,
    )
    source = source_path.read_bytes().decode("utf-8")
    report.findings.extend(extra_findings or [])
    report.detected = len(report.changes) + len(report.findings)
    for change in report.changes:
        if change.file != source_path.name:
            change.status = "outside_scope"
    main_name = source_path.name
    main_changes = [change for change in report.changes if change.file == main_name]
    repaired = _apply_latex_changes(
        source,
        main_changes,
        enabled_change_ids=enabled_change_ids,
        change_overrides=change_overrides,
    )
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".mathfixer-", dir=target.parent) as tmp:
        staged = Path(tmp) / target.name
        staged.write_bytes(repaired.encode("utf-8"))
        if create_pdf:
            built = _compile(staged, target.parent)
        checkpoint()
        os.replace(staged, target)
        if create_pdf:
            pdf = target.with_suffix(".pdf")
            os.replace(built, pdf)
            report.pdf_path = str(pdf)
    report.output_path = str(target)
    report.converted = sum(change.applied for change in report.changes)
    report.skipped = len(report.changes) - report.converted
    report.success = True
    data = report.to_dict()
    if report_path:
        write_json_report(Path(report_path), data)
    if html_report_path:
        write_html_report(Path(html_report_path), data, language=language)
    return report


def repair_latex_workspace(
    main_path: str | os.PathLike[str],
    output_directory: str | os.PathLike[str],
    *,
    overwrite: bool = False,
    create_pdf: bool = False,
    report_path: str | os.PathLike[str] | None = None,
    html_report_path: str | os.PathLike[str] | None = None,
    language: str = "en",
    thesis_profile: str = "generic",
    template_adapter_path: str | os.PathLike[str] | None = None,
    enabled_change_ids: set[str] | None = None,
    change_overrides: dict[str, str] | None = None,
    extra_findings: list[LatexFinding] | None = None,
) -> LatexReport:
    source_path = Path(main_path).expanduser().resolve()
    workspace = build_latex_workspace(source_path)
    target_root = Path(output_directory).expanduser().resolve()
    check_project(source_path, target_root, overwrite)
    for path in (report_path, html_report_path):
        if path and (
            Path(path).resolve().is_relative_to(target_root)
            or Path(path).resolve().is_relative_to(workspace.root)
        ):
            raise ValueError("Project reports must be outside the input and output projects.")
    validate_outputs(
        [unit.path for unit in workspace.sources],
        [report_path, html_report_path],
        overwrite=overwrite,
    )
    target_root.parent.mkdir(parents=True, exist_ok=True)
    report = analyze_latex(
        source_path,
        _workspace=workspace,
        thesis_profile=thesis_profile,
        template_adapter_path=template_adapter_path,
    )
    staging = Path(tempfile.mkdtemp(prefix=f".{target_root.name}-", dir=target_root.parent))
    report.findings.extend(extra_findings or [])
    report.detected = len(report.changes) + len(report.findings)
    published = False
    try:

        def copy_file(src, dst):
            checkpoint()
            return shutil.copy2(src, dst)

        shutil.copytree(
            workspace.root,
            staging,
            dirs_exist_ok=True,
            symlinks=True,
            copy_function=copy_file,
            ignore=shutil.ignore_patterns(MARKER, ".git", ".venv", "__pycache__", "*.aux", "*.toc"),
        )
        changes_by_file: dict[str, list[LatexChange]] = {}
        for change in report.changes:
            changes_by_file.setdefault(change.file, []).append(change)
        for relative, changes in changes_by_file.items():
            output_source = staging / relative
            text = output_source.read_bytes().decode("utf-8")
            text = _apply_latex_changes(
                text,
                changes,
                enabled_change_ids=enabled_change_ids,
                change_overrides=change_overrides,
            )
            output_source.write_bytes(text.encode("utf-8"))
        main_relative = source_path.relative_to(workspace.root)
        if create_pdf:
            _compile(staging / main_relative, staging)
        publish_project(source_path, staging, target_root, overwrite)
        published = True
        report.output_path = str(target_root / main_relative)
        report.converted = sum(change.applied for change in report.changes)
        report.skipped = len(report.changes) - report.converted
        if create_pdf:
            report.pdf_path = str(target_root / main_relative.with_suffix(".pdf"))
        report.success = True
        data = report.to_dict()
        if report_path:
            write_json_report(Path(report_path), data)
        if html_report_path:
            write_html_report(Path(html_report_path), data, language=language)
        return report
    finally:
        if not published and staging.exists():
            shutil.rmtree(staging)
