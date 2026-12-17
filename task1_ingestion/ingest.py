"""Multi-format ingestion, OCR fallback, SHA-256 registry and background queue."""
import hashlib, json, re, threading, uuid
from datetime import datetime, timezone
from pathlib import Path
from queue import Queue
from typing import Any
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from shared.config import DATA_DIR, CHUNK_SIZE, CHUNK_OVERLAP

BASE = Path(__file__).resolve().parent
REGISTRY = BASE / "index_registry.json"
CHUNKS_FILE = BASE / "indexed_chunks.json"
ALLOWED_ROLES = ["employee", "hr", "admin"]

def now():
    return datetime.now(timezone.utc).isoformat()

def file_hash(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()

def load_document(path):
    """Return a list of {text, source, page_or_section} records."""
    path = Path(path)
    ext = path.suffix.lower()
    items = []
    if ext == ".pdf":
        import fitz
        pdf = fitz.open(path)
        for page_no, page in enumerate(pdf, 1):
            text = page.get_text("text").strip()
            if not text:
                # OCR fallback for scanned/image-only pages.
                try:
                    import pytesseract
                    from PIL import Image
                    import io
                    pix = page.get_pixmap(matrix=fitz.Matrix(2, 2))
                    image = Image.open(io.BytesIO(pix.tobytes("png")))
                    text = pytesseract.image_to_string(image).strip()
                except Exception as exc:
                    text = f"[OCR unavailable for scanned page: {exc}]"
            items.append({"text": text, "source": path.name, "page_or_section": f"page {page_no}"})
    elif ext == ".docx":
        from docx import Document
        doc = Document(path)
        section = "document"
        for para in doc.paragraphs:
            text = para.text.strip()
            if not text:
                continue
            if para.style and para.style.name.startswith("Heading"):
                section = text
            else:
                items.append({"text": text, "source": path.name, "page_or_section": section})
        for table_no, table in enumerate(doc.tables, 1):
            for row_no, row in enumerate(table.rows, 1):
                items.append({"text": " | ".join(cell.text for cell in row.cells),
                              "source": path.name, "page_or_section": f"table {table_no} row {row_no}"})
    elif ext in (".xlsx", ".xlsm"):
        from openpyxl import load_workbook
        wb = load_workbook(path, data_only=True, read_only=True)
        for ws in wb.worksheets:
            rows = []
            for row in ws.iter_rows(values_only=True):
                values = [str(v) for v in row if v is not None]
                if values:
                    rows.append(" | ".join(values))
            if rows:
                items.append({"text": "\n".join(rows), "source": path.name, "page_or_section": f"sheet {ws.title}"})
    elif ext in (".html", ".htm"):
        from bs4 import BeautifulSoup
        soup = BeautifulSoup(path.read_text(encoding="utf-8", errors="ignore"), "html.parser")
        items.append({"text": soup.get_text(" ", strip=True), "source": path.name, "page_or_section": "HTML"})
    elif ext == ".txt":
        items.append({"text": path.read_text(encoding="utf-8"), "source": path.name, "page_or_section": "text"})
    else:
        raise ValueError(f"Unsupported file type: {ext}")
    return items

def chunk_items(items, chunk_size=CHUNK_SIZE, overlap=CHUNK_OVERLAP):
    result = []
    for item in items:
        words = item["text"].split()
        if not words:
            continue
        step = max(1, chunk_size-overlap)
        for start in range(0, len(words), step):
            text = " ".join(words[start:start+chunk_size])
            if not text:
                continue
            result.append({
                "text": text, "source": item["source"],
                "page_or_section": item["page_or_section"],
                "created_date": now(), "last_synced_at": now(),
                "allowed_roles": ALLOWED_ROLES.copy()
            })
            if start + chunk_size >= len(words):
                break
    return result

def read_json(path, default):
    try: return json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError): return default

def ingest_files(paths=None):
    paths = [Path(p) for p in paths] if paths else sorted(
        p for p in DATA_DIR.iterdir() if p.is_file() and p.suffix.lower() in {".pdf",".docx",".xlsx",".xlsm",".html",".htm",".txt"}
    )
    registry = read_json(REGISTRY, {})
    all_chunks = read_json(CHUNKS_FILE, [])
    indexed, skipped = [], []
    for path in paths:
        digest = file_hash(path)
        key = str(path.resolve())
        old = registry.get(key)
        if old and old.get("hash") == digest:
            skipped.append(path.name)
            continue
        # Replace old chunks from this source; don't duplicate on re-index.
        all_chunks = [c for c in all_chunks if c["source"] != path.name]
        docs = load_document(path)
        chunks = chunk_items(docs)
        all_chunks.extend(chunks)
        registry[key] = {
            "hash": digest, "file_name": path.name,
            "pages": len(docs), "created_date": old.get("created_date", now()) if old else now(),
            "last_synced_at": now()
        }
        indexed.append({"file": path.name, "chunks": len(chunks)})
    REGISTRY.write_text(json.dumps(registry, indent=2), encoding="utf-8")
    CHUNKS_FILE.write_text(json.dumps(all_chunks, indent=2), encoding="utf-8")
    return {"indexed": indexed, "skipped": skipped, "total_chunks": len(all_chunks)}

# Simple in-process background queue: POST returns immediately with a task id.
app = FastAPI(title="Week 5 Ingestion API")
_jobs, _queue = {}, Queue()
def _worker():
    while True:
        task_id, paths = _queue.get()
        try:
            _jobs[task_id] = {"status":"running"}
            _jobs[task_id] = {"status":"completed", "result":ingest_files(paths)}
        except Exception as exc:
            _jobs[task_id] = {"status":"failed", "error":str(exc)}
        finally: _queue.task_done()
threading.Thread(target=_worker, daemon=True).start()

class IngestRequest(BaseModel):
    paths: list[str] | None = None

@app.post("/ingest", status_code=202)
def start_ingestion(request: IngestRequest):
    paths = request.paths
    if paths:
        for p in paths:
            if not Path(p).is_file():
                raise HTTPException(400, f"File not found: {p}")
    task_id = str(uuid.uuid4())
    _jobs[task_id] = {"status":"queued"}
    _queue.put((task_id, paths))
    return {"task_id":task_id, "status":"queued"}

@app.get("/ingest/{task_id}")
def ingestion_status(task_id: str):
    if task_id not in _jobs: raise HTTPException(404, "Unknown task id")
    return {"task_id":task_id, **_jobs[task_id]}

if __name__ == "__main__":
    print("Run 1:", ingest_files())
    print("Run 2:", ingest_files())
