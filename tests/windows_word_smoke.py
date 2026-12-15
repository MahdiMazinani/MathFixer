"""Run on an isolated Windows desktop with Word. Overwrites the clipboard."""

import os
import sys
import tempfile
from pathlib import Path

from mathfixer.pandoc_backend import _run_bounded
from mathfixer.word_transfer import WORD_SCRIPT, make_equation

if sys.platform != "win32":
    raise SystemExit("Windows required")

check = r"""
$ErrorActionPreference='Stop'
$body=[IO.File]::ReadAllText((Resolve-Path 'body.txt').Path)
$operation=[ScriptBlock]::Create($body)
if ($null -eq [Type]::GetTypeFromProgID('Word.Application')) {
    if ($env:GITHUB_ACTIONS -eq 'true') {
        Write-Host 'Word unavailable. Checked PowerShell syntax only.'
        exit 0
    }
    throw 'Install desktop Word first'
}
$word=$null
$doc=$null
try {
    $word=New-Object -ComObject Word.Application
    $word.Visible=$true
    $word.AutomationSecurity=3
    $doc=$word.Documents.Add()
    $doc.Content.Text='First (1)'
    $doc.Range(6,6).Select()
    $insert=$true
    & $operation
    if ($doc.OMaths.Count -ne 1 -or $doc.Content.Text -notmatch '\(1\)') {throw 'Insertion failed'}
    $insert=$false
    & $operation
    $end=$doc.Content.End - 1
    $doc.Range($end,$end).Paste()
    if ($doc.OMaths.Count -ne 2) {throw 'Native paste failed'}
    $doc.Repaginate()
    if ($doc.ComputeStatistics(2) -ne 1) {throw 'Unexpected pagination'}
    Write-Host "Verified editable OMML with Word $($word.Version) build $($word.Build)"
} finally {
    if ($null -ne $doc) { $doc.Close(0) }
    if ($null -ne $word) { $word.Quit(0) }
}
"""


def run():
    shell = Path(os.environ["SYSTEMROOT"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    with tempfile.TemporaryDirectory() as work:
        root = Path(work)
        make_equation(root / "equation.docx", r"\frac{-b\pm\sqrt{b^2-4ac}}{2a}")
        # Exercise the production transfer body against only the disposable Word instance.
        body = WORD_SCRIPT.replace(
            "$word = [Runtime.InteropServices.Marshal]::GetActiveObject('Word.Application')", ""
        )
        (root / "body.txt").write_text(body, encoding="utf-8")
        result = _run_bounded(
            [str(shell), "-NoProfile", "-NonInteractive", "-Command", check], timeout=60, cwd=root
        )
        print(result.stdout)
        if result.returncode:
            raise RuntimeError(result.stderr)


if __name__ == "__main__":
    if "--disposable-desktop" not in sys.argv:
        raise SystemExit("This replaces the clipboard. Use --disposable-desktop on a test PC.")
    run()
