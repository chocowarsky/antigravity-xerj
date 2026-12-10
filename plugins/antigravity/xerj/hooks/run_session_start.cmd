: << 'CMDBLOCK'
@echo off
REM Cross-platform polyglot launcher for Antigravity XERJ SessionStart hook.
REM Windows: cmd.exe executes this block; Unix sh/bash ignores it via `:`.
setlocal
set "HOOK_DIR=%~dp0"
set "PY_EXE="

REM Prefer non-Store python.exe on PATH first.
if defined SystemRoot (
    for /f "delims=" %%P in ('"%SystemRoot%\System32\where.exe" $PATH:python 2^>nul') do (
        if not defined PY_EXE if /i not "%%~dpP"=="%LOCALAPPDATA%\Microsoft\WindowsApps\" (
            set "PY_EXE=%%P"
        )
    )
)
if not defined PY_EXE if defined SystemRoot (
    for /f "delims=" %%P in ('"%SystemRoot%\System32\where.exe" $PATH:python3 2^>nul') do (
        if not defined PY_EXE if /i not "%%~dpP"=="%LOCALAPPDATA%\Microsoft\WindowsApps\" (
            set "PY_EXE=%%P"
        )
    )
)

REM Common Windows Python installation fallbacks when IDE PATH is minimal.
if not defined PY_EXE if exist "C:\Python314\python.exe" set "PY_EXE=C:\Python314\python.exe"
if not defined PY_EXE if exist "C:\Python313\python.exe" set "PY_EXE=C:\Python313\python.exe"
if not defined PY_EXE if exist "C:\Python312\python.exe" set "PY_EXE=C:\Python312\python.exe"
if not defined PY_EXE if exist "%LOCALAPPDATA%\Programs\Python\Python313\python.exe" set "PY_EXE=%LOCALAPPDATA%\Programs\Python\Python313\python.exe"
if not defined PY_EXE if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" set "PY_EXE=%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
if not defined PY_EXE if exist "%LOCALAPPDATA%\Programs\Python\Python311\python.exe" set "PY_EXE=%LOCALAPPDATA%\Programs\Python\Python311\python.exe"

if defined PY_EXE (
    "%PY_EXE%" "%HOOK_DIR%session_start.py"
    exit /b %ERRORLEVEL%
)

REM Fallback to Windows Python Launcher if available.
where py >nul 2>&1
if %ERRORLEVEL%==0 (
    py -3 "%HOOK_DIR%session_start.py"
    exit /b %ERRORLEVEL%
)

REM Fail open if Python is unavailable so Antigravity session startup never breaks.
echo {"injectSteps":[{"systemMessage":{"systemMessage":"XERJ plugin is enabled, but Python 3 was not found to run the SessionStart auto-wake hook. The XERJ MCP tools remain available."}}]}
exit /b 0
CMDBLOCK

case "$0" in
  */*|*\\*) SCRIPT_DIR="${0%[/\\]*}" ;;
  *) SCRIPT_DIR="." ;;
esac

if command -v python3 >/dev/null 2>&1; then
  exec python3 "${SCRIPT_DIR}/session_start.py"
elif command -v python >/dev/null 2>&1; then
  exec python "${SCRIPT_DIR}/session_start.py"
else
  printf '%s\n' '{"injectSteps":[{"systemMessage":{"systemMessage":"XERJ plugin is enabled, but Python 3 was not found to run the SessionStart auto-wake hook. The XERJ MCP tools remain available."}}]}'
  exit 0
fi
