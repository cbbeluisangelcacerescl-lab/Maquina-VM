# Guía para Monitorear Laptops Windows de tus Compañeros (Bloque A)

Esta guía está hecha específicamente para las **laptops Windows de tus 2 compañeros** (tu laptop sigue siendo solo el servidor Zabbix + VM Alpine).

---

## 1. Preparar el Archivo (Sin depender de Internet lento en el aula)
1. En **TU laptop** (cuando tengan Internet en casa), opcionalmente sirve la carpeta `docs\vm-setup` con Python:
   ```powershell
   python -m http.server 9000 --directory docs/vm-setup
   ```
   *(O pásales por WhatsApp/Discord el archivo [install-agent-windows.ps1](install-agent-windows.ps1)).*
2. Si el Wi-Fi/Hotspot en la universidad es lento para descargar el `.msi` (~25 MB), pueden descargarlo antes en casa desde:
   `https://cdn.zabbix.com/zabbix/binaries/stable/7.0/latest/zabbix_agent2-7.0-latest-windows-amd64-openssl.msi`
   y guardarlo en la misma carpeta que `install-agent-windows.ps1` con el nombre `zabbix_agent2-7.0-windows-amd64.msi` (el script lo detecta automáticamente).

---

## 2. Pasos en la Laptop Windows de cada Compañero
1. Conecten la laptop al **mismo Hotspot/Wi-Fi** que tu laptop servidor Zabbix.
2. Abran **PowerShell como Administrador** en la carpeta donde guardaron el script.
3. Si Windows bloquea la ejecución de scripts locales, habilítenlo solo para esa ventana:
   ```powershell
   Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
   ```
4. Ejecuten el instalador usando **la IP Wi-Fi actual de tu laptop servidor** (`ipconfig` en tu laptop):
   * **Compañero 1 (Windows):**
     ```powershell
     .\install-agent-windows.ps1 -ZabbixServerIP "<TU_IP_HOTSPOT>" -Hostname "laptop-win-1" -Sede "cbb"
     ```
   * **Compañero 2 (Windows):**
     ```powershell
     .\install-agent-windows.ps1 -ZabbixServerIP "<TU_IP_HOTSPOT>" -Hostname "laptop-win-2" -Sede "scz"
     ```
5. Al final, el script mostrará **`TcpTestSucceeded : True`** (`[OK] Conexion TCP 10051 exitosa!`).

---

## 3. Qué Monitorea Automáticamente en esas Laptops
En ~30–60 segundos aparecerán solas en **Zabbix (`http://localhost:8081` → Data collection → Hosts → `UNIFRANZ/Equipos-Windows`)** con:
* **Recursos de hardware:** CPU, RAM, espacio en disco `C:`, interfaces de red Wi-Fi/Ethernet.
* **Sensores de seguridad y servicios (`UNIFRANZ - Seguridad y Servicios Windows`):**
  * **Firewall de Windows (`MpsSvc`)**
  * **Antivirus Microsoft Defender (`WinDefend`)**
  * **Cola de Impresión (`Spooler`)** (para pruebas seguras en vivo)
  * **Conexiones TCP activas (`net.tcp.socket.count`)**

---

## 4. Pruebas en Vivo ante el Docente (Repartidas por Laptop)

### En `laptop-win-1` (Compañero 1 — Servicios y Estrés de CPU)
1. **Simular caída de servicio Windows (`Spooler`):**
   ```powershell
   Stop-Service Spooler
   # Esperar ~20s (alerta en Discord), luego restaurar:
   Start-Service Spooler
   ```
2. **Simular pico real de CPU (ver gráfica subiendo en Zabbix *Latest data* / *Graphs*):**
   ```powershell
   1..4 | ForEach-Object { Start-Job -ScriptBlock { while ($true) { $x = [math]::Sqrt(123456.789) } } }
   ```
   *(Para detener la carga de CPU inmediatamente después de mostrar la gráfica):*
   ```powershell
   Get-Job | Stop-Job; Get-Job | Remove-Job
   ```

### En `laptop-win-2` (Compañero 2 — Desconexión de Equipo, Red TCP y Seguridad)
1. **Simular caída total / pérdida de comunicación del equipo:**
   ```powershell
   Stop-Service "Zabbix Agent 2"
   # En ~1-2 min Zabbix alerta "Active checks are not available". Restaurar:
   Start-Service "Zabbix Agent 2"
   ```
2. **Mostrar monitoreo en tiempo real en Zabbix (`Monitoring → Latest data → laptop-win-2`):**
   * `Estado Servicio Firewall de Windows (MpsSvc)` (`0` = Activo)
   * `Estado Antivirus Microsoft Defender (WinDefend)` (`0` = Activo)
   * `Conexiones TCP establecidas (Windows)` y uso real de **Disco `C:` / RAM**.

---

## 5. Cómo Desinstalarlo Después de la Presentación (Limpieza para tus Compañeros)
Para que tus compañeros no se queden con el agente corriendo después del semestre, ejecutan en PowerShell como Administrador:
```powershell
Get-Package "*Zabbix Agent 2*" | Uninstall-Package -Force
```
*(O desde **Configuración de Windows → Aplicaciones → Zabbix Agent 2 → Desinstalar**).*
