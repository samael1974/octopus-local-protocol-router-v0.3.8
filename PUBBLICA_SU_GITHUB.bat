@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ============================================================
echo  Pubblicazione Octopus v0.3.8 su GitHub (samael1974)
echo ============================================================
echo.

REM 1) Inizializza git se serve
if not exist ".git" git init

REM 2) Aggiungi tutti i file (rispetta .gitignore: data/ logs/ .venv/ esclusi)
git add -A

REM 3) Togli il file temporaneo se presente
git rm --cached _wtest.tmp 2>nul

REM 4) Commit (se non c'e' nulla di nuovo lo segnala e prosegue)
git commit -m "v0.3.8 titolario classificazione 581/2026"

REM 5) Branch principale = main
git branch -M main

REM 6) Imposta il remote corretto (rimuove eventuale origin sbagliato)
git remote remove origin 2>nul
git remote add origin https://github.com/samael1974/octopus-local-protocol-router-v0.3.8.git

echo.
echo --- Remote configurato: ---
git remote -v
echo.

REM 7) Push (puo' aprire il browser o chiedere username + token GitHub)
echo Avvio push su GitHub...
git push -u origin main

echo.
echo ============================================================
echo  Finito. Controlla sopra che NON ci siano errori in rosso.
echo  Se ha chiesto le credenziali: utente = samael1974,
echo  password = il TOKEN nuovo (non la password dell'account).
echo ============================================================
pause
