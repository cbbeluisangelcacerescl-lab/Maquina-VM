"""Script idempotente de aprovisionamiento Fase 1 para Zabbix 7.0 LTS.

Configura via JSON-RPC:
- Host Groups institucionales UNIFRANZ
- Zabbix Proxy activo (proxy-sede-cbb)
- Hosts del Demo Lab (demo-moodle, demo-portal-db, demo-wifi-snmp)
- Checks TCP, HTTP (Web Scenario), ICMP y SNMPv2c con tags por sede/area/servicio
- Accion de Auto-Registro para VMs del equipo (HostMetadata: UNIFRANZ-VM)
- Arbol de Servicios IT y SLA mensual (99.5%)
"""

from __future__ import annotations

import json
import os
import sys
import time
import urllib.error
import urllib.request
from typing import Any


ZABBIX_API_URL = os.getenv("ZABBIX_API_URL", "http://localhost:8081/api_jsonrpc.php")
ZABBIX_USER = os.getenv("ZABBIX_ADMIN_USER", "Admin")
ZABBIX_PASSWORD = os.getenv("ZABBIX_ADMIN_PASSWORD", "zabbix")


class ZabbixAPIError(RuntimeError):
    """Error retornado por la API JSON-RPC de Zabbix."""


class ZabbixClient:
    """Cliente minimalista JSON-RPC para Zabbix 7.0 (solo stdlib)."""

    def __init__(self, url: str) -> None:
        self.url = url
        self.token: str | None = None
        self._req_id = 0

    def call(self, method: str, params: Any) -> Any:
        self._req_id += 1
        payload = json.dumps(
            {
                "jsonrpc": "2.0",
                "method": method,
                "params": params,
                "id": self._req_id,
            }
        ).encode("utf-8")

        headers = {"Content-Type": "application/json-rpc"}
        if self.token and method != "user.login":
            headers["Authorization"] = f"Bearer {self.token}"

        req = urllib.request.Request(self.url, data=payload, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except urllib.error.URLError as exc:
            raise ZabbixAPIError(f"Error de red llamando a {method}: {exc}") from exc

        if "error" in data:
            err = data["error"]
            raise ZabbixAPIError(
                f"{method} fallo: {err.get('message')} - {err.get('data')}"
            )
        return data.get("result")

    def login(self, username: str, password: str) -> None:
        self.token = self.call("user.login", {"username": username, "password": password})

    def logout(self) -> None:
        if self.token:
            try:
                self.call("user.logout", [])
            except ZabbixAPIError:
                pass
            self.token = None


def ensure_host_group(client: ZabbixClient, name: str) -> str:
    existing = client.call("hostgroup.get", {"filter": {"name": [name]}})
    if existing:
        return existing[0]["groupid"]
    res = client.call("hostgroup.create", {"name": name})
    print(f"[+] HostGroup creado: {name}")
    return res["groupids"][0]


def ensure_proxy(client: ZabbixClient, name: str) -> str:
    existing = client.call("proxy.get", {"filter": {"name": [name]}})
    if existing:
        return existing[0]["proxyid"]
    res = client.call(
        "proxy.create",
        {
            "name": name,
            "operating_mode": 0,  # 0 = Active proxy
            "description": "Proxy simulado Sede Cochabamba (Demo Lab UNIFRANZ)",
        },
    )
    print(f"[+] Proxy activo creado: {name}")
    return res["proxyids"][0]


def find_template_id(client: ZabbixClient, name: str) -> str | None:
    res = client.call("template.get", {"filter": {"host": [name]}})
    if res:
        return res[0]["templateid"]
    res = client.call("template.get", {"filter": {"name": [name]}})
    return res[0]["templateid"] if res else None


def ensure_host(
    client: ZabbixClient,
    host: str,
    visible_name: str,
    group_ids: list[str],
    interfaces: list[dict[str, Any]],
    tags: list[dict[str, str]],
    template_ids: list[str] | None = None,
) -> tuple[str, str | None]:
    existing = client.call(
        "host.get",
        {"filter": {"host": [host]}, "selectInterfaces": ["interfaceid", "type"]},
    )
    if existing:
        hostid = existing[0]["hostid"]
        ifaces = existing[0].get("interfaces", [])
        iface_id = ifaces[0]["interfaceid"] if ifaces else None
        return hostid, iface_id

    params: dict[str, Any] = {
        "host": host,
        "name": visible_name,
        "groups": [{"groupid": gid} for gid in group_ids],
        "interfaces": interfaces,
        "tags": tags,
    }
    if template_ids:
        params["templates"] = [{"templateid": tid} for tid in template_ids]

    res = client.call("host.create", params)
    hostid = res["hostids"][0]
    created = client.call(
        "hostinterface.get", {"hostids": [hostid], "output": ["interfaceid"]}
    )
    iface_id = created[0]["interfaceid"] if created else None
    print(f"[+] Host creado: {host} ({visible_name})")
    return hostid, iface_id


def ensure_item(
    client: ZabbixClient,
    hostid: str,
    key: str,
    params: dict[str, Any],
) -> str:
    existing = client.call(
        "item.get", {"hostids": [hostid], "filter": {"key_": [key]}}
    )
    if existing:
        return existing[0]["itemid"]
    res = client.call("item.create", {"hostid": hostid, "key_": key, **params})
    print(f"    [+] Item creado: {key}")
    return res["itemids"][0]


def ensure_web_scenario(
    client: ZabbixClient,
    hostid: str,
    name: str,
    url: str,
    required_string: str,
) -> str:
    existing = client.call("httptest.get", {"hostids": [hostid], "filter": {"name": [name]}})
    if existing:
        return existing[0]["httptestid"]
    res = client.call(
        "httptest.create",
        {
            "name": name,
            "hostid": hostid,
            "delay": "20s",
            "retries": 1,
            "steps": [
                {
                    "name": "Moodle Health & Home",
                    "url": url,
                    "status_codes": "200",
                    "required": required_string,
                    "timeout": "10s",
                    "no": 1,
                }
            ],
        },
    )
    print(f"    [+] Web Scenario creado: {name}")
    return res["httptestids"][0]


def ensure_trigger(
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
    print(f"    [+] Trigger creado: {description}")
    return res["triggerids"][0]


def ensure_autoregistration(
    client: ZabbixClient, vm_group_id: str, linux_template_id: str | None
) -> None:
    name = "UNIFRANZ - Auto-Registro VMs Equipo"
    existing = client.call("action.get", {"filter": {"name": [name]}})
    if existing:
        return
    operations: list[dict[str, Any]] = [
        {"operationtype": 2},  # Add host
        {"operationtype": 4, "opgroup": [{"groupid": vm_group_id}]},
    ]
    if linux_template_id:
        operations.append(
            {"operationtype": 6, "optemplate": [{"templateid": linux_template_id}]}
        )
    client.call(
        "action.create",
        {
            "name": name,
            "eventsource": 2,  # Autoregistration
            "status": 0,
            "filter": {
                "evaltype": 0,
                "conditions": [
                    {
                        "conditiontype": 24,  # Host metadata (ZBX_CONDITION_TYPE_HOST_METADATA)
                        "operator": 2,  # contains
                        "value": "UNIFRANZ-VM",
                    }
                ],
            },
            "operations": operations,
        },
    )
    print(f"[+] Accion de Auto-Registro creada: {name}")


def ensure_service(
    client: ZabbixClient,
    name: str,
    algorithm: int,
    parent_ids: list[str] | None = None,
    tags: list[dict[str, str]] | None = None,
    problem_tags: list[dict[str, Any]] | None = None,
) -> str:
    existing = client.call("service.get", {"filter": {"name": [name]}})
    if existing:
        return existing[0]["serviceid"]
    params: dict[str, Any] = {
        "name": name,
        "algorithm": algorithm,
        "sortorder": 0,
    }
    if parent_ids:
        params["parents"] = [{"serviceid": pid} for pid in parent_ids]
    if tags:
        params["tags"] = tags
    if problem_tags:
        params["problem_tags"] = problem_tags
    res = client.call("service.create", params)
    print(f"[+] IT Service creado: {name}")
    return res["serviceids"][0]


def ensure_sla(client: ZabbixClient, name: str) -> None:
    existing = client.call("sla.get", {"filter": {"name": [name]}})
    if existing:
        return
    client.call(
        "sla.create",
        [
            {
                "name": name,
                "slo": "99.5",
                "period": 2,  # Monthly
                "timezone": "America/La_Paz",
                "description": "Objetivo de disponibilidad mensual para servicios academicos UNIFRANZ.",
                "effective_date": int(time.time()) - 86400,
                "status": 1,
                "service_tags": [
                    {
                        "tag": "sla",
                        "operator": 0,
                        "value": "unifranz-core",
                    }
                ],
            }
        ],
    )
    print(f"[+] SLA creado: {name}")


def main() -> int:
    client = ZabbixClient(ZABBIX_API_URL)
    print(f"Conectando a Zabbix API en {ZABBIX_API_URL}...")
    client.login(ZABBIX_USER, ZABBIX_PASSWORD)
    try:
        # 1. Host Groups
        gid_demo = ensure_host_group(client, "UNIFRANZ/Demo-Lab")
        gid_plat = ensure_host_group(client, "UNIFRANZ/Plataformas")
        gid_redes = ensure_host_group(client, "UNIFRANZ/Redes-WiFi")
        gid_vms = ensure_host_group(client, "UNIFRANZ/Sedes-VMs")

        # 2. Proxy Sede Remota
        ensure_proxy(client, "proxy-sede-cbb")

        # 3. Templates nativos de Zabbix 7
        tid_ping = find_template_id(client, "ICMP Ping")
        tid_linux_active = find_template_id(client, "Linux by Zabbix agent active")

        # 3b. Host: zabbix-core-node (Zabbix Agent 2 local en Docker)
        ensure_host(
            client,
            host="zabbix-core-node",
            visible_name="Nodo Central Zabbix (Docker Agent 2)",
            group_ids=[gid_demo],
            interfaces=[
                {
                    "type": 1,
                    "main": 1,
                    "useip": 0,
                    "ip": "",
                    "dns": "zabbix-agent2-local",
                    "port": "10050",
                }
            ],
            tags=[
                {"tag": "sede", "value": "central"},
                {"tag": "area", "value": "infraestructura"},
            ],
            template_ids=[tid_linux_active] if tid_linux_active else None,
        )

        # 4. Host: demo-moodle (Web Scenario + TCP 8080 + Latency)
        moodle_id, _ = ensure_host(
            client,
            host="demo-moodle",
            visible_name="Moodle UNIFRANZ (Demo LPZ)",
            group_ids=[gid_demo, gid_plat],
            interfaces=[
                {
                    "type": 1,
                    "main": 1,
                    "useip": 0,
                    "ip": "",
                    "dns": "demo-moodle",
                    "port": "10050",
                }
            ],
            tags=[
                {"tag": "sede", "value": "lpz"},
                {"tag": "area", "value": "plataformas"},
                {"tag": "servicio", "value": "moodle"},
            ],
        )
        ensure_item(
            client,
            moodle_id,
            "net.tcp.service[tcp,demo-moodle,8080]",
            {
                "name": "Moodle Puerto TCP 8080",
                "type": 3,
                "value_type": 3,
                "delay": "15s",
            },
        )
        ensure_web_scenario(
            client,
            moodle_id,
            "Moodle UNIFRANZ Web Check",
            "http://demo-moodle:8080/health",
            '"status": "ok"',
        )
        ensure_trigger(
            client,
            "Moodle UNIFRANZ fuera de servicio (HTTP != 200)",
            'last(/demo-moodle/web.test.fail[Moodle UNIFRANZ Web Check])>0',
            priority=4,
            tags=[
                {"tag": "sede", "value": "lpz"},
                {"tag": "area", "value": "plataformas"},
                {"tag": "servicio", "value": "moodle"},
                {"tag": "criticidad", "value": "alta"},
            ],
        )
        ensure_trigger(
            client,
            "Moodle UNIFRANZ con latencia alta (> 2s)",
            'last(/demo-moodle/web.test.time[Moodle UNIFRANZ Web Check,Moodle Health & Home,resp])>2',
            priority=2,
            tags=[
                {"tag": "sede", "value": "lpz"},
                {"tag": "area", "value": "plataformas"},
                {"tag": "servicio", "value": "moodle"},
            ],
        )

        # 5. Host: demo-portal-db (TCP 5432 + ICMP)
        db_id, _ = ensure_host(
            client,
            host="demo-portal-db",
            visible_name="Portal Academico PostgreSQL (Demo CBB)",
            group_ids=[gid_demo, gid_plat],
            interfaces=[
                {
                    "type": 1,
                    "main": 1,
                    "useip": 0,
                    "ip": "",
                    "dns": "demo-portal-db",
                    "port": "10050",
                }
            ],
            tags=[
                {"tag": "sede", "value": "cbb"},
                {"tag": "area", "value": "plataformas"},
                {"tag": "servicio", "value": "portal-db"},
            ],
            template_ids=[tid_ping] if tid_ping else None,
        )
        ensure_item(
            client,
            db_id,
            "net.tcp.service[tcp,demo-portal-db,5432]",
            {
                "name": "PostgreSQL Puerto TCP 5432",
                "type": 3,
                "value_type": 3,
                "delay": "15s",
            },
        )
        ensure_trigger(
            client,
            "Base de Datos Portal Academico inaccesible (TCP 5432)",
            "last(/demo-portal-db/net.tcp.service[tcp,demo-portal-db,5432])=0",
            priority=4,
            tags=[
                {"tag": "sede", "value": "cbb"},
                {"tag": "area", "value": "plataformas"},
                {"tag": "servicio", "value": "portal-db"},
                {"tag": "criticidad", "value": "alta"},
            ],
        )

        # 6. Host: demo-wifi-snmp (SNMPv2c UDP 161)
        wifi_id, wifi_iface_id = ensure_host(
            client,
            host="demo-wifi-snmp",
            visible_name="Access Point Wi-Fi Campus SCZ (SNMP)",
            group_ids=[gid_demo, gid_redes],
            interfaces=[
                {
                    "type": 2,  # SNMP
                    "main": 1,
                    "useip": 0,
                    "ip": "",
                    "dns": "demo-wifi-snmp",
                    "port": "161",
                    "details": {
                        "version": 2,
                        "bulk": 1,
                        "community": "public",
                    },
                }
            ],
            tags=[
                {"tag": "sede", "value": "scz"},
                {"tag": "area", "value": "redes"},
                {"tag": "servicio", "value": "wifi"},
            ],
        )
        ensure_item(
            client,
            wifi_id,
            "snmp.sysName",
            {
                "name": "SNMP System Name",
                "type": 20,  # SNMP agent
                "snmp_oid": "1.3.6.1.2.1.1.5.0",
                "interfaceid": wifi_iface_id,
                "value_type": 1,  # Character
                "delay": "20s",
            },
        )
        ensure_item(
            client,
            wifi_id,
            "snmp.sysUpTime",
            {
                "name": "SNMP System Uptime",
                "type": 20,
                "snmp_oid": "1.3.6.1.2.1.1.3.0",
                "interfaceid": wifi_iface_id,
                "value_type": 3,
                "delay": "20s",
            },
        )
        ensure_trigger(
            client,
            "Access Point Wi-Fi Santa Cruz sin respuesta SNMP",
            "nodata(/demo-wifi-snmp/snmp.sysUpTime,45s)=1",
            priority=4,
            tags=[
                {"tag": "sede", "value": "scz"},
                {"tag": "area", "value": "redes"},
                {"tag": "servicio", "value": "wifi"},
            ],
        )

        # 7. Auto-Registro de VMs del equipo
        ensure_autoregistration(client, gid_vms, tid_linux_active)

        # 8. IT Services y SLA UNIFRANZ
        root_svc_id = ensure_service(
            client,
            name="Servicios Academicos UNIFRANZ",
            algorithm=1,
            tags=[{"tag": "sla", "value": "unifranz-core"}],
        )
        ensure_service(
            client,
            name="Moodle UNIFRANZ",
            algorithm=1,
            parent_ids=[root_svc_id],
            tags=[{"tag": "sla", "value": "unifranz-core"}],
            problem_tags=[{"tag": "servicio", "operator": 0, "value": "moodle"}],
        )
        ensure_service(
            client,
            name="Portal Academico DB",
            algorithm=1,
            parent_ids=[root_svc_id],
            tags=[{"tag": "sla", "value": "unifranz-core"}],
            problem_tags=[{"tag": "servicio", "operator": 0, "value": "portal-db"}],
        )
        ensure_service(
            client,
            name="Red Wi-Fi Campus",
            algorithm=1,
            parent_ids=[root_svc_id],
            tags=[{"tag": "sla", "value": "unifranz-core"}],
            problem_tags=[{"tag": "servicio", "operator": 0, "value": "wifi"}],
        )
        ensure_sla(client, "SLA Mensual UNIFRANZ (99.5%)")

        print("Aprovisionamiento Fase 1 completado con exito.")
        return 0
    finally:
        client.logout()


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except ZabbixAPIError as exc:
        print(f"ERROR Zabbix API: {exc}", file=sys.stderr)
        raise SystemExit(1)
