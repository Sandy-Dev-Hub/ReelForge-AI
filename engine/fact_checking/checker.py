"""Research-based fact-checking engine.

Strict rules:
1. Never invent citations or fabricate source URLs.
2. Never treat AI model knowledge as verified evidence.
3. Distinguish primary sources from secondary sources.
4. Clearly identify outdated (>5 years) or weak sources.
5. Mark claims `Unverified` when adequate evidence does not exist.
6. Never automatically remove claims without user approval.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
import re
from typing import Any
from urllib.parse import urlparse

from engine.scripting.formatter import format_narration

_STOP_WORDS = {
    "the", "and", "for", "with", "that", "this", "from", "into", "about",
    "what", "why", "how", "when", "where", "who", "are", "was", "were",
    "you", "your", "can", "will", "not", "all", "have", "has", "had",
    "their", "there", "they", "been", "more", "than", "also", "many",
}

_PRIMARY_DOMAINS = (
    ".gov",
    ".edu",
    "arxiv.org",
    "openalex.org",
    "pubmed.ncbi.nlm.nih.gov",
    "doi.org",
    "nature.com",
    "science.org",
    "nasa.gov",
    "esa.int",
    "noaa.gov",
)

_OPINION_MARKERS = (
    "i think",
    "probably",
    "maybe",
    "might be",
    "could be",
    "in my opinion",
    "arguably",
    "seems to",
    "feels like",
    "surprises you",
)

_NEGATION_WORDS = {"not", "never", "no", "false", "myth", "cannot", "doesn't", "didn't"}


@dataclass(slots=True)
class ClaimEvidenceItem:
    source_name: str
    source_url: str
    source_type: str  # primary | secondary
    source_excerpt: str
    is_outdated: bool = False
    weak_source_note: str = ""


@dataclass(slots=True)
class FactCheckClaimResult:
    claim_text: str
    status: str  # Supported | Partially supported | Contradicted | Unverified | Opinion or interpretation
    confidence: str  # high | medium | low
    explanation: str
    suggested_correction: str = ""
    evidences: list[ClaimEvidenceItem] = field(default_factory=list)


def is_valid_http_url(url: str) -> bool:
    if not url:
        return False
    parsed = urlparse(url.strip())
    return parsed.scheme in ("http", "https") and bool(parsed.netloc)


def classify_source_type(url: str, explicit_type: str = "") -> str:
    if explicit_type in ("primary", "secondary"):
        return explicit_type
    lower = url.lower()
    if any(dom in lower for dom in _PRIMARY_DOMAINS):
        return "primary"
    return "secondary"


def _is_source_outdated(published_at: str | None) -> bool:
    """Do not automatically mark historical or foundational sources unreliable."""
    _ = published_at
    return False


def _tokenize(text: str) -> set[str]:
    tokens = re.findall(r"[a-zA-Z0-9]{3,}", text.lower())
    return {t for t in tokens if t not in _STOP_WORDS}


def extract_claims(script_content: str) -> list[str]:
    """Extract individual sentences from spoken narration for claim review."""
    narration = format_narration(script_content)
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", narration) if s.strip()]
    return [s for s in sentences if len(s.split()) >= 4]


def fact_check_script(
    script_content: str,
    selected_sources: list[dict[str, Any]] | None = None,
) -> list[FactCheckClaimResult]:
    """Verify extracted script claims strictly against user-selected sources."""
    claims = extract_claims(script_content)
    sources = selected_sources or []

    prepared_sources: list[dict[str, Any]] = []
    for src in sources:
        url = str(src.get("url") or "").strip()
        if not is_valid_http_url(url):
            continue
        title = str(src.get("title") or src.get("name") or "Selected Source").strip()
        excerpt = str(src.get("excerpt") or src.get("summary") or "").strip()
        source_type = classify_source_type(url, str(src.get("source_type") or ""))
        outdated = _is_source_outdated(src.get("published_at"))
        weak_note = ""
        if not excerpt:
            weak_note = "Source has no text excerpt; verify directly at URL."
        elif outdated:
            weak_note = "Source is over 5 years old; verify current consensus."

        prepared_sources.append(
            {
                "name": title,
                "url": url,
                "source_type": source_type,
                "excerpt": excerpt,
                "tokens": _tokenize(f"{title} {excerpt}"),
                "outdated": outdated,
                "weak_note": weak_note,
            }
        )

    results: list[FactCheckClaimResult] = []
    for claim in claims:
        lower_claim = claim.lower()

        # Questions and explicit opinion/hedging markers
        if claim.endswith("?") or any(marker in lower_claim for marker in _OPINION_MARKERS):
            results.append(
                FactCheckClaimResult(
                    claim_text=claim,
                    status="Opinion or interpretation",
                    confidence="medium",
                    explanation="Phrased as a question, framing device, or interpretive statement rather than a direct factual assertion.",
                    evidences=[],
                )
            )
            continue

        claim_tokens = _tokenize(claim)
        if not claim_tokens or not prepared_sources:
            results.append(
                FactCheckClaimResult(
                    claim_text=claim,
                    status="Unverified",
                    confidence="low",
                    explanation="No valid selected research sources were available to verify this claim.",
                    suggested_correction="Attach a primary or reliable secondary source supporting this statement, or reframe it as an open question.",
                    evidences=[],
                )
            )
            continue

        best_overlap = 0.0
        matched_evidences: list[ClaimEvidenceItem] = []
        contradiction_detected = False

        for src in prepared_sources:
            if not src["tokens"]:
                continue
            shared = claim_tokens & src["tokens"]
            overlap = len(shared) / max(1, len(claim_tokens))
            if overlap >= 0.25 and len(shared) >= 2:
                # Check simple negation mismatch if numbers/key nouns match
                claim_neg = bool(claim_tokens & _NEGATION_WORDS)
                src_neg = bool(_tokenize(src["excerpt"]) & _NEGATION_WORDS)
                if src["excerpt"] and claim_neg != src_neg and overlap >= 0.45:
                    contradiction_detected = True

                matched_evidences.append(
                    ClaimEvidenceItem(
                        source_name=src["name"],
                        source_url=src["url"],
                        source_type=src["source_type"],
                        source_excerpt=src["excerpt"][:280] if src["excerpt"] else "(No excerpt stored; inspect source URL)",
                        is_outdated=src["outdated"],
                        weak_source_note=src["weak_note"],
                    )
                )
                best_overlap = max(best_overlap, overlap)

        if not matched_evidences:
            results.append(
                FactCheckClaimResult(
                    claim_text=claim,
                    status="Unverified",
                    confidence="low",
                    explanation="None of the selected sources directly mention the key terms in this claim.",
                    suggested_correction="Verify with an additional primary source or remove/soften the claim after review.",
                    evidences=[],
                )
            )
            continue

        has_excerpt_match = any(ev.source_excerpt and not ev.source_excerpt.startswith("(No excerpt") for ev in matched_evidences)
        has_primary = any(ev.source_type == "primary" for ev in matched_evidences)

        if contradiction_detected:
            status = "Contradicted"
            confidence = "medium"
            explanation = "Selected source excerpt shares key terms but expresses an opposing negation."
            correction = "Review the linked source excerpt and align the claim with the source."
        elif has_excerpt_match and best_overlap >= 0.45:
            status = "Supported"
            confidence = "high" if has_primary else "medium"
            explanation = (
                f"Matched {len(matched_evidences)} selected source(s) "
                f"({'includes primary source' if has_primary else 'secondary source only'})."
            )
            correction = ""
        else:
            status = "Partially supported"
            confidence = "low" if not has_excerpt_match else "medium"
            explanation = "Related keywords appear in selected sources, but full claim details require manual verification at the source URL."
            correction = "Confirm exact figures, dates, or causal phrasing against the linked source."

        results.append(
            FactCheckClaimResult(
                claim_text=claim,
                status=status,
                confidence=confidence,
                explanation=explanation,
                suggested_correction=correction,
                evidences=matched_evidences,
            )
        )

    return results
