"""Configurable public RSS/Atom feed research provider.

Parses standard RSS 2.0 and Atom XML feeds using Python's standard library
(`xml.etree.ElementTree`) and `httpx.AsyncClient`.
"""

from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import re
import xml.etree.ElementTree as ET

import httpx

from providers.research.base import (
    ProviderError,
    ProviderStatus,
    RawTrendItem,
    ResearchProvider,
    ResearchQuery,
)

_STOP_WORDS = {
    "the", "and", "for", "with", "that", "this", "from", "into", "about",
    "what", "why", "how", "when", "where", "who", "are", "was", "were",
    "you", "your", "can", "will", "not", "all", "new", "after", "over",
}


def _strip_html(raw: str) -> str:
    return re.sub(r"<[^>]+>", " ", raw or "").strip()


def _parse_feed_date(raw: str | None) -> datetime | None:
    if not raw:
        return None
    text = raw.strip()
    try:
        dt = parsedate_to_datetime(text)
        return dt.astimezone(timezone.utc) if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except (TypeError, ValueError):
        pass
    try:
        dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
        return dt.astimezone(timezone.utc) if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def _extract_keywords(text: str, limit: int = 6) -> list[str]:
    tokens = re.findall(r"[a-zA-Z0-9]{3,}", text.lower())
    counts = Counter(t for t in tokens if t not in _STOP_WORDS)
    return [w for w, _ in counts.most_common(limit)]


def parse_rss_xml(xml_text: str, feed_url: str) -> list[RawTrendItem]:
    """Parse RSS 2.0 or Atom XML text into RawTrendItem entries."""
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as exc:
        raise ProviderError("rss", f"Invalid RSS/Atom XML from {feed_url}: {exc}") from exc

    items: list[RawTrendItem] = []

    # RSS 2.0: <rss><channel><item>...
    channel = root.find("channel")
    if channel is not None:
        source_title = (channel.findtext("title") or feed_url).strip()
        for entry in channel.findall("item"):
            title = (entry.findtext("title") or "").strip()
            link = (entry.findtext("link") or feed_url).strip()
            desc = _strip_html(entry.findtext("description") or "")
            pub = _parse_feed_date(entry.findtext("pubDate"))
            if title:
                items.append(
                    RawTrendItem(
                        title=title,
                        summary=desc[:280] if desc else f"RSS item from {source_title}.",
                        provider="rss",
                        platform="all",
                        source_name=f"RSS · {source_title}",
                        source_url=link,
                        published_at=pub,
                        keywords=_extract_keywords(f"{title} {desc}"),
                        observed_metrics={},
                        unavailable_metrics=["view_count", "like_count", "search_volume"],
                        raw_note="Public RSS feed entry.",
                    )
                )
        return items

    # Atom: <feed xmlns="http://www.w3.org/2005/Atom"><entry>...
    ns = {"atom": "http://www.w3.org/2005/Atom"}
    atom_entries = root.findall("atom:entry", ns) or root.findall("entry")
    source_title = (
        root.findtext("atom:title", default="", namespaces=ns)
        or root.findtext("title")
        or feed_url
    ).strip()

    for entry in atom_entries:
        title = (
            entry.findtext("atom:title", default="", namespaces=ns)
            or entry.findtext("title")
            or ""
        ).strip()
        link_el = entry.find("atom:link", ns)
        if link_el is None:
            link_el = entry.find("link")
        link = (link_el.attrib.get("href") if link_el is not None else None) or feed_url
        summary = _strip_html(
            entry.findtext("atom:summary", default="", namespaces=ns)
            or entry.findtext("summary")
            or ""
        )
        pub = _parse_feed_date(
            entry.findtext("atom:updated", default="", namespaces=ns)
            or entry.findtext("atom:published", default="", namespaces=ns)
            or entry.findtext("updated")
            or entry.findtext("published")
        )
        if title:
            items.append(
                RawTrendItem(
                    title=title,
                    summary=summary[:280] if summary else f"Atom item from {source_title}.",
                    provider="rss",
                    platform="all",
                    source_name=f"RSS · {source_title}",
                    source_url=link,
                    published_at=pub,
                    keywords=_extract_keywords(f"{title} {summary}"),
                    observed_metrics={},
                    unavailable_metrics=["view_count", "like_count", "search_volume"],
                    raw_note="Public Atom feed entry.",
                )
            )

    return items


class RSSResearchProvider(ResearchProvider):
    """Configurable RSS/Atom public feed research provider."""

    provider_id = "rss"
    display_name = "Public RSS Feeds"
    requires_api_key = False

    def __init__(
        self,
        default_feeds: list[str] | None = None,
        timeout_seconds: float = 8.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.default_feeds = [f for f in (default_feeds or []) if f.strip()]
        self.timeout_seconds = timeout_seconds
        self._transport = transport

    def get_status(self) -> ProviderStatus:
        configured = len(self.default_feeds) > 0
        return ProviderStatus(
            id=self.provider_id,
            name=self.display_name,
            available=configured,
            requires_api_key=False,
            configured=configured,
            reason=(
                f"Configured with {len(self.default_feeds)} public RSS feed(s)."
                if configured
                else "No RSS feed URLs configured in REELFORGE_RSS_FEEDS."
            ),
            limitations="RSS feeds provide headlines, links, and dates; no platform engagement metrics.",
        )

    async def search(self, query: ResearchQuery) -> list[RawTrendItem]:
        feeds = query.rss_feeds or self.default_feeds
        if not feeds:
            return []

        cutoff = query.published_after()
        filter_terms = [
            t.lower()
            for t in (query.keyword.strip(), query.niche.strip())
            if t.strip()
        ]
        # Split multi-word filter into individual tokens for flexible matching
        tokens = []
        for term in filter_terms:
            tokens.extend(w for w in term.split() if len(w) >= 3)

        collected: list[RawTrendItem] = []
        async with httpx.AsyncClient(
            timeout=self.timeout_seconds,
            follow_redirects=True,
            transport=self._transport,
        ) as client:
            for feed_url in feeds[:5]:  # cap feeds per request for 8 GB RAM / speed
                try:
                    resp = await client.get(feed_url)
                    if resp.status_code >= 400:
                        continue
                    parsed = parse_rss_xml(resp.text, feed_url)
                    for item in parsed:
                        if item.published_at and item.published_at < cutoff:
                            continue
                        if tokens:
                            haystack = f"{item.title} {item.summary}".lower()
                            if not any(tok in haystack for tok in tokens):
                                continue
                        collected.append(item)
                except (httpx.HTTPError, ProviderError):
                    continue

        return collected[: max(1, min(query.limit, 20))]
