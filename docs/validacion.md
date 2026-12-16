# Validación de la Solución — UNIFRANZ Observabilidad (`v1.0.0`)

Este documento recopila exclusivamente las pruebas ejecutadas, mediciones observadas en vivo, incidencias resueltas en campo y limitaciones identificadas durante la validación del sistema.

---

## 1. Cobertura del Entorno Validado

| Métrica de Inventario (Verificada en `TimescaleDB`) | Valor Observado |
| :--- | :--- |
| **Contenedores Docker en ejecución** | `13` (`unifranz-timescaledb`, `redis`, `zabbix-server`, `zabbix-web`, `nginx`, `gateway-api`, `status-portal`, `proxy-sede-cbb`, `zabbix-agent2` y 4 nodos demo) |
| **Hosts activos monitoreados (`status=0 AND flags=0`)** | `25` |
| **Ítems activos de recolección (`status=0`)** | `9,712` |
| **Triggers configurados (`status=0`)** | `3,689` |

Hosts representativos validados:
* **Nodos reales de compañeros (VMs Alpine Linux):** `srv-moodle-lpz`, `srv-db-cbb` (PostgreSQL 17), `ap-piso1-scz` (`net-snmp` UDP/161).
* **Estaciones Windows reales:** `laptop-win-1` (sede `cbb`), `laptop-win-2` (sede `scz`).
* **Plataformas reales de UNIFRANZ:** `unifranz-aula-virtual-real` (`https://aula-virtual.unifranz.edu.bo/login/index.php`) y `unifranz-portal-ux-real` (`https://portalestudiantil.unifranz.edu.bo/`).
* **Topología Wi-Fi simulada por pisos:** `fw-borde-lpz`, `sw-piso1-lpz`, `sw-piso2-lpz` y 6 Access Points (`ap-p1-aula101`..`103`, `ap-p2-aula201`..`203`).

---

## 2. Pruebas Automatizadas y de Rendimiento

### 2.1. Suite de Pruebas del Gateway FastAPI (`pytest`)
Ejecución verificada dentro del contenedor `unifranz-gateway-api` (`pytest -v`):

* `test_resolve_discord_targets_routes_by_area_and_severity` — **PASSED**
* `test_build_discord_embed_resolved_is_green` — **PASSED**
* `test_enterprise_reports_all_types_pdf_and_csv` — **PASSED**
* `test_api_endpoints_auth_cache_and_reports` — **PASSED**

**Resultado:** `4 passed in 4.87s` (verifica enrutamiento de webhooks por área y severidad, tarjetas Discord verdes de recuperación, exportación de los 3 tipos de reportes empresariales en PDF/CSV y autenticación del endpoint).

### 2.2. Prueba de Carga al Portal Público (Patrón BFF + Redis + Nginx)
Ejecutada contra `http://localhost:8088/api/v1/public/status` con `infrastructure/scripts/load-test-portal.py --requests 60 --concurrency 10`:

* **Total de peticiones:** `60` | **Concurrencia:** `10`
* **Tiempo total:** `0.30s` | **Throughput:** `199.4 req/s`
* **Respuestas `HTTP 200 OK`:** `60 / 60` (`0` errores)
* **Latencia p50:** `37.7 ms` | **Latencia p95:** `104.4 ms`

*(Nota: En pruebas de estrés previas con ráfagas de mayor concurrencia, Nginx protegió correctamente al backend devolviendo `HTTP 429 Too Many Requests` conforme a `limit_req` de `30 req/s` con burst `60`).*

---

## 3. Medición Real de SLI, SLA (99.5%) y Error Budget

Lectura verificada en vivo desde `GET http://localhost:8001/api/v1/public/status` (`2026-12-16`):

| Servicio Monitoreado | Estado | SLI (%) | Uptime | Downtime | Error Budget Restante |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Servicios Academicos UNIFRANZ** (Raíz) | Operativo | `100.000%` | `774,412 s` | `0 s` | `+3,891 s` (Cumple SLA) |
| **Wi-Fi Piso 2 (Aulas 201-203)** | Operativo | `99.996%` | `722,601 s` | `30 s` | `+3,601 s` (Cumple SLA) |
| **Enlace Internet Sede (ISP)** | Operativo | `99.983%` | `722,511 s` | `120 s` | `+3,510 s` (Cumple SLA) |
| **Wi-Fi Piso 1 (Aulas 101-103)** | Operativo | `99.965%` | `722,377 s` | `255 s` | `+3,375 s` (Cumple SLA) |
| **Moodle UNIFRANZ** | Operativo | `99.734%` | `772,352 s` | `2,060 s` | `+1,821 s` (Cumple SLA) |
| **Aula Virtual UNIFRANZ (Real)** | Operativo | `99.597%` | `682,994 s` | `2,766 s` | `+666 s` (Cumple SLA) |
| **Portal Academico DB** | Operativo | `99.485%` | `770,422 s` | `3,990 s` | `-119 s` (Bajo objetivo por pruebas CBB) |
| **Portal Estudiantil UX+ (Real)** | Operativo | `99.293%` | `680,913 s` | `4,847 s` | `-1,426 s` (Caídas/latencia externa real) |
| **Red Wi-Fi Campus** | Operativo | `98.023%` | `759,099 s` | `15,312 s` | `-11,498 s` (Incluye pruebas de caos SCZ) |

---

## 4. Problemas Resueltos durante las Pruebas en Laboratorio

| Problema Encontrado | Causa Raíz | Solución Implementada |
| :--- | :--- | :--- |
| Error `I/O error` al instalar paquetes en VM Alpine (`srv-db-cbb`) | La VM había arrancado en modo Live RAM desde la ISO sin disco particionado (`/dev/sda` ausente o sin formatear). | Se configuró el disco SATA virtual y se completó `setup-alpine` / `setup-disk -m sys /dev/sda` con persistencia en `/dev/sda3` (evidencia documentada en `evidencias/luis-angel/`). |
| Error `Permission denied` al iniciar PostgreSQL 17 en Alpine Linux | Aunque `/var/lib/postgresql/17/data` pertenecía a `postgres`, `postgresql.conf` es un enlace simbólico hacia `/etc/postgresql17/`, propiedad de `root`. | Se aplicó `chown -R postgres:postgres /etc/postgresql17` y `chmod 750 /etc/postgresql17`, logrando `Starting PostgreSQL 17 ... [ok]` (evidencia en `evidencias/rudi/`). |
| Servicio `snmpd` inexistente en `ap-piso1-scz` | La imagen mínima de Alpine no incluye demonio SNMP por defecto. | Se instaló `net-snmp` + `net-snmp-openrc`, configurando `/etc/snmp/snmpd.conf` en `udp:161` con comunidad `public` (evidencia en `evidencias/brandon/`). |
| Ruido excesivo de alertas por servicios efímeros de Windows (ej. `GoogleUpdaterInternalService*`) | El descubrimiento automático de servicios Windows alerta sobre servicios de actualización de ejecución puntual marcados como *Automatic (Delayed)*. | `provision_sensors_and_windows.py` actualizó la macro `{$SERVICE.NAME.NOT_MATCHES}` excluyendo servicios de actualización/borde no críticos. |
| Reinicios de servidor (`uptime < 10m`) clasificados como incidentes críticos rojos en Discord | La plantilla estándar de Linux marca `uptime < 10m` con severidad `Warning` o superior sin prefijo informativo. | Se ajustó `discord_router.py` para emitir `ℹ️ [AVISO]` o `⚠️ [ADVERTENCIA]` en color ámbar/azul cuando la severidad es menor a `Average/High`, reservando el rojo para fallas reales. |
| Cambio de IP al trasladarse de red doméstica a Hotspot móvil universitario | El adaptador Puente (Bridge) asigna nueva IP al anfitrión Zabbix y a las VMs al cambiar de subred (`192.168.0.x` → `192.168.43.x`). | Se documentó actualización rápida mediante `sed` en `zabbix_agent2.conf` (`ServerActive=<NUEVA_IP>`) y alternativa persistente vía VPN Mesh (Tailscale). |

---

## 5. Limitaciones Identificadas

1. **Seguridad SNMP de laboratorio:** Los nodos SNMP de demostración emplean SNMPv2c (`community: public`) dentro de la red local de pruebas; para despliegue en campus productivo UNIFRANZ se recomienda migrar a **SNMPv3** con autenticación y cifrado (`authPriv`).
2. **Exposición TLS en dominio institucional:** El Reverse Proxy Nginx actual escucha en HTTP local (`:8081` y `:8088`). En producción institucional debe acoplarse a un subdominio oficial (ej. `status.unifranz.edu.bo`) con certificados TLS/HTTPS (Let's Encrypt o PKI institucional).
3. **Dependencia de red externa en URLs reales:** Los escenarios web hacia `aula-virtual.unifranz.edu.bo` y `portalestudiantil.unifranz.edu.bo` requieren salida a Internet desde el contenedor `unifranz-zabbix-server`.
4. **Persistencia de estado durante presentaciones en hotspot:** Si el servidor anfitrión cambia de red Wi-Fi sin IP fija o VPN, los agentes activos en VMs deben actualizar su parámetro `ServerActive`.

---

## 6. Evidencias Visuales Colaborativas

Todas las capturas de validación generadas por los integrantes en máquinas virtuales Linux, servicios PostgreSQL/SNMP y estaciones Windows se encuentran organizadas y explicadas en:
* **[Índice de Evidencias Colaborativas (`evidencias/README.md`)](../evidencias/README.md)**
* **[Documento Consolidado de Evidencias (`Evidencias_Colaborativas_UNIFRANZ.pdf`)](../evidencias/Evidencias_Colaborativas_UNIFRANZ.pdf)**
