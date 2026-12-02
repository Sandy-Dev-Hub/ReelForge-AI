"""Official Wikipedia MediaWiki API research provider (free, no API key required)."""

from __future__ import annotations

from datetime import datetime, timezone
import httpx

from engine.research.security import sanitize_untrusted_text, validate_safe_public_url
from providers.research.base import ProviderStatus

WIKIPEDIA_API_URL = "https://en.wikipedia.org/w/api.php"
USER_AGENT = "ReelForgeAI/0.3 (https://github.com/Sandy-Dev-Hub/ReelForge-AI)"


class WikipediaResearchProvider:
    """Fetches encyclopedic summaries and canonical URLs via MediaWiki API."""

    provider_id = "wikipedia"
    display_name = "Wikipedia API"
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
            reason="Ready (free official MediaWiki API).",
            limitations="Encyclopedic secondary source; verify primary citations for academic claims.",
        )

    async def search_articles(self, query: str, limit: int = 3) -> list[dict]:
        clean_q = query.strip()
        if not clean_q:
            return []

        headers = {"User-Agent": USER_AGENT}
        async with httpx.AsyncClient(
            timeout=self.timeout_seconds,
            headers=headers,
            transport=self._transport,
        ) as client:
            search_resp = await client.get(
                WIKIPEDIA_API_URL,
                params={
                    "action": "query",
                    "list": "search",
                    "srsearch": clean_q,
                    "srlimit": max(1, min(limit, 8)),
                    "format": "json",
                },
            )
            if search_resp.status_code != 200:
                return []

            hits = search_resp.json().get("query", {}).get("search", [])
            page_ids = [str(h["pageid"]) for h in hits if h.get("pageid")]
            if not page_ids:
                return []

            detail_resp = await client.get(
                WIKIPEDIA_API_URL,
                params={
                    "action": "query",
                    "pageids": "|".join(page_ids),
                    "prop": "extracts|info|revisions",
                    "exintro": "1",
                    "explaintext": "1",
                    "exchars": "700",
                    "inprop": "url",
                    "rvprop": "timestamp",
                    "format": "json",
                },
            )
            if detail_resp.status_code != 200:
                return []

            pages = detail_resp.json().get("query", {}).get("pages", {})
            now_iso = datetime.now(timezone.utc).isoformat()
            results: list[dict] = []
            for pid in page_ids:
                page = pages.get(pid)
                if not page or page.get("missing") is not None:
                    continue
                url = str(page.get("fullurl") or "").strip()
                ok, _ = validate_safe_public_url(url)
                if not ok:
                    continue
                revs = page.get("revisions") or []
                pub_date = revs[0].get("timestamp") if revs else None
                excerpt = sanitize_untrusted_text(page.get("extract") or "", max_len=650)
                if not excerpt:
                    continue
                results.append(
                    {
                        "title": sanitize_untrusted_text(page.get("title") or clean_q, max_len=200),
                        "url": url,
                        "author_or_org": "Wikipedia Contributors",
                        "published_at": pub_date,
                        "excerpt": excerpt,
                        "source_type": "secondary_encyclopedia",
                        "provider": self.provider_id,
                        "retrieved_at": now_iso,
                        "quality_note": "Encyclopedic overview; check cited primary sources for contested details.",
                    }
                )
            return results
