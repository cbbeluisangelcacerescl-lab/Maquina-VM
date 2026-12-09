# Análisis de Factibilidad y Plan de Mejoras (Revisión con Docente)

> [!IMPORTANT]
> Este documento evalúa técnicamente los **4 puntos solicitados por tu docente** tras la revisión del avance actual, determina qué es viable añadir de forma segura y ética antes de la presentación final, y propone cómo integrarlos sobre la arquitectura existente (**Zabbix 7.0 LTS + TimescaleDB + FastAPI + React + Discord**).

---

## Resumen Ejecutivo de Factibilidad

| Requerimiento del Docente | ¿Es Posible? | Esfuerzo | Impacto en Presentación | Enfoque Recomendado |
| :--- | :--- | :--- | :--- | :--- |
| **1. Más sensores (HTTP, Firewall, Servicios, SSL, DNS)** | **Sí (100%)** | Bajo | Muy Alto | Añadir 4 sensores reales: Certificados TLS/SSL, Estado de Firewall, DNS y Servicios OS/Windows. |
| **2. Monitorear laptops Windows de compañeros** | **Sí (100%)** | Bajo | Muy Alto | Instalar `Zabbix Agent 2` para Windows en Modo Activo (`10051/tcp`) + template oficial Windows. |
| **3. Monitorear páginas reales de UNIFRANZ (Aula Virtual / UX+)** | **Sí, con límites éticos** | Bajo–Medio | Altísimo | Solo chequeos pasivos de baja frecuencia (HTTP/TLS/DNS cada 60–120s), sin evasión anti-bot ni estrés. |
| **4. Reportes PDF empresariales (conteo de caídas del mes, MTTR)** | **Sí (100%)** | Medio | Crítico / Diferenciador | Mejorar nuestro generador PDF en FastAPI consultando `event.get` + `sla.getsli` en Zabbix. |

---

## 1. Implementación de Nuevos Sensores (HTTP, Firewall, Servicios, SSL y DNS)

> [!NOTE]
> En herramientas como PRTG se les llama *"sensores"*; en **Zabbix** corresponden a **Ítems (Items)** recolectados por distintos motores (*Zabbix Agent 2*, *Simple Checks*, *HTTP Agent*, *SNMP*).

### Situación Actual
Actualmente la plataforma ya recolecta métricas Linux (`zabbix-core-node`, `srv-moodle-lpz`), puertos TCP (`22`, `80`, `5432`, `8080`, `6379`), HTTP Web Scenarios (`demo-moodle`, `gateway-api`, `status-portal`, `demo-wifi-topology`) y SNMPv2c (`demo-wifi-snmp`).

### Nuevos Sensores Propuestos (4 sensores de alto valor empresarial)
1. **Sensor de Certificados SSL/TLS (`web.certificate.get` en Zabbix Agent 2):**
   * **Qué mide:** Días restantes hasta el vencimiento del certificado HTTPS, validez de cadena de confianza, algoritmo de firma y entidad emisora.
   * **Por qué impresiona:** Evita un fallo real muy común en universidades (que expire el certificado HTTPS del Aula Virtual y los navegadores bloqueen el acceso). Dispara advertencia si faltan `< 30` días y alerta alta si faltan `< 7` días.
2. **Sensor de Firewall y Seguridad de Red del Host:**
   * **En Windows (laptops del equipo):** Monitoreo nativo del servicio **Windows Defender Firewall (`MpsSvc`)** y estado de los perfiles (Dominio/Privado/Público). Si alguien apaga el firewall de Windows, Zabbix alerta en Discord.
   * **En Linux (VMs Alpine/Ubuntu):** Verificación del estado de `nftables`/`iptables` o `ufw`, conteo de reglas activas y conexiones TCP establecidas (`net.tcp.socket.count`), demostrando monitoreo de postura de seguridad.
3. **Sensor de Resolución DNS (`net.dns` / `net.dns.record`):**
   * **Qué mide:** Si los servidores DNS resuelven correctamente los dominios institucionales y en cuántos milisegundos. Si falla el DNS aunque el servidor web esté vivo, ningún estudiante puede entrar.
4. **Sensor HTTP Avanzado / Sintético (Cabeceras, Redirecciones y Latencia desglosada):**
   * Medición de código HTTP (`200`/`302`), tiempo de respuesta en `ms` y verificación de contenido esperado sin afectar al servidor destino.

---

## 2. Monitoreo de Laptops Windows de los Compañeros

### Evaluación Técnica
Es **totalmente viable** y se integra con nuestra regla actual de puertos sin complicaciones de red:
* **Cómo funciona:** Se instala **Zabbix Agent 2 para Windows** (disponible como instalador `.msi` oficial o paquete `.zip` portátil) en cada laptop Windows del equipo.
* **Modo Activo (`ServerActive=<IP_ZABBIX>:10051`):** Igual que en Alpine Linux, la laptop Windows inicia la conexión saliente hacia tu Zabbix Server en puerto `10051`, por lo que funciona en el Hotspot del celular sin abrir puertos entrantes en las laptops de tus compañeros.
* **Qué se monitorea automáticamente (Template `Windows by Zabbix agent active`):**
  * CPU, Memoria RAM, espacio libre en disco (`C:`), uso de red Wi-Fi/Ethernet.
  * **Servicios críticos de Windows (`service.info`):** `MpsSvc` (Firewall de Windows), `WinDefend` (Antivirus), `Dnscache` (Cliente DNS), `W32Time` (Sincronización horaria), o incluso servicios de prueba como `Spooler` (Cola de impresión) para detenerlo en vivo frente al docente y ver la alerta llegar a Discord en segundos.
* **Auto-Registro Windows:** Se añade una regla de Auto-Registro con `HostMetadata=UNIFRANZ-WIN` para que las laptops Windows se registren solas en un grupo `UNIFRANZ/Equipos-Windows` sin cargar el template de Linux.

---

## 3. Monitoreo de Páginas Reales de UNIFRANZ (Aula Virtual / UX+)

### Evaluación Técnica, Ética y Operativa

> [!WARNING]
> Monitorear sitios web reales de la universidad exige **reglas estrictas de buen comportamiento operativo**: nunca se deben ejecutar pruebas de carga, escaneos agresivos, intentos de login automatizado ni evasión de protecciones anti-bot contra infraestructura productiva sin autorización formal de TI.

#### Qué SÍ es posible y seguro hacer
1. **Chequeo pasivo de disponibilidad y latencia (baja frecuencia):**
   * Realizar **1 petición HTTP/HTTPS ligera (`GET` o `HEAD`) cada 60–120 segundos** hacia las URLs públicas oficiales (ej. portal institucional, login público de Aula Virtual / Moodle o plataforma UX+).
   * El impacto sobre el servidor de la universidad es equivalente a que un estudiante abra la página de inicio una vez cada 2 minutos (despreciable).
   * Permite mostrar al docente **datos reales**: tiempo de respuesta actual en `ms`, código de respuesta HTTP (`200 OK`) y estado real del sitio en vivo.
2. **Chequeo de Certificado SSL/TLS y DNS:**
   * Validar los días reales de vigencia del certificado HTTPS y la resolución DNS del dominio universitario.

#### Riesgos técnicos a considerar
* **Protecciones WAF / Cloudflare / Anti-bot:** Si alguna plataforma universitaria utiliza Cloudflare o un WAF que bloquea clientes HTTP automatizados (`403 Forbidden` o challenge JavaScript/CAPTCHA), **no se debe intentar evadir ni resolver el challenge**. En ese escenario, Zabbix monitorea únicamente **DNS + puerto TCP `443` + Certificado TLS** (que no activan bloqueos HTTP) y se documenta el hallazgo como parte de la postura de seguridad de la universidad.
* **Pruebas de caída en la defensa:** Como obviamente no podemos apagar el Aula Virtual real de UNIFRANZ frente al docente, el **entorno híbrido** es la mejor estrategia:
  * **Plataformas reales UNIFRANZ:** Monitoreo pasivo en vivo (latencia real, SSL real, disponibilidad actual).
  * **VMs Alpine/Windows + `demo-moodle`:** Simulaciones destructivas en vivo (detener Nginx, PostgreSQL, Firewall o SNMP para disparar alertas reales a Discord).

---

## 4. Reportes PDF Empresariales (Conteo de Caídas del Mes y MTTR)

### Comparativa: Zabbix Nativo vs. Motor Propio en FastAPI
* **Zabbix 7.0 LTS nativo (`zabbix-web-service`):** Permite programar envíos PDF de dashboards visuales, pero requiere levantar otro contenedor pesado con Chromium headless y **no** genera por sí solo un informe gerencial tabular con conteo histórico de caídas por servicio, MTTR y análisis por sede/área.
* **Nuestra ventaja arquitectónica (FastAPI Gateway):** Ya contamos con ReportLab en `unifranz-gateway-api`, conectado directamente a Zabbix API y TimescaleDB. Podemos llevar ese reporte a **nivel gerencial empresarial** consultando `event.get` + `problem.get` + `sla.getsli`.

### Contenido del Nuevo Reporte PDF Ejecutivo Mensual
Al descargar `GET /api/v1/reports/sla?format=pdf` (también accesible desde un botón en el Portal Público y con rango seleccionable `days=30`), el PDF incluirá:
1. **Resumen Ejecutivo (KPIs del Periodo):**
   * Disponibilidad global promedio (`%`).
   * **Número total de caídas/incidentes registrados en el mes**.
   * **MTTR (*Mean Time To Recovery*):** Tiempo promedio que tardó el equipo en restaurar un servicio tras una falla.
   * **Tiempo total de indisponibilidad acumulada**.
2. **Tabla de Cumplimiento SLA y Frecuencia de Caídas por Servicio:**
   * Columnas: Servicio | Disponibilidad Real (SLI) | Objetivo (SLO) | **N.º de Caídas en el Mes** | Downtime Total | MTTR | Estado (`CUMPLE` / `BAJO OBJETIVO`).
3. **Desglose por Sede y Área Responsable:**
   * Cuántos incidentes ocurrieron en La Paz, Cochabamba, Santa Cruz o Central, y cuántos correspondieron a `Plataformas` vs. `Redes/Wi-Fi` vs. `Infraestructura`.
4. **Bitácora Detallada de Incidentes del Periodo (Top 15–20):**
   * Fecha/hora de inicio, fecha/hora de recuperación, servicio/host afectado, severidad, duración exacta de la caída y estado actual.

---

## Arquitectura Integrada con las Mejoras Propuestas

```mermaid
flowchart LR
    subgraph Fuentes["Fuentes Monitoreadas"]
        RealWeb["Webs Reales UNIFRANZ - Chequeo Pasivo HTTP/TLS/DNS"]
        WinLaptops["Laptops Windows Equipo - Agent 2 Activo y Firewall"]
        AlpineVMs["VMs Alpine Equipo - Nginx, PostgreSQL, SSH, SNMP"]
        DemoLab["Demo Lab Docker - Caidas Controladas y Wi-Fi Pisos"]
    end

    subgraph Core["Zabbix 7.0 LTS + TimescaleDB"]
        ZServer["Zabbix Server 7.0"]
        TSDB[("TimescaleDB Historico")]
        ZServer <--> TSDB
    end

    subgraph Salida["Valor Empresarial UNIFRANZ"]
        FastAPI["FastAPI Gateway"]
        PDF["Reporte PDF Mensual - Caidas, MTTR y SLA"]
        Discord["Discord por Areas"]
        Portal["Portal Publico :8088"]

        ZServer --> FastAPI
        FastAPI --> PDF
        FastAPI --> Discord
        FastAPI --> Portal
    end

    RealWeb --> ZServer
    WinLaptops --> ZServer
    AlpineVMs --> ZServer
    DemoLab --> ZServer
```

---

## Plan de Implementación Propuesto (Si Apruebas Continuar)

1. **Bloque A — Nuevos Sensores + Auto-Registro Windows:**
   * Crear `zabbix/scripts/provision_sensors_and_windows.py` con sensores de **Certificado SSL/TLS (`web.certificate.get`)**, **DNS (`net.dns`)**, **Estado de Firewall** (Windows `MpsSvc` y Linux) y regla de Auto-Registro `UNIFRANZ-WIN` (`Windows by Zabbix agent active`).
   * Crear script `docs/vm-setup/install-agent-windows.ps1` para instalar/configurar `Zabbix Agent 2` en cualquier laptop Windows del equipo en 1 minuto.
2. **Bloque B — Monitoreo Pasivo de URLs Reales de UNIFRANZ:**
   * Configurar hosts externos de solo lectura en un grupo `UNIFRANZ/Servicios-Reales` (intervalo conservador de `120s`) validando primero qué URLs responden limpio sin bloqueos WAF/anti-bot.
3. **Bloque C — Reporte PDF Ejecutivo Mensual (Conteo de Caídas + MTTR):**
   * Actualizar `services/gateway-api/app/clients/zabbix.py` y `sla_reports.py` para consultar `event.get` (últimos 30 días), calcular número de caídas por servicio, MTTR y tabla de bitácora detallada en el PDF (con tests en `pytest`).
