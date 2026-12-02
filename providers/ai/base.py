"""Base interfaces and contracts for provider-independent AI script generation."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


class AIProviderError(Exception):
    """Base error for AI provider failures."""

    def __init__(self, provider: str, message: str, status_code: int | None = None) -> None:
        self.provider = provider
        self.status_code = status_code
        super().__init__(f"[{provider}] {message}")


class AIRateLimitError(AIProviderError):
    """Raised when an AI provider rejects a request due to quota or rate limits."""


class AIAuthError(AIProviderError):
    """Raised when an AI provider rejects authentication credentials (401/403)."""


class AIServerOverloadError(AIProviderError):
    """Raised when an AI provider is temporarily overloaded (503)."""


class AITimeoutError(AIProviderError):
    """Raised when an AI provider request times out."""


@dataclass(slots=True)
class AIUsage:
    """Usage metadata reported by an AI provider when available."""

    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    total_tokens: int | None = None
    note: str = ""


@dataclass(slots=True)
class AIResponse:
    """Standardized response returned by any AIProvider."""

    text: str
    provider_id: str
    model: str
    usage: AIUsage = field(default_factory=AIUsage)
    raw_metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class AIProviderStatus:
    """Availability, pricing tier, and diagnostic status for an AI provider."""

    id: str
    name: str
    tier: str  # free_tier | local_optional | paid
    available: bool
    configured: bool
    requires_api_key: bool
    has_api_key: bool
    default_model: str
    available_models: list[str]
    base_url: str = ""
    reason: str = ""
    limitations: str = ""


class AIProvider(ABC):
    """Abstract base class for all ReelForge AI text-generation providers."""

    provider_id: str = "base"
    display_name: str = "Base AI Provider"
    tier: str = "free_tier"
    requires_api_key: bool = True

    @abstractmethod
    def get_status(self) -> AIProviderStatus:
        """Return availability, model options, and tier/quota notes."""

    @abstractmethod
    async def test_connection(self) -> dict[str, Any]:
        """Verify provider connectivity without exposing secrets."""

    @abstractmethod
    async def generate(
        self,
        prompt: str,
        system_prompt: str = "",
        model: str | None = None,
        temperature: float = 0.7,
        max_tokens: int = 2048,
    ) -> AIResponse:
        """Generate text from a prompt using the configured provider."""
