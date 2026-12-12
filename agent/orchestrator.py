"""Agent Orchestrator: coordinates parsing -> search -> matching -> reports."""
from __future__ import annotations

from dataclasses import dataclass, field

from agent.report_generator import build_report
from agent.specification_agent import extract_specs, missing_critical_specs
from config.settings import settings
from database import repository
from services.comparison_service import ComparableView, enrich_listings
from services.import_cost_service import estimate_import_cost
from services.search_service import ProviderRegistry, run_search
from agent.task_parser import parse_task
from utils.logger import get_logger

logger = get_logger("agent.orchestrator")


@dataclass
class ResearchResult:
    task_id: int
    parsed_summary: str
    views: list[ComparableView] = field(default_factory=list)
    source_rows: list[dict] = field(default_factory=list)
    report: dict = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)
    used_demo: bool = False


def run_research(request_text: str, use_ai: bool = True,
                 progress_callback=None) -> ResearchResult:
    """Full pipeline for one natural-language research request."""

    def _progress(stage: str, detail: str = "") -> None:
        if progress_callback:
            progress_callback(stage, detail)
        logger.info("Research stage: %s %s", stage, detail)

    _progress("Parsing request")
    task = parse_task(request_text, use_ai=use_ai and settings.has_ai)
    query = task.search_query()
    _progress("Parsed", task.summary())

    task_id = repository.create_task(
        original_request=request_text,
        parsed_product=f"{task.brand or ''} {task.family or ''} {task.category}".strip() or query,
        parsed_summary=task.summary(),
        countries=", ".join(c.code for c in task.countries),
    )

    registry = ProviderRegistry(include_demo=True)
    used_demo = not registry.has_real_provider()
    _progress("Searching providers",
              f"{len(registry.active())} provider(s) x {len(task.countries)} country/countries")

    _, source_rows = run_search(task_id, query, task.countries, pages_per_provider=1)

    reference_specs = extract_specs(query, provided={
        "ram_gb": task.min_ram_gb, "storage_gb": task.min_storage_gb,
        "brand": task.brand, "family": task.family,
    }, category=task.category)

    _progress("Matching and converting prices")
    views = enrich_listings(task_id, reference_specs=reference_specs)
    if not views:
        _progress("No results", "No listings found for this query")
        repository.complete_task(task_id, 0, status="completed")
        result = ResearchResult(task_id=task_id, parsed_summary=task.summary(),
                                source_rows=source_rows)
        result.report = build_report(request_text, task, views, source_rows, [], result.notes)
        return result

    _progress("Estimating import costs")
    for view in views:
        if view.country and view.country != "IN":
            estimate = estimate_import_cost(
                task.category, view.original_price, view.currency, view.shipping_cost,
                view.currency)
            view.landed_cost_inr = estimate.landed_cost_inr
            view.landed_components = {
                "converted": estimate.converted_price_inr,
                "shipping": estimate.shipping_inr,
                "duty": estimate.customs_duty_inr,
                "sws": estimate.social_welfare_surcharge_inr,
                "igst": estimate.igst_inr,
                "unavailable_reason": estimate.unavailable_reason,
                "unconfirmed": estimate.unconfirmed_charges,
            }

    notes: list[str] = []
    for view in views:
        missing = missing_critical_specs(view.specs, task.category)
        if missing:
            notes.append(f"'{view.title[:60]}' is missing: {', '.join(missing)}.")
    if used_demo:
        notes.append("No live provider configured: results are SIMULATED demo data.")
    if any(r["status"] == "error" for r in source_rows):
        failed = {r["provider"] for r in source_rows if r["status"] == "error"}
        notes.append(f"Providers that failed and were skipped: {', '.join(sorted(failed))}.")

    _progress("Building report")
    repository.complete_task(task_id, len(views))
    result = ResearchResult(task_id=task_id, parsed_summary=task.summary(),
                            views=views, source_rows=source_rows,
                            notes=notes, used_demo=used_demo)
    result.report = build_report(request_text, task, views, source_rows, [], notes)
    _progress("Done", f"{len(views)} listings collected")
    return result
