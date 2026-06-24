@echo off
:: ============================================================
::  INSTALLA_OCTOPUS.bat  —  Installazione con UN DOPPIO CLICK
:: ============================================================
::  Cosa fa (tutto in automatico, nessun comando da digitare):
::    1. Verifica che Python 3.10+ sia installato
::    2. Crea l'ambiente virtuale .venv nella cartella del progetto
::    3. Installa le dipendenze da requirements.txt
::    4. Carica la knowledge ULSS 9 V3.4 nel database locale
::    5. Crea il collegamento "Octopus" sul Desktop
::  Al termine: doppio click sul collegamento Desktop (o su
::  AVVIA_OCTOPUS.bat) per usare il programma.
:: ============================================================
setlocal enableextensions
title Installazione Octopus Local Protocol Router
cd /d "%~dp0"

echo.
echo  ============================================
echo   OCTOPUS - Installazione locale (v0.3)
echo  ============================================
echo.

:: ---- 1. Python presente? ----
where python >nul 2>nul
if errorlevel 1 (
    echo  [ERRORE] Python non trovato.
    echo.
    echo  Scaricalo da:  https://www.python.org/downloads/
    echo  IMPORTANTE: durante l'installazione spunta
    echo  "Add python.exe to PATH", poi rilancia questo file.
    echo.
    pause
    exit /b 1
)
for /f "tokens=2" %%v in ('python --version 2^>^&1') do set PYVER=%%v
echo  [1/5] Python %PYVER% trovato.

:: ---- 2. Ambiente virtuale ----
if not exist ".venv\Scripts\python.exe" (
    echo  [2/5] Creazione ambiente virtuale .venv ...
    python -m venv .venv
    if errorlevel 1 (
        echo  [ERRORE] Creazione venv fallita.
        pause
        exit /b 1
    )
) else (
    echo  [2/5] Ambiente virtuale gia' presente.
)

:: ---- 3. Dipendenze ----
:: v0.3.7: se accanto al programma esiste la cartella "wheelhouse" (creata da
:: PREPARA_USB.bat) l'installazione avviene OFFLINE da li', senza internet.
if exist "wheelhouse\" (
    echo  [3/5] Installazione dipendenze OFFLINE dalla cartella wheelhouse...
    ".venv\Scripts\python.exe" -m pip install --no-index --find-links=wheelhouse -r requirements.txt --quiet
    if errorlevel 1 (
        echo  [ERRORE] Installazione offline fallita. La wheelhouse potrebbe essere
        echo           stata creata per una versione diversa di Python/Windows.
        pause
        exit /b 1
    )
) else (
    echo  [3/5] Installazione dipendenze da internet (puo' richiedere qualche minuto)...
    ".venv\Scripts\python.exe" -m pip install --upgrade pip --quiet
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt --quiet
    if errorlevel 1 (
        echo  [ERRORE] Installazione dipendenze fallita. Verifica la connessione.
        echo           ^(Per installare senza internet serve la cartella wheelhouse:
        echo            vedi PREPARA_USB.bat^)
        pause
        exit /b 1
    )
)
echo         Dipendenze installate.

:: ---- 4. Caricamento knowledge ULSS 9 ----
echo  [4/5] Caricamento knowledge (Atto Aziendale V3.4 + 771 keyword)...
".venv\Scripts\python.exe" -c "from knowledge_loader import load_knowledge_into_db; print('       ', load_knowledge_into_db(reset=True))"
if errorlevel 1 (
    echo  [ERRORE] Caricamento knowledge fallito.
    pause
    exit /b 1
)

:: ---- 5. Collegamento sul Desktop ----
echo  [5/5] Creazione collegamento sul Desktop...
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "$ws = New-Object -ComObject WScript.Shell; $lnk = $ws.CreateShortcut([Environment]::GetFolderPath('Desktop') + '\Octopus.lnk'); $lnk.TargetPath = '%~dp0AVVIA_OCTOPUS.bat'; $lnk.WorkingDirectory = '%~dp0'; if (Test-Path '%~dp0docs\octopus_icon.ico') { $lnk.IconLocation = '%~dp0docs\octopus_icon.ico' }; $lnk.Save()"

echo.
echo  ============================================
echo   INSTALLAZIONE COMPLETATA
echo  ============================================
echo.
echo   Per avviare Octopus:
echo     - doppio click sull'icona "Octopus" sul Desktop
echo     - oppure doppio click su AVVIA_OCTOPUS.bat
echo.
echo   (Opzionale) Per l'OCR dei documenti scansionati
echo   installa Tesseract: https://github.com/UB-Mannheim/tesseract/wiki
echo.
pause
