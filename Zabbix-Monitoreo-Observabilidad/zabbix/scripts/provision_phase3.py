"""Script idempotente de aprovisionamiento Fase 3 en Zabbix 7.0 LTS.

Configura via JSON-RPC:
1. Rol y usuario de minimo privilegio (api_readonly) para el Gateway FastAPI
2. Media Type Webhook (UNIFRANZ Discord Gateway -> http://gateway-api:8000/api/v1/webhooks/zabbix)
3. Asignacion de medio al usuario Admin
4. Trigger Action para enviar eventos de problema y recuperacion al Gateway FastAPI
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any

from provision_phase1 import ZABBIX_API_URL, ZABBIX_PASSWORD, ZABBIX_USER, ZabbixAPIError, ZabbixClient


def load_dotenv_file(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not path.exists():
        return values
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        values[k.strip()] = v.strip().strip('"').strip("'")
    return values


WEBHOOK_JS_SCRIPT = """var params = JSON.parse(value);
var req = new HttpRequest();
req.addHeader('Content-Type: application/json');
req.addHeader('X-Webhook-Secret: ' + params.webhook_secret);

var payload = {
    event_id: params.event_id,
    event_name: params.event_name,
    event_status: (params.event_value === '0') ? 'RESOLVED' : 'PROBLEM',
    severity: params.event_nseverity,
    host_name: params.host_name,
    event_time: params.event_time,
    duration: params.event_duration,
    tags: params.event_tags
};

var resp = req.post(params.webhook_url, JSON.stringify(payload));
if (req.getStatus() < 200 || req.getStatus() >= 300) {
    throw 'Gateway FastAPI error (' + req.getStatus() + '): ' + resp;
}
return 'OK';
"""


def ensure_readonly_role(client: ZabbixClient) -> str:
    name = "UNIFRANZ API ReadOnly"
    existing = client.call("role.get", {"filter": {"name": [name]}})
    if existing:
        return existing[0]["roleid"]

    res = client.call(
        "role.create",
        {
            "name": name,
            "type": 1,  # User role
            "rules": {
                "ui.default_access": 0,
                "services.read.mode": 1,
                "services.write.mode": 0,
                "api.access": 1,
                "api.mode": 0,
                "actions.default_access": 0,
            },
        },
    )
    print(f"[+] Rol de minimo privilegio creado: {name}")
    return res["roleids"][0]


def ensure_api_usergroup(client: ZabbixClient) -> str:
    name = "UNIFRANZ API Readers"
    existing = client.call("usergroup.get", {"filter": {"name": [name]}})
    groups = client.call(
        "hostgroup.get",
        {
            "output": ["groupid", "name"],
            "search": {"name": "UNIFRANZ/"},
            "startSearch": True,
        },
    )
    rights = [{"id": g["groupid"], "permission": 2} for g in groups]  # 2 = Read-only
    if existing:
        usrgrpid = existing[0]["usrgrpid"]
        client.call("usergroup.update", {"usrgrpid": usrgrpid, "hostgroup_rights": rights})
        print(f"[OK] Permisos de '{name}' sincronizados con {len(rights)} grupos UNIFRANZ/*.")
        return usrgrpid

    res = client.call(
        "usergroup.create",
        {
            "name": name,
            "hostgroup_rights": rights,
        },
    )
    print(f"[+] UserGroup creado: {name}")
    return res["usrgrpids"][0]


def ensure_api_user(
    client: ZabbixClient, username: str, password: str, roleid: str, usrgrpid: str
) -> str:
    existing = client.call("user.get", {"filter": {"username": [username]}})
    if existing:
        return existing[0]["userid"]

    res = client.call(
        "user.create",
        {
            "username": username,
            "passwd": password,
            "roleid": roleid,
            "usrgrps": [{"usrgrpid": usrgrpid}],
            "name": "Servicio",
            "surname": "Observabilidad",
        },
    )
    print(f"[+] Usuario API de solo lectura creado: {username}")
    return res["userids"][0]


def ensure_webhook_mediatype(client: ZabbixClient, webhook_secret: str) -> str:
    name = "UNIFRANZ Discord Gateway"
    existing = client.call("mediatype.get", {"filter": {"name": [name]}})
    params_list = [
        {"name": "webhook_url", "value": "http://gateway-api:8000/api/v1/webhooks/zabbix"},
        {"name": "webhook_secret", "value": webhook_secret},
        {"name": "event_id", "value": "{EVENT.ID}"},
        {"name": "event_name", "value": "{EVENT.NAME}"},
        {"name": "event_value", "value": "{EVENT.VALUE}"},
        {"name": "event_nseverity", "value": "{EVENT.NSEVERITY}"},
        {"name": "host_name", "value": "{HOST.HOST}"},
        {"name": "event_time", "value": "{EVENT.DATE} {EVENT.TIME}"},
        {"name": "event_duration", "value": "{EVENT.DURATION}"},
        {"name": "event_tags", "value": "{EVENT.TAGS}"},
    ]
    message_templates = [
        {
            "eventsource": 0,
            "recovery": 0,
            "subject": "Problema: {EVENT.NAME}",
            "message": "{EVENT.NAME} en {HOST.HOST}",
        },
        {
            "eventsource": 0,
            "recovery": 1,
            "subject": "Resuelto: {EVENT.NAME}",
            "message": "Resuelto {EVENT.NAME} en {HOST.HOST} (duracion: {EVENT.DURATION})",
        },
    ]

    if existing:
        mid = existing[0]["mediatypeid"]
        client.call(
            "mediatype.update",
            {
                "mediatypeid": mid,
                "status": 0,
                "script": WEBHOOK_JS_SCRIPT,
                "parameters": params_list,
                "message_templates": message_templates,
            },
        )
        print(f"[OK] Media Type actualizado: {name} (mediatypeid={mid})")
        return mid

    res = client.call(
        "mediatype.create",
        {
            "name": name,
            "type": 4,  # Webhook
            "status": 0,  # Enabled
            "script": WEBHOOK_JS_SCRIPT,
            "timeout": "15s",
            "process_tags": 0,
            "show_event_menu": 0,
            "parameters": params_list,
            "message_templates": message_templates,
            "description": "Envia alertas en tiempo real hacia FastAPI Gateway para enrutamiento Discord.",
        },
    )
    mid = res["mediatypeids"][0]
    print(f"[+] Media Type Webhook creado: {name} (mediatypeid={mid})")
    return mid


def ensure_admin_media(client: ZabbixClient, mediatypeid: str) -> str:
    admins = client.call(
        "user.get",
        {"filter": {"username": [ZABBIX_USER]}, "selectMedias": "extend"},
    )
    admin = admins[0]
    userid = admin["userid"]
    existing_medias = admin.get("medias", [])
    for m in existing_medias:
        if str(m["mediatypeid"]) == str(mediatypeid):
            return userid

    updated_medias = [
        {
            "mediatypeid": m["mediatypeid"],
            "sendto": m["sendto"],
            "active": m["active"],
            "severity": m["severity"],
            "period": m["period"],
        }
        for m in existing_medias
    ]
    updated_medias.append(
        {
            "mediatypeid": mediatypeid,
            "sendto": "unifranz-discord-gateway",
            "active": 0,
            "severity": 63,  # Todas las severidades
            "period": "1-7,00:00-24:00",
        }
    )
    client.call("user.update", {"userid": userid, "medias": updated_medias})
    print(f"[+] Media Type asignado al usuario {ZABBIX_USER}")
    return userid


def ensure_trigger_action(
    client: ZabbixClient, mediatypeid: str, admin_userid: str
) -> None:
    name = "UNIFRANZ - Notificar Alertas a Discord Gateway"
    existing = client.call("action.get", {"filter": {"name": [name]}})
    if existing:
        print(f"[OK] Trigger Action ya existe: {name}")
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
        "action.create",
        {
            "name": name,
            "eventsource": 0,  # Trigger
            "status": 0,
            "esc_period": "60s",
            "filter": {
                "evaltype": 2,  # OR entre grupos UNIFRANZ/*
                "conditions": conditions,
            },
            "operations": [
                {
                    "operationtype": 0,
                    "esc_step_from": 1,
                    "esc_step_to": 1,
                    "opmessage_usr": [{"userid": admin_userid}],
                    "opmessage": {"default_msg": 1, "mediatypeid": mediatypeid},
                }
            ],
            "recovery_operations": [
                {
                    "operationtype": 11,  # Notify all involved
                    "opmessage": {"default_msg": 1},
                }
            ],
        },
    )
    print(f"[+] Trigger Action creada: {name}")


def main() -> int:
    repo_root = Path(__file__).resolve().parents[2]
    env_file = load_dotenv_file(repo_root / ".env")

    api_url = os.getenv("ZABBIX_API_URL", ZABBIX_API_URL)
    api_user = os.getenv("ZABBIX_API_USER", env_file.get("ZABBIX_API_USER", "api_readonly"))
    api_pass = os.getenv(
        "ZABBIX_API_PASSWORD", env_file.get("ZABBIX_API_PASSWORD", "UnifranzApi2026!")
    )
    webhook_secret = os.getenv(
        "WEBHOOK_SHARED_SECRET",
        env_file.get("WEBHOOK_SHARED_SECRET", "UnifranzWebhookSecret2026!"),
    )

    client = ZabbixClient(api_url)
    client.login(ZABBIX_USER, ZABBIX_PASSWORD)
    try:
        roleid = ensure_readonly_role(client)
        usrgrpid = ensure_api_usergroup(client)
        ensure_api_user(client, api_user, api_pass, roleid, usrgrpid)
        mediatypeid = ensure_webhook_mediatype(client, webhook_secret)
        admin_userid = ensure_admin_media(client, mediatypeid)
        ensure_trigger_action(client, mediatypeid, admin_userid)
        print("Aprovisionamiento Fase 3 completado con exito.")
        return 0
    finally:
        client.logout()


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except ZabbixAPIError as exc:
        print(f"ERROR Zabbix API: {exc}", file=sys.stderr)
        raise SystemExit(1)
