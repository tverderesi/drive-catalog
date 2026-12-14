"""Generate a new catalog for the Tauri/Tk interop test; never overwrite."""
import json
import sqlite3
from contextlib import closing
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.infrastructure.database import initialize, open_db
from app.infrastructure.repository import CatalogRepository


def create_fixture(destination):
    destination.parent.mkdir(parents=True, exist_ok=True)
    # Exclusive creation ensures we never write a pre-existing user catalog.
    with destination.open("xb"):
        pass
    initialize(destination)
    with closing(open_db(destination)) as db, db:
        for drive in ("Z-SAMPLE", "A-SAMPLE"):
            db.execute("INSERT INTO drives VALUES (?, ?, ?)", (drive, "/fixture-only/synthetic-root", "fixture"))
        for drive, path, size, title in (
            ("Z-SAMPLE", "private-folder/movie.mkv", 720, None),
            ("A-SAMPLE", "private-folder/episode-two.mkv", 402, "Old title"),
            ("A-SAMPLE", "private-folder/episode-one.mkv", 401, "Original title"),
        ):
            db.execute("INSERT INTO files VALUES (?, ?, ?, ?, ?, ?)", (drive, path, size, path, 0, ""))
            db.execute("INSERT INTO file_details VALUES (?, ?, ?, ?)",
                       (drive, path, json.dumps({"Title": title, "Notes": "not part of the projection"}), None))
    repository = CatalogRepository(destination)
    repository.update_metadata("A-SAMPLE", "private-folder/episode-two.mkv", {"Title": "Edited in Tk"})


def create_backup(source, backup):
    with backup.open("xb"):
        pass
    with closing(open_db(source)) as original, closing(sqlite3.connect(backup)) as destination:
        original.backup(destination)
        assert destination.execute("PRAGMA journal_mode = DELETE").fetchone() == ("delete",)


if __name__ == "__main__":
    source = Path(sys.argv[1])
    create_fixture(source)
    if len(sys.argv) == 3:
        create_backup(source, Path(sys.argv[2]))
