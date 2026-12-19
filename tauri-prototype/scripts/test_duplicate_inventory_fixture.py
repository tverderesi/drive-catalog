"""Characterize the fixture against Tk's actual Duplicate Review query."""
import json
import sys
import unittest
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

PROTOTYPE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROTOTYPE.parent))

from app.domain.classification import identify
from app.infrastructure.database import initialize, open_db
from app.infrastructure.repository import CatalogRepository


class DuplicateInventoryFixtureTest(unittest.TestCase):
    def test_tk_matches_one_copy_and_returns_all_members(self):
        rows = json.loads((PROTOTYPE / "fixtures/duplicate-inventory.json").read_text(encoding="utf-8"))
        with TemporaryDirectory() as directory:
            folder = Path(directory)
            path = folder / "catalog.sqlite3"
            absent = folder / "absent"
            initialize(path)
            with closing(open_db(path)) as db, db:
                db.executemany("INSERT INTO drives VALUES (?, ?, '')",
                               [(drive, str(absent / drive)) for drive in sorted({row["drive"] for row in rows})])
                for row in rows:
                    key, quality, resolution = identify(Path(row["relativePath"]).name)
                    self.assertEqual((key, quality, resolution),
                                     (row["matchKey"], row["quality"], row["resolution"] or "—"))
                    db.execute("INSERT INTO files VALUES (?, ?, ?, ?, ?, ?)",
                               (row["drive"], row["relativePath"], row["sizeBytes"], key, quality, resolution))
            repo = CatalogRepository(path)
            actual = repo.search("720p", "ARCHIVE_02", "Movies & videos", reviewing=True)
            self.assertEqual([r["drive"] for r in actual], ["ARCHIVE_01", "ARCHIVE_02"])
            self.assertEqual([(r["quality"], r["best"], r["lowest"]) for r in actual],
                             [(1080, 1080, 720), (720, 1080, 720)])
            self.assertEqual(repo.search("720p", "ARCHIVE_01", "Movies & videos", reviewing=True), [])
            self.assertEqual(repo.search("director cut", "", "All types", reviewing=True), [])
            self.assertEqual(repo.search("s01e02", "", "TV shows", reviewing=True), [])
            counts = [(r["match_key"], r["quality"]) for r in repo.search("", "", "All types", reviewing=True)]
            self.assertEqual(len(counts), 6)
            self.assertEqual(len(set(key for key, _ in counts)), 3)
            self.assertFalse(absent.exists())


if __name__ == "__main__":
    unittest.main()
