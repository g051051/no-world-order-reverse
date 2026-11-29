@echo off
setlocal
where py.exe >nul 2>nul
if not errorlevel 1 (
    set "PYTHON=py -3"
) else (
    set "PYTHON=python"
)
%PYTHON% "%~dp0play.py" %*
if errorlevel 1 (
    echo.
    echo See README.md for Python and game-file setup.
    pause
    exit /b 1
)
