# Runs wolo_voice.py with the wolo-voice venv. Usage (from the repo root):
#   .claude/skills/wolo-voice/scripts/wolo-voice.ps1 generate voice-scripts/my-video.json --ts src/compositions/myVideoVoice.ts
$home_ = $(if ($env:WOLO_VOICE_HOME) { $env:WOLO_VOICE_HOME } else { Join-Path $HOME ".wolo-voice" })
$py = Join-Path $home_ "venv\Scripts\python.exe"
if (-not (Test-Path $py)) { Write-Error "wolo-voice is not installed. Run: powershell -ExecutionPolicy Bypass -File .claude/skills/wolo-voice/scripts/setup.ps1"; exit 1 }
$env:PYTHONUTF8 = "1"
& $py (Join-Path $PSScriptRoot "wolo_voice.py") @args
exit $LASTEXITCODE
