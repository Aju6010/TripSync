"""Re-encrypt stored document data with the first key in DOCUMENT_ENCRYPTION_KEYS."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.main import SessionLocal, document_storage, rotate_document_encryption  # noqa: E402
from app.models import Document  # noqa: E402


def main() -> None:
    scanned = rotated = 0
    with SessionLocal() as db:
        for row in db.query(Document).yield_per(10):
            scanned += 1
            stored = document_storage.get(row.storage_key) if row.storage_key else bytes(row.content)
            replacement = rotate_document_encryption(stored)
            if replacement != stored:
                if row.storage_key:
                    document_storage.put(row.storage_key, replacement)
                else:
                    row.content = replacement
                rotated += 1
        db.commit()
    print(f"Documents checked: {scanned}; re-encrypted with active key: {rotated}.")


if __name__ == "__main__":
    main()
