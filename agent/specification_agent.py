"""Specification Extraction Agent: normalize spec dicts per product category.

Each category defines its own schema; unknown fields are preserved so new
categories can be added without breaking existing data.
"""
from __future__ import annotations

import re

LAPTOP_KEYS = [
    "brand", "family", "model", "model_number",
    "processor", "processor_generation", "processor_model",
    "ram_gb", "ram_type", "storage_gb", "storage_type",
    "display_inches", "display_resolution", "display_technology",
    "gpu", "battery_wh", "os", "weight_kg", "warranty", "condition",
]
SMARTPHONE_KEYS = [
    "brand", "model", "processor", "ram_gb", "storage_gb", "display_inches",
    "camera_mp", "battery_mah", "os", "network", "condition",
]
MONITOR_KEYS = [
    "brand", "model", "screen_size_inches", "resolution", "refresh_rate_hz",
    "panel_type", "response_time_ms", "connectivity", "condition",
]

CATEGORY_KEYS = {
    "laptop": LAPTOP_KEYS,
    "smartphone": SMARTPHONE_KEYS,
    "monitor": MONITOR_KEYS,
}

_RAM_PATTERNS = [re.compile(r"(\d{1,3})\s*gb\s*(?:ram|memory)", re.I),
                 re.compile(r"(?:ram|memory)[:\s]*(\d{1,3})\s*gb", re.I)]
_STORAGE_PATTERNS = [re.compile(r"(\d{1,4})\s*(tb|gb)\s*(?:ssd|hdd|storage)", re.I),
                     re.compile(r"(?:ssd|storage)[:\s]*(\d{1,4})\s*(tb|gb)", re.I)]
_SCREEN_RE = re.compile(r"(\d{2}(?:\.\d)?)\s*(?:inch|\"|″|-inch)", re.I)
_CPU_RE = re.compile(r"(intel core i[3579][- ]?\w{4,8}|amd ryzen [3579] \w{4,8}|apple (m\d(?: pro|max)?)|snapdragon \w+)", re.I)
_RAM_TYPE_RE = re.compile(r"\b(DDR[3455X]*|LPDDR[45X]+)\b", re.I)
_GPU_RE = re.compile(r"(rtx \d{4}|gtx \d{4}|iris xe|radeon \w+|arc \w+|apple m\d)", re.I)


def _first_number(text: str, patterns: list[re.Pattern]) -> float | None:
    for pattern in patterns:
        if match := pattern.search(text):
            try:
                value = float(match.group(1))
            except (ValueError, IndexError):
                continue
            if "tb" in match.group(0).lower():
                value *= 1024
            return value
    return None


def extract_specs(title: str, description: str | None = None,
                  provided: dict | None = None, category: str = "laptop") -> dict:
    """Merge provider-supplied specs with patterns found in title/description."""
    specs: dict = {}
    text = f"{title or ''} {description or ''}"
    if provided:
        specs.update({k: v for k, v in provided.items() if v not in (None, "")})

    if specs.get("ram_gb") is None:
        specs["ram_gb"] = _first_number(text, _RAM_PATTERNS)
        if specs["ram_gb"] is None:
            capacity_matches = re.findall(r"(\d{1,4})\s*(tb|gb)(?!\s*(?:ssd|hdd|storage|drive|disk))",
                                          text, re.I)
            if capacity_matches:
                value, unit = float(capacity_matches[0][0]), capacity_matches[0][1].lower()
                specs["ram_gb"] = value * 1024 if unit == "tb" else value
    if specs.get("storage_gb") is None:
        specs["storage_gb"] = _first_number(text, _STORAGE_PATTERNS)
        if specs["storage_gb"] is None and specs.get("ram_gb") is not None:
            capacities = re.findall(r"(\d{1,4})\s*(gb|tb)", text, re.I)
            if len(capacities) >= 2:
                value, unit = float(capacities[1][0]), capacities[1][1].lower()
                specs["storage_gb"] = value * 1024 if unit == "tb" else value
    if category == "monitor":
        if specs.get("screen_size_inches") is None and (match := _SCREEN_RE.search(text)):
            specs["screen_size_inches"] = float(match.group(1))
    elif specs.get("display_inches") is None and (match := _SCREEN_RE.search(text)):
        specs["display_inches"] = float(match.group(1))
    if specs.get("processor") is None and (match := _CPU_RE.search(text)):
        specs["processor"] = match.group(0).strip().title()
    if specs.get("ram_type") is None and (match := _RAM_TYPE_RE.search(text)):
        specs["ram_type"] = match.group(1).upper()
    if specs.get("gpu") is None and (match := _GPU_RE.search(text)):
        specs["gpu"] = match.group(0).strip().title()

    if "condition" not in specs or not specs.get("condition"):
        lowered = text.lower()
        specs["condition"] = "used" if "used" in lowered or "refurb" in lowered else "new"

    keys = CATEGORY_KEYS.get(category, LAPTOP_KEYS)
    normalized = {k: specs[k] for k in keys if specs.get(k) not in (None, "")}
    for k, v in specs.items():
        if k not in normalized and v not in (None, ""):
            normalized[k] = v
    return normalized


def missing_critical_specs(specs: dict | None, category: str = "laptop") -> list[str]:
    specs = specs or {}
    critical = {
        "laptop": ["processor", "ram_gb", "storage_gb"],
        "smartphone": ["processor", "ram_gb", "storage_gb"],
        "monitor": ["screen_size_inches", "resolution"],
    }.get(category, ["processor", "ram_gb", "storage_gb"])
    return [key for key in critical if specs.get(key) in (None, "")]


def spec_difference_report(specs_a: dict | None, specs_b: dict | None) -> list[str]:
    from agent.product_matcher import _describe_diff
    all_keys = sorted(set((specs_a or {}).keys()) | set((specs_b or {}).keys()))
    diffs = []
    for key in all_keys:
        va, vb = (specs_a or {}).get(key), (specs_b or {}).get(key)
        if va != vb and (va is not None or vb is not None):
            diffs.append(_describe_diff(key, va, vb))
    return diffs
