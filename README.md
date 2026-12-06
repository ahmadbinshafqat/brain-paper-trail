# Paper Trail

Upload a PDF receipt or invoice and get a clean, searchable line-item breakdown with totals, taxes, merchant, and date extracted into structured data.

## Architecture

```mermaid
flowchart TD
    U[User Browser] -->|Upload PDF| F[FastAPI Web App]
    F -->|Save original file| FS[Local uploads/ folder]
    F -->|Extract text| P[pypdf PDF Reader]
    P -->|Raw text| E[Receipt Parser Heuristics]
    E -->|Document + Line Items| DB[(SQLite database)]
    U -->|View results page| F
    U -->|Download JSON| J[JSON endpoint]
    J --> DB
```

## What works in this MVP

- Upload a PDF receipt/invoice from the homepage.
- Extracts PDF text locally using `pypdf`.
- Parses merchant, purchase date, subtotal, tax, total, currency, and likely line items using practical receipt/invoice heuristics.
- Stores parsed records in SQLite.
- Shows a human-readable results page.
- Provides a JSON download endpoint for each parsed document.
- Includes a sample PDF generator script for quick local testing.

## Requirements

- Python 3.11+

## Run locally

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python scripts/create_sample_pdf.py
uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000 and upload `sample_receipt.pdf`, which is generated in the project root by the sample script.

## Environment variables

Copy `.env.example` to `.env` if you want to customize settings.

| Variable | Default | Description |
| --- | --- | --- |
| `DATABASE_URL` | `sqlite:///./paper_trail.db` | SQLAlchemy database URL. SQLite is recommended for the MVP. |
| `UPLOAD_DIR` | `uploads` | Local folder where uploaded PDFs are stored. |
| `MAX_UPLOAD_MB` | `10` | Maximum accepted PDF upload size in megabytes. |

## Smoke test

After installing dependencies, run:

```bash
python scripts/create_sample_pdf.py
python scripts/smoke_test.py
```

The smoke test imports the app parser and verifies the sample receipt can be parsed into merchant, totals, and line items.

## Notes on extraction quality

This MVP intentionally avoids paid OCR or LLM services. It works best with digitally generated PDFs that contain selectable text. Scanned image-only receipts generally require OCR, which is outside this local-only MVP.
