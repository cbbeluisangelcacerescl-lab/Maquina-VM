"""Rutas HTTP del microservicio Gateway UNIFRANZ."""

from __future__ import annotations

import hmac
import json
from typing import Literal

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, Response

from app.core.config import Settings, get_settings
from app.services.discord_router import (
    ZabbixWebhookPayload,
    dispatch_zabbix_alert,
    read_audit_history,
)
from app.services.sla_reports import ReportType, build_report_csv, build_report_pdf
from app.services.status_cache import StatusCacheService

router = APIRouter()


def get_cache_service(request: Request) -> StatusCacheService:
    return request.app.state.status_cache


def verify_webhook_secret(
    x_webhook_secret: str | None = Header(default=None),
    settings: Settings = Depends(get_settings),
) -> None:
    expected = settings.webhook_shared_secret
    if not x_webhook_secret or not hmac.compare_digest(x_webhook_secret, expected):
        raise HTTPException(status_code=401, detail="Webhook secret invalido")


@router.get("/health")
async def healthcheck(cache: StatusCacheService = Depends(get_cache_service)) -> dict:
    redis_ok = await cache.ping_redis()
    return {
        "status": "ok" if redis_ok else "degraded",
        "service": "unifranz-gateway-api",
        "redis": "connected" if redis_ok else "unavailable",
    }


@router.get("/api/v1/public/status")
async def public_status(cache: StatusCacheService = Depends(get_cache_service)) -> dict:
    """Endpoint BFF cacheado consumido por el Portal Publico de Estado UNIFRANZ."""
    try:
        return await cache.get_cached_status()
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail=f"No se pudo obtener el estado desde Zabbix: {exc}",
        ) from exc


@router.post("/api/v1/webhooks/zabbix", dependencies=[Depends(verify_webhook_secret)])
async def receive_zabbix_webhook(
    payload: ZabbixWebhookPayload,
    request: Request,
    settings: Settings = Depends(get_settings),
    cache: StatusCacheService = Depends(get_cache_service),
) -> dict:
    """Recibe eventos desde Zabbix Media Type, enruta a Discord y refresca cache."""
    record = await dispatch_zabbix_alert(payload, settings)
    try:
        await cache.refresh_once()
    except Exception:
        pass
    return {"accepted": True, "record": record}


@router.get("/api/v1/webhooks/history")
async def webhook_history(
    limit: int = Query(default=30, ge=1, le=200),
    settings: Settings = Depends(get_settings),
) -> dict:
    return {"items": read_audit_history(settings.gateway_data_dir, limit=limit)}


@router.get("/api/v1/reports/sla")
async def generate_enterprise_report(
    format: Literal["json", "csv", "pdf"] = Query(default="pdf"),
    report_type: ReportType = Query(default="executive_sla"),
    period: Literal["24h", "7d", "30d", "90d"] = Query(default="30d"),
    sede: str = Query(default="all"),
    area: str = Query(default="all"),
    settings: Settings = Depends(get_settings),
    cache: StatusCacheService = Depends(get_cache_service),
) -> Response:
    """Genera reportes empresariales (SLA Ejecutivo, Incidentes/MTTR o Salud/SSL) en PDF, CSV o JSON."""
    try:
        report_data = await cache.zabbix.fetch_enterprise_report_data(
            period=period, sede=sede, area=area
        )
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail=f"No se pudo consultar Zabbix para generar el reporte: {exc}",
        ) from exc

    filename_base = f"unifranz-{report_type}-{period}"

    if format == "json":
        return Response(
            content=json.dumps(report_data, ensure_ascii=False, indent=2),
            media_type="application/json",
        )

    if format == "csv":
        csv_bytes = build_report_csv(report_data, report_type=report_type)
        return Response(
            content=csv_bytes,
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{filename_base}.csv"'},
        )

    pdf_bytes = build_report_pdf(report_data, report_type=report_type, tz_name=settings.tz)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename_base}.pdf"'},
    )
