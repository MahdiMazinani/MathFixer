from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from .docx_engine import ScanResult
from .features.latex_project import LatexFinding, LatexReport
from .models import FormulaCandidate, FormulaKind


@dataclass
class QueueItem:
    path: Path
    candidates: list[FormulaCandidate] = field(default_factory=list)
    enabled_ids: set[str] | None = None
    overrides: dict[str, str] = field(default_factory=dict)
    status_key: str = "state_ready"
    output: Path | None = None
    pdf_output: Path | None = None
    html_report: Path | None = None
    latex_output: Path | None = None
    findings: list[LatexFinding] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    converted: int = 0
    scanned: bool = False
    last_scan: ScanResult | None = None
    error: str = ""
    progress_value: int = 0
    progress_detail: str = ""

    @property
    def selected(self):
        if self.enabled_ids is not None:
            return self.enabled_ids
        return {item.candidate_id for item in self.candidates if item.enabled}

    def store(self, report):
        self.converted = report.converted
        self.scanned = True
        if isinstance(report, LatexReport):
            self.candidates = [
                FormulaCandidate(
                    part=c.file or self.path.name,
                    paragraph_index=max(0, c.line - 1),
                    start=c.start,
                    end=c.end,
                    source=c.before,
                    normalized=c.after,
                    kind=FormulaKind.LATEX_INLINE,
                    display=False,
                    confidence=1.0,
                    repairs=[c.reason],
                    candidate_id=c.change_id,
                    context=c.context,
                    status=c.status,
                )
                for c in report.changes
            ]
            self.findings = report.findings
            self.warnings = []
        else:
            self.candidates = report.candidates
            self.findings = []
            self.warnings = [w.message for w in report.warnings]
        current = {c.candidate_id for c in self.candidates}
        if self.enabled_ids is not None:
            self.enabled_ids.intersection_update(current)
        self.overrides = {k: v for k, v in self.overrides.items() if k in current}


def queue_totals(items):
    return {
        "found": sum(len(i.candidates) + len(i.findings) for i in items),
        "fixed": sum(i.converted for i in items),
        "warnings": sum(len(i.findings) + len(i.warnings) for i in items),
        "outputs": sum(bool(i.output) + bool(i.pdf_output) + bool(i.latex_output) for i in items),
    }
