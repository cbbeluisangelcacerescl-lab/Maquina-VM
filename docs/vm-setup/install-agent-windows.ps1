<#
.SYNOPSIS
    Instalador automatico de Zabbix Agent 2 (7.0 LTS) para las laptops Windows de los companeros.
    Ejecutar en PowerShell como Administrador.
.EXAMPLE
    .\install-agent-windows.ps1 -ZabbixServerIP "192.168.43.10" -Hostname "laptop-win-companero1" -Sede "cbb"
#>

param(
    [Parameter(Mandatory = $true)]
    [string]$ZabbixServerIP,

    [string]$Hostname = $env:COMPUTERNAME.ToLower(),

    [ValidateSet("lpz", "cbb", "scz", "ea", "central")]
    [string]$Sede = "cbb"
)

$ErrorActionPreference = "Stop"

# Verificar permisos de Administrador
$IsAdmin = ([Security.Principal.WindowsPrincipal] [Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
if (-not $IsAdmin) {
    Write-Error "Debes abrir PowerShell como Administrador para instalar Zabbix Agent 2."
    exit 1
}

$InstallerUrl = "https://cdn.zabbix.com/zabbix/binaries/stable/7.0/latest/zabbix_agent2-7.0-latest-windows-amd64-openssl.msi"
$MsiPath = Join-Path $env:TEMP "zabbix_agent2-7.0-windows-amd64.msi"
$LocalMsi = Join-Path $PSScriptRoot "zabbix_agent2-7.0-windows-amd64.msi"

if (Test-Path $LocalMsi) {
    Write-Host "[1/4] Usando instalador local encontrado junto al script..." -ForegroundColor Cyan
    Copy-Item $LocalMsi $MsiPath -Force
} else {
    Write-Host "[1/4] Descargando Zabbix Agent 2 (7.0 LTS) para Windows..." -ForegroundColor Cyan
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    Invoke-WebRequest -Uri $InstallerUrl -OutFile $MsiPath
}

Write-Host "[2/4] Instalando servicio Zabbix Agent 2 en silencio..." -ForegroundColor Cyan
$MsiArgs = @(
    "/i", "`"$MsiPath`"",
    "/qn", "/norestart",
    "SERVER=`"$ZabbixServerIP`"",
    "SERVERACTIVE=`"${ZabbixServerIP}:10051`"",
    "HOSTNAME=`"$Hostname`"",
    "HOSTMETADATA=`"UNIFRANZ-WIN sede:$Sede`"",
    "ENABLEPATH=1"
)
$Proc = Start-Process -FilePath "msiexec.exe" -ArgumentList $MsiArgs -Wait -PassThru
if ($Proc.ExitCode -ne 0) {
    throw "msiexec fallo con codigo $($Proc.ExitCode)."
}
Remove-Item $MsiPath -Force -ErrorAction SilentlyContinue

Write-Host "[3/4] Garantizando configuracion explicita en zabbix_agent2.conf..." -ForegroundColor Cyan
$ConfCandidates = @(
    "C:\Program Files\Zabbix Agent 2\zabbix_agent2.conf",
    "C:\Program Files (x86)\Zabbix Agent 2\zabbix_agent2.conf"
)
$ConfPath = $ConfCandidates | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $ConfPath) {
    throw "No se encontro zabbix_agent2.conf tras la instalacion."
}

$Lines = Get-Content $ConfPath | Where-Object {
    $_ -notmatch '^(Server|ServerActive|Hostname|HostMetadata)='
}
$Lines += @(
    "",
    "# --- Configuracion UNIFRANZ Observabilidad ---",
    "Server=$ZabbixServerIP",
    "ServerActive=${ZabbixServerIP}:10051",
    "Hostname=$Hostname",
    "HostMetadata=UNIFRANZ-WIN sede:$Sede"
)
[System.IO.File]::WriteAllLines($ConfPath, [string[]]$Lines, (New-Object System.Text.UTF8Encoding($false)))

Write-Host "[4/4] Reiniciando servicio Zabbix Agent 2 y verificando conexion a ${ZabbixServerIP}:10051..." -ForegroundColor Cyan
Restart-Service -Name "Zabbix Agent 2"
Get-Service -Name "Zabbix Agent 2" | Select-Object Name, Status, StartType

$ConnTest = Test-NetConnection -ComputerName $ZabbixServerIP -Port 10051 -WarningAction SilentlyContinue
if ($ConnTest.TcpTestSucceeded) {
    Write-Host "[OK] Conexion TCP 10051 exitosa! '$Hostname' aparecera en Zabbix en ~30-60s." -ForegroundColor Green
} else {
    Write-Warning "El servicio esta corriendo pero NO alcanza ${ZabbixServerIP}:10051. Revisa que esten en el mismo Hotspot y el Firewall de la laptop Zabbix."
}
