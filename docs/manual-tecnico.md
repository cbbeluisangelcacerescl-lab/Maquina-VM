# Manual Técnico — Plataforma de Monitoreo y Observabilidad UNIFRANZ

**Versión:** `1.0.0` | **Motor Base:** Zabbix 7.0 LTS sobre Docker + PostgreSQL 16 / TimescaleDB

---

## 1. Arquitectura General y Stack Tecnológico

El sistema implementa una arquitectura desacoplada en cuatro capas sobre contenedores Docker aislados en tres redes (`frontend-net`, `backend-net`, `monitoring-net`).

```mermaid
flowchart TD
    subgraph Infra["Capa 1: Infraestructura Monitoreada"]
        VM1["VMs Alpine Linux (srv-moodle-lpz, srv-db-cbb, ap-piso1-scz)"]
        WIN["Estaciones Windows (laptop-win-1, laptop-win-2)"]
        WEB["URLs Reales UNIFRANZ (Aula Virtual y Portal UX+)"]
        DEMO["Lab Contenedores (demo-moodle, demo-portal-db, wifi-snmp, wifi-topology)"]
    end

    subgraph Core["Capa 2: Motor de Monitoreo y Persistencia"]
        PROXY["Zabbix Proxy SQLite3 (proxy-sede-cbb)"]
        ZBX["Zabbix Server 7.0 LTS (:10051)"]
        TSDB[("PostgreSQL 16 + TimescaleDB (:5433->5432)")]
        ZWEB["Zabbix Web + Módulo UNIFRANZ PHP"]
    end

    subgraph BFF["Capa 3: Gateway FastAPI y Caché"]
        GW["FastAPI Gateway (:8001)"]
        RED[("Redis 7.4 BFF Cache")]
        DISC["Discord Webhooks (#plataformas, #redes-wifi, #criticos)"]
    end

    subgraph Edge["Capa 4: Exposición y Reverse Proxy"]
        NGX["Nginx Reverse Proxy (:8081 Zabbix / :8088 Portal)"]
        PORTAL["Portal Público React + Vite + Tailwind"]
    end

    VM1 -- "Active Checks 10051/TCP" --> ZBX
    WIN -- "Active Checks 10051/TCP" --> ZBX
    WEB -- "HTTPS Sintético" --> ZBX
    DEMO -- "Agent / TCP / SNMP" --> PROXY --> ZBX
    ZBX <--> TSDB
    ZBX --> ZWEB
    ZBX -- "Webhook POST + X-Webhook-Secret" --> GW
    GW -- "JSON-RPC (api_readonly)" --> ZWEB
    GW <--> RED
    GW --> DISC
    NGX --> ZWEB
    NGX --> PORTAL
    PORTAL -- "/api/v1/* (Rate Limit 30r/s)" --> NGX --> GW
```

### 1.1. Inventario de Componentes (`docker-compose.yml` + `docker-compose.demo.yml`)

| Contenedor | Imagen / Tecnología | Puerto Host | Función |
| :--- | :--- | :--- | :--- |
| `unifranz-timescaledb` | `timescale/timescaledb:2.17.2-pg16` | `127.0.0.1:5433` | Base de datos relacional y series temporales (*hypertables* Zabbix). |
| `unifranz-redis` | `redis:7.4-alpine` | Interno `6379` | Caché BFF de estado público (`TTL=30s`) y almacenamiento temporal. |
| `unifranz-zabbix-server` | `zabbix/zabbix-server-pgsql:alpine-7.0-latest` | `10051/tcp` | Recolección activa/pasiva, evaluador de triggers, ICMP, SNMP y Web Checks. |
| `unifranz-zabbix-web` | `zabbix/zabbix-web-nginx-pgsql:alpine-7.0-latest` | Interno `8080` | Frontend PHP 8 + módulo oficial montado en `modules/unifranz-dashboard`. |
| `unifranz-gateway-api` | Python 3.11 + FastAPI + ReportLab | `8001` | API BFF (`/api/v1/public/status`), enrutador Discord y motor de reportes PDF/CSV. |
| `unifranz-status-portal` | Node build → Nginx static (React + Vite + Tailwind) | Interno `80` | Portal Público de Disponibilidad Académica y Centro de Reportes. |
| `unifranz-nginx` | `nginx:1.27-alpine` | `8088`, `8081`, `80` | Reverse Proxy unificado, *rate limiting* (`30 req/s`) y branding Login (`sub_filter`). |
| `unifranz-proxy-sede-cbb` | `zabbix/zabbix-proxy-sqlite3:alpine-7.0-latest` | Interno `10051` | Proxy con buffer SQLite3 local para tolerancia a cortes de red por sede. |
| `unifranz-zabbix-agent2` | `zabbix/zabbix-agent2:alpine-7.0-latest` | Interno `10050` | Auto-monitoreo del nodo core Docker y chequeos DNS/HTTPS locales. |
| Servicios Demo (`demo-*`) | Nginx, PostgreSQL 16, `net-snmp`, Python/Alpine | `8089` (Moodle) | Entorno de laboratorio para simulaciones de fallas (`moodle-down`, `wifi-down`, topología pisos). |

---

## 2. Requisitos y Procedimiento de Instalación

### 2.1. Prerrequisitos
* Docker Desktop (Windows/Linux/macOS) con Docker Compose v2.
* Python `>= 3.11` (para ejecutar los scripts de aprovisionamiento y pruebas de carga desde el anfitrión).
* Puertos locales libres: `8081`, `8088`, `8001`, `10051` y `5433` (solo `127.0.0.1`).
* En Windows Server/Desktop anfitrión: abrir regla entrante en Firewall para TCP `10051` si se conectarán VMs externas en modo Puente (Bridge).

### 2.2. Despliegue Paso a Paso

1. **Configurar variables de entorno:**
   ```powershell
   Copy-Item .env.example .env
   ```
   Edita `.env` definiendo contraseñas robustas para `POSTGRES_PASSWORD`, `REDIS_PASSWORD`, `ZABBIX_API_PASSWORD`, `WEBHOOK_SHARED_SECRET` y opcionalmente las URLs de Webhooks de Discord (`DISCORD_WEBHOOK_PLATAFORMAS`, `DISCORD_WEBHOOK_REDES`, `DISCORD_WEBHOOK_CRITICOS`).

2. **Levantar la plataforma completa:**
   ```powershell
   docker compose -f docker-compose.yml -f docker-compose.demo.yml up -d --build
   ```
   Espera entre 30 y 90 segundos mientras `unifranz-zabbix-server` inicializa el esquema en TimescaleDB y habilita *hypertables*. Verifica salud con:
   ```powershell
   docker ps --filter "name=unifranz-" --format "table {{.Names}}`t{{.Status}}"
   ```

3. **Aprovisionamiento Idempotente vía JSON-RPC:**
   ```powershell
   python zabbix/scripts/provision_phase1.py
   python zabbix/scripts/enable_module_phase2.py
   python zabbix/scripts/provision_phase3.py
   python zabbix/scripts/provision_phase5.py
   python zabbix/scripts/provision_vm_templates.py
   python zabbix/scripts/provision_wifi_topology.py
   python zabbix/scripts/provision_sensors_and_windows.py
   python zabbix/scripts/provision_real_unifranz_urls.py
   ```
   *Qué automatiza cada script:*
   - `provision_phase1.py`: Grupos de hosts, `proxy-sede-cbb`, servicios demo, reglas de auto-registro (`HostMetadata=UNIFRANZ-VM`) y árbol SLA/IT Services inicial.
   - `enable_module_phase2.py`: Registra y habilita el módulo PHP oficial `unifranz-dashboard`.
   - `provision_phase3.py`: Crea el usuario API `api_readonly`, el *Media Type* Webhook hacia `unifranz-gateway-api` con secreto HMAC/Bearer y la acción de disparo.
   - `provision_phase5.py`: Auto-monitoreo del core Docker (`zabbix-core-node`, `unifranz-timescaledb`, `unifranz-redis`, `unifranz-gateway-api`, `unifranz-status-portal`).
   - `provision_vm_templates.py`: Reglas de auto-registro por sede (`UNIFRANZ-VM:lpz`, `cbb`, `scz`) aplicando *Linux by Zabbix agent active* y vinculación idempotente.
   - `provision_wifi_topology.py`: Topología multicapa `fw-borde-lpz` → `sw-piso1-lpz`/`sw-piso2-lpz` → 6 Access Points (`Aula 101–203`).
   - `provision_sensors_and_windows.py`: Sensores HTTP/TLS (expiración de certificados), firewall/borde, filtros Windows (`{$SERVICE.NAME.NOT_MATCHES}` para omitir servicios efímeros como `GoogleUpdater*`) y severidad `Warning` en eventos de reinicio (`uptime < 10m`).
   - `provision_real_unifranz_urls.py`: Escenarios Web HTTPS pasivos (cada `120s`, `2` reintentos) para `https://aula-virtual.unifranz.edu.bo/login/index.php` y `https://portalestudiantil.unifranz.edu.bo/`.

---

## 3. Despliegue de Agentes en Nodos Remotos

Los instaladores desatendidos residen en [`docs/vm-setup/`](./vm-setup/):
* **Alpine Linux (VMs ligeras):** [`install-agent-alpine.sh`](./vm-setup/install-agent-alpine.sh) instala `zabbix-agent2` + `openrc`, configura modo activo (`ServerActive=<IP_ZABBIX>:10051`), asigna `HostMetadata=UNIFRANZ-VM:<sede>` e inicia el servicio.
* **Ubuntu / Debian:** [`install-agent-ubuntu.sh`](./vm-setup/install-agent-ubuntu.sh) instala paquete oficial de repositorio Zabbix 7.0 LTS y configura `systemd`.
* **Windows 10 / 11:** [`install-agent-windows.ps1`](./vm-setup/install-agent-windows.ps1) descarga el MSI oficial de Zabbix Agent 2 `7.0 LTS`, configura `zabbix_agent2.conf` en modo activo con `HostMetadata=UNIFRANZ-WIN:<sede>` y valida conexión TCP `10051`.

Para detalles paso a paso en red compartida/Bridge/Tailscale consulta [`docs/vm-setup/GUIA-VMS-EQUIPO.md`](./vm-setup/GUIA-VMS-EQUIPO.md) y [`docs/vm-setup/GUIA-WINDOWS-EQUIPO.md`](./vm-setup/GUIA-WINDOWS-EQUIPO.md).

---

## 4. Administración, Base de Datos y Mantenimiento

### 4.1. Inspección en pgAdmin 4 / PostgreSQL (TimescaleDB)
La instancia TimescaleDB está enlazada exclusivamente en loopback (`127.0.0.1:5433`) para administración local sin exposición a LAN:
* **Host:** `127.0.0.1` | **Puerto:** `5433` | **Base de datos:** `zabbix` | **Usuario:** `zabbix` (contraseña configurada en `.env`).
* Tablas principales de consulta: `hosts` (inventario), `items` (sensores e intervalos), `triggers` (reglas y severidad), `problem` (incidentes activos), `events` (histórico de alertas) y `services` / `sla` (acuerdos de nivel de servicio).

### 4.2. Respaldo y Restauración
```powershell
# Generar respaldo comprimido (.dump pg_dump -Fc) + configuraciones Nginx/Zabbix (retención 7 días)
.\infrastructure\scripts\backup-zabbix.ps1

# Restaurar un respaldo existente
.\infrastructure\scripts\restore-zabbix.ps1 -DumpPath .\backups\<TIMESTAMP>\zabbix-timescaledb.dump
```

### 4.3. Seguridad y Hardening
* El usuario `Admin` de Zabbix debe cambiar la contraseña inicial `zabbix` antes de exponer en red institucional.
* El portal público nunca consulta directamente a Zabbix ni a PostgreSQL; consume únicamente `unifranz-gateway-api` respaldado por Redis (`unifranz:public_status:v1`).
* Todas las credenciales viven exclusivamente en `.env` (ignorado por Git mediante `.gitignore`).
* El módulo visual (`zabbix/modules/unifranz-dashboard`) está montado como `:ro` (*read-only*) para no alterar el código fuente del contenedor de Zabbix ante futuras actualizaciones.
