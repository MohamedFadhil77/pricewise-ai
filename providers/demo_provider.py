"""Simulated data provider.

Generates realistic but clearly fictional listings so the whole pipeline can
be exercised without any API credentials. Every listing it produces is marked
is_demo=True and the UI labels it "SIMULATED".
"""
from __future__ import annotations

import hashlib
import random

from config.countries import CountryConfig, COUNTRIES
from config.settings import settings
from providers.base_provider import BaseProvider, Listing, ProviderResult

DEMO_CATALOG: dict[str, list[dict]] = {
    "laptop": [
        {
            "title": "Lenovo ThinkPad E14 Gen 5 Laptop",
            "model": "ThinkPad E14 Gen 5 (21JR)",
            "brand": "Lenovo", "family": "ThinkPad",
            "specs": {"processor": "Intel Core i5-1335U", "ram_gb": 16, "ram_type": "DDR4",
                      "storage_gb": 512, "storage_type": "SSD NVMe", "display_inches": 14.0,
                      "display_resolution": "1920x1200", "gpu": "Intel Iris Xe",
                      "os": "Windows 11 Pro", "weight_kg": 1.44, "warranty": "1 year"},
        },
        {
            "title": "Lenovo ThinkPad E14 Gen 5 Laptop (Upgraded)",
            "model": "ThinkPad E14 Gen 5 (21JR, 16GB)",
            "brand": "Lenovo", "family": "ThinkPad",
            "specs": {"processor": "Intel Core i7-1355U", "ram_gb": 16, "ram_type": "DDR4",
                      "storage_gb": 512, "storage_type": "SSD NVMe", "display_inches": 14.0,
                      "display_resolution": "1920x1200", "gpu": "Intel Iris Xe",
                      "os": "Windows 11 Pro", "weight_kg": 1.44, "warranty": "1 year"},
        },
        {
            "title": "Lenovo ThinkPad T14 Gen 4 Laptop",
            "model": "ThinkPad T14 Gen 4 (21HD)",
            "brand": "Lenovo", "family": "ThinkPad",
            "specs": {"processor": "Intel Core i7-1365U", "ram_gb": 16, "ram_type": "LPDDR5",
                      "storage_gb": 512, "storage_type": "SSD NVMe", "display_inches": 14.0,
                      "display_resolution": "1920x1200", "gpu": "Intel Iris Xe",
                      "os": "Windows 11 Pro", "weight_kg": 1.38, "warranty": "3 years"},
        },
        {
            "title": "Lenovo ThinkPad X1 Carbon Gen 11 Laptop",
            "model": "ThinkPad X1 Carbon Gen 11 (21HM)",
            "brand": "Lenovo", "family": "ThinkPad",
            "specs": {"processor": "Intel Core i7-1365U", "ram_gb": 16, "ram_type": "LPDDR5",
                      "storage_gb": 512, "storage_type": "SSD NVMe", "display_inches": 14.0,
                      "display_resolution": "1920x1200", "gpu": "Intel Iris Xe",
                      "os": "Windows 11 Pro", "weight_kg": 1.12, "warranty": "3 years"},
        },
        {
            "title": "Dell Inspiron 14 Laptop",
            "model": "Inspiron 14 5420",
            "brand": "Dell", "family": "Inspiron",
            "specs": {"processor": "Intel Core i5-1235U", "ram_gb": 16, "ram_type": "DDR4",
                      "storage_gb": 512, "storage_type": "SSD NVMe", "display_inches": 14.0,
                      "display_resolution": "1920x1200", "gpu": "Intel Iris Xe",
                      "os": "Windows 11 Home", "weight_kg": 1.54, "warranty": "1 year"},
        },
        {
            "title": "HP Pavilion 14 Laptop",
            "model": "Pavilion 14-dv2015",
            "brand": "HP", "family": "Pavilion",
            "specs": {"processor": "Intel Core i5-1235U", "ram_gb": 8, "ram_type": "DDR4",
                      "storage_gb": 512, "storage_type": "SSD NVMe", "display_inches": 14.0,
                      "display_resolution": "1920x1080", "gpu": "Intel Iris Xe",
                      "os": "Windows 11 Home", "weight_kg": 1.41, "warranty": "1 year"},
        },
        {
            "title": "Apple MacBook Air 13 M2",
            "model": "MacBook Air 13 M2 (MLY33)",
            "brand": "Apple", "family": "MacBook Air",
            "specs": {"processor": "Apple M2", "ram_gb": 8, "ram_type": "Unified",
                      "storage_gb": 256, "storage_type": "SSD", "display_inches": 13.6,
                      "display_resolution": "2560x1664", "gpu": "Apple M2 (10-core)",
                      "os": "macOS", "weight_kg": 1.24, "warranty": "1 year"},
        },
    ]
}

BASE_PRICES_INR: dict[str, float] = {}
SELLERS: dict[str, list[str]] = {
    "IN": ["Flipkart", "Amazon India", "Croma", "Reliance Digital", "Lenovo India Store"],
    "US": ["Amazon.com", "Best Buy", "Walmart", "Newegg", "B&H Photo"],
    "GB": ["Amazon UK", "Currys", "Argos", "John Lewis"],
    "AE": ["Amazon.ae", "Noon UAE", "Sharaf DG", "Emax"],
    "DE": ["Amazon.de", "MediaMarkt", "Cyberport", "Notebooksbilliger"],
}


def _seed_price(title: str, country: str) -> float:
    digest = int(hashlib.sha256(f"{title}|{country}".encode()).hexdigest(), 16)
    base_inr = 45000 + (digest % 21) * 4000  # 45k-125k INR band
    local = {"IN": 1.0, "US": 1 / 84.0, "GB": 1 / 106.0, "AE": 1 / 22.7, "DE": 1 / 91.0}[country]
    jitter = 0.88 + (digest >> 8) % 25 / 100.0  # +-12% market variation
    return round(base_inr * local * jitter / 10.0) * 10


class DemoProvider(BaseProvider):
    name = "demo"
    is_demo = True

    def is_configured(self) -> bool:
        return True

    def search(self, query: str, country: CountryConfig, page: int = 1) -> ProviderResult:
        catalog = DEMO_CATALOG.get("laptop", [])
        rng = random.Random(hashlib.sha256(f"{query}|{country.code}|{page}".encode()).hexdigest())
        query_lower = (query or "").lower()
        tokens = [t for t in query_lower.replace(",", " ").split() if len(t) > 1]
        listings: list[Listing] = []

        for item in catalog:
            hay = f"{item['title']} {item['model']} {item['brand']} {item['family']}".lower()
            brand = item.get("brand", "").lower()
            family = item.get("family", "").lower()
            brand_requested = any(t in hay for t in tokens) or (brand in query_lower)
            family_requested = family in query_lower or any(t in hay for t in tokens)
            if not (brand_requested or family_requested):
                continue
            if rng.random() < 0.15:
                continue  # simulate partial availability

            country_code = country.code
            currency = country.currency
            price = _seed_price(item["title"], country_code)

            sellers = SELLERS.get(country_code, ["Marketplace"])
            seller_count = rng.randint(1, min(2, len(sellers)))
            chosen = rng.sample(sellers, seller_count)
            for seller in chosen:
                seller_price = round(price * rng.uniform(0.96, 1.05) / 10.0) * 10
                in_country = country_code == "IN"
                listing = Listing(
                    title=item["title"],
                    price=seller_price,
                    currency=currency,
                    country=country_code,
                    seller=seller,
                    marketplace=seller,
                    source_url=(
                        f"https://www.example-demo.local/{country_code.lower()}/"
                        f"{item['model'].replace(' ', '-').lower()}-{seller.replace(' ', '-').lower()}"
                    ),
                    model=item["model"],
                    condition="new",
                    availability="In stock" if rng.random() > 0.12 else "Limited stock",
                    shipping_cost=0.0 if in_country else round(seller_price * rng.uniform(0.01, 0.03), 2),
                    shipping_currency=currency,
                    rating=round(rng.uniform(3.9, 4.8), 1),
                    review_count=rng.randint(12, 2400),
                    specs=dict(item["specs"]),
                    is_demo=True,
                    provider=self.name,
                ).sanitized()
                listings.append(listing)

        if not listings:
            return ProviderResult(self.name, country.code, "ok", [],
                                  detail="No demo items matched this query for this country.")
        return ProviderResult(self.name, country.code, "ok", listings)
