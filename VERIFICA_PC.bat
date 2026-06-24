@echo off
:: ============================================================
::  VERIFICA_PC.bat - Controlla se questo PC puo' eseguire Octopus
:: ============================================================
::  Da eseguire sul PC ULSS di DESTINAZIONE, con un doppio click,
::  PRIMA di installare Octopus.
::  NON installa niente, NON modifica niente, NON serve internet:
::  fa solo controlli di sola lettura e stampa un verdetto chiaro.
:: ============================================================
setlocal enableextensions enabledelayedexpansion
title Verifica requisiti Octopus
cd /d "%~dp0"

echo.
echo  ==================================================
echo   OCTOPUS - Verifica requisiti del PC
echo  ==================================================
echo.

set "PYCMD="
set "PYVER="
set "PYOK=0"

:: ---- 1. Python presente? (prima 'python', poi il launcher 'py') ----
where python >nul 2>nul && set "PYCMD=python"
if not defined PYCMD where py >nul 2>nul && set "PYCMD=py -3"

if not defined PYCMD goto NOPY

for /f "tokens=2" %%v in ('%PYCMD% --version 2^>^&1') do set "PYVER=%%v"
echo  [PYTHON]   Trovato: versione !PYVER!   (comando: !PYCMD!)
for /f "tokens=1,2 delims=." %%a in ("!PYVER!") do (
    set "MAJ=%%a"
    set "MIN=%%b"
)
if !MAJ! GTR 3 set "PYOK=1"
if !MAJ! EQU 3 if !MIN! GEQ 10 set "PYOK=1"
if "!PYOK!"=="1" (
    echo             Versione OK ^(3.10 o superiore^).
) else (
    echo             ATTENZIONE: versione troppo vecchia, serve Python 3.10+.
)
goto AFTERPY

:NOPY
echo  [PYTHON]   NON trovato su questo PC.
echo             Senza Python 3.10+ Octopus non puo' partire e, senza
echo             diritti di amministratore, non puoi installarlo da solo.

:AFTERPY
echo.

:: ---- 2. La cartella e' scrivibile? (serve per .venv, data, logs) ----
set "TESTFILE=%~dp0_octopus_writetest.tmp"
break > "%TESTFILE%" 2>nul
if exist "%TESTFILE%" (
    echo  [CARTELLA] Scrivibile: OK
    del "%TESTFILE%" >nul 2>nul
) else (
    echo  [CARTELLA] NON scrivibile in questa posizione.
    echo             Sposta la cartella Octopus sul Desktop o in Documenti.
)
echo.

:: ---- 3. Diritti amministratore (solo informativo) ----
net session >nul 2>nul
if errorlevel 1 (
    echo  [ADMIN]    Nessun diritto di amministratore ^(normale su PC ULSS^).
    echo             NON serve l'admin SE Python 3.10+ e' gia' presente.
) else (
    echo  [ADMIN]    Hai i diritti di amministratore su questo PC.
)
echo.

:: ---- 4. Verdetto finale ----
echo  ==================================================
if "%PYOK%"=="1" (
    echo   VERDETTO: questo PC PUO' eseguire Octopus.
    echo.
    echo   Passo successivo: doppio click su INSTALLA_OCTOPUS.bat
    echo   ^(funziona anche senza internet se accanto c'e' la
    echo    cartella "wheelhouse" creata da PREPARA_USB.bat^).
) else (
    echo   VERDETTO: questo PC NON e' pronto.
    echo.
    echo   Manca Python 3.10+ e senza admin non puoi installarlo.
    echo   Opzioni realistiche:
    echo     1^) chiedere all'IT ULSS di installare Python 3.10+
    echo        ^(runtime standard, installazione una tantum^);
    echo     2^) usare una versione "portable" di Octopus.
    echo   Comunica questo esito a chi ti segue il progetto.
)
echo  ==================================================
echo.
pause
