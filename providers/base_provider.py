"""Provider interface. New data sources plug in without touching the app."""
from __future__ import annotations

import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field

from config.countries import CountryConfig
from utils.logger import get_logger
from utils.validators import sanitize_url

logger = get_logger("providers")


@dataclass
class Listing:
    """A single product listing exactly as a provider reported it."""
    title: str
    price: float
    currency: str
    country: str | None = None
    seller: str | None = None
    marketplace: str | None = None
    source_url: str | None = None
    model: str | None = None
    condition: str = "new"
    availability: str | None = None
    shipping_cost: float | None = None
    shipping_currency: str | None = None
    rating: float | None = None
    review_count: int | None = None
    image_url: str | None = None
    specs: dict | None = None
    is_demo: bool = False
    provider: str = ""
    retrieved_at: str = field(default_factory=lambda: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))

    def sanitized(self) -> "Listing":
        self.source_url = sanitize_url(self.source_url)
        self.image_url = sanitize_url(self.image_url)
        return self


@dataclass
class ProviderResult:
    provider: str
    country: str | None
    status: str  # "ok" | "error" | "skipped"
    listings: list[Listing] = field(default_factory=list)
    detail: str | None = None


class BaseProvider(ABC):
    """Contract every product-data provider must fulfill."""

    name: str = "base"
    is_demo: bool = False
    min_request_interval: float = 1.0

    def __init__(self) -> None:
        self._last_request_ts: float = 0.0

    @abstractmethod
    def is_configured(self) -> bool:
        """Whether required credentials are present."""

    @abstractmethod
    def search(self, query: str, country: CountryConfig, page: int = 1) -> ProviderResult:
        """Search one country. Must never raise: return a ProviderResult with status='error'."""

    def _throttle(self) -> None:
        elapsed = time.monotonic() - self._last_request_ts
        wait = self.min_request_interval - elapsed
        if wait > 0:
            time.sleep(wait)
        self._last_request_ts = time.monotonic()
