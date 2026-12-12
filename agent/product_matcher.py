"""Product Matching Agent: decide whether two listings refer to the same product.

Purely deterministic (spec-vector comparison) so results are explainable.
"""
from __future__ import annotations

from dataclasses import dataclass
from difflib import SequenceMatcher

MATCH_EXACT = "exact"
MATCH_SIMILAR = "similar"
MATCH_RELATED = "related"
MATCH_NOT_COMPARABLE = "not_comparable"


@dataclass
class MatchVerdict:
    match_class: str
    confidence: float
    differences: list[str]


def _norm(text: str | None) -> str:
    return (text or "").lower().replace("-", " ").strip()


def _title_similarity(a: str, b: str) -> float:
    return SequenceMatcher(None, _norm(a), _norm(b)).ratio()


CRITICAL_SPEC_KEYS = ["processor", "ram_gb", "storage_gb", "display_inches", "gpu"]
SECONDARY_SPEC_KEYS = ["ram_type", "storage_type", "display_resolution", "os", "warranty", "weight_kg"]


def compare_listings(specs_a: dict | None, specs_b: dict | None,
                     title_a: str, title_b: str) -> MatchVerdict:
    """Classify two listings' equivalence from specs + titles."""
    title_sim = _title_similarity(title_a, title_b)
    if not specs_a and not specs_b:
        if title_sim >= 0.85:
            return MatchVerdict(MATCH_EXACT, title_sim, [])
        if title_sim >= 0.65:
            return MatchVerdict(MATCH_SIMILAR, title_sim, ["Specifications unavailable; matched on title only."])
        return MatchVerdict(MATCH_NOT_COMPARABLE, title_sim, ["No specifications available to compare."])

    differences: list[str] = []
    critical_equal = 0
    critical_total = 0
    for key in CRITICAL_SPEC_KEYS:
        va, vb = (specs_a or {}).get(key), (specs_b or {}).get(key)
        if va is None or vb is None:
            continue
        critical_total += 1
        if va == vb:
            critical_equal += 1
        else:
            differences.append(_describe_diff(key, va, vb))

    for key in SECONDARY_SPEC_KEYS:
        va, vb = (specs_a or {}).get(key), (specs_b or {}).get(key)
        if va is not None and vb is not None and va != vb:
            differences.append(_describe_diff(key, va, vb))

    if critical_total == 0:
        if title_sim >= 0.85:
            return MatchVerdict(MATCH_EXACT, title_sim * 0.9, ["No comparable specs; matched on title."])
        return MatchVerdict(MATCH_NOT_COMPARABLE, title_sim, ["No comparable specifications."])

    critical_ratio = critical_equal / critical_total
    if critical_ratio == 1.0:
        return MatchVerdict(MATCH_EXACT, max(0.9, title_sim), differences)
    if critical_ratio >= 0.6:
        return MatchVerdict(MATCH_SIMILAR, 0.5 + critical_ratio * 0.4, differences)
    if critical_ratio >= 0.25:
        return MatchVerdict(MATCH_RELATED, 0.25 + critical_ratio * 0.4, differences)
    if title_sim >= 0.6:
        return MatchVerdict(MATCH_RELATED, min(0.5, 0.2 + title_sim * 0.3), differences)
    return MatchVerdict(MATCH_NOT_COMPARABLE, critical_ratio, differences)


def _describe_diff(key: str, va, vb) -> str:
    labels = {
        "processor": "Processor", "ram_gb": "RAM", "storage_gb": "Storage",
        "display_inches": "Display size", "gpu": "Graphics", "ram_type": "RAM type",
        "storage_type": "Storage type", "display_resolution": "Display resolution",
        "os": "Operating system", "warranty": "Warranty", "weight_kg": "Weight",
    }
    return f"{labels.get(key, key)}: {va} vs {vb}"
