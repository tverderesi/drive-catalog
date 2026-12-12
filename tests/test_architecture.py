"""Tests for the classification strategies, repository, and background observer."""
import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest.mock import patch
from app.application.jobs import BackgroundJob
from app.application.service import CatalogService
from app.domain.classification import content_type
from app.infrastructure.database import initialize
from app.infrastructure.repository import CatalogRepository


class ArchitectureTests(unittest.TestCase):
    def test_category_rule_precedence(self):
        self.assertEqual(content_type('TV/Show.S01E03.mkv'), 'TV shows')
        self.assertEqual(content_type('Movie.mkv'), 'Movies & videos')
        self.assertEqual(content_type('Games/Disc.iso'), 'Games')
        self.assertEqual(content_type('Disc.iso'), 'Disc images')
        self.assertEqual(content_type('Music/song.mp3'), 'Music')
        self.assertEqual(content_type('Games/photo.jpg'), 'Pictures')
        self.assertEqual(content_type('unknown.txt'), 'Other')
        self.assertEqual(content_type(r'TV\Season 1\episode.mkv'), 'TV shows')

    def test_repository_and_service(self):
        with TemporaryDirectory() as temp:
            base = Path(temp).resolve()
            database = base / 'catalog.sqlite3'
            initialize(database)
            repository = CatalogRepository(database)
            service = CatalogService(database, repository)
            for label in ('A', 'B'):
                root = base / label
                root.mkdir()
                (root / 'movie.mkv').write_bytes(b'movie')
                with patch('app.application.scanner.inspect_media', return_value=({}, 0, b'')):
                    service.scan_drive(label, root, lambda *_: None)
            self.assertEqual(repository.summary(), (['A', 'B'], 2, 10))
            self.assertEqual(repository.drive_root('A'), str(base / 'A'))
            self.assertEqual(len(repository.search('movie', 'A', 'Movies & videos')), 1)
            self.assertEqual(len(repository.search('', 'A', 'All types', reviewing=True)), 2)
            self.assertEqual(len(repository.search('', '', 'All types', organized=True)), 2)
            drive, details = repository.file_details('A', 'movie.mkv')
            self.assertEqual(drive['root'], str(base / 'A'))
            self.assertIsNotNone(details)

    def test_background_observer_coalesces_and_propagates_errors(self):
        def work(report):
            for i in range(100):
                report(i)
            return 'done'

        job = BackgroundJob(work)
        job._thread.join(timeout=2)
        progress, result = job.poll()
        self.assertEqual(progress, (99,))
        self.assertEqual(result, ('complete', 'done'))
        self.assertEqual(job.poll(), (None, None))

        def fail(report):
            raise ValueError('failed')

        error_job = BackgroundJob(fail)
        error_job._thread.join(timeout=2)
        _, result = error_job.poll()
        self.assertEqual(result[0], 'error')
        self.assertIsInstance(result[1], ValueError)
