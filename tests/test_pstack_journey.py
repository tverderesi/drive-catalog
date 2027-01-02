"""PStack: real scan, catalog-only edit, failed rescan, offline read and copy."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from app.application.copy_files import copy_catalog_files
from app.application.service import CatalogService
from app.infrastructure.database import initialize

ROOT = Path(__file__).resolve().parents[1]


class OfflineCatalogJourney(unittest.TestCase):
    def test_scanned_title_survives_failed_rescan_offline_reopen_and_reconnect(self):
        with TemporaryDirectory() as temporary:
            base = Path(temporary).resolve()
            drive = base / "fixture-private-mount"
            other = base / "second-drive"
            destination = base / "copies"
            for folder in (drive, other, destination):
                folder.mkdir()
            data = b"synthetic original bytes"
            original = drive / "report.txt"
            original.write_bytes(data)
            (drive / "Music").mkdir()
            (drive / "Music" / "excluded.txt").write_text("not indexed", encoding="utf-8")
            (other / "report.txt").write_bytes(b"other source")
            database = base / "catalog.sqlite3"
            initialize(database)
            service = CatalogService(database)
            with patch("app.application.scanner.shutil.which", return_value=None):
                self.assertEqual(service.scan_drive("Archive", drive, lambda *_: None), 1)
                self.assertEqual(service.scan_drive("Other", other, lambda *_: None), 1)
            service.update_metadata("Archive", "report.txt", {"Title": "Fixture title", "Notes": "private-note-marker"})
            self.assertEqual(original.read_bytes(), data)
            self.assertEqual(service.repository.summary()[:2], (["Archive", "Other"], 2))
            # Interrupt after the rescan transaction has begun; it cannot replace
            # the existing catalog with a partial inventory.
            (drive / "new.txt").write_text("fresh fixture", encoding="utf-8")

            def interrupted(_count, relative, _total):
                if relative is not None:
                    raise RuntimeError("synthetic scan interruption")

            with patch("app.application.scanner.shutil.which", return_value=None):
                with self.assertRaisesRegex(RuntimeError, "synthetic scan interruption"):
                    service.scan_drive("Archive", drive, interrupted, replace=True)
            self.assertEqual(service.repository.summary()[:2], (["Archive", "Other"], 2))
            self.assertFalse(service.repository.search("new.txt", "Archive", "All types"))
            self.assertEqual(json.loads(service.repository.file_details("Archive", "report.txt")[1]["fields"])["Title"], "Fixture title")

            parked = base / "unplugged"
            drive.rename(parked)
            reopened = CatalogService(database)
            self.assertEqual(reopened.repository.summary()[:2], (["Archive", "Other"], 2))
            self.assertEqual(json.loads(reopened.repository.file_details("Archive", "report.txt")[1]["fields"])["Notes"], "private-note-marker")
            with self.assertRaises(OSError):
                reopened.scan_drive("Archive", drive, lambda *_: None, replace=True)
            denied = copy_catalog_files(database, [("Archive", "report.txt")], destination)
            self.assertFalse(denied.copied)
            self.assertEqual(len(denied.failed), 1)
            self.assertIn("Reconnect", denied.failed[0].error)
            self.assertEqual(list(destination.iterdir()), [])

            before = database.read_bytes()
            frames = [
                {"jsonrpc": "2.0", "id": 1, "method": "initialize",
                 "params": {"protocolVersion": "2025-11-25", "capabilities": {},
                            "clientInfo": {"name": "fixture", "version": "1"}}},
                {"jsonrpc": "2.0", "method": "notifications/initialized"},
                {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
                {"jsonrpc": "2.0", "id": 3, "method": "tools/call",
                 "params": {"name": "search_files", "arguments": {"query": "Fixture title", "drive": "Archive"}}},
                {"jsonrpc": "2.0", "id": 4, "method": "tools/call",
                 "params": {"name": "search_files", "arguments": {"query": "private-note-marker"}}},
            ]
            result = subprocess.run([sys.executable, str(ROOT / "drive_catalog.py"), "--mcp", "--catalog", str(database)],
                                    cwd=base, input="".join(json.dumps(frame) + "\n" for frame in frames),
                                    text=True, capture_output=True, timeout=10, check=True)
            hello, listed, found, private = map(json.loads, result.stdout.splitlines())
            self.assertEqual(hello["id"], 1)
            self.assertEqual([tool["name"] for tool in listed["result"]["tools"]], ["list_drives", "search_files"])
            self.assertTrue(all(tool["annotations"]["readOnlyHint"] for tool in listed["result"]["tools"]))
            self.assertEqual(found["result"]["structuredContent"]["files"][0]["relative_path"], "report.txt")
            self.assertEqual(found["result"]["structuredContent"]["files"][0]["drive"], "Archive")
            self.assertEqual(found["result"]["structuredContent"]["files"][0]["size_bytes"], len(data))
            self.assertEqual(len(found["result"]["structuredContent"]["files"]), 1)
            self.assertEqual(private["result"]["structuredContent"]["files"], [])
            for sensitive in ("fixture-private-mount", "private-note-marker", data.decode(), "other source"):
                self.assertNotIn(sensitive, result.stdout)
            self.assertEqual(result.stderr, "")
            self.assertEqual(database.read_bytes(), before)

            # Reconnect and complete the rescan; catalog-only edits survive.
            parked.rename(drive)
            with patch("app.application.scanner.shutil.which", return_value=None):
                self.assertEqual(reopened.scan_drive("Archive", drive, lambda *_: None, replace=True), 2)
            self.assertEqual(reopened.repository.summary()[:2], (["Archive", "Other"], 3))
            final = json.loads(reopened.repository.file_details("Archive", "report.txt")[1]["fields"])
            self.assertEqual((final["Title"], final["Notes"]), ("Fixture title", "private-note-marker"))
            copied = copy_catalog_files(database, [("Archive", "report.txt")], destination)
            self.assertEqual(len(copied.copied), 1)
            self.assertFalse(copied.failed)
            self.assertEqual((destination / "report.txt").read_bytes(), data)
            self.assertEqual(original.read_bytes(), data)
            self.assertEqual((other / "report.txt").read_bytes(), b"other source")
            self.assertEqual(reopened.repository.summary()[:2], (["Archive", "Other"], 3))
