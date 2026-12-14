from __future__ import annotations

import os
import tempfile
from pathlib import Path

from ..core.tasks import checkpoint
from ..pandoc_backend import PandocBackend, _run_bounded


def export_word_to_latex(
    input_path: str | os.PathLike[str],
    output_path: str | os.PathLike[str],
    *,
    pandoc_path: str | None = None,
    overwrite: bool = False,
) -> Path:
    source = Path(input_path).expanduser().resolve()
    target = Path(output_path).expanduser().resolve()
    if source.suffix.lower() not in {".docx", ".docm"} or not source.is_file():
        raise ValueError("Word to LaTeX export requires an existing DOCX or DOCM file.")
    if target.suffix.lower() != ".tex":
        raise ValueError("LaTeX output must use the .tex extension.")
    target.parent.mkdir(parents=True, exist_ok=True)
    backend = PandocBackend(pandoc_path)
    if target.exists() and not overwrite:
        raise FileExistsError(target)
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        staged = Path(tmp, target.name)
        process = _run_bounded(
            [
                backend.executable,
                str(source),
                "--from=docx",
                "--to=latex",
                "--standalone",
                "--output",
                str(staged),
            ],
            timeout=180,
        )
        if process.returncode or not staged.is_file():
            raise RuntimeError(
                "Pandoc could not export Word to LaTeX. " + process.stderr.strip()[-1000:]
            )
        checkpoint()
        os.replace(staged, target)
    return target
