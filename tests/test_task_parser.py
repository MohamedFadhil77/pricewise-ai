"""TEST 1 & 2: task parsing - ThinkPad, RAM and SSD requirements."""
from agent.task_parser import parse_task_deterministic


def test_parse_thinkpad():
    task = parse_task_deterministic("Find me a Lenovo ThinkPad laptop with 16 GB RAM and 512 GB SSD.")
    assert task.brand == "Lenovo"
    assert task.family == "Thinkpad" or (task.family or "").lower() == "thinkpad"
    assert task.category == "laptop"
    assert task.min_ram_gb == 16
    assert task.min_storage_gb == 512


def test_parse_ram_and_storage_requirements():
    task = parse_task_deterministic("Laptop with 16 GB RAM and 1 TB SSD under $1000 in USA.")
    assert task.min_ram_gb == 16
    assert task.min_storage_gb == 1024
    assert task.budget == 1000
    assert task.budget_currency == "USD"


def test_parse_countries_and_budget():
    task = parse_task_deterministic("Find a Dell laptop under 60000 INR in India and UAE.")
    assert {c.code for c in task.countries} == {"IN", "AE"}
    assert task.budget == 60000
    assert task.budget_currency == "INR"


def test_ambiguous_request_asks_clarification():
    task = parse_task_deterministic("help")
    assert task.clarification_questions, "Short vague requests should ask for clarification"
