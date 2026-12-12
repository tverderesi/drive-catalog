"""Catalog edits, trash safety, and grouped organization regressions."""
import json
import sys
import types
import unittest
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from app.application.scanner import scan
from app.application.organizer import plan_moves, apply_moves
from app.application.trash import move_to_trash
from app.domain.metadata import visible_metadata
from app.infrastructure.database import initialize, open_db
from app.infrastructure.repository import CatalogRepository
from app.infrastructure.filesystem import _rename_reserved


class LibraryTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve() / 'drive'
        self.root.mkdir()
        self.db = self.root.parent / 'catalog.sqlite3'
        initialize(self.db)
        self.repository = CatalogRepository(self.db)

    def scan(self, replace=False):
        with patch('app.application.scanner.inspect_media', return_value=({}, 0, b'')):
            return scan(self.db, 'test', self.root, lambda *_: None, replace)

    def test_metadata_edit_survives_rescan_and_move(self):
        (self.root / 'show.S02E04.mkv').write_bytes(b'film')
        self.scan()
        self.repository.update_metadata('test', 'show.S02E04.mkv', {'Show': 'My Show', 'Season': '2', 'Episode': '4'})
        self.scan(replace=True)
        rows = self.repository.search('my show', 'test', 'TV shows')
        self.assertEqual(len(rows), 1)
        self.assertEqual(json.loads(rows[0]['fields'])['Show'], 'My Show')
        root, moves, _ = plan_moves(self.db, 'test')
        self.assertEqual(apply_moves(self.db, 'test', root, moves), (1, []))
        self.scan(replace=True)
        rows = self.repository.search('my show', 'test', 'TV shows')
        self.assertEqual(len(rows), 1)
        self.assertEqual(json.loads(rows[0]['fields'])['Episode'], '4')

    def test_tv_inference_and_override(self):
        tags = visible_metadata('Example.Show.S02E11.mkv', {}, 'TV shows')
        self.assertEqual((tags['Show'], tags['Season'], tags['Episode']), ('Example Show', '2', '11'))
        self.assertEqual(visible_metadata('Example.Show.S02E11.mkv', {'Show': 'Renamed'}, 'TV shows')['Show'], 'Renamed')

    def test_folder_bundle_and_single_file_collapse(self):
        folder = self.root / 'Feature Film'
        folder.mkdir()
        (folder / 'movie.mkv').write_bytes(b'video')
        (folder / 'movie.srt').write_text('subtitles')
        single = self.root / 'Single'
        single.mkdir()
        (single / 'one.mkv').write_bytes(b'one')
        self.scan()
        root, moves, skipped = plan_moves(self.db, 'test')
        self.assertEqual(len(moves), 2)
        self.assertEqual(skipped, [])
        self.assertEqual(apply_moves(self.db, 'test', root, moves), (2, []))
        self.assertFalse(folder.exists())
        self.assertFalse(single.exists())
        self.assertEqual((root / 'Movies' / 'Feature Film' / 'movie.srt').read_text(), 'subtitles')
        self.assertEqual((root / 'Movies' / 'one.mkv').read_bytes(), b'one')
        self.assertEqual(self.repository.summary()[1], 3)
        self.assertEqual(len(self.repository.search('', 'test', 'Movies & videos')), 2)

    def test_music_ignored_and_not_moved(self):
        (self.root / 'song.mp3').write_bytes(b'audio')
        music = self.root / 'Music'
        music.mkdir()
        (music / 'cover.jpg').write_bytes(b'art')
        (music / 'song.flac').write_bytes(b'audio')
        mixed = self.root / 'Mixed'
        mixed.mkdir()
        (mixed / 'song.mp3').write_bytes(b'audio')
        (mixed / 'film.mkv').write_bytes(b'video')
        self.assertEqual(self.scan(), 1)
        _, moves, skipped = plan_moves(self.db, 'test')
        self.assertEqual(moves, [])
        self.assertTrue(skipped)
        self.assertTrue((mixed / 'song.mp3').exists())
        self.assertEqual(self.repository.summary()[1], 1)

    def test_trash_failure_preserves_catalog_and_success_removes_entry(self):
        file = self.root / 'movie.mkv'
        file.write_bytes(b'video')
        self.scan()
        def fail(_): raise OSError('trash unavailable')
        with patch.dict(sys.modules, {'send2trash': types.SimpleNamespace(send2trash=fail)}):
            with self.assertRaises(OSError):
                move_to_trash(self.db, 'test', 'movie.mkv')
        self.assertTrue(file.exists())
        self.assertEqual(self.repository.summary()[1], 1)
        # Test adapter invocation with a temp file, not the real system Trash.
        def mock_trash(path): Path(path).rename(self.root.parent / 'trashed.mkv')
        with patch.dict(sys.modules, {'send2trash': types.SimpleNamespace(send2trash=mock_trash)}):
            move_to_trash(self.db, 'test', 'movie.mkv')
        self.assertFalse(file.exists())
        self.assertEqual(self.repository.summary()[1], 0)

    def test_exfat_reserved_rename_collision(self):
        first = self.root / 'first'
        second = self.root / 'second'
        first.write_text('first')
        # The fallback is POSIX-only; Windows uses its own no-clobber rename.
        if sys.platform == 'win32':
            self.skipTest('POSIX reservation fallback')
        _rename_reserved(first, second)
        first.write_text('new')
        with self.assertRaises(FileExistsError):
            _rename_reserved(first, second)
        self.assertEqual(second.read_text(), 'first')
        self.assertEqual(first.read_text(), 'new')
