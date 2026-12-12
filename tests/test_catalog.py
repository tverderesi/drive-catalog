"""Regression tests for the core catalog workflows (no GUI required)."""
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from contextlib import closing
from app.infrastructure.database import initialize, open_db
from app.application.scanner import scan
from app.application.organizer import plan_moves, apply_moves


class CatalogTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve() / 'drive'
        self.root.mkdir()
        self.database = self.root.parent / 'catalog.sqlite3'
        initialize(self.database)

    def test_scan_counts_and_skips_system_directories(self):
        (self.root / '.Spotlight-V100').mkdir()
        (self.root / '.Spotlight-V100' / 'private').touch()
        (self.root / 'notes.txt').write_text('notes')
        events = []
        self.assertEqual(scan(self.database, 'test', self.root, lambda *args: events.append(args)), 1)
        self.assertEqual(events, [(0, None, None), (0, None, 1), (0, 'notes.txt', 1)])

    def test_organize_preview_and_apply_without_overwriting(self):
        (self.root / 'movie.mkv').write_bytes(b'video')
        (self.root / 'duplicate.mkv').write_bytes(b'video')
        (self.root / 'Movies').mkdir()
        (self.root / 'Movies' / 'duplicate.mkv').write_bytes(b'existing')
        with patch('app.application.scanner.inspect_media', return_value=({}, 0, b'')):
            scan(self.database, 'test', self.root, lambda *_: None)
        root, moves, skipped = plan_moves(self.database, 'test')
        self.assertEqual([move.source for move in moves], ['movie.mkv'])
        self.assertEqual(len(skipped), 1)
        self.assertTrue((root / 'movie.mkv').exists())  # preview is read-only
        self.assertEqual(apply_moves(self.database, 'test', root, moves), (1, []))
        self.assertEqual((root / 'Movies' / 'movie.mkv').read_bytes(), b'video')
        self.assertEqual((root / 'Movies' / 'duplicate.mkv').read_bytes(), b'existing')
        with closing(open_db(self.database)) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM files WHERE path=?", (str(Path("Movies") / "movie.mkv"),)).fetchone()[0], 1)

    def test_new_collision_after_preview_does_not_overwrite(self):
        (self.root / 'movie.mkv').write_bytes(b'video')
        with patch('app.application.scanner.inspect_media', return_value=({}, 0, b'')):
            scan(self.database, 'test', self.root, lambda *_: None)
        root, moves, _ = plan_moves(self.database, 'test')
        (root / 'Movies').mkdir()
        (root / 'Movies' / 'movie.mkv').write_bytes(b'new file')
        moved, failures = apply_moves(self.database, 'test', root, moves)
        self.assertEqual(moved, 0)
        self.assertEqual(len(failures), 1)
        self.assertEqual((root / 'movie.mkv').read_bytes(), b'video')
        self.assertEqual((root / 'Movies' / 'movie.mkv').read_bytes(), b'new file')


if __name__ == '__main__':
    unittest.main()
