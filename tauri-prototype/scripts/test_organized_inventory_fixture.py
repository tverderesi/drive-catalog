"""Characterize Tk's Organized query with the same fictional files as Tauri."""
import json
import sys
import unittest
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

PROTOTYPE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROTOTYPE.parent))
from app.domain.classification import content_type  # noqa: E402
from app.infrastructure.database import initialize, open_db  # noqa: E402
from app.infrastructure.repository import CatalogRepository  # noqa: E402

CATEGORIES = {
    "disc": "Disc images", "game": "Games", "movie": "Movies & videos",
    "other": "Other", "picture": "Pictures", "software": "Software", "show": "TV shows",
}


class OrganizedInventoryFixtureTest(unittest.TestCase):
    def test_saved_rows_remain_browsable_without_mounted_drives(self):
        fixture = json.loads((PROTOTYPE / "fixtures/organized-inventory.json").read_text(encoding="utf-8"))
        with TemporaryDirectory() as directory:
            root = Path(directory)
            catalog = root / "catalog.sqlite3"
            drives = {row["drive"]: root / "disconnected" / row["drive"] for row in fixture}
            initialize(catalog)
            with closing(open_db(catalog)) as db, db:
                db.executemany("INSERT INTO drives VALUES (?, ?, '')",
                               [(label, str(path)) for label, path in drives.items()])
                rows = [(row["drive"], row["relativePath"], row["sizeBytes"], row["resolution"] or "—")
                        for row in fixture]
                # Tk suppresses music and OS artifacts even when they appear in saved rows.
                rows.extend([("ARCHIVE_01", "Music/Test.flac", 10, "—"),
                             ("ARCHIVE_01", "Pictures/.DS_Store", 10, "—")])
                db.executemany("INSERT INTO files VALUES (?, ?, ?, '', 0, ?)", rows)

            repository = CatalogRepository(catalog)
            found = repository.search("", "", "All types", organized=True)
            expected = sorted((CATEGORIES[row["category"]], row["drive"], row["relativePath"],
                               row["sizeBytes"], row["resolution"] or "—") for row in fixture)
            actual = [(content_type(row["path"], row["root"], row["fields"]), row["drive"],
                       row["path"], row["size"], row["resolution"]) for row in found]
            self.assertEqual(actual, expected)
            filtered = repository.search("station", "ARCHIVE_02", "TV shows", organized=True)
            self.assertEqual([row["path"] for row in filtered],
                             ["TV Shows/Caldera Station/Caldera Station S01E02.mkv"])
            self.assertFalse((root / "disconnected").exists())


if __name__ == "__main__":
    unittest.main()
