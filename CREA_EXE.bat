@echo off
:: ============================================================
::  CREA_EXE.bat — Genera OctopusRouter.exe con un doppio click
:: ============================================================
::  Prerequisito: aver eseguito INSTALLA_OCTOPUS.bat.
::  Output: dist\OctopusRouter\OctopusRouter.exe
::  Dopo la compilazione, AVVIA_OCTOPUS.bat usera' automaticamente
::  l'eseguibile (avvio piu' rapido, nessuna finestra Python).
::
::  NOTA: l'exe va compilato su Windows (PyInstaller non supporta
::  la cross-compilazione da altri sistemi operativi).
:: ============================================================
setlocal enableextensions
title Compilazione OctopusRouter.exe
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo  [ERRORE] Esegui prima INSTALLA_OCTOPUS.bat
    pause
    exit /b 1
)

echo  [1/2] Installazione PyInstaller...
".venv\Scripts\python.exe" -m pip install pyinstaller --quiet

echo  [2/2] Compilazione (5-10 minuti, attendere)...
".venv\Scripts\python.exe" -m PyInstaller pyinstaller.spec --noconfirm
if errorlevel 1 (
    echo  [ERRORE] Compilazione fallita. Controlla i messaggi sopra.
    pause
    exit /b 1
)

echo.
echo  ============================================
echo   ESEGUIBILE CREATO
echo  ============================================
echo   Percorso: dist\OctopusRouter\OctopusRouter.exe
echo   Da ora AVVIA_OCTOPUS.bat usera' l'eseguibile.
echo.
echo   (Opzionale) Per creare il setup di installazione
echo   distribubile: apri installer.iss con Inno Setup
echo   https://jrsoftware.org/isinfo.php e premi Build.
echo.
pause
