"""Optional local Ollama AI provider.

Never automatically downloads models and is strictly optional due to the
8 GB RAM hardware constraint.
"""

from __future__ import annotations

from typing import Any
import httpx

from providers.ai.base import (
    AIProvider,
    AIProviderError,
    AIProviderStatus,
    AIResponse,
    AITimeoutError,
    AIUsage,
)

OLLAMA_RECOMMENDED_SMALL_MODELS = [
    "llama3.2:3b",
    "qwen2.5:3b",
    "phi3:mini",
]


class OllamaAIProvider(AIProvider):
    """Optional local Ollama HTTP API adapter."""

    provider_id = "ollama"
    display_name = "Ollama (Optional Local)"
    tier = "local_optional"
    requires_api_key = False

    def __init__(
        self,
        base_url: str = "http://127.0.0.1:11434",
        model: str = "llama3.2:3b",
        enabled: bool = False,
        timeout_seconds: float = 60.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model.strip() or OLLAMA_RECOMMENDED_SMALL_MODELS[0]
        self.enabled = enabled
        self.timeout_seconds = timeout_seconds
        self._transport = transport

    def get_status(self) -> AIProviderStatus:
        return AIProviderStatus(
            id=self.provider_id,
            name=self.display_name,
            tier=self.tier,
            available=self.enabled,
            configured=self.enabled,
            requires_api_key=False,
            has_api_key=False,
            default_model=self.model,
            available_models=OLLAMA_RECOMMENDED_SMALL_MODELS,
            base_url=self.base_url,
            reason=(
                f"Configured for local Ollama at {self.base_url}."
                if self.enabled
                else "Optional local provider (enable in AI Provider Manager if Ollama is running)."
            ),
            limitations=(
                "8 GB RAM machines should only run small quantized models (e.g. 3B). "
                "ReelForge AI never auto-downloads models."
            ),
        )

    async def test_connection(self) -> dict[str, Any]:
        try:
            async with httpx.AsyncClient(timeout=5.0, transport=self._transport) as client:
                resp = await client.get(f"{self.base_url}/api/tags")
                if resp.status_code >= 400:
                    return {
                        "ok": False,
                        "provider": self.provider_id,
                        "message": f"Ollama returned HTTP {resp.status_code}.",
                    }
                models = [m.get("name") for m in resp.json().get("models", []) if m.get("name")]
                return {
                    "ok": True,
                    "provider": self.provider_id,
                    "models_found": models,
                    "message": (
                        f"Connected to Ollama ({len(models)} local model(s) found)."
                        if models
                        else "Connected to Ollama, but no local models are pulled yet."
                    ),
                }
        except httpx.HTTPError as exc:
            return {
                "ok": False,
                "provider": self.provider_id,
                "message": f"Unable to reach Ollama at {self.base_url}: {exc}",
            }

    async def generate(
        self,
        prompt: str,
        system_prompt: str = "",
        model: str | None = None,
        temperature: float = 0.7,
        max_tokens: int = 2048,
    ) -> AIResponse:
        target_model = (model or self.model).strip()
        payload: dict[str, Any] = {
            "model": target_model,
            "prompt": prompt,
            "stream": False,
            "options": {"temperature": temperature, "num_predict": max_tokens},
        }
        if system_prompt.strip():
            payload["system"] = system_prompt.strip()

        try:
            async with httpx.AsyncClient(
                timeout=self.timeout_seconds,
                transport=self._transport,
            ) as client:
                resp = await client.post(f"{self.base_url}/api/generate", json=payload)
        except httpx.TimeoutException as exc:
            raise AITimeoutError(self.provider_id, "Ollama generation timed out.") from exc
        except httpx.HTTPError as exc:
            raise AIProviderError(self.provider_id, f"Ollama connection error: {exc}") from exc

        if resp.status_code >= 400:
            raise AIProviderError(
                self.provider_id,
                f"Ollama error ({resp.status_code}): {resp.text[:240]}",
                status_code=resp.status_code,
            )

        data = resp.json()
        text = (data.get("response") or "").strip()
        if not text:
            raise AIProviderError(self.provider_id, "Ollama returned an empty response.")

        return AIResponse(
            text=text,
            provider_id=self.provider_id,
            model=target_model,
            usage=AIUsage(
                prompt_tokens=data.get("prompt_eval_count"),
                completion_tokens=data.get("eval_count"),
                note="Local execution (no API billing).",
            ),
        )
