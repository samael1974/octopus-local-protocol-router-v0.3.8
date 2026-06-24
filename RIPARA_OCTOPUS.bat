@echo off
:: ============================================================
::  RIPARA_OCTOPUS.bat - Sistema l'avvio dopo lo spostamento cartella
:: ============================================================
::  Da eseguire con un doppio click DA QUESTA cartella.
::  Cosa fa:
::   1. Rimuove dist\ e build\ (eseguibile compilato INCOMPLETO:
::      manca rapidfuzz). Cosi' l'avvio torna a usare la .venv
::      completa, con tutte le funzioni attive.
::   2. Ricrea il collegamento "Octopus" sul Desktop puntando a
::      QUESTA cartella (la vecchia icona puntava a Program Files
::      ed era rotta).
::   3. Pulisce eventuali file temporanei di test.
:: ============================================================
setlocal enableextensions
title Riparazione avvio Octopus
cd /d "%~dp0"

echo.
echo  ============================================
echo   OCTOPUS - Riparazione avvio
echo  ============================================
echo.

:: pulizia file temporanei
del /q "%~dp0_octopus_writetest*.tmp" >nul 2>nul

:: 1) Rimuovi eseguibile incompleto -> torna alla .venv
if exist "dist\" (
    echo  [1/2] Rimuovo dist\ ^(eseguibile incompleto, ~245 MB^)...
    rmdir /s /q "dist"
) else (
    echo  [1/2] Nessuna cartella dist\ presente.
)
if exist "build\" (
    echo        Rimuovo build\ ^(~93 MB^)...
    rmdir /s /q "build"
)

:: 2) Ricrea il collegamento Desktop verso QUESTA cartella
echo  [2/2] Ricreo il collegamento "Octopus" sul Desktop...
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "$ws = New-Object -ComObject WScript.Shell; $lnk = $ws.CreateShortcut([Environment]::GetFolderPath('Desktop') + '\Octopus.lnk'); $lnk.TargetPath = '%~dp0AVVIA_OCTOPUS.bat'; $lnk.WorkingDirectory = '%~dp0'; if (Test-Path '%~dp0docs\octopus_icon.ico') { $lnk.IconLocation = '%~dp0docs\octopus_icon.ico' }; $lnk.Save()"

echo.
echo  ============================================
echo   FATTO
echo  ============================================
echo   - L'avvio ora usa la .venv completa (rapidfuzz attivo).
echo   - Sul Desktop l'icona "Octopus" apre la versione corretta.
echo.
echo   Per avviare: doppio click sull'icona "Octopus" sul Desktop
echo                oppure su AVVIA_OCTOPUS.bat in questa cartella.
echo.
pause
