"""Official OpenAlex scholarly API research provider (free, no API key required)."""

from __future__ import annotations

from datetime import datetime, timezone
import httpx

from engine.research.security import sanitize_untrusted_text, validate_safe_public_url
from providers.research.base import ProviderStatus

OPENALEX_WORKS_URL = "https://api.openalex.org/works"
USER_AGENT = "ReelForgeAI/0.3 (https://github.com/Sandy-Dev-Hub/ReelForge-AI)"


def _reconstruct_abstract(inverted_index: dict | None) -> str:
    if not inverted_index or not isinstance(inverted_index, dict):
        return ""
    positions: list[tuple[int, str]] = []
    for word, idxs in inverted_index.items():
        if isinstance(idxs, list):
            for idx in idxs:
                if isinstance(idx, int):
                    positions.append((idx, str(word)))
    positions.sort(key=lambda pair: pair[0])
    return " ".join(w for _, w in positions)


class OpenAlexResearchProvider:
    """Queries OpenAlex for peer-reviewed papers, preprints, authors, and abstracts."""

    provider_id = "openalex"
    display_name = "OpenAlex Academic API"
    requires_api_key = False

    def __init__(
        self,
        timeout_seconds: float = 8.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.timeout_seconds = timeout_seconds
        self._transport = transport

    def get_status(self) -> ProviderStatus:
        return ProviderStatus(
            id=self.provider_id,
            name=self.display_name,
            available=True,
            requires_api_key=False,
            configured=True,
            reason="Ready (free official OpenAlex API).",
            limitations="Not all indexed works include full abstracts; subject to polite-pool rate limits.",
        )

    async def search_works(self, query: str, limit: int = 4) -> list[dict]:
        clean_q = query.strip()
        if not clean_q:
            return []

        async with httpx.AsyncClient(
            timeout=self.timeout_seconds,
            headers={"User-Agent": USER_AGENT},
            transport=self._transport,
        ) as client:
            resp = await client.get(
                OPENALEX_WORKS_URL,
                params={
                    "search": clean_q,
                    "per-page": max(1, min(limit, 8)),
                },
            )
            if resp.status_code != 200:
                return []

            now_iso = datetime.now(timezone.utc).isoformat()
            results: list[dict] = []
            for work in resp.json().get("results", []):
                title = sanitize_untrusted_text(work.get("title") or "", max_len=240)
                if not title:
                    continue
                url = str(
                    work.get("doi")
                    or work.get("primary_location", {}).get("landing_page_url")
                    or work.get("id")
                    or ""
                ).strip()
                ok, _ = validate_safe_public_url(url)
                if not ok:
                    continue

                abstract = sanitize_untrusted_text(
                    _reconstruct_abstract(work.get("abstract_inverted_index")),
                    max_len=650,
                )
                authorships = work.get("authorships") or []
                authors = [
                    a.get("author", {}).get("display_name")
                    for a in authorships[:3]
                    if a.get("author", {}).get("display_name")
                ]
                author_str = ", ".join(authors) if authors else "Academic Author(s)"
                pub_date = work.get("publication_date") or (
                    str(work.get("publication_year")) if work.get("publication_year") else None
                )
                cited_by = work.get("cited_by_count")
                excerpt = abstract or f"Scholarly work titled '{title}' (cited by {cited_by or 0})."

                results.append(
                    {
                        "title": title,
                        "url": url,
                        "author_or_org": sanitize_untrusted_text(author_str, max_len=160),
                        "published_at": pub_date,
                        "excerpt": excerpt,
                        "source_type": "primary",
                        "provider": self.provider_id,
                        "retrieved_at": now_iso,
                        "quality_note": (
                            f"OpenAlex scholarly record (citations: {cited_by})."
                            if abstract
                            else "OpenAlex metadata record (no abstract indexed; inspect URL)."
                        ),
                    }
                )
            return results
