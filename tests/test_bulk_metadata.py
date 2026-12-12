"""Bulk catalog metadata applies selected fields or rolls back the whole set."""
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from app.infrastructure.database import initialize, open_db
from app.infrastructure.repository import CatalogRepository


class BulkMetadataTests(unittest.TestCase):
    def test_bulk_keeps_unchecked_fields_artwork_and_rolls_back_on_stale_key(self):
        with TemporaryDirectory() as temporary:
            dbfile = Path(temporary) / "test.sqlite3"
            initialize(dbfile)
            repository = CatalogRepository(dbfile)
            paths = ("Example.S01E02.mkv", "Example.S01E04.mkv")
            with closing(open_db(dbfile)) as db, db:
                db.execute("INSERT INTO drives VALUES (?,?,?)", ("Archive", temporary, "fixture"))
                for i, path in enumerate(paths):
                    db.execute("INSERT INTO files VALUES (?,?,?,?,?,?)", ("Archive", path, 10, path, 0, ""))
                    db.execute("INSERT INTO file_details VALUES (?,?,?,?)",
                               ("Archive", path, f'{{"Title":"Episode {i}"}}', b"fake poster"))
            entries = [("Archive", path) for path in paths]
            self.assertEqual(repository.update_metadata_batch(entries, {"Genre": "Drama", "Show": "Example"}), 2)
            with self.assertRaises(ValueError):
                repository.update_metadata_batch([entries[0], ("Archive", "missing.mkv")], {"Genre": "Comedy"})
            with self.assertRaises(ValueError):
                repository.update_metadata_batch(entries, {"Title": "not safe for multiple files"})
            for i, path in enumerate(paths):
                details = repository.file_details("Archive", path)[1]
                self.assertIn(f"Episode {i}", details["fields"])
                self.assertIn("Drama", details["fields"])
                self.assertEqual(details["artwork"], b"fake poster")
