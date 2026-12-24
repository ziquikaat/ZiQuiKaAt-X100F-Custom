@echo off
rem TaoThe-CreateCard.bat - ZiQuiKaAt X100F Custom (X100F Ver. 2.12) SD Card Builder. Vietnamese + English.
rem Builds ffsys.bin (2,048 B) and ffboot.bin (44,969,984 B) locally from official Fujifilm X100F 2.12
rem FPUPDATE.DAT + open-source builder\ziquikaat-x100f-212-v5.zqpatch (ZERO Fujifilm bytes).
setlocal EnableExtensions DisableDelayedExpansion
set "OLDCP="
for /f "tokens=*" %%a in ('chcp ^<nul') do for %%b in (%%a) do set "OLDCP=%%~b"
set "OLDCP=%OLDCP:.=%"
chcp 65001 <nul >nul
title ZiQuiKaAt X100F Custom - X100F 2.12 SD Card Builder
pushd "%~dp0"
set "PSModulePath="
set "PS=powershell -NoProfile -ExecutionPolicy Bypass"
set "OUTDIR=%~dp0out"
set "CHECK=import sys; sys.exit(0 if sys.version_info[:2] >= (3, 8) else 1)"

echo ====================================================================
echo  Tạo thẻ SD ZiQuiKaAt X100F Custom cho Fujifilm X100F (firmware 2.12)
echo  ZiQuiKaAt X100F Custom SD Card Builder for Fujifilm X100F (firmware 2.12)
echo ====================================================================
echo.
echo  Công cụ sẽ / This tool will:
echo   1. Hỏi bạn đồng ý điều khoản.         Ask you to accept the terms.
echo   2. Chỉ link tải FPUPDATE.DAT gốc.     Show the official FPUPDATE.DAT link.
echo   3. Kiểm SHA-256 file firmware.        Verify your download's SHA-256.
echo   4. Dựng ffsys.bin + ffboot.bin (~3s). Build ffsys.bin + ffboot.bin (~3 s).
echo   5. Tuỳ chọn chép an toàn vào thẻ SD.  Optionally copy safely to an SD card.
echo.
echo  Mẹo / Tip: Không cần cài Python? Mở trực tiếp ZiQuiKaAt-FujiOS-Builder.html!
echo             No Python? Open ZiQuiKaAt-FujiOS-Builder.html directly in your browser!
echo.
echo  ^>^> Nhấn phím bất kỳ để bắt đầu / Press any key to start
pause >nul

rem ------------------------------------------------------------ 1. terms
cls
type "TERMS.txt"
echo.
echo  (Cuộn lên để đọc hết điều khoản / Scroll up to read all terms)
call :ask ANS "Gõ yes rồi Enter để đồng ý điều khoản / Type yes, then Enter, to accept"
if /i not "%ANS%"=="yes" goto :declined

rem ------------------------------------------------------------ 2. firmware link & check
cls
echo ====================================================================
echo  Firmware cần tải / Official firmware to download
echo ====================================================================
echo  Tải đúng 1 file sau từ trang chính thức của Fujifilm:
echo  Download this exact file from Fujifilm's official website:
echo.
echo  [1] Fujifilm X100F  Ver. 2.12  FPUPDATE.DAT  53.544.672 byte
echo      Trang / Page: https://www.fujifilm-x.com/global/support/download/firmware/cameras/x100f/
echo      SHA-256:      c0d4c31985aaf793e060924fbfdfbd7cf205a27986cda43c1806688e01523f89
echo.
echo  Máy X100F của bạn phải đang chạy firmware 2.12.
echo  Your X100F must be running firmware 2.12.
echo.
call :ask ANS "Gõ open rồi Enter để mở trang tải; chỉ Enter để bỏ qua / Type open to open download page; Enter alone to skip"
if /i not "%ANS%"=="open" goto :ask_folder
start "" "https://www.fujifilm-x.com/global/support/download/firmware/cameras/x100f/"
echo.
echo  ^>^> Tải xong FPUPDATE.DAT rồi nhấn phím bất kỳ / Press any key once downloaded
pause >nul

:ask_folder
set "FWDIR=%USERPROFILE%\Downloads;%USERPROFILE%\Desktop;%~dp0."
call :ask ANS "Thư mục chứa FPUPDATE.DAT (gõ, dán hoặc kéo thả); chỉ Enter = tự tìm Downloads, Desktop và thư mục này / Folder containing FPUPDATE.DAT; Enter alone = auto-search Downloads, Desktop & here"
if not "%ANS%"=="" set "FWDIR=%ANS%"
:check_folder
set "FWDIR=%FWDIR:"=%"
if not exist "%OUTDIR%" mkdir "%OUTDIR%"
if exist "%OUTDIR%\fw-paths.cmd" del "%OUTDIR%\fw-paths.cmd"
echo.
echo  Đang kiểm SHA-256... / Checking SHA-256...
%PS% -File "scripts\check_firmware.ps1" -Dir "%FWDIR%" -Emit "%OUTDIR%\fw-paths.cmd" <nul
if not errorlevel 1 goto :firmware_ok
call :ask ANS "Chưa tìm thấy đúng file. Nhập thư mục khác rồi Enter; chỉ Enter để thoát / Not found. Enter another folder; Enter alone to quit"
if "%ANS%"=="" goto :firmware_missing
set "FWDIR=%ANS%"
goto :check_folder
:firmware_ok
call "%OUTDIR%\fw-paths.cmd"

rem ------------------------------------------------------------ 3. Python
echo.
echo  Đang tìm Python 3.8+... / Looking for Python 3.8+...
call :detect
if defined PY goto :have_python
echo  Chưa có Python 3.8+. / Python 3.8+ was not found.
where winget <nul >nul 2>nul
if errorlevel 1 goto :no_python
call :ask ANS "Gõ yes rồi Enter để cài Python 3.12 bằng winget / Type yes, then Enter, to install Python 3.12 via winget"
if /i not "%ANS%"=="yes" goto :no_python
winget install -e --id Python.Python.3.12 --source winget --scope user --accept-package-agreements --accept-source-agreements
set "WINGET_RC=%errorlevel%"
call :detect
if defined PY goto :have_python
if not "%WINGET_RC%"=="0" goto :python_failed
goto :python_restart
:have_python
%PY% -c "import platform; print('  Python ' + platform.python_version() + ': OK')" <nul

rem ------------------------------------------------------------ 4. build
echo.
echo ====================================================================
echo  Sẵn sàng tạo ffsys.bin + ffboot.bin / Ready to build SD card files
echo  Thư mục xuất / Output: %OUTDIR%\card
echo ====================================================================
call :ask ANS "Gõ yes rồi Enter để dựng file / Type yes, then Enter, to build"
if /i not "%ANS%"=="yes" goto :declined
%PY% -I "builder\build_card.py" "%FW1%" -o "%OUTDIR%\card" --agree <nul
if errorlevel 1 goto :build_failed

rem ------------------------------------------------------------ 5. optional copy to SD card
echo.
echo ====================================================================
echo  Chép vào thẻ SD (tuỳ chọn) / Copy to an SD card (optional)
echo ====================================================================
echo  Thẻ phải là FAT32. Chỉ ghi ffsys.bin và ffboot.bin vào thư mục gốc;
echo  file cũ (nếu có) được sao lưu vào out\sd-backup-...; không định dạng, không xoá ảnh.
echo  Card must be FAT32. Only ffsys.bin and ffboot.bin are written to root;
echo  existing files (if any) are backed up to out\sd-backup-...; nothing is formatted or deleted.
echo.
call :ask DRV "Gõ ký tự ổ thẻ SD (ví dụ E) rồi Enter; chỉ Enter để bỏ qua / Type SD card drive letter (e.g. E); Enter alone to skip"
if "%DRV%"=="" goto :done
set "DRV=%DRV:~0,1%"
%PS% -File "scripts\copy_to_sd.ps1" -Card "%OUTDIR%\card" -Drive "%DRV%" -Info <nul
if errorlevel 1 goto :sd_refused
call :ask ANS "Gõ yes rồi Enter để chép vào ổ %DRV%: / Type yes, then Enter, to copy to drive %DRV%:"
if /i not "%ANS%"=="yes" goto :done
%PS% -File "scripts\copy_to_sd.ps1" -Card "%OUTDIR%\card" -Drive "%DRV%" -Copy -Backup "%OUTDIR%" <nul
if errorlevel 1 goto :sd_failed
goto :done

:declined
echo.
echo  Đã dừng, không làm gì thêm. / Stopped; nothing was done.
goto :end

:firmware_missing
echo.
echo  Thiếu hoặc sai FPUPDATE.DAT. Hãy tải đúng X100F Ver. 2.12 từ Fujifilm rồi chạy lại.
echo  Missing or wrong FPUPDATE.DAT. Download exact X100F Ver. 2.12 from Fujifilm and try again.
goto :end

:no_python
echo.
echo  Bạn có thể mở ngay ZiQuiKaAt-FujiOS-Builder.html trong trình duyệt (không cần Python!),
echo  hoặc cài Python 3 từ https://www.python.org/downloads/ (tick "Add python.exe to PATH").
echo  You can open ZiQuiKaAt-FujiOS-Builder.html in your browser (no Python needed!),
echo  or install Python 3 from https://www.python.org/downloads/ (tick "Add python.exe to PATH").
goto :end

:python_failed
echo.
echo  CHƯA cài được Python qua winget. Hãy mở ZiQuiKaAt-FujiOS-Builder.html hoặc cài Python thủ công.
echo  winget could not install Python. Open ZiQuiKaAt-FujiOS-Builder.html or install Python manually.
goto :end

:python_restart
echo.
echo  Đã cài Python; hãy đóng cửa sổ này rồi chạy lại TaoThe-CreateCard.bat.
echo  Python installed; close this window and run TaoThe-CreateCard.bat again.
goto :end

:build_failed
echo.
echo  Dựng file thất bại — xem dòng LỖI ở trên. Không có file nào được ghi.
echo  Build failed — see the ERROR lines above. No files were written.
goto :end

:sd_refused
echo.
echo  Không chép: ổ đĩa không phù hợp (xem lý do ở trên). / Not copied: unsuitable drive (see above).
goto :done

:sd_failed
echo.
echo  Chép vào thẻ SD lỗi — file cũ đã được sao lưu ở out\sd-backup-...
echo  SD copy failed — previous files are backed up in out\sd-backup-...
goto :done

:done
echo.
echo  File thẻ SD / Card files: %OUTDIR%\card
echo  Bật máy bằng thẻ SD: giữ đồng thời NÚT BÁNH XE SAU (Rear Command Dial) + NÚT Fn rồi gạt ON (đèn nháy xanh).
echo  SD boot: hold REAR COMMAND DIAL (press inward) + TOP Fn BUTTON, then switch ON (green LED flash).

:end
echo.
popd
echo  ^>^> Nhấn phím bất kỳ để đóng cửa sổ / Press any key to close
pause >nul
if defined OLDCP chcp %OLDCP% <nul >nul
endlocal
exit /b

:ask
echo.
echo  ^>^> %~2
set "ASK_V="
set /p "ASK_V=   > "
if defined ASK_V set "ASK_V=%ASK_V:"=%"
set "%~1=%ASK_V%"
exit /b 0

:detect
set "PY="
py -3 -c "%CHECK%" <nul >nul 2>nul && set "PY=py -3"
if defined PY exit /b 0
python -c "%CHECK%" <nul >nul 2>nul && set "PY=python"
if defined PY exit /b 0
python3 -c "%CHECK%" <nul >nul 2>nul && set "PY=python3"
if defined PY exit /b 0
for %%d in (314 313 312 311 310 39 38) do (
  if not defined PY if exist "%LocalAppData%\Programs\Python\Python%%d\python.exe" (
    "%LocalAppData%\Programs\Python\Python%%d\python.exe" -c "%CHECK%" <nul >nul 2>nul && set "PY="%LocalAppData%\Programs\Python\Python%%d\python.exe""
  )
)
exit /b 0
