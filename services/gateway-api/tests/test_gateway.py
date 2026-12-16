"""Pruebas unitarias y de integracion para el Gateway FastAPI UNIFRANZ."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app
from app.services.discord_router import (
    ZabbixWebhookPayload,
    build_discord_embed,
    resolve_discord_targets,
)
from app.services.sla_reports import build_report_csv, build_report_pdf, build_sla_csv, build_sla_pdf

SAMPLE_ENTERPRISE_DATA = {
    "institution": "UNIFRANZ",
    "sla_name": "SLA Mensual UNIFRANZ (99.5%)",
    "slo_target": 99.5,
    "overall_status": "operational",
    "updated_at": "2026-12-08T13:20:00-04:00",
    "period": "30d",
    "period_label": "Últimos 30 días (Mensual)",
    "filters": {"sede": "all", "area": "all"},
    "services": [
        {
            "service_id": "2",
            "name": "Moodle UNIFRANZ",
            "status": "operational",
            "is_root": False,
            "sli_percent": 99.85,
            "uptime_seconds": 3600,
            "downtime_seconds": 5,
            "error_budget_seconds": 120,
            "slo_target": 99.5,
            "outage_count": 1,
        }
    ],
    "active_incidents": [],
    "kpis": {
        "total_incidents": 2,
        "resolved_incidents": 2,
        "open_incidents": 0,
        "mttr_seconds": 95,
        "mtbf_seconds": 1296000,
    },
    "breakdowns": {
        "by_sede": [("lpz", 2)],
        "by_area": [("plataformas", 1), ("redes", 1)],
        "top_offenders": [("srv-moodle-lpz", 1), ("sw-piso1-lpz", 1)],
    },
    "incidents_history": [
        {
            "event_id": "203",
            "name": "VM Moodle Web caido (Puerto TCP 80 cerrado)",
            "severity": 4,
            "host": "srv-moodle-lpz",
            "sede": "lpz",
            "area": "plataformas",
            "servicio": "moodle",
            "started_at": "2026-12-08 02:00:00",
            "recovered_at": "2026-12-08 02:01:35",
            "duration_seconds": 95,
            "status": "Resuelto",
        }
    ],
    "capacity": {
        "hosts": [{"host": "srv-moodle-lpz", "sede": "lpz", "cpu_pct": 4.2, "mem_pct": 28.5, "disk_pct": 12.1}],
        "latencies": [{"host": "Aula Virtual UNIFRANZ", "check": "HTTPS Login", "sede": "cloud", "latency_ms": 1204.5}],
        "ssl_certs": [{"host": "zabbix-core-node", "subject": "CN=unifranz.edu.bo", "issuer": "Let's Encrypt", "validation": "valid", "expires_at": "2027-02-01", "days_left": 55}],
    },
}


class FakeZabbixClient:
    async def fetch_enterprise_report_data(self, period: str = "30d", sede: str = "all", area: str = "all") -> dict:
        return {**SAMPLE_ENTERPRISE_DATA, "period": period, "filters": {"sede": sede, "area": area}}


class FakeStatusCache:
    def __init__(self, snapshot: dict) -> None:
        self.snapshot = snapshot
        self.refresh_calls = 0
        self.zabbix = FakeZabbixClient()

    async def ping_redis(self) -> bool:
        return True

    async def get_cached_status(self) -> dict:
        return {**self.snapshot, "cache_hit": True}

    async def refresh_once(self) -> dict:
        self.refresh_calls += 1
        return self.snapshot


def test_resolve_discord_targets_routes_by_area_and_severity() -> None:
    settings = Settings(
        discord_webhook_plataformas="https://discord.com/api/webhooks/1/plat",
        discord_webhook_redes="https://discord.com/api/webhooks/2/redes",
        discord_webhook_criticos="https://discord.com/api/webhooks/3/crit",
    )

    redes_warn = resolve_discord_targets(settings, area="redes", severity=2)
    assert redes_warn == [("redes", "https://discord.com/api/webhooks/2/redes")]

    plat_crit = resolve_discord_targets(settings, area="plataformas", severity=4)
    assert plat_crit == [
        ("plataformas", "https://discord.com/api/webhooks/1/plat"),
        ("criticos", "https://discord.com/api/webhooks/3/crit"),
    ]


def test_build_discord_embed_resolved_is_green() -> None:
    settings = Settings()
    payload = ZabbixWebhookPayload(
        event_id="9001",
        event_name="Moodle UNIFRANZ fuera de servicio",
        event_status="RESOLVED",
        severity=4,
        host_name="demo-moodle",
        duration="1m 40s",
        tags="sede:lpz, area:plataformas, servicio:moodle",
    )
    embed_body = build_discord_embed(payload, settings)
    embed = embed_body["embeds"][0]
    assert embed["title"].startswith("✅ [RESUELTO]")
    assert embed["color"] == 0x16A34A
    assert "content" in embed_body and embed_body["content"] is None


def test_enterprise_reports_all_types_pdf_and_csv() -> None:
    assert build_sla_pdf(SAMPLE_ENTERPRISE_DATA).startswith(b"%PDF")
    assert "Moodle UNIFRANZ" in build_sla_csv(SAMPLE_ENTERPRISE_DATA).decode("utf-8-sig")

    for rtype in ("executive_sla", "incidents", "capacity_health"):
        pdf = build_report_pdf(SAMPLE_ENTERPRISE_DATA, report_type=rtype)
        assert pdf.startswith(b"%PDF")
        assert len(pdf) > 800
        csv_text = build_report_csv(SAMPLE_ENTERPRISE_DATA, report_type=rtype).decode("utf-8-sig")
        assert len(csv_text.splitlines()) >= 2


def test_api_endpoints_auth_cache_and_reports(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("WEBHOOK_SHARED_SECRET", "secret-unifranz-test")
    monkeypatch.setenv("GATEWAY_DATA_DIR", str(tmp_path))
    from app.core.config import get_settings

    get_settings.cache_clear()
    app = create_app()
    fake_cache = FakeStatusCache(SAMPLE_ENTERPRISE_DATA)

    with TestClient(app) as client:
        app.state.status_cache = fake_cache

        r_pub = client.get("/api/v1/public/status")
        assert r_pub.status_code == 200
        assert r_pub.json()["cache_hit"] is True

        r_unauth = client.post(
            "/api/v1/webhooks/zabbix",
            json={"event_id": "10", "event_name": "Test"},
            headers={"X-Webhook-Secret": "wrong"},
        )
        assert r_unauth.status_code == 401

        r_ok = client.post(
            "/api/v1/webhooks/zabbix",
            json={
                "event_id": "11",
                "event_name": "Caida Wi-Fi SCZ",
                "event_status": "PROBLEM",
                "severity": 4,
                "host_name": "demo-wifi-snmp",
                "tags": "sede:scz, area:redes, servicio:wifi",
            },
            headers={"X-Webhook-Secret": "secret-unifranz-test"},
        )
        assert r_ok.status_code == 200
        assert r_ok.json()["accepted"] is True
        assert fake_cache.refresh_calls == 1

        for rtype in ("executive_sla", "incidents", "capacity_health"):
            r_pdf = client.get(f"/api/v1/reports/sla?format=pdf&report_type={rtype}&period=7d&sede=lpz")
            assert r_pdf.status_code == 200
            assert r_pdf.headers["content-type"] == "application/pdf"
            assert r_pdf.content.startswith(b"%PDF")

    get_settings.cache_clear()
