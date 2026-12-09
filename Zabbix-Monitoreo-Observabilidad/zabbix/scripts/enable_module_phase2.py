"""Registra y habilita automaticamente el modulo oficial UNIFRANZ en Zabbix 7.0 LTS."""

from __future__ import annotations

import os
import sys

from provision_phase1 import ZABBIX_API_URL, ZABBIX_PASSWORD, ZABBIX_USER, ZabbixAPIError, ZabbixClient

MODULE_ID = "unifranz-dashboard"
MODULE_PATH = "modules/unifranz-dashboard"


def main() -> int:
    api_url = os.getenv("ZABBIX_API_URL", ZABBIX_API_URL)
    client = ZabbixClient(api_url)
    client.login(ZABBIX_USER, ZABBIX_PASSWORD)
    try:
        existing = client.call(
            "module.get",
            {"output": ["moduleid", "id", "relative_path", "status"], "filter": {"id": [MODULE_ID]}},
        )
        if existing:
            mod = existing[0]
            if str(mod["status"]) != "1":
                client.call("module.update", [{"moduleid": mod["moduleid"], "status": 1}])
                print(f"[+] Modulo '{MODULE_ID}' habilitado (moduleid={mod['moduleid']}).")
            else:
                print(f"[OK] Modulo '{MODULE_ID}' ya estaba habilitado (moduleid={mod['moduleid']}).")
        else:
            res = client.call(
                "module.create",
                [
                    {
                        "id": MODULE_ID,
                        "relative_path": MODULE_PATH,
                        "status": 1,
                        "config": [],
                    }
                ],
            )
            print(f"[+] Modulo '{MODULE_ID}' registrado y habilitado (moduleids={res['moduleids']}).")
        return 0
    finally:
        client.logout()


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except ZabbixAPIError as exc:
        print(f"ERROR Zabbix API: {exc}", file=sys.stderr)
        raise SystemExit(1)
