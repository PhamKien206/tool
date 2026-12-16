@echo off
chcp 65001 >nul
cd /d "%~dp0"
title Xu ly hang loat: file_yeu_cau -^> file_thanh_qua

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

%PY% tool_ghep_giong\xu_ly_hang_loat.py %*

:end
echo.
pause
