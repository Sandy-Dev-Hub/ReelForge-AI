"""Optional Gemini Google Search Grounding research provider.

Uses Google Gemini API's `google_search` grounding tool when a Gemini API key
is configured. Extracts real source URLs and grounded text from `groundingMetadata`
without fabricating citations.

Important: Gemini Google Search grounding is subject to Google AI Studio's
free-tier / paid-tier quotas and is NOT unlimited.
"""

from __future__ import annotations

from datetime import datetime, timezone
import httpx

from engine.research.security import sanitize_untrusted_text, validate_safe_public_url
from providers.research.base import ProviderStatus

GEMINI_API_BASE = "https://generativelanguage.googleapis.com/v1beta"


class GeminiGroundingResearchProvider:
    """Optional web-grounded research using Gemini `google_search` tool."""

    provider_id = "gemini_grounding"
    display_name = "Gemini Google Search Grounding"
    requires_api_key = True

    def __init__(
        self,
        api_key: str = "",
        model: str = "gemini-3.5-flash-lite",
        timeout_seconds: float = 15.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.api_key = api_key.strip()
        self.model = model.strip() or "gemini-3.5-flash-lite"
        self.timeout_seconds = timeout_seconds
        self._transport = transport

    def get_status(self) -> ProviderStatus:
        configured = bool(self.api_key)
        return ProviderStatus(
            id=self.provider_id,
            name=self.display_name,
            available=configured,
            requires_api_key=True,
            configured=configured,
            reason=(
                f"Configured with Gemini API key ({self.model})."
                if configured
                else "Requires GEMINI_API_KEY in .env or AI Providers."
            ),
            limitations=(
                "Subject to Google AI Studio quota & grounding limits (not unlimited). "
                "Only URLs returned in groundingChunks are kept."
            ),
        )

    async def search_grounded(self, query: str, limit: int = 4) -> list[dict]:
        if not self.api_key or not query.strip():
            return []

        url = f"{GEMINI_API_BASE}/models/{self.model}:generateContent"
        body = {
            "contents": [
                {
                    "role": "user",
                    "parts": [
                        {
                            "text": (
                                f"Provide concise, factual, source-grounded findings about: {query.strip()}. "
                                "Include dates, key facts, and any scholarly/historical disagreements."
                            )
                        }
                    ],
                }
            ],
            "tools": [{"google_search": {}}],
            "generationConfig": {"temperature": 0.2, "maxOutputTokens": 700},
        }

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
            if resp.status_code != 200:
                return []
        except httpx.HTTPError:
            return []

        data = resp.json()
        candidates = data.get("candidates") or []
        if not candidates:
            return []

        cand = candidates[0]
        g_meta = cand.get("groundingMetadata") or {}
        chunks = g_meta.get("groundingChunks") or []
        supports = g_meta.get("groundingSupports") or []

        # Map chunk index -> grounded text snippets
        snippets_by_idx: dict[int, list[str]] = {}
        for sup in supports:
            seg_text = sup.get("segment", {}).get("text") or ""
            for idx in sup.get("groundingChunkIndices") or []:
                if seg_text:
                    snippets_by_idx.setdefault(idx, []).append(seg_text)

        now_iso = datetime.now(timezone.utc).isoformat()
        results: list[dict] = []
        for idx, chunk in enumerate(chunks[: max(1, min(limit, 8))]):
            web = chunk.get("web") or {}
            src_url = str(web.get("uri") or "").strip()
            src_title = sanitize_untrusted_text(web.get("title") or "Web Source", max_len=200)
            ok, _ = validate_safe_public_url(src_url)
            if not ok:
                continue
            excerpt = sanitize_untrusted_text(
                " ".join(snippets_by_idx.get(idx, [])) or src_title,
                max_len=600,
            )
            results.append(
                {
                    "title": src_title,
                    "url": src_url,
                    "author_or_org": src_title,
                    "published_at": None,
                    "excerpt": excerpt,
                    "source_type": "web_grounded",
                    "provider": self.provider_id,
                    "retrieved_at": now_iso,
                    "quality_note": "Google Search grounded result via Gemini API.",
                }
            )
        return results
