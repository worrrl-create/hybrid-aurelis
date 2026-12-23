$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Write-Host "=== Audit sécurité lecture seule AURELIS V8 ===" -ForegroundColor Cyan
$Pattern = ("order_" + "send") + "|" + ("order_" + "check") + "|" + ("positions_" + "close")
$Hits = Get-ChildItem -Path "$Root\bridge","$Root\ai_engine" -Filter *.py -Recurse | Select-String -Pattern $Pattern
if ($Hits) {
    Write-Host "ECHEC : appel d'exécution d'ordre détecté !" -ForegroundColor Red
    $Hits | ForEach-Object { Write-Host "$($_.Path):$($_.LineNumber): $($_.Line)" }
    exit 1
}
Write-Host "OK — Bridge & AI Engine strictement lecture seule." -ForegroundColor Green
