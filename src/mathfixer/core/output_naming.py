from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path


def choose_available_output(
    primary: Path,
    *,
    companion_suffixes: Iterable[str] = (),
) -> Path:
    """Return a non-conflicting output path without replacing an existing file."""
    suffixes = tuple(companion_suffixes)

    def conflicts(candidate: Path) -> bool:
        return candidate.exists() or any(
            candidate.with_suffix(suffix).exists() for suffix in suffixes
        )

    if not conflicts(primary):
        return primary
    counter = 2
    while True:
        candidate = primary.with_name(f"{primary.stem}_{counter}{primary.suffix}")
        if not conflicts(candidate):
            return candidate
        counter += 1


def choose_available_directory(primary: Path) -> Path:
    """Return a sibling directory name that does not already exist."""
    if not primary.exists():
        return primary
    counter = 2
    while True:
        candidate = primary.with_name(f"{primary.name}_{counter}")
        if not candidate.exists():
            return candidate
        counter += 1


def validate_outputs(
    sources: Iterable[Path], outputs: Iterable[Path | str | None], *, overwrite: bool
) -> None:
    """Check all targets before writing any file, including sidecars."""
    seen = {p.resolve() for p in sources}
    for path in outputs:
        if path is None:
            continue
        target = Path(path).expanduser().resolve()
        if target in seen:
            raise ValueError(f"Output collides with an input or another output: {target}")
        if target.exists() and (not overwrite or not target.is_file()):
            raise FileExistsError(target)
        seen.add(target)


def plan_output(
    source: Path,
    folder: Path,
    suffix: str,
    *,
    overwrite: bool = False,
    reports: bool = False,
    pdf: bool = False,
    latex: bool = False,
    reserved: set[Path] | None = None,
) -> Path:
    """Keep the stem unique across an entire batch, even in replace mode."""
    if "/" in suffix or "\\" in suffix:
        raise ValueError("An output suffix must not contain path separators.")
    companions = [".report.json", ".report.html"] if reports else []
    if pdf:
        companions.append(".pdf")
    if latex:
        companions.append(".tex")
    primary = folder / f"{source.stem}{suffix}{source.suffix.lower()}"
    candidate = primary
    index = 1
    while True:
        names = {p.resolve() for p in [candidate, *(candidate.with_suffix(s) for s in companions)]}
        if source.resolve() in names:
            raise ValueError("Output must be different from the source.")
        if not (names & (reserved or set())) and (overwrite or not any(p.exists() for p in names)):
            if reserved is not None:
                reserved.update(names)
            return candidate
        index += 1
        candidate = primary.with_name(f"{primary.stem}_{index}{primary.suffix}")


def project_paths(root: Path, reports: bool) -> tuple[Path, Path | None, Path | None]:
    if not reports:
        return root, None, None
    return root, Path(f"{root}.report.json"), Path(f"{root}.report.html")


def plan_project(root: Path, *, overwrite: bool, reports: bool, reserved: set[Path] | None = None):
    index = 1
    while True:
        target = root if index == 1 else root.with_name(f"{root.name}_{index}")
        paths = project_paths(target, reports)
        names = {p.resolve() for p in paths if p}
        if not names.intersection(reserved or set()) and (
            overwrite or not any(p.exists() for p in names)
        ):
            if reserved is not None:
                reserved.update(names)
            return paths
        index += 1
