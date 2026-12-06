import json
import os
import shutil
from datetime import date, datetime
from pathlib import Path
from uuid import uuid4
from fastapi import Depends, FastAPI, File, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import desc
from sqlalchemy.orm import Session
from app.config import get_settings
from app.database import Base, engine, get_db
from app.models import Document, LineItem
from app.parser import parse_pdf

settings = get_settings()
Base.metadata.create_all(bind=engine)
Path(settings.upload_dir).mkdir(parents=True, exist_ok=True)

templates = Jinja2Templates(directory="app/templates")
app = FastAPI(title="Paper Trail", description="Local PDF receipt parser", version="0.1.0")


def _json_default(value):
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    return str(value)


def _document_payload(document: Document) -> dict:
    return {
        "id": document.id,
        "filename": document.filename,
        "uploaded_at": document.uploaded_at.isoformat(),
        "status": document.status,
        "merchant": document.merchant,
        "purchase_date": document.purchase_date.isoformat() if document.purchase_date else None,
        "subtotal": document.subtotal,
        "tax": document.tax,
        "total": document.total,
        "currency": document.currency,
        "line_items": [
            {
                "id": item.id,
                "description": item.description,
                "quantity": item.quantity,
                "unit_price": item.unit_price,
                "amount": item.amount,
            }
            for item in document.line_items
        ],
    }


@app.get("/", response_class=HTMLResponse)
def index(request: Request, db: Session = Depends(get_db)):
    documents = db.query(Document).order_by(desc(Document.uploaded_at)).limit(10).all()
    return templates.TemplateResponse("index.html", {"request": request, "documents": documents})


@app.post("/upload")
def upload_receipt(file: UploadFile = File(...), db: Session = Depends(get_db)):
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Please upload a PDF file.")

    max_bytes = settings.max_upload_mb * 1024 * 1024
    safe_name = os.path.basename(file.filename).replace(" ", "_")
    stored_name = f"{uuid4().hex}_{safe_name}"
    path = Path(settings.upload_dir) / stored_name

    size = 0
    with path.open("wb") as buffer:
        while True:
            chunk = file.file.read(1024 * 1024)
            if not chunk:
                break
            size += len(chunk)
            if size > max_bytes:
                buffer.close()
                path.unlink(missing_ok=True)
                raise HTTPException(status_code=413, detail=f"File exceeds {settings.max_upload_mb} MB limit.")
            buffer.write(chunk)

    parsed = parse_pdf(path)
    document = Document(
        filename=file.filename,
        status="processed" if parsed.get("raw_text") else "processed_with_warnings",
        merchant=parsed.get("merchant"),
        purchase_date=parsed.get("purchase_date"),
        subtotal=parsed.get("subtotal"),
        tax=parsed.get("tax"),
        total=parsed.get("total"),
        currency=parsed.get("currency") or "USD",
        extracted_json=json.dumps(parsed, default=_json_default, indent=2),
    )
    db.add(document)
    db.flush()
    for item in parsed.get("line_items", []):
        db.add(LineItem(
            document_id=document.id,
            description=item.get("description") or "Unknown item",
            quantity=item.get("quantity"),
            unit_price=item.get("unit_price"),
            amount=item.get("amount"),
        ))
    db.commit()
    return RedirectResponse(url=f"/documents/{document.id}", status_code=303)


@app.get("/documents/{document_id}", response_class=HTMLResponse)
def document_result(document_id: int, request: Request, db: Session = Depends(get_db)):
    document = db.get(Document, document_id)
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    raw = json.loads(document.extracted_json or "{}")
    return templates.TemplateResponse("result.html", {"request": request, "document": document, "raw": raw})


@app.get("/documents/{document_id}/json")
def document_json(document_id: int, db: Session = Depends(get_db)):
    document = db.get(Document, document_id)
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    payload = _document_payload(document)
    payload["raw_extraction"] = json.loads(document.extracted_json or "{}")
    headers = {"Content-Disposition": f"attachment; filename=paper-trail-document-{document.id}.json"}
    return JSONResponse(payload, headers=headers)


@app.get("/health")
def health():
    return {"ok": True}
