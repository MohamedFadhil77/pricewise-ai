"""Shared pytest fixtures: temp database and controlled demo listings."""
from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

os.environ["DB_URL"] = f"sqlite:///{PROJECT_ROOT / 'data' / 'test_pricewise.db'}"
os.environ.setdefault("DATA_DIR", str(PROJECT_ROOT / "data"))

from database import db as database_db  # noqa: E402


@pytest.fixture(autouse=True)
def temp_database(tmp_path, monkeypatch):
    """Every test gets a fresh temporary SQLite database."""
    test_db = tmp_path / "test.db"
    monkeypatch.setenv("DB_URL", f"sqlite:///{test_db}")
    monkeypatch.setattr(database_db.settings, "db_url", f"sqlite:///{test_db}", raising=False)
    database_db.engine.dispose()
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    test_engine = create_engine(f"sqlite:///{test_db}", future=True)
    database_db.engine = test_engine
    database_db.SessionLocal = sessionmaker(bind=test_engine, expire_on_commit=False, future=True)
    database_db._initialized = False
    database_db.init_db()
    yield


@pytest.fixture
def thinkpad_listings():
    """Two controlled listings: same model, different RAM configs."""
    from providers.base_provider import Listing
    return [
        Listing(
            title="Lenovo ThinkPad E14 Gen 5", price=62000, currency="INR", country="IN",
            seller="Amazon India", marketplace="Amazon", source_url="https://www.amazon.in/dp/DEMO1",
            model="ThinkPad E14 Gen 5",
            specs={"processor": "Intel Core i5-1335U", "ram_gb": 16, "storage_gb": 512,
                   "display_inches": 14.0, "os": "Windows 11 Pro", "warranty": "1 year"},
            provider="demo", is_demo=True,
        ),
        Listing(
            title="Lenovo ThinkPad E14 Gen 5 (8GB)", price=51000, currency="INR", country="IN",
            seller="Flipkart", marketplace="Flipkart", source_url="https://www.flipkart.com/dp/DEMO2",
            model="ThinkPad E14 Gen 5",
            specs={"processor": "Intel Core i5-1335U", "ram_gb": 8, "storage_gb": 512,
                   "display_inches": 14.0, "os": "Windows 11 Pro", "warranty": "1 year"},
            provider="demo", is_demo=True,
        ),
        Listing(
            title="Lenovo ThinkPad E14 Gen 5 US", price=749, currency="USD", country="US",
            seller="Amazon.com", marketplace="Amazon", source_url="https://www.amazon.com/dp/DEMO3",
            model="ThinkPad E14 Gen 5",
            specs={"processor": "Intel Core i5-1335U", "ram_gb": 16, "storage_gb": 512,
                   "display_inches": 14.0, "os": "Windows 11 Pro", "warranty": "1 year"},
            shipping_cost=25, shipping_currency="USD",
            provider="demo", is_demo=True,
        ),
    ]
