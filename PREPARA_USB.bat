@echo off
:: ============================================================
::  PREPARA_USB.bat - Crea il pacchetto portatile di Octopus
:: ============================================================
::  Da eseguire sul PC ATTUALE (con internet e Octopus gia'
::  installato). Crea sul Desktop la cartella "Octopus_USB" da
::  copiare su chiavetta. Contiene:
::    - il programma pulito (senza .venv, archivio, log)
::    - wheelhouse\ : tutti i pacchetti Python per installare
::      OFFLINE su un PC senza internet (stessa versione Python)
::    - SHA256SUMS.txt : impronte dei file per i controlli di
::      integrita' della sicurezza informatica
::  Sul PC di destinazione bastera' INSTALLA_OCTOPUS.bat.
::  PREREQUISITO sul PC di destinazione: Python 3.10+ installato.
:: ============================================================
setlocal enableextensions
title Preparazione pacchetto USB Octopus
cd /d "%~dp0"

set "DEST=%USERPROFILE%\Desktop\Octopus_USB"
echo.
echo  ============================================
echo   OCTOPUS - Preparazione pacchetto USB
echo  ============================================
echo.
echo  Destinazione: %DEST%
echo.

if not exist ".venv\Scripts\python.exe" (
    echo  [ERRORE] .venv non trovato: esegui prima INSTALLA_OCTOPUS.bat
    pause
    exit /b 1
)

echo  [1/5] Copia del programma (senza .venv, archivio, log)...
robocopy "%~dp0." "%DEST%" /E /XD .venv .git .agents .codex data logs uploads dist build __pycache__ .pytest_cache .pytest_tmp .mypy_cache .ruff_cache wheelhouse /XF *.zip *.log *.db *.sqlite *.sqlite3 *.bak_* _wtest.tmp >nul
if errorlevel 8 (
    echo  [ERRORE] Copia fallita.
    pause
    exit /b 1
)

echo  [2/5] Download pacchetti per installazione offline (wheelhouse)...
".venv\Scripts\python.exe" -m pip download -r requirements.txt -d "%DEST%\wheelhouse" --quiet
".venv\Scripts\python.exe" -m pip download pip setuptools wheel -d "%DEST%\wheelhouse" --quiet
if errorlevel 1 (
    echo  [ERRORE] Download pacchetti fallito. Verifica la connessione.
    pause
    exit /b 1
)

echo  [3/5] Audit privacy del pacchetto...
".venv\Scripts\python.exe" "%DEST%\tools\audit_distribution_package.py" "%DEST%"
if errorlevel 1 (
    echo  [ERRORE] Pacchetto non distribuibile. Leggi PACKAGING_AUDIT.txt
    pause
    exit /b 1
)

echo  [4/5] Calcolo impronte SHA256 (per la sicurezza informatica)...
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "Get-ChildItem -Path '%DEST%' -Recurse -File | Where-Object {$_.Name -ne 'SHA256SUMS.txt'} | Get-FileHash -Algorithm SHA256 | ForEach-Object { '{0}  {1}' -f $_.Hash, $_.Path.Substring('%DEST%'.Length+1) } | Set-Content -Encoding UTF8 '%DEST%\SHA256SUMS.txt'"

echo  [5/5] Pulizia archivio dalla copia (privacy)...
if exist "%DEST%\data" rmdir /s /q "%DEST%\data"

echo.
echo  ============================================
echo   PACCHETTO PRONTO: %DEST%
echo  ============================================
echo.
echo   1. Copia la cartella Octopus_USB sulla chiavetta
echo   2. Sul PC di destinazione: copia la cartella sul disco
echo      (es. C:\Octopus - NON in Program Files) e lancia
echo      INSTALLA_OCTOPUS.bat. Funziona anche senza internet.
echo   3. Consegna SHA256SUMS.txt alla sicurezza informatica
echo      insieme a requirements.lock.txt
echo.
pause
