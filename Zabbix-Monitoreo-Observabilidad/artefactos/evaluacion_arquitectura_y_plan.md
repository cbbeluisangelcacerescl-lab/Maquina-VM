# Evaluación Técnica y Plan de Implementación: Plataforma de Monitoreo y Observabilidad UNIFRANZ

> [!IMPORTANT]
> Este documento evalúa desde una perspectiva de **Ingeniería de Software y Arquitectura de Producción** la propuesta inicial basada en Zabbix 7.0 LTS, identifica riesgos críticos para un entorno universitario real (**UNIFRANZ - Bolivia**) y establece un plan de implementación por fases listo para ejecutarse.

---

## 1. Evaluación Profesional de la Propuesta Inicial

La decisión de abandonar un desarrollo desde cero y adoptar **Zabbix 7.0 LTS sobre Docker + PostgreSQL** como núcleo es **técnicamente acertada**. Construir un motor de recolección distribuida, evaluación de expresiones en tiempo real, escalado de historial, gestión de SNMP/agentes y cálculo de SLA desde cero requeriría años de desarrollo y mantenimiento.

Sin embargo, pasar de un *"despliegue en Docker con scripts"* a una **plataforma universitaria apta para producción real** exige corregir seis brechas arquitectónicas importantes presentes en la idea inicial:

### 1.1. Monitoreo vs. Observabilidad Real (Scope realista)
* **Diagnóstico:** Zabbix es un sistema de monitoreo de infraestructura, red y disponibilidad de clase empresarial, pero no es un stack completo de observabilidad moderna (Métricas + Logs + Trazas distribuidas/APM). Llamarlo "observabilidad" sin medir la experiencia real del estudiante (ej. si Moodle carga lento o falla el login aunque el servidor responda `200 OK`) dejará un punto ciego frente al equipo de TI.
* **Recomendación Senior:** Aprovechar el motor de **Browser Monitoring (basado en Playwright/Selenium) nativo en Zabbix 7.0 LTS** para ejecutar pruebas sintéticas reales de extremo a extremo (ej. abrir el portal, verificar el flujo de autenticación de Moodle o Biblioteca y medir tiempos de carga). Esto entrega *observabilidad de experiencia de usuario* sin añadir la complejidad operativa de mantener otro stack pesado (como ELK o Jaeger) en un proyecto semestral.

### 1.2. Riesgo Crítico en el Portal Público de Estado (Seguridad y Cuello de Botella)
* **Diagnóstico:** Conectar el Portal Público directamente a la **API JSON-RPC de Zabbix** es un error grave en producción:
  1. **Seguridad:** Expone o arriesga tokens administrativos/lectura y la superficie de la API de monitoreo hacia Internet público.
  2. **Disponibilidad:** Cuando Moodle o el Portal Académico caen en época de exámenes o inscripciones, miles de estudiantes entran al Portal de Estado simultáneamente. Si cada visita dispara llamadas JSON-RPC hacia Zabbix y PostgreSQL, **el propio sistema de monitoreo colapsará por carga**.
  3. **Acoplamiento de datos:** Los *Triggers* internos de Zabbix usan lenguaje técnico (ej. `High CPU utilization on srv-moodle-02`), inadecuado para estudiantes y docentes.
* **Recomendación Senior:** Implementar un patrón **BFF (Backend-for-Frontend) con Caché** dentro del servicio FastAPI (+ Redis):
  * Un *worker* en segundo plano consulta la API de Zabbix cada **30–60 segundos** y traduce los resultados.
  * El Portal Público solo lee un JSON precalculado y cacheado en Redis/Nginx (soporta miles de peticiones por segundo con impacto cero en Zabbix).
  * Mapear el estado público usando el recurso nativo **IT Services (Servicios y SLA)** de Zabbix 7, separando el estado de negocio ("Moodle: Degradado") de los detalles técnicos internos.

### 1.3. Personalización Visual y Funcional sin Romper Actualizaciones
* **Diagnóstico:** Modificar directamente los archivos PHP, CSS o vistas internas de la imagen oficial de `zabbix-web-nginx-pgsql` hará que cualquier actualización de seguridad de Zabbix 7.0.x sobrescriba tus cambios o rompa la interfaz.
* **Recomendación Senior:** Utilizar exclusivamente el **Sistema Oficial de Módulos Frontend de Zabbix** (`manifest.json` + estructura MVC en `/usr/share/zabbix/modules/`) y **Temas CSS personalizados** montados por volumen en Docker. Así, el branding de UNIFRANZ (colores institucionales, logotipo, accesos rápidos y vistas personalizadas como un resumen por sede) sobrevive intacto a actualizaciones del contenedor base.

### 1.4. Realidad Multi-Sede y Segmentación de Red (Caso UNIFRANZ)
* **Diagnóstico:** En Bolivia, una universidad con presencia nacional como UNIFRANZ (sedes como La Paz, El Alto, Cochabamba, Santa Cruz, además de servicios en nube o datacenters propios) no tiene una única red plana. Si un enlace de Internet en una sede cae brevemente, un servidor central pierde visibilidad y genera decenas de falsas alarmas por cada equipo detrás de ese enlace.
* **Recomendación Senior:** Incorporar desde el diseño el soporte para **Zabbix Proxy (7.0 LTS con buffer híbrido memoria/disco)** y **Dependencias de Triggers**:
  * Cada sede o VLAN crítica puede operar con un Proxy ligero que almacena métricas localmente si se corta la red y las sincroniza al reconectarse.
  * Configurar dependencias de red (si cae el router/firewall de una sede, silenciar automáticamente las alertas de los Access Points Wi-Fi de esa sede y emitir una única alerta raíz).

### 1.5. Rendimiento de Base de Datos (PostgreSQL puro vs. TimescaleDB)
* **Diagnóstico:** En producción real (monitoreando servidores, switches, access points Wi-Fi, bases de datos y servicios web cada 30–60 segundos), las tablas `history` y `trends` de PostgreSQL crecen a decenas de millones de filas en pocos meses, degradando las consultas de gráficas y reportes SLA.
* **Recomendación Senior:** Desplegar PostgreSQL con la extensión **TimescaleDB** (soportada oficialmente por Zabbix 7.0 LTS). Habilita particionamiento automático (*hypertables*) y compresión de métricas históricas (reduciendo el espacio en disco hasta en ~70-90 % y manteniendo consultas rápidas para los reportes SLA).

### 1.6. Enrutamiento de Alertas y Fatiga Operativa
* **Diagnóstico:** Un webhook simple que reenvía todo a Discord o Telegram se vuelve inútil en producción si genera 200 mensajes en 5 minutos durante un incidente o una ventana de mantenimiento nocturno.
* **Recomendación Senior:** Diseñar un **Motor de Enrutamiento Basado en Etiquetas (Tags) y Reglas** en FastAPI:
  * En Zabbix, cada host/trigger lleva etiquetas estándar: `area:redes`, `area:plataformas`, `sede:lpz`, `servicio:moodle`, `criticidad:alta`.
  * El Webhook de Zabbix envía el evento en JSON a FastAPI.
  * FastAPI verifica ventanas de mantenimiento, deduplica/agrupa incidentes por sede o servicio, enruta al canal correspondiente (ej. canal Telegram de Redes para Wi-Fi, Discord de DevOps/Sistemas para Moodle) y persiste una bitácora propia para auditoría y reportes SLA ejecutivos en PDF/CSV.

---

## 2. Comparativa: Propuesta Inicial vs. Arquitectura Mejorada

| Dimensión | Propuesta Inicial | Arquitectura Mejorada (Producción UNIFRANZ) |
| :--- | :--- | :--- |
| **Base de Datos** | PostgreSQL estándar | **PostgreSQL 16 + TimescaleDB** (compresión e *hypertables*) |
| **Personalización UI** | Tema/módulo genérico | **Módulo oficial Zabbix 7 + Tema UNIFRANZ** desacoplado por volumen |
| **Portal Público** | Conectado directo a Zabbix JSON-RPC | **Portal estático/SPA + BFF en FastAPI + Caché Redis** (protege a Zabbix de picos) |
| **Lógica de Estado** | Lectura de triggers técnicos crudos | **Zabbix IT Services + SLA nativos** + mapeo amigable por servicio/sede |
| **Observabilidad Web** | Ping / HTTP básico | **Zabbix 7 Browser Monitoring** (flujos reales de login en Moodle/Portal) |
| **Topología de Red** | Servidor central único | **Zabbix Server + soporte Zabbix Proxy multi-sede** + dependencias raíz |
| **Alertas y Reportes** | Webhook básico a Discord/Telegram | **Enrutamiento por Tags (`area`, `sede`)**, deduplicación, historial y **reportes PDF/CSV** |
| **Seguridad y Red** | Puertos expuestos directo | **Reverse Proxy (Nginx/Traefik) con HTTPS/TLS**, secretos en `.env`, red interna aislada |

---

## 3. Arquitectura Objetivo (To-Be)

```mermaid
flowchart TB
    subgraph Sedes["Infraestructura y Sedes UNIFRANZ"]
        Agents["Servidores Moodle y Portal - Zabbix Agent 2"]
        Network["Switches y Wi-Fi - SNMPv3"]
        WebApps["Moodle, Biblioteca, Portal - Checks Sinteticos"]
        Proxy["Zabbix Proxy 7.0 - Opcional por Sede"]
        Agents --> Proxy
        Network --> Proxy
        WebApps --> Proxy
    end

    subgraph Core["Nucleo de Monitoreo en Docker"]
        ZServer["Zabbix Server 7.0 LTS"]
        TSDB[("PostgreSQL 16 + TimescaleDB")]
        ZWeb["Zabbix Web UI + Modulo UNIFRANZ"]
        Redis[("Redis Cache")]

        Proxy --> ZServer
        ZServer <--> TSDB
        ZWeb <--> TSDB
        ZWeb <--> ZServer
    end

    subgraph Extensions["Capa de Extensiones UNIFRANZ"]
        FastAPI["Gateway API y Webhook - Python FastAPI"]
        SLAEngine["Motor de Reportes SLA - PDF y CSV"]
        Portal["Portal Publico de Estado UNIFRANZ"]

        ZServer -- "Webhook Media Type (JSON + Tags)" --> FastAPI
        FastAPI -- "Consulta programada cada 30s" --> ZWeb
        FastAPI <--> Redis
        FastAPI --> SLAEngine
        Portal -- "GET /api/v1/public/status" --> FastAPI
    end

    subgraph Channels["Canales y Usuarios"]
        Nginx["Reverse Proxy TLS - Nginx o Traefik"]
        TI["Equipo TI UNIFRANZ - Canales Discord por Area"]
        Students["Estudiantes y Docentes"]

        FastAPI --> TI
        Students --> Nginx
        Nginx --> Portal
        Nginx --> ZWeb
    end
```

### Estructura Recomendada del Repositorio

Una estructura limpia de monorepo facilita tanto la evaluación académica como la entrega formal al departamento de TI:

```text
unifranz-observability/
├── docker-compose.yml                 # Orquestación principal (perfiles dev, demo y prod)
├── docker-compose.proxy.yml           # Despliegue ligero de Zabbix Proxy para sedes
├── .env.example                       # Plantilla documentada de variables y secretos
├── demo-lab/                          # Laboratorio simulado para defensa ante docente
│   ├── mock-moodle/                   # Simulador de LMS con fallos/latencia inyectables
│   ├── mock-wifi-snmp/                # Agente SNMP simulando Access Point / Switch de sede
│   └── chaos-demo.ps1                 # Script de inyección de fallos en vivo para la demo
├── infrastructure/
│   ├── nginx/                         # Reverse proxy, TLS, rate limiting para portal público
│   ├── postgres/                      # Scripts init TimescaleDB y políticas de retención
│   └── scripts/                       # Scripts de backup automatizado y restore
├── zabbix/
│   ├── modules/
│   │   └── unifranz-dashboard/        # Módulo oficial PHP/MVC para Zabbix 7 (manifest.json)
│   ├── themes/
│   │   └── unifranz-theme/            # CSS institucional y assets de branding UNIFRANZ
│   ├── templates/                     # Templates YAML exportados (Moodle, Wi-Fi, Sedes)
│   └── media-types/                   # Definición YAML del Webhook hacia FastAPI
├── services/
│   ├── gateway-api/                   # Microservicio Python 3.12 + FastAPI
│   │   ├── app/
│   │   │   ├── api/                   # Endpoints: /webhooks/zabbix, /public/status, /reports/sla
│   │   │   ├── clients/               # Cliente asíncrono JSON-RPC de Zabbix (con reintentos)
│   │   │   ├── services/              # Router de alertas, caché Redis, generador PDF/CSV
│   │   │   └── core/                  # Config, seguridad (HMAC/Bearer), logging estructurado
│   │   ├── tests/                     # Tests unitarios e integración (pytest)
│   │   └── Dockerfile
│   └── status-portal/                 # Frontend público ligero (React + Vite + Tailwind CSS)
│       ├── src/                       # Vista de estado por sede y servicio, historial de incidentes
│       └── Dockerfile
└── docs/
    ├── architecture.md                # Decisiones de arquitectura (ADR)
    ├── runbooks/                      # Manuales de operación ante incidentes y backups
    └── academic/                      # Documentación técnica de entrega para el docente
```

---

## 4. Plan de Implementación por Fases

El plan está diseñado para entregar valor incremental: primero un sistema sólido funcionando con datos reales, luego las capas de personalización y valor agregado, y finalmente el endurecimiento para producción.

### Fase 0: Fundamentos, Repositorio y Base de Datos (Semana 1)
* **Objetivo:** Levantar el entorno reproducible con buenas prácticas de ingeniería desde el día uno.
* **Entregables:**
  1. Estructura del repositorio Git con `.env.example`, `.gitignore` y políticas de ramas.
  2. `docker-compose.yml` con redes aisladas (`frontend-net`, `backend-net`), límites de memoria/CPU por contenedor y *healthchecks*.
  3. Despliegue de **PostgreSQL 16 + TimescaleDB** validando la creación de *hypertables* para Zabbix.
  4. Reverse Proxy (**Nginx** o **Traefik**) gestionando rutas separadas: `/zabbix` (privado/VPN o red interna) y `/` (Portal Público de Estado).

### Fase 1: Núcleo Zabbix 7.0 LTS y Monitoreo Real Universitario (Semanas 2–3)
* **Objetivo:** Lograr visibilidad real de los servicios académicos y probar tolerancia a fallos.
* **Entregables:**
  1. Despliegue de **Zabbix Server 7.0 LTS**, **Zabbix Web**, **Zabbix Agent 2** y un **Zabbix Proxy** simulando una sede remota.
  2. Creación de **Host Groups** y **Taxonomía de Tags** estándar para UNIFRANZ:
     * Sedes (`sede:lpz`, `sede:cbb`, `sede:scz`, `sede:ea`, `sede:cloud`).
     * Áreas (`area:redes`, `area:plataformas`, `area:infraestructura`).
  3. Configuración de monitoreo específico:
     * **Moodle y Portal Académico:** Monitoreo sintético con *Browser Monitoring* de Zabbix 7 (tiempos de respuesta, disponibilidad de login, vencimiento de certificados SSL).
     * **Red y Wi-Fi:** Templates SNMPv2c/v3 y dependencias de triggers para evitar tormentas de alertas si cae un enlace principal.
  4. Configuración del árbol de **IT Services y SLAs nativos** en Zabbix (definiendo objetivos, por ejemplo `99.5%` mensual para servicios académicos críticos).

### Fase 2: Personalización Oficial de Zabbix (Semana 4)
* **Objetivo:** Adaptar la interfaz de Zabbix a la identidad visual de UNIFRANZ sin tocar código core.
* **Entregables:**
  1. **Tema visual UNIFRANZ:** Paleta institucional, logotipo oficial en cabecera/login y hojas de estilo compiladas de forma limpia.
  2. **Módulo Frontend Oficial (`unifranz-dashboard`):** Registrado mediante `manifest.json` en Zabbix 7, añadiendo una vista ejecutiva/operativa adaptada a la universidad (estado consolidado por sede y acceso rápido a servicios críticos) sin perder compatibilidad con futuras actualizaciones de Zabbix.

### Fase 3: Microservicio Gateway en Python / FastAPI (Semanas 5–6)
* **Objetivo:** Construir el cerebro de integraciones, enrutamiento inteligente, caché y reportería.
* **Entregables:**
  1. **Cliente JSON-RPC de Zabbix** (asíncrono con `httpx`) + **Worker de caché en Redis** que actualiza el estado resumido de los *IT Services* cada 30s.
  2. **Endpoint Receptor de Webhooks (`POST /api/v1/webhooks/zabbix`):**
     * Validación mediante secreto compartido (header token).
     * Enrutamiento dinámico según los Tags del incidente:
       * `area:redes` → Canal Discord `#alertas-redes-wifi` (Infraestructura y Redes).
       * `area:plataformas` → Canal Discord `#alertas-plataformas` (Moodle / Portal Académico).
       * `criticidad:desastre` → Canal `#incidentes-criticos` con mención prioritaria (`@here`).
     * Mensajes en formato **Discord Embed** enriquecido (color por severidad, sede afectada, servicio impactado, duración y enlace directo al incidente).
  3. **Módulo de Reportes SLA (`GET /api/v1/reports/sla`):**
     * Consulta los resultados reales de SLA calculados por Zabbix.
     * Genera reportes descargables en **PDF** (ejecutivo, con logo UNIFRANZ, tabla de disponibilidad mensual y cumplimiento de objetivo) y **CSV/Excel** para auditoría del área de TI.
  4. Pruebas automatizadas con `pytest` (mocks de respuestas JSON-RPC de Zabbix y payloads de webhook).

### Fase 4: Portal Público de Estado "UNIFRANZ Status" (Semanas 7–8)
* **Objetivo:** Dar transparencia a estudiantes, docentes y administrativos sin exponer la infraestructura interna.
* **Entregables:**
  1. Aplicación web responsiva y liviana (React/Vite + Tailwind CSS) consumiendo únicamente la API pública cacheada de FastAPI.
  2. Funcionalidades clave:
     * Estado global y desglosado por servicio (**Moodle**, **Portal Estudiantil**, **Biblioteca Virtual**, **Red Wi-Fi Campus** por sede).
     * Indicadores claros: *Operativo*, *Degradado*, *Interrupción Mayor*, *En Mantenimiento*.
     * Barra histórica de disponibilidad de los últimos 30/90 días e historial de incidentes o mantenimientos programados.
  3. Prueba de carga básica (ej. con `k6` o `locust`) demostrando que el Portal soporta cientos/miles de usuarios concurrentes sin afectar a Zabbix ni a PostgreSQL.

### Fase 5: Hardening de Producción, Backups y Entrega (Semanas 9–10)
* **Objetivo:** Dejar la plataforma lista para ser adoptada por el área de TI de UNIFRANZ y defendida ante el docente.
* **Entregables:**
  1. **Estrategia de Backups y Recuperación:** Script automatizado para respaldar la configuración y base de datos PostgreSQL (excluyendo datos crudos prescindibles si se requiere ligereza, o backup completo incremental) + prueba documentada de restauración.
  2. **Auto-monitoreo:** Zabbix monitoreando la salud de sus propios contenedores, uso de disco de TimescaleDB, estado de Redis y `healthcheck` de FastAPI.
  3. **Seguridad:** Revisión de credenciales, principio de mínimo privilegio para el usuario API de Zabbix (solo lectura de *Services* para el portal), HTTPS obligatorio y cabeceras de seguridad en Nginx.
  4. **Documentación Profesional:** Manual de despliegue, Runbook de operación ante incidentes y matriz de arquitectura para evaluación final.

---

## 5. Criterios de Éxito para Aprobar Producción (y Destacar en la Evaluación)

Para que el proyecto sea elegible para producción real en UNIFRANZ, debe demostrar objetivamente:
1. **Cero modificaciones al código fuente base de Zabbix:** Todo vive en módulos externos, volúmenes montados y microservicios vía API/Webhook.
2. **Resistencia a picos de tráfico en el Portal Público:** Respuesta `< 50 ms` desde caché Redis sin disparar consultas directas a Zabbix por cada usuario.
3. **Pruebas sintéticas reales:** Detección no solo de que "el servidor responde ping", sino de que el usuario realmente puede acceder a la plataforma académica.
4. **Automatización reproducible:** Levantar todo el ecosistema completo en un servidor limpio mediante `docker compose up -d` y configuración documentada en menos de 10 minutos.

---

## 6. Entorno de Pruebas para la Presentación (Demo Lab + Discord)

Para impresionar al docente durante la defensa **sin necesitar acceso a los servidores reales de UNIFRANZ** ni sobrecargar tu laptop con múltiples máquinas virtuales pesadas, la mejor práctica de ingeniería es montar un **Laboratorio Híbrido Reproducible (Docker Lab + 1 VM opcional)**.

### 6.1. Topología Multi-Laptop con VMs del Equipo + Demo Lab
Para distribuir la carga entre las laptops del equipo y demostrar un entorno real multi-nodo ante el docente:
* **Opción recomendada para trabajo en equipo (1 VM por compañero + VPN Mesh):**
  * Cada integrante crea **1 VM ligera (Ubuntu Server 24.04, 1–2 GB RAM)** representando un servidor o sede de UNIFRANZ (ej. `srv-moodle-lpz`, `srv-db-cbb`, `gw-wifi-scz`).
  * Se conectan mediante **Tailscale** o **ZeroTier** (para evitar bloqueos de Wi-Fi universitario / *Client Isolation* y NAT de VirtualBox) o por **Modo Puente (Bridged)** en un router/hotspot dedicado durante la presentación.
  * Las VMs ejecutan **Zabbix Agent 2 en Modo Activo** (`ServerActive` hacia el puerto `10051` del servidor Zabbix), permitiendo además administración remota por **SSH (`TCP 22`)** entre integrantes.
* **Complemento en Docker (`demo-lab/`):** Para no depender solo de VMs si falta memoria o red, el perfil `demo` de `docker-compose.yml` levanta servicios simulados listos para inyectar fallos en vivo.

### 6.2. Matriz de Servicios Monitoreados en las VMs y Contenedores
1. **Capa de Red y Puertos TCP/UDP (*Simple Checks*):** `ICMP Ping`, `TCP 22` (SSH), `TCP 80/443` (HTTP/HTTPS + vencimiento TLS), `TCP 5432/3306` (PostgreSQL/MySQL), `UDP/TCP 53` (DNS).
2. **Servicios de Sistema Operativo (`zabbix-agent2`):** Estado en tiempo real de unidades `systemd` (`nginx`, `postgresql`, `docker`, `sshd`), CPU, RAM, disco e I/O.
3. **Capa Aplicativa / Web:** HTTP Agent (`200 OK`, latencia, contenido HTML) y *Browser Monitoring* de Zabbix 7.
4. **Infraestructura de Red / Wi-Fi:** Agente `snmpd` (SNMPv2c/v3) exponiendo interfaces y tráfico simulado de switches/APs.

### 6.3. Componentes del Laboratorio Simulado (`demo-lab/`)
1. **`demo-moodle` (Simulador LMS Académico):**
   * Servicio HTTP/Web con página de login simulada y un endpoint `/admin/chaos` (solo en modo demo) que permite activar **latencia artificial (ej. 4 segundos)** o **error HTTP 503**.
   * Demuestra cómo Zabbix 7 detecta degradación real de experiencia de usuario antes de que el servicio muera por completo.
2. **`demo-portal` + `demo-portal-db` (Portal Estudiantil + PostgreSQL):**
   * App web + base de datos monitoreadas con **Zabbix Agent 2**, midiendo CPU, RAM, conexiones activas y disponibilidad de puerto.
3. **`demo-wifi-snmp` (Simulador de Switch / Access Point de Sede):**
   * Contenedor Linux con daemon `snmpd` exponiendo OIDs estándar (SNMPv2c/v3) para simular equipos de red/Wi-Fi sin necesitar hardware físico Cisco/Ubiquiti en el aula.
4. **`zabbix-proxy-sede` (Simulador de Sede Remota, ej. Cochabamba/El Alto):**
   * Permite desconectar temporalmente la red del proxy en vivo, acumular métricas localmente y reconectarlo para demostrar **tolerancia a cortes de enlace**.

### 6.4. Estructura Recomendada del Servidor Discord de Pruebas
Crea un servidor en Discord llamado **UNIFRANZ TI - Monitoreo** con 4 canales y un Webhook independiente por canal (configurados en `.env` de FastAPI):
* `#alertas-plataformas`: Incidentes de Moodle, Portal Estudiantil y Biblioteca (`area:plataformas`).
* `#alertas-redes-wifi`: Caídas de enlaces, latencia o Access Points SNMP (`area:redes`).
* `#incidentes-criticos`: Escalamiento automático para severidades *High* / *Disaster*.
* `#reportes-sla`: Envío automático (o bajo demanda) del resumen semanal/mensual de disponibilidad SLA.

### 6.5. Guion de Demostración en Vivo (5 minutos)
Con un script (`demo-chaos.ps1`), la presentación frente al docente sigue una narrativa clara:
1. **Estado Saludable:** Mostrar Zabbix con branding UNIFRANZ + Portal Público todo en verde (`100% Operativo`).
2. **Inyección de Fallo en Moodle:** Ejecutar comando para devolver `503` en `demo-moodle` → en segundos, Zabbix dispara el trigger → FastAPI recibe el webhook → aparece un **Embed rojo en `#alertas-plataformas` de Discord** → el Portal Público cambia Moodle a *Interrupción* sin consultar directo a Zabbix.
3. **Inyección de Fallo de Red/Wi-Fi:** Pausar `demo-wifi-snmp` → la alerta llega únicamente a `#alertas-redes-wifi` (demostrando enrutamiento inteligente por área).
4. **Recuperación y Reporte SLA:** Restaurar servicios → Discord recibe **Embed verde `[RESUELTO]`** con la duración exacta → descargar el **PDF de reporte SLA** generado por FastAPI.
