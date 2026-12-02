"""Optional OpenAI and OpenAI-compatible API provider."""

from __future__ import annotations

from typing import Any
import httpx

from providers.ai.base import (
    AIProvider,
    AIProviderError,
    AIProviderStatus,
    AIRateLimitError,
    AIResponse,
    AITimeoutError,
    AIUsage,
)

OPENAI_MODELS = [
    "gpt-4o-mini",
    "gpt-4.1-mini",
    "gpt-4o",
]


class OpenAICompatibleProvider(AIProvider):
    """Optional paid OpenAI or OpenAI-compatible `/v1/chat/completions` adapter."""

    provider_id = "openai_compatible"
    display_name = "OpenAI / Compatible API (Optional Paid)"
    tier = "paid"
    requires_api_key = True

    def __init__(
        self,
        api_key: str = "",
        base_url: str = "https://api.openai.com/v1",
        model: str = "gpt-4o-mini",
        timeout_seconds: float = 45.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.api_key = api_key.strip()
        self.base_url = (base_url or "https://api.openai.com/v1").rstrip("/")
        self.model = model.strip() or OPENAI_MODELS[0]
        self.timeout_seconds = timeout_seconds
        self._transport = transport

    def get_status(self) -> AIProviderStatus:
        configured = bool(self.api_key)
        return AIProviderStatus(
            id=self.provider_id,
            name=self.display_name,
            tier=self.tier,
            available=configured,
            configured=configured,
            requires_api_key=True,
            has_api_key=configured,
            default_model=self.model,
            available_models=OPENAI_MODELS,
            base_url=self.base_url,
            reason=(
                "Configured with API key."
                if configured
                else "Optional paid provider; API key is not configured."
            ),
            limitations="Usage is billed by your configured provider according to their pricing.",
        )

    async def test_connection(self) -> dict[str, Any]:
        if not self.api_key:
            return {"ok": False, "provider": self.provider_id, "message": "API key is not configured."}
        try:
            resp = await self.generate(
                prompt="Reply with: OK",
                max_tokens=8,
                temperature=0.0,
            )
            return {
                "ok": True,
                "provider": self.provider_id,
                "model": resp.model,
                "message": "Connected to OpenAI-compatible endpoint.",
            }
        except AIProviderError as exc:
            return {"ok": False, "provider": self.provider_id, "message": str(exc)}

    async def generate(
        self,
        prompt: str,
        system_prompt: str = "",
        model: str | None = None,
        temperature: float = 0.7,
        max_tokens: int = 2048,
    ) -> AIResponse:
        if not self.api_key:
            raise AIProviderError(self.provider_id, "API key is not configured.")

        target_model = (model or self.model).strip()
        messages = []
        if system_prompt.strip():
            messages.append({"role": "system", "content": system_prompt.strip()})
        messages.append({"role": "user", "content": prompt})

        try:
            async with httpx.AsyncClient(
                timeout=self.timeout_seconds,
                transport=self._transport,
            ) as client:
                resp = await client.post(
                    f"{self.base_url}/chat/completions",
                    headers={"Authorization": f"Bearer {self.api_key}"},
                    json={
                        "model": target_model,
                        "messages": messages,
                        "temperature": temperature,
                        "max_tokens": max_tokens,
                    },
                )
        except httpx.TimeoutException as exc:
            raise AITimeoutError(self.provider_id, "OpenAI-compatible request timed out.") from exc
        except httpx.HTTPError as exc:
            raise AIProviderError(self.provider_id, f"Network error: {exc}") from exc

        if resp.status_code == 429:
            raise AIRateLimitError(
                self.provider_id,
                "Provider rate limit or quota exceeded (HTTP 429).",
                status_code=429,
            )
        if resp.status_code >= 400:
            raise AIProviderError(
                self.provider_id,
                f"Provider error ({resp.status_code}): {resp.text[:240]}",
                status_code=resp.status_code,
            )

        data = resp.json()
        choices = data.get("choices") or []
        text = (choices[0].get("message", {}).get("content", "") if choices else "").strip()
        if not text:
            raise AIProviderError(self.provider_id, "Provider returned an empty response.")

        usage_raw = data.get("usage") or {}
        usage = AIUsage(
            prompt_tokens=usage_raw.get("prompt_tokens"),
            completion_tokens=usage_raw.get("completion_tokens"),
            total_tokens=usage_raw.get("total_tokens"),
            note="Token count reported by provider; exact cost depends on your plan.",
        )
        return AIResponse(
            text=text,
            provider_id=self.provider_id,
            model=target_model,
            usage=usage,
        )
