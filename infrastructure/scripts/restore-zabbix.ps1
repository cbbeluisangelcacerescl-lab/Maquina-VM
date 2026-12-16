<#
.SYNOPSIS
    Restauracion segura de la base de datos Zabbix/TimescaleDB desde un backup generado por backup-zabbix.ps1.
.EXAMPLE
    .\infrastructure\scripts\restore-zabbix.ps1 -DumpPath .\backups\20261207-150000\zabbix-timescaledb.dump
#>

param(
    [Parameter(Mandatory = $true)]
    [string]$DumpPath,
    [switch]$Force
)

$ErrorActionPreference = "Stop"

if (-not (Test-Path $DumpPath)) {
    throw "No se encontro el archivo de respaldo: $DumpPath"
}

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

$PgUser = $EnvMap["POSTGRES_USER"]
$PgDb = $EnvMap["POSTGRES_DB"]

if (-not $Force) {
    $Confirm = Read-Host "ADVERTENCIA: Esto sobreescribira la base '$PgDb'. Escribe 'RESTAURAR' para continuar"
    if ($Confirm -ne "RESTAURAR") {
        Write-Host "Operacion cancelada." -ForegroundColor Yellow
        exit 0
    }
}

Write-Host "[1/4] Deteniendo zabbix-server y gateway-api para evitar escrituras activas..." -ForegroundColor Cyan
docker stop unifranz-zabbix-server unifranz-gateway-api | Out-Null

try {
    Write-Host "[2/4] Copiando dump al contenedor TimescaleDB..." -ForegroundColor Cyan
    docker cp $DumpPath unifranz-timescaledb:/tmp/zabbix-restore.dump

    Write-Host "[3/4] Restaurando esquema y datos en $PgDb..." -ForegroundColor Cyan
    docker exec unifranz-timescaledb psql -U $PgUser -d postgres -c "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = '$PgDb' AND pid <> pg_backend_pid();" | Out-Null
    docker exec unifranz-timescaledb psql -U $PgUser -d $PgDb -c "SELECT timescaledb_pre_restore();" | Out-Null
    docker exec unifranz-timescaledb pg_restore -U $PgUser -d $PgDb --clean --if-exists --no-owner /tmp/zabbix-restore.dump
    docker exec unifranz-timescaledb psql -U $PgUser -d $PgDb -c "SELECT timescaledb_post_restore();" | Out-Null
    docker exec unifranz-timescaledb rm -f /tmp/zabbix-restore.dump
}
finally {
    Write-Host "[4/4] Reiniciando zabbix-server y gateway-api..." -ForegroundColor Cyan
    docker start unifranz-zabbix-server unifranz-gateway-api | Out-Null
}

Write-Host "[OK] Restauracion completada." -ForegroundColor Green
