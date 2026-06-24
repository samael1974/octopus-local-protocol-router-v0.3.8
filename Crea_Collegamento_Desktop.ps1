# Crea_Collegamento_Desktop.ps1
# Crea un collegamento sul Desktop per Octopus Local Protocol Router
#
# ISTRUZIONI:
#   1. Copia questo file nella cartella del progetto:
#      C:\Users\corfe\octopus-local-protocol-router\
#   2. Copia anche octopus_icon.ico nella stessa cartella (o in docs\)
#   3. Apri PowerShell come utente normale e lancia:
#      powershell -ExecutionPolicy Bypass -File Crea_Collegamento_Desktop.ps1

# --- Percorsi ---
$RepoRoot  = Split-Path -Parent $MyInvocation.MyCommand.Path
$ExePath   = Join-Path $RepoRoot "dist\OctopusRouter\OctopusRouter.exe"
$IconPath  = Join-Path $RepoRoot "docs\octopus_icon.ico"

# Verifica esistenza
if (-not (Test-Path $IconPath)) {
    $IconPath = Join-Path $RepoRoot "octopus_icon.ico"  # fallback vecchia icona
}
# Fallback: usa l'exe stesso come icona
if (-not (Test-Path $IconPath)) {
    $IconPath = $ExePath
}

$Desktop   = [System.Environment]::GetFolderPath("Desktop")
$LinkPath  = Join-Path $Desktop "Octopus Router.lnk"

# --- Verifica che l'exe esista ---
if (-not (Test-Path $ExePath)) {
    Write-Host ""
    Write-Host "ERRORE: OctopusRouter.exe non trovato in:" -ForegroundColor Red
    Write-Host "  $ExePath" -ForegroundColor Yellow
    Write-Host ""
    Write-Host "Assicurati di aver eseguito prima:" -ForegroundColor Cyan
    Write-Host "  pyinstaller octopus_pyinstaller_fixed.spec --noconfirm" -ForegroundColor White
    Write-Host ""
    Read-Host "Premi Invio per uscire"
    exit 1
}

# --- Crea il collegamento ---
$WshShell  = New-Object -ComObject WScript.Shell
$Shortcut  = $WshShell.CreateShortcut($LinkPath)
$Shortcut.TargetPath       = $ExePath
$Shortcut.WorkingDirectory = Split-Path -Parent $ExePath
$Shortcut.Description      = "Octopus Local Protocol Router"
$Shortcut.IconLocation     = "$IconPath,0"
$Shortcut.WindowStyle      = 1   # 1 = normale, 3 = massimizzata, 7 = minimizzata
$Shortcut.Save()

Write-Host ""
Write-Host "Collegamento creato sul Desktop:" -ForegroundColor Green
Write-Host "  $LinkPath" -ForegroundColor White
Write-Host ""
Write-Host "Exe puntato:" -ForegroundColor Cyan
Write-Host "  $ExePath" -ForegroundColor White
Write-Host ""
Write-Host "Icona usata:" -ForegroundColor Cyan
Write-Host "  $IconPath" -ForegroundColor White
Write-Host ""
Read-Host "Premi Invio per uscire"
