@echo off
setlocal
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\start-intentflow.ps1" -AutoSetup %*
set "INTENTFLOW_EXIT_CODE=%ERRORLEVEL%"
if not "%INTENTFLOW_EXIT_CODE%"=="0" (
    echo IntentFlow startup failed. See the message above.
    if "%~1"=="" pause
)
exit /b %INTENTFLOW_EXIT_CODE%
