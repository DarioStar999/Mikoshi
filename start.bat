@echo off
echo RUNNING MIKOSHI (admin: root2025^%)
echo.

REM ===============================
REM Controllo dipendenze Python
REM ===============================
python check_deps.py
IF %ERRORLEVEL% NEQ 0 (
    echo Errore durante il controllo/installazione delle dipendenze.
    pause
    exit /b
)

REM ===============================
REM Avvio server FastAPI
REM ===============================
echo Avvio server FastAPI...
python -m uvicorn main:app --reload

pause