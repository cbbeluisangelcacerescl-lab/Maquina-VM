#!/usr/bin/env bash
set -euo pipefail

# ==============================================================================
# Instalador de Zabbix Agent 2 (7.0 LTS) para VMs Ubuntu del equipo UNIFRANZ
# Uso:
#   sudo bash install-agent-ubuntu.sh <IP_SERVIDOR_ZABBIX> <HOSTNAME_VM> [SEDE]
# Ejemplo:
#   sudo bash install-agent-ubuntu.sh 100.64.0.10 srv-moodle-lpz lpz
# ==============================================================================

if [[ $# -lt 2 ]]; then
  echo "Uso: sudo bash $0 <IP_SERVIDOR_ZABBIX> <HOSTNAME_VM> [SEDE]"
  exit 1
fi

ZABBIX_SERVER_IP="$1"
VM_HOSTNAME="$2"
SEDE="${3:-lpz}"

if [[ $EUID -ne 0 ]]; then
  echo "ERROR: Ejecuta este script con sudo."
  exit 1
fi

echo "[1/4] Detectando version de Ubuntu..."
source /etc/os-release
UBUNTU_VER="${VERSION_ID:-24.04}"
REPO_PKG="zabbix-release_latest_7.0+ubuntu${UBUNTU_VER}_all.deb"
REPO_URL="https://repo.zabbix.com/zabbix/7.0/ubuntu/pool/main/z/zabbix-release/${REPO_PKG}"

echo "[2/4] Instalando repositorio oficial Zabbix 7.0 LTS..."
wget -q "$REPO_URL" -O /tmp/zabbix-release.deb
dpkg -i /tmp/zabbix-release.deb
rm -f /tmp/zabbix-release.deb
apt-get update -y
apt-get install -y zabbix-agent2

echo "[3/4] Configurando Zabbix Agent 2 en Modo Activo..."
CONF_FILE="/etc/zabbix/zabbix_agent2.conf"
cp -n "$CONF_FILE" "${CONF_FILE}.bak" || true

sed -i '/^Server=/d; /^ServerActive=/d; /^Hostname=/d; /^HostMetadata=/d' "$CONF_FILE"
cat <<EOF >> "$CONF_FILE"

# --- Configuracion UNIFRANZ Observabilidad ---
Server=${ZABBIX_SERVER_IP}
ServerActive=${ZABBIX_SERVER_IP}:10051
Hostname=${VM_HOSTNAME}
HostMetadata=UNIFRANZ-VM sede:${SEDE}
EOF

echo "[4/4] Habilitando y reiniciando zabbix-agent2..."
systemctl enable zabbix-agent2
systemctl restart zabbix-agent2
systemctl --no-pager status zabbix-agent2 | head -n 12

echo "Listo. La VM '${VM_HOSTNAME}' reportara a ${ZABBIX_SERVER_IP}:10051."
