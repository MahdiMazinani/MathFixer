param(
    [string]$Python = ""
)

$ErrorActionPreference = "Stop"
$projectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location $projectRoot

if ([string]::IsNullOrWhiteSpace($Python)) {
    $venvPython = Join-Path $projectRoot ".venv\Scripts\python.exe"
    $Python = if (Test-Path $venvPython) { $venvPython } else { "python" }
}
Write-Host "Using Python: $Python"

$pandocCommand = Get-Command pandoc.exe -ErrorAction SilentlyContinue
if (-not $pandocCommand) {
    throw "Pandoc was not found. Install Pandoc first and reopen PowerShell."
}
$pandocPath = $pandocCommand.Source
$pandocVersion = (& $pandocPath --version | Select-Object -First 1)
Write-Host "Bundling $pandocVersion from $pandocPath"

& $Python -m pip install -e ".[gui,ocr]" pyinstaller
if ($LASTEXITCODE) { throw "Dependency installation failed" }
& $Python scripts/prepare_ocr.py build/formula_models
if ($LASTEXITCODE) { throw "OCR model verification failed" }
& $Python -m PyInstaller `
    --noconfirm `
    --clean `
    --onedir `
    --windowed `
    --name MathFixer `
    --paths src `
    --add-binary "$pandocPath;." `
    --add-data "src/mathfixer/resources/mathfixer-logo.svg;mathfixer/resources" `
    --add-data "THIRD_PARTY_NOTICES.md;." `
    --collect-data rapid_latex_ocr `
    --collect-binaries onnxruntime `
    --add-data "build/formula_models;formula_models" `
    --collect-all ziamath `
    --collect-all ziafont `
    --collect-all latex2mathml `
    scripts/mathfixer_gui.py

if ($LASTEXITCODE) { throw "Application build failed" }
Copy-Item THIRD_PARTY_NOTICES.md dist/THIRD_PARTY_NOTICES.md -Force
Write-Host "Build completed: dist/MathFixer/MathFixer.exe"
Write-Host "Pandoc is embedded; the destination computer does not need a separate Pandoc installation."
