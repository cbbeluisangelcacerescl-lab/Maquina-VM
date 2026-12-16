# Runbook de Operación y Defensa — Plataforma UNIFRANZ

## 1. Mapa de Servicios y Puertos Locales
| Servicio | URL / Puerto | Propósito |
| :--- | :--- | :--- |
| **Portal Público UNIFRANZ Status** | `http://localhost:8088` | Portal estudiantil/docente (React + Vite + Tailwind) |
| **Zabbix Web UI (UNIFRANZ)** | `http://localhost:8081` (o `http://zabbix.localhost`) | Consola administrativa y Centro de Observabilidad |
| **Gateway FastAPI (Docs)** | `http://localhost:8001/docs` | API BFF, Webhooks Discord y generador PDF/CSV |
| **Moodle Demo (Chaos Lab)** | `http://localhost:8089` | Simulador académico para demostraciones en vivo |
| **Zabbix Trapper / Agentes** | `10051/tcp` | Recepción de `zabbix-agent2` activo y `zabbix-proxy` |

> **Seguridad inicial obligatoria:** Al pasar a producción real, inicia sesión en `http://localhost:8081` (`Admin` / `zabbix`) y cambia inmediatamente la contraseña de `Admin` en *Users → Users*.

---

## 2. Arranque, Parada y Verificación

```powershell
# Levantar stack completo (Core + Demo Lab)
docker-compose -f docker-compose.yml -f docker-compose.demo.yml up -d

# Ver estado de salud de los 12 contenedores
docker ps --filter "name=unifranz-" --format "table {{.Names}}`t{{.Status}}`t{{.Ports}}"

# Aprovisionamiento idempotente completo (si se despliega desde cero en servidor limpio)
python zabbix/scripts/provision_phase1.py
python zabbix/scripts/enable_module_phase2.py
python zabbix/scripts/provision_phase3.py
python zabbix/scripts/provision_phase5.py
```

---

## 3. Respaldo (Backup) y Restauración

```powershell
# Crear backup comprimido de TimescaleDB + configuraciones (retencion 7 dias)
.\infrastructure\scripts\backup-zabbix.ps1

# Restaurar desde un archivo .dump especifico
.\infrastructure\scripts\restore-zabbix.ps1 -DumpPath .\backups\<TIMESTAMP>\zabbix-timescaledb.dump
```

---

## 4. Prueba de Carga del Portal Público

```powershell
python infrastructure/scripts/load-test-portal.py --requests 120 --concurrency 15
```

---

## 5. Guion de Demostración en Vivo (5 Minutos ante Docente)

1. **Mostrar estado operativo:**
   * Portal Público: `http://localhost:8088` (todo en verde, descargar **Reporte SLA PDF**).
   * Zabbix UNIFRANZ: `http://localhost:8081` → **UNIFRANZ TI → Centro de Observabilidad** (sedes LPZ, CBB, SCZ, Central y `Observabilidad-Core`).
2. **Inyectar caída en Moodle (`area:plataformas`):**
   ```powershell
   .\demo-lab\chaos-demo.ps1 -Action moodle-down
   ```
   * En ~20–30s llega la alerta roja a `#alertas-plataformas` y `#incidentes-criticos` en Discord, y el Portal Público refleja la interrupción.
3. **Inyectar caída en Wi-Fi SNMP (`area:redes`) o en una VM de compañero (`sudo systemctl stop nginx`):**
   ```powershell
   .\demo-lab\chaos-demo.ps1 -Action wifi-down
   ```
   * La alerta llega exclusivamente a `#alertas-redes-wifi`, demostrando enrutamiento por etiquetas.
4. **Restaurar todo y verificar recuperación:**
   ```powershell
   .\demo-lab\chaos-demo.ps1 -Action recover-all
   ```
   * Discord recibe tarjetas verdes **`[RESUELTO]`** con la duración exacta y el cálculo de SLI se actualiza automáticamente.

---

## 6. Resolución Rápida de Problemas
* **No llegan alertas a Discord:** Verifica que `DISCORD_WEBHOOK_PLATAFORMAS`, `DISCORD_WEBHOOK_REDES` y `DISCORD_WEBHOOK_CRITICOS` en `.env` no estén vacías, y recrea el contenedor con `docker-compose -f docker-compose.yml -f docker-compose.demo.yml up -d gateway-api`.
* **Una VM de compañero no se auto-registra:** Verifica conectividad al puerto `10051/tcp` (Firewall de Windows + IP Tailscale/Bridged) y revisa `/var/log/zabbix/zabbix_agent2.log` dentro de la VM.
