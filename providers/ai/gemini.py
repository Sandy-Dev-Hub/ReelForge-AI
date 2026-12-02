"""Google Gemini API provider (supports free tier via Google AI Studio).

Features:
- Automatic retry up to 3 times on HTTP 503 UNAVAILABLE using exponential
  backoff + jitter, respecting Retry-After headers when provided.
- Dynamic model discovery via `GET /v1beta/models` (cached in memory).
- Optional, user-approved fallback model (never auto-switches to paid models).
- Friendly, categorized errors (auth, quota, overload, timeout, network).
"""

from __future__ import annotations

import asyncio
from email.utils import parsedate_to_datetime
import random
import time
from typing import Any
import httpx

from providers.ai.base import (
    AIAuthError,
    AIProvider,
    AIProviderError,
    AIProviderStatus,
    AIRateLimitError,
    AIResponse,
    AIServerOverloadError,
    AITimeoutError,
    AIUsage,
)

GEMINI_API_BASE = "https://generativelanguage.googleapis.com/v1beta"
GEMINI_MODELS = [
    "gemini-3.5-flash-lite",
    "gemini-3.5-flash",
    "gemini-2.5-flash",
]

# Simple in-memory cache for dynamic model list (ttl = 300s)
_MODEL_CACHE: dict[str, Any] = {"models": None, "expires_at": 0.0}


def _parse_retry_after(header_val: str | None) -> float | None:
    if not header_val:
        return None
    raw = header_val.strip()
    try:
        secs = float(raw)
        return max(0.0, min(30.0, secs))
    except ValueError:
        pass
    try:
        dt = parsedate_to_datetime(raw)
        delta = dt.timestamp() - time.time()
        return max(0.0, min(30.0, delta))
    except (TypeError, ValueError):
        return None


def _extract_gemini_error_message(response: httpx.Response) -> str:
    try:
        payload = response.json()
        msg = payload.get("error", {}).get("message")
        if msg:
            return str(msg).strip()
    except Exception:
        pass
    return response.text.strip()[:200] or f"HTTP {response.status_code}"


class GeminiAIProvider(AIProvider):
    """Google Gemini API adapter (free-tier eligible with rate/quota limits)."""

    provider_id = "gemini"
    display_name = "Google Gemini API"
    tier = "free_tier"
    requires_api_key = True

    def __init__(
        self,
        api_key: str = "",
        model: str = "gemini-3.5-flash-lite",
        fallback_model: str = "",
        allow_fallback: bool = False,
        timeout_seconds: float = 45.0,
        max_retries: int = 3,
        retry_base_delay: float = 1.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.api_key = api_key.strip()
        self.model = model.strip() or GEMINI_MODELS[0]
        self.fallback_model = fallback_model.strip()
        self.allow_fallback = allow_fallback
        self.timeout_seconds = timeout_seconds
        self.max_retries = max(0, min(3, max_retries))
        self.retry_base_delay = max(0.0, retry_base_delay)
        self._transport = transport

    def get_available_models_cached(self) -> list[str]:
        now = time.monotonic()
        if _MODEL_CACHE["models"] and now < _MODEL_CACHE["expires_at"]:
            return list(_MODEL_CACHE["models"])
        return list(GEMINI_MODELS)

    async def fetch_supported_models(self, force_refresh: bool = False) -> list[str]:
        """Fetch generateContent-capable models dynamically from Gemini API."""
        now = time.monotonic()
        if not force_refresh and _MODEL_CACHE["models"] and now < _MODEL_CACHE["expires_at"]:
            return list(_MODEL_CACHE["models"])
        if not self.api_key:
            return list(GEMINI_MODELS)

        try:
            async with httpx.AsyncClient(timeout=6.0, transport=self._transport) as client:
                resp = await client.get(
                    f"{GEMINI_API_BASE}/models",
                    headers={"x-goog-api-key": self.api_key},
                )
            if resp.status_code != 200:
                return list(GEMINI_MODELS)
            data = resp.json()
            discovered: list[str] = []
            for item in data.get("models", []):
                methods = item.get("supportedGenerationMethods") or []
                name = str(item.get("name") or "").removeprefix("models/")
                if (
                    "generateContent" in methods
                    and name
                    and "embedding" not in name.lower()
                    and "aqa" not in name.lower()
                ):
                    discovered.append(name)
            if discovered:
                _MODEL_CACHE["models"] = discovered
                _MODEL_CACHE["expires_at"] = now + 300.0
                return discovered
        except (httpx.HTTPError, ValueError):
            pass

        return list(GEMINI_MODELS)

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
            available_models=self.get_available_models_cached(),
            base_url=GEMINI_API_BASE,
            reason=(
                "Configured with Gemini API key."
                if configured
                else "Gemini API key not configured."
            ),
            limitations=(
                "Free tier is subject to Google AI Studio RPM/RPD quota limits and "
                "temporary high-demand 503 responses; not unlimited."
            ),
        )

    async def test_connection(self) -> dict[str, Any]:
        if not self.api_key:
            return {
                "ok": False,
                "provider": self.provider_id,
                "message": "Gemini API key is not configured.",
            }
        try:
            resp = await self.generate(
                prompt="Reply with the single word: OK",
                max_tokens=16,
                temperature=0.0,
            )
            return {
                "ok": True,
                "provider": self.provider_id,
                "model": resp.model,
                "message": f"Connected to Google Gemini API ({resp.model}).",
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
            raise AIAuthError(self.provider_id, "Gemini API key is not configured.")

        primary_model = (model or self.model).strip()
        try:
            return await self._generate_with_retries(
                target_model=primary_model,
                prompt=prompt,
                system_prompt=system_prompt,
                temperature=temperature,
                max_tokens=max_tokens,
            )
        except AIServerOverloadError:
            # Only use fallback if explicitly approved by the user and distinct from primary
            if (
                self.allow_fallback
                and self.fallback_model
                and self.fallback_model != primary_model
            ):
                resp = await self._generate_with_retries(
                    target_model=self.fallback_model,
                    prompt=prompt,
                    system_prompt=system_prompt,
                    temperature=temperature,
                    max_tokens=max_tokens,
                )
                resp.raw_metadata["used_fallback"] = True
                resp.raw_metadata["primary_model"] = primary_model
                return resp
            raise

    async def _generate_with_retries(
        self,
        target_model: str,
        prompt: str,
        system_prompt: str,
        temperature: float,
        max_tokens: int,
    ) -> AIResponse:
        url = f"{GEMINI_API_BASE}/models/{target_model}:generateContent"
        body: dict[str, Any] = {
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": temperature,
                "maxOutputTokens": max_tokens,
            },
        }
        if system_prompt.strip():
            body["systemInstruction"] = {"parts": [{"text": system_prompt.strip()}]}

        last_overload_msg = "Google Gemini API is temporarily overloaded (HTTP 503)."
        attempts_made = 0

        for attempt in range(self.max_retries + 1):
            attempts_made = attempt + 1
            try:
                async with httpx.AsyncClient(
                    timeout=self.timeout_seconds,
                    transport=self._transport,
                ) as client:
                    resp = await client.post(
                        url,
                        headers={"x-goog-api-key": self.api_key},
                        json=body,
                    )
            except httpx.TimeoutException as exc:
                raise AITimeoutError(
                    self.provider_id,
                    "Google Gemini API request timed out. Please try again.",
                ) from exc
            except httpx.HTTPError as exc:
                raise AIProviderError(
                    self.provider_id,
                    f"Network error contacting Google Gemini API: {exc}",
                ) from exc

            if resp.status_code == 503:
                friendly = _extract_gemini_error_message(resp)
                last_overload_msg = (
                    f"Google Gemini API is experiencing high demand (503) for {target_model}: {friendly}"
                )
                if attempt < self.max_retries:
                    retry_after = _parse_retry_after(resp.headers.get("Retry-After"))
                    if retry_after is not None:
                        delay = retry_after
                    else:
                        exp = self.retry_base_delay * (2 ** attempt)
                        jitter = random.uniform(0.0, 0.5 * self.retry_base_delay)
                        delay = exp + jitter
                    if delay > 0:
                        await asyncio.sleep(delay)
                    continue
                raise AIServerOverloadError(
                    self.provider_id,
                    f"{last_overload_msg} (failed after {attempts_made} attempts).",
                    status_code=503,
                )

            if resp.status_code in (401, 403):
                friendly = _extract_gemini_error_message(resp)
                raise AIAuthError(
                    self.provider_id,
                    f"Gemini authentication failed ({resp.status_code}): {friendly}",
                    status_code=resp.status_code,
                )

            if resp.status_code == 429:
                friendly = _extract_gemini_error_message(resp)
                raise AIRateLimitError(
                    self.provider_id,
                    f"Gemini quota or rate limit exceeded (429): {friendly}",
                    status_code=429,
                )

            if resp.status_code >= 400:
                friendly = _extract_gemini_error_message(resp)
                raise AIProviderError(
                    self.provider_id,
                    f"Gemini error ({resp.status_code}): {friendly}",
                    status_code=resp.status_code,
                )

            data = resp.json()
            candidates = data.get("candidates") or []
            parts = candidates[0].get("content", {}).get("parts", []) if candidates else []
            text = "\n".join(p.get("text", "") for p in parts if p.get("text")).strip()
            if not text:
                raise AIProviderError(self.provider_id, "Gemini API returned an empty response.")

            usage_meta = data.get("usageMetadata") or {}
            usage = AIUsage(
                prompt_tokens=usage_meta.get("promptTokenCount"),
                completion_tokens=usage_meta.get("candidatesTokenCount"),
                total_tokens=usage_meta.get("totalTokenCount"),
                note="Reported by Gemini API usageMetadata (cost depends on your tier).",
            )
            return AIResponse(
                text=text,
                provider_id=self.provider_id,
                model=target_model,
                usage=usage,
                raw_metadata={"attempts": attempts_made},
            )

        raise AIServerOverloadError(self.provider_id, last_overload_msg, status_code=503)
