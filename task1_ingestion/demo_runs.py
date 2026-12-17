from pathlib import Path
from ingest import ingest_files, DATA_DIR
# Run 1 indexes all sample files; Run 2 skips unchanged files.
print("RUN 1", ingest_files())
print("RUN 2", ingest_files())
# Demonstrate change detection without modifying original sample:
sample = DATA_DIR / "change_me.txt"
sample.write_text("Initial sample content for hashing demonstration.", encoding="utf-8")
print("RUN 3 before change", ingest_files([sample]))
sample.write_text("Updated sample content. This file alone must be re-indexed.", encoding="utf-8")
print("RUN 3 after change", ingest_files([sample]))
