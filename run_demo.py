"""Run a local exam session against a temporary snapshot of the supplied database."""
import os
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path

import uvicorn


def main():
    source = Path(__file__).resolve().parent / "data" / "qazaq_republic.db"
    if not source.is_file():
        raise SystemExit("Missing data/qazaq_republic.db. Extract the complete project first.")
    with tempfile.TemporaryDirectory(prefix="qr-exam-") as folder:
        target = Path(folder) / "exam.db"
        with closing(sqlite3.connect(source.as_uri()+"?mode=ro", uri=True)) as src, \
             closing(sqlite3.connect(target)) as dst:
            src.backup(dst)
        os.environ["QR_DB"] = str(target)
        os.environ["QR_BACKUP_DIR"] = str(Path(folder) / "backups")
        import app
        print("Exam mode. Orders and manual backups in this session are temporary.")
        uvicorn.run(app.app, host="127.0.0.1", port=8000)


if __name__ == "__main__":
    main()
