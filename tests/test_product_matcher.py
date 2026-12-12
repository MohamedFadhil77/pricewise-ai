"""TEST 5 & 6: product matching - different RAM configs, missing specs."""
from agent.product_matcher import (
    MATCH_EXACT, MATCH_NOT_COMPARABLE, MATCH_SIMILAR, compare_listings,
)


def test_different_ram_is_not_exact_match():
    specs_16 = {"processor": "Intel Core i5-1335U", "ram_gb": 16, "storage_gb": 512}
    specs_8 = {"processor": "Intel Core i5-1335U", "ram_gb": 8, "storage_gb": 512}
    verdict = compare_listings(specs_16, specs_8, "ThinkPad E14", "ThinkPad E14")
    assert verdict.match_class != MATCH_EXACT
    assert any("RAM" in d for d in verdict.differences)


def test_identical_configs_match_exactly():
    specs = {"processor": "Intel Core i5-1335U", "ram_gb": 16, "storage_gb": 512}
    verdict = compare_listings(specs, dict(specs), "ThinkPad E14", "ThinkPad E14")
    assert verdict.match_class == MATCH_EXACT


def test_missing_specifications_handled():
    verdict = compare_listings(None, None, "ThinkPad E14 Gen 5",
                               "ThinkPad E14 Gen 5")
    assert verdict.match_class in (MATCH_EXACT, MATCH_NOT_COMPARABLE, MATCH_SIMILAR)


def test_related_models_classified():
    specs_a = {"processor": "Intel Core i5-1335U", "ram_gb": 16, "storage_gb": 512}
    specs_b = {"processor": "Intel Core i7-1355U", "ram_gb": 8, "storage_gb": 256}
    verdict = compare_listings(specs_a, specs_b, "ThinkPad E14", "ThinkPad E14")
    assert verdict.match_class in (MATCH_SIMILAR, "related")
