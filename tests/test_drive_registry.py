import sqlite3
import unittest
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from app.application.scanner import scan
from app.domain.drive_labels import next_label
from app.infrastructure.database import initialize, open_db
from app.infrastructure.drive_registry import DriveRegistry


class DriveRegistryTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.db = Path(directory.name) / "catalog.sqlite3"
        self.root = Path(directory.name) / "test-volume"
        self.root.mkdir()
        initialize(self.db)
        self.registry = DriveRegistry(self.db)

    def seed(self):
        with closing(open_db(self.db)) as db, db:
            db.executemany("INSERT INTO drives VALUES (?, ?, ?)",
                           (("Old", str(self.root), "fixture"), ("sw-001", "/not-mounted", "fixture")))
            db.execute("INSERT INTO files VALUES ('Old', 'setup.exe', 8, 'setup', 0, '')")
            db.execute("INSERT INTO file_details VALUES ('Old', 'setup.exe', '{}', X'4142')")
            db.execute("INSERT INTO metadata_overrides VALUES ('Old', 'setup.exe', '{\"Title\":\"Catalog title\"}', X'4142')")

    def test_suggestion_and_inventory_counts(self):
        self.seed()
        self.assertEqual(self.registry.suggested_category("Old"), "Software")
        self.assertEqual(next_label("Software", ["Sw-001"]), "SW-002")
        self.assertEqual([(r["label"], r["files"], r["bytes"]) for r in self.registry.rows()],
                         [("Old", 1, 8), ("sw-001", 0, 0)])

    def test_rename_preserves_metadata_and_rescan_without_touching_file(self):
        self.seed()
        original = self.root / "setup.exe"
        original.write_bytes(b"original")
        self.assertEqual(self.registry.rename("Old", "SW-002"), "SW-002")
        with closing(open_db(self.db)) as db:
            self.assertEqual(tuple(db.execute("SELECT drive, artwork FROM file_details").fetchone()),
                             ("SW-002", b"AB"))
            self.assertEqual(db.execute("PRAGMA foreign_key_check").fetchall(), [])
        scan(self.db, "SW-002", self.root, lambda *_: None, replace=True)
        with closing(open_db(self.db)) as db:
            row = db.execute("SELECT drive, fields, artwork FROM file_details").fetchone()
            self.assertEqual((row["drive"], row["artwork"]), ("SW-002", b"AB"))
            self.assertIn("Catalog title", row["fields"])
        self.assertEqual(original.read_bytes(), b"original")

    def test_collisions_reserved_labels_and_missing_rows_are_rejected(self):
        self.seed()
        for label in ("SW-001", " All Drives ", "bad\nlabel"):
            with self.assertRaises(ValueError):
                self.registry.rename("Old", label)
        with self.assertRaises(ValueError):
            self.registry.rename("Unknown", "SW-003")
        with self.assertRaises(ValueError):
            scan(self.db, "SW-001", self.root, lambda *_: None)
        self.assertEqual(self.registry.rows()[0]["label"], "Old")

    def test_rename_rolls_back_every_table_if_metadata_update_fails(self):
        self.seed()
        with closing(open_db(self.db)) as db, db:
            db.execute("""CREATE TRIGGER fail_override BEFORE UPDATE ON metadata_overrides
                          BEGIN SELECT RAISE(ABORT, 'fixture rollback'); END""")
        with self.assertRaises(sqlite3.IntegrityError):
            self.registry.rename("Old", "SW-002")
        with closing(open_db(self.db)) as db:
            self.assertEqual(db.execute("SELECT drive FROM files").fetchone()[0], "Old")
            self.assertEqual(db.execute("SELECT drive FROM file_details").fetchone()[0], "Old")
            self.assertEqual(db.execute("SELECT drive FROM metadata_overrides").fetchone()[0], "Old")
            self.assertEqual(db.execute("PRAGMA foreign_key_check").fetchall(), [])

    def test_registry_window_copies_and_opens_selected_drive(self):
        import tkinter as tk
        from tkinter import ttk
        from app.ui.drive_registry import open_drive_registry

        try:
            root = tk.Tk()
        except tk.TclError:
            self.skipTest("Drive registry UI requires a display")
        self.addCleanup(root.destroy)
        self.seed()
        viewed = []
        window = open_drive_registry(root, self.registry, lambda *_: None, viewed.append,
                                     lambda size: f"{size} B", lambda: True)
        root.update()
        content = window.winfo_children()[0]
        table = next(child for child in content.winfo_children() if isinstance(child, ttk.Treeview))
        table.selection_set(table.get_children()[0])
        buttons = next(child for child in content.winfo_children() if isinstance(child, ttk.Frame))
        by_label = {button["text"]: button for button in buttons.winfo_children()}
        by_label["Copy label"].invoke()
        self.assertEqual(root.clipboard_get(), "Old")
        by_label["View files"].invoke()
        self.assertEqual(viewed, ["Old"])
        self.assertFalse(window.winfo_exists())
