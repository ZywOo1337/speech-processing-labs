param([switch]$PlayOnly)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$bundled = Join-Path $env:USERPROFILE '.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe'
if (Test-Path -LiteralPath $bundled) { $python = $bundled }
else { $python = (Get-Command python -ErrorAction Stop).Source }
& $python -c 'import numpy, scipy, matplotlib, pyaudio'
if ($LASTEXITCODE -ne 0) {
    & $python -m pip install -r (Join-Path $PSScriptRoot 'requirements.txt')
    if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed.' }
}
if ($PlayOnly) { & $python (Join-Path $PSScriptRoot 'lab2_2.py') --play-only }
else { & $python (Join-Path $PSScriptRoot 'lab2_2.py') --play }
if ($LASTEXITCODE -ne 0) { throw 'Experiment did not complete. See the error above.' }
