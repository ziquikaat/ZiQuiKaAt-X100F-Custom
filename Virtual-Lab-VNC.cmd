@echo off
setlocal
cd /d "%~dp0"
python -B standalone\virtual_lab_vnc.py --minutes 60
if errorlevel 1 pause
endlocal
