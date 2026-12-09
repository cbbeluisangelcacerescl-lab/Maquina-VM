"""Configuracion central del microservicio Gateway UNIFRANZ."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "UNIFRANZ Observability Gateway API"
    tz: str = "America/La_Paz"

    # Zabbix API
    zabbix_api_url: str = "http://zabbix-web:8080/api_jsonrpc.php"
    zabbix_api_user: str = "api_readonly"
    zabbix_api_password: str = "UnifranzApi2026!"
    zabbix_ui_external_url: str = "http://localhost:8081"

    # Redis
    redis_host: str = "redis"
    redis_port: int = 6379
    redis_password: str = ""
    public_status_cache_ttl_seconds: int = 30

    # Seguridad Webhooks
    webhook_shared_secret: str = "CHANGE_ME_hmac_or_bearer_secret"

    # Discord Webhooks por area
    discord_webhook_plataformas: str = ""
    discord_webhook_redes: str = ""
    discord_webhook_criticos: str = ""
    discord_webhook_reportes: str = ""

    # Persistencia local de bitacora
    gateway_data_dir: Path = Path("/app/data")


@lru_cache
def get_settings() -> Settings:
    return Settings()
