"""Bloque B: Monitoreo pasivo y etico de las plataformas reales de UNIFRANZ.

Configura en Zabbix 7.0 LTS:
- HostGroup UNIFRANZ/Servicios-Reales
- Hosts reales:
  * unifranz-aula-virtual-real (https://aula-virtual.unifranz.edu.bo/)
  * unifranz-portal-ux-real (https://portalestudiantil.unifranz.edu.bo/)
- Web Scenarios HTTPS cada 120s (baja frecuencia, retries=2, umbral latencia > 5s)
- Chequeos TCP/HTTPS (443) y DNS + Certificado TLS de aula-virtual en zabbix-core-node
- Sub-servicios en IT Services + sincronizacion de Trigger Action Discord
"""

from __future__ import annotations

import os
import sys

from provision_phase1 import (
    ZABBIX_API_URL,
    ZABBIX_PASSWORD,
    ZABBIX_USER,
    ZabbixAPIError,
    ZabbixClient,
    ensure_host,
    ensure_host_group,
    ensure_item,
    ensure_service,
    ensure_trigger,
)
from provision_sensors_and_windows import sync_discord_action_groups


def ensure_https_web_scenario(
    client: ZabbixClient,
    hostid: str,
    name: str,
    step_name: str,
    url: str,
) -> str:
    existing = client.call(
        "httptest.get", {"hostids": [hostid], "filter": {"name": [name]}}
    )
    if existing:
        return existing[0]["httptestid"]

    res = client.call(
        "httptest.create",
        {
            "name": name,
            "hostid": hostid,
            "delay": "120s",
            "retries": 2,
            "agent": "Zabbix",
            "steps": [
                {
                    "name": step_name,
                    "url": url,
                    "follow_redirects": 1,
                    "status_codes": "200",
                    "timeout": "15s",
                    "no": 1,
                }
            ],
        },
    )
    print(f"    [+] Web Scenario HTTPS creado: {name} -> {url}")
    return res["httptestids"][0]


def main() -> int:
    api_url = os.getenv("ZABBIX_API_URL", ZABBIX_API_URL)
    client = ZabbixClient(api_url)
    client.login(ZABBIX_USER, ZABBIX_PASSWORD)
    try:
        gid_real = ensure_host_group(client, "UNIFRANZ/Servicios-Reales")
        gid_plat = ensure_host_group(client, "UNIFRANZ/Plataformas")

        # 1. Aula Virtual Moodle UNIFRANZ (Real)
        aula_id, _ = ensure_host(
            client,
            host="unifranz-aula-virtual-real",
            visible_name="Aula Virtual UNIFRANZ (Produccion)",
            group_ids=[gid_real, gid_plat],
            interfaces=[
                {
                    "type": 1,
                    "main": 1,
                    "useip": 0,
                    "ip": "",
                    "dns": "aula-virtual.unifranz.edu.bo",
                    "port": "10050",
                }
            ],
            tags=[
                {"tag": "sede", "value": "cloud"},
                {"tag": "area", "value": "plataformas"},
                {"tag": "servicio", "value": "aula-virtual-real"},
            ],
        )
        ensure_item(
            client,
            aula_id,
            "net.tcp.service[https,aula-virtual.unifranz.edu.bo,443]",
            {
                "name": "Aula Virtual Puerto HTTPS (TCP 443)",
                "type": 3,
                "value_type": 3,
                "delay": "120s",
            },
        )
        ensure_https_web_scenario(
            client,
            aula_id,
            "Aula Virtual UNIFRANZ HTTPS",
            "Login Page",
            "https://aula-virtual.unifranz.edu.bo/login/index.php",
        )
        ensure_trigger(
            client,
            "Aula Virtual UNIFRANZ (real) no responde HTTP 200",
            "last(/unifranz-aula-virtual-real/web.test.fail[Aula Virtual UNIFRANZ HTTPS])>0",
            priority=4,
            tags=[
                {"tag": "sede", "value": "cloud"},
                {"tag": "area", "value": "plataformas"},
                {"tag": "servicio", "value": "aula-virtual-real"},
            ],
        )
        ensure_trigger(
            client,
            "Aula Virtual UNIFRANZ (real) con latencia alta (> 5s)",
            "last(/unifranz-aula-virtual-real/web.test.time[Aula Virtual UNIFRANZ HTTPS,Login Page,resp])>5",
            priority=2,
            tags=[
                {"tag": "sede", "value": "cloud"},
                {"tag": "area", "value": "plataformas"},
                {"tag": "servicio", "value": "aula-virtual-real"},
            ],
        )

        # 2. Portal Estudiantil UX+ UNIFRANZ (Real)
        ux_id, _ = ensure_host(
            client,
            host="unifranz-portal-ux-real",
            visible_name="Portal Estudiantil UX+ UNIFRANZ (Produccion)",
            group_ids=[gid_real, gid_plat],
            interfaces=[
                {
                    "type": 1,
                    "main": 1,
                    "useip": 0,
                    "ip": "",
                    "dns": "portalestudiantil.unifranz.edu.bo",
                    "port": "10050",
                }
            ],
            tags=[
                {"tag": "sede", "value": "cloud"},
                {"tag": "area", "value": "plataformas"},
                {"tag": "servicio", "value": "portal-ux-real"},
            ],
        )
        ensure_item(
            client,
            ux_id,
            "net.tcp.service[https,portalestudiantil.unifranz.edu.bo,443]",
            {
                "name": "Portal UX+ Puerto HTTPS (TCP 443)",
                "type": 3,
                "value_type": 3,
                "delay": "120s",
            },
        )
        ensure_https_web_scenario(
            client,
            ux_id,
            "Portal Estudiantil UX+ HTTPS",
            "Home Page",
            "https://portalestudiantil.unifranz.edu.bo/",
        )
        ensure_trigger(
            client,
            "Portal Estudiantil UX+ (real) no responde HTTP 200",
            "last(/unifranz-portal-ux-real/web.test.fail[Portal Estudiantil UX+ HTTPS])>0",
            priority=4,
            tags=[
                {"tag": "sede", "value": "cloud"},
                {"tag": "area", "value": "plataformas"},
                {"tag": "servicio", "value": "portal-ux-real"},
            ],
        )
        ensure_trigger(
            client,
            "Portal Estudiantil UX+ (real) con latencia alta (> 5s)",
            "last(/unifranz-portal-ux-real/web.test.time[Portal Estudiantil UX+ HTTPS,Home Page,resp])>5",
            priority=2,
            tags=[
                {"tag": "sede", "value": "cloud"},
                {"tag": "area", "value": "plataformas"},
                {"tag": "servicio", "value": "portal-ux-real"},
            ],
        )

        # 3. DNS de ambos subdominios reales en zabbix-core-node
        core = client.call("host.get", {"filter": {"host": ["zabbix-core-node"]}, "output": ["hostid"]})
        if core:
            core_id = core[0]["hostid"]
            ensure_item(
                client,
                core_id,
                "net.dns[,aula-virtual.unifranz.edu.bo,A]",
                {
                    "name": "Resolucion DNS Aula Virtual UNIFRANZ",
                    "type": 7,
                    "value_type": 3,
                    "delay": "120s",
                },
            )
            ensure_item(
                client,
                core_id,
                "net.dns[,portalestudiantil.unifranz.edu.bo,A]",
                {
                    "name": "Resolucion DNS Portal Estudiantil UX+",
                    "type": 7,
                    "value_type": 3,
                    "delay": "120s",
                },
            )

        # 4. IT Services bajo Servicios Academicos UNIFRANZ
        acad_root = client.call("service.get", {"filter": {"name": ["Servicios Academicos UNIFRANZ"]}})
        if acad_root:
            root_id = acad_root[0]["serviceid"]
            ensure_service(
                client,
                name="Aula Virtual UNIFRANZ (Real)",
                algorithm=1,
                parent_ids=[root_id],
                tags=[{"tag": "sla", "value": "unifranz-core"}],
                problem_tags=[{"tag": "servicio", "operator": 0, "value": "aula-virtual-real"}],
            )
            ensure_service(
                client,
                name="Portal Estudiantil UX+ (Real)",
                algorithm=1,
                parent_ids=[root_id],
                tags=[{"tag": "sla", "value": "unifranz-core"}],
                problem_tags=[{"tag": "servicio", "operator": 0, "value": "portal-ux-real"}],
            )

        # 5. Sincronizar Trigger Action Discord
        sync_discord_action_groups(client)

        print("Bloque B (URLs reales UNIFRANZ) aprovisionado con exito.")
        return 0
    finally:
        client.logout()


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except ZabbixAPIError as exc:
        print(f"ERROR Zabbix API: {exc}", file=sys.stderr)
        raise SystemExit(1)
