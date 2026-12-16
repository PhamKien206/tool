@echo off
chcp 65001 >nul
cd /d "%~dp0"
title Ghep giong vao video

rem --- tim Python
set "PY="
where python >nul 2>nul && set "PY=python"
if not defined PY where py >nul 2>nul && set "PY=py"
if not defined PY (
  echo [LOI] Khong tim thay Python. Cai Python 3.9+ tu python.org ^(tick "Add to PATH"^).
  goto :end
)

rem --- tu cai edge-tts neu chua co
%PY% -c "import edge_tts" >nul 2>nul
if errorlevel 1 (
  echo Dang cai edge-tts lan dau...
  %PY% -m pip install -q edge-tts
  %PY% -c "import edge_tts" >nul 2>nul || (
    echo [LOI] Cai edge-tts that bai. Mo cmd va chay:  %PY% -m pip install edge-tts
    goto :end
  )
)

rem --- keo tha thu muc vao file .bat, hoac nhap khi tool hoi
if "%~1"=="" (
  %PY% ghep_giong.py
) else (
  %PY% ghep_giong.py "%~1" %2 %3 %4 %5 %6 %7 %8 %9
)

:end
echo.
pause
