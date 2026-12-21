@echo off
setlocal
cd /d "%~dp0"
python -B standalone\virtual_lab.py
if errorlevel 1 (
  echo Virtual Lab failed. Close this window after reviewing the error.
  pause
)
endlocal
