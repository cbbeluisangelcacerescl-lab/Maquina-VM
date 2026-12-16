# Guía de Configuración de VMs para el Equipo (3 Integrantes · Alpine Linux)

Esta guía está pensada para que **los 3 integrantes** levanten rápidamente una máquina virtual ultraligera con **Alpine Linux** (en **VirtualBox** o **VMware Workstation**) y la conecten al servidor central Zabbix 7.0 LTS para las pruebas de mañana.

---

## 1. Requisitos por VM (Ultraligera)
* **Hypervisor:** VirtualBox o VMware Workstation.
* **ISO recomendada:** **Alpine Linux Virtual** (x86_64, ~60 MB de descarga).
* **Recursos:** 1 vCPU, **512 MB RAM** (1 GB si instalarán PostgreSQL), **4–8 GB de disco**.
* Durante `setup-alpine`:
  * Elige teclado (`es` o `latam`), hostname (ver roles abajo), red `dhcp`, SSH `openssh` (acepta permitir login root con contraseña solo en laboratorio, o crea un usuario con `doas`), disco `sys` en `sda`.

---

## 2. Preparar la Laptop Principal (Quien corre Docker + Zabbix)

Antes de conectar las VMs de tus compañeros, en la laptop Windows que corre el stack Docker:
1. Abre **Firewall de Windows Defender → Configuración avanzada → Reglas de entrada → Nueva regla → Puerto → TCP `10051` → Permitir conexión** (en perfiles Privado y Público).
2. Verifica que Docker esté arriba (`docker ps --filter "name=unifranz-"`): el puerto `10051` ya está publicado hacia el exterior.

---

## 3. Red entre Laptops y VMs (VirtualBox y VMware)

### Opción A: Reunión presencial (Hotspot de celular o router compartido — La más rápida)
1. Conecten las **3 laptops** al mismo hotspot Wi-Fi o router.
2. En el hypervisor de **cada VM**, configuren la tarjeta de red en **Modo Puente (Bridged)**:
   * **VirtualBox:** *Configuración → Red → Adaptador 1 → Conectado a: Adaptador puente (Bridged Adapter)* → selecciona tu tarjeta Wi-Fi activa.
   * **VMware Workstation:** *VM Settings → Network Adapter → Bridged (Connected directly to the physical network)*.
3. Reinicien la red en la VM (`rc-service networking restart`) y verifiquen que la VM recibió una IP del mismo rango que la laptop Zabbix (`ip a`).
4. En la laptop principal, ejecuta `ipconfig` y anota su IP Wi-Fi (ej. `192.168.43.10`). Esa es `<IP_LAPTOP_ZABBIX>`.
   *(Nota: si una VM corre en la **misma laptop** que Zabbix y usas NAT en VirtualBox en vez de Bridged, usa `10.0.2.2` o la IP de tu Wi-Fi).*

### Opción B: Desde casa por Internet (VPN Mesh Tailscale)
Si el Wi-Fi universitario bloquea tráfico entre laptops (*Client Isolation*) o trabajan remoto:
1. Instala **Tailscale** en la laptop Windows con Zabbix.
2. Dentro de cada VM Alpine (habilitando antes el repo `community` en `/etc/apk/repositories`):
   ```sh
   apk add --no-cache tailscale tailscale-openrc
   rc-update add tailscale default
   rc-service tailscale start
   tailscale up
   ```
3. Usen la IP Tailscale (`100.x.y.z`) de la laptop principal como `<IP_LAPTOP_ZABBIX>`.

---

## 4. Reparto de Roles y Comandos (3 Compañeros)

En cada VM Alpine (como `root`), descarga o copia [install-agent-alpine.sh](install-agent-alpine.sh) (si usas Ubuntu, usa [install-agent-ubuntu.sh](install-agent-ubuntu.sh)).

### Integrante 1 (Tu laptop — Servidor Web / Moodle La Paz)
Instala Nginx para monitorear puertos `TCP 80` y `TCP 22` (SSH):
```sh
apk add --no-cache nginx openrc
echo 'server { listen 80 default_server; location / { return 200 "Moodle UNIFRANZ OK\n"; } }' > /etc/nginx/http.d/default.conf
rc-update add nginx default
rc-service nginx start
sh install-agent-alpine.sh <IP_LAPTOP_ZABBIX> srv-moodle-lpz lpz
```

### Integrante 2 (Base de Datos / Portal Cochabamba)
Instala PostgreSQL para monitorear el puerto `TCP 5432` y `TCP 22` (SSH):
```sh
apk add --no-cache postgresql17 postgresql17-openrc
/etc/init.d/postgresql setup
rc-update add postgresql default
rc-service postgresql start
sh install-agent-alpine.sh <IP_LAPTOP_ZABBIX> srv-db-cbb cbb
```

### Integrante 3 (Red / Access Point Wi-Fi Piso 1 Santa Cruz)
Instala `net-snmp` (`snmpd`) para monitorear interfaz de red / Wi-Fi por `UDP 161` y `TCP 22`:
```sh
apk add --no-cache net-snmp net-snmp-openrc
echo "agentAddress udp:161" > /etc/snmp/snmpd.conf
echo "rocommunity public default" >> /etc/snmp/snmpd.conf
echo "sysName ap-piso1-aula101-scz" >> /etc/snmp/snmpd.conf
rc-update add snmpd default
rc-service snmpd start
sh install-agent-alpine.sh <IP_LAPTOP_ZABBIX> ap-piso1-scz scz
```

---

## 5. Verificación y Pruebas en Vivo

1. **Comprobar que el agente conecta con Zabbix:**
   ```sh
   rc-service zabbix-agent2 status
   tail -n 20 /var/log/zabbix/zabbix_agent2.log
   ```
   En ~60 segundos la VM aparecerá automáticamente en Zabbix (`http://localhost:8081` → *Data collection → Hosts → UNIFRANZ/Sedes-VMs*) gracias a la regla de **Auto-Registro**.

2. **Agregar chequeos TCP / SNMP en Zabbix para cada VM:**
   * En Zabbix UI, sobre cada VM auto-registrada puedes agregar ítems *Simple check*:
     * `net.tcp.service[ssh]` (TCP `22`)
     * `net.tcp.service[http]` (TCP `80` en `srv-moodle-lpz`)
     * `net.tcp.service[tcp,,5432]` (TCP `5432` en `srv-db-cbb`)
     * O usar **SNMPv2c (`public`)** contra `ap-piso1-aula101-scz`.

3. **Simular caídas en vivo en las VMs Alpine:**
   ```sh
   # Caída del servidor web (Integrante 1)
   rc-service nginx stop
   rc-service nginx start

   # Caída de base de datos (Integrante 2)
   rc-service postgresql stop
   rc-service postgresql start

   # Caída del Access Point Wi-Fi (Integrante 3)
   rc-service snmpd stop
   rc-service snmpd start
   ```
