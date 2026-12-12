"""Disposable on-disk fixture tests for reviewed single-file renames."""
import os
import sqlite3
import unittest
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from app.application.rename_file import apply_rename, plan_rename
from app.application.scanner import scan
from app.domain.classification import identify
from app.infrastructure.database import initialize, open_db
from app.infrastructure.repository import CatalogRepository


class RenameFileTest(unittest.TestCase):
    def setUp(self):
        scratch_dir = TemporaryDirectory()
        self.addCleanup(scratch_dir.cleanup)
        scratch = scratch_dir.name
        self.root = Path(scratch).resolve() / "drive"
        self.root.mkdir()
        self.db = self.root.parent / "catalog.sqlite3"
        self.relative = "Old name.1080p.mkv"
        self.original = self.root / self.relative
        self.original.write_bytes(b"movie bytes")
        initialize(self.db)
        self.scan()

    def scan(self, replace=False):
        with patch("app.application.scanner.shutil.which", return_value=None):
            scan(self.db, "Archive", self.root, lambda *_: None, replace=replace)

    def keys(self):
        with closing(open_db(self.db)) as db:
            return [row["path"] for row in db.execute("SELECT path FROM files ORDER BY path")]

    def test_rename_keeps_suffix_bytes_metadata_art_and_reindex(self):
        repo = CatalogRepository(self.db)
        repo.update_metadata("Archive", self.relative, {"Genre": "Drama"}, artwork=b"fake art")
        plan = plan_rename(self.db, "Archive", self.relative, "New name.720p")
        self.assertEqual(plan.destination, "New name.720p.mkv")
        self.assertTrue(self.original.exists())
        self.assertEqual(self.keys(), [self.relative])
        result = apply_rename(self.db, plan)
        self.assertFalse(self.original.exists())
        self.assertEqual((self.root / result).read_bytes(), b"movie bytes")
        self.assertEqual(self.keys(), [result])
        with closing(open_db(self.db)) as db:
            current = db.execute("SELECT match_key, quality, resolution FROM files").fetchone()
            self.assertEqual(tuple(current), identify(result))
        for _ in range(2):
            _, details = repo.file_details("Archive", result)
            self.assertIn('"Genre": "Drama"', details["fields"])
            self.assertEqual(details["artwork"], b"fake art")
            self.scan(replace=True)

    def test_portable_invalid_and_case_only_names(self):
        for name in ("../bad", "sub/name", "sub\\name", "CON", "trail.", "", "old NAME.1080P",
                     "bad\x00name", "COM¹", "x" * 252):
            with self.subTest(name=name), self.assertRaises(ValueError):
                plan_rename(self.db, "Archive", self.relative, name)
        self.assertEqual(self.keys(), [self.relative])

    def test_rejects_companion_and_late_casefold_collision(self):
        companion = self.original.with_suffix(".en.srt")
        companion.write_bytes(b"subs")
        with self.assertRaisesRegex(OSError, "companion"):
            plan_rename(self.db, "Archive", self.relative, "New name")
        companion.unlink()
        plan = plan_rename(self.db, "Archive", self.relative, "New name")
        collision = self.root / "NEW NAME.MKV"
        collision.write_bytes(b"untouched")
        with self.assertRaises(FileExistsError):
            apply_rename(self.db, plan)
        self.assertEqual(collision.read_bytes(), b"untouched")
        self.assertEqual(self.original.read_bytes(), b"movie bytes")
        self.assertEqual(self.keys(), [self.relative])

    def test_rejects_file_changes_after_preview(self):
        plan = plan_rename(self.db, "Archive", self.relative, "New name")
        info = self.original.stat()
        os.utime(self.original, ns=(info.st_atime_ns, info.st_mtime_ns + 3_000_000_000))
        with self.assertRaisesRegex(OSError, "changed"):
            apply_rename(self.db, plan)
        self.assertTrue(self.original.exists())
        self.assertFalse((self.root / plan.destination).exists())
        self.assertEqual(self.keys(), [self.relative])

    def test_rejects_replaced_symlink_target_after_scan(self):
        outside = self.root.parent / "not-on-drive"
        outside.write_bytes(self.original.read_bytes())
        self.original.unlink()
        try:
            self.original.symlink_to(outside)
        except (NotImplementedError, OSError):
            self.skipTest("Symlink creation is unavailable")
        with self.assertRaises(OSError):
            plan_rename(self.db, "Archive", self.relative, "New name")
        self.assertEqual(outside.read_bytes(), b"movie bytes")
        self.assertEqual(self.keys(), [self.relative])

    @unittest.skipIf(os.name == "nt", "Windows always uses its native non-overwriting rename")
    def test_unsupported_exclusive_rename_leaves_files_and_catalog_unchanged(self):
        plan = plan_rename(self.db, "Archive", self.relative, "New name")
        with patch("app.infrastructure.filesystem.sys.platform", "fixture-no-exclusive"), \
                patch("app.infrastructure.filesystem._rename_reserved") as fallback:
            with self.assertRaisesRegex(OSError, "exclusive rename"):
                apply_rename(self.db, plan)
            fallback.assert_not_called()
        self.assertEqual(self.original.read_bytes(), b"movie bytes")
        self.assertFalse((self.root / plan.destination).exists())
        self.assertEqual(self.keys(), [self.relative])

    def test_database_failure_restores_original(self):
        class FailingCommit(sqlite3.Connection):
            def __exit__(self, kind, value, trace):
                if kind is None:
                    self.rollback()
                    raise sqlite3.OperationalError("fixture commit failure")
                return super().__exit__(kind, value, trace)

        plan = plan_rename(self.db, "Archive", self.relative, "New name")
        connection = sqlite3.connect(self.db, factory=FailingCommit)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        with patch("app.application.rename_file.open_db", return_value=connection):
            with self.assertRaisesRegex(sqlite3.OperationalError, "fixture commit failure"):
                apply_rename(self.db, plan)
        self.assertEqual(self.original.read_bytes(), b"movie bytes")
        self.assertFalse((self.root / plan.destination).exists())
        self.assertEqual(self.keys(), [self.relative])
