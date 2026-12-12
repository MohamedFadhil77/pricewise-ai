"""Small shared helpers."""
from __future__ import annotations

import hashlib
import re
from datetime import datetime, timezone


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def parse_iso(ts: str | None) -> datetime | None:
    if not ts:
        return None
    try:
        return datetime.fromisoformat(ts)
    except ValueError:
        return None


def stable_hash(*parts: str) -> str:
    joined = "|".join(p.strip().lower() for p in parts if p)
    return hashlib.sha256(joined.encode("utf-8")).hexdigest()[:24]


def normalize_whitespace(text: str | None) -> str:
    if not text:
        return ""
    return re.sub(r"\s+", " ", text).strip()


GB_UNITS = {"gb", "gigabyte", "gigabytes"}
TB_UNITS = {"tb", "terabyte", "terabytes"}


def storage_to_gb(value: float, unit: str) -> float | None:
    unit = (unit or "").lower()
    if unit in GB_UNITS:
        return value
    if unit in TB_UNITS:
        return value * 1024
    return None
