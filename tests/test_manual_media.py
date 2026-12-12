from contextlib import closing
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from app.application.scanner import scan
from app.domain.manual_media import REMOVE, ShowDetails
from app.infrastructure.database import initialize, open_db
from app.infrastructure.local_cover import read_local_cover
from app.infrastructure.manual_media import ShowDetailsRepository, save_file_info
from app.infrastructure.repository import CatalogRepository


class ManualMediaTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        base = Path(folder.name)
        self.database = base / "catalog.sqlite3"
        initialize(self.database)
        self.root = base / "archive"
        self.root.mkdir()
        self.episode = self.root / "Example.Show.S01E02.mkv"
        self.episode.write_bytes(b"disposable media fixture")
        self.repo = ShowDetailsRepository(self.database)
        self.files = CatalogRepository(self.database)
        self.scan()

    def scan(self, replace=False):
        with patch("app.application.scanner.inspect_media", return_value=({}, 0, b"embedded")):
            scan(self.database, "Archive", self.root, lambda *_: None, replace=replace)

    def cover(self, color="red"):
        try:
            from PIL import Image
        except ImportError:
            self.skipTest("Pillow is optional for source installs.")
        path = self.root.parent / "cover.jpg"
        image = Image.new("RGB", (800, 400), color)
        exif = Image.Exif()
        exif[274] = 6
        exif[270] = "Do not retain this description"
        image.save(path, exif=exif)
        before = path.read_bytes()
        result = read_local_cover(path)
        self.assertEqual(path.read_bytes(), before)
        with Image.open(BytesIO(result)) as normalized:
            self.assertEqual(normalized.size, (240, 480))
            self.assertFalse(normalized.getexif())
            self.assertEqual(normalized.info, {})
        return result

    def test_show_record_independent_from_episode_and_survives_rescan(self):
        cover = self.cover()
        before = self.files.file_details("Archive", self.episode.name)[1]
        self.repo.save("EXAMPLE  SHOW", ShowDetails("Display title", "2025", "Drama", "Overview"), artwork=cover)
        self.repo.save("example show", ShowDetails("New display title", "2025", "Drama", "Changed overview"))
        self.assertEqual(self.files.file_details("Archive", self.episode.name)[1], before)
        self.scan(replace=True)
        saved = self.repo.get("Example Show")
        self.assertEqual((saved.title, saved.year, saved.artwork), ("New display title", "2025", cover))
        self.assertEqual(self.repo.get_many(("Example Show",))["example show"].artwork, None)
        self.assertIsNone(self.repo.get("New display title"))
        self.assertEqual(self.episode.read_bytes(), b"disposable media fixture")
        self.repo.save("example show", ShowDetails("New display title", "2025"), artwork=REMOVE)
        self.assertIsNone(self.repo.get("example show").artwork)
        self.assertEqual(self.files.file_details("Archive", self.episode.name)[1]["artwork"], b"embedded")

    def test_manual_file_cover_and_overview_survive_rescan_without_affecting_show(self):
        file_cover, show_cover = self.cover("red"), self.cover("blue")
        self.repo.save("Example Show", ShowDetails("Show"), artwork=show_cover)
        save_file_info(self.database, "Archive", self.episode.name,
                       {"Title": "An episode", "Overview": "Details entered by hand"}, artwork=file_cover)
        self.scan(replace=True)
        file = self.files.file_details("Archive", self.episode.name)[1]
        self.assertIn("Details entered by hand", file["fields"])
        self.assertEqual(file["artwork"], file_cover)
        save_file_info(self.database, "Archive", self.episode.name, {}, artwork=REMOVE)
        self.assertIsNone(self.files.file_details("Archive", self.episode.name)[1]["artwork"])
        self.assertEqual(self.repo.get("Example Show").artwork, show_cover)
        self.scan(replace=True)
        self.assertEqual(self.files.file_details("Archive", self.episode.name)[1]["artwork"], b"embedded")

    def test_invalid_values_do_not_mutate_records(self):
        self.repo.save("Example Show", ShowDetails("Original title"))
        with self.assertRaises(ValueError):
            self.repo.save("Example Show", ShowDetails("Bad year", "2O25"))
        with self.assertRaises(ValueError):
            self.repo.save("Example Show", ShowDetails("Bad artwork"), artwork=b"not artwork")
        with self.assertRaises(ValueError):
            save_file_info(self.database, "Archive", "missing.mkv", {"Title": "Missing"}, artwork=REMOVE)
        self.assertEqual(self.repo.get("Example Show").title, "Original title")
        with closing(open_db(self.database)) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM metadata_overrides").fetchone()[0], 0)
