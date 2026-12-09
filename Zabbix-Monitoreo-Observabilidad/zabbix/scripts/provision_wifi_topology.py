"""Aprovisiona topologia Wi-Fi universitaria por pisos y aulas en Zabbix 7.0 LTS.

Incluye:
- HostGroup UNIFRANZ/WiFi-Edificio (Router/ISP, Switches Piso 1 y 2, Aulas 101-103 y 201-203)
- Medicion de latencia ISP (ms) para detectar "Internet lento"
- Dependencias padre-hijo entre Router -> Switch de Piso -> APs de Aulas
- Sub-servicios en IT Services y Mapa visual de red en Zabbix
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
    ensure_host,
    ensure_host_group,
    ensure_item,
    ensure_service,
)


def ensure_trigger_with_deps(
    client: ZabbixClient,
    description: str,
    expression: str,
    priority: int,
    tags: list[dict[str, str]],
    dependency_trigger_ids: list[str] | None = None,
) -> str:
    existing = client.call("trigger.get", {"filter": {"description": [description]}})
    deps = [{"triggerid": tid} for tid in (dependency_trigger_ids or [])]
    if existing:
        tid = existing[0]["triggerid"]
        client.call(
            "trigger.update",
            {
                "triggerid": tid,
                "dependencies": deps,
                "tags": tags,
            },
        )
        return tid

    params: dict[str, Any] = {
        "description": description,
        "expression": expression,
        "priority": priority,
        "tags": tags,
    }
    if deps:
        params["dependencies"] = deps
    res = client.call("trigger.create", params)
    print(f"    [+] Trigger creado: {description}")
    return res["triggerids"][0]


def ensure_wifi_map(
    client: ZabbixClient,
    host_ids: dict[str, str],
    trigger_ids: dict[str, str],
) -> None:
    map_name = "UNIFRANZ · Mapa Red Wi-Fi por Pisos"
    existing = client.call("map.get", {"filter": {"name": [map_name]}})

    # Posiciones (x, y) y tipo de icono Zabbix 7:
    # 124 = Router_(48), 154 = Switch_(48), 129 = Router_symbol_(48)
    layout = [
        ("1", "fw-borde-lpz", "124", 420, 60, "Enlace ISP / Borde Sede"),
        ("2", "sw-piso1-lpz", "154", 210, 200, "Switch Piso 1 (Aulas 101-103)"),
        ("3", "sw-piso2-lpz", "154", 630, 200, "Switch Piso 2 (Aulas 201-203)"),
        ("4", "ap-p1-aula101", "129", 70, 360, "AP Aula 101"),
        ("5", "ap-p1-aula102", "129", 210, 360, "AP Aula 102"),
        ("6", "ap-p1-aula103", "129", 350, 360, "AP Aula 103"),
        ("7", "ap-p2-aula201", "129", 490, 360, "AP Aula 201"),
        ("8", "ap-p2-aula202", "129", 630, 360, "AP Aula 202"),
        ("9", "ap-p2-aula203", "129", 770, 360, "AP Aula 203"),
    ]

    selements = []
    for selem_id, host_key, icon_id, x, y, label in layout:
        selements.append(
            {
                "selementid": selem_id,
                "elementtype": 0,  # Host
                "elements": [{"hostid": host_ids[host_key]}],
                "iconid_off": icon_id,
                "label": label,
                "label_location": 0,
                "x": x,
                "y": y,
                "use_iconmap": 0,
            }
        )

    links = [
        {
            "selementid1": "1",
            "selementid2": "2",
            "color": "16A34A",
            "drawtype": 0,
            "linktriggers": [{"triggerid": trigger_ids["sw-piso1-lpz"], "drawtype": 0, "color": "DC2626"}],
        },
        {
            "selementid1": "1",
            "selementid2": "3",
            "color": "16A34A",
            "drawtype": 0,
            "linktriggers": [{"triggerid": trigger_ids["sw-piso2-lpz"], "drawtype": 0, "color": "DC2626"}],
        },
        {"selementid1": "2", "selementid2": "4", "color": "F37021", "drawtype": 0, "linktriggers": [{"triggerid": trigger_ids["ap-p1-aula101"], "drawtype": 0, "color": "DC2626"}]},
        {"selementid1": "2", "selementid2": "5", "color": "F37021", "drawtype": 0, "linktriggers": [{"triggerid": trigger_ids["ap-p1-aula102"], "drawtype": 0, "color": "DC2626"}]},
        {"selementid1": "2", "selementid2": "6", "color": "F37021", "drawtype": 0, "linktriggers": [{"triggerid": trigger_ids["ap-p1-aula103"], "drawtype": 0, "color": "DC2626"}]},
        {"selementid1": "3", "selementid2": "7", "color": "F37021", "drawtype": 0, "linktriggers": [{"triggerid": trigger_ids["ap-p2-aula201"], "drawtype": 0, "color": "DC2626"}]},
        {"selementid1": "3", "selementid2": "8", "color": "F37021", "drawtype": 0, "linktriggers": [{"triggerid": trigger_ids["ap-p2-aula202"], "drawtype": 0, "color": "DC2626"}]},
        {"selementid1": "3", "selementid2": "9", "color": "F37021", "drawtype": 0, "linktriggers": [{"triggerid": trigger_ids["ap-p2-aula203"], "drawtype": 0, "color": "DC2626"}]},
    ]

    if existing:
        client.call(
            "map.update",
            {
                "sysmapid": existing[0]["sysmapid"],
                "width": 900,
                "height": 480,
                "selements": selements,
                "links": links,
            },
        )
        print(f"[OK] Mapa actualizado: {map_name}")
        return

    client.call(
        "map.create",
        {
            "name": map_name,
            "width": 900,
            "height": 480,
            "label_type": 0,
            "label_type_host": 0,
            "highlight": 1,
            "expandproblem": 1,
            "markelements": 1,
            "selements": selements,
            "links": links,
        },
    )
    print(f"[+] Mapa visual de red creado: {map_name}")


def main() -> int:
    api_url = os.getenv("ZABBIX_API_URL", ZABBIX_API_URL)
    client = ZabbixClient(api_url)
    client.login(ZABBIX_USER, ZABBIX_PASSWORD)
    try:
        gid_wifi = ensure_host_group(client, "UNIFRANZ/WiFi-Edificio")
        gid_redes = ensure_host_group(client, "UNIFRANZ/Redes-WiFi")

        host_ids: dict[str, str] = {}
        trigger_ids: dict[str, str] = {}

        def setup_device(
            host: str,
            visible: str,
            port: int,
            piso: str,
            servicio_tag: str,
            trigger_title: str,
            priority: int,
            dep_key: str | None = None,
        ) -> None:
            hid, _ = ensure_host(
                client,
                host=host,
                visible_name=visible,
                group_ids=[gid_wifi, gid_redes],
                interfaces=[
                    {
                        "type": 1,
                        "main": 1,
                        "useip": 0,
                        "ip": "",
                        "dns": "demo-wifi-topology",
                        "port": str(port),
                    }
                ],
                tags=[
                    {"tag": "sede", "value": "lpz"},
                    {"tag": "area", "value": "redes"},
                    {"tag": "piso", "value": piso},
                    {"tag": "servicio", "value": servicio_tag},
                ],
            )
            host_ids[host] = hid
            ensure_item(
                client,
                hid,
                "wifi.device.up",
                {
                    "name": f"Disponibilidad {visible}",
                    "type": 19,  # HTTP agent
                    "url": f"http://demo-wifi-topology:{port}/",
                    "status_codes": "",
                    "value_type": 3,
                    "delay": "15s",
                    "timeout": "5s",
                },
            )
            trig_id = ensure_trigger_with_deps(
                client,
                description=trigger_title,
                expression=f"last(/{host}/wifi.device.up)=0",
                priority=priority,
                tags=[
                    {"tag": "sede", "value": "lpz"},
                    {"tag": "area", "value": "redes"},
                    {"tag": "piso", "value": piso},
                    {"tag": "servicio", "value": servicio_tag},
                ],
                dependency_trigger_ids=[trigger_ids[dep_key]] if dep_key else None,
            )
            trigger_ids[host] = trig_id

        # 1. Capa Borde / Enlace ISP
        setup_device(
            host="fw-borde-lpz",
            visible="Router/Firewall Borde Sede LPZ (ISP)",
            port=8100,
            piso="core",
            servicio_tag="wifi-isp",
            trigger_title="Enlace Internet Sede LPZ caido (Firewall Borde)",
            priority=5,
        )
        ensure_item(
            client,
            host_ids["fw-borde-lpz"],
            "wifi.isp.latency",
            {
                "name": "Latencia Enlace Internet Sede (ms)",
                "type": 19,
                "url": "http://demo-wifi-topology:8100/latency",
                "status_codes": "",
                "value_type": 3,
                "units": "ms",
                "delay": "15s",
                "timeout": "5s",
            },
        )
        ensure_trigger_with_deps(
            client,
            description="Internet lento en Sede LPZ (Latencia ISP > 150 ms)",
            expression="last(/fw-borde-lpz/wifi.isp.latency)>150",
            priority=2,
            tags=[
                {"tag": "sede", "value": "lpz"},
                {"tag": "area", "value": "redes"},
                {"tag": "piso", "value": "core"},
                {"tag": "servicio", "value": "wifi-isp"},
            ],
            dependency_trigger_ids=[trigger_ids["fw-borde-lpz"]],
        )

        # 2. Capa Piso 1 (Switch + Aulas 101-103)
        setup_device(
            host="sw-piso1-lpz",
            visible="Switch Piso 1 (Aulas 101-103)",
            port=8101,
            piso="1",
            servicio_tag="wifi-piso1",
            trigger_title="Switch Wi-Fi Piso 1 fuera de linea",
            priority=4,
            dep_key="fw-borde-lpz",
        )
        for aula, port in [("101", 8111), ("102", 8112), ("103", 8113)]:
            setup_device(
                host=f"ap-p1-aula{aula}",
                visible=f"AP Wi-Fi Piso 1 · Aula {aula}",
                port=port,
                piso="1",
                servicio_tag="wifi-piso1",
                trigger_title=f"Access Point Aula {aula} (Piso 1) sin respuesta",
                priority=3,
                dep_key="sw-piso1-lpz",
            )

        # 3. Capa Piso 2 (Switch + Aulas 201-203)
        setup_device(
            host="sw-piso2-lpz",
            visible="Switch Piso 2 (Aulas 201-203)",
            port=8102,
            piso="2",
            servicio_tag="wifi-piso2",
            trigger_title="Switch Wi-Fi Piso 2 fuera de linea",
            priority=4,
            dep_key="fw-borde-lpz",
        )
        for aula, port in [("201", 8121), ("202", 8122), ("203", 8123)]:
            setup_device(
                host=f"ap-p2-aula{aula}",
                visible=f"AP Wi-Fi Piso 2 · Aula {aula}",
                port=port,
                piso="2",
                servicio_tag="wifi-piso2",
                trigger_title=f"Access Point Aula {aula} (Piso 2) sin respuesta",
                priority=3,
                dep_key="sw-piso2-lpz",
            )

        # 4. Sub-servicios en IT Services bajo "Servicios Academicos UNIFRANZ"
        acad_root = client.call("service.get", {"filter": {"name": ["Servicios Academicos UNIFRANZ"]}})
        if acad_root:
            acad_root_id = acad_root[0]["serviceid"]
            ensure_service(
                client,
                name="Wi-Fi Piso 1 (Aulas 101-103)",
                algorithm=1,
                parent_ids=[acad_root_id],
                tags=[{"tag": "sla", "value": "unifranz-core"}],
                problem_tags=[{"tag": "servicio", "operator": 0, "value": "wifi-piso1"}],
            )
            ensure_service(
                client,
                name="Wi-Fi Piso 2 (Aulas 201-203)",
                algorithm=1,
                parent_ids=[acad_root_id],
                tags=[{"tag": "sla", "value": "unifranz-core"}],
                problem_tags=[{"tag": "servicio", "operator": 0, "value": "wifi-piso2"}],
            )
            ensure_service(
                client,
                name="Enlace Internet Sede (ISP)",
                algorithm=1,
                parent_ids=[acad_root_id],
                tags=[{"tag": "sla", "value": "unifranz-core"}],
                problem_tags=[{"tag": "servicio", "operator": 0, "value": "wifi-isp"}],
            )

        # 5. Mapa visual de red en Zabbix
        ensure_wifi_map(client, host_ids, trigger_ids)

        print("Topologia Wi-Fi por pisos/aulas y Mapa aprovisionados con exito.")
        return 0
    finally:
        client.logout()


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except ZabbixAPIError as exc:
        print(f"ERROR Zabbix API: {exc}", file=sys.stderr)
        raise SystemExit(1)
