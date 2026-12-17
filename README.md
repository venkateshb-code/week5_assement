# Week 5 Assessment — RAG + Enterprise Data

This folder contains four independent task modules, shared sample data, and runnable demos. It follows the uploaded Week 5 assessment requirements.

## Folder structure

```text
Week5_RAG_Enterprise_Assessment/
├── task1_ingestion/                 # PDF/OCR, DOCX, Excel, hashing, queue API
│   ├── data/                        # 2 PDFs (one scanned), DOCX, Excel (2 sheets)
│   ├── ingest.py
│   └── demo_runs.py
├── task2_hybrid_search/             # BM25 + TF-IDF vector + RRF + reranker
│   └── search.py
├── task3_enterprise_security/       # Safe SQL, routing, RBAC, connector design
│   ├── security.py
│   └── connector_design.md
├── task4_evaluation/                # 15-question golden set + experiments/report
│   ├── evaluate.py
│   └── client_summary.md
├── shared/
├── requirements.txt
└── .env.example
```

## Windows PowerShell setup

Run from this folder:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

If PowerShell blocks activation, use Command Prompt:

```bat
.venv\Scripts\activate.bat
```

Or run the venv interpreter directly without activation:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Python 3.11 or 3.12 is recommended. If `py -3.12` is unavailable, install Python 3.12 first.

## Run the four tasks

From the project root, use separate terminals or run sequentially:

```powershell
python -m task1_ingestion.ingest
python -m task2_hybrid_search.search
python -m task3_enterprise_security.security
python -m task4_evaluation.evaluate
```

Task 1 also exposes an asynchronous in-process queue API:

```powershell
uvicorn task1_ingestion.ingest:app --reload
```

POST `http://127.0.0.1:8000/ingest` with JSON `{}` to enqueue all sample files. The response contains a `task_id`. Poll `GET /ingest/{task_id}` for status.

To demonstrate hash-based change detection:

```powershell
python -m task1_ingestion.demo_runs
```

The demo creates/changes `change_me.txt`; run it after a clean start to see first indexing and subsequent skipping/re-indexing.

## OCR setup

The scanned PDF uses OCR fallback when the PDF text layer is empty. Install the Tesseract OCR application separately and add its install folder to PATH. If needed, set `TESSERACT_CMD` in `.env` and configure `pytesseract.pytesseract.tesseract_cmd` in `task1_ingestion/ingest.py`. If OCR is not installed, the ingestion process records an explanatory placeholder for that scanned page.

## Notes about implementation and honest evaluation

- The assessment permits Celery + Redis **or a simple queue**. Task 1 uses a thread-backed in-process queue so it runs locally without Redis.
- Task 2 uses BM25 and TF-IDF cosine similarity as the vector-search baseline. A SentenceTransformers cross-encoder is used when available; otherwise a deterministic lexical fallback keeps the demo runnable. The first cross-encoder run may download a model.
- Task 3 SQL tools use fixed parameterized SELECT statements and a SQLite database opened in read-only mode. The destructive SQL guard rejects DDL/DML. The connector requirement is fulfilled with a Google Drive sandbox design in `connector_design.md`, including sync cadence and freshness logic.
- Task 4 creates the required 15-question dataset (3 unanswerable), experiment log, failure review and client summary. The script's local metrics are **proxies**, not official RAGAS results. Official RAGAS scoring requires a configured LLM and embedding provider; do not present proxy numbers as RAGAS scores.
- Sample content and records are for demonstration only. Replace them with approved company documents and HR data before client use.
- Never commit `.env`, API keys, passwords, employee data, or generated databases.
