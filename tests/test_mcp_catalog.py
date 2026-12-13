from contextlib import closing
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from app.infrastructure.database import initialize, open_db
from app.infrastructure.mcp_catalog import CatalogReadError, readonly_catalog
from tests.mcp_bundle_smoke import check_mcp_launcher


def request(index, method, **params):
    return {"jsonrpc": "2.0", "id": index, "method": method, "params": params}


HELLO = request(1, "initialize", protocolVersion="2025-11-25", capabilities={},
                clientInfo={"name": "fixture", "version": "1"})
READY = {"jsonrpc": "2.0", "method": "notifications/initialized"}

class MCPBundleEntryTests(unittest.TestCase):
    def test_source_entry_points_use_stdio_without_tk_or_a_checkout_cwd(self):
        root = Path(__file__).resolve().parents[1]
        for entry, flags in (("drive_catalog.py", ["--mcp"]), ("drive_catalog_mcp.py", [])):
            with self.subTest(entry=entry):
                check_mcp_launcher([sys.executable, str(root / entry), *flags], timeout=10)


class CatalogMCPTests(unittest.TestCase):
    def setUp(self):
        self.addCleanup(self._temporary_cleanup())
        initialize(self.catalog)
        with closing(open_db(self.catalog)) as db, db:
            db.executemany("INSERT INTO drives VALUES (?,?,?)",
                           [("Archive", "/mnt/not-open", "fixture"), ("Copy", r"F:\never-open", "fixture"),
                            ("/invalid-label", "/secret-marker", "fixture")])
            rows = [
                ("Archive", "Movies/A.mkv", "Needle", 10), ("Copy", r"TV\Needle.S01E01.mkv", "", 11),
                ("Archive", "/absolute-secret/Needle.mkv", "", 12),
                ("Copy", r"F:\absolute-secret\Needle.mkv", "", 13),
                ("Copy", "../secret/Needle.mkv", "", 14),
                ("/invalid-label", "Needle.mkv", "", 15),
                ("Archive", "Music/Needle.mp3", "", 16),
            ]
            for label, path, title, size in rows:
                db.execute("INSERT INTO files VALUES (?,?,?,?,?,?)", (label, path, size, path, 0, ""))
                db.execute("INSERT INTO file_details VALUES (?,?,?,?)",
                           (label, path, json.dumps({"Title": title, "Notes": "private-secret-marker"}), b"poster-secret"))
        self.initial_bytes = self.catalog.read_bytes()

    def _temporary_cleanup(self):
        temp = TemporaryDirectory()
        # Exercise as_uri percent-escapes URI metacharacters, rather than appending raw paths.
        self.catalog = Path(temp.name) / "my catalog #fixt.sqlite"
        return temp.cleanup

    def run_server(self, *frames, catalog=None):
        payload = b"".join(frame if isinstance(frame, bytes) else json.dumps(frame).encode() + b"\n"
                           for frame in frames)
        return subprocess.run([sys.executable, "-m", "app.mcp_catalog", "--catalog", str(catalog or self.catalog)],
                              input=payload, capture_output=True, timeout=10)

    def test_handshake_bounded_metadata_only_search_and_drive_filter(self):
        result = self.run_server(
            HELLO, READY, request(2, "tools/list"),
            request(3, "tools/call", name="search_files", arguments={"query": "NEEDLE", "limit": 1}),
            request(4, "tools/call", name="search_files", arguments={"query": "Needle", "drive": "Copy"}),
            request(5, "tools/call", name="list_drives"),
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, b"")
        hello, listed, first, second, drives = map(json.loads, result.stdout.splitlines())
        self.assertEqual(hello["result"]["protocolVersion"], "2025-11-25")
        self.assertEqual([t["name"] for t in listed["result"]["tools"]], ["list_drives", "search_files"])
        self.assertTrue(all(t["annotations"]["readOnlyHint"] for t in listed["result"]["tools"]))
        self.assertEqual(first["result"]["structuredContent"]["files"],
                         [{"drive": "Archive", "relative_path": "Movies/A.mkv", "category": "Movies & videos",
                           "size_bytes": 10}])
        self.assertTrue(first["result"]["structuredContent"]["truncated"])
        self.assertEqual(second["result"]["structuredContent"]["files"][0]["relative_path"], "TV/Needle.S01E01.mkv")
        self.assertEqual(drives["result"]["structuredContent"], {"drives": ["Archive", "Copy"], "truncated": False})
        for word in (b"mnt/not-open", b"never-open", b"absolute-secret", b"marker", b"poster-secret", b".mp3",
                     b"invalid-label"):
            self.assertNotIn(word, result.stdout)
        self.assertEqual(self.catalog.read_bytes(), self.initial_bytes)

    def test_invalid_mcp_frames_and_no_mutation_tool(self):
        result = self.run_server(
            request(0, "tools/list"), HELLO, READY,
            request(3, "tools/call", name="delete_file"),
            request(4, "tools/call", name="search_files", arguments={"query": "ab", "limit": True}),
            request(5, "tools/call", name="search_files", arguments={"query": "\ud800x"}),
            b"x"*33000 + b"\n", request(6, "ping"),
        )
        rows = list(map(json.loads, result.stdout.splitlines()))
        self.assertEqual([row["error"]["code"] for row in rows if "error" in row],
                         [-32002, -32602, -32602, -32602, -32700])
        self.assertEqual(rows[-1]["result"], {})
        self.assertEqual(self.catalog.read_bytes(), self.initial_bytes)

    def test_existing_database_only_and_query_only_backstop(self):
        missing = self.catalog.parent / "missing.sqlite"
        result = self.run_server(catalog=missing)
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(missing.exists())
        self.assertNotIn(str(missing).encode(), result.stderr)
        self.assertEqual(result.stdout, b"")
        with self.assertRaisesRegex(CatalogReadError, "could not be read"):
            with readonly_catalog(self.catalog) as db:
                self.assertEqual(db.execute("PRAGMA query_only").fetchone()[0], 1)
                db.execute("DELETE FROM files")
