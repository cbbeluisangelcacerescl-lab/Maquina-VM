# Manual de Usuario — Plataforma de Monitoreo y Observabilidad UNIFRANZ

**Versión:** `1.0.0` | **Institución:** Universidad Privada Franz Tamayo (UNIFRANZ)

Este manual describe la operación cotidiana de la plataforma desde dos perfiles de usuario: **Comunidad Académica** (Portal Público de Disponibilidad) y **Operadores TI / Soporte Técnico** (Consola Zabbix UNIFRANZ, Alertas en Discord y Centro de Reportes).

---

## 1. Portal Público de Disponibilidad Académica (`http://localhost:8088`)

El Portal Público permite a estudiantes, docentes y autoridades verificar el estado operativo de los sistemas universitarios sin necesidad de iniciar sesión ni acceder a la consola interna de monitoreo.

### 1.1. Interpretación de la Pantalla Principal
1. **Banner de Estado Global:**
   - **Verde (*Todos los servicios académicos operan con normalidad*):** Los servicios monitoreados responden dentro de los parámetros esperados.
   - **Amarillo / Naranja (*Degradación parcial*):** Uno o más servicios presentan latencia elevada o caídas menores.
   - **Rojo (*Interrupción crítica*):** Caída activa detectada en servicios críticos.
   - En la esquina derecha se muestra la insignia **Caché Redis BFF** y la hora de la última sincronización (actualización automática cada **30 segundos**, o manual mediante el botón **Actualizar Estado**).
2. **Tarjetas de Servicios Monitoreados:**
   Cada servicio (por ejemplo *Aula Virtual UNIFRANZ (Real)*, *Portal Estudiantil UX+ (Real)*, *Moodle UNIFRANZ*, *Portal Academico DB*, *Red Wi-Fi Campus*, *Enlace Internet Sede (ISP)*, *Wi-Fi Piso 1* y *Wi-Fi Piso 2*) muestra:
   - **Estado actual:** `Operativo` o `Incidente`.
   - **Uptime y Downtime acumulados:** Tiempo total en línea y tiempo fuera de servicio dentro de la ventana seleccionada.
   - **Barra visual de disponibilidad (SLI):** Porcentaje real de cumplimiento frente al **Objetivo SLA institucional del 99.5%**.
   - **Cumplimiento (`Cumple SLA` / `Bajo objetivo`):** Indicador directo según el *Error Budget* restante.

### 1.2. Filtros y Descarga de Reportes Ejecutivos
En la barra de controles superior del portal puedes ajustar:
* **Tipo de Reporte:**
  1. `SLA Ejecutivo y Error Budget`: Resumen gerencial de cumplimiento respecto al 99.5%, presupuesto de error consumido y métricas por servicio.
  2. `Historial de Incidentes`: Detalle cronológico de caídas, duración de cada evento y recuperación.
  3. `Salud y Capacidad Operativa`: Estado de infraestructura base (CPU, memoria, hosts activos, agentes Linux/Windows).
* **Ventana de Tiempo:** Últimas 24 horas (`24h`), Últimos 7 días (`7d`) o Últimos 30 días (`30d` Mensual).
* **Filtrar por Sede:** `Todas las Sedes`, `La Paz (lpz)`, `Cochabamba (cbb)` o `Santa Cruz (scz)`.
* **Exportación:** Haz clic en **Descargar PDF** para obtener un documento institucional formateado con logotipo UNIFRANZ, o en **Exportar CSV** para análisis en Excel/hojas de cálculo.

---

## 2. Consola Operativa Zabbix UNIFRANZ (`http://localhost:8081`)

Dirigida al personal técnico y administradores de sistemas operativos y redes.

### 2.1. Acceso e Identidad Visual
1. Abre `http://localhost:8081` en tu navegador.
2. En la pantalla de inicio de sesión personalizada de UNIFRANZ, ingresa tus credenciales (`Admin` y tu contraseña asignada).
3. En el menú lateral izquierdo (tema institucional negro y naranja UNIFRANZ), haz clic en **UNIFRANZ TI → Centro de Observabilidad**.

### 2.2. Navegación en el Centro de Observabilidad UNIFRANZ
El módulo oficial de UNIFRANZ organiza la información operativa en vistas rápidas:
* **Resumen Ejecutivo por Sede:** Agrupa todos los nodos (`Central`, `La Paz`, `Cochabamba`, `Santa Cruz`, `Producción Web`, `Core`) indicando el estado de los agentes (`Available`), severidad máxima activa y enlace directo al host.
* **Mapa y Topología Wi-Fi:** Muestra la jerarquía de conectividad por pisos y aulas (`fw-borde-lpz` → `sw-piso1-lpz` / `sw-piso2-lpz` → `ap-p1-aula101`..`103`, `ap-p2-aula201`..`203`) para distinguir rápidamente si una falla afecta a un aula puntual, a todo un piso o al enlace ISP principal.
* **Plataformas Web Reales:** Muestra el monitoreo sintético HTTPS directo hacia `https://aula-virtual.unifranz.edu.bo/login/index.php` y `https://portalestudiantil.unifranz.edu.bo/` con código HTTP y tiempo de respuesta.

### 2.3. Gestión de Problemas y Métricas de Sistema Operativo
* **Problemas Activos (*Monitoring → Problems*):** Muestra alertas clasificadas en 6 niveles (*Disaster*, *High*, *Average*, *Warning*, *Information*, *Not classified*). Puedes hacer clic en **Update** sobre cualquier incidente para agregar un comentario operativo o marcar **Acknowledge** mientras el equipo técnico atiende la falla.
* **Gráficas de SO (*Monitoring → Hosts → Graphs / Latest data*):** Selecciona cualquier equipo Linux o Windows (`srv-moodle-lpz`, `srv-db-cbb`, `ap-piso1-scz`, `laptop-win-1`, `laptop-win-2`) para inspeccionar uso de CPU, memoria RAM libre, carga promedio (1m/5m/15m), tráfico de red y estado de demonios/servicios (`postgresql`, `snmpd`, `Spooler`, `Zabbix Agent 2`).

---

## 3. Notificaciones Automáticas en Discord

Cuando ocurre un cambio de estado en Zabbix, el Gateway FastAPI enruta automáticamente tarjetas enriquecidas (*embeds*) al canal correspondiente según etiquetas (`area:` y severidad):

| Canal Discord | Contenido Enrutado |
| :--- | :--- |
| `#alertas-plataformas` | Incidentes en servidores Linux/Windows, Moodle, bases de datos PostgreSQL y sitios web académicos (`area:plataformas`). |
| `#alertas-redes-wifi` | Caídas de Access Points, switches por piso, servicio SNMP (`UDP/161`) o enlace ISP (`area:redes`). |
| `#incidentes-criticos` | Copia prioritaria de cualquier incidente con severidad `High` (`4`) o `Disaster` (`5`), sin importar el área. |

**Código de colores de las notificaciones:**
* Rojo (`🚨 [INCIDENTE]`): Falla crítica (`High` / `Disaster`).
* Naranja (`⚠️ [ADVERTENCIA]` / `ℹ️ [AVISO]`): Alerta media/baja o reinicio informativo de servidor (`uptime < 10m`).
* Verde (`✅ [RESUELTO]`): Confirmación automática de recuperación con duración exacta de la caída y enlace directo al Centro de Observabilidad.

---

## 4. Simulación Controlada de Incidentes (Laboratorio de Pruebas)

Para demostraciones académicas o verificación de alertas, desde PowerShell en la carpeta raíz del proyecto se pueden ejecutar pruebas controladas:

```powershell
# Ver estado de contenedores de prueba
.\demo-lab\chaos-demo.ps1 -Action status

# Simular caída del servidor Moodle demo (dispara alerta en ~30s)
.\demo-lab\chaos-demo.ps1 -Action moodle-down

# Simular fallo en nodo Wi-Fi SNMP
.\demo-lab\chaos-demo.ps1 -Action wifi-down

# Restaurar todos los servicios y disparar mensaje [RESUELTO]
.\demo-lab\chaos-demo.ps1 -Action recover-all
```
