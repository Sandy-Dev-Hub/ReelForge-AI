"""Alternative opening hook generator (5 distinct hook styles, no viral guarantees)."""

from __future__ import annotations

import json
import re
from typing import Any

from providers.ai.base import AIProvider

HOOK_TYPES = [
    "curiosity",
    "mystery",
    "surprising_fact",
    "question",
    "documentary",
]


async def generate_hooks(
    provider: AIProvider,
    topic: str,
    tone: str = "Conversational",
    language: str = "en",
    model: str | None = None,
) -> list[dict[str, str]]:
    """Generate 5 alternative opening hooks for a script."""
    prompt = (
        f"JSON_HOOKS\n"
        f"Generate 5 original opening hooks (1-2 sentences each) for a video about: {topic}\n"
        f"Language: {language}\n"
        f"Tone: {tone}\n"
        "Return ONLY a JSON array of 5 objects with keys `hook_type` and `text` using these exact types:\n"
        "curiosity, mystery, surprising_fact, question, documentary.\n"
        "Keep hooks truthful and engaging without sensational exaggeration."
    )
    resp = await provider.generate(
        prompt=prompt,
        system_prompt="Return valid JSON only.",
        model=model,
        temperature=0.7,
        max_tokens=600,
    )

    parsed = _parse_hooks_json(resp.text, topic)
    return parsed


def _parse_hooks_json(raw_text: str, topic: str) -> list[dict[str, str]]:
    match = re.search(r"\[.*\]", raw_text, re.DOTALL)
    if match:
        try:
            data: Any = json.loads(match.group(0))
            if isinstance(data, list):
                cleaned = []
                for item in data:
                    if isinstance(item, dict) and item.get("text"):
                        cleaned.append(
                            {
                                "hook_type": str(item.get("hook_type") or "curiosity"),
                                "text": str(item["text"]).strip(),
                            }
                        )
                if cleaned:
                    return cleaned[:5]
        except json.JSONDecodeError:
            pass

    # Fallback if model returned plain lines instead of JSON
    lines = [ln.strip("-* 0123456789.") for ln in raw_text.splitlines() if ln.strip()]
    results = []
    for idx, hook_type in enumerate(HOOK_TYPES):
        text = lines[idx] if idx < len(lines) else f"Let's look closely at {topic}."
        results.append({"hook_type": hook_type, "text": text})
    return results
