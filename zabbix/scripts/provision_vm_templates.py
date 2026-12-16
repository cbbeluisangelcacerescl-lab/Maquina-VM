"""Crea Templates UNIFRANZ para las VMs del equipo (TCP 22/80/5432 y snmpd en modo activo)
y configura Auto-Registro inteligente por rol/nombre de host.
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
    find_template_id,
)


def ensure_template_group(client: ZabbixClient, name: str) -> str:
    existing = client.call("templategroup.get", {"filter": {"name": [name]}})
    if existing:
        return existing[0]["groupid"]
    res = client.call("templategroup.create", {"name": name})
    print(f"[+] TemplateGroup creado: {name}")
    return res["groupids"][0]


def ensure_template(
    client: ZabbixClient,
    host: str,
    name: str,
    group_id: str,
    tags: list[dict[str, str]] | None = None,
) -> str:
    existing = client.call("template.get", {"filter": {"host": [host]}})
    if existing:
        tid = existing[0]["templateid"]
        if tags:
            client.call("template.update", {"templateid": tid, "tags": tags})
        return tid
    params: dict[str, Any] = {
        "host": host,
        "name": name,
        "groups": [{"groupid": group_id}],
    }
    if tags:
        params["tags"] = tags
    res = client.call("template.create", params)
    print(f"[+] Template creado: {name}")
    return res["templateids"][0]


def ensure_template_item(
    client: ZabbixClient,
    templateid: str,
    key: str,
    name: str,
    value_type: int = 3,
    delay: str = "15s",
) -> str:
    existing = client.call(
        "item.get", {"hostids": [templateid], "filter": {"key_": [key]}}
    )
    if existing:
        return existing[0]["itemid"]
    res = client.call(
        "item.create",
        {
            "hostid": templateid,
            "name": name,
            "key_": key,
            "type": 7,  # Zabbix agent (active)
            "value_type": value_type,
            "delay": delay,
        },
    )
    print(f"    [+] Item template creado: {key}")
    return res["itemids"][0]


def ensure_template_trigger(
    client: ZabbixClient,
    description: str,
    expression: str,
    priority: int,
    tags: list[dict[str, str]],
) -> str:
    existing = client.call("trigger.get", {"filter": {"description": [description]}})
    if existing:
        return existing[0]["triggerid"]
    res = client.call(
        "trigger.create",
        {
            "description": description,
            "expression": expression,
            "priority": priority,
            "tags": tags,
        },
    )
    print(f"    [+] Trigger template creado: {description}")
    return res["triggerids"][0]


def ensure_role_autoreg_action(
    client: ZabbixClient,
    name: str,
    metadata_keyword: str,
    group_id: str,
    template_ids: list[str],
) -> None:
    existing = client.call("action.get", {"filter": {"name": [name]}})
    if existing:
        client.call("action.delete", [existing[0]["actionid"]])

    operations: list[dict[str, Any]] = [
        {"operationtype": 2},
        {"operationtype": 4, "opgroup": [{"groupid": group_id}]},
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
                "evaltype": 1,  # AND estricto entre condiciones del mismo tipo (HostMetadata)
                "conditions": [
                    {"conditiontype": 24, "operator": 2, "value": "UNIFRANZ-VM"},
                    {"conditiontype": 24, "operator": 2, "value": metadata_keyword},
                ],
            },
            "operations": operations,
        },
    )
    print(f"[+] Auto-Registro por rol configurado: {name} (keyword={metadata_keyword})")


def main() -> int:
    api_url = os.getenv("ZABBIX_API_URL", ZABBIX_API_URL)
    client = ZabbixClient(api_url)
    client.login(ZABBIX_USER, ZABBIX_PASSWORD)
    try:
        gid_vms = ensure_host_group(client, "UNIFRANZ/Sedes-VMs")
        gid_tpl = ensure_template_group(client, "Templates/UNIFRANZ")
        tid_linux = find_template_id(client, "Linux by Zabbix agent active")

        # 1. Template VM Web / Moodle (TCP 80 y TCP 22)
        tpl_web = ensure_template(
            client,
            "UNIFRANZ VM Web Moodle",
            "UNIFRANZ - VM Web Moodle (TCP 80 y 22)",
            gid_tpl,
            tags=[{"tag": "sede", "value": "lpz"}, {"tag": "area", "value": "plataformas"}],
        )
        ensure_template_item(client, tpl_web, "net.tcp.port[,80]", "Servicio Web HTTP (TCP 80)")
        ensure_template_item(client, tpl_web, "net.tcp.port[,22]", "Servicio SSH (TCP 22)")
        ensure_template_trigger(
            client,
            "VM Moodle Web caido (Puerto TCP 80 cerrado)",
            "last(/UNIFRANZ VM Web Moodle/net.tcp.port[,80])=0",
            priority=4,
            tags=[
                {"tag": "area", "value": "plataformas"},
                {"tag": "servicio", "value": "moodle"},
                {"tag": "sede", "value": "lpz"},
            ],
        )
        ensure_template_trigger(
            client,
            "Servicio SSH inaccesible en VM Web (TCP 22)",
            "last(/UNIFRANZ VM Web Moodle/net.tcp.port[,22])=0",
            priority=2,
            tags=[
                {"tag": "area", "value": "infraestructura"},
                {"tag": "sede", "value": "lpz"},
            ],
        )

        # 2. Template VM Base de Datos (TCP 5432 y TCP 22)
        tpl_db = ensure_template(
            client,
            "UNIFRANZ VM PostgreSQL DB",
            "UNIFRANZ - VM Base de Datos (TCP 5432 y 22)",
            gid_tpl,
            tags=[{"tag": "sede", "value": "cbb"}, {"tag": "area", "value": "plataformas"}],
        )
        ensure_template_item(client, tpl_db, "net.tcp.port[,5432]", "PostgreSQL (TCP 5432)")
        ensure_template_item(client, tpl_db, "net.tcp.port[,22]", "Servicio SSH (TCP 22)")
        ensure_template_trigger(
            client,
            "VM PostgreSQL caido (Puerto TCP 5432 cerrado)",
            "last(/UNIFRANZ VM PostgreSQL DB/net.tcp.port[,5432])=0",
            priority=4,
            tags=[
                {"tag": "area", "value": "plataformas"},
                {"tag": "servicio", "value": "portal-db"},
                {"tag": "sede", "value": "cbb"},
            ],
        )

        # 3. Template VM Red WiFi / SNMP (proceso snmpd y TCP 22)
        tpl_wifi = ensure_template(
            client,
            "UNIFRANZ VM WiFi SNMP",
            "UNIFRANZ - VM Red Wi-Fi SNMP (snmpd y TCP 22)",
            gid_tpl,
            tags=[{"tag": "sede", "value": "scz"}, {"tag": "area", "value": "redes"}],
        )
        ensure_template_item(client, tpl_wifi, "proc.num[snmpd]", "Daemon SNMP activo (snmpd)")
        ensure_template_item(client, tpl_wifi, "net.tcp.port[,22]", "Servicio SSH (TCP 22)")
        ensure_template_trigger(
            client,
            "VM Access Point Wi-Fi caido (snmpd detenido)",
            "last(/UNIFRANZ VM WiFi SNMP/proc.num[snmpd])=0",
            priority=4,
            tags=[
                {"tag": "area", "value": "redes"},
                {"tag": "servicio", "value": "wifi"},
                {"tag": "sede", "value": "scz"},
            ],
        )

        # Auto-Registro por metadata de sede/rol
        base_tids = [tid_linux] if tid_linux else []
        ensure_role_autoreg_action(
            client,
            "UNIFRANZ - Auto-Registro VM Web LPZ",
            "sede:lpz",
            gid_vms,
            [*base_tids, tpl_web],
        )
        ensure_role_autoreg_action(
            client,
            "UNIFRANZ - Auto-Registro VM DB CBB",
            "sede:cbb",
            gid_vms,
            [*base_tids, tpl_db],
        )
        ensure_role_autoreg_action(
            client,
            "UNIFRANZ - Auto-Registro VM WiFi SCZ",
            "sede:scz",
            gid_vms,
            [*base_tids, tpl_wifi],
        )

        print("Templates y Auto-Registro de VMs UNIFRANZ configurados con exito.")
        return 0
    finally:
        client.logout()


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except ZabbixAPIError as exc:
        print(f"ERROR Zabbix API: {exc}", file=sys.stderr)
        raise SystemExit(1)
