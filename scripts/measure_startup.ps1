# Compare the first visible main window, including unpacking and Python boot.
$ErrorActionPreference = 'Stop'
$root = Join-Path $env:RUNNER_TEMP 'baseline'
New-Item $root -ItemType Directory -Force | Out-Null
$zip = Join-Path $root 'old.zip'
Invoke-WebRequest 'https://github.com/MahdiMazinani/MathFixer/releases/download/v2.3.0/MathFixer-Windows-Portable.zip' -OutFile $zip
if ((Get-FileHash $zip).Hash -ne 'f997259f4150420aa00bd4c695f8b59beec6da69453db2e203f5249d03afbf57') { throw 'Baseline hash differs' }
Expand-Archive $zip -DestinationPath $root
function Measure-Window([string]$file) {
    $full = (Resolve-Path $file).Path
    $clock = [Diagnostics.Stopwatch]::StartNew()
    $app = Start-Process -FilePath $full -PassThru
    try {
        do {
            # Onefile has a parent bootloader and a separate GUI child.
            $window = Get-Process -Name MathFixer -ErrorAction SilentlyContinue |
                Where-Object { $_.MainWindowHandle -ne 0 -and $_.Path -eq $full -and $_.MainWindowTitle -like '*MathFixer*' } |
                Select-Object -First 1
            if ($window) {
                $elapsed = $clock.ElapsedMilliseconds
                Start-Sleep -Milliseconds 750
                $null = $window.CloseMainWindow()
                if (!$app.WaitForExit(15000)) { throw "Window did not close" }
                if ($app.ExitCode -ne 0) { throw "Application returned $($app.ExitCode)" }
                return $elapsed
            }
            Start-Sleep -Milliseconds 30
        } until ($clock.Elapsed.TotalSeconds -gt 60 -or $app.HasExited)
        throw "Window not visible for $file"
    } finally {
        if (!$app.HasExited) { $app.Kill($true) }
    }
}
foreach ($i in 1..3) {
    $old = Measure-Window (Join-Path $root 'MathFixer.exe')
    $new = Measure-Window 'dist/MathFixer/MathFixer.exe'
    Write-Host "WINDOW_MS trial=$i v2.3=$old v2.5=$new"
}
