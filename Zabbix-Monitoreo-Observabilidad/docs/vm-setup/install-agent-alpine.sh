#!/bin/sh
set -eu

# ==============================================================================
# Instalador de Zabbix Agent 2 (7.0 LTS) para VMs Alpine Linux (UNIFRANZ)
# Uso (como root):
#   sh install-agent-alpine.sh <IP_SERVIDOR_ZABBIX> <HOSTNAME_VM> [SEDE]
# Ejemplo:
#   sh install-agent-alpine.sh 192.168.0.167 srv-moodle-lpz lpz
# ==============================================================================

if [ "$#" -lt 2 ]; then
  echo "Uso: sh $0 <IP_SERVIDOR_ZABBIX> <HOSTNAME_VM> [SEDE]"
  exit 1
fi

ZABBIX_SERVER_IP="$1"
VM_HOSTNAME="$2"
SEDE="${3:-lpz}"

if [ "$(id -u)" -ne 0 ]; then
  echo "ERROR: Ejecuta este script como root (su - o doas)."
  exit 1
fi

echo "[1/4] Habilitando repositorio community de Alpine..."
if grep -q '^#.*\/community$' /etc/apk/repositories; then
  sed -i 's|^#\(.*\/community\)$|\1|' /etc/apk/repositories
fi
apk update

echo "[2/4] Instalando zabbix-agent2 y OpenRC..."
apk add --no-cache zabbix-agent2 zabbix-agent2-openrc

echo "[3/4] Configurando Zabbix Agent 2 en Modo Activo..."
CONF_FILE="/etc/zabbix/zabbix_agent2.conf"
[ -f "${CONF_FILE}.bak" ] || cp "$CONF_FILE" "${CONF_FILE}.bak"

# Eliminar directivas previas y escribir configuracion explicita sin depender de comentarios
sed -i '/^Server=/d; /^ServerActive=/d; /^Hostname=/d; /^HostMetadata=/d' "$CONF_FILE"
cat <<EOF >> "$CONF_FILE"

# --- Configuracion UNIFRANZ Observabilidad ---
Server=${ZABBIX_SERVER_IP}
ServerActive=${ZABBIX_SERVER_IP}:10051
Hostname=${VM_HOSTNAME}
HostMetadata=UNIFRANZ-VM sede:${SEDE}
EOF

echo "[4/4] Habilitando y arrancando zabbix-agent2..."
rc-update add zabbix-agent2 default
rc-service zabbix-agent2 restart
rc-service zabbix-agent2 status

echo "Listo. La VM '${VM_HOSTNAME}' reportara a ${ZABBIX_SERVER_IP}:10051 (sede:${SEDE})."
