$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$bundled = Join-Path $env:USERPROFILE '.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe'
if (Test-Path -LiteralPath $bundled) {
    $python = $bundled
} else {
    $python = (Get-Command python -ErrorAction Stop).Source
}
& $python -c 'import numpy, scipy, matplotlib, pyaudio'
if ($LASTEXITCODE -ne 0) {
    & $python -m pip install -r (Join-Path $PSScriptRoot 'requirements.txt')
    if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed.' }
}
& $python (Join-Path $PSScriptRoot 'lab2_1.py') --record --play
if ($LASTEXITCODE -ne 0) { throw 'Recording or playback did not complete. See the error above.' }
