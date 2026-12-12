"""Country configuration for international search.

Each entry defines how to parameterize providers for a country. Adding a
country later means adding one entry here - no other code changes.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class CountryConfig:
    code: str
    name: str
    currency: str
    serpapi_gl: str
    serpapi_location: str | None = None
    ebay_site_id: str = "0"
    ebay_marketplace_id: str = "EBAY_US"
    aliases: tuple[str, ...] = field(default_factory=tuple)


COUNTRIES: dict[str, CountryConfig] = {
    "IN": CountryConfig(
        code="IN", name="India", currency="INR",
        serpapi_gl="in", serpapi_location="India",
        ebay_site_id="203", ebay_marketplace_id="EBAY_IN",
        aliases=("india", "indian", "in"),
    ),
    "US": CountryConfig(
        code="US", name="United States", currency="USD",
        serpapi_gl="us", serpapi_location="United States",
        ebay_site_id="0", ebay_marketplace_id="EBAY_US",
        aliases=("usa", "us", "united states", "america", "american"),
    ),
    "GB": CountryConfig(
        code="GB", name="United Kingdom", currency="GBP",
        serpapi_gl="uk", serpapi_location="United Kingdom",
        ebay_site_id="3", ebay_marketplace_id="EBAY_GB",
        aliases=("uk", "gb", "united kingdom", "britain", "british"),
    ),
    "AE": CountryConfig(
        code="AE", name="United Arab Emirates", currency="AED",
        serpapi_gl="ae", serpapi_location="United Arab Emirates",
        ebay_site_id="203", ebay_marketplace_id="EBAY_AE",
        aliases=("uae", "ae", "united arab emirates", "dubai", "emirates"),
    ),
    "DE": CountryConfig(
        code="DE", name="Germany", currency="EUR",
        serpapi_gl="de", serpapi_location="Germany",
        ebay_site_id="77", ebay_marketplace_id="EBAY_DE",
        aliases=("germany", "de", "deutschland", "german"),
    ),
}

DEFAULT_COUNTRY_CODES = ["IN", "US", "GB", "AE", "DE"]


def get_country(identifier: str) -> CountryConfig | None:
    """Resolve a country by code, name or alias (case-insensitive)."""
    if not identifier:
        return None
    needle = identifier.strip().lower()
    for country in COUNTRIES.values():
        if needle in (country.code.lower(), country.name.lower()) or needle in country.aliases:
            return country
    return None


def resolve_countries(identifiers: list[str] | None) -> list[CountryConfig]:
    """Resolve a list of country identifiers; fall back to all defaults."""
    if not identifiers:
        return [COUNTRIES[c] for c in DEFAULT_COUNTRY_CODES]
    resolved: list[CountryConfig] = []
    for identifier in identifiers:
        country = get_country(identifier)
        if country and country not in resolved:
            resolved.append(country)
    return resolved or [COUNTRIES[c] for c in DEFAULT_COUNTRY_CODES]
