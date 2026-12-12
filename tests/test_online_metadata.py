"""Provider parsing and persistent online metadata, without credentials or external requests."""
import json
from contextlib import closing
import sqlite3
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from app.application.scanner import scan
from app.domain.metadata import lookup_defaults
from app.infrastructure.database import initialize, open_db
from app.infrastructure.repository import CatalogRepository
from app.infrastructure.online_metadata import search, details, Match


class OnlineMetadataTests(unittest.TestCase):
    def test_lookup_filename_defaults(self):
        self.assertEqual(lookup_defaults('The.Movie.2024.1080p.WEB-DL.mkv', {}, 'Movies & videos')[:2], ('The Movie', '2024'))
        self.assertEqual(lookup_defaults('Example.Show.S02E03.mkv', {}, 'TV shows'), ('Example Show', '', '2', '3'))
        self.assertEqual(lookup_defaults('2001 A Space Odyssey.mkv', {}, 'Movies & videos')[:2], ('2001 A Space Odyssey', ''))

    def test_tvmaze_search_and_episode_details(self):
        show = {'id': 1, 'name': 'Test Show', 'premiered': '2020-01-01', 'summary': '<p>Synopsis</p>', 'genres': ['Drama'], 'url': 'https://www.tvmaze.com/shows/1/test-show', 'image': {'medium': 'https://static.tvmaze.com/poster.jpg'}}
        episode = {'season': 1, 'number': 2, 'name': 'Second episode', 'airdate': '2020-01-08', 'summary': '<p>Episode summary</p>'}
        with patch('app.infrastructure.online_metadata._json', side_effect=[[{'show': show}], episode]) as request, patch('app.infrastructure.online_metadata.artwork_png', return_value=b'poster'):
            matches = search('TVmaze', 'Test Show', 'TV shows')
            fields, image = details(matches[0], 'TV shows', '1', '2')
            self.assertIn('episodebynumber', request.call_args.args[0])
        self.assertEqual((fields['Title'], fields['Show'], fields['Season'], fields['Episode']), ('Second episode', 'Test Show', '1', '2'))
        self.assertEqual(fields['Overview'], 'Episode summary')
        self.assertEqual(image, b'poster')

    def test_tmdb_episode_preview_keeps_selected_show_name_and_episode_separate(self):
        match = Match("TMDB", 42, "Selected Show", "2020-06-01", "Show synopsis")
        show = {"id": 42, "name": "Alternate title in details", "first_air_date": "2020-06-01"}
        episode = {"name": "Night Shift", "season_number": 3, "episode_number": 2, "air_date": "2023-01-10"}
        with patch("app.infrastructure.online_metadata._json", side_effect=[show, episode]) as request:
            fields, _ = details(match, "TV shows", "3", "2", token="fixture")
        self.assertEqual((fields["Show"], fields["Title"]), ("Selected Show", "Night Shift"))
        self.assertIn("/tv/42/season/3/episode/2", request.call_args.args[0])

    def test_episode_preview_refuses_provider_identity_or_episode_mismatch(self):
        match = Match("TMDB", 42, "Selected Show", "", "")
        with patch("app.infrastructure.online_metadata._json", return_value={"id": 13, "name": "Another show"}):
            with self.assertRaisesRegex(ValueError, "selected result"):
                details(match, "TV shows", token="fixture")
        wrong_episode = {"name": "Wrong episode", "season": 3, "number": 9}
        with patch("app.infrastructure.online_metadata._json", return_value=wrong_episode):
            tvmaze_match = Match("TVmaze", 42, "Selected Show", "", "")
            with self.assertRaisesRegex(ValueError, "requested season and episode"):
                details(tvmaze_match, "TV shows", "3", "2")

    def test_tmdb_movie_lookup(self):
        response = {'results': [{'id': 42, 'title': 'Test Movie', 'release_date': '2024-01-02', 'overview': 'A movie', 'poster_path': '/poster.jpg'}]}
        movie = {'id': 42, 'title': 'Test Movie', 'original_title': 'Original title', 'release_date': '2024-01-02', 'genres': [{'name': 'Drama'}], 'overview': 'Synopsis'}
        with patch('app.infrastructure.online_metadata._json', side_effect=[response, movie]) as request, patch('app.infrastructure.online_metadata.artwork_png', return_value=b'poster'):
            matches = search('TMDB', 'Test Movie', 'Movies & videos', '2024', 'secret-token')
            self.assertIn('year=2024', request.call_args.args[0])
            fields, image = details(matches[0], 'Movies & videos', token='secret-token')
        self.assertEqual(fields['Title'], 'Test Movie')
        self.assertEqual(fields['Genre'], 'Drama')
        self.assertEqual(fields['Source URL'], 'https://www.themoviedb.org/movie/42')
        self.assertEqual(image, b'poster')

    def test_artwork_and_tags_survive_rescan_and_manual_edit(self):
        with TemporaryDirectory() as tmp:
            base = Path(tmp).resolve(); root = base / 'drive'; root.mkdir()
            database = base / 'catalog.sqlite3'; initialize(database)
            (root / 'film.mkv').write_bytes(b'video')
            with patch('app.application.scanner.inspect_media', return_value=({'Title': 'Local'}, 0, b'local-image')):
                scan(database, 'Test', root, lambda *_: None)
                repository = CatalogRepository(database)
                repository.update_metadata('Test', 'film.mkv', {'Title': 'Online', 'Overview': 'Synopsis', 'Metadata source': 'TMDB'}, artwork=b'cached-poster', online=True)
                repository.update_metadata('Test', 'film.mkv', {'Genre': 'Drama'})
                scan(database, 'Test', root, lambda *_: None, True)
            _, details_row = repository.file_details('Test', 'film.mkv')
            self.assertEqual(json.loads(details_row['fields'])['Title'], 'Online')
            self.assertEqual(json.loads(details_row['fields'])['Genre'], 'Drama')
            self.assertEqual(details_row['artwork'], b'cached-poster')

    def test_existing_database_migration_preserves_overrides(self):
        with TemporaryDirectory() as tmp:
            database = Path(tmp) / 'catalog.sqlite3'
            with closing(sqlite3.connect(database)) as db, db:
                db.execute('CREATE TABLE metadata_overrides(drive TEXT,path TEXT,fields TEXT NOT NULL,PRIMARY KEY(drive,path))')
                db.execute('INSERT INTO metadata_overrides VALUES(?,?,?)', ('Test', 'file.mkv', '{"Title":"An edit"}'))
            initialize(database)
            with closing(sqlite3.connect(database)) as db, db:
                self.assertEqual(db.execute('SELECT fields, artwork FROM metadata_overrides').fetchone(), ('{"Title":"An edit"}', None))
