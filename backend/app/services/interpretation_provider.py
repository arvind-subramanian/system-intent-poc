"""Provider-agnostic transport for live model interpretation."""

from __future__ import annotations

import json
import logging
from abc import ABC, abstractmethod
from typing import Any

import httpx

logger = logging.getLogger(__name__)


class ProviderError(Exception):
    """Raised when the interpretation provider fails."""


class InterpretationProvider(ABC):
    @abstractmethod
    def complete_json(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        image_bytes: bytes | None = None,
        image_mime: str = "image/png",
    ) -> dict[str, Any]:
        raise NotImplementedError


class MockInterpretationProvider(InterpretationProvider):
    """Returns canned JSON for unit tests."""

    def __init__(self, response: dict[str, Any]) -> None:
        self._response = response

    def complete_json(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        image_bytes: bytes | None = None,
        image_mime: str = "image/png",
    ) -> dict[str, Any]:
        return dict(self._response)


class HttpInterpretationProvider(InterpretationProvider):
    """OpenAI-compatible chat completions with JSON response."""

    def __init__(
        self,
        *,
        api_key: str,
        model: str,
        base_url: str = "https://api.openai.com/v1",
        timeout_seconds: float = 60.0,
    ) -> None:
        self._api_key = api_key
        self._model = model
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout_seconds

    def complete_json(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        image_bytes: bytes | None = None,
        image_mime: str = "image/png",
    ) -> dict[str, Any]:
        import base64

        user_content: list[dict[str, Any]] | str
        if image_bytes:
            b64 = base64.standard_b64encode(image_bytes).decode("ascii")
            user_content = [
                {"type": "text", "text": user_prompt},
                {
                    "type": "image_url",
                    "image_url": {"url": f"data:{image_mime};base64,{b64}"},
                },
            ]
        else:
            user_content = user_prompt

        payload = {
            "model": self._model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_content},
            ],
            "response_format": {"type": "json_object"},
        }
        url = f"{self._base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }
        try:
            with httpx.Client(timeout=self._timeout) as client:
                response = client.post(url, headers=headers, json=payload)
        except httpx.TimeoutException as exc:
            raise ProviderError("Model request timed out") from exc
        except httpx.RequestError as exc:
            raise ProviderError(f"Model request failed: {exc}") from exc

        if response.status_code == 401:
            raise ProviderError("Model authentication failed")
        if response.status_code >= 400:
            raise ProviderError(
                f"Model returned HTTP {response.status_code}: {response.text[:500]}"
            )

        data = response.json()
        try:
            content = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise ProviderError("Unexpected model response shape") from exc

        try:
            return json.loads(content)
        except json.JSONDecodeError as exc:
            raise ProviderError("Model returned invalid JSON") from exc


def get_interpretation_provider() -> InterpretationProvider:
    from app.services.interpretation_config import get_provider_config

    cfg = get_provider_config()

    if not cfg.api_key:
        raise ProviderError(
            "Configure API key in Live AI settings or set INTERPRETATION_API_KEY"
        )

    if cfg.provider in {"openai", "openrouter", "custom", "http"}:
        return HttpInterpretationProvider(
            api_key=cfg.api_key,
            model=cfg.model,
            base_url=cfg.base_url or "https://api.openai.com/v1",
            timeout_seconds=cfg.timeout_seconds,
        )

    raise ProviderError(f"Unsupported INTERPRETATION_PROVIDER={cfg.provider!r}")
