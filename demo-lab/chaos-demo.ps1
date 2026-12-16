<#
.SYNOPSIS
    Script de demostracion en vivo (Chaos Lab) para la presentacion UNIFRANZ.
.EXAMPLE
    .\demo-lab\chaos-demo.ps1 -Action moodle-down
    .\demo-lab\chaos-demo.ps1 -Action moodle-slow
    .\demo-lab\chaos-demo.ps1 -Action wifi-down
    .\demo-lab\chaos-demo.ps1 -Action recover-all
#>

param(
    [Parameter(Mandatory = $true)]
    [ValidateSet("status", "moodle-down", "moodle-slow", "moodle-up", "wifi-down", "wifi-up", "db-down", "db-up", "proxy-disconnect", "proxy-connect", "wifi-isp-slow", "wifi-piso1-down", "wifi-aula202-down", "wifi-borde-down", "wifi-topology-up", "recover-all")]
    [string]$Action
)

$MoodleChaosUrl = "http://localhost:8089/admin/chaos"
$WifiTopoUrl = "http://localhost:8100"

switch ($Action) {
    "status" {
        Write-Host "=== Estado de contenedores Demo Lab ===" -ForegroundColor Cyan
        docker ps --filter "name=unifranz-" --format "table {{.Names}}`t{{.Status}}`t{{.Ports}}"
        try {
            $state = Invoke-RestMethod -Uri $MoodleChaosUrl -Method Get -TimeoutSec 3
            Write-Host "Moodle Chaos State: $($state | ConvertTo-Json -Compress)" -ForegroundColor Yellow
        } catch {
            Write-Host "demo-moodle no responde en $MoodleChaosUrl" -ForegroundColor Red
        }
    }
    "moodle-down" {
        Invoke-RestMethod -Uri "$MoodleChaosUrl`?mode=down" -Method Post | Out-Null
        Write-Host "[CHAOS] demo-moodle ahora devuelve HTTP 503." -ForegroundColor Red
    }
    "moodle-slow" {
        Invoke-RestMethod -Uri "$MoodleChaosUrl`?mode=slow&delay=4.5" -Method Post | Out-Null
        Write-Host "[CHAOS] demo-moodle ahora tiene latencia artificial de 4.5s." -ForegroundColor Yellow
    }
    "moodle-up" {
        Invoke-RestMethod -Uri "$MoodleChaosUrl`?mode=normal" -Method Post | Out-Null
        Write-Host "[OK] demo-moodle restaurado a modo normal." -ForegroundColor Green
    }
    "wifi-down" {
        docker stop unifranz-demo-wifi-snmp | Out-Null
        Write-Host "[CHAOS] unifranz-demo-wifi-snmp detenido (caida SNMP/Wi-Fi)." -ForegroundColor Red
    }
    "wifi-up" {
        docker start unifranz-demo-wifi-snmp | Out-Null
        Write-Host "[OK] unifranz-demo-wifi-snmp restaurado." -ForegroundColor Green
    }
    "db-down" {
        docker stop unifranz-demo-portal-db | Out-Null
        Write-Host "[CHAOS] unifranz-demo-portal-db detenido (caida TCP 5432)." -ForegroundColor Red
    }
    "db-up" {
        docker start unifranz-demo-portal-db | Out-Null
        Write-Host "[OK] unifranz-demo-portal-db restaurado." -ForegroundColor Green
    }
    "proxy-disconnect" {
        docker network disconnect unifranz-observability_monitoring-net unifranz-proxy-sede-cbb
        Write-Host "[CHAOS] Proxy Sede Cochabamba desconectado de la red." -ForegroundColor Yellow
    }
    "proxy-connect" {
        docker network connect unifranz-observability_monitoring-net unifranz-proxy-sede-cbb
        Write-Host "[OK] Proxy Sede Cochabamba reconectado (sincronizando buffer)." -ForegroundColor Green
    }
    "wifi-isp-slow" {
        Invoke-RestMethod -Uri "$WifiTopoUrl/chaos?target=isp&state=slow" -Method Post | Out-Null
        Write-Host "[CHAOS] Enlace Internet Sede con latencia alta (280 ms)." -ForegroundColor Yellow
    }
    "wifi-piso1-down" {
        Invoke-RestMethod -Uri "$WifiTopoUrl/chaos?target=sw-piso1&state=down" -Method Post | Out-Null
        Write-Host "[CHAOS] Switch Piso 1 caido (afecta Aulas 101-103; Zabbix suprime alertas hijas)." -ForegroundColor Red
    }
    "wifi-aula202-down" {
        Invoke-RestMethod -Uri "$WifiTopoUrl/chaos?target=ap-p2-202&state=down" -Method Post | Out-Null
        Write-Host "[CHAOS] Access Point Aula 202 (Piso 2) caido." -ForegroundColor Red
    }
    "wifi-borde-down" {
        Invoke-RestMethod -Uri "$WifiTopoUrl/chaos?target=fw-borde&state=down" -Method Post | Out-Null
        Write-Host "[CHAOS] Router/Firewall de Sede caido (afecta todo el edificio)." -ForegroundColor Red
    }
    "wifi-topology-up" {
        Invoke-RestMethod -Uri "$WifiTopoUrl/chaos?target=recover" -Method Post | Out-Null
        Write-Host "[OK] Topologia Wi-Fi por pisos restaurada." -ForegroundColor Green
    }
    "recover-all" {
        try { Invoke-RestMethod -Uri "$MoodleChaosUrl`?mode=normal" -Method Post | Out-Null } catch {}
        try { Invoke-RestMethod -Uri "$WifiTopoUrl/chaos?target=recover" -Method Post | Out-Null } catch {}
        docker start unifranz-demo-wifi-snmp unifranz-demo-portal-db 2>$null | Out-Null
        docker network connect unifranz-observability_monitoring-net unifranz-proxy-sede-cbb 2>$null | Out-Null
        Write-Host "[OK] Todos los servicios del Demo Lab han sido restaurados." -ForegroundColor Green
    }
}
