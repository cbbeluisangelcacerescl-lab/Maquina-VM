# Evidencias Colaborativas de Implementación y Pruebas — UNIFRANZ

Este directorio reúne las capturas técnicas documentadas por los integrantes del equipo durante el despliegue distribuido de máquinas virtuales Alpine Linux, estaciones Windows y pruebas de monitoreo en vivo con **Zabbix 7.0 LTS**.

También puedes consultar el documento consolidado en PDF: [`Evidencias_Colaborativas_UNIFRANZ.pdf`](./Evidencias_Colaborativas_UNIFRANZ.pdf).

## Resumen de Participación por Integrante

| Integrante | Rol Técnico / Sede | Nodos Validados | Carpeta |
| :--- | :--- | :--- | :--- |
| **Adam Fabricio Sánchez López** | Arquitectura Core Docker, Zabbix 7.0 LTS, TimescaleDB, FastAPI Gateway, Portal React y Scripts | `zabbix-core-node`, `unifranz-aula-virtual-real`, `unifranz-portal-ux-real`, Topología Wi-Fi | Documentado en [Manual Técnico](../docs/manual-tecnico.md) y [Validación](../docs/validacion.md) |
| **Luis Angel Caceres Claros** | Provisión de VM Base Alpine Linux, Red Bridge y Acceso SSH | VM Alpine base (`192.168.1.5`) | [`luis-angel/`](./luis-angel/) (5 capturas) |
| **Rudi Choque Bautista** | Sede Cochabamba (`cbb`): PostgreSQL 17 en Alpine + Estación Windows | `srv-db-cbb` (`192.168.43.35`), `laptop-win-1` | [`rudi/`](./rudi/) (7 capturas) |
| **Brandon González Salazar** | Sede Santa Cruz (`scz`): Nodo SNMP Wi-Fi + Estación Windows | `ap-piso1-scz` (`192.168.43.52`), `laptop-win-2` | [`brandon/`](./brandon/) (9 capturas) |

---
## Luis Angel Caceres Claros — Base / Laboratorio Central
**Responsabilidad:** Aprovisionamiento de VM Base Alpine Linux, Red Bridge y Acceso SSH

Configuracion inicial de maquina virtual Alpine Linux 3.25 en Oracle VirtualBox, asignacion de direccionamiento IP mediante DHCP en eth0, particionado e instalacion persistente en disco /dev/sda, correccion de sshd_config y validacion de acceso remoto por SSH.

### 1. Arranque inicial de Alpine Linux 3.25 y configuracion de usuario root
![Arranque inicial de Alpine Linux 3.25 y configuracion de usuario root](./luis-angel/01-arranque-alpine-y-root.jpeg)

Inicio del kernel 7.3.7-1-virt en Oracle VirtualBox (/dev/tty1), cambio de contrasena para root mediante passwd y primer diagnostico de setup-disk antes de habilitar repositorios.

### 2. Activacion de interfaz eth0, concesion DHCP y configuracion de SSH
![Activacion de interfaz eth0, concesion DHCP y configuracion de SSH](./luis-angel/02-red-dhcp-y-sshd.jpeg)

Activacion de interfaz de red con ip link set eth0 up, obtencion de IP 192.168.1.5/24 via udhcpc -i eth0, correccion de parametro PermitRootLogin yes en /etc/ssh/sshd_config y reinicio exitoso del servicio sshd ([ok]).

### 3. Configuracion de repositorios APK e instalacion persistente en disco
![Configuracion de repositorios APK e instalacion persistente en disco](./luis-angel/03-repositorios-e-instalacion-disco.jpeg)

Seleccion del espejo dl-cdn.alpinelinux.org mediante setup-apkrepos e instalacion completa del sistema operativo en /dev/sda (4.3 GB VBOX HARDDISK, particiones /dev/sda1 y /dev/sda3).

### 4. Verificacion de particiones y persistencia del sistema de archivos
![Verificacion de particiones y persistencia del sistema de archivos](./luis-angel/04-verificacion-particiones-lsblk.jpeg)

Inspeccion con lsblk confirmando particiones sda1 (300M), sda2 (934M) y sda3 (2861M), montaje manual en /mnt y validacion de estructura raiz Linux (bin, etc, usr, var, sbin).

### 5. Acceso administrativo remoto por SSH desde Windows
![Acceso administrativo remoto por SSH desde Windows](./luis-angel/05-conexion-remota-ssh.jpeg)

Conexion exitosa mediante ssh root@192.168.1.5 desde terminal Windows CMD para administracion remota desatendida del nodo Alpine Linux.

---
## Rudi Choque Bautista — Cochabamba (cbb)
**Responsabilidad:** Sede Cochabamba (cbb): Base de Datos PostgreSQL 17 y Agente Windows

Despliegue de la VM alpine1 (hostname Zabbix: srv-db-cbb) con motor PostgreSQL 17, resolucion de permisos OpenRC/initdb sobre enlaces simbolicos en /etc/postgresql17, y conexion de la estacion Windows laptop-win-1 con pruebas de parada/inicio del servicio Spooler.

### 1. Configuracion de VM alpine1 en VirtualBox (Sede Cochabamba)
![Configuracion de VM alpine1 en VirtualBox (Sede Cochabamba)](./rudi/01-virtualbox-alpine1.jpeg)

Maquina virtual alpine1 configurada con 1024 MB de RAM, disco SATA alpine1.vdi de 4.00 GB y adaptador de red en modo Puente (Bridge) para obtener IP propia dentro de la LAN.

### 2. Instalacion remota de Zabbix Agent 2 en modo activo (srv-db-cbb)
![Instalacion remota de Zabbix Agent 2 en modo activo (srv-db-cbb)](./rudi/02-ssh-e-instalacion-agente-zabbix.jpeg)

Conexion SSH a 192.168.43.35, descarga desde el servidor de artefactos (puerto 9000) y ejecucion de install-agent-alpine.sh 192.168.43.102 srv-db-cbb cbb con estado started.

### 3. Diagnostico inicial: ausencia de usuario postgres y script pg_versions
![Diagnostico inicial: ausencia de usuario postgres y script pg_versions](./rudi/03-postgres-error-usuario-inicial.jpeg)

Al ejecutar /etc/init.d/postgresql setup antes de instalar postgresql-common, el sistema reporto unknown user postgres y pg_versions: not found, evidenciando dependencia faltante.

### 4. Instalacion de paquetes PostgreSQL 17 y OpenRC en Alpine
![Instalacion de paquetes PostgreSQL 17 y OpenRC en Alpine](./rudi/04-instalacion-postgresql17-openrc.jpeg)

Ejecucion de apk add --no-cache postgresql17 postgresql17-openrc, instalando postgresql-common (creacion del usuario de sistema postgres) y postgresql17-client 17.12-r0.

### 5. Deteccion de error Permission denied en directorio data de PostgreSQL
![Deteccion de error Permission denied en directorio data de PostgreSQL](./rudi/05-postgres-error-permisos-initdb.jpeg)

Durante la inicializacion del cluster ICU (initdb), el proceso fallo por falta de permisos del usuario postgres sobre /var/lib/postgresql/17/data.

### 6. Resolucion de permisos en enlace simbolico /etc/postgresql17 y arranque exitoso
![Resolucion de permisos en enlace simbolico /etc/postgresql17 y arranque exitoso](./rudi/06-correccion-permisos-y-arranque-ok.jpeg)

Mediante ls -ld se identifico que postgresql.conf enlazaba a /etc/postgresql17. Tras aplicar chown -R postgres:postgres /etc/postgresql17 y chmod 750, el servicio arranco correctamente (Starting PostgreSQL 17 ... [ok]) y supero pruebas stop/start.

### 7. Registro de laptop-win-1 (Windows) y prueba de caida con Spooler
![Registro de laptop-win-1 (Windows) y prueba de caida con Spooler](./rudi/07-agente-windows-laptop-win-1.jpeg)

Habilitacion de Bypass en PowerShell, ejecucion de install-agent-windows.ps1 hacia 192.168.43.102:10051 ([OK] Conexion TCP 10051 exitosa!), servicio Running/Automatic y simulacion de incidente controlado mediante Stop-Service / Start-Service Spooler.

---
## Brandon Gonzalez Salazar — Santa Cruz (scz)
**Responsabilidad:** Sede Santa Cruz (scz): Nodo Wi-Fi SNMP (ap-piso1-scz) y Agente Windows

Despliegue de VM alpine-vm2 (hostname Zabbix: ap-piso1-scz) simulando Access Point de campus con demonio net-snmp en UDP/161, analisis de soft lockup de CPU virtual y registro/depuracion de laptop-win-2 en Windows PowerShell.

### 1. Configuracion de VM alpine-vm2 en VirtualBox (Sede Santa Cruz)
![Configuracion de VM alpine-vm2 en VirtualBox (Sede Santa Cruz)](./brandon/01-virtualbox-alpine-vm2.jpg)

Maquina virtual alpine-vm2 con 512 MB de RAM, disco alpine-vm2.vdi de 4.00 GB y adaptador de red Puente conectado a tarjeta Wi-Fi Realtek 802.11ax.

### 2. Arranque de servicios OpenRC, IP eth0 y captura de soft lockup
![Arranque de servicios OpenRC, IP eth0 y captura de soft lockup](./brandon/02-arranque-red-y-soft-lockup.jpg)

Verificacion de servicios base (syslog, acpid, chronyd, crond, sshd), IP asignada 192.168.43.52/24 en eth0 y observacion de eventos del kernel watchdog: BUG: soft lockup.

### 3. Diagnostico de red y conexion SSH exitosa al nodo ap-piso1-scz
![Diagnostico de red y conexion SSH exitosa al nodo ap-piso1-scz](./brandon/03-prueba-ssh-192-168-43-52.jpg)

Timeout al intentar alcanzar segmento anterior 192.168.50.95 y conexion SSH exitosa hacia la nueva IP en hotspot compartida 192.168.43.52.

### 4. Despliegue de Zabbix Agent 2 (ap-piso1-scz) conectado a sede scz
![Despliegue de Zabbix Agent 2 (ap-piso1-scz) conectado a sede scz](./brandon/04-instalacion-agente-zabbix-scz.jpg)

Descarga y ejecucion de install-agent-alpine.sh 192.168.43.102 ap-piso1-scz scz, instalando zabbix-agent2 8.0.0-r0 en modo activo apuntando al puerto 10051.

### 5. Instalacion y configuracion de demonio SNMP (net-snmp) en UDP/161
![Instalacion y configuracion de demonio SNMP (net-snmp) en UDP/161](./brandon/05-configuracion-net-snmp-puerto161.jpg)

Resolucion de rc-service: snmpd does not exist mediante apk add net-snmp net-snmp-openrc, configuracion de /etc/snmp/snmpd.conf (sysName ap-piso1-aula101-scz) y arranque exitoso.

### 6. Validacion de ciclo stop/start del servicio SNMP para alertas de red
![Validacion de ciclo stop/start del servicio SNMP para alertas de red](./brandon/06-pruebas-servicio-snmpd.jpg)

Pruebas controladas rc-service snmpd stop y rc-service snmpd start [ok] para simular caidas y recuperaciones de infraestructura inalambrica.

### 7. Resolucion de incidentes de DNS y red durante instalacion en Windows
![Resolucion de incidentes de DNS y red durante instalacion en Windows](./brandon/07-windows-errores-red-dns.jpg)

Registro de errores iniciales por inaccesibilidad temporal del servidor 192.168.43.102:9000 y resolucion DNS de cdn.zabbix.com en la red compartida.

### 8. Instalacion del agente Windows para laptop-win-2 (Sede Santa Cruz)
![Instalacion del agente Windows para laptop-win-2 (Sede Santa Cruz)](./brandon/08-windows-instalacion-laptop-win-2.jpg)

Ejecucion en PowerShell Administrador de install-agent-windows.ps1 con parametros -Hostname laptop-win-2 -Sede scz y diagnostico de reinicio del servicio Windows.

### 9. Simulacion de fallas de servicios Windows en laptop-win-2
![Simulacion de fallas de servicios Windows en laptop-win-2](./brandon/09-windows-pruebas-spooler-y-servicio.jpg)

Comprobacion de respuesta ante Stop-Service Spooler, captura controlada de error con servicio inexistente Star y restauracion mediante Start-Service Spooler.
