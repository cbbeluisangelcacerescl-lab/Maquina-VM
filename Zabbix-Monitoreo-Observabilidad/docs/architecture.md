# Decisiones de Arquitectura (ADR) — Plataforma UNIFRANZ

## ADR-01: Zabbix 7.0 LTS como núcleo sobre Docker + TimescaleDB
* **Contexto:** Construir desde cero un motor de recolección distribuida, evaluación de expresiones, SNMP, monitoreo sintético y cálculo SLA supera el alcance de un proyecto semestral y arriesga estabilidad en producción.
* **Decisión:** Adoptar `zabbix-server-pgsql:alpine-7.0-latest` y `zabbix-web-nginx-pgsql:alpine-7.0-latest` sobre `timescale/timescaledb:2.17.2-pg16` con `ENABLE_TIMESCALEDB=true`.
* **Consecuencia:** Compresión e *hypertables* nativas para tablas históricas (`history*`, `trends*`, `auditlog`), facilitando retención prolongada y consultas rápidas de SLA.

## ADR-02: Personalización sin modificar código core (Módulo Oficial + Nginx `sub_filter`)
* **Contexto:** Editar archivos PHP o CSS internos del contenedor de Zabbix rompe la compatibilidad ante actualizaciones de seguridad.
* **Decisión:** Toda la personalización vive externamente en [unifranz-dashboard](../../zabbix/modules/unifranz-dashboard/manifest.json) (montado como volumen de solo lectura) y en [nginx.conf](../../infrastructure/nginx/nginx.conf) (`sub_filter` para extender el diseño institucional al Login sin autenticación).
* **Consecuencia:** Actualizaciones de Zabbix `7.0.x` son seguras mediante cambio de etiqueta de imagen.

## ADR-03: Patrón BFF con Caché Redis para el Portal Público
* **Contexto:** Conectar un portal público estudiantil directamente a la API JSON-RPC de Zabbix expone credenciales y puede saturar PostgreSQL ante caídas masivas.
* **Decisión:** `unifranz-gateway-api` (FastAPI) consulta Zabbix cada 30 segundos en segundo plano mediante el usuario de mínimo privilegio `api_readonly`, almacena el resumen en Redis (`unifranz:public_status:v1`) y lo sirve vía Nginx con *rate limiting* (`30 req/s`, *burst* `60`).
* **Consecuencia:** El Portal Público (`React + Vite + Tailwind CSS`) escala a cientos de peticiones por segundo sin impactar a Zabbix.

## ADR-04: Enrutamiento Inteligente a Discord y Reportería SLA
* **Decisión:** Zabbix envía eventos vía Webhook Media Type hacia `POST /api/v1/webhooks/zabbix` autenticado con `X-Webhook-Secret`. FastAPI enruta según etiquetas (`area:plataformas`, `area:redes`, severidad `>= 4`) hacia canales Discord diferenciados y genera reportes PDF (ReportLab) y CSV desde `sla.getsli`.

## ADR-05: Topología Multi-Sede y VMs con Modo Activo
* **Decisión:** Uso de **Zabbix Proxy** (`proxy-sede-cbb` con buffer SQLite3) para tolerancia a cortes de enlace y **Zabbix Agent 2 en Modo Activo** (`10051/tcp`) con auto-registro por `HostMetadata=UNIFRANZ-VM`, compatible con VPN Mesh (Tailscale/ZeroTier) entre laptops o sedes.
