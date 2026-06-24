@echo off
:: ============================================================
::  AVVIA_OCTOPUS.bat — Avvio con un doppio click
:: ============================================================
::  Ordine di preferenza:
::    1. eseguibile compilato (dist\OctopusRouter\OctopusRouter.exe)
::    2. ambiente virtuale .venv (creato da INSTALLA_OCTOPUS.bat)
::  Il browser si apre automaticamente su http://localhost:8501
:: ============================================================
setlocal enableextensions
title Octopus Local Protocol Router
cd /d "%~dp0"

:: 1) eseguibile PyInstaller, se compilato
if exist "dist\OctopusRouter\OctopusRouter.exe" (
    start "" "dist\OctopusRouter\OctopusRouter.exe"
    exit /b 0
)

:: 2) ambiente virtuale
if exist ".venv\Scripts\python.exe" (
    echo  Avvio Octopus... il browser si aprira' automaticamente.
    echo  Per chiudere il programma: chiudi questa finestra.
    ".venv\Scripts\python.exe" launcher.py
    exit /b 0
)

echo.
echo  [ERRORE] Octopus non risulta installato.
echo  Esegui prima INSTALLA_OCTOPUS.bat (doppio click).
echo.
pause
exit /b 1
