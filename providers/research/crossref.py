"""Official Crossref REST API research provider (free, no API key required)."""

from __future__ import annotations

from datetime import datetime, timezone
import httpx

from engine.research.security import sanitize_untrusted_text, validate_safe_public_url
from providers.research.base import ProviderStatus

CROSSREF_WORKS_URL = "https://api.crossref.org/works"
USER_AGENT = "ReelForgeAI/0.3 (https://github.com/Sandy-Dev-Hub/ReelForge-AI)"


class CrossrefResearchProvider:
    """Queries Crossref for DOI-backed scholarly publications."""

    provider_id = "crossref"
    display_name = "Crossref Academic API"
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
            reason="Ready (free official Crossref REST API).",
            limitations="Many Crossref records omit abstracts; provides DOI-verified metadata.",
        )

    async def search_works(self, query: str, limit: int = 3) -> list[dict]:
        clean_q = query.strip()
        if not clean_q:
            return []

        async with httpx.AsyncClient(
            timeout=self.timeout_seconds,
            headers={"User-Agent": USER_AGENT},
            transport=self._transport,
        ) as client:
            resp = await client.get(
                CROSSREF_WORKS_URL,
                params={
                    "query": clean_q,
                    "rows": max(1, min(limit, 6)),
                },
            )
            if resp.status_code != 200:
                return []

            now_iso = datetime.now(timezone.utc).isoformat()
            items = resp.json().get("message", {}).get("items", [])
            results: list[dict] = []
            for item in items:
                titles = item.get("title") or []
                title = sanitize_untrusted_text(titles[0] if titles else "", max_len=240)
                if not title:
                    continue
                url = str(item.get("URL") or "").strip()
                if not url and item.get("DOI"):
                    url = f"https://doi.org/{item['DOI']}"
                ok, _ = validate_safe_public_url(url)
                if not ok:
                    continue

                authors = []
                for a in (item.get("author") or [])[:3]:
                    full = f"{a.get('given', '')} {a.get('family', '')}".strip()
                    if full:
                        authors.append(full)
                author_str = ", ".join(authors) if authors else (item.get("publisher") or "Crossref Publisher")

                pub_parts = (
                    item.get("published-print", {}).get("date-parts")
                    or item.get("published-online", {}).get("date-parts")
                    or item.get("created", {}).get("date-parts")
                    or []
                )
                pub_date = None
                if pub_parts and isinstance(pub_parts[0], list):
                    pub_date = "-".join(str(p) for p in pub_parts[0][:3])

                abstract = sanitize_untrusted_text(item.get("abstract") or "", max_len=600)
                excerpt = abstract or f"DOI-registered publication: {title} ({item.get('publisher') or 'Academic'})."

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
                            "Crossref DOI-verified publication."
                            if abstract
                            else "Crossref DOI metadata (abstract not provided by publisher)."
                        ),
                    }
                )
            return results
