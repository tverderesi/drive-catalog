"""Compare the standalone Duplicate Review command on a disposable Tk backup."""
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.infrastructure.database import initialize, open_db
from app.infrastructure.repository import CatalogRepository


def inspect(binary, backup, offset=0, limit=1, title="", drive="", category="", *, ok=True):
    result = subprocess.run(
        [binary, "--inspect-tk-duplicate-backup", backup, str(offset), str(limit), title, drive, category],
        text=True, capture_output=True, timeout=10, check=False,
    )
    if not ok:
        assert result.returncode == 2 and not result.stdout, result
        return None
    # An older native entry point may launch the GUI instead of recognizing the flag;
    # allow a terminal-only baseline harness to fail closed explicitly.
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


def check(binary, folder):
    source, backup = folder / "source.sqlite3", folder / "backup.sqlite3"
    absent = folder / "absent"
    initialize(source)
    pair_key = "video:late pair|2024"
    low, high = "Other/lower.mkv", "Other/higher.mkv"
    with closing(open_db(source)) as db, db:
        db.executemany("INSERT INTO drives VALUES (?, ?, '')",
                       [(drive, str(absent / drive)) for drive in ["OFFLINE-A", "OFFLINE-B"]])
        earlier = [(drive, f"Movies/earlier-{index:04}.mkv", 12, f"video:earlier {index:04}|2024", 720, "720P")
                   for index in range(1000) for drive in ["OFFLINE-A", "OFFLINE-B"]]
        pair = [("OFFLINE-A", low, 100, pair_key, 720, "720P"),
                ("OFFLINE-B", high, 200, pair_key, 1080, "1080P")]
        distinct = [("OFFLINE-A", "Movies/director-cut.mkv", 110, "video:late pair director cut|2024", 1080, "1080P"),
                    ("OFFLINE-A", "Series/episode-01.mkv", 120, "episode:series|s01e01", 1080, "1080P"),
                    ("OFFLINE-A", "Series/episode-02.mkv", 120, "episode:series|s01e02", 1080, "1080P")]
        large = [("OFFLINE-A", f"Other/large/{index:03}.mkv", index, "video:oversized|2024", 720, "720P")
                 for index in range(52)]
        db.executemany("INSERT INTO files VALUES (?, ?, ?, ?, ?, ?)", earlier + pair + distinct + large)
    repo = CatalogRepository(source)
    repo.update_metadata("OFFLINE-A", low, {"Title": "Fictional Aurum", "Category": "Software",
                                           "Notes": "Do not export these notes"})
    repo.update_metadata("OFFLINE-B", high, {"Title": "Different name", "Category": "Pictures"})
    tk = repo.search("fictional aurum", "OFFLINE-A", "Software", reviewing=True)
    assert [(row["drive"], row["path"], row["quality"]) for row in tk] == [
        ("OFFLINE-B", high, 1080), ("OFFLINE-A", low, 720)]
    with backup.open("xb"):
        pass
    with closing(open_db(source)) as db, closing(open_db(backup)) as copy:
        db.backup(copy)
        assert copy.execute("PRAGMA journal_mode = DELETE").fetchone()[0] == "delete"
    originals = {path: path.read_bytes() for path in (source, backup)}
    expected = {"matchKey": pair_key, "totalCopies": 2, "complete": True, "copies": [
        {"drive": row["drive"], "relativePath": row["path"], "sizeBytes": row["size"],
         "resolution": row["resolution"], "quality": row["quality"]} for row in tk]}
    assert inspect(binary, backup, title="FICTIONAL AURUM", drive="OFFLINE-A", category="Software") == {
        "groups": [expected], "hasMore": False}
    assert inspect(binary, backup, title="aurum", drive="OFFLINE-B") == {"groups": [], "hasMore": False}
    assert inspect(binary, backup, title="aurum", category="Pictures") == {"groups": [], "hasMore": False}
    assert inspect(binary, backup, title="do not export") == {"groups": [], "hasMore": False}
    assert inspect(binary, backup, 1000) == {"groups": [expected], "hasMore": True}
    before = inspect(binary, backup, 999)
    assert before["hasMore"] and before["groups"][0]["totalCopies"] == len(before["groups"][0]["copies"]) == 2
    capped = inspect(binary, backup, 1001)
    assert not capped["hasMore"] and len(capped["groups"]) == 1
    assert capped["groups"][0]["totalCopies"] == 52 and len(capped["groups"][0]["copies"]) == 50
    assert capped["groups"][0]["complete"] is False
    assert inspect(binary, backup, 1002) == {"groups": [], "hasMore": False}
    inspect(binary, source, ok=False)
    inspect(binary, backup, limit=26, ok=False)
    inspect(binary, backup, category="Not a catalog category", ok=False)
    missing = folder / "missing.sqlite3"
    inspect(binary, missing, ok=False)
    assert not absent.exists() and not missing.exists()
    for path, initial in originals.items():
        assert path.read_bytes() == initial
        assert all(not path.with_name(path.name + suffix).exists() for suffix in ("-journal", "-wal", "-shm"))


if __name__ == "__main__":
    with TemporaryDirectory(prefix="drive-catalog-duplicate-") as directory:
        check(Path(sys.argv[1]).resolve(strict=True), Path(directory))
    print("Tk and native Duplicate Review agree on the late offline pair; group bounds and unchanged bytes verified.")
