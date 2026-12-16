# Plataforma de Monitoreo y Observabilidad TI — UNIFRANZ

![Versión](https://img.shields.io/badge/release-v1.0.0-E87722?style=for-the-badge)
![Zabbix](https://img.shields.io/badge/Zabbix-7.0%20LTS-red?style=for-the-badge)
![PostgreSQL](https://img.shields.io/badge/TimescaleDB-PG16-336791?style=for-the-badge)
![FastAPI](https://img.shields.io/badge/FastAPI-BFF%20%2B%20Reports-009688?style=for-the-badge)
![React](https://img.shields.io/badge/Portal-React%20%2B%20Vite-61DAFB?style=for-the-badge)

### VIDEO DEL PROYECTO: https://github.com/cbbeluisangelcacerescl-lab/Maquina-VM/releases/download/v1.0/Video-Plataforma.de.Monitoreo.Zabbix.mp4

Solución integral de monitoreo de sistemas operativos, observabilidad de servicios académicos y transparencia institucional diseñada para la **Universidad Privada Franz Tamayo (UNIFRANZ — Bolivia)** sobre **Zabbix 7.0 LTS**, **PostgreSQL 16 + TimescaleDB**, **Redis**, **FastAPI** y **React + Tailwind CSS**.

---

## Cumplimiento de Entregables del Proyecto

| # | Requisito Académico | Entregable en el Repositorio |
| :-: | :--- | :--- |
| **01** | **Solución tecnológica final** | Stack completo contenedorizado ([`docker-compose.yml`](./docker-compose.yml) + [`docker-compose.demo.yml`](./docker-compose.demo.yml)), módulo PHP oficial para Zabbix 7 ([`zabbix/modules/unifranz-dashboard`](./zabbix/modules/unifranz-dashboard)), Gateway BFF FastAPI y Portal Público React. |
| **02** | **Repositorio GitHub (`v1.0.0`)** | Este `README.md`, diagramas de arquitectura, 8 scripts idempotentes de aprovisionamiento, configuraciones saneadas sin credenciales privadas y etiqueta de versión `v1.0.0`. |
| **03** | **Manual de usuario** | [`docs/manual-usuario.md`](./docs/manual-usuario.md) — Operación del Portal Público (`:8088`), Centro de Observabilidad UNIFRANZ (`:8081`), alertas Discord y simulador Chaos Lab. |
| **04** | **Manual técnico** | [`docs/manual-tecnico.md`](./docs/manual-tecnico.md) y [`docs/architecture.md`](./docs/architecture.md) — Arquitectura, stack, despliegue, agentes Linux/Windows, TimescaleDB/pgAdmin y backups. |
| **05** | **Validación de la solución** | [`docs/validacion.md`](./docs/validacion.md) y [`evidencias/`](./evidencias/README.md) — Pruebas unitarias (`4/4 PASSED`), prueba de carga (`199.4 req/s`), cálculo SLI/SLA en vivo y 21 capturas reales del equipo. |
| **+** | **Documentación Académica** | [`Informe_Final_Sistemas_Operativos_UNIFRANZ.docx`](./Informe_Final_Sistemas_Operativos_UNIFRANZ.docx) y [`Presentacion.1.pdf`](./Presentacion.1.pdf). |

---

## Arquitectura del Sistema

```mermaid
flowchart LR
    subgraph Nodos["Sedes y Nodos Monitoreados"]
        ALP["VMs Alpine Linux\n(srv-moodle-lpz, srv-db-cbb, ap-piso1-scz)"]
        WIN["Estaciones Windows\n(laptop-win-1, laptop-win-2)"]
        URL["Plataformas Reales UNIFRANZ\n(Aula Virtual y Portal UX+)"]
        LAB["Chaos Lab y Topología Wi-Fi\n(Pisos 1–2 / Aulas 101–203)"]
    end

    subgraph Monitoreo["Core Zabbix 7.0 LTS"]
        PXY["Zabbix Proxy\n(proxy-sede-cbb)"]
        SRV["Zabbix Server 7.0\n(:10051 TCP)"]
        PG[("TimescaleDB\nPG 16")]
        ZUI["Zabbix Web UI\n+ Módulo UNIFRANZ"]
    end

    subgraph BFF["Gateway y Caché"]
        API["FastAPI Gateway\n(:8001)"]
        RDS[("Redis 7.4\nCaché 30s")]
        DSC["Discord Webhooks\n(Por Área y Severidad)"]
    end

    subgraph Usuarios["Acceso Web (Nginx Proxy)"]
        NGX["Nginx Reverse Proxy\n:8081 / :8088"]
        PUB["Portal Público\nReact + Tailwind (:8088)"]
    end

    ALP & WIN -- "Active Checks" --> SRV
    URL -- "HTTPS 120s" --> SRV
    LAB --> PXY --> SRV
    SRV <--> PG
    SRV --> ZUI
    SRV -- "Webhook Secret" --> API
    API -- "JSON-RPC (api_readonly)" --> ZUI
    API <--> RDS
    API --> DSC
    NGX --> ZUI
    NGX --> PUB
    PUB -- "/api/v1/public/status" --> NGX --> API
```

---

## Características Principales

1. **Identidad y Módulo Oficial UNIFRANZ para Zabbix 7 (`:8081`):** Extensión modular sin modificar el código base de Zabbix (`modules/unifranz-dashboard`), paleta institucional negro/naranja/blanco, branding en el Login vía Nginx `sub_filter` y vista ejecutiva **UNIFRANZ TI → Centro de Observabilidad** segmentada por sedes (`lpz`, `cbb`, `scz`, `central`).
2. **Portal Público de Disponibilidad Académica (`:8088`):** Interfaz React + Vite + Tailwind CSS desacoplada por caché **Redis** (patrón BFF) con actualización automática cada 30s, filtro por sede/ventana y cálculo en tiempo real de **SLI**, **SLA (99.5%)** y **Error Budget**.
3. **Centro de Reportería Empresarial (PDF y CSV):** Generación dinámica de 3 tipos de informes: *SLA Ejecutivo y Error Budget*, *Historial de Incidentes* y *Salud y Capacidad Operativa*.
4. **Enrutamiento Inteligente a Discord:** Clasificación automática por etiquetas (`area:plataformas`, `area:redes`) y severidad (`🚨 [INCIDENTE]`, `⚠️ [ADVERTENCIA]`, `ℹ️ [AVISO]`, `✅ [RESUELTO]`).
5. **Monitoreo Multiplataforma y Real:** Agentes activos en **Alpine Linux**, **Ubuntu** y **Windows 10/11**, sensores SSL/DNS/Firewall, topología Wi-Fi jerárquica por pisos/aulas y chequeo HTTPS directo a `aula-virtual.unifranz.edu.bo` y `portalestudiantil.unifranz.edu.bo`.

---

## Arranque Rápido

### 1. Configurar Variables de Entorno (Sin exponer secretos en Git)
```powershell
Copy-Item .env.example .env
```
Edita `.env` estableciendo tus propias contraseñas (`POSTGRES_PASSWORD`, `REDIS_PASSWORD`, `ZABBIX_API_PASSWORD`, `WEBHOOK_SHARED_SECRET`) y URLs de Discord si deseas alertas en vivo.

### 2. Levantar el Stack Docker Completo
```powershell
docker compose -f docker-compose.yml -f docker-compose.demo.yml up -d --build
```

### 3. Ejecutar Aprovisionamiento Idempotente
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

### 4. Accesos Locales
* **Portal Público UNIFRANZ Status:** `http://localhost:8088`
* **Consola Zabbix UNIFRANZ:** `http://localhost:8081` (`Admin` / `zabbix` — cambiar tras el primer inicio)
* **Swagger / Docs Gateway FastAPI:** `http://localhost:8001/docs`

---

## Estructura del Repositorio

```text
.
├── docker-compose.yml                 # Stack de producción (TimescaleDB, Redis, Zabbix 7, FastAPI, Portal, Nginx)
├── docker-compose.demo.yml            # Laboratorio multi-servicio, Proxy CBB, Agent2 Core y topología Wi-Fi
├── .env.example                       # Plantilla segura de variables de entorno (sin secretos reales)
├── Informe_Final_Sistemas_Operativos_UNIFRANZ.docx   # Informe académico final actualizado
├── Presentacion.1.pdf                 # Diapositivas oficiales de defensa
├── demo-lab/                          # Contenedores simuladores y script chaos-demo.ps1
├── docs/
│   ├── manual-usuario.md              # 03. Manual de Usuario
│   ├── manual-tecnico.md              # 04. Manual Técnico
│   ├── validacion.md                  # 05. Validación de la Solución
│   ├── architecture.md                # Decisiones de Arquitectura (ADRs)
│   ├── runbooks/RUNBOOK-OPERACION.md  # Guion de operación y defensa en vivo
│   └── vm-setup/                      # Guías e instaladores desatendidos (Alpine, Ubuntu, Windows)
├── evidencias/
│   ├── README.md                      # Índice ilustrado de evidencias por integrante
│   ├── Evidencias_Colaborativas_UNIFRANZ.pdf
│   ├── luis-angel/                    # Provisionamiento Alpine base, disco /dev/sda, DHCP y SSH
│   ├── rudi/                          # VM srv-db-cbb (PostgreSQL 17) y laptop-win-1 (CBB)
│   └── brandon/                       # VM ap-piso1-scz (net-snmp UDP/161) y laptop-win-2 (SCZ)
├── infrastructure/
│   ├── nginx/                         # Configuración reverse proxy, rate-limit y branding login
│   └── scripts/                       # Backup/Restore TimescaleDB y script de prueba de carga BFF
├── services/
│   ├── gateway-api/                   # Microservicio FastAPI, pruebas pytest y generador PDF/CSV
│   └── status-portal/                 # Frontend React + Vite + Tailwind CSS
└── zabbix/
    ├── modules/unifranz-dashboard/    # Módulo PHP oficial UNIFRANZ para Zabbix 7.0 LTS
    └── scripts/                       # Scripts JSON-RPC idempotentes de aprovisionamiento
```

---

## Equipo de Desarrollo — UNIFRANZ Cochabamba (2026)

* **Asignatura:** Sistemas Operativos — Paralelo 1
* **Docente:** Diego Patrick Cardenas Sejas
* **Estudiantes:**
  * Adam Fabricio Sánchez López
  * Luis Angel Caceres Claros
  * Rudi Choque Bautista
  * Brandon González Salazar
