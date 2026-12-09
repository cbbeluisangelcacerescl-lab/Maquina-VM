"""Capa BFF en Redis para proteger Zabbix de picos de trafico en el Portal Publico."""

from __future__ import annotations

import asyncio
import json
import logging
from typing import Any

import redis.asyncio as aioredis

from app.clients.zabbix import AsyncZabbixClient
from app.core.config import Settings

logger = logging.getLogger("unifranz.cache")

PUBLIC_STATUS_KEY = "unifranz:public_status:v1"


class StatusCacheService:
    """Mantiene en Redis una instantanea actualizada del estado academico UNIFRANZ."""

    def __init__(self, settings: Settings, zabbix_client: AsyncZabbixClient) -> None:
        self.settings = settings
        self.zabbix = zabbix_client
        self.redis = aioredis.Redis(
            host=settings.redis_host,
            port=settings.redis_port,
            password=settings.redis_password or None,
            decode_responses=True,
        )
        self._task: asyncio.Task[None] | None = None
        self._stop_event = asyncio.Event()

    async def refresh_once(self) -> dict[str, Any]:
        snapshot = await self.zabbix.fetch_public_snapshot()
        await self.redis.set(
            PUBLIC_STATUS_KEY,
            json.dumps(snapshot, ensure_ascii=False),
            ex=max(60, self.settings.public_status_cache_ttl_seconds * 4),
        )
        return snapshot

    async def get_cached_status(self) -> dict[str, Any]:
        try:
            raw = await self.redis.get(PUBLIC_STATUS_KEY)
            if raw:
                data = json.loads(raw)
                data["cache_hit"] = True
                return data
        except Exception as exc:
            logger.warning("No se pudo leer Redis (%s); consultando Zabbix directo.", exc)

        snapshot = await self.refresh_once()
        snapshot["cache_hit"] = False
        return snapshot

    async def ping_redis(self) -> bool:
        try:
            return bool(await self.redis.ping())
        except Exception:
            return False

    async def _worker_loop(self) -> None:
        interval = max(10, self.settings.public_status_cache_ttl_seconds)
        while not self._stop_event.is_set():
            try:
                await self.refresh_once()
            except Exception as exc:
                logger.warning("Error actualizando cache de Zabbix: %s", exc)
            try:
                await asyncio.wait_for(self._stop_event.wait(), timeout=interval)
            except asyncio.TimeoutError:
                continue

    def start_background_worker(self) -> None:
        if self._task is None or self._task.done():
            self._stop_event.clear()
            self._task = asyncio.create_task(self._worker_loop())

    async def close(self) -> None:
        self._stop_event.set()
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        await self.redis.aclose()
