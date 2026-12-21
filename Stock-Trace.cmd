@echo off
setlocal
cd /d "%~dp0"
echo X100F 2.12 bounded stock ARM trace - virtual CPU only
python -B -m tools.x100f_stock_lab %*
if errorlevel 1 echo Stock trace failed or stopped at an unqualified boundary.
echo.
pause
endlocal
