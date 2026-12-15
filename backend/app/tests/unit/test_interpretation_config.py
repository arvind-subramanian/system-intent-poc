import pytest

from app.services.interpretation_config import (
    ProviderConfigError,
    ProviderConfigIn,
    get_provider_config,
    get_public_config,
    reset_runtime_config,
    set_provider_config,
)
from app.services.interpretation_provider import HttpInterpretationProvider, get_interpretation_provider


@pytest.fixture(autouse=True)
def clear_runtime_config():
    reset_runtime_config()
    yield
    reset_runtime_config()


def test_public_config_never_exposes_api_key(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("INTERPRETATION_API_KEY", "secret-key-123")
    public = get_public_config()
    dumped = public.model_dump()
    assert "secret-key-123" not in str(dumped)
    assert public.api_key_configured is True
    assert "api_key" not in dumped


def test_env_fallback_when_no_runtime_override(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("INTERPRETATION_PROVIDER", "openrouter")
    monkeypatch.setenv("INTERPRETATION_MODEL", "test-model")
    monkeypatch.setenv("INTERPRETATION_BASE_URL", "https://example.com/v1")
    monkeypatch.setenv("INTERPRETATION_API_KEY", "env-key")
    cfg = get_provider_config()
    assert cfg.provider == "openrouter"
    assert cfg.model == "test-model"
    assert cfg.base_url == "https://example.com/v1"
    assert cfg.api_key == "env-key"


def test_set_runtime_config():
    set_provider_config(
        ProviderConfigIn(
            provider="openai",
            model="gpt-4o",
            base_url="https://api.openai.com/v1",
            api_key="runtime-key",
            timeout_seconds=45,
        )
    )
    cfg = get_provider_config()
    assert cfg.model == "gpt-4o"
    assert cfg.api_key == "runtime-key"
    assert cfg.timeout_seconds == 45


def test_post_without_api_key_preserves_prior_key():
    set_provider_config(
        ProviderConfigIn(
            provider="openai",
            model="gpt-4o-mini",
            base_url="https://api.openai.com/v1",
            api_key="keep-me",
        )
    )
    set_provider_config(
        ProviderConfigIn(
            provider="openai",
            model="gpt-4o",
            base_url="https://api.openai.com/v1",
        )
    )
    cfg = get_provider_config()
    assert cfg.api_key == "keep-me"
    assert cfg.model == "gpt-4o"


def test_rejects_unknown_provider():
    with pytest.raises(ProviderConfigError, match="Unsupported provider"):
        set_provider_config(
            ProviderConfigIn(
                provider="anthropic",
                model="claude",
                base_url="https://api.anthropic.com",
            )
        )


def test_custom_requires_base_url():
    with pytest.raises(ProviderConfigError, match="base_url"):
        set_provider_config(
            ProviderConfigIn(
                provider="custom",
                model="local-model",
                base_url="",
            )
        )


def test_get_interpretation_provider_uses_runtime_config():
    set_provider_config(
        ProviderConfigIn(
            provider="openai",
            model="gpt-4o-mini",
            base_url="https://api.openai.com/v1",
            api_key="test-key",
            timeout_seconds=30,
        )
    )
    provider = get_interpretation_provider()
    assert isinstance(provider, HttpInterpretationProvider)
    assert provider._model == "gpt-4o-mini"
    assert provider._api_key == "test-key"
