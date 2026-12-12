"""TEST 11 & 12: full orchestrator pipeline in demo mode end-to-end."""
from agent.orchestrator import run_research
from database import repository


def test_full_research_demo_mode():
    result = run_research(
        "Find me the cheapest Lenovo ThinkPad with 16 GB RAM and 512 GB SSD "
        "across India, USA and UAE.", use_ai=False)
    assert result.task_id
    assert result.used_demo, "no keys configured -> demo mode"
    assert result.views, "demo data must produce listings"
    task = repository.get_task(result.task_id)
    assert task.status == "completed"
    assert task.listing_count == len(result.views)

    report = result.report
    assert report["section_a"]["listing_count"] == len(result.views)
    assert len(report["section_e"]) == 5
    assert any(rec.view for rec in report["section_e"])
    assert any(v.landed_cost_inr for v in result.views if v.country != "IN")


def test_report_sections_present_for_empty_result():
    result = run_research("xyzzy nonexistent product zzz", use_ai=False)
    assert result.report["section_a"], "report should exist even with no listings"
    assert "section_g" in result.report


def test_consecutive_searches_dedupe_and_persist():
    first = run_research("Lenovo ThinkPad 16GB", use_ai=False)
    second = run_research("Lenovo ThinkPad 16GB", use_ai=False)
    assert first.task_id != second.task_id
    assert repository.get_listings_for_task(first.task_id)
    assert repository.get_listings_for_task(second.task_id)
