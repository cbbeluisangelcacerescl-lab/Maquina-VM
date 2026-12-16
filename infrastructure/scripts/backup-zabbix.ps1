<#
.SYNOPSIS
    Respaldo automatizado de Base de Datos TimescaleDB y configuraciones UNIFRANZ.
.EXAMPLE
    .\infrastructure\scripts\backup-zabbix.ps1
    .\infrastructure\scripts\backup-zabbix.ps1 -KeepDays 14
#>

param(
    [int]$KeepDays = 7,
    [string]$BackupRoot = ".\backups"
)

$ErrorActionPreference = "Stop"

# Cargar variables de .env si existe
$EnvMap = @{
    POSTGRES_USER = "zabbix"
    POSTGRES_DB   = "zabbix"
}
if (Test-Path ".\.env") {
    Get-Content ".\.env" | ForEach-Object {
        $line = $_.Trim()
        if ($line -and -not $line.StartsWith("#") -and $line.Contains("=")) {
            $parts = $line.Split("=", 2)
            $EnvMap[$parts[0].Trim()] = $parts[1].Trim().Trim('"').Trim("'")
        }
    }
}

$Timestamp = Get-Date -Format "yyyyMMdd-HHmmss"
$TargetDir = Join-Path $BackupRoot $Timestamp
New-Item -ItemType Directory -Force -Path $TargetDir | Out-Null

$DbDumpHostPath = Join-Path $TargetDir "zabbix-timescaledb.dump"
$PgUser = $EnvMap["POSTGRES_USER"]
$PgDb = $EnvMap["POSTGRES_DB"]

Write-Host "[1/3] Generando dump comprimido de PostgreSQL/TimescaleDB ($PgDb)..." -ForegroundColor Cyan
docker exec unifranz-timescaledb pg_dump -U $PgUser -d $PgDb -Fc -f /tmp/zabbix-backup.dump
if ($LASTEXITCODE -ne 0) {
    throw "Fallo pg_dump dentro de unifranz-timescaledb."
}

docker cp unifranz-timescaledb:/tmp/zabbix-backup.dump $DbDumpHostPath
docker exec unifranz-timescaledb rm -f /tmp/zabbix-backup.dump

if (-not (Test-Path $DbDumpHostPath) -or ((Get-Item $DbDumpHostPath).Length -lt 1024)) {
    throw "El archivo de backup generado esta vacio o es invalido."
}

Write-Host "[2/3] Respaldando modulos, scripts de aprovisionamiento y configuracion Nginx..." -ForegroundColor Cyan
$ConfigArchive = Join-Path $TargetDir "unifranz-config.zip"
Compress-Archive -Path ".\zabbix", ".\infrastructure", ".\docker-compose.yml", ".\docker-compose.demo.yml" -DestinationPath $ConfigArchive -Force

Write-Host "[3/3] Aplicando retencion de backups (ultimos $KeepDays dias)..." -ForegroundColor Cyan
$Cutoff = (Get-Date).AddDays(-$KeepDays)
Get-ChildItem -Path $BackupRoot -Directory | Where-Object { $_.CreationTime -lt $Cutoff } | ForEach-Object {
    Remove-Item -Path $_.FullName -Recurse -Force
    Write-Host "    Eliminado backup antiguo: $($_.Name)" -ForegroundColor DarkGray
}

$DumpSizeMB = [math]::Round((Get-Item $DbDumpHostPath).Length / 1MB, 2)
Write-Host "[OK] Backup completado en $TargetDir (DB dump: $DumpSizeMB MB)" -ForegroundColor Green
