"""Security utilities for untrusted web research: SSRF protection & sanitization."""

from __future__ import annotations

import ipaddress
import re
import socket
from urllib.parse import urlparse


_PRIVATE_HOSTNAMES = {"localhost", "localhost.localdomain", "ip6-localhost", "ip6-loopback"}
_INJECTION_PATTERNS = re.compile(
    r"(?i)(?:ignore\s+previous\s+instructions|system\s*:\s*|assistant\s*:\s*|<\|im_start\|>)"
)


def is_ip_blocked(ip_str: str) -> bool:
    try:
        ip = ipaddress.ip_address(ip_str)
    except ValueError:
        return True
    return (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
    )


def validate_safe_public_url(url: str, resolve_dns: bool = False) -> tuple[bool, str]:
    """Validate that a URL uses http(s) and does not target local/private networks."""
    raw = (url or "").strip()
    if not raw:
        return False, "Empty URL"

    parsed = urlparse(raw)
    if parsed.scheme not in ("http", "https"):
        return False, f"Disallowed scheme '{parsed.scheme}'"

    hostname = (parsed.hostname or "").strip().lower()
    if not hostname:
        return False, "Missing hostname"
    if hostname in _PRIVATE_HOSTNAMES or hostname.endswith(".local") or hostname.endswith(".internal"):
        return False, f"Blocked local hostname '{hostname}'"

    # Direct IP literal check
    try:
        ipaddress.ip_address(hostname)
        if is_ip_blocked(hostname):
            return False, f"Blocked private/reserved IP '{hostname}'"
        return True, ""
    except ValueError:
        pass

    if resolve_dns:
        try:
            infos = socket.getaddrinfo(hostname, None)
            for info in infos:
                ip_addr = info[4][0]
                if is_ip_blocked(ip_addr):
                    return False, f"Hostname '{hostname}' resolved to blocked IP '{ip_addr}'"
        except OSError:
            return False, f"Unable to resolve hostname '{hostname}'"

    return True, ""


def sanitize_untrusted_text(text: str, max_len: int = 800) -> str:
    """Strip HTML, control chars, and prompt-injection patterns from retrieved text."""
    cleaned = re.sub(r"<[^>]+>", " ", text or "")
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", " ", cleaned)
    cleaned = _INJECTION_PATTERNS.sub("[filtered]", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned[:max_len]
