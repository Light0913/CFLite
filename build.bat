@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0"

echo ==================================================
echo   CFLite Build
echo ==================================================

REM ---------- 1. Locate Python 3.11+ ----------
set "PY="
call :try_py "python"
if not defined PY call :try_py "python3"
if not defined PY call :try_py "py -3"
if not defined PY call :try_py "py"
if not defined PY (
    echo [ERROR] Python not found.
    echo         Install Python 3.11+ and add it to PATH, or use the py launcher.
    goto :fail
)
%PY% -c "import sys;raise SystemExit(0 if sys.version_info[0]*100+sys.version_info[1]>=311 else 1)" >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python 3.11+ required. Found:
    %PY% --version
    goto :fail
)
echo [1/4] Python:
%PY% --version

REM ---------- 2. Install Python dependencies ----------
echo [2/4] Installing Python dependencies ...
%PY% -m pip install -r requirements.txt
if errorlevel 1 (
    echo [WARN] pip install failed. Retry manually:
    echo        %PY% -m pip install -r requirements.txt
    echo        The app can still start if vendor already has the runtime deps.
)

REM ---------- 3. Locate MinGW and build judge.exe ----------
REM ???????MINGW_HOME ?????? PATH ?? g++?
echo [3/4] Building judge.exe ...
set "GXX="
if defined MINGW_HOME if exist "%MINGW_HOME%\bin\g++.exe" set "GXX=%MINGW_HOME%\bin\g++.exe"
if not defined GXX (
    for /f "delims=" %%G in ('where g++ 2^>nul') do if not defined GXX set "GXX=%%G"
)
if defined GXX (
    echo        Compiler: !GXX!
    if not exist bin mkdir bin
    set "SRCS="
    for %%F in (judge\*.cpp) do set "SRCS=!SRCS! "%%F""
    "!GXX!" -O2 -std=c++23 -D_WIN32_WINNT=0x0A00 -DWINVER=0x0A00 -static -static-libgcc -static-libstdc++ !SRCS! -o bin\judge.exe -lpsapi -luserenv -lshell32 -ladvapi32
    if errorlevel 1 (
        echo [ERROR] judge.exe build failed
        goto :fail
    )
) else (
    if exist bin\judge.exe (
        echo        [WARN] MinGW not found; using existing bin\judge.exe.
    ) else (
        echo        [ERROR] g++.exe not found.
        echo                Add MinGW-w64's bin directory to PATH,
        echo                or set MINGW_HOME to the MinGW root ^(must contain bin\g++.exe^).
        goto :fail
    )
)

REM ---------- 4. Init dirs, users.json, run.bat ----------
echo [4/4] Initializing directories and default admin ...
for %%D in (bin build temp problems contests submissions hacks data web\templates web\static tools) do (
    if not exist "%%D" mkdir "%%D"
)
if not exist users.json (
    echo        Creating default admin admin / admin123 - change after login.
    %PY% -c "import json,hashlib;h=hashlib.sha256(b'admin123').hexdigest();json.dump({'next_id':2,'users':[{'id':1,'username':'admin','password_sha256':h,'type':'admin'}]},open('users.json','w',encoding='utf-8'),ensure_ascii=False,indent=2)"
)
> run.bat (
    echo @echo off
    echo set "CFLITE_SUPERVISED=1"
    echo cd /d "%%~dp0"
    echo :loop
    echo !PY! main.py
    echo if errorlevel 42 if not errorlevel 43 goto loop
    echo if errorlevel 1 pause
)
echo        Wrote run.bat

echo.
echo ==================================================
echo   Build complete!
echo   Start:  run.bat  or: %PY% main.py
echo   Open:   http://127.0.0.1:8000
echo   Note:   AppContainer sandbox needs SYSTEM; otherwise
echo           Job Object isolation is used automatically.
echo ==================================================
endlocal
exit /b 0

:try_py
if defined PY goto :eof
if "%~1"=="" goto :eof
%~1 -c "import sys" >nul 2>&1
if not errorlevel 1 set "PY=%~1"
goto :eof

:fail
echo.
echo Build failed.
pause
exit /b 1
