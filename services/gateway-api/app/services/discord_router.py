"""Enrutamiento inteligente de alertas Zabbix hacia Discord Webhooks por area y severidad."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import httpx
from pydantic import BaseModel, Field

from app.core.config import Settings

SEVERITY_MAP = {
    0: ("No clasificada", 0x6B7280),
    1: ("Información", 0x3B82F6),
    2: ("Advertencia", 0xF59E0B),
    3: ("Promedio", 0xF37021),
    4: ("Alta", 0xEF4444),
    5: ("Desastre", 0x991B1B),
}

AREA_LABELS = {
    "plataformas": "Sistemas Académicos y Plataformas",
    "redes": "Infraestructura de Redes y Wi-Fi",
    "infraestructura": "Servidores e Infraestructura TI",
}

SEDE_LABELS = {
    "lpz": "La Paz (LPZ)",
    "cbb": "Cochabamba (CBB)",
    "scz": "Santa Cruz (SCZ)",
    "ea": "El Alto (EA)",
    "central": "Núcleo Central",
}


class ZabbixWebhookPayload(BaseModel):
    event_id: str = Field(..., min_length=1)
    event_name: str = Field(..., min_length=1)
    event_status: str = Field(default="PROBLEM")  # PROBLEM | RESOLVED
    severity: int | str = Field(default=3)
    host_name: str = Field(default="desconocido")
    event_time: str = Field(default="")
    duration: str = Field(default="")
    tags: dict[str, str] | list[dict[str, str]] | str = Field(default_factory=dict)
    area: str = Field(default="")
    sede: str = Field(default="")
    servicio: str = Field(default="")

    def parsed_severity(self) -> int:
        if isinstance(self.severity, int):
            return self.severity
        raw = str(self.severity).strip().lower()
        name_to_num = {
            "not classified": 0,
            "information": 1,
            "warning": 2,
            "average": 3,
            "high": 4,
            "disaster": 5,
        }
        if raw.isdigit():
            return int(raw)
        return name_to_num.get(raw, 3)

    def parsed_tags(self) -> dict[str, str]:
        result: dict[str, str] = {}
        if isinstance(self.tags, dict):
            result.update({str(k).lower(): str(v).lower() for k, v in self.tags.items()})
        elif isinstance(self.tags, list):
            for item in self.tags:
                if "tag" in item:
                    result[str(item["tag"]).lower()] = str(item.get("value", "")).lower()
        elif isinstance(self.tags, str) and self.tags.strip():
            # Soporta formato Zabbix {EVENT.TAGS}: "sede:lpz, area:plataformas"
            for pair in self.tags.split(","):
                if ":" in pair:
                    k, v = pair.split(":", 1)
                    result[k.strip().lower()] = v.strip().lower()
        if self.area:
            result["area"] = self.area.lower()
        if self.sede:
            result["sede"] = self.sede.lower()
        if self.servicio:
            result["servicio"] = self.servicio.lower()
        return result


def resolve_discord_targets(
    settings: Settings, area: str, severity: int
) -> list[tuple[str, str]]:
    """Retorna lista deduplicada de (canal_logico, webhook_url) segun area y criticidad."""
    candidates: list[tuple[str, str]] = []

    if area == "redes" and settings.discord_webhook_redes:
        candidates.append(("redes", settings.discord_webhook_redes))
    elif area == "plataformas" and settings.discord_webhook_plataformas:
        candidates.append(("plataformas", settings.discord_webhook_plataformas))
    elif settings.discord_webhook_plataformas:
        candidates.append(("plataformas", settings.discord_webhook_plataformas))

    if severity >= 4 and settings.discord_webhook_criticos:
        candidates.append(("criticos", settings.discord_webhook_criticos))

    seen_urls: set[str] = set()
    unique: list[tuple[str, str]] = []
    for channel, url in candidates:
        cleaned = url.strip()
        if cleaned and cleaned not in seen_urls:
            seen_urls.add(cleaned)
            unique.append((channel, cleaned))
    return unique


def build_discord_embed(
    payload: ZabbixWebhookPayload, settings: Settings
) -> dict[str, Any]:
    tags = payload.parsed_tags()
    sev = payload.parsed_severity()
    sev_label, sev_color = SEVERITY_MAP.get(sev, ("Desconocida", 0xF37021))
    is_resolved = payload.event_status.strip().upper() in ("RESOLVED", "OK", "RECOVERY")

    area = tags.get("area", "infraestructura")
    sede = tags.get("sede", "central")
    servicio = tags.get("servicio", payload.host_name)

    if is_resolved:
        title_prefix = "✅ [RESUELTO]"
        color = 0x16A34A
    elif sev <= 1:
        title_prefix = "ℹ️ [AVISO]"
        color = sev_color
    elif sev == 2:
        title_prefix = "⚠️ [ADVERTENCIA]"
        color = sev_color
    else:
        title_prefix = "🚨 [INCIDENTE]"
        color = sev_color

    fields = [
        {"name": "Servicio", "value": f"`{servicio}`", "inline": True},
        {"name": "Sede", "value": SEDE_LABELS.get(sede, sede.upper()), "inline": True},
        {"name": "Área", "value": AREA_LABELS.get(area, area.title()), "inline": True},
        {"name": "Host", "value": f"`{payload.host_name}`", "inline": True},
        {"name": "Severidad", "value": sev_label, "inline": True},
    ]
    if is_resolved and payload.duration:
        fields.append({"name": "Duración", "value": payload.duration, "inline": True})

    return {
        "username": "UNIFRANZ Observabilidad TI",
        "content": "@here Incidente crítico detectado en UNIFRANZ" if (not is_resolved and sev >= 4) else None,
        "embeds": [
            {
                "title": f"{title_prefix} {payload.event_name}",
                "url": f"{settings.zabbix_ui_external_url}/zabbix.php?action=unifranz.overview",
                "color": color,
                "fields": fields,
                "footer": {
                    "text": f"UNIFRANZ TI · Evento #{payload.event_id} · Basado en Zabbix 7.0 LTS"
                },
                "timestamp": datetime.now(ZoneInfo(settings.tz)).isoformat(),
            }
        ],
    }


def _append_audit_record(data_dir: Path, record: dict[str, Any]) -> None:
    data_dir.mkdir(parents=True, exist_ok=True)
    audit_file = data_dir / "alert_history.jsonl"
    with audit_file.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, ensure_ascii=False) + "\n")


def read_audit_history(data_dir: Path, limit: int = 50) -> list[dict[str, Any]]:
    audit_file = data_dir / "alert_history.jsonl"
    if not audit_file.exists():
        return []
    lines = audit_file.read_text(encoding="utf-8").splitlines()
    items = [json.loads(line) for line in lines[-limit:] if line.strip()]
    items.reverse()
    return items


async def dispatch_zabbix_alert(
    payload: ZabbixWebhookPayload,
    settings: Settings,
    http_client: httpx.AsyncClient | None = None,
) -> dict[str, Any]:
    """Construye el Embed, envia a los canales Discord configurados y registra bitacora."""
    tags = payload.parsed_tags()
    sev = payload.parsed_severity()
    area = tags.get("area", "infraestructura")
    targets = resolve_discord_targets(settings, area=area, severity=sev)
    discord_body = build_discord_embed(payload, settings)

    # Eliminar content=None para cumplir estrictamente esquema Discord Webhook
    if discord_body.get("content") is None:
        discord_body.pop("content", None)

    deliveries: list[dict[str, Any]] = []
    if targets:
        owns_client = http_client is None
        client = http_client or httpx.AsyncClient(timeout=10.0)
        try:
            for channel, url in targets:
                try:
                    resp = await client.post(url, json=discord_body)
                    deliveries.append(
                        {
                            "channel": channel,
                            "status": "sent" if resp.is_success else "error",
                            "http_status": resp.status_code,
                        }
                    )
                except httpx.HTTPError as exc:
                    deliveries.append(
                        {
                            "channel": channel,
                            "status": "error",
                            "detail": str(exc),
                        }
                    )
        finally:
            if owns_client:
                await client.aclose()
    else:
        deliveries.append(
            {
                "channel": area,
                "status": "dry_run",
                "detail": "Sin webhook Discord configurado en .env para esta area",
            }
        )

    record = {
        "timestamp": datetime.now(ZoneInfo(settings.tz)).isoformat(),
        "event_id": payload.event_id,
        "event_name": payload.event_name,
        "event_status": payload.event_status,
        "severity": sev,
        "host_name": payload.host_name,
        "tags": tags,
        "deliveries": deliveries,
    }
    _append_audit_record(settings.gateway_data_dir, record)
    return record
