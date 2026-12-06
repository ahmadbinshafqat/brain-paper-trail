from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.parser import parse_pdf  # noqa: E402

sample = ROOT / "sample_receipt.pdf"
if not sample.exists():
    raise SystemExit("sample_receipt.pdf not found. Run: python scripts/create_sample_pdf.py")

parsed = parse_pdf(sample)
assert parsed["merchant"] == "Corner Market", parsed
assert parsed["total"] == 26.18, parsed
assert parsed["subtotal"] == 24.24, parsed
assert parsed["tax"] == 1.94, parsed
assert len(parsed["line_items"]) >= 3, parsed
print("Smoke test passed.")
