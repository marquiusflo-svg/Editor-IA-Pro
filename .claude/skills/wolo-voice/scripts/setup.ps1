# wolo-voice setup: Python 3.11 venv with PyTorch (CUDA 12.4) + Chatterbox Multilingual (MIT).
# Lives OUTSIDE the repo (default: ~/.wolo-voice/venv) so every worktree shares one install.
# Usage:  powershell -ExecutionPolicy Bypass -File .claude/skills/wolo-voice/scripts/setup.ps1
param(
  [string]$Home_ = $(if ($env:WOLO_VOICE_HOME) { $env:WOLO_VOICE_HOME } else { Join-Path $HOME ".wolo-voice" })
)
$ErrorActionPreference = "Stop"
$venv = Join-Path $Home_ "venv"
$py = Join-Path $venv "Scripts\python.exe"

if (-not (Get-Command uv -ErrorAction SilentlyContinue)) { throw "uv not found. Install: winget install astral-sh.uv" }
New-Item -ItemType Directory -Force $Home_ | Out-Null

if (-not (Test-Path $py)) {
  Write-Host "Creating venv (Python 3.11) at $venv"
  uv venv --python 3.11 $venv
}

# 1) Torch first, from the CUDA 12.4 index (RTX 30xx). chatterbox pins torch==2.6.0.
uv pip install --python $py "torch==2.6.0" "torchaudio==2.6.0" --index-url https://download.pytorch.org/whl/cu124
# 2) Chatterbox from GitHub master (has the V3 multilingual checkpoint); torch stays the CUDA build.
uv pip install --python $py "chatterbox-tts @ git+https://github.com/resemble-ai/chatterbox.git" soundfile pyloudnorm
# 3) Re-assert the CUDA torch in case a dependency pulled the CPU wheel.
uv pip install --python $py "torch==2.6.0" "torchaudio==2.6.0" --index-url https://download.pytorch.org/whl/cu124 --reinstall-package torch --reinstall-package torchaudio

& $py -c "import torch; print('torch', torch.__version__, 'cuda', torch.cuda.is_available(), torch.cuda.get_device_name(0) if torch.cuda.is_available() else '')"
Write-Host "wolo-voice ready. Python: $py"
