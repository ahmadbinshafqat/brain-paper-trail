import re
from datetime import datetime, date
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any
from pypdf import PdfReader

MONEY_RE = re.compile(r"(?<!\w)([$€£])?\s*(-?\d{1,3}(?:,\d{3})*|\d+)(?:\.(\d{2}))?(?!\w)")
DATE_PATTERNS = [
    "%Y-%m-%d",
    "%m/%d/%Y",
    "%m/%d/%y",
    "%d/%m/%Y",
    "%d/%m/%y",
    "%b %d, %Y",
    "%B %d, %Y",
]
TOTAL_KEYWORDS = ("total", "amount due", "balance due", "grand total")
SUBTOTAL_KEYWORDS = ("subtotal", "sub total", "net amount")
TAX_KEYWORDS = ("tax", "vat", "gst", "sales tax")
SKIP_ITEM_WORDS = (
    "receipt", "invoice", "subtotal", "sub total", "tax", "total", "amount due",
    "balance due", "date", "merchant", "vendor", "bill to", "ship to", "payment",
    "card", "cash", "change", "thank", "phone", "email", "address"
)


def extract_text_from_pdf(path: str | Path) -> str:
    reader = PdfReader(str(path))
    pages = []
    for page in reader.pages:
        pages.append(page.extract_text() or "")
    return "\n".join(pages).strip()


def _money_to_float(match: re.Match[str]) -> float | None:
    number = match.group(2).replace(",", "")
    cents = match.group(3) or "00"
    try:
        return float(Decimal(f"{number}.{cents}"))
    except InvalidOperation:
        return None


def _find_money(line: str) -> list[tuple[float, str | None]]:
    values = []
    for m in MONEY_RE.finditer(line):
        val = _money_to_float(m)
        if val is not None:
            values.append((val, m.group(1)))
    return values


def _parse_date(text: str) -> date | None:
    candidates = re.findall(
        r"\b(?:\d{4}-\d{1,2}-\d{1,2}|\d{1,2}/\d{1,2}/\d{2,4}|(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*\s+\d{1,2},\s+\d{4})\b",
        text,
        flags=re.IGNORECASE,
    )
    for raw in candidates:
        normalized = re.sub(r"Sept", "Sep", raw, flags=re.IGNORECASE)
        for fmt in DATE_PATTERNS:
            try:
                return datetime.strptime(normalized, fmt).date()
            except ValueError:
                continue
    return None


def _detect_currency(text: str) -> str:
    if "€" in text:
        return "EUR"
    if "£" in text:
        return "GBP"
    if "$" in text:
        return "USD"
    return "USD"


def _merchant(lines: list[str]) -> str | None:
    for line in lines[:8]:
        clean = line.strip(" -:\t")
        if len(clean) >= 2 and not any(k in clean.lower() for k in ("receipt", "invoice", "date", "tax id")):
            if not _find_money(clean):
                return clean[:255]
    return lines[0][:255] if lines else None


def _amount_for_keywords(lines: list[str], keywords: tuple[str, ...]) -> float | None:
    found = []
    for line in lines:
        lower = line.lower()
        if any(k in lower for k in keywords):
            monies = _find_money(line)
            if monies:
                found.append(monies[-1][0])
    return found[-1] if found else None


def _parse_line_items(lines: list[str]) -> list[dict[str, Any]]:
    items = []
    for line in lines:
        lower = line.lower().strip()
        if not lower or any(word in lower for word in SKIP_ITEM_WORDS):
            continue
        monies = _find_money(line)
        if not monies:
            continue
        amount = monies[-1][0]
        description = MONEY_RE.sub("", line).strip(" .:-\t")
        if len(description) < 2:
            continue
        quantity = None
        unit_price = None
        qty_match = re.search(r"\b(\d+(?:\.\d+)?)\s*(?:x|@)\s*[$€£]?\s*(\d+(?:\.\d{2})?)", line, re.IGNORECASE)
        if qty_match:
            quantity = float(qty_match.group(1))
            unit_price = float(qty_match.group(2))
            description = re.sub(r"\b\d+(?:\.\d+)?\s*(?:x|@)\s*[$€£]?\s*\d+(?:\.\d{2})?", "", description, flags=re.IGNORECASE).strip(" .:-\t")
        items.append({
            "description": description[:500],
            "quantity": quantity,
            "unit_price": unit_price,
            "amount": amount,
        })
    return items[:100]


def parse_receipt_text(text: str) -> dict[str, Any]:
    lines = [re.sub(r"\s+", " ", l).strip() for l in text.splitlines()]
    lines = [l for l in lines if l]
    subtotal = _amount_for_keywords(lines, SUBTOTAL_KEYWORDS)
    tax = _amount_for_keywords(lines, TAX_KEYWORDS)
    total = _amount_for_keywords(lines, TOTAL_KEYWORDS)
    if total is None:
        all_money = [v for line in lines for v, _ in _find_money(line)]
        total = max(all_money) if all_money else None
    items = _parse_line_items(lines)
    return {
        "merchant": _merchant(lines),
        "purchase_date": _parse_date(text),
        "subtotal": subtotal,
        "tax": tax,
        "total": total,
        "currency": _detect_currency(text),
        "line_items": items,
        "raw_text": text,
    }


def parse_pdf(path: str | Path) -> dict[str, Any]:
    text = extract_text_from_pdf(path)
    if not text:
        return {
            "merchant": None,
            "purchase_date": None,
            "subtotal": None,
            "tax": None,
            "total": None,
            "currency": "USD",
            "line_items": [],
            "raw_text": "",
            "warning": "No selectable text found. This PDF may be a scan and need OCR.",
        }
    return parse_receipt_text(text)
