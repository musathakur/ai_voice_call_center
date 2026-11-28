from __future__ import annotations

from typing import Literal
from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    app_env: Literal["development", "staging", "production"] = "development"
    timezone: str = "Asia/Dhaka"
    sip_hmac_secret: SecretStr = SecretStr("local-sip-secret")
    ihms_webhook_secret: SecretStr = SecretStr("local-ihms-secret")
    phone_hash_pepper: SecretStr = SecretStr("local-phone-pepper")
    phi_encryption_key: SecretStr = SecretStr("local-phi-key")
    admin_jwt_secret: SecretStr = SecretStr("local-admin-secret")
    ihms_integration_mode: Literal["rest", "db_view", "hybrid"] = "rest"
    # Production REST/DB integration reads these values from .env; never place
    # provider keys or hospital credentials in source control or the dashboard.
    ihms_base_url: str | None = None
    ihms_database_url: SecretStr | None = None
    allow_async_booking: bool = False
    trusted_proxy_cidrs: list[str] = Field(default_factory=list)
    concurrent_call_cap: int = Field(30, ge=1, le=500)
    max_chars_per_call: int = Field(2500, ge=200, le=20000)
    max_tool_calls_per_call: int = Field(8, ge=1, le=32)
    daily_character_budget_cap: int = Field(100_000, ge=1000)
    drain_timeout_sec: int = Field(120, ge=10, le=600)

    @model_validator(mode="after")
    def validate_dependencies(self) -> "Settings":
        if self.ihms_integration_mode in ("rest", "hybrid") and self.app_env == "production" and not self.ihms_base_url:
            raise ValueError("ihms_base_url required in production rest/hybrid mode")
        if self.ihms_integration_mode == "db_view" and not self.allow_async_booking:
            raise ValueError("db_view requires allow_async_booking=true")
        return self
