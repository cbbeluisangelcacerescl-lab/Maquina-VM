# Plataforma de Monitoreo y Observabilidad UNIFRANZ

Plataforma orientada a producción basada en **Zabbix 7.0 LTS** con **PostgreSQL 16 + TimescaleDB**, **Redis**, **FastAPI** (enrutamiento inteligente hacia **Discord**, BFF cacheado y reportes SLA) y un **Portal Público de Estado** en **React + Vite + Tailwind CSS**.

## Estado del Desarrollo por Fases

- [x] **Fase 0:** Fundamentos, estructura del monorepo, `docker-compose.yml` con redes aisladas, PostgreSQL + TimescaleDB, Redis y Nginx Reverse Proxy.
- [x] **Fase 1:** Despliegue operativo de servicios universitarios, monitoreo TCP/Agent/HTTP/SNMP, soporte multi-laptop (VMs) y Zabbix IT Services / SLAs.
- [x] **Fase 2:** Tema visual institucional UNIFRANZ y Módulo Frontend oficial para Zabbix 7.
- [x] **Fase 3:** Microservicio FastAPI (Webhook hacia Discord por áreas, caché en Redis, reportes SLA en PDF/CSV).
- [x] **Fase 4:** Portal Público de Estado (`UNIFRANZ Status`) en React + Vite + Tailwind CSS.
- [x] **Fase 5:** Hardening de producción, backups automatizados, auto-monitoreo y documentación final.

---

## Arranque Rápido (Fase 0)

### 1. Configurar variables de entorno
En PowerShell (Windows):

```powershell
Copy-Item .env.example .env
```

Edita `.env` y define contraseñas seguras para `POSTGRES_PASSWORD` y `REDIS_PASSWORD`.

### 2. Validar y levantar la infraestructura base

```powershell
docker compose config
docker compose up -d
```

### 3. Verificar estado de los servicios

```powershell
docker compose ps
docker compose logs -f zabbix-server
```

En el primer arranque, `zabbix-server` inicializará automáticamente el esquema de Zabbix 7.0 LTS y habilitará las *hypertables* de TimescaleDB (`ENABLE_TIMESCALEDB=true`). Este proceso tarda entre 30 y 90 segundos.

### 4. Accesos iniciales
* **Zabbix Web UI (vía Reverse Proxy):** `http://localhost:8080` (o `http://zabbix.localhost`)
  * Usuario inicial por defecto de Zabbix: `Admin` / Contraseña: `zabbix` (**cámbiala inmediatamente tras el primer ingreso**).
* **Portal Público (placeholder Fase 0):** `http://localhost`
* **Healthcheck del Proxy:** `http://localhost/health`
* **Puerto Zabbix Trapper / Agente Activo:** `10051/tcp`

---

## Laboratorio de Pruebas y Sedes (Fase 1)

### 1. Levantar el stack completo con Demo Lab y Proxy
```powershell
docker-compose -f docker-compose.yml -f docker-compose.demo.yml up -d --build
```

### 2. Aprovisionar hosts, checks TCP/HTTP/SNMP, Auto-Registro y SLAs
```powershell
python zabbix/scripts/provision_phase1.py
```

### 3. Simular fallos en vivo durante la demostración
```powershell
.\demo-lab\chaos-demo.ps1 -Action status
.\demo-lab\chaos-demo.ps1 -Action moodle-down
.\demo-lab\chaos-demo.ps1 -Action wifi-down
.\demo-lab\chaos-demo.ps1 -Action recover-all
```

### 4. Conectar VMs de compañeros
Consulta [docs/vm-setup/GUIA-VMS-EQUIPO.md](docs/vm-setup/GUIA-VMS-EQUIPO.md) y el instalador [docs/vm-setup/install-agent-ubuntu.sh](docs/vm-setup/install-agent-ubuntu.sh).

---

## Personalización Oficial UNIFRANZ (Fase 2)

El módulo oficial vive en `zabbix/modules/unifranz-dashboard` (montado por volumen en `zabbix-web`, sin modificar el núcleo de Zabbix). Para registrarlo y activarlo automáticamente vía API:

```powershell
python zabbix/scripts/enable_module_phase2.py
```

Luego abre `http://localhost:8081` y entra a **UNIFRANZ TI → Centro de Observabilidad** en el menú lateral.

---

## Gateway FastAPI, Discord Webhooks y Reportes SLA (Fase 3)

### 1. Configurar Webhooks de Discord (opcional)
En `.env`, pega las URLs de webhook de tus canales de Discord (`DISCORD_WEBHOOK_PLATAFORMAS`, `DISCORD_WEBHOOK_REDES`, `DISCORD_WEBHOOK_CRITICOS`).

### 2. Aprovisionar usuario API y Webhook en Zabbix
```powershell
python zabbix/scripts/provision_phase3.py
```

### 3. Endpoints principales del Gateway (`http://localhost:8001` y `/api/` en `:8088`)
* **Estado público cacheado en Redis:** `GET http://localhost:8001/api/v1/public/status`
* **Reporte SLA en PDF:** `GET http://localhost:8001/api/v1/reports/sla?format=pdf`
* **Reporte SLA en CSV:** `GET http://localhost:8001/api/v1/reports/sla?format=csv`
* **Historial de alertas enrutadas:** `GET http://localhost:8001/api/v1/webhooks/history`

---

## Portal Público de Estado (Fase 4)

Disponible en **`http://localhost:8088`** (React + Vite + Tailwind CSS servido vía Nginx), consumiendo únicamente la API cacheada en Redis `/api/v1/public/status` sin exponer Zabbix ni PostgreSQL al público.

---

## Producción, Backups, Auto-Monitoreo y Entrega (Fase 5)

* **Auto-monitoreo del core:** `python zabbix/scripts/provision_phase5.py`
* **Backup TimescaleDB + Config:** `.\infrastructure\scripts\backup-zabbix.ps1`
* **Restauración:** `.\infrastructure\scripts\restore-zabbix.ps1 -DumpPath <archivo.dump>`
* **Prueba de carga BFF:** `python infrastructure/scripts/load-test-portal.py`
* **Documentación de Arquitectura (ADRs):** [docs/architecture.md](docs/architecture.md)
* **Runbook de Operación y Defensa:** [docs/runbooks/RUNBOOK-OPERACION.md](docs/runbooks/RUNBOOK-OPERACION.md)
