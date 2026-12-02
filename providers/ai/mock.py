"""Deterministic Mock AI provider for automated testing (never requires API keys)."""

from __future__ import annotations

import json
from typing import Any

from providers.ai.base import AIProvider, AIProviderStatus, AIResponse, AIUsage


class MockAIProvider(AIProvider):
    """Predictable mock AI provider used in unit and integration tests."""

    provider_id = "mock"
    display_name = "Mock AI Provider (Testing)"
    tier = "free_tier"
    requires_api_key = False

    def __init__(self, canned_text: str | None = None) -> None:
        self.canned_text = canned_text

    def get_status(self) -> AIProviderStatus:
        return AIProviderStatus(
            id=self.provider_id,
            name=self.display_name,
            tier=self.tier,
            available=True,
            configured=True,
            requires_api_key=False,
            has_api_key=False,
            default_model="mock-v1",
            available_models=["mock-v1"],
            reason="Deterministic mock provider for tests.",
        )

    async def test_connection(self) -> dict[str, Any]:
        return {"ok": True, "provider": self.provider_id, "message": "Mock connection OK."}

    async def generate(
        self,
        prompt: str,
        system_prompt: str = "",
        model: str | None = None,
        temperature: float = 0.7,
        max_tokens: int = 2048,
    ) -> AIResponse:
        if self.canned_text is not None:
            text = self.canned_text
        elif "JSON_HOOKS" in prompt:
            text = json.dumps(
                [
                    {"hook_type": "curiosity", "text": "Why do deep-sea creatures glow in complete darkness?"},
                    {"hook_type": "mystery", "text": "Below 1,000 meters, sunlight vanishes—yet something lights up."},
                    {"hook_type": "surprising_fact", "text": "Over 70% of deep-sea animals produce their own light."},
                    {"hook_type": "question", "text": "Have you ever wondered how fish survive crushing ocean pressure?"},
                    {"hook_type": "documentary", "text": "In the midnight zone, bioluminescence is a matter of survival."},
                ]
            )
        else:
            text = (
                "Have you ever wondered why deep-sea creatures glow in total darkness? "
                "[Visual: Dark abyssal ocean footage with subtle bioluminescent particles]\n\n"
                "Below 1,000 meters, sunlight disappears completely. "
                "Marine researchers observed that many deep-sea species use chemical reactions to produce light. "
                "This bioluminescence helps them hunt, communicate, and evade predators.\n\n"
                "Scientists continue studying how these organisms adapt to extreme pressure. "
                "Which deep-sea adaptation surprises you the most?"
            )

        return AIResponse(
            text=text,
            provider_id=self.provider_id,
            model=model or "mock-v1",
            usage=AIUsage(prompt_tokens=50, completion_tokens=80, total_tokens=130, note="Mock usage"),
        )
