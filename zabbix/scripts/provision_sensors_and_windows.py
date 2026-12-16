"""Bloque A: Nuevos sensores (SSL/TLS, DNS, Conexiones TCP, Firewall/Servicios Windows)
y regla de Auto-Registro para las laptops Windows de los companeros.
"""

from __future__ import annotations

import os
import sys
from typing import Any

from provision_phase1 import (
    ZABBIX_API_URL,
    ZABBIX_PASSWORD,
    ZABBIX_USER,
    ZabbixAPIError,
    ZabbixClient,
    ensure_host_group,
    ensure_item,
    ensure_trigger,
    find_template_id,
)
from provision_vm_templates import (
    ensure_template,
    ensure_template_group,
    ensure_template_item,
    ensure_template_trigger,
)


def link_ssl_dns_sensors_on_core(client: ZabbixClient) -> None:
    hosts = client.call(
        "host.get",
        {
            "filter": {"host": ["zabbix-core-node"]},
            "output": ["hostid", "host"],
            "selectParentTemplates": ["templateid", "name"],
            "selectMacros": ["hostmacroid", "macro", "value"],
        },
    )
    if not hosts:
        print("[!] No se encontro zabbix-core-node; omitiendo sensores SSL/DNS.")
        return

    core = hosts[0]
    core_id = core["hostid"]

    # 1. Vincular template oficial de Certificado SSL/TLS (Zabbix Agent 2 Active)
    tid_cert = find_template_id(client, "Website certificate by Zabbix agent 2 active")
    existing_tids = [t["templateid"] for t in core.get("parentTemplates", [])]
    updated_tids = list(dict.fromkeys([*existing_tids, *([tid_cert] if tid_cert else [])]))

    desired_macros = {
        "{$CERT.WEBSITE.HOSTNAME}": "unifranz.edu.bo",
        "{$CERT.WEBSITE.PORT}": "443",
        "{$CERT.EXPIRY.WARN}": "15",
    }
    macro_map = {m["macro"]: m["value"] for m in core.get("macros", [])}
    macro_map.update(desired_macros)
    macros_payload = [{"macro": k, "value": v} for k, v in macro_map.items()]

    client.call(
        "host.update",
        {
            "hostid": core_id,
            "templates": [{"templateid": tid} for tid in updated_tids],
            "macros": macros_payload,
        },
    )
    print("[+] Sensor Certificado SSL/TLS (unifranz.edu.bo:443) vinculado a zabbix-core-node.")

    # 2. Sensores DNS + latencia DNS + conexiones TCP establecidas
    ensure_item(
        client,
        core_id,
        "net.dns[,unifranz.edu.bo,A]",
        {
            "name": "Resolucion DNS Dominio UNIFRANZ (A)",
            "type": 7,  # Zabbix agent (active)
            "value_type": 3,
            "delay": "60s",
        },
    )
    ensure_item(
        client,
        core_id,
        "net.dns.perf[,unifranz.edu.bo,A]",
        {
            "name": "Tiempo de respuesta DNS UNIFRANZ",
            "type": 7,
            "value_type": 0,  # Float
            "units": "s",
            "delay": "60s",
        },
    )
    ensure_item(
        client,
        core_id,
        "net.tcp.socket.count[,,,,established]",
        {
            "name": "Conexiones TCP establecidas (Red/Seguridad)",
            "type": 7,
            "value_type": 3,
            "delay": "30s",
        },
    )
    ensure_trigger(
        client,
        "Fallo de resolucion DNS para unifranz.edu.bo",
        "last(/zabbix-core-node/net.dns[,unifranz.edu.bo,A])=0",
        priority=4,
        tags=[
            {"tag": "sede", "value": "central"},
            {"tag": "area", "value": "redes"},
            {"tag": "servicio", "value": "dns"},
        ],
    )


def ensure_windows_autoreg(
    client: ZabbixClient,
    win_group_id: str,
    template_ids: list[str],
) -> None:
    name = "UNIFRANZ - Auto-Registro Laptops Windows"
    existing = client.call("action.get", {"filter": {"name": [name]}})
    if existing:
        client.call("action.delete", [existing[0]["actionid"]])

    operations: list[dict[str, Any]] = [
        {"operationtype": 2},
        {"operationtype": 4, "opgroup": [{"groupid": win_group_id}]},
        {
            "operationtype": 6,
            "optemplate": [{"templateid": tid} for tid in template_ids],
        },
    ]
    client.call(
        "action.create",
        {
            "name": name,
            "eventsource": 2,
            "status": 0,
            "filter": {
                "evaltype": 1,
                "conditions": [
                    {"conditiontype": 24, "operator": 2, "value": "UNIFRANZ-WIN"}
                ],
            },
            "operations": operations,
        },
    )
    print(f"[+] Auto-Registro Windows creado: {name}")


def tune_windows_service_noise(client: ZabbixClient) -> None:
    """Excluye servicios ruidosos de Windows (GoogleUpdater, WslInstaller, EdgeUpdate) del template oficial."""
    res = client.call(
        "template.get",
        {"filter": {"name": ["Windows by Zabbix agent active"]}, "selectMacros": "extend"},
    )
    if not res:
        return
    tpl = res[0]
    extended_regex = (
        "^(?:RemoteRegistry|MMCSS|gupdate|GoogleUpdater.*|WslInstaller|SysmonLog|"
        "clr_optimization_v.+|sppsvc|gpsvc|Pml Driver HPZ12|Net Driver HPZ12|MapsBroker|"
        "IntelAudioService|Intel\\(R\\) TPM Provisioning Service|dbupdate|DoSvc|"
        "CDPUserSvc_.+|WpnUserService_.+|OneSyncSvc_.+|WbioSrvc|BITS|tiledatamodelsvc|"
        "GISvc|ShellHWDetection|TrustedInstaller|TabletInputService|CDPSvc|wuauserv|"
        "edgeupdate|edgeupdatem|MicrosoftEdgeElevationService.*|cbdhsvc_.+|ssh-agent)$"
    )
    macros = []
    found = False
    for m in tpl.get("macros", []):
        entry = {"macro": m["macro"], "value": m["value"], "description": m.get("description", "")}
        if m["macro"] == "{$SERVICE.NAME.NOT_MATCHES}":
            entry["value"] = extended_regex
            found = True
        macros.append(entry)
    if not found:
        macros.append({"macro": "{$SERVICE.NAME.NOT_MATCHES}", "value": extended_regex})

    client.call("template.update", {"templateid": tpl["templateid"], "macros": macros})
    print("[+] Macro {$SERVICE.NAME.NOT_MATCHES} actualizada en 'Windows by Zabbix agent active'.")

    win_hosts = client.call(
        "host.get",
        {"filter": {"host": ["laptop-win-1", "laptop-win-2"]}, "output": ["hostid"]},
    )
    if win_hosts:
        hids = [h["hostid"] for h in win_hosts]
        items = client.call(
            "item.get",
            {"hostids": hids, "output": ["itemid", "key_"], "search": {"key_": "service.info"}},
        )
        noisy_ids = [
            it["itemid"]
            for it in items
            if any(bad in it["key_"] for bad in ("GoogleUpdater", "WslInstaller", "edgeupdatem", "MicrosoftEdgeElevationService"))
        ]
        if noisy_ids:
            client.call("item.delete", noisy_ids)
            print(f"[+] Eliminados {len(noisy_ids)} items ruidosos ya descubiertos en laptops Windows.")


def sync_discord_action_groups(client: ZabbixClient) -> None:
    """Actualiza la Trigger Action de Discord para incluir los nuevos HostGroups UNIFRANZ/*."""
    action_name = "UNIFRANZ - Notificar Alertas a Discord Gateway"
    actions = client.call("action.get", {"filter": {"name": [action_name]}})
    if not actions:
        return
    groups = client.call(
        "hostgroup.get",
        {
            "output": ["groupid", "name"],
            "search": {"name": "UNIFRANZ/"},
            "startSearch": True,
        },
    )
    conditions = [
        {"conditiontype": 0, "operator": 0, "value": g["groupid"]} for g in groups
    ]
    client.call(
        "action.update",
        {
            "actionid": actions[0]["actionid"],
            "filter": {"evaltype": 2, "conditions": conditions},
        },
    )
    print(f"[+] Trigger Action Discord sincronizada con {len(groups)} grupos UNIFRANZ/*.")


def main() -> int:
    api_url = os.getenv("ZABBIX_API_URL", ZABBIX_API_URL)
    client = ZabbixClient(api_url)
    client.login(ZABBIX_USER, ZABBIX_PASSWORD)
    try:
        # 1. Sensores SSL/TLS, DNS y Conexiones TCP en nucleo
        link_ssl_dns_sensors_on_core(client)

        # 2. Template de Seguridad, Firewall y Servicios para Windows
        gid_win = ensure_host_group(client, "UNIFRANZ/Equipos-Windows")
        gid_tpl = ensure_template_group(client, "Templates/UNIFRANZ")

        tpl_win_sec = ensure_template(
            client,
            "UNIFRANZ VM Seguridad Windows",
            "UNIFRANZ - Seguridad y Servicios Windows (Firewall y Defender)",
            gid_tpl,
            tags=[
                {"tag": "area", "value": "infraestructura"},
                {"tag": "sede", "value": "central"},
            ],
        )
        ensure_template_item(
            client,
            tpl_win_sec,
            "service.info[MpsSvc,state]",
            "Estado Servicio Firewall de Windows (MpsSvc)",
            delay="20s",
        )
        ensure_template_item(
            client,
            tpl_win_sec,
            "service.info[WinDefend,state]",
            "Estado Antivirus Microsoft Defender (WinDefend)",
            delay="30s",
        )
        ensure_template_item(
            client,
            tpl_win_sec,
            "service.info[Spooler,state]",
            "Estado Servicio Windows Spooler (Prueba)",
            delay="15s",
        )
        ensure_template_item(
            client,
            tpl_win_sec,
            "net.tcp.socket.count[,,,,established]",
            "Conexiones TCP establecidas (Windows)",
            delay="30s",
        )

        ensure_template_trigger(
            client,
            "Firewall de Windows (MpsSvc) detenido en {HOST.NAME}",
            "last(/UNIFRANZ VM Seguridad Windows/service.info[MpsSvc,state])<>0",
            priority=4,
            tags=[
                {"tag": "area", "value": "infraestructura"},
                {"tag": "servicio", "value": "seguridad-windows"},
            ],
        )
        ensure_template_trigger(
            client,
            "Antivirus Windows Defender detenido en {HOST.NAME}",
            "last(/UNIFRANZ VM Seguridad Windows/service.info[WinDefend,state])<>0",
            priority=3,
            tags=[
                {"tag": "area", "value": "infraestructura"},
                {"tag": "servicio", "value": "seguridad-windows"},
            ],
        )
        ensure_template_trigger(
            client,
            "Servicio Windows Spooler detenido en {HOST.NAME}",
            "last(/UNIFRANZ VM Seguridad Windows/service.info[Spooler,state])<>0",
            priority=2,
            tags=[
                {"tag": "area", "value": "infraestructura"},
                {"tag": "servicio", "value": "seguridad-windows"},
            ],
        )

        # 3. Auto-Registro de Laptops Windows de companeros
        tid_win_base = find_template_id(client, "Windows by Zabbix agent active")
        tids = [t for t in (tid_win_base, tpl_win_sec) if t]
        ensure_windows_autoreg(client, gid_win, tids)
        tune_windows_service_noise(client)

        # 4. Asegurar que Discord reciba alertas de los nuevos grupos UNIFRANZ/*
        sync_discord_action_groups(client)

        print("Bloque A (Sensores SSL/DNS/Firewall + Windows) configurado con exito.")
        return 0
    finally:
        client.logout()


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except ZabbixAPIError as exc:
        print(f"ERROR Zabbix API: {exc}", file=sys.stderr)
        raise SystemExit(1)
