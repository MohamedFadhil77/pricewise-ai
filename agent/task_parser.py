"""Task Understanding Agent: turns natural-language requests into structured tasks.

Deterministic regex parser always runs; when a Gemini key is configured the
LLM refines the parse. Anything ambiguous is surfaced as clarification
questions instead of guessed.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from config.countries import resolve_countries, CountryConfig
from config.settings import settings
from utils.logger import get_logger

logger = get_logger("agent.task_parser")

CATEGORIES = {
    "laptop": ["laptop", "notebook", "macbook", "thinkpad", "chromebook", "ultrabook"],
    "smartphone": ["phone", "smartphone", "iphone", "android", "galaxy", "pixel"],
    "monitor": ["monitor", "display panel", "screen"],
}

KNOWN_BRANDS = [
    "lenovo", "dell", "hp", "apple", "asus", "acer", "msi", "samsung", "microsoft",
    "lg", "razer", "xiaomi", "honor", "huawei", "toshiba", "fujitsu", "google",
]

RAM_RE = re.compile(r"(\d{1,3})\s*(gb|tb)?\s*(?:of\s*)?(ram|memory)\b|(\d{1,3})\s*(gb|tb)\s*(?:ram|memory)", re.I)
SSD_RE = re.compile(r"(\d{1,4})\s*(gb|tb)\s*(ssd|hdd|storage|drive|disk)", re.I)
BUDGET_RE = re.compile(
    r"(?:under|below|less than|max(?:imum)?|up to|budget(?: of)?|<=?)\s*"
    r"(?:[$£€₹]|inr|usd|eur|gbp|aed)?\s*([\d,]+(?:\.\d+)?)\s*([kK])?"
    r"|(?:[$£€₹]|inr|usd|eur|gbp|aed)\s*([\d,]+(?:\.\d+)?)\s*([kK])?\s*(?:or less|budget|max)?", re.I)
CURRENCY_SYMBOLS = {"$": "USD", "£": "GBP", "€": "EUR", "₹": "INR"}
CURRENCY_WORDS = {"usd": "USD", "inr": "INR", "eur": "EUR", "gbp": "GBP", "aed": "AED"}


@dataclass
class ParsedTask:
    original_request: str
    raw_query: str
    category: str = "laptop"
    brand: str | None = None
    family: str | None = None
    model: str | None = None
    min_ram_gb: int | None = None
    min_storage_gb: float | None = None
    budget: float | None = None
    budget_currency: str | None = None
    country_ids: list[str] = field(default_factory=list)
    countries: list[CountryConfig] = field(default_factory=list)
    compare_currency: str = "INR"
    criteria: list[str] = field(default_factory=list)
    clarification_questions: list[str] = field(default_factory=list)
    parser_used: str = "deterministic"

    @property
    def is_ambiguous(self) -> bool:
        return not self.raw_query or bool(self.clarification_questions)

    def summary(self) -> str:
        parts = [f"Product: {self.brand or 'any'} {self.family or ''} {self.category}".strip()]
        if self.min_ram_gb:
            parts.append(f"RAM: at least {self.min_ram_gb} GB")
        if self.min_storage_gb:
            parts.append(f"Storage: at least {self.min_storage_gb:g} GB")
        if self.budget:
            parts.append(f"Budget: {self.budget} {self.budget_currency or ''}".strip())
        if self.countries:
            parts.append("Countries: " + ", ".join(c.name for c in self.countries))
        parts.append(f"Compare in: {self.compare_currency}")
        return " | ".join(parts)

    def search_query(self) -> str:
        tokens = [t for t in [self.brand, self.family, self.model, self.category] if t]
        seen: set[str] = set()
        unique = [t for t in tokens if not (t.lower() in seen or seen.add(t.lower()))]
        return " ".join(unique) if unique else self.raw_query


def _clean_text(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def _parse_country_list(text: str) -> list[str]:
    matched: list[str] = []
    lower = text.lower()
    candidates = [
        ("india", "IN"), ("usa", "US"), ("u.s.", "US"), ("united states", "US"),
        ("america", "US"), (" uk", "GB"), ("uk", "GB"), ("united kingdom", "GB"),
        ("britain", "GB"), ("uae", "AE"), ("dubai", "AE"), ("emirates", "AE"),
        ("germany", "DE"), ("deutschland", "DE"),
    ]
    for pattern, code in candidates:
        if pattern in lower and code not in matched:
            matched.append(code)
    if not matched and re.search(r"\b(in|across|from)\s+(india|usa|uk|uae|germany)\b", lower):
        pass
    return matched


def _parse_budget(text: str) -> tuple[float | None, str | None]:
    match = BUDGET_RE.search(text)
    if not match:
        return None, None
    value_str = match.group(1) or match.group(3)
    symbol = match.group(0)
    if not value_str:
        return None, None
    value = float(value_str.replace(",", ""))
    if match.group(2) or (match.group(4) or "").lower() == "k":
        value *= 1000
    currency = None
    for sym, code in CURRENCY_SYMBOLS.items():
        if sym in symbol:
            currency = code
            break
    if currency is None:
        for word, code in CURRENCY_WORDS.items():
            if re.search(rf"\b{word}\b", text.lower()):
                currency = code
                break
    return value, currency


def parse_task_deterministic(text: str) -> ParsedTask:
    text = _clean_text(text or "")
    task = ParsedTask(original_request=text, raw_query=text)

    lowered = text.lower()
    for category, keywords in CATEGORIES.items():
        if any(k in lowered for k in keywords):
            task.category = category
            break

    for brand in KNOWN_BRANDS:
        if re.search(rf"\b{brand}\b", lowered):
            task.brand = brand.capitalize()
            break

    if task.category == "laptop":
        families = ["thinkpad", "macbook air", "macbook pro", "macbook", "ideapad",
                    "inspiron", "pavilion", "surface", "vivobook", "zenbook", "nitro"]
        for family in families:
            if family in lowered:
                task.family = family.title()
                break

    if match := RAM_RE.search(text):
        task.min_ram_gb = int(match.group(1) or match.group(4))
    if match := SSD_RE.search(text):
        value, unit = float(match.group(1)), match.group(2).lower()
        task.min_storage_gb = value * 1024 if unit == "tb" else value

    task.budget, task.budget_currency = _parse_budget(text)

    codes = _parse_country_list(text)
    if codes:
        task.country_ids = codes
        task.countries = resolve_countries(codes)
    else:
        task.countries = resolve_countries(None)

    if "cheapest" in lowered or "lowest price" in lowered:
        task.criteria.append("price")
    if "warranty" in lowered:
        task.criteria.append("warranty")
    if "import" in lowered:
        task.criteria.append("import-cost")

    if not task.brand and not task.family and len(text.split()) <= 3:
        task.clarification_questions.append(
            "Which product or brand should I search for? (e.g. 'Lenovo ThinkPad')")
    return task


def _gemini_refine(task: ParsedTask) -> ParsedTask:
    """Ask Gemini to fill in fields the deterministic parser may have missed."""
    try:
        import google.generativeai as genai
        genai.configure(api_key=settings.gemini_api_key)
        model = genai.GenerativeModel(settings.gemini_model)
        prompt = (
            "Extract structured product-search parameters from this request. "
            "Respond with ONLY a JSON object with keys: brand, family, model, "
            "min_ram_gb, min_storage_gb, budget, budget_currency, countries "
            "(array of IN/US/GB/AE/DE codes). Use null for unknown values.\n\n"
            f"Request: {task.original_request}"
        )
        response = model.generate_content(prompt)
        import json
        data = json.loads(re.sub(r"^```(?:json)?|```$", "", response.text.strip(), flags=re.M))
        task.brand = task.brand or (data.get("brand") or None)
        task.family = task.family or (data.get("family") or None)
        task.model = task.model or (data.get("model") or None)
        task.min_ram_gb = task.min_ram_gb or data.get("min_ram_gb")
        task.min_storage_gb = task.min_storage_gb or data.get("min_storage_gb")
        task.budget = task.budget if task.budget is not None else data.get("budget")
        task.budget_currency = task.budget_currency or data.get("budget_currency")
        if data.get("countries"):
            task.country_ids = data["countries"]
            task.countries = resolve_countries(task.country_ids)
        task.parser_used = "gemini+ deterministic"
    except Exception as exc:
        logger.warning("Gemini refinement failed, keeping deterministic parse: %s", type(exc).__name__)
    return task


def parse_task(text: str, use_ai: bool = True) -> ParsedTask:
    task = parse_task_deterministic(text)
    if use_ai and settings.has_ai and text:
        task = _gemini_refine(task)
    return task
