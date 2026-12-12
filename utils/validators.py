"""URL validation and safe-link helpers."""
from __future__ import annotations

from urllib.parse import urlparse

ALLOWED_SCHEMES = {"http", "https"}
PRIVATE_HOST_PARTS = ("localhost", "127.", "0.0.0.0", "10.", "192.168.", "169.254.")


def is_safe_url(url: str | None) -> bool:
    """Validate that a URL is a well-formed http(s) link pointing at a public host."""
    if not url or not isinstance(url, str):
        return False
    try:
        parsed = urlparse(url.strip())
    except ValueError:
        return False
    if parsed.scheme.lower() not in ALLOWED_SCHEMES or not parsed.netloc:
        return False
    host = (parsed.hostname or "").lower()
    if not host:
        return False
    if any(host.startswith(part) for part in PRIVATE_HOST_PARTS):
        return False
    return True


def sanitize_url(url: str | None) -> str | None:
    """Return the URL if it is safe, else None (never a rewritten URL)."""
    return url.strip() if is_safe_url(url) else None
