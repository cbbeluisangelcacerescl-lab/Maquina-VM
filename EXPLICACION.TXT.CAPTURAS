# Monitoreo con Zabbix: VM Alpine con PostgreSQL y laptop Windows

Sede: **cbb** | Servidor Zabbix: `192.168.43.102`

## 1. Configuración de la VM en VirtualBox
![VirtualBox](01-virtualbox.jpeg)

VM `alpine1` con 1024 MB de RAM y disco de 4 GB. La red está en **adaptador puente**, por lo que la VM obtiene una IP de la misma red que el equipo anfitrión (`192.168.43.35`).

## 2. Conexión SSH e instalación del agente Zabbix en Alpine
![Zabbix Alpine](02-zabbix-alpine.jpeg)

Me conecté por SSH como root, descargué el script `install-agent-alpine.sh` desde el servidor y lo ejecuté con: `sh install-agent-alpine.sh 192.168.43.102 srv-db-cbb cbb`. El script habilita el repositorio community, instala `zabbix-agent2` y OpenRC, lo configura en modo activo y lo inicia. La VM reporta a `192.168.43.102:10051`.

## 3. Primer intento de PostgreSQL: error de usuario
![Error usuario](03-postgres-error-usuario.jpeg)

Al ejecutar `/etc/init.d/postgresql setup` aparecieron los errores `pg_versions: not found` y `unknown user postgres`. Aún no estaba instalado `postgresql-common`, que es el paquete que crea el usuario `postgres`. El servicio no pudo iniciar.

## 4. Instalación de PostgreSQL 17
![Instalación](04-postgres-instalacion.jpeg)

Ejecuté `apk add --no-cache postgresql17 postgresql17-openrc`. Se instalaron `postgresql-common` (crea el usuario `postgres`), el cliente 17.12, `libpq` y otras dependencias.

## 5. Error de permisos al crear el clúster
![Permission denied](05-postgres-permission-denied.jpeg)

Con PostgreSQL 17 instalado, `setup` mostró la configuración de `initdb` (locale ICU, checksums activados) pero falló con `could not access directory "/var/lib/postgresql/17/data": Permission denied`.

## 6. Corrección de permisos y arranque exitoso
![Permisos OK](06-postgres-permisos-ok.jpeg)

Comandos aplicados:
- `chmod 755 /var /var/lib`
- `chown -R postgres:postgres` sobre `/var/lib/postgresql`, `/etc/postgresql`, `/var/log/postgresql` y `/run/postgresql`
- `chmod 700` al directorio `data` y `chmod 600` a los `.conf`

El arranque siguió fallando. Con `ls -ld` descubrí que `postgresql.conf` es un enlace simbólico a `/etc/postgresql17/`, carpeta que aún no pertenecía a `postgres`. Lo corregí con `chown -R postgres:postgres /etc/postgresql17` y `chmod 750 /etc/postgresql17`. Resultado: `Starting PostgreSQL 17 ... [ ok ]`. También probé `stop` y `start` y ambos funcionaron.

## 7. Agente Zabbix en la laptop Windows
![Zabbix Windows](07-zabbix-windows.jpeg)

En PowerShell como administrador, el primer intento falló al reiniciar el servicio. Cambié la política con `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`, volví a descargar el script y lo ejecuté con `-ZabbixServerIP 192.168.43.102 -Hostname laptop-win-1 -Sede cbb`. Resultado: `[OK] Conexion TCP 10051 exitosa!` y el servicio **Zabbix Agent 2** quedó en *Running* con inicio *Automatic*.

## Estado final

| Equipo | Hostname Zabbix | Estado |
|---|---|---|
| VM Alpine (192.168.43.35) | `srv-db-cbb` | Agente activo y PostgreSQL 17 corriendo |
| Laptop Windows | `laptop-win-1` | Agente activo y conexión al 10051 verificada |
