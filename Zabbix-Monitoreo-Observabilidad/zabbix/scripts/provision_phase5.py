"""Script idempotente de auto-monitoreo Fase 5 en Zabbix 7.0 LTS.

Configura monitoreo sobre la propia plataforma de observabilidad UNIFRANZ:
- unifranz-gateway-api (Web Scenario /health + TCP 8000)
- unifranz-status-portal (Web Scenario / + TCP 80)
- unifranz-timescaledb (TCP 5432)
- unifranz-redis (TCP 6379)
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
    ensure_trigger,
    ensure_web_scenario,
)


def main() -> int:
    api_url = os.getenv("ZABBIX_API_URL", ZABBIX_API_URL)
    client = ZabbixClient(api_url)
    client.login(ZABBIX_USER, ZABBIX_PASSWORD)
    try:
        # 0. Corregir interfaz del host integrado "Zabbix server" hacia el contenedor zabbix-agent2-local
        builtin_srv = client.call(
            "host.get",
            {"filter": {"host": ["Zabbix server"]}, "selectInterfaces": ["interfaceid", "dns", "useip"]},
        )
        if builtin_srv:
            for iface in builtin_srv[0].get("interfaces", []):
                if iface.get("dns") != "zabbix-agent2-local" or str(iface.get("useip")) != "0":
                    client.call(
                        "hostinterface.update",
                        {
                            "interfaceid": iface["interfaceid"],
                            "useip": 0,
                            "ip": "",
                            "dns": "zabbix-agent2-local",
                            "port": "10050",
                        },
                    )
                    print("[+] Interfaz de 'Zabbix server' apuntada a zabbix-agent2-local.")

        gid_core = ensure_host_group(client, "UNIFRANZ/Observabilidad-Core")

        # 1. Auto-monitoreo Gateway FastAPI
        gw_id, _ = ensure_host(
            client,
            host="unifranz-gateway-api",
            visible_name="Core · Gateway API FastAPI",
            group_ids=[gid_core],
            interfaces=[
                {
                    "type": 1,
                    "main": 1,
                    "useip": 0,
                    "ip": "",
                    "dns": "gateway-api",
                    "port": "10050",
                }
            ],
            tags=[
                {"tag": "sede", "value": "central"},
                {"tag": "area", "value": "infraestructura"},
                {"tag": "servicio", "value": "observabilidad-core"},
            ],
        )
        ensure_item(
            client,
            gw_id,
            "net.tcp.service[tcp,gateway-api,8000]",
            {
                "name": "Gateway FastAPI Puerto TCP 8000",
                "type": 3,
                "value_type": 3,
                "delay": "20s",
            },
        )
        ensure_web_scenario(
            client,
            gw_id,
            "Gateway API Healthcheck",
            "http://gateway-api:8000/health",
            '"redis":"connected"',
        )
        ensure_trigger(
            client,
            "Core Observabilidad: Gateway FastAPI o Redis degradado",
            "last(/unifranz-gateway-api/web.test.fail[Gateway API Healthcheck])>0",
            priority=4,
            tags=[
                {"tag": "sede", "value": "central"},
                {"tag": "area", "value": "infraestructura"},
                {"tag": "servicio", "value": "observabilidad-core"},
            ],
        )

        # 2. Auto-monitoreo Status Portal (React/Nginx)
        portal_id, _ = ensure_host(
            client,
            host="unifranz-status-portal",
            visible_name="Core · Portal Público de Estado",
            group_ids=[gid_core],
            interfaces=[
                {
                    "type": 1,
                    "main": 1,
                    "useip": 0,
                    "ip": "",
                    "dns": "status-portal",
                    "port": "10050",
                }
            ],
            tags=[
                {"tag": "sede", "value": "central"},
                {"tag": "area", "value": "plataformas"},
                {"tag": "servicio", "value": "observabilidad-core"},
            ],
        )
        ensure_web_scenario(
            client,
            portal_id,
            "Status Portal Web Check",
            "http://status-portal:80/",
            "UNIFRANZ",
        )
        ensure_trigger(
            client,
            "Core Observabilidad: Portal Público de Estado no responde",
            "last(/unifranz-status-portal/web.test.fail[Status Portal Web Check])>0",
            priority=4,
            tags=[
                {"tag": "sede", "value": "central"},
                {"tag": "area", "value": "plataformas"},
                {"tag": "servicio", "value": "observabilidad-core"},
            ],
        )

        # 3. Auto-monitoreo TimescaleDB (TCP 5432)
        ts_id, _ = ensure_host(
            client,
            host="unifranz-timescaledb",
            visible_name="Core · PostgreSQL + TimescaleDB",
            group_ids=[gid_core],
            interfaces=[
                {
                    "type": 1,
                    "main": 1,
                    "useip": 0,
                    "ip": "",
                    "dns": "timescaledb",
                    "port": "10050",
                }
            ],
            tags=[
                {"tag": "sede", "value": "central"},
                {"tag": "area", "value": "infraestructura"},
                {"tag": "servicio", "value": "observabilidad-core"},
            ],
        )
        ensure_item(
            client,
            ts_id,
            "net.tcp.service[tcp,timescaledb,5432]",
            {
                "name": "TimescaleDB Puerto TCP 5432",
                "type": 3,
                "value_type": 3,
                "delay": "20s",
            },
        )
        ensure_trigger(
            client,
            "Core Observabilidad: Base de datos TimescaleDB inaccesible",
            "last(/unifranz-timescaledb/net.tcp.service[tcp,timescaledb,5432])=0",
            priority=5,
            tags=[
                {"tag": "sede", "value": "central"},
                {"tag": "area", "value": "infraestructura"},
                {"tag": "servicio", "value": "observabilidad-core"},
            ],
        )

        # 4. Auto-monitoreo Redis Cache (TCP 6379)
        redis_id, _ = ensure_host(
            client,
            host="unifranz-redis",
            visible_name="Core · Redis Cache BFF",
            group_ids=[gid_core],
            interfaces=[
                {
                    "type": 1,
                    "main": 1,
                    "useip": 0,
                    "ip": "",
                    "dns": "redis",
                    "port": "10050",
                }
            ],
            tags=[
                {"tag": "sede", "value": "central"},
                {"tag": "area", "value": "infraestructura"},
                {"tag": "servicio", "value": "observabilidad-core"},
            ],
        )
        ensure_item(
            client,
            redis_id,
            "net.tcp.service[tcp,redis,6379]",
            {
                "name": "Redis Puerto TCP 6379",
                "type": 3,
                "value_type": 3,
                "delay": "20s",
            },
        )
        ensure_trigger(
            client,
            "Core Observabilidad: Redis Cache BFF inaccesible",
            "last(/unifranz-redis/net.tcp.service[tcp,redis,6379])=0",
            priority=4,
            tags=[
                {"tag": "sede", "value": "central"},
                {"tag": "area", "value": "infraestructura"},
                {"tag": "servicio", "value": "observabilidad-core"},
            ],
        )

        print("Auto-monitoreo Fase 5 configurado con exito.")
        return 0
    finally:
        client.logout()


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except ZabbixAPIError as exc:
        print(f"ERROR Zabbix API: {exc}", file=sys.stderr)
        raise SystemExit(1)
