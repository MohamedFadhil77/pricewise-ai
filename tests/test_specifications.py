"""TEST 6: specification extraction and normalization."""
from agent.specification_agent import extract_specs, missing_critical_specs, spec_difference_report


def test_extract_from_title():
    specs = extract_specs("Lenovo ThinkPad E14 16GB 512GB SSD 14 inch Intel Core i5-1335U DDR4")
    assert specs["ram_gb"] == 16
    assert specs["storage_gb"] == 512
    assert specs["display_inches"] == 14.0
    assert specs["processor"]


def test_tb_converted_to_gb():
    specs = extract_specs("Laptop 16GB 1TB SSD")
    assert specs["storage_gb"] == 1024


def test_provider_specs_take_priority():
    specs = extract_specs("Laptop 8GB", provided={"ram_gb": 16})
    assert specs["ram_gb"] == 16


def test_condition_detected_from_text():
    assert extract_specs("ThinkPad used laptop")["condition"] == "used"
    assert extract_specs("ThinkPad new sealed")["condition"] == "new"


def test_missing_critical_reported():
    specs = extract_specs("Generic laptop")
    missing = missing_critical_specs(specs)
    assert "processor" in missing or "ram_gb" in missing


def test_spec_difference_report():
    diffs = spec_difference_report(
        {"ram_gb": 16, "storage_gb": 512, "gpu": "Iris Xe"},
        {"ram_gb": 8, "storage_gb": 512, "gpu": "Iris Xe"})
    assert any("RAM" in d for d in diffs)
    assert len(diffs) == 1


def test_smartphone_and_monitor_schemas():
    phone = extract_specs("Galaxy S24 5G 8GB 256GB", category="smartphone")
    assert "ram_gb" in phone or "storage_gb" in phone
    monitor = extract_specs('Monitor 27 inch 165Hz QHD IPS', category="monitor")
    assert monitor.get("screen_size_inches") == 27.0
