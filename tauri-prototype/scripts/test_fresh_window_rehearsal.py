import runpy
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

HARNESS = runpy.run_path(str(Path(__file__).with_name("rehearse-fresh-window.py")))
rehearse = HARNESS["rehearse"]
MEDIA = HARNESS["MEDIA"]


def fake_window_database(env, root):
    database = Path(env["XDG_DATA_HOME"]) / HARNESS["IDENTIFIER"] / "fresh-catalog.sqlite3"
    database.parent.mkdir()
    media = Path(env["HOME"]) / "Fictional Drive"
    with sqlite3.connect(database) as conn:
        conn.executescript("""
            PRAGMA application_id = 0x44434154;
            CREATE TABLE source (root, label);
            CREATE TABLE video (relative_path, kind, size);
        """)
        conn.execute("INSERT INTO source VALUES (?, ?)", (str(media), media.name))
        conn.executemany("INSERT INTO video VALUES (?, ?, ?)", (
            (name, "episode" if name.endswith(".mp4") else "video", len(data))
            for name, data in MEDIA.items()
        ))
    return database


class RehearsalTests(unittest.TestCase):
    def run_fixture(self, change=None):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            outside_profile = root / "existing"
            outside_profile.mkdir()
            sentinel = outside_profile / "catalog.db"
            sentinel.write_bytes(b"not a fixture catalog")
            launches = []
            database = None

            def fake_launch(args, *, env, cwd, check, timeout):
                nonlocal database
                launches.append(args)
                for name in ("HOME", "XDG_DATA_HOME", "XDG_CONFIG_HOME", "XDG_CACHE_HOME",
                             "XDG_STATE_HOME", "TMPDIR"):
                    self.assertEqual(Path(env[name]).parent, root)
                    self.assertNotEqual(Path(env[name]), outside_profile)
                self.assertEqual(env["DISPLAY"], ":77")
                self.assertEqual(cwd, root / "home")
                self.assertTrue(check)
                self.assertEqual(timeout, 600)
                if len(launches) == 1 and change == "cancel-write":
                    fake_window_database(env, root)
                if len(launches) == 2:
                    self.assertTrue((Path(env["HOME"]) / "Fictional Drive").is_dir())
                    database = fake_window_database(env, root)
                if len(launches) == 3:
                    self.assertFalse((root / "home" / "Fictional Drive").exists())
                    self.assertTrue((root / "Disconnected Fixture").is_dir())
                    if change == "browse-write":
                        with sqlite3.connect(database) as conn:
                            conn.execute("PRAGMA user_version = 99")

            with patch("subprocess.run", side_effect=fake_launch), patch("builtins.input", return_value="yes"):
                inherited = {"HOME": str(outside_profile), "XDG_DATA_HOME": str(outside_profile),
                             "DISPLAY": ":77"}
                if change:
                    pattern = {"cancel-write": "cancelling created", "browse-write": "modified the catalog"}
                    with self.assertRaisesRegex(RuntimeError, pattern[change]):
                        rehearse(Path("/test/binary"), root, inherited)
                else:
                    rehearse(Path("/test/binary"), root, inherited)
            self.assertEqual(len(launches), 1 if change == "cancel-write" else 3)
            self.assertEqual(sentinel.read_bytes(), b"not a fixture catalog")

    def test_isolated_profile_survives_all_three_launches(self):
        self.run_fixture()

    def test_picker_cancel_must_not_create_catalog(self):
        self.run_fixture("cancel-write")

    def test_offline_browse_must_not_change_catalog(self):
        self.run_fixture("browse-write")


if __name__ == "__main__":
    unittest.main()
