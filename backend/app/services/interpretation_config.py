"""Runtime AI provider configuration (in-memory; env fallback)."""

from __future__ import annotations

import os
from dataclasses import dataclass

from pydantic import BaseModel, Field

PROVIDER_PRESETS: dict[str, str] = {
    "openai": "https://api.openai.com/v1",
    "openrouter": "https://openrouter.ai/api/v1",
}

ALLOWED_PROVIDERS = frozenset({"openai", "openrouter", "custom"})

MIN_TIMEOUT_SECONDS = 5.0
MAX_TIMEOUT_SECONDS = 300.0


class ProviderConfigError(Exception):
    """Raised when provider configuration is invalid."""


@dataclass
class ProviderConfig:
    provider: str
    model: str
    base_url: str
    api_key: str | None
    timeout_seconds: float


class PublicProviderConfig(BaseModel):
    provider: str
    model: str
    base_url: str
    timeout_seconds: float
    api_key_configured: bool


class ProviderConfigIn(BaseModel):
    provider: str
    model: str = Field(min_length=1)
    base_url: str = ""
    api_key: str | None = None
    timeout_seconds: float = Field(default=60.0, ge=MIN_TIMEOUT_SECONDS, le=MAX_TIMEOUT_SECONDS)


_runtime_config: ProviderConfig | None = None


def _env_config() -> ProviderConfig:
    provider = os.environ.get("INTERPRETATION_PROVIDER", "openai").lower()
    if provider not in ALLOWED_PROVIDERS:
        provider = "openai"
    base_url = os.environ.get(
        "INTERPRETATION_BASE_URL",
        PROVIDER_PRESETS.get(provider, ""),
    )
    if not base_url and provider in PROVIDER_PRESETS:
        base_url = PROVIDER_PRESETS[provider]
    api_key = os.environ.get("INTERPRETATION_API_KEY") or None
    if api_key == "":
        api_key = None
    return ProviderConfig(
        provider=provider,
        model=os.environ.get("INTERPRETATION_MODEL", "gpt-4o-mini"),
        base_url=base_url.rstrip("/") if base_url else "",
        api_key=api_key,
        timeout_seconds=float(os.environ.get("INTERPRETATION_TIMEOUT_SECONDS", "60")),
    )


def get_provider_config() -> ProviderConfig:
    if _runtime_config is not None:
        return _runtime_config
    return _env_config()


def get_public_config() -> PublicProviderConfig:
    cfg = get_provider_config()
    return PublicProviderConfig(
        provider=cfg.provider,
        model=cfg.model,
        base_url=cfg.base_url,
        timeout_seconds=cfg.timeout_seconds,
        api_key_configured=bool(cfg.api_key),
    )


def set_provider_config(body: ProviderConfigIn) -> PublicProviderConfig:
    global _runtime_config

    provider = body.provider.lower()
    if provider not in ALLOWED_PROVIDERS:
        raise ProviderConfigError(
            f"Unsupported provider {provider!r}. Use openai, openrouter, or custom."
        )

    base_url = body.base_url.strip().rstrip("/")
    if provider == "custom" and not base_url:
        raise ProviderConfigError("Custom provider requires base_url")
    if provider != "custom" and not base_url:
        base_url = PROVIDER_PRESETS[provider].rstrip("/")

    existing = _runtime_config or _env_config()
    api_key = body.api_key.strip() if body.api_key and body.api_key.strip() else None
    if api_key is None:
        api_key = existing.api_key

    _runtime_config = ProviderConfig(
        provider=provider,
        model=body.model.strip(),
        base_url=base_url,
        api_key=api_key,
        timeout_seconds=body.timeout_seconds,
    )
    return get_public_config()


def reset_runtime_config() -> None:
    """Test helper to clear runtime overrides."""
    global _runtime_config
    _runtime_config = None
