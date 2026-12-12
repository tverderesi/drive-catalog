"""Share catalog metadata across disposable Mac/Windows-shaped fixtures."""
from contextlib import closing
import gzip
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from app.infrastructure.catalog_sync import SnapshotError, publish_snapshot, read_shared_folder, read_snapshot
from app.infrastructure.database import initialize, open_db


def cover_png():
    from PIL import Image
    output = BytesIO()
    Image.new("RGB", (40, 50), "#eeeeff").save(output, format="PNG")
    return output.getvalue()


def seed(database, mounted_root, path, title, artwork=None):
    initialize(database)
    with closing(open_db(database)) as connection, connection:
        connection.execute("INSERT INTO drives VALUES(?,?,?)", ("Archive", mounted_root, "fixture"))
        connection.execute("INSERT INTO files VALUES(?,?,?,?,?,?)", ("Archive", path, 42, "key", 1080, "1080p"))
        connection.execute("INSERT INTO file_details VALUES(?,?,?,?)",
                           ("Archive", path, json.dumps({"Title": title, "Notes": "SECRET LOCAL NOTE",
                                                        "Overview": "Useful summary"}), artwork))


class CatalogSyncTests(unittest.TestCase):
    def test_two_devices_same_drive_label_without_local_root_or_file_access(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            shared = root / "folder"
            shared.mkdir()
            mac = root / "mac" / "catalog.sqlite3"
            pc = root / "pc" / "catalog.sqlite3"
            try:
                artwork = cover_png()
            except ImportError:
                self.skipTest("Artwork fixture requires optional Pillow")
            seed(mac, "/Volumes/local-private-root", "Movies/Example.mkv", "Example movie", artwork)
            seed(pc, r"E:\private\mount", r"TV\Example.Show.S01E02.mkv", "Episode two")
            with closing(open_db(mac)) as db, db:
                db.execute("INSERT INTO show_details VALUES (?,?,?,?,?,?)", ("example show", "Example Show", "2024",
                                                                           "Drama", "Show summary", artwork))
            mac_before, pc_before = mac.read_bytes(), pc.read_bytes()
            path_mac, count = publish_snapshot(mac, shared, "Test Mac", artwork=True)
            path_pc, _ = publish_snapshot(pc, shared, "Test PC")
            self.assertEqual(count, 1)
            self.assertNotEqual(path_mac.name, path_pc.name)
            states, pending = read_shared_folder(shared)
            self.assertEqual(pending, 0)
            first = states[path_mac.name][1]
            second = states[path_pc.name][1]
            self.assertEqual(first.drives, second.drives)
            self.assertEqual(first.entries[0].relative_path, "Movies/Example.mkv")
            self.assertEqual(second.entries[0].relative_path, "TV/Example.Show.S01E02.mkv")
            self.assertEqual(first.entries[0].artwork, artwork)
            self.assertEqual(first.shows[0].overview, "Show summary")
            self.assertNotIn("Notes", first.entries[0].tags)
            payload = gzip.decompress(path_mac.read_bytes()) + gzip.decompress(path_pc.read_bytes())
            for excluded in (b"local-private-root", b"private", b"mount", b"SECRET LOCAL NOTE"):
                self.assertNotIn(excluded, payload)
            self.assertEqual(mac.read_bytes(), mac_before)
            self.assertEqual(pc.read_bytes(), pc_before)
            self.assertIsNone(second.entries[0].artwork)

    def test_republish_exact_device_and_keep_last_good_version_on_partial_download(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            catalog = root / "local" / "catalog.sqlite3"
            folder = root / "shared"
            folder.mkdir()
            seed(catalog, "/not-mounted", "Example.mkv", "First")
            destination, _ = publish_snapshot(catalog, folder, "Mac")
            states, _ = read_shared_folder(folder)
            self.assertEqual(read_snapshot(destination).entries[0].tags["Title"], "First")
            self.assertEqual(publish_snapshot(catalog, folder, "Updated Mac")[0], destination)
            self.assertEqual(read_snapshot(destination).device, "Updated Mac")
            valid, _ = read_shared_folder(folder, states)
            destination.write_bytes(b"partially downloaded")
            cache, missing = read_shared_folder(folder, valid)
            self.assertEqual(missing, 1)
            self.assertEqual(cache[destination.name][1].device, "Updated Mac")
            with self.assertRaises(SnapshotError):
                publish_snapshot(catalog, folder, "Mac")
            self.assertEqual(destination.read_bytes(), b"partially downloaded")

    def test_rejects_forged_device_paths_and_untrusted_shape(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            catalog = root / "local" / "catalog.sqlite3"
            folder = root / "shared"
            folder.mkdir()
            seed(catalog, "/not-mounted", "Example.mkv", "First")
            snapshot, _ = publish_snapshot(catalog, folder, "Mac")
            original = json.loads(gzip.decompress(snapshot.read_bytes()))
            for unsafe in ("/absolute/media.mp4", "../outside", r"..\outside", r"C:\private.mp4", "bad\nname"):
                original["entries"][0]["path"] = unsafe
                snapshot.write_bytes(gzip.compress(json.dumps(original).encode()))
                with self.subTest(path=unsafe), self.assertRaises(SnapshotError):
                    read_snapshot(snapshot)
            different = folder / ("drive-catalog-" + "0" * 32 + ".dccatalog")
            original["entries"][0]["path"] = "Example.mkv"
            different.write_bytes(gzip.compress(json.dumps(original).encode()))
            with self.assertRaisesRegex(SnapshotError, "identity"):
                read_snapshot(different)
