from pathlib import Path
PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "task1_ingestion" / "data"
CHUNK_SIZE = 256
CHUNK_OVERLAP = 40
