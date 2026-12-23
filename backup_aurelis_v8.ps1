param([string]$Dest = [Environment]::GetFolderPath("Desktop"))
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$Stamp = Get-Date -Format "yyyyMMdd_HHmmss"
$Out = Join-Path $Dest "AURELIS_V8_BACKUP_$Stamp.zip"
Compress-Archive -Path "$Root\*" -DestinationPath $Out -Force
Write-Host "Sauvegarde créée : $Out" -ForegroundColor Green
