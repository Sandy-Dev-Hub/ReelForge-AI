"""Topic opportunity analysis (6 short-form content angles).

Generates structured angle suggestions without fabricating AI claims:
- If an AI provider is configured, it can be plugged in here in future phases.
- When no AI provider is configured (default in Phase 2), returns transparent
  keyword-derived and source-backed suggestions clearly labeled as
  `Keyword-derived (no AI provider configured)`.
- Never generates scripts in Phase 2.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(slots=True)
class ContentAngle:
    angle_type: str
    headline: str
    hook_idea: str
    notes: str


@dataclass(slots=True)
class OpportunityAnalysis:
    topic: str
    generation_mode: str
    angles: list[ContentAngle]


def analyze_opportunities(
    topic: str,
    niche: str = "",
    keywords: list[str] | None = None,
    ai_provider: str = "none",
) -> OpportunityAnalysis:
    """Return 6 structured short-form content angles for a researched topic."""
    clean_topic = topic.strip() or "Selected Topic"
    kw_list = [k for k in (keywords or []) if k.strip()][:5]
    kw_hint = ", ".join(kw_list) if kw_list else clean_topic
    niche_label = niche.strip() or "general audiences"

    # In Phase 2, no external AI model is required or invoked by default.
    mode = (
        f"Keyword-derived (AI provider: {ai_provider} — using local deterministic templates)"
        if ai_provider and ai_provider != "none"
        else "Keyword-derived (no AI provider configured)"
    )

    angles = [
        ContentAngle(
            angle_type="Beginner explanation",
            headline=f"{clean_topic} Explained Simply for {niche_label.title()}",
            hook_idea=f"What is {clean_topic}, and why does it matter right now?",
            notes=f"Break down core terms ({kw_hint}) in 3 clear visual beats.",
        ),
        ContentAngle(
            angle_type="Lesser-known facts",
            headline=f"3 Overlooked Details About {clean_topic}",
            hook_idea=f"Most summaries of {clean_topic} miss this detail...",
            notes="Verify each fact against at least two primary or academic sources.",
        ),
        ContentAngle(
            angle_type="Mystery or unanswered questions",
            headline=f"What We Still Don't Know About {clean_topic}",
            hook_idea=f"Why is {clean_topic} still an open question?",
            notes="Clearly separate confirmed findings from open questions.",
        ),
        ContentAngle(
            angle_type="Myth versus reality",
            headline=f"Common Myths vs. Reality: {clean_topic}",
            hook_idea=f"You've probably heard this about {clean_topic}—here is what sources actually show.",
            notes="Pair each misconception with a verifiable source citation.",
        ),
        ContentAngle(
            angle_type="Timeline or historical explanation",
            headline=f"How {clean_topic} Evolved Over Time",
            hook_idea=f"From early origins to today: the {clean_topic} timeline.",
            notes="Use 3–4 dated milestones for quick visual pacing.",
        ),
        ContentAngle(
            angle_type="Short-form storytelling angle",
            headline=f"The Story Behind {clean_topic}",
            hook_idea=f"One turning point changed everything about {clean_topic}.",
            notes="Structure as Setup -> Turning Point -> Takeaway (no full script in Phase 2).",
        ),
    ]

    return OpportunityAnalysis(
        topic=clean_topic,
        generation_mode=mode,
        angles=angles,
    )
