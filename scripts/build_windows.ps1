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

# Chocolatey exposes a launcher in bin. Ship an actual executable, even on clean PCs.
& $Python -m pip install -e ".[gui]" pyinstaller pypandoc-binary==1.17
if ($LASTEXITCODE) { throw "Dependency installation failed" }
$pandocPath = & $Python -c "import pypandoc,pathlib; print(pathlib.Path(pypandoc.__file__).parent / 'files' / 'pandoc.exe')"
if (!(Test-Path $pandocPath) -or (Get-Item $pandocPath).Length -lt 10000000) { throw "Missing full Pandoc binary" }
Write-Host "Bundling $pandocPath"
& $Python scripts/make_icon.py
if ($LASTEXITCODE) { throw "Icon generation failed" }
& $Python -m PyInstaller `
    --noconfirm `
    --clean `
    --onedir `
    --windowed `
    --icon build/MathFixer.ico `
    --name MathFixer `
    --paths src `
    --add-binary "$pandocPath;." `
    --add-data "src/mathfixer/resources;mathfixer/resources" `
    --add-data "THIRD_PARTY_NOTICES.md;." `
    --exclude-module numpy `
    --exclude-module pypandoc `
    --collect-all ziamath `
    --collect-all ziafont `
    --collect-all latex2mathml `
    scripts/mathfixer_gui.py

if ($LASTEXITCODE) { throw "Application build failed" }
# Only raster widgets and SVG previews are used.
Remove-Item 'dist/MathFixer/_internal/PySide6/opengl32sw.dll' -Force -ErrorAction SilentlyContinue
Copy-Item THIRD_PARTY_NOTICES.md dist/THIRD_PARTY_NOTICES.md -Force
Write-Host "Build completed: dist/MathFixer/MathFixer.exe"
Write-Host "Pandoc is embedded; the destination computer does not need a separate Pandoc installation."
$unwanted = Get-ChildItem dist/MathFixer -Recurse | Where-Object { $_.Name -match '^(cv2|onnxruntime|numpy|formula_models|tokenizers)|\.onnx$' }
if ($unwanted) { throw "OCR dependencies leaked into the core application: $unwanted" }
Write-Host "CORE_BYTES=$((Get-ChildItem dist/MathFixer -File -Recurse | Measure-Object Length -Sum).Sum)"
