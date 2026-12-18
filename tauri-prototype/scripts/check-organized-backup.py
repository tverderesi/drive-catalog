"""Compare the standalone Organized backup command with Tk using fictional rows."""
import hashlib
import subprocess
import sys
import json
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.domain.classification import content_type
from app.infrastructure.database import initialize, open_db
from app.infrastructure.repository import CatalogRepository


def inspect(binary, database, offset, count, query, *, ok=True):
    result = subprocess.run(
        [binary, "--inspect-tk-organized-backup", database, str(offset), str(count), query],
        text=True, capture_output=True, timeout=10, check=False,
    )
    if not ok:
        assert result.returncode == 2 and not result.stdout, result
        return None
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


def checks(binary, folder):
    source, backup = folder / "source.sqlite3", folder / "backup.sqlite3"
    offline = folder / "absent-volume"
    initialize(source)
    repository = CatalogRepository(source)
    first = "Other/998.mkv"
    second = "Other/999.mkv"
    with closing(open_db(source)) as db, db:
        db.execute("INSERT INTO drives VALUES ('OFFLINE', ?, '')", (str(offline),))
        db.executemany("INSERT INTO files VALUES ('OFFLINE', ?, 10, '', 0, '—')",
                       [(f"Other/{number:03}.mkv",) for number in range(110)])
        db.executemany("INSERT INTO files VALUES ('OFFLINE', ?, ?, '', 0, ?)",
                       [(first, 900, "1080P"), (second, 1200, "2160P")])
    for path, label in [(first, "Fixture Aurum Alpha"), (second, "Fixture Aurum Beta")]:
        repository.update_metadata("OFFLINE", path, {"Title": label, "Category": "Software",
                                                    "Notes": "Must not be projected"})

    # Tk retrieves the same title hits despite unrelated filenames and the absent drive.
    tk_rows = repository.search("aurum", "OFFLINE", "Software", organized=True)
    expected = [{
        "drive": row["drive"], "relativePath": row["path"], "sizeBytes": row["size"],
        "category": content_type(row["path"], row["root"], row["fields"]),
        "resolution": row["resolution"],
    } for row in tk_rows]
    assert [row["relativePath"] for row in expected] == [first, second]

    # Nonportable paths and invalid JSON must not leak into the projection or
    # make a valid page unreadable. Add these only after asking Tk for its result.
    with closing(open_db(source)) as db, db:
        for path, fields in [
            ("C:\\fixture\\file.mkv", '{"Title":"Aurum bad path","Category":"Software"}'),
            ("Other/malformed.mkv", "{invalid"),
            ("Other/inferred.mkv", '{"Title":"Aurum with no explicit category"}'),
        ]:
            db.execute("INSERT INTO files VALUES ('OFFLINE', ?, 10, '', 0, '—')", (path,))
            db.execute("INSERT INTO file_details VALUES ('OFFLINE', ?, ?, NULL)", (path, fields))

    # Produce a standalone copy using SQLite backup; never copy a live DB file.
    with backup.open("xb"):
        pass
    with closing(open_db(source)) as db, closing(open_db(backup)) as copy:
        db.backup(copy)
        assert copy.execute("PRAGMA journal_mode = DELETE").fetchone()[0] == "delete"

    def digest(path):
        return hashlib.sha256(path.read_bytes()).digest()

    originals = {path: digest(path) for path in [source, backup]}
    assert inspect(binary, backup, 0, 1, "AURUM") == expected[:1]
    assert inspect(binary, backup, 1, 1, "aurum") == expected[1:]
    assert inspect(binary, backup, 2, 1, "aurum") == []
    assert inspect(binary, backup, 0, 10, "Must not be projected") == []
    assert inspect(binary, backup, 0, 10, "999.mkv") == []
    inspect(binary, source, 0, 5, "aurum", ok=False)
    inspect(binary, backup, 0, 101, "aurum", ok=False)
    inspect(binary, backup, 0, 5, "", ok=False)
    missing = folder / "not-a-catalog"
    inspect(binary, missing, 0, 5, "aurum", ok=False)
    assert not offline.exists() and not missing.exists()
    assert all(digest(path) == initial for path, initial in originals.items())
    assert all(not backup.with_name(backup.name + suffix).exists()
               for suffix in ("-wal", "-shm", "-journal"))


if __name__ == "__main__":
    with TemporaryDirectory(prefix="drive-catalog-organized-") as directory:
        checks(Path(sys.argv[1]).resolve(strict=True), Path(directory))
    print("Tk and the native Organized backup projection agree; database bytes unchanged.")
