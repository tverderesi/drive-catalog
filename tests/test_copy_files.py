"""Copy tests use only temporary files and an isolated catalog."""
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from app.application.copy_files import copy_catalog_files
from app.application.service import CatalogService
from app.infrastructure.database import initialize, open_db


class CatalogCopyTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name).resolve()
        self.database = self.base / 'catalog.sqlite3'
        initialize(self.database)
        self.service = CatalogService(self.database)
        self.source = self.base / 'drive'
        self.source.mkdir()
        self.destination = self.base / 'internal'
        self.destination.mkdir()

    def file(self, relative, content=b'file-data'):
        candidate = self.source / relative
        candidate.parent.mkdir(parents=True, exist_ok=True)
        candidate.write_bytes(content)
        return candidate

    def index(self):
        self.service.scan_drive('Portable', self.source, lambda *_: None)

    def copy(self, *paths, progress=None):
        return copy_catalog_files(self.database, [('Portable', name) for name in paths],
                                  self.destination, progress=progress)

    def test_copy_batch_preserves_originals_and_catalog_without_overwriting(self):
        a = self.file('Movies/a.bin', b'a' * 2_000_000)
        b = self.file('Old/b.bin', b'b')
        self.index()
        conflict = self.destination / 'b.bin'
        conflict.write_bytes(b'existing')
        progress = []
        report = self.copy(str(a.relative_to(self.source)), str(b.relative_to(self.source)),
                           progress=lambda *values: progress.append(values))

        self.assertEqual(len(report.copied), 1)
        self.assertEqual(len(report.failed), 1)
        self.assertEqual(report.copied[0].target, self.destination / 'a.bin')
        self.assertEqual((self.destination / 'a.bin').read_bytes(), a.read_bytes())
        self.assertEqual(conflict.read_bytes(), b'existing')
        self.assertEqual(b.read_bytes(), b'b')
        self.assertEqual([tuple[:2] for tuple in progress], [(1, 2), (2, 2)])
        self.assertEqual({entry.name for entry in self.destination.iterdir()}, {'a.bin', 'b.bin'})
        self.assertEqual(self.service.repository.summary()[1], 2)

    def test_same_name_from_two_subfolders_and_duplicate_key(self):
        a = self.file('A/show.bin', b'first')
        b = self.file('B/show.bin', b'second')
        self.index()
        first, second = str(a.relative_to(self.source)), str(b.relative_to(self.source))
        report = self.copy(first, first, second)
        self.assertEqual([item.relative for item in report.copied], [first])
        self.assertEqual([item.relative for item in report.failed], [second])
        self.assertEqual((self.destination / 'show.bin').read_bytes(), b'first')

    def test_stale_or_fabricated_rows_never_copy(self):
        changed = self.file('changed.bin')
        self.index()
        changed.write_bytes(b'different size')
        with closing(open_db(self.database)) as db, db:
            escape = str(Path('..') / 'outside.bin')
            db.execute("INSERT INTO files VALUES (?, ?, ?, ?, ?, ?)",
                       ('Portable', escape, 4, 'bogus', 0, ''))
        (self.base / 'outside.bin').write_bytes(b'fake')
        report = self.copy('changed.bin', 'missing.bin', escape)
        self.assertEqual(len(report.failed), 3)
        self.assertFalse(report.copied)
        self.assertEqual(list(self.destination.iterdir()), [])
        self.assertIn('changed', report.failed[0].error)
        self.assertIn('no longer cataloged', report.failed[1].error)
        self.assertIn('safe', report.failed[2].error)

    def test_offline_root_does_not_copy(self):
        self.file('saved.bin')
        self.index()
        self.source.rename(self.base / 'offline')
        report = self.copy('saved.bin')
        self.assertIn('Reconnect', report.failed[0].error)
        self.assertFalse(report.copied)

    def test_racing_destination_wins_and_partial_file_is_removed(self):
        self.file('test.bin')
        self.index()
        with patch('app.application.copy_files.shutil.copyfileobj', side_effect=self._race):
            report = self.copy('test.bin')
        self.assertFalse(report.copied)
        self.assertIn('already exists', report.failed[0].error)
        self.assertEqual((self.destination / 'test.bin').read_bytes(), b'other copy')
        self.assertEqual([p.name for p in self.destination.iterdir()], ['test.bin'])

    def _race(self, source, dest, *, length):
        dest.write(source.read())
        (self.destination / 'test.bin').write_bytes(b'other copy')

    def test_source_mutation_discards_staged_data(self):
        source = self.file('test.bin')
        self.index()

        def mutate(stream, output, *, length):
            output.write(stream.read())
            with source.open('ab') as original:
                original.write(b'changed')

        with patch('app.application.copy_files.shutil.copyfileobj', side_effect=mutate):
            report = self.copy('test.bin')
        self.assertIn('changed during copying', report.failed[0].error)
        self.assertFalse(report.copied)
        self.assertEqual(list(self.destination.iterdir()), [])

    def test_replaced_file_or_ancestor_symlink_is_rejected(self):
        initial = self.file('folder/test.bin')
        self.index()
        external = self.base / 'outside'
        initial.parent.rename(external)
        try:
            initial.parent.symlink_to(external, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest('Symlinks unavailable on this host.')
        report = self.copy(str(initial.relative_to(self.source)))
        self.assertFalse(report.copied)
        self.assertEqual(list(self.destination.iterdir()), [])
        self.assertEqual((external / 'test.bin').read_bytes(), b'file-data')
